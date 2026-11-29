"""Reproduce the module-3 hang on the lab power supply."""

from __future__ import annotations

import statistics
import sys
import time

from probe import Link
from probe2 import precise

ADDRESSES = (1, 2, 3, 4, 5)


def ask(link: Link, unit: int) -> str:
    rsp, elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]))
    if error:
        return f"молчит ({error})"
    return f"OK {int.from_bytes(rsp[3:5], 'big')} за {elapsed:.0f} мс"


def burst(link: Link, unit: int, count: int) -> tuple[int, float]:
    errors = 0
    samples = []
    for _ in range(count):
        _rsp, elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0x80, 0x00, 0x01]))
        if error:
            errors += 1
        else:
            samples.append(elapsed)
    return errors, statistics.median(samples) if samples else 0.0


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port, timeout=1.0)
    try:
        print("=== исходное состояние ===")
        for unit in ADDRESSES:
            print(f"  адрес {unit}: {ask(link, unit)}")

        print()
        print("=== та же последовательность, что вешала модуль 3: по 50 чтений на адрес ===")
        for unit in ADDRESSES:
            errors, median = burst(link, unit, 50)
            print(f"  адрес {unit}: {errors}/50 ошибок, медиана {median:.0f} мс | "
                  f"модуль 3 после: {ask(link, 3)}")

        print()
        print("=== усиленная нагрузка на соседей, модуль 3 под наблюдением ===")
        for round_index in range(4):
            for unit in (1, 2, 4, 5):
                burst(link, unit, 50)
            print(f"  после {200 * (round_index + 1)} запросов к соседям: модуль 3 -> {ask(link, 3)}")
    finally:
        link.close()


if __name__ == "__main__":
    main()
