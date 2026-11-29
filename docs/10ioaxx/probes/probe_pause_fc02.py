"""Does a longer pause save the fragile module from FC02 reads?

Order: 100 ms, then 300 ms, then 5 ms as the control. Each step is 50 FC02 frames (three
discrete inputs, like the Home Assistant config that used to hang).
"""

from __future__ import annotations

import sys
import time

from probe import Link
from probe2 import precise

UNIT = 1
FRAMES = 50
STEPS = ((100, "пауза 100 мс"), (300, "пауза 300 мс"), (5, "пауза 5 мс (контроль)"))


def ask(link: Link) -> str:
    rsp, elapsed, error = precise(link, bytes([UNIT, 0x03, 0x00, 0xF7, 0x00, 0x01]))
    return "молчит" if error else f"OK ({elapsed:.0f} мс)"


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port, timeout=1.5)
    try:
        print(f"=== адрес {UNIT}: {ask(link)} ===")
        for gap_ms, label in STEPS:
            print()
            print(f"--- FC02 x{FRAMES} кадров, {label} ---")
            errors = 0
            for index in range(FRAMES):
                time.sleep(gap_ms / 1000)
                _rsp, _elapsed, error = precise(link, bytes([UNIT, 0x02, 0x00, 0x00, 0x00, 0x03]))
                if error:
                    errors += 1
                if (index + 1) % 10 == 0:
                    print(f"    {index + 1:>3} кадров (ошибок {errors}): адрес {UNIT} -> {ask(link)}")
            state = ask(link)
            print(f"  итог после {label}: {state}")
            if state == "молчит":
                print("  дальше проверять нечего: модуль нужно перезапустить по питанию")
                return
    finally:
        link.close()


if __name__ == "__main__":
    main()
