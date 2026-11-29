"""Does a slower inter-frame pace save the old firmware from hanging?

Phase 1 posts 600 requests to the new-firmware modules with a 100 ms gap.
Phase 2 does the same with the 5 ms gap. The old-firmware modules at 1 and 2 overhear all of
it and are checked every 100 requests.
"""

from __future__ import annotations

import sys
import time

from probe import Link
from probe2 import precise

OLD = (1, 2)
NEW = (3, 4, 5)
ROUNDS = 600


def ask(link: Link, unit: int) -> str:
    rsp, elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]))
    return "молчит" if error else f"OK ({elapsed:.0f} мс)"


def stream(link: Link, gap_ms: float, rounds: int) -> None:
    errors = 0
    for index in range(rounds):
        target = NEW[index % len(NEW)]
        time.sleep(gap_ms / 1000)
        _rsp, _elapsed, error = precise(link, bytes([target, 0x03, 0x00, 0x80, 0x00, 0x01]))
        if error:
            errors += 1
        if (index + 1) % 100 == 0:
            print(f"    {index + 1:>3} запросов (ошибок {errors}): "
                  f"1 -> {ask(link, 1)} | 2 -> {ask(link, 2)}")


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port, timeout=1.5)
    try:
        print("=== исходно ===")
        for unit in OLD + NEW:
            print(f"  адрес {unit}: {ask(link, unit)}")

        print()
        print("=== фаза 1: пауза 100 мс, поток к адресам 3, 4, 5 ===")
        stream(link, 100, ROUNDS)

        print()
        print("=== фаза 2: пауза 5 мс, тот же поток ===")
        stream(link, 5, ROUNDS)

        print()
        print("=== итог ===")
        for unit in OLD:
            print(f"  адрес {unit}: {ask(link, unit)}")
    finally:
        link.close()


if __name__ == "__main__":
    main()
