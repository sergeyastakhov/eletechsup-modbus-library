"""Address 2 (old firmware): does it die from its own traffic or only from foreign frames?"""

from __future__ import annotations

import sys

from probe import Link
from probe2 import precise


def ask(link: Link, unit: int) -> str:
    rsp, elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]))
    return "молчит" if error else f"OK {int.from_bytes(rsp[3:5], 'big')} ({elapsed:.0f} мс)"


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
        print("=== адрес 2 (старая прошивка): первый кадр ===")
        print("  ", ask(link, 2))

        print()
        print("=== свои кадры: только к адресу 2 ===")
        for total in (10, 50, 100):
            errors = burst(link, 2, total)
            print(f"  +{total:>3} своих кадров (ошибок {errors}): адрес 2 -> {ask(link, 2)}")

        print()
        print("=== чужие кадры: к адресу 3 ===")
        for total in (5, 10, 20, 50):
            errors = burst(link, 3, total)
            print(f"  +{total:>3} чужих кадров (ошибок {errors}): адрес 2 -> {ask(link, 2)}")

        print()
        print("=== контроль: адрес 1 (та же старая прошивка) ===")
        print("  ", ask(link, 1))
        errors = burst(link, 1, 100)
        print(f"  +100 своих кадров (ошибок {errors}): адрес 1 -> {ask(link, 1)}")
        errors = burst(link, 3, 50)
        print(f"  +50 чужих кадров (ошибок {errors}): адрес 1 -> {ask(link, 1)}")
    finally:
        link.close()


if __name__ == "__main__":
    main()
