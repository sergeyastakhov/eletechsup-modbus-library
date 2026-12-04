"""PT21A01 link settings: address, baud rate, parity and return time.

The calibration is not touched. Power cycles are driven through DP832 CH1.
Every change is restored; the module is left at address 1, 9600 8N1.

Usage: python probe_link.py [COM6]
"""

from __future__ import annotations

import sys
import time

from probe import Link, hexdump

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


def open_link(port: str, baud: int = 9600, parity: str = "N") -> Link:
    return Link(port, baud, parity, timeout=2.5)


def read_address(link: Link, unit: int = 1) -> int | None:
    words = link.read_holding(0x00FD, 1, unit=unit).registers()
    return words[0] if words else None


def find(port: str, baud: int = 9600, parity: str = "N") -> tuple[int | None, Link | None]:
    for unit in (1, 2, 3, 16, 254, 0xFF):
        for candidate_baud, candidate_parity in ((baud, parity), (9600, "N")):
            link = open_link(port, candidate_baud, candidate_parity)
            words = link.read_holding(0x00FD, 1, unit=unit).registers()
            if words:
                return words[0], link
            link.close()
    return None, None


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    with Dp800(PSU, "DP832") as psu:
        psu.set_voltage(1, 12.0)
        psu.set_current(1, 0.1)
        psu.output(1, True)
        link = open_link(port)
        try:
            print(f"port {port} address {read_address(link)}")

            print("\n=== Return time 0x00FC ===")
            for value in (0, 1, 10, 100, 1000, 1001):
                link.write_register(0x00FC, value, unit=1)
                time.sleep(0.4)
                stored = link.read_holding(0x00FC, 1, unit=1).registers()
                times = [link.read_holding(0x0000, 1, unit=1).elapsed_ms for _ in range(3)]
                print(f"  write {value:4d}: stored {stored} elapsed {[round(t) for t in times]} ms")
            link.write_register(0x00FC, 0, unit=1)
            time.sleep(0.4)
            print(f"  restored: {link.read_holding(0x00FC, 1, unit=1).registers()}")

            print("\n=== Address 0x00FD ===")
            for target in (2, 254):
                link.write_register(0x00FD, target, unit=1)
                time.sleep(0.5)
                print(f"  wrote {target}: read at {target} {read_address(link, target)}; at 1 {read_address(link, 1)}")
                link.write_register(0x00FD, 1, unit=target)
                time.sleep(0.5)
                print(f"  restored to 1: {read_address(link, 1)}")

            print("\n=== Baud 0x00FE ===")
            for code, baud in ((4, 19200), (7, 115200), (3, 9600)):
                link.write_register(0x00FE, code, unit=1)
                time.sleep(0.4)
                print(f"  wrote code {code}, stored {link.read_holding(0x00FE, 1, unit=1).registers()}")
                link.close()
                power_cycle(psu)
                found, probe = find(port, baud)
                if probe is None:
                    print(f"  no answer at {baud}")
                else:
                    print(f"  at {baud}: address {found}, baud {probe.read_holding(0x00FE, 1, unit=found).registers()}")
                    probe.write_register(0x00FE, 3, unit=found)
                    time.sleep(0.4)
                    probe.close()
                power_cycle(psu)
                link = open_link(port)
                print(f"  back at 9600: {link.read_holding(0x00FE, 1, unit=1).registers()}")

            print("\n=== Parity 0x00FF ===")
            for code, parity in ((1, "E"), (2, "O"), (0, "N")):
                link.write_register(0x00FF, code, unit=1)
                time.sleep(0.4)
                print(f"  wrote code {code}, stored {link.read_holding(0x00FF, 1, unit=1).registers()}")
                link.close()
                power_cycle(psu)
                found, probe = find(port, 9600, parity)
                if probe is None:
                    print(f"  no answer at 8{parity}1")
                else:
                    print(f"  at 8{parity}1: address {found}, parity {probe.read_holding(0x00FF, 1, unit=found).registers()}")
                    probe.write_register(0x00FF, 0, unit=found)
                    time.sleep(0.4)
                    probe.close()
                power_cycle(psu)
                link = open_link(port)
                print(f"  back at 8N1: {link.read_holding(0x00FF, 1, unit=1).registers()}")
        finally:
            try:
                link.close()
            except Exception:  # noqa: BLE001
                pass


if __name__ == "__main__":
    main()
