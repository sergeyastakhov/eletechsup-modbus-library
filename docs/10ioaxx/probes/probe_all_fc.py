"""Function-code stress on every module: which calls it survives, old firmware or new.

Order is gentle to harsh: FC03 (registers), FC01 (coils), FC06 (write register), FC05 (write
coil), FC02 (discrete inputs). Each step is 20 frames with a 5 ms gap.
"""

from __future__ import annotations

import sys
import time

from probe import Link
from probe2 import precise

ADDRESSES = (1, 2, 3, 4, 5)
FRAMES = 20


def ask(link: Link, unit: int) -> str:
    rsp, elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]))
    return "молчит" if error else f"OK ({elapsed:.0f} мс)"


def frame(unit: int, kind: str, index: int) -> bytes:
    if kind == "FC03":
        return bytes([unit, 0x03, 0x00, 0x80, 0x00, 0x01])
    if kind == "FC01":
        return bytes([unit, 0x01, 0x00, 0x00, 0x00, 0x04])
    if kind == "FC02":
        return bytes([unit, 0x02, 0x00, 0x00, 0x00, 0x03])
    if kind == "FC06":
        return bytes([unit, 0x06, 0x00, 0x80, 0x00, 0x00])
    value = b"\xff\x00" if index % 2 == 0 else b"\x00\x00"
    return bytes([unit, 0x05, 0x00, 0x00]) + value


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port, timeout=1.5)
    try:
        for unit in ADDRESSES:
            print(f"=== адрес {unit}: {ask(link, unit)} ===")
            for kind in ("FC03", "FC01", "FC06", "FC05", "FC02"):
                errors = 0
                for index in range(FRAMES):
                    time.sleep(0.005)
                    _rsp, _elapsed, error = precise(link, frame(unit, kind, index))
                    if error:
                        errors += 1
                state = ask(link, unit)
                print(f"  {kind} x{FRAMES}: ошибок {errors}, после -> {state}")
                if state == "молчит":
                    print("  модуль замолчал, перехожу к следующему адресу")
                    break
            else:
                # вернуть реле в выключенное состояние
                precise(link, bytes([unit, 0x05, 0x00, 0x00, 0x00, 0x00]))
                precise(link, bytes([unit, 0x06, 0x00, 0x80, 0x00, 0x00]))
            print()
    finally:
        link.close()


if __name__ == "__main__":
    main()
