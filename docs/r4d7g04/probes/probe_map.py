"""Read-only boundary probe: which block sizes and function-code counts the R4D7G04 accepts.

Usage: python probe_map.py [COM6] [--unit 1]
"""

from __future__ import annotations

import argparse

from probe import Link, Result, hexdump


def report(label: str, result: Result) -> None:
    status = result.error or ("ok" if not result.exception_code() else f"exception {result.exception_code():02X}")
    print(f"  {label:<24} {hexdump(result.response) or '<none>':<44} {status:<14} {result.elapsed_ms:6.1f} ms")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    args = parser.parse_args()

    link = Link(args.port)
    unit = args.unit
    try:
        print(f"port {args.port} unit {unit}")

        print("\n--- FC03 block reads (holding) ---")
        for address, counts in (
            (0x0080, (1, 2, 3, 5, 9, 17)),
            (0x0090, (1, 2, 3, 5)),
            (0x00A0, (1, 2, 3, 4)),
            (0x00C0, (1, 2, 3, 4)),
            (0x00F6, (1, 2, 5, 10, 11)),
            (0x00F7, (1, 2)),
            (0x00FC, (1, 4)),
        ):
            for count in counts:
                report(f"0x{address:04X} x{count}", link.read_holding(address, count, unit=unit))

        print("\n--- FC01 coil reads ---")
        for count in (1, 2, 3, 4, 5, 8):
            report(f"coils 0 x{count}", link.read_coils(0x0000, count, unit=unit))

        print("\n--- FC02 discrete reads ---")
        for count in (1, 2, 3, 5, 8):
            report(f"discrete 0 x{count}", link.read_discrete(0x0000, count, unit=unit))

        print("\n--- FC04 input register reads ---")
        for count in (1, 2, 3, 4):
            report(f"input 0 x{count}", link.read_input(0x0000, count, unit=unit))

        print("\n--- Single reads of the whole 0x0080..0x00FF window ---")
        for address in range(0x0080, 0x0100):
            report(f"0x{address:04X}", link.read_holding(address, 1, unit=unit))
    finally:
        link.close()


if __name__ == "__main__":
    main()
