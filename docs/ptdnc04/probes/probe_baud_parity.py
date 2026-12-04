"""PTDNC04 baud rate and parity: apply after a power cycle and restore 9600 8N1.

Usage: python probe_baud_parity.py [COM6]
"""

from __future__ import annotations

import sys
import time

from probe import Link

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
from drivers.dp800 import Dp800  # noqa: E402

PSU = "192.168.1.90"


def power_cycle(psu: Dp800) -> None:
    psu.output(1, False)
    time.sleep(3.0)
    psu.set_voltage(1, 12.0)
    psu.set_current(1, 0.1)
    psu.output(1, True)
    time.sleep(2.5)


def read_address(port: str, baud: int, parity: str) -> int | None:
    link = Link(port, baud, parity, timeout=2.0)
    try:
        words = link.read_holding(0x00FD, 1, unit=1).registers()
        return words[0] if words else None
    finally:
        link.close()


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    with Dp800(PSU, "DP832") as psu:
        psu.set_voltage(1, 12.0)
        psu.set_current(1, 0.1)
        psu.output(1, True)
        link = Link(port, timeout=2.0)
        try:
            print(f"start 9600 8N1: {link.read_holding(0x00FD, 1, unit=1).registers()}")

            print("\n=== Baud ===")
            for code, baud in ((4, 19200), (7, 115200)):
                result = link.write_register(0x00FE, code, unit=1)
                print(f"  write code {code}: {result.error or 'ok'}")
                link.close()
                power_cycle(psu)
                found = read_address(port, baud, "N")
                print(f"  at {baud}: {found}")
                if found is not None:
                    restore = Link(port, baud, "N", timeout=2.0)
                    restore.write_register(0x00FE, 3, unit=1)
                    restore.close()
                power_cycle(psu)
                link = Link(port, timeout=2.0)
                print(f"  back at 9600: {link.read_holding(0x00FD, 1, unit=1).registers()}")

            print("\n=== Parity ===")
            for code, parity in ((1, "E"), (2, "O")):
                result = link.write_register(0x00FF, code, unit=1)
                print(f"  write code {code}: {result.error or 'ok'}")
                link.close()
                power_cycle(psu)
                found = read_address(port, 9600, parity)
                print(f"  at 8{parity}1: {found}")
                if found is not None:
                    restore = Link(port, 9600, parity, timeout=2.0)
                    restore.write_register(0x00FF, 0, unit=1)
                    restore.close()
                power_cycle(psu)
                link = Link(port, timeout=2.0)
                print(f"  back at 8N1: {link.read_holding(0x00FD, 1, unit=1).registers()}")
        finally:
            link.close()


if __name__ == "__main__":
    main()
