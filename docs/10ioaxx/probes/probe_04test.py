"""Tests on the 4-channel module with jumper relay 3 -> IN1 (address 5, new firmware).

Relay numbering is 1-based; coil/bit indexes are 0-based: relay 3 = coil 2, IN1 = bit 0,
relay 1 = coil 0, relay 2 = coil 1, relay 4 = coil 3.
"""

from __future__ import annotations

import sys
import time

from probe import Link, hexdump
from probe2 import precise

UNIT = 5
GENERATOR = 2  # relay 3
INPUT_BIT = 0  # IN1
TARGET = 0  # relay 1


def rw(link: Link, address: int) -> int | None:
    words = link.read_holding(address, 1, unit=UNIT).registers()
    return words[0] if words else None


def relay(link: Link, channel: int, on: bool) -> None:
    value = b"\xff\x00" if on else b"\x00\x00"
    precise(link, bytes([UNIT, 0x05, 0x00, channel]) + value)


def relation(link: Link, mode: int) -> str:
    _rsp, _elapsed, error = precise(link, bytes([UNIT, 0x06, 0x00, 0xFA, 0x00, mode]))
    return error or "ok"


def all_off(link: Link) -> None:
    for channel in range(4):
        relay(link, channel, False)
    time.sleep(0.1)


def show(link: Link, label: str) -> tuple[int, int]:
    do = rw(link, 0x0080) or 0
    di = rw(link, 0x0090) or 0
    print(f"    {label:<34} DO=0x{do:04X} DI=0x{di:04X}")
    return do, di


def pulse(link: Link, label: str, hold_ms: int = 60) -> None:
    print(f"  -- импульс на входе 1 ({label}) --")
    relay(link, GENERATOR, True)
    time.sleep(hold_ms / 1000)
    show(link, "вход замкнут")
    relay(link, GENERATOR, False)
    time.sleep(0.1)
    show(link, "вход разомкнут")


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port, timeout=1.0)
    try:
        print("=== 0. проверка перемычки: реле 3 -> вход 1 ===")
        print("  режим 0:", relation(link, 0))
        all_off(link)
        show(link, "все реле выключены")
        relay(link, GENERATOR, True)
        time.sleep(0.15)
        show(link, "реле 3 замкнуто (ждём DI бит 0)")
        relay(link, GENERATOR, False)
        time.sleep(0.1)
        show(link, "реле 3 разомкнуто")

        print()
        print("=== 1. контроль: режим 0, реле 1, 2, 4 включены ===")
        relation(link, 0)
        all_off(link)
        for channel in (0, 1, 3):
            relay(link, channel, True)
        show(link, "реле 1, 2, 4 включены")
        pulse(link, "режим 0")
        all_off(link)

        print()
        print("=== 2. режим 4 (блокировка по двум каналам): пара (1,2) ===")
        print("  режим 4:", relation(link, 4))
        all_off(link)
        for channel in (0, 1, 3):
            relay(link, channel, True)
        show(link, "реле 1, 2, 4 включены")
        pulse(link, "режим 4")
        all_off(link)

        print()
        print("=== 3. режим 2 (блокировка всех): реле 2 и 4 включены ===")
        print("  режим 2:", relation(link, 2))
        all_off(link)
        for channel in (1, 3):
            relay(link, channel, True)
        show(link, "реле 2 и 4 включены")
        pulse(link, "режим 2")
        all_off(link)

        print()
        print("=== 4. режим 3 (кратковременное включение): длительность ===")
        print("  режим 3:", relation(link, 3))
        all_off(link)
        relay(link, GENERATOR, True)
        time.sleep(0.06)
        relay(link, GENERATOR, False)
        started = time.perf_counter()
        transitions = []
        previous = 0
        while time.perf_counter() - started < 2.0:
            mask = rw(link, 0x0080) or 0
            bit = (mask >> TARGET) & 1
            if bit != previous:
                transitions.append((round(time.perf_counter() - started, 3), bit))
                previous = bit
        print("  переходы реле 1 после снятия импульса:", transitions)

        print()
        print("=== 5. восстановление ===")
        print("  режим 0:", relation(link, 0))
        all_off(link)
        show(link, "итоговое состояние")
    finally:
        link.close()


if __name__ == "__main__":
    main()
