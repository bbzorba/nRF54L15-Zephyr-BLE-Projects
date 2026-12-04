"""PC-side check of applications/ble_heartbeat (runs on Windows Python + bleak).

Scans for "living-room-node", pairs (LESC Just Works), subscribes to the
heartbeat and light_lux characteristics and prints a few notifications.
Usage: make ble-test BLE_TEST_SCRIPT=tools/ble_heartbeat_test.py
"""
import asyncio
import struct
import sys

from bleak import BleakClient, BleakScanner

NAME = "living-room-node"
HB = "a7c10002-1b2c-4d3e-8f90-6c6976696e67"
LUX = "a7c10003-1b2c-4d3e-8f90-6c6976696e67"
COUNT = int(sys.argv[1]) if len(sys.argv) > 1 else 3


async def main():
    dev = await BleakScanner.find_device_by_name(NAME, timeout=15)
    if not dev:
        sys.exit(f"{NAME} not found")
    print(f"found {dev.address}")
    got = asyncio.Queue()
    async with BleakClient(dev) as c:
        try:
            await c.pair()
            print("paired")
        except Exception as e:  # already bonded or OS handles it on demand
            print(f"pair: {e}")
        print("lux (read):", struct.unpack("<I", await c.read_gatt_char(LUX))[0], "mlx")
        await c.start_notify(HB, lambda _, d: got.put_nowait(("heartbeat", struct.unpack("<I", d)[0])))
        await c.start_notify(LUX, lambda _, d: got.put_nowait(("lux_mlx", struct.unpack("<I", d)[0])))
        n = 0
        while n < COUNT:
            k, v = await asyncio.wait_for(got.get(), 15)
            print(k, v)
            n += k == "heartbeat"
    print("OK")


asyncio.run(main())
