"""Address range, baud rate, parity and factory reset of the R4D7G04.

Each setting is written at the address the module currently answers on, then the
supply is cycled and the port reopened with the expected parameters. The script
prints what it sent and what came back, and restores address 1 / 9600 8N1.

Usage: python probe_address_baud.py [COM6]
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
    psu.set_voltage(1, 24.0)
    psu.set_current(1, 0.5)
    psu.output(1, True)
    time.sleep(2.5)


def open_link(baud: int = 9600, parity: str = "N") -> Link:
    return Link("COM6", baudrate=baud, parity=parity, timeout=1.5)


def find(baud: int = 9600, parity: str = "N") -> tuple[int, Link] | tuple[None, None]:
    for unit in (1, 2, 64, 248, 254, 0xFF):
        link = open_link(baud, parity)
        words = link.read_holding(0x00FD, 1, unit=unit).registers()
        if words:
            return unit, link
        link.close()
    return None, None


def main() -> None:
    with Dp800(PSU, "DP832") as psu:
        psu.set_voltage(1, 24.0)
        psu.set_current(1, 0.5)
        psu.output(1, True)

        print("=== Address 0x00FD: 248 ===")
        link = open_link()
        unit = 1
        try:
            before = link.read_holding(0x00FD, 1, unit=unit).registers()
            print(f"  current address {before}")
            result = link.write_register(0x00FD, 248, unit=unit)
            print(f"  write 248: rsp {result.response.hex(' ')} exception {result.exception_code()}")
            time.sleep(0.5)
            print(f"  read at 248: {link.read_holding(0x00FD, 1, unit=248).registers()}")
            print(f"  read at 1: {link.read_holding(0x00FD, 1, unit=1).registers()}")
            link.close()
            power_cycle(psu)
            found, link = find()
            print(f"  after power cycle: unit {found}, address {link.read_holding(0x00FD, 1, unit=found).registers() if found else None}")
            if found:
                link.write_register(0x00FD, 1, unit=found)
                link.close()
                power_cycle(psu)
                link = open_link()
                print(f"  restored: {link.read_holding(0x00FD, 1, unit=1).registers()}")
        finally:
            link.close()

        print("\n=== Baud 0x00FE ===")
        for code, baud in ((4, 19200), (7, 115200), (3, 9600)):
            link = open_link()
            print(f"  write code {code}: {link.write_register(0x00FE, code).response.hex(' ')}")
            time.sleep(0.5)
            print(f"  stored now {link.read_holding(0x00FE, 1).registers()}")
            link.close()
            power_cycle(psu)
            found, link = find(baud)
            if link is None:
                print(f"  no answer at {baud}")
                continue
            print(f"  at {baud}: unit {found}, baud register {link.read_holding(0x00FE, 1, unit=found).registers()}")
            link.write_register(0x00FE, 3, unit=found)
            link.close()
            power_cycle(psu)
            link = open_link()
            print(f"  back at 9600: {link.read_holding(0x00FE, 1).registers()}")
            link.close()

        print("\n=== Parity 0x00FF ===")
        for code, parity in ((1, "E"), (2, "O"), (0, "N")):
            link = open_link()
            print(f"  write code {code}: {link.write_register(0x00FF, code).response.hex(' ')}")
            time.sleep(0.5)
            print(f"  stored now {link.read_holding(0x00FF, 1).registers()}")
            link.close()
            power_cycle(psu)
            found, link = find(9600, parity)
            if link is None:
                print(f"  no answer at 8{parity}1")
                continue
            print(f"  at 8{parity}1: unit {found}, parity register {link.read_holding(0x00FF, 1, unit=found).registers()}")
            link.write_register(0x00FF, 0, unit=found)
            link.close()
            power_cycle(psu)
            link = open_link()
            print(f"  back at 8N1: {link.read_holding(0x00FF, 1).registers()}")
            link.close()

        print("\n=== Factory reset 0x00FB ===")
        link = open_link()
        link.write_register(0x00FA, 3)
        link.write_register(0x00F8, 5)
        link.write_register(0x00C0, 1234)
        time.sleep(0.5)
        print(
            "  before: FA", link.read_holding(0x00FA, 1).registers(),
            "F8", link.read_holding(0x00F8, 1).registers(),
            "C0", link.read_holding(0x00C0, 1).registers(),
        )
        result = link.write_register(0x00FB, 0)
        print(f"  reset to unit 1: rsp {result.response.hex(' ')} exception {result.exception_code()}")
        time.sleep(1.5)
        link.close()
        power_cycle(psu)
        found, link = find()
        if link is None:
            print("  no answer after reset")
            return
        print(
            "  after: address", link.read_holding(0x00FD, 1, unit=found).registers(),
            "baud", link.read_holding(0x00FE, 1, unit=found).registers(),
            "parity", link.read_holding(0x00FF, 1, unit=found).registers(),
            "FA", link.read_holding(0x00FA, 1, unit=found).registers(),
            "F6", link.read_holding(0x00F6, 1, unit=found).registers(),
            "F8", link.read_holding(0x00F8, 1, unit=found).registers(),
            "C0", link.read_holding(0x00C0, 1, unit=found).registers(),
        )
        link.close()


if __name__ == "__main__":
    main()
