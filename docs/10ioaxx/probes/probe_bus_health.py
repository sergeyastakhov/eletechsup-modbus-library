"""Per-address reliability on the shared bus, plus a focused factory-reset check."""

from __future__ import annotations

import sys
import time

from probe import Link, hexdump
from probe2 import precise


def rw(link: Link, address: int, unit: int) -> int | None:
    words = link.read_holding(address, 1, unit=unit).registers()
    return words[0] if words else None


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port, timeout=0.4)
    try:
        print("=== надёжность шины: 100 чтений Product ID на адрес ===")
        for unit in (1, 2, 4, 5):
            failures = 0
            started = time.perf_counter()
            for _ in range(100):
                if not link.read_holding(0x00F7, 1, unit=unit).ok:
                    failures += 1
            span = time.perf_counter() - started
            print(f"  адрес {unit}: {failures}/100 ошибок, {span / 100 * 1000:.1f} мс на запрос")

        print()
        print("=== сброс на адресе 4: что происходит с регистром режима ===")
        print("  relation до:", rw(link, 0x00FA, 4))
        rsp, _elapsed, error = precise(link, bytes([4, 0x06, 0x00, 0xFB, 0x00, 0x00]))
        print(f"  запись сброса: {hexdump(rsp) if rsp else '-'} ({error or 'ok'})")
        for delay in (0.2, 0.5, 1.0, 2.0):
            time.sleep(delay)
            print(f"  через +{delay*1000:.0f} мс: relation={rw(link, 0x00FA, 4)}, "
                  f"return_time={rw(link, 0x00FC, 4)}, auto_report={rw(link, 0x00F8, 4)}")
        print("  пробую записать режим 0 напрямую")
        rsp, _elapsed, error = precise(link, bytes([4, 0x06, 0x00, 0xFA, 0x00, 0x00]))
        print(f"  запись: {hexdump(rsp) if rsp else '-'} ({error or 'ok'}), relation={rw(link, 0x00FA, 4)}")

        print()
        print("=== сброс на адресе 5 для сравнения ===")
        print("  relation до:", rw(link, 0x00FA, 5))
        precise(link, bytes([5, 0x06, 0x00, 0xFA, 0x00, 0x03]))
        print("  поставил 3, читаю:", rw(link, 0x00FA, 5))
        rsp, _elapsed, error = precise(link, bytes([5, 0x06, 0x00, 0xFB, 0x00, 0x00]))
        print(f"  запись сброса: {hexdump(rsp) if rsp else '-'} ({error or 'ok'})")
        time.sleep(0.6)
        print("  после сброса:", rw(link, 0x00FA, 5))
    finally:
        link.close()


if __name__ == "__main__":
    main()
