"""A/B test after swapping the DIP addresses of the two 10IOA04 modules."""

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
    for _ in range(count):
        rsp, elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]))
        if not error:
            samples.append(elapsed)
    if not samples:
        return "молчит"
    product = int.from_bytes(rsp[3:5], "big")
    return f"OK {product}, медиана {statistics.median(samples):.0f} мс из {count}"


def burst(link: Link, unit: int, count: int) -> int:
    errors = 0
    for _ in range(count):
        _rsp, _elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0x80, 0x00, 0x01]))
        if error:
            errors += 1
    return errors


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port, timeout=1.0)
    try:
        print("=== после перестановки DIP-переключателей ===")
        for unit in (1, 2, 3, 4, 5):
            print(f"  адрес {unit}: {median_time(link, unit)}")

        print()
        print("=== нагрузка на соседей ===")
        for stage, unit, count in (
            ("50 к адресу 1", 1, 50),
            ("50 к адресу 2", 2, 50),
            ("200 к адресу 5", 5, 200),
            ("200 к адресу 1", 1, 200),
        ):
            errors = burst(link, unit, count)
            print(f"  {stage} (ошибок {errors}): адрес 3 -> {ask(link, 3)} | адрес 4 -> {ask(link, 4)}")
    finally:
        link.close()


if __name__ == "__main__":
    main()
