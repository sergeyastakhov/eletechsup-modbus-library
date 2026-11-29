"""FC02 on the second slow module: does the read count matter?"""

from __future__ import annotations

import sys
import time

from probe import Link
from probe2 import precise

UNIT = 2


def ask(link: Link) -> str:
    rsp, elapsed, error = precise(link, bytes([UNIT, 0x03, 0x00, 0xF7, 0x00, 0x01]))
    return "молчит" if error else f"OK ({elapsed:.0f} мс)"


def read_inputs(link: Link, count: int) -> tuple[int, int]:
    errors = 0
    answered = 0
    for _ in range(30):
        time.sleep(0.005)
        _rsp, _elapsed, error = precise(link, bytes([UNIT, 0x02, 0x00, 0x00, 0x00, count]))
        if error:
            errors += 1
        else:
            answered += 1
    return answered, errors


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port, timeout=1.5)
    try:
        print(f"=== адрес {UNIT}: {ask(link)} ===")

        for count in (1, 3, 4):
            answered, errors = read_inputs(link, count)
            print(f"  FC02, count={count}, 30 кадров: ответов {answered}, ошибок {errors} | "
                  f"после: {ask(link)}")
            if errors:
                break
    finally:
        link.close()


if __name__ == "__main__":
    main()
