"""E23: the response delay register 0x00FC, in milliseconds.

Measures the real turnaround with a short quiet window so the parser does not
inflate it, tries the documented range and the values past it, then restores 0.
"""

from __future__ import annotations

import argparse
import statistics
import time

from probe import Link, hexdump

VALUES = (0, 50, 100, 250, 500, 1000)
OUT_OF_RANGE = (1001, 2000, 65535)


def measure(link: Link, unit: int, samples: int = 8) -> float:
    latencies = []
    for _ in range(samples):
        started = time.perf_counter()
        result = link.transact(bytes((unit, 0x03, 0x00, 0x00, 0x00, 0x01)), quiet_ms=3.0)
        if result.ok:
            latencies.append((time.perf_counter() - started) * 1000.0)
    return statistics.median(latencies) if latencies else float("nan")


def write(link: Link, address: int, value: int, unit: int) -> bytes:
    request = bytes((unit, 0x06)) + address.to_bytes(2, "big") + value.to_bytes(2, "big")
    result = link.transact(request, quiet_ms=3.0)
    return result.response


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    args = parser.parse_args()

    link = Link(args.port, 9600, "N", timeout=2.5)
    unit = args.unit
    try:
        print(f"port {args.port} unit={unit}; 0x00FC starts at "
              f"{link.read_holding(0x00FC, 1, unit=unit).registers()}")
        print("\n| set, ms | read back | answer, ms |")
        print("|---|---|---|")
        for value in VALUES:
            echo = write(link, 0x00FC, value, unit)
            back = link.read_holding(0x00FC, 1, unit=unit).registers()
            latency = measure(link, unit)
            print(f"| {value} | {back} | {latency:.0f} | echo {hexdump(echo) or '<none>'}")

        print("\nvalues past the documented 0..1000:")
        for value in OUT_OF_RANGE:
            echo = write(link, 0x00FC, value, unit)
            back = link.read_holding(0x00FC, 1, unit=unit).registers()
            print(f"  0x{0x00FC:04X} = {value:5d} -> read back {back}, echo {hexdump(echo) or '<none>'}")

        print("\nrestore:", write(link, 0x00FC, 0, unit).hex(" ").upper())
        print("final 0x00FC:", link.read_holding(0x00FC, 1, unit=unit).registers())
    finally:
        link.close()


if __name__ == "__main__":
    main()
