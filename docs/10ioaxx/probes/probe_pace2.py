"""Pacing A/B on the fragile module at address 2: does 100 ms save it, does 5 ms kill it?

Run right after a power cycle. Phase A sends 400 requests to the new-firmware modules with a
100 ms gap; if address 2 survives, phase B repeats it with a 5 ms gap.
"""

from __future__ import annotations

import statistics
import sys
import time

from probe import Link
from probe2 import precise

TARGET = 2
NEIGHBOURS = (3, 4, 5)
ROUNDS = 400


def ask(link: Link, unit: int) -> str:
    rsp, elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]))
    return "молчит" if error else f"OK {int.from_bytes(rsp[3:5], 'big')} ({elapsed:.0f} мс)"


def median_time(link: Link, unit: int, count: int = 3) -> str:
    samples = []
    product = None
    for _ in range(count):
        rsp, elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]))
        if not error and len(rsp) >= 5:
            product = int.from_bytes(rsp[3:5], "big")
            samples.append(elapsed)
    if not samples:
        return "молчит"
    return f"OK {product}, медиана {statistics.median(samples):.0f} мс"


def stream(link: Link, gap_ms: float, rounds: int) -> int | None:
    """Return the request count at which the target went silent, or None if it survived."""
    errors = 0
    for index in range(rounds):
        time.sleep(gap_ms / 1000)
        _rsp, _elapsed, error = precise(
            link, bytes([NEIGHBOURS[index % len(NEIGHBOURS)], 0x03, 0x00, 0x80, 0x00, 0x01])
        )
        if error:
            errors += 1
        if (index + 1) % 50 == 0:
            state = ask(link, TARGET)
            print(f"    {index + 1:>3} запросов (ошибок к соседям {errors}): адрес {TARGET} -> {state}")
            if state == "молчит":
                return index + 1
    return None


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port, timeout=1.5)
    try:
        print("=== кто где (медиана трёх чтений) ===")
        for unit in (1, 2, 3, 4, 5):
            print(f"  адрес {unit}: {median_time(link, unit)}")

        print()
        print("=== фаза A: пауза 100 мс, 400 запросов к соседям ===")
        died_at = stream(link, 100, ROUNDS)
        if died_at is not None:
            print(f"  адрес {TARGET} замолчал после {died_at} запросов при паузе 100 мс")
            return

        print()
        print("=== фаза B: пауза 5 мс, те же 400 запросов ===")
        died_at = stream(link, 5, ROUNDS)
        if died_at is not None:
            print(f"  адрес {TARGET} замолчал после {died_at} запросов при паузе 5 мс")
        else:
            print(f"  адрес {TARGET} пережил обе фазы (800 запросов)")
    finally:
        link.close()


if __name__ == "__main__":
    main()
