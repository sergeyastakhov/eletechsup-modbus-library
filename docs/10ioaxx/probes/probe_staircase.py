"""Find what exactly silences the fragile module: staircase of foreign frames, wrong baud, scan.

Start it right after a power cycle: it must be able to read address 3 on the first frame.
"""

from __future__ import annotations

import sys
import time

from probe import Link
from probe2 import precise


def ask(link: Link, unit: int) -> str:
    rsp, elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]))
    return "молчит" if error else f"OK {int.from_bytes(rsp[3:5], 'big')} ({elapsed:.0f} мс)"


def burst(link: Link, unit: int, count: int) -> None:
    for _ in range(count):
        precise(link, bytes([unit, 0x03, 0x00, 0x80, 0x00, 0x01]))


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port, timeout=1.0)
    try:
        print("=== первый кадр после включения — к адресу 3 ===")
        first = ask(link, 3)
        print("  ", first)
        if first == "молчит":
            print("  модуль не ответил сразу после включения — опыт не имеет смысла")
            return

        print()
        print("=== ступенчатая нагрузка чужими кадрами (адрес 1), проверка 3 после каждой ступени ===")
        for count in (1, 2, 5, 10, 20, 50):
            burst(link, 1, count)
            state = ask(link, 3)
            print(f"  +{count:>2} чужих кадров: адрес 3 -> {state}")
            if state == "молчит":
                print(f"  порог: модуль замолчал после {count} чужих кадров")
                return

        print()
        print("=== один кадр на неправильной скорости (4800 бод) в адрес 3 ===")
        import serial

        slow = serial.Serial(port, 4800, bytesize=8, parity="N", stopbits=1, timeout=0.3)
        slow.write(bytes([3, 0x03, 0x00, 0xF7, 0x00, 0x01]))
        slow.flush()
        time.sleep(0.3)
        slow.close()
        time.sleep(0.2)
        print("  адрес 3 после кадра на 4800 ->", ask(link, 3))
        if ask(link, 3) == "молчит":
            return

        print()
        print("=== полное сканирование адресов 1..63 ===")
        answered = []
        for unit in range(1, 64):
            if link.read_holding(0x00F7, 1, unit=unit).ok:
                answered.append(unit)
        print("  ответили:", answered)
        print("  адрес 3 после скана ->", ask(link, 3))
    finally:
        link.close()


if __name__ == "__main__":
    main()
