"""PTA9B01 clone: codes 8-16 in the speed register.

Before each code: address 5, offset +120 ohm on a 100 ohm reference. After the
write and a power cycle the script looks for the module on every common baud and
records the address, speed, auto-report and measurement.

Usage: python probe_speeds_high.py [COM6]
"""

from __future__ import annotations

import sys
import time

from probe import Link, hexdump, signed

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
from drivers.dp800 import Dp800  # noqa: E402

PSU = "TCPIP0::192.168.1.90::5555::SOCKET"
BAUDS = (1200, 2400, 4800, 9600, 19200, 115200)
UNITS = (5, 1, 3)


def power_cycle(psu: Dp800) -> None:
    """Turn the module off, wait, then on at 12 V."""
    psu.set_voltage(1, 12.0)
    psu.set_current(1, 0.1)
    psu.output(1, False)
    time.sleep(3.0)
    psu.output(1, True)
    time.sleep(2.5)


def find(port: str) -> tuple[int, int, Link] | None:
    """Find the module at any common baud."""
    for baud in BAUDS:
        link = Link(port, baud, timeout=0.8)
        for unit in UNITS:
            words = link.read(0x0002, 1, unit=unit).registers()
            if words:
                return words[0], baud, link
        link.close()
    return None


def read_state(link: Link, unit: int) -> dict[str, object]:
    """Read address, speed, auto-report and measurement."""
    return {
        "address": link.read(0x0002, 1, unit=unit).registers(),
        "speed": link.read(0x0003, 1, unit=unit).registers(),
        "auto": link.read(0x0006, 1, unit=unit).registers(),
        "res": link.read(0x0001, 1, unit=unit).registers(),
    }


def prepare(psu: Dp800, port: str) -> tuple[Link, int]:
    """Set address 5, auto-report 0 and the +120 ohm offset."""
    found = find(port)
    if found is None:
        power_cycle(psu)
        found = find(port)
    if found is None:
        raise RuntimeError("clone not found")
    unit, _baud, link = found
    link.write(0x0002, 5, unit=unit)
    time.sleep(0.3)
    link.write(0x0006, 0, unit=5)
    link.write(0x0005, 1200, unit=5)
    time.sleep(0.8)
    state = read_state(link, 5)
    print("prepared:", state)
    assert state["res"] and state["res"][0] > 2000, state
    return link, 5


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    with Dp800(PSU, "DP832") as psu:
        psu.set_voltage(1, 12.0)
        psu.set_current(1, 0.1)
        psu.output(1, True)
        time.sleep(2.0)
        link, unit = prepare(psu, port)
        link.close()

        for code in range(8, 17):
            found = find(port)
            if found is None:
                print(f"code {code}: not found before write")
                continue
            start_unit, _baud, start = found
            result = start.write(0x0003, code, unit=start_unit)
            start.close()
            print(f"\ncode {code}: {hexdump(result.response) or '-'} {result.error or 'ok'}")
            power_cycle(psu)
            found = find(port)
            if found is None:
                print(f"code {code}: not found after restart")
                continue
            new_unit, baud, new_link = found
            state = read_state(new_link, new_unit)
            print(f"code {code}: baud={baud} unit={new_unit} {state}")
            new_link.close()
            # Restore the test state for the next code; a reset would move the
            # module to address 1 and clear the offset, so rewrite both.
            found = find(port)
            if found is not None:
                fix_unit, _baud, fix = found
                fix.write(0x0002, 5, unit=fix_unit)
                fix.write(0x0006, 0, unit=5)
                fix.write(0x0005, 1200, unit=5)
                fix.close()

        # Leave defaults: address 1, 9600, no offset, no auto-report.
        found = find(port)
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
