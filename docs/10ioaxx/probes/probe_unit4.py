"""What is different about the slow unit at address 4, compared with unit 5 as a control."""

from __future__ import annotations

import statistics
import sys
import time

from probe import Link, hexdump
from probe2 import precise


def rw(link: Link, address: int, unit: int) -> int | None:
    words = link.read_holding(address, 1, unit=unit).registers()
    return words[0] if words else None


def write(link: Link, address: int, value: int, unit: int) -> str:
    rsp, _elapsed, error = precise(
        link, bytes([unit, 0x06]) + address.to_bytes(2, "big") + value.to_bytes(2, "big")
    )
    return f"{hexdump(rsp) if rsp else '-'} ({error or 'ok'})"


def timings(link: Link, unit: int) -> None:
    for label, body in (
        ("1 регистр 0x00F7", bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01])),
        ("1 регистр 0x0080", bytes([unit, 0x03, 0x00, 0x80, 0x00, 0x01])),
        ("9 регистров", bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x09])),
        ("катушки FC01", bytes([unit, 0x01, 0x00, 0x00, 0x00, 0x08])),
        ("входы FC02", bytes([unit, 0x02, 0x00, 0x00, 0x00, 0x08])),
    ):
        samples = []
        for _ in range(10):
            _rsp, elapsed, error = precise(link, body)
            if not error:
                samples.append(elapsed)
            time.sleep(0.05)
        if samples:
            print(f"    {label:<18} медиана {statistics.median(samples):6.1f} мс")
        else:
            print(f"    {label:<18} не ответил")


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port, timeout=0.6)
    try:
        for unit in (5, 4):
            print(f"=== адрес {unit} ===")
            timings(link, unit)

            print("  запись задержки ответа 0x00FC:")
            for value in (1, 5, 100):
                echo = write(link, 0x00FC, value, unit)
                time.sleep(0.1)
                print(f"    просили {value:>3} -> эхо {echo}, читается {rw(link, 0x00FC, unit)}")

            print("  запись автоотчёта 0x00F8 = 2:", write(link, 0x00F8, 2, unit),
                  "-> читается", rw(link, 0x00F8, unit))
            print("  запись режима 0x00FA = 4:", write(link, 0x00FA, 4, unit),
                  "-> читается", rw(link, 0x00FA, unit))
            print("  запись в 0x0090 = 1:", write(link, 0x0090, 1, unit),
                  "-> читается", rw(link, 0x0090, unit))
            print("  чтение 0x00F9:", rw(link, 0x00F9, unit))
            print("  сброс:", write(link, 0x00FB, 0, unit))
            time.sleep(0.6)
            print("  после сброса: relation=", rw(link, 0x00FA, unit),
                  "auto_report=", rw(link, 0x00F8, unit),
                  "return_time=", rw(link, 0x00FC, unit))
            print()
    finally:
        link.close()


if __name__ == "__main__":
    main()
