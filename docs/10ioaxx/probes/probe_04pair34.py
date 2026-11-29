"""Pair (3,4) on the 4-channel module: jumper relay 1 -> IN3 (address 5).

Relay 1 = coil 0, IN3 = bit 2, relay 3 = bit 2, relay 4 = bit 3.
"""

from __future__ import annotations

import sys
import time

from probe import Link
from probe2 import precise

UNIT = 5
GEN = 0  # реле 1 — генератор
INPUT_BIT = 2  # IN3
TARGET = 2  # реле 3 — «свой» выход для входа 3
PARTNER = 3  # реле 4 — парный выход


def rw(link: Link, address: int) -> int | None:
    words = link.read_holding(address, 1, unit=UNIT).registers()
    return words[0] if words else None


def relay(link: Link, channel: int, on: bool) -> None:
    precise(link, bytes([UNIT, 0x05, 0x00, channel]) + (b"\xff\x00" if on else b"\x00\x00"))


def mode(link: Link, value: int) -> str:
    _rsp, _elapsed, error = precise(link, bytes([UNIT, 0x06, 0x00, 0xFA, 0x00, value]))
    return error or "ok"


def all_off(link: Link) -> None:
    for channel in range(4):
        relay(link, channel, False)
    time.sleep(0.1)


def show(link: Link, label: str) -> int:
    do = rw(link, 0x0080) or 0
    di = rw(link, 0x0090) or 0
    print(f"    {label:<40} DO=0x{do:04X} DI=0x{di:04X}")
    return do


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port, timeout=1.0)
    try:
        print("=== 0. проверка перемычки: реле 1 -> вход 3 ===")
        print("  режим 0:", mode(link, 0))
        all_off(link)
        show(link, "все реле выключены")
        relay(link, GEN, True)
        time.sleep(0.15)
        show(link, "реле 1 замкнуто (ждём DI бит 2)")
        relay(link, GEN, False)
        time.sleep(0.1)
        show(link, "реле 1 разомкнуто")

        print()
        print("=== 1. режим 4: реле 2, 3, 4 включены ===")
        print("  режим 4:", mode(link, 4))
        all_off(link)
        for channel in (1, 2, 3):
            relay(link, channel, True)
        time.sleep(0.1)
        show(link, "старт")
        relay(link, GEN, True)
        time.sleep(0.15)
        show(link, "вход 3 замкнут")
        relay(link, GEN, False)
        time.sleep(0.15)
        show(link, "вход 3 разомкнут")

        print()
        print("=== 2. режим 4: реле 3 выключено, реле 2 и 4 включены ===")
        all_off(link)
        for channel in (1, 3):
            relay(link, channel, True)
        time.sleep(0.1)
        show(link, "старт")
        relay(link, GEN, True)
        time.sleep(0.15)
        show(link, "вход 3 замкнут")
        relay(link, GEN, False)
        time.sleep(0.15)
        show(link, "вход 3 разомкнут")

        print()
        print("=== 3. режим 3: длительность на канале 3 ===")
        print("  режим 3:", mode(link, 3))
        all_off(link)
        show(link, "старт")
        relay(link, GEN, True)
        time.sleep(0.06)
        relay(link, GEN, False)
        started = time.perf_counter()
        transitions = []
        previous = 0
        while time.perf_counter() - started < 1.5:
            mask = rw(link, 0x0080) or 0
            bit = (mask >> TARGET) & 1
            if bit != previous:
                transitions.append((round(time.perf_counter() - started, 3), bit))
                previous = bit
        print("    переходы реле 3:", transitions)

        print()
        print("=== 4. восстановление ===")
        print("  режим 0:", mode(link, 0))
        all_off(link)
        show(link, "итог")
    finally:
        link.close()


if __name__ == "__main__":
    main()
