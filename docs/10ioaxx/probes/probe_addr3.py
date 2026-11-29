"""After swapping addresses 3 and 5: which firmware hangs under neighbour traffic now."""

from __future__ import annotations

import statistics
import sys

from probe import Link
from probe2 import precise


def ask(link: Link, unit: int) -> str:
    rsp, elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]))
    return "молчит" if error else f"OK {int.from_bytes(rsp[3:5], 'big')} ({elapsed:.0f} мс)"


def median_time(link: Link, unit: int, count: int = 5) -> str:
    samples = []
    product = None
    for _ in range(count):
        rsp, elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]))
        if not error:
            product = int.from_bytes(rsp[3:5], "big")
            samples.append(elapsed)
    if not samples:
        return "молчит"
    return f"OK {product}, медиана {statistics.median(samples):.0f} мс"


def burst(link: Link, unit: int, count: int) -> None:
    for _ in range(count):
        precise(link, bytes([unit, 0x03, 0x00, 0x80, 0x00, 0x01]))


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port, timeout=1.0)
    try:
        print("=== кто где: время ответа различает прошивки (быстрая ~17 мс, медленная ~110 мс) ===")
        for unit in (1, 2, 3, 4, 5):
            print(f"  адрес {unit}: {median_time(link, unit)}")

        print()
        print("=== нагрузка чужими кадрами, после каждой ступени проверяем 3, 4 и 5 ===")
        for neighbour in (1, 2, 4, 5):
            for count in (5, 20, 50):
                burst(link, neighbour, count)
                print(f"  +{count:>2} кадров в адрес {neighbour}: "
                      f"3 -> {ask(link, 3)} | 4 -> {ask(link, 4)} | 5 -> {ask(link, 5)}")
    finally:
        link.close()


if __name__ == "__main__":
    main()
