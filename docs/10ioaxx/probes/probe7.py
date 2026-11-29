"""Failure-rate experiment: reads only, switching writes, static writes, and gaps."""

from __future__ import annotations

import sys
import time

from probe import Link, hexdump
from probe2 import precise

UNIT = 1
READ_A = bytes([UNIT, 0x03, 0x00, 0x80, 0x00, 0x01])
READ_B = bytes([UNIT, 0x03, 0x00, 0x90, 0x00, 0x01])
COIL_ON = bytes([UNIT, 0x05, 0x00, 0x07, 0xFF, 0x00])
COIL_OFF = bytes([UNIT, 0x05, 0x00, 0x07, 0x00, 0x00])


def series(link: Link, bodies: tuple[bytes, ...], count: int, gap_ms: float, label: str) -> None:
    errors = 0
    details = []
    for index in range(count):
        if gap_ms:
            time.sleep(gap_ms / 1000)
        response, _elapsed, error = precise(link, bodies[index % len(bodies)])
        if error:
            errors += 1
            if len(details) < 3:
                details.append(f"{error}: {hexdump(response)}")
    print(f"  {label:<44} {errors:>2}/{count} failed  {details}")


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port)
    try:
        for round_index in range(2):
            print(f"--- round {round_index + 1} ---")
            series(link, (READ_A, READ_B), 400, 0, "reads only, 0 ms gap")
            series(link, (READ_A, READ_B), 400, 20, "reads only, 20 ms gap")
            series(link, (COIL_ON, COIL_OFF), 400, 0, "coil switching writes, 0 ms gap")
            series(link, (COIL_ON,), 400, 0, "coil writes, no switching, 0 ms gap")
            series(link, (READ_A, COIL_ON, READ_B, COIL_OFF), 400, 0, "mixed read/write, 0 ms gap")
            precise(link, COIL_OFF)
    finally:
        print("final DO:", link.read_holding(0x0080).registers())
        link.close()


if __name__ == "__main__":
    main()
