"""Mixed-traffic stress and a deliberate unread-response experiment."""

from __future__ import annotations

import sys
import time

from probe import Link, crc16, frame, hexdump
from probe2 import precise

UNIT = 1


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port)
    try:
        print("=== 1. Mixed read/write traffic, zero gap ===")
        errors = 0
        samples = []
        started = time.perf_counter()
        for _ in range(200):
            for body in (
                bytes([UNIT, 0x03, 0x00, 0x80, 0x00, 0x01]),
                bytes([UNIT, 0x05, 0x00, 0x07, 0xFF, 0x00]),
                bytes([UNIT, 0x03, 0x00, 0x80, 0x00, 0x01]),
                bytes([UNIT, 0x05, 0x00, 0x07, 0x00, 0x00]),
            ):
                _response, _elapsed, error = precise(link, body)
                if error:
                    errors += 1
                    if len(samples) < 5:
                        samples.append(f"{error}: {hexdump(_response)}")
        span = time.perf_counter() - started
        print(f"  800 requests: {errors} errors, {span / 800 * 1000:.1f} ms each")
        for line in samples:
            print("   ", line)

        print()
        print("=== 2. Sending the next request before the answer is read ===")
        link.port.reset_input_buffer()
        request = frame(bytes([UNIT, 0x03, 0x00, 0x80, 0x00, 0x01]))
        link.port.write(request)
        partial = link.port.read(2)
        print(f"  first request, read only 2 bytes: {hexdump(partial)}")
        link.port.write(request)
        time.sleep(0.08)
        leftovers = link.port.read(link.port.in_waiting)
        print(f"  second request immediately after, leftovers: {hexdump(leftovers)}")
        print(f"  crc of leftovers valid: {leftovers[-2:] == crc16(leftovers[:-2]).to_bytes(2, 'little') if len(leftovers) > 4 else False}")
        link.port.reset_input_buffer()
        time.sleep(0.05)
        link.port.reset_input_buffer()
        response, _elapsed, error = precise(link, bytes([UNIT, 0x03, 0x00, 0x80, 0x00, 0x01]))
        print(f"  normal request afterwards: {hexdump(response)} ({error or 'ok'})")

        print()
        print("=== 3. Silence with auto-report off ===")
        print("  auto_report:", link.read_holding(0x00F8).registers())
        link.port.reset_input_buffer()
        time.sleep(3.0)
        print("  unsolicited bytes over 3 s:", link.port.in_waiting)

        print()
        print("=== 4. Wrong bus address ===")
        response, elapsed, error = precise(link, bytes([9, 0x03, 0x00, 0x80, 0x00, 0x01]))
        print(f"  address 9: {error or 'ok'} after {elapsed:.1f} ms, bytes {hexdump(response)}")
    finally:
        print()
        print("final DO:", link.read_holding(0x0080).registers(), "DI:", link.read_holding(0x0090).registers())
        link.close()


if __name__ == "__main__":
    main()
