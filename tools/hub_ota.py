#!/usr/bin/env python3
"""Firmware update of the BLE node THROUGH the home hub (no Bluetooth on the PC).

  PC --HTTP (X-Hub-Token)--> hub (ESP32-C6) --mcumgr SMP over BLE--> node

  make ota-node APP=basak-plant-world-BLE [HUB_IP=192.168.178.172]

The signed image (zephyr.signed.bin) is streamed in 496-byte chunks; the hub
forwards each chunk to the node and answers only after the node acknowledged
it (nothing is stored on the hub). Then the hub marks the image for a trial
boot and resets the node; the node confirms it once its BLE is up (MCUboot
reverts it at the next reset otherwise) and this script waits for the hub to
read back "node runs the new image, confirmed".

The API token is read from the hub's git-ignored wifi.conf (CONFIG_APP_API_TOKEN)
and only sent as the X-Hub-Token header; it is never printed. Python stdlib only.
"""
import argparse
import http.client
import json
import os
import re
import struct
import sys
import time

CHUNK = 496  # keep equal to NODE_OTA_CHUNK_MAX in the hub (web_app/src/app.h)
DEFAULT_CONF = os.path.join(os.path.dirname(__file__), "..", "..", "..", "ESP32",
                            "ESP32C6-Zephyr-IoT-Projects", "applications", "web_app", "wifi.conf")


def image_hash(path):
    """Hash TLV of an MCUboot image: the 'hash' mcumgr lists for the slot."""
    d = open(path, "rb").read()
    magic, _, hdr, prot, size = struct.unpack_from("<IIHHI", d, 0)
    if magic != 0x96F3B83D:
        sys.exit("not an MCUboot image: " + path)
    off = hdr + size
    tm, tl = struct.unpack_from("<HH", d, off)
    if tm == 0x6908:                       # protected TLVs first
        off += tl
        tm, tl = struct.unpack_from("<HH", d, off)
    if tm != 0x6907:
        sys.exit("no TLV area in " + path)
    end, off = off + tl, off + 4
    while off + 4 <= end:
        t, n = struct.unpack_from("<HH", d, off)
        if t in (0x10, 0x11, 0x12):         # SHA-256/384/512 (ED25519 images: SHA-512)
            found = d[off + 4:off + 4 + n]
            if t == 0x12 or not locals().get("best"):
                best = found
        off += 4 + n
    if "best" not in locals():
        sys.exit("no hash TLV in " + path)
    return best, len(d)


class Hub:
    def __init__(self, ip, token):
        self.ip, self.token, self.c = ip, token, None

    def call(self, method, path, body=b"", timeout=30):
        for attempt in range(3):
            try:
                if self.c is None:
                    self.c = http.client.HTTPConnection(self.ip, 80, timeout=timeout)
                self.c.request(method, path, body=body or None,
                               headers={"X-Hub-Token": self.token,
                                        "Content-Type": "application/octet-stream"})
                r = self.c.getresponse()
                data = r.read()
                try:
                    js = json.loads(data) if data else {}
                except ValueError:
                    js = {}
                return r.status, js
            except (OSError, http.client.HTTPException):
                self.c = None
                time.sleep(1 + attempt)
        return 0, {}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image", help="signed node image (zephyr.signed.bin)")
    ap.add_argument("--hub-ip", default=os.environ.get("HUB_IP", "192.168.178.172"))
    ap.add_argument("--hub-conf", default=os.environ.get("HUB_CONF", DEFAULT_CONF),
                    help="hub wifi.conf holding CONFIG_APP_API_TOKEN")
    ap.add_argument("--wait", type=int, default=480, help="seconds to wait for the node to return")
    a = ap.parse_args()

    m = re.search(r'^CONFIG_APP_API_TOKEN="(.*)"$', open(a.hub_conf).read(), re.M)
    if not m or not m.group(1):
        sys.exit("no CONFIG_APP_API_TOKEN in " + a.hub_conf)
    hub = Hub(a.hub_ip, m.group(1))
    sha, size = image_hash(a.image)
    image = open(a.image, "rb").read()
    print(f"ota-node: {os.path.basename(a.image)} {size} B, image hash {sha.hex()[:12]}")

    st, _ = hub.call("POST", "/api/ota/open")
    if st != 200:
        sys.exit(f"ota-node: hub refused to open the OTA window (HTTP {st}; hub down or wrong token)")
    st, js = hub.call("POST", "/api/node-ota/begin", struct.pack("<I", size) + sha, timeout=90)
    if st != 200:
        why = {-128: "node not connected, passkey rejected, or the hub has no CONFIG_APP_NODE_PASSKEY",
               -16: "node runs an unconfirmed image, or an update is rebooting the node",
               -120: "node already runs this image", -22: "hub rejected the request"}.get(js.get("err"), "")
        sys.exit(f"ota-node: begin failed: HTTP {st} {js} {why}")
    st, js = hub.call("GET", "/api/node-ota/status")
    if st == 200:
        print(f"ota-node: node {js.get('node_fw')}, ATT MTU {js.get('mtu')}, link {js.get('ci', 0) * 1.25:g} ms "
              f"latency {js.get('lat')} (param update result {js.get('perr')})")
    t0, off, retries = time.time(), 0, 0
    while off < size:
        piece = image[off:off + CHUNK]
        st, js = hub.call("POST", "/api/node-ota/chunk", struct.pack("<I", off) + piece, timeout=40)
        if st == 200 or (st == 409 and "off" in js):
            new = js["off"]
            if st == 409:
                retries += 1
                if retries > 200:
                    sys.exit("ota-node: too many offset mismatches")
            off = new
        elif st in (0, 502, 503, 504) and retries < 60:
            retries += 1
            nst, njs = hub.call("GET", "/api/node-ota/status")
            if nst == 200 and njs.get("state") == "uploading":
                off = njs["off"]            # resume where the node is
            elif nst == 200:
                sys.exit(f"ota-node: aborted by the hub: {njs}")
            time.sleep(1)
        else:
            sys.exit(f"ota-node: chunk at {off} failed: HTTP {st} {js}")
        pct = 100 * off // size
        print(f"\rota-node: upload {pct:3d}%  {off}/{size} B  {off / max(time.time() - t0, 1e-3) / 1024:.1f} KiB/s  retries {retries}",
              end="", flush=True)
    print(f"\nota-node: uploaded in {time.time() - t0:.0f} s, marking for test and resetting the node")
    st, js = hub.call("POST", "/api/node-ota/finish", timeout=40)
    if st != 200:
        sys.exit(f"ota-node: finish failed: HTTP {st} {js}")
    end = time.time() + a.wait
    while time.time() < end:
        time.sleep(5)
        st, js = hub.call("GET", "/api/node-ota/status")
        if st == 200 and js.get("state") == "done":
            print(f"ota-node: done. node {js.get('node_fw')} -> {js.get('new_fw')} (confirmed)")
            return
        if st == 200 and js.get("state") == "failed":
            sys.exit(f"ota-node: FAILED: {js} (err -140 = the node reverted to its previous image)")
        print(f"\rota-node: waiting for the node ({int(end - time.time())} s left) ", end="", flush=True)
    sys.exit("ota-node: timeout waiting for the node; MCUboot reverts an unconfirmed image at its next reset")


if __name__ == "__main__":
    main()
