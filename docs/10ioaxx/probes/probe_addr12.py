"""Old firmware on addresses 1 and 2: do they survive foreign traffic there?"""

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


def burst(link: Link, unit: int, count: int) -> int:
    errors = 0
    for _ in range(count):
        _rsp, _elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0x80, 0x00, 0x01]))
        if error:
            errors += 1
    return errors


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port, timeout=1.5)
    try:
        print("=== кто где: старая прошивка отвечает ~115 мс, новая ~17 мс ===")
        for unit in (1, 2, 3, 4, 5):
            print(f"  адрес {unit}: {median_time(link, unit)}")

        print()
        print("=== нагрузка чужими кадрами, следим за 1 и 2 ===")
        for neighbour in (3, 4, 5):
            errors = burst(link, neighbour, 50)
            print(f"  50 кадров в адрес {neighbour} (ошибок {errors}): "
                  f"1 -> {ask(link, 1)} | 2 -> {ask(link, 2)}")
        errors = burst(link, 1, 50)
        print(f"  50 кадров в адрес 1 (ошибок {errors}): 2 -> {ask(link, 2)}")
        errors = burst(link, 2, 50)
        print(f"  50 кадров в адрес 2 (ошибок {errors}): 1 -> {ask(link, 1)}")
        errors = burst(link, 3, 200)
        print(f"  200 кадров в адрес 3 (ошибок {errors}): 1 -> {ask(link, 1)} | 2 -> {ask(link, 2)}")
    finally:
        link.close()


if __name__ == "__main__":
    main()
