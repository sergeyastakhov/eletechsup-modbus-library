"""Slow scan 1..63: a late answer still counts, so slow units are not missed."""

from __future__ import annotations

import sys
import time

from probe import Link


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port, timeout=0.6)
    found = []
    try:
        for unit in range(1, 64):
            started = time.perf_counter()
            result = link.read_holding(0x00F7, 1, unit=unit)
            elapsed = (time.perf_counter() - started) * 1000
            if result.ok:
                product = result.registers()
                block = link.read_holding(0x00F7, 9, unit=unit).registers()
                relation = block[3] if len(block) == 9 else None
                print(f"  адрес {unit:>2}: product={product}, relation={relation}, ответ за {elapsed:5.0f} мс")
                found.append(unit)
        print(f"ответили: {len(found)} -> {found}")
    finally:
        link.close()


if __name__ == "__main__":
    main()
