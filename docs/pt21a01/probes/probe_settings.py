"""PT21A01 settings: auto-report, Fahrenheit, return time and corrections.

The sensor terminals are open, so temperature and resistance are not physically
meaningful; this script records what the device does with them and restores every
setting it changes.

Usage: python probe_settings.py [COM6] [--unit 3]
"""

from __future__ import annotations

import argparse
import time

from probe import Link, crc16, hexdump


def setting(link: Link, address: int, value: int, unit: int) -> None:
    result = link.write_register(address, value, unit=unit)
    readback = link.read_holding(address, 1, unit=unit).registers()
    print(
        f"  write 0x{address:04X}={value}: {hexdump(result.response)} {result.error or 'ok'};"
        f" readback {readback}"
    )


def listen(link: Link, seconds: float) -> list[tuple[float, bytes]]:
    frames: list[tuple[float, bytes]] = []
    buffer = bytearray()
    started = time.perf_counter()
    while time.perf_counter() - started < seconds:
        waiting = link.port.in_waiting
        if waiting:
            buffer += link.port.read(waiting)
            now = (time.perf_counter() - started) * 1000
            if len(buffer) >= 5 and buffer[1] == 0x03:
                length = 5 + buffer[2]
                if len(buffer) >= length:
                    candidate = bytes(buffer[:length])
                    if crc16(candidate[:-2]) == int.from_bytes(candidate[-2:], "little"):
                        frames.append((now, candidate))
                        del buffer[:length]
                        continue
            if len(buffer) > 64:
                buffer.clear()
        else:
            time.sleep(0.01)
    return frames


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=3)
    args = parser.parse_args()

    link = Link(args.port)
    unit = args.unit
    try:
        print(f"port {args.port} unit {unit}")
        print("\n--- 1. Settings before ---")
        before = link.read_holding(0x00F9, 7, unit=unit).registers()
        print("  0x00F9..0x00FF", before)

        print("\n--- 2. Open-sensor readings, 10 samples 1 s apart ---")
        for _ in range(10):
            temp = link.read_holding(0x0000, 1, unit=unit).registers()
            resistance = link.read_holding(0x0020, 1, unit=unit).registers()
            print(f"  temp {temp} resistance {resistance}")
            time.sleep(1.0)

        print("\n--- 3. Auto-report 0x00FA = 1 ---")
        setting(link, 0x00FA, 1, unit)
        link.port.reset_input_buffer()
        frames = listen(link, 6.0)
        for at_ms, frame in frames:
            print(f"  +{at_ms:6.0f} ms {hexdump(frame)}")
        setting(link, 0x00FA, 0, unit)

        print("\n--- 4. Fahrenheit 0x00F9 = 1 ---")
        setting(link, 0x00F9, 1, unit)
        for _ in range(5):
            temp = link.read_holding(0x0000, 1, unit=unit).registers()
            resistance = link.read_holding(0x0020, 1, unit=unit).registers()
            print(f"  temp {temp} resistance {resistance}")
            time.sleep(0.5)
        setting(link, 0x00F9, 0, unit)

        print("\n--- 5. Return time 0x00FC ---")
        for value in (0, 1, 10, 100, 1000, 1001):
            setting(link, 0x00FC, value, unit)
            elapsed = [link.read_holding(0x0000, 1, unit=unit).elapsed_ms for _ in range(3)]
            print(f"    value {value}: elapsed {[round(item) for item in elapsed]} ms")
        setting(link, 0x00FC, 0, unit)

        print("\n--- 6. Temperature correction 0x0040 = 100 then 0 ---")
        for value in (100, 0):
            result = link.write_register(0x0040, value, unit=unit)
            print(f"  write 0x0040={value}: {hexdump(result.response)} {result.error or 'ok'}")
            for _ in range(3):
                temp = link.read_holding(0x0000, 1, unit=unit).registers()
                print(f"    temp {temp}")
                time.sleep(0.4)

        print("\n--- 7. Resistance correction 0x0060 = 100 then 0 ---")
        for value in (100, 0):
            result = link.write_register(0x0060, value, unit=unit)
            print(f"  write 0x0060={value}: {hexdump(result.response)} {result.error or 'ok'}")
            for _ in range(3):
                resistance = link.read_holding(0x0020, 1, unit=unit).registers()
                print(f"    resistance {resistance}")
                time.sleep(0.4)

        print("\n--- 8. Settings after ---")
        print("  0x00F9..0x00FF", link.read_holding(0x00F9, 7, unit=unit).registers())
    finally:
        link.close()


if __name__ == "__main__":
    main()
