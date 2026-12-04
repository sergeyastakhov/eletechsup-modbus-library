"""Link settings of the R4D7G04: return time, address range, baud rate, parity, reset.

The script changes settings that only take effect after a power cycle, so it
drives DP832 CH1 (the module supply) itself: output off, wait, output on, wait,
then reopen the port with the expected parameters. Every restore path is
attempted, and the final state is printed.

Usage: python probe_link_settings.py [COM6]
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


def open_link(port: str, baud: int = 9600, parity: str = "N") -> Link:
    return Link(port, baudrate=baud, parity=parity, timeout=1.5)


def read_address(link: Link, unit: int = 0xFF) -> int | None:
    result = link.read_holding(0x00FD, 1, unit=unit)
    words = result.registers()
    return words[0] if words else None


def find_link(port: str, combos: list[tuple[int, str]]) -> tuple[int | None, Link | None]:
    for baud, parity in combos:
        for unit in (1, 2, 64, 248, 0xFF):
            link = open_link(port, baud, parity)
            if read_address(link, unit) is not None:
                return unit, link
            link.close()
    return None, None


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    with Dp800(PSU, "DP832") as psu:
        psu.set_voltage(1, 24.0)
        psu.set_current(1, 0.5)
        psu.output(1, True)

        link = open_link(port)
        try:
            print("=== A. Return time 0x00FC ===")
            for value in (0, 1, 5, 10, 25, 26):
                link.write_register(0x00FC, value)
                time.sleep(0.4)
                stored = link.read_holding(0x00FC, 1).registers()
                times = [link.read_holding(0x0080, 1).elapsed_ms for _ in range(3)]
                print(f"  write {value:2d}: stored {stored} elapsed {[round(t) for t in times]} ms")
            link.write_register(0x00FC, 0)
            time.sleep(0.4)
            print(f"  restored: {link.read_holding(0x00FC, 1).registers()}")

            print("\n=== B. Address 0x00FD: 64 and 248 ===")
            for target in (64, 248):
                link.write_register(0x00FD, target)
                time.sleep(0.5)
                print(f"  wrote address {target}, stored {link.read_holding(0x00FD, 1).registers()}")
                link.close()
                power_cycle(psu)
                unit, found = find_link(port, [(9600, "N")])
                if found is None:
                    print("  no answer after power cycle at 9600 8N1")
                    link = open_link(port)
                    continue
                address = read_address(found, unit)
                print(f"  after power cycle: responded at unit {unit}, address register {address}")
                found.write_register(0x00FD, 1)
                time.sleep(0.5)
                found.close()
                power_cycle(psu)
                link = open_link(port)
                print(f"  restored address: {link.read_holding(0x00FD, 1).registers()}")

            print("\n=== C. Baud rate 0x00FE ===")
            for code, baud in ((4, 19200), (7, 115200), (3, 9600)):
                link.write_register(0x00FE, code)
                time.sleep(0.5)
                print(f"  wrote baud code {code}, stored {link.read_holding(0x00FE, 1).registers()}")
                link.close()
                power_cycle(psu)
                unit, found = find_link(port, [(baud, "N"), (9600, "N")])
                if found is None:
                    print(f"  no answer at {baud} baud")
                else:
                    print(f"  at {baud} baud: unit {unit}, baud register {found.read_holding(0x00FE, 1).registers()}")
                    found.write_register(0x00FE, 3)
                    time.sleep(0.4)
                    found.close()
                power_cycle(psu)
                link = open_link(port)
                print(f"  back at 9600: baud {link.read_holding(0x00FE, 1).registers()}")

            print("\n=== D. Parity 0x00FF ===")
            for code, parity in ((1, "E"), (2, "O"), (0, "N")):
                link.write_register(0x00FF, code)
                time.sleep(0.5)
                print(f"  wrote parity code {code}, stored {link.read_holding(0x00FF, 1).registers()}")
                link.close()
                power_cycle(psu)
                unit, found = find_link(port, [(9600, parity), (9600, "N")])
                if found is None:
                    print(f"  no answer at 9600 8{parity}1")
                else:
                    print(f"  at 8{parity}1: unit {unit}, parity register {found.read_holding(0x00FF, 1).registers()}")
                    found.write_register(0x00FF, 0)
                    time.sleep(0.4)
                    found.close()
                power_cycle(psu)
                link = open_link(port)
                print(f"  back at 8N1: parity {link.read_holding(0x00FF, 1).registers()}")

            print("\n=== E. Factory reset 0x00FB (unit address) ===")
            print(
                "  before: FA",
                link.read_holding(0x00FA, 1).registers(),
                "F6",
                link.read_holding(0x00F6, 1).registers(),
                "F8",
                link.read_holding(0x00F8, 1).registers(),
                "C0",
                link.read_holding(0x00C0, 1).registers(),
            )
            link.write_register(0x00FA, 3)
            link.write_register(0x00F8, 5)
            link.write_register(0x00C0, 1234)
            time.sleep(0.5)
            result = link.write_register(0x00FB, 0)
            print(f"  reset frame to unit {result.request[0]} -> exception {result.exception_code()}")
            time.sleep(1.5)
            link.close()
            power_cycle(psu)
            unit, link = find_link(port, [(9600, "N")])
            if link is None:
                print("  no answer after reset")
            else:
                print(
                    "  after: address",
                    link.read_holding(0x00FD, 1).registers(),
                    "baud",
                    link.read_holding(0x00FE, 1).registers(),
                    "parity",
                    link.read_holding(0x00FF, 1).registers(),
                    "FA",
                    link.read_holding(0x00FA, 1).registers(),
                    "F6",
                    link.read_holding(0x00F6, 1).registers(),
                    "F8",
                    link.read_holding(0x00F8, 1).registers(),
                    "C0",
                    link.read_holding(0x00C0, 1).registers(),
                )
        finally:
            try:
                link.close()
            except Exception:  # noqa: BLE001
                pass


if __name__ == "__main__":
    main()
