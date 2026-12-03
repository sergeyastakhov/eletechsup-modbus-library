"""PT21A01 correction registers: what a write does to the reported values.

The input is open, so the absolute values are not physical; the point is to see
whether a correction write changes the reading and whether 0 clears it.

Usage: python probe_correction.py [COM6] [--unit 1]
"""

from __future__ import annotations

import argparse
import time

from probe import Link, hexdump, signed


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    args = parser.parse_args()

    link = Link(args.port)
    unit = args.unit
    try:
        for address in (0x0060, 0x0040):
            print(f"--- 0x{address:04X} ---")
            for value in (0, 1000, 0xFFFF, 100):
                result = link.write_register(address, value, unit=unit)
                time.sleep(1.0)
                temp = link.read_holding(0x0000, 1, unit=unit).registers()
                resistance = link.read_holding(0x0020, 1, unit=unit).registers()
                status = result.error or "ok"
                print(
                    f"  write {value:6d}: {hexdump(result.response)} {status}"
                    f" -> temp {temp} ({signed(temp[0]) / 10 if temp else None} C)"
                    f" res {resistance} ({resistance[0] / 10 if resistance else None} Ohm)"
                )
    finally:
        link.close()


if __name__ == "__main__":
    main()
