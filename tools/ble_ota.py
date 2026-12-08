"""Firmware update of the living-room node over BLE (mcumgr SMP), from Windows.

Runs on Windows Python (WSL2 has no Bluetooth): `make ota-win APP=ble_plant_tracker`.
Mirrors the hub's tools/ota.sh (ESP32 repo):

  1. pair with the node using passkey entry (LE Secure Connections,
     authenticated). The passkey is read from passkey.conf (git-ignored) and
     never printed. The node's SMP characteristic refuses unauthenticated links.
  2. upload the signed image to slot 1, mark it for test (by hash), reset.
  3. MCUboot swaps it in; the new firmware confirms itself once BLE is up.
     Wait until slot 0 runs that hash and is confirmed (else MCUboot rolls
     back at the next reset).

Other modes:
  --check          pair + echo + print the image slots (no upload)
  --unpaired-test  remove the PC's bond, then try SMP: must be refused
  --repair         remove the PC's bond first and pair again
"""
import argparse
import asyncio
import re
import sys
import time

from bleak import BleakClient, BleakScanner
from smpclient import SMPClient
from smpclient.generics import error, success
from smpclient.mcuboot import IMAGE_TLV, ImageInfo
from smpclient.requests.image_management import ImageStatesRead, ImageStatesWrite
from smpclient.requests.os_management import EchoWrite, ResetWrite
from smpclient.transport.ble import SMPBLETransport
from winrt.windows.devices.bluetooth import BluetoothLEDevice
from winrt.windows.devices.enumeration import (
    DeviceInformation,
    DevicePairingKinds,
    DevicePairingProtectionLevel,
    DevicePairingResultStatus,
)

SMP_CHAR = "da2e7828-fbce-4e01-ae9e-261174997c48"


def log(msg):
    print(f"ota: {msg}", flush=True)


def fail(msg):
    print(f"ota: ERROR: {msg}", file=sys.stderr, flush=True)
    sys.exit(1)


def read_passkey(path):
    try:
        text = open(path, encoding="utf-8").read()
    except OSError as e:
        fail(f"can't read the passkey file ({e.strerror}); copy passkey.conf.example to passkey.conf")
    m = re.search(r"^CONFIG_APP_BLE_PASSKEY=(\d{6})\s*$", text, re.M)
    if not m:
        fail("no 6-digit CONFIG_APP_BLE_PASSKEY in the passkey file")
    return m.group(1)


async def find(name, timeout=20):
    dev = await BleakScanner.find_device_by_name(name, timeout=timeout)
    if not dev:
        fail(f'"{name}" not found (is it powered and advertising? max 2 connections)')
    return dev.address


async def pairing_info(address):
    dev = await BluetoothLEDevice.from_bluetooth_address_async(int(address.replace(":", ""), 16))
    if dev is None:
        fail(f"Windows can't open {address}")
    di = await DeviceInformation.create_from_id_async(dev.device_information.id)
    dev.close()
    return di


async def unpair(address):
    di = await pairing_info(address)
    if di.pairing.is_paired:
        await di.pairing.unpair_async()
        log("removed the PC's old bond")


async def ensure_paired(address, passkey, force=False):
    di = await pairing_info(address)
    level = di.pairing.protection_level
    if di.pairing.is_paired and not force and \
            level == DevicePairingProtectionLevel.ENCRYPTION_AND_AUTHENTICATION:
        log("already paired (authenticated)")
        return
    if di.pairing.is_paired:
        await unpair(address)
        di = await pairing_info(address)

    def on_request(_sender, args):
        if args.pairing_kind == DevicePairingKinds.PROVIDE_PIN:
            args.accept(passkey)
        # anything else (Just Works / confirm only) is not accepted

    custom = di.pairing.custom
    token = custom.add_pairing_requested(on_request)
    try:
        log("pairing with passkey (LE Secure Connections, authenticated)")
        res = await custom.pair_async(
            DevicePairingKinds.PROVIDE_PIN,
            DevicePairingProtectionLevel.ENCRYPTION_AND_AUTHENTICATION)
    finally:
        custom.remove_pairing_requested(token)
    if res.status not in (DevicePairingResultStatus.PAIRED,
                          DevicePairingResultStatus.ALREADY_PAIRED):
        fail(f"pairing failed: {res.status.name} (wrong passkey?)")
    log("paired")


async def smp_session(address, timeout_s=10.0):
    client = SMPClient(SMPBLETransport(), address, timeout_s=timeout_s)
    await client.connect(connect_timeout_s=30)
    return client


def fmt_slots(rsp):
    out = []
    for im in rsp.images:
        flags = [f for f in ("active", "confirmed", "pending", "permanent") if getattr(im, f)]
        out.append(f"slot {im.slot}: {im.version} {bytes(im.hash).hex()[:8]} {','.join(flags)}")
    return out


async def slots(client):
    rsp = await client.request(ImageStatesRead())
    if not success(rsp):
        raise RuntimeError(f"state read refused: {rsp}")
    return rsp


async def echo_ok(client):
    rsp = await client.request(EchoWrite(d="ping"))
    return success(rsp) and rsp.r == "ping"


async def check(address):
    client = await smp_session(address)
    try:
        if not await echo_ok(client):
            fail("echo refused")
        log("echo OK (authenticated SMP)")
        for line in fmt_slots(await slots(client)):
            log(line)
    finally:
        await client.disconnect()


async def unpaired_test(address):
    """Without a bond, the SMP characteristic must refuse access."""
    await unpair(address)
    async with BleakClient(address, timeout=30) as c:
        # A write needs an authenticated link. Windows may try Just Works on its
        # own; that only gives an unauthenticated link, so it is still refused.
        try:
            await c.write_gatt_char(SMP_CHAR, bytes.fromhex("0200000400000000a0"), response=False)
            await c.start_notify(SMP_CHAR, lambda *_: log("UNEXPECTED: got an SMP reply"))
            await asyncio.sleep(3)
            fail("unpaired client was NOT refused")
        except Exception as e:  # expected: access denied / insufficient authentication
            log(f"unpaired client refused as expected: {type(e).__name__}: {e}")

    # Second case: Just Works (encrypted, unauthenticated, like the hub) must be
    # refused too. bleak's pair() only accepts confirm-only ceremonies.
    async with BleakClient(address, timeout=30) as c:
        try:
            await c.pair()
        except Exception as e:
            log(f"Just Works pairing failed ({type(e).__name__}: {e})")
        di = await pairing_info(address)
        log(f"PC bond: paired={di.pairing.is_paired}, "
            f"level={DevicePairingProtectionLevel(di.pairing.protection_level).name}")
        if not di.pairing.is_paired:
            log("Windows can't pair Just Works with the node (it needs the passkey): JW case skipped")
        else:
            try:
                await c.write_gatt_char(SMP_CHAR, bytes.fromhex("0200000400000000a0"), response=True)
                fail("Just Works client was NOT refused")
            except Exception as e:
                log(f"Just Works client refused as expected: {type(e).__name__}: {e}")
    await unpair(address)
    log("PC bond removed; `make ota-win` pairs again with the passkey")


def image_hash(info):
    """The hash MCUboot reports for the image (ED25519 images use SHA-512)."""
    for t in (IMAGE_TLV.SHA512, IMAGE_TLV.SHA384, IMAGE_TLV.SHA256):
        try:
            return bytes(info.get_tlv(t).value)
        except Exception:
            pass
    fail("no image hash TLV in the image (not a signed MCUboot image?)")


async def ota(address, image_path, wait_s):
    info = ImageInfo.load_file(image_path)
    new_hash = image_hash(info)
    data = open(image_path, "rb").read()
    log(f"image {image_path} ({len(data)} B), version {info.header.ver}, hash {new_hash.hex()[:8]}")

    client = await smp_session(address)
    try:
        if not await echo_ok(client):
            fail("echo refused (not authenticated?)")
        for line in fmt_slots(await slots(client)):
            log("before: " + line)
        t0 = time.monotonic()
        last = -1
        async for off in client.upload(data):
            pct = off * 100 // len(data)
            if pct // 10 != last // 10:
                log(f"upload {pct} %")
                last = pct
        log(f"uploaded in {time.monotonic() - t0:.0f} s")
        rsp = await client.request(ImageStatesWrite(hash=new_hash, confirm=False))
        if not success(rsp):
            fail(f"node refused to mark the image for test: {rsp}")
        log("marked for test, resetting the node")
        await client.request(ResetWrite())
    finally:
        try:
            await client.disconnect()
        except Exception:
            pass

    end = time.monotonic() + wait_s
    await asyncio.sleep(10)
    while time.monotonic() < end:
        try:
            client = await smp_session(address)
            try:
                rsp = await slots(client)
            finally:
                await client.disconnect()
            s0 = next((im for im in rsp.images if im.slot == 0), None)
            if s0 and bytes(s0.hash) == new_hash and s0.confirmed and s0.active:
                for line in fmt_slots(rsp):
                    log("after: " + line)
                log("done, the node runs the new image and has confirmed it")
                return
            log("node up, new image not (yet) confirmed: " + "; ".join(fmt_slots(rsp)))
        except Exception as e:
            log(f"waiting for the node ({type(e).__name__})")
        await asyncio.sleep(5)
    fail(f"the new image wasn't confirmed within {wait_s} s; MCUboot restores the "
         "previous one at the next reset")


async def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image", nargs="?", help="signed image (zephyr.signed.bin)")
    ap.add_argument("--passkey-file", required=True)
    ap.add_argument("--name", default="living-room-node")
    ap.add_argument("--address", help="skip the scan")
    ap.add_argument("--wait", type=int, default=180, help="seconds to wait for the confirm")
    ap.add_argument("--repair", action="store_true", help="remove the bond and pair again")
    ap.add_argument("--check", action="store_true", help="pair, echo, list slots; no upload")
    ap.add_argument("--unpaired-test", action="store_true", help="prove SMP refuses unpaired clients")
    a = ap.parse_args()

    address = a.address or await find(a.name)
    log(f"node {a.name} at {address}")
    if a.unpaired_test:
        await unpaired_test(address)
        return
    await ensure_paired(address, read_passkey(a.passkey_file), force=a.repair)
    if a.check or not a.image:
        await check(address)
        return
    await ota(address, a.image, a.wait)


asyncio.run(main())
