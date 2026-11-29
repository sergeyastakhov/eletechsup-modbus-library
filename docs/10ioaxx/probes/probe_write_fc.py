"""Do the write functions hang the slow firmware: FC06 (register) and FC05 (coil)?"""

from __future__ import annotations

import sys
import time

from probe import Link
from probe2 import precise

UNIT = 1
FRAMES = 50


def ask(link: Link) -> str:
    rsp, elapsed, error = precise(link, bytes([UNIT, 0x03, 0x00, 0xF7, 0x00, 0x01]))
    return "молчит" if error else f"OK ({elapsed:.0f} мс)"


def frame_for(step: int, index: int) -> bytes:
    if step == 0:  # FC06: запись той же маски реле, что уже стоит
        return bytes([UNIT, 0x06, 0x00, 0x80, 0x00, 0x00])
    if step == 1:  # FC05: катушка 0, вкл/выкл по очереди
        value = b"\xff\x00" if index % 2 == 0 else b"\x00\x00"
        return bytes([UNIT, 0x05, 0x00, 0x00]) + value
    return bytes([UNIT, 0x03, 0x00, 0x80, 0x00, 0x01])  # FC03 контроль


STEPS = ((0, "FC06 запись регистра 0x0080"), (1, "FC05 запись катушки 0"), (2, "FC03 чтение (контроль)"))


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port, timeout=1.5)
    try:
        print(f"=== адрес {UNIT}: {ask(link)} ===")
        for step, label in STEPS:
            print()
            print(f"--- {label}, {FRAMES} кадров, пауза 5 мс ---")
            errors = 0
            for index in range(FRAMES):
                time.sleep(0.005)
                _rsp, _elapsed, error = precise(link, frame_for(step, index))
                if error:
                    errors += 1
                if (index + 1) % 10 == 0:
                    print(f"    {index + 1:>3} кадров (ошибок {errors}): адрес {UNIT} -> {ask(link)}")
            state = ask(link)
            print(f"  итог: {state}")
            if state == "молчит":
                print("  дальше проверять нечего: нужен перезапуск питания")
                return

        print()
        print("=== возврат реле в выключенное состояние ===")
        precise(link, bytes([UNIT, 0x05, 0x00, 0x00, 0x00, 0x00]))
        print("  выходы:", link.read_holding(0x0080, 1, unit=UNIT).registers())
    finally:
        link.close()


if __name__ == "__main__":
    main()
