"""Talk to module 3 first, then after each other module, to find what makes it hang."""

from __future__ import annotations

import sys
import time

from probe import Link
from probe2 import precise


def ask(link: Link, unit: int, label: str) -> bool:
    body = bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01])
    started = time.perf_counter()
    rsp, elapsed, error = precise(link, body)
    value = int.from_bytes(rsp[3:5], "big") if not error and len(rsp) >= 5 else None
    print(f"  {label:<34} unit={unit}: {'OK ' + str(value) if not error else error}"
          f"  ({elapsed:.0f} мс)")
    return not error


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port, timeout=2.0)
    try:
        print("=== первое обращение — сразу к модулю 3 ===")
        if not ask(link, 3, "первый кадр после открытия порта"):
            print("  модуль 3 не ответил на первый же кадр")
            return
        block = link.read_holding(0x00F7, 9, unit=3).registers()
        print(f"  блок настроек: {block}")
        print(f"  выходы: {link.read_holding(0x0080, 1, unit=3).registers()}, "
              f"входы: {link.read_holding(0x0090, 1, unit=3).registers()}")

        print()
        print("=== теперь по одному соседу перед обращением к 3 ===")
        for neighbour in (1, 2, 4, 5):
            ask(link, neighbour, f"обращение к {neighbour}")
            if not ask(link, 3, "сразу после него — к 3"):
                print(f"  модуль 3 замолчал после обращения к {neighbour}")
                return
    finally:
        link.close()


if __name__ == "__main__":
    main()
