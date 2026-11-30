#!/usr/bin/env python3
"""
BLE test central for applications/ble_nus_peripheral_nrf54l15.

Plays the role the ESP32-C6 will have: scans for the Nordic UART Service,
connects, subscribes to NUS TX notifications, sends "ping <n>" and checks that
"pong <n>" comes back. Afterwards it keeps listening, so pressing the DK
buttons shows "button <i> pressed/released".

Needs a Bluetooth adapter and `bleak` (pip install bleak). WSL2 has no
Bluetooth, so `make ble-test` runs this with Windows Python.

Usage:
    python ble_nus_test.py [--count 5] [--interval 1.0] [--listen 10] [--send TEXT]
Exit code 0 = PASS, 1 = FAIL.
"""

import argparse
import asyncio
import sys
import time

from bleak import BleakClient, BleakScanner

NUS_SVC = "6e400001-b5a3-f393-e0a9-e50e24dcca9e"
NUS_RX = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"  # central -> DK (write)
NUS_TX = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"  # DK -> central (notify)

T0 = time.monotonic()


def log(msg: str) -> None:
    print(f"[{time.monotonic() - T0:7.3f}] {msg}", flush=True)


async def run(args) -> bool:
    log(f"Scanning for a NUS peripheral (timeout {args.scan_timeout:.0f} s)...")
    dev = await BleakScanner.find_device_by_filter(
        lambda d, ad: NUS_SVC in [u.lower() for u in ad.service_uuids],
        timeout=args.scan_timeout)
    if not dev:
        log("FAIL: no device advertising the NUS service found")
        return False
    log(f"Found {dev.address} (name: {dev.name or 'in scan response'})")

    received: list[str] = []

    def on_notify(_, data: bytearray) -> None:
        text = data.decode(errors="replace")
        received.append(text)
        log(f"  <- {text!r}")

    async with BleakClient(dev) as client:
        log(f"Connected, ATT MTU {client.mtu_size}")
        await client.start_notify(NUS_TX, on_notify)
        await asyncio.sleep(0.5)

        for i in range(args.count):
            msg = f"ping {i}"
            log(f"  -> {msg!r}")
            await client.write_gatt_char(NUS_RX, msg.encode(), response=False)
            await asyncio.sleep(args.interval)

        if args.send:
            log(f"  -> {args.send!r}")
            await client.write_gatt_char(NUS_RX, args.send.encode(), response=True)
            await asyncio.sleep(args.interval)

        if args.listen > 0:
            log(f"Listening {args.listen:.0f} s - press DK buttons now...")
            await asyncio.sleep(args.listen)

        await client.stop_notify(NUS_TX)
    log("Disconnected")

    stream = "".join(received)
    missing = [f"pong {i}" for i in range(args.count) if f"pong {i}" not in stream]
    if args.send and f"echo {args.send}" not in stream:
        missing.append(f"echo {args.send}")
    if missing:
        log(f"RESULT: FAIL - missing {missing}")
        return False
    log(f"RESULT: PASS - {args.count} ping/pong round trips"
        + (", echo OK" if args.send else ""))
    return True


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--count", type=int, default=5, help="number of pings (default 5)")
    p.add_argument("--interval", type=float, default=1.0, help="seconds between pings")
    p.add_argument("--send", default="hello from central",
                   help="extra text to send; the DK echoes it ('' to skip)")
    p.add_argument("--listen", type=float, default=0,
                   help="seconds to keep listening for button notifications")
    p.add_argument("--scan-timeout", type=float, default=15)
    return 0 if asyncio.run(run(p.parse_args())) else 1


if __name__ == "__main__":
    sys.exit(main())
