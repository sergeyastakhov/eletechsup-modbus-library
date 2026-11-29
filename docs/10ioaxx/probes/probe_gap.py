"""Mixed polling with different idle gaps between transactions."""

from __future__ import annotations

import sys
import time

from probe import Link
from probe2 import precise

ADDRESSES = (1, 2, 4, 5)
REGISTERS = (0x0080, 0x0090)


def run(link: Link, gap_ms: float, rounds: int) -> tuple[int, dict[int, int], int]:
    errors = 0
    by_unit = {unit: 0 for unit in ADDRESSES}
    total = 0
    for _round in range(rounds):
        for unit in ADDRESSES:
            for address in REGISTERS:
                body = bytes([unit, 0x03]) + address.to_bytes(2, "big") + (1).to_bytes(2, "big")
                if gap_ms:
                    time.sleep(gap_ms / 1000)
                _rsp, _elapsed, error = precise(link, body)
                total += 1
                if error:
                    errors += 1
                    by_unit[unit] += 1
    return errors, by_unit, total


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port, timeout=0.8)
    try:
        for gap_ms in (0, 5, 10, 20, 50, 100):
            errors, by_unit, total = run(link, gap_ms, 10)
            print(f"  пауза {gap_ms:>3} мс: {errors:>2}/{total} ошибок, по адресам {by_unit}")
    finally:
        link.close()


if __name__ == "__main__":
    main()
