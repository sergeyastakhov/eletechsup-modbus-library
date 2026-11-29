"""Which Modbus function code kills the slow firmware: FC01, FC02 or FC03?"""

from __future__ import annotations

import sys
import time

from probe import Link
from probe2 import precise

UNIT = 1
COUNT = 150


def ask(link: Link, unit: int = UNIT) -> str:
    rsp, elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]))
    return "молчит" if error else f"OK ({elapsed:.0f} мс)"


def frames(function: int) -> bytes:
    if function == 0x01:
        return bytes([UNIT, 0x01, 0x00, 0x00, 0x00, 0x04])  # катушки 0..3
    if function == 0x02:
        return bytes([UNIT, 0x02, 0x00, 0x00, 0x00, 0x03])  # три дискретных входа
    return bytes([UNIT, 0x03, 0x00, 0x80, 0x00, 0x01])  # маска реле


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port, timeout=1.5)
    try:
        print(f"=== адрес {UNIT} (старая прошивка): {ask(link)} ===")
        for function in (0x01, 0x02, 0x03):
            print()
            print(f"--- FC{function:02d}, {COUNT} кадров подряд с паузой 5 мс ---")
            errors = 0
            died_at = None
            for index in range(COUNT):
                time.sleep(0.005)
                _rsp, _elapsed, error = precise(link, frames(function))
                if error:
                    errors += 1
                if (index + 1) % 50 == 0:
                    state = ask(link)
                    print(f"    {index + 1:>3} кадров (ошибок {errors}): адрес {UNIT} -> {state}")
                    if state == "молчит":
                        died_at = index + 1
                        break
            if died_at is not None:
                print(f"  адрес {UNIT} замолчал на FC{function:02d} после {died_at} кадров")
                return
    finally:
        link.close()


if __name__ == "__main__":
    main()
