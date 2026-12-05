"""PTA9B01 clone: what every speed code does to address, auto-report and offset.

Before the sweep: address 5, auto-report 0, offset 120.0 ohm on a 100 ohm
reference. For every code 0-7 the script writes it, power-cycles and looks for
the module on the expected baud first, then on the other common rates.

Usage: python probe_speeds.py [COM6]
"""

from __future__ import annotations

import sys
import time

from probe import Link, hexdump, signed

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
from drivers.dp800 import Dp800  # noqa: E402

PSU = "TCPIP0::192.168.1.90::5555::SOCKET"
BAUDS = {0: 1200, 1: 2400, 2: 4800, 3: 9600, 4: 19200, 5: 115200}
SCAN = (9600, 19200, 115200, 4800, 2400, 1200)
UNITS = (5, 1, 3)


def power_cycle(psu: Dp800) -> None:
    """Turn the module off, wait, then on at 12 V."""
    psu.set_voltage(1, 12.0)
    psu.set_current(1, 0.1)
    psu.output(1, False)
    time.sleep(3.0)
    psu.output(1, True)
    time.sleep(2.5)


def find(port: str, preferred: int) -> tuple[int, int, Link] | None:
    """Find the module, trying the expected baud first."""
    order = [preferred, *[baud for baud in SCAN if baud != preferred]]
    for baud in order:
        link = Link(port, baud, timeout=1.0)
        for unit in UNITS:
            words = link.read(0x0002, 1, unit=unit).registers()
            if words:
                return words[0], baud, link
        link.close()
    return None


def prepare(psu: Dp800, port: str) -> tuple[Link, int, int]:
    """Set address 5, auto-report 0 and the wrong +120 ohm offset."""
    found = find(port, 9600)
    if found is None:
        power_cycle(psu)
        found = find(port, 9600)
    if found is None:
        raise RuntimeError("clone not found")
    unit, baud, link = found
    link.write(0x0002, 5, unit=unit)
    time.sleep(0.3)
    link.write(0x0006, 0, unit=5)
    link.write(0x0005, 1200, unit=5)
    time.sleep(0.8)
    temp = link.read(0x0000, 1, unit=5).registers()
    ohms = link.read(0x0001, 1, unit=5).registers()
    print("prepared:", baud, temp, ohms, "->", signed(temp[0]) / 10 if temp else None, ohms[0] / 10 if ohms else None)
    assert ohms and ohms[0] > 2000, ohms  # 100 + 120 ohm
    return link, 5, baud


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    with Dp800(PSU, "DP832") as psu:
        psu.set_voltage(1, 12.0)
        psu.set_current(1, 0.1)
        psu.output(1, True)
        time.sleep(2.0)
        link, unit, current_baud = prepare(psu, port)
        link.close()

        for code in range(8):
            found = find(port, current_baud)
            if found is None:
                print(f"code {code}: not found at start")
                continue
            start_unit, start_baud, start = found
            result = start.write(0x0003, code, unit=start_unit)
            start.close()
            print(f"\ncode {code}: write {hexdump(result.response) or '-'} {result.error or 'ok'}")
            power_cycle(psu)
            expected = BAUDS.get(code, current_baud)
            found = find(port, expected)
            if found is None:
                print(f"code {code}: not found after restart")
                continue
            new_unit, baud, new_link = found
            state = {
                "address": new_link.read(0x0002, 1, unit=new_unit).registers(),
                "speed": new_link.read(0x0003, 1, unit=new_unit).registers(),
                "auto": new_link.read(0x0006, 1, unit=new_unit).registers(),
                "res": new_link.read(0x0001, 1, unit=new_unit).registers(),
            }
            print(
                f"code {code}: baud={baud} unit={new_unit} address={state['address']}"
                f" speed={state['speed']} auto={state['auto']} res={state['res']}"
            )
            current_baud = baud
            new_link.close()

        # Leave the clone at the default speed, address and no offset.
        found = find(port, current_baud)
        if found is not None:
            unit, baud, link = found
            link.write(0x0002, 1, unit=unit)
            link.write(0x0003, 3, unit=1)
            link.write(0x0005, 0, unit=1)
            link.write(0x0006, 0, unit=1)
            link.close()
            power_cycle(psu)


if __name__ == "__main__":
    main()
