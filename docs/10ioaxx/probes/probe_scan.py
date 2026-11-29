"""Scan the bus for answering units and report what is where."""

from __future__ import annotations

import sys

from probe import Link

NAMES = ["product_id", "auto_report", "f9", "relation", "reset",
         "return_time", "address", "baud", "parity"]


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port, timeout=0.15)
    found = []
    try:
        for unit in range(1, 64):
            response = link.read_holding(0x00F7, 1, unit=unit)
            if not response.ok:
                continue
            block = link.read_holding(0x00F7, 9, unit=unit).registers()
            described = ", ".join(
                f"{name}={value}" for name, value in zip(NAMES, block)
            ) if block else "блок не прочитан"
            print(f"  адрес {unit:>2}: product={response.registers()} | {described}")
            found.append(unit)
        print(f"ответили: {len(found)} -> {found}")
    finally:
        link.close()


if __name__ == "__main__":
    main()
