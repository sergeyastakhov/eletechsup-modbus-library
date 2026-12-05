"""PTA9B01 reset variants: code 5 direct and broadcast.

State before every variant: address 5, 19200, auto-report 1 s, correction
written as 120.0 ohm against a 100 ohm reference. After the reset the script
searches the likely address/speed combinations and records what survived.

Usage: python probe_reset.py [COM6]
"""

from __future__ import annotations

import sys
import time

from probe import Link, hexdump, signed

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
from drivers.dp800 import Dp800  # noqa: E402

PSU = "TCPIP0::192.168.1.90::5555::SOCKET"
COMBOS = ((9600, 19200, 4800),)
UNITS = (1, 5, 3, 2)
TARGET_ADDRESS = 5


def power_cycle(psu: Dp800) -> None:
    """Turn the module off, wait, then on at 12 V."""
    psu.set_voltage(1, 12.0)
    psu.set_current(1, 0.1)
    psu.output(1, False)
    time.sleep(3.0)
    psu.output(1, True)
    time.sleep(2.5)


def find(port: str) -> tuple[int, int, Link] | None:
    """Find the module at the likely address/baud combinations."""
    for baud in (9600, 19200, 4800):
        link = Link(port, baud, timeout=1.0)
        for unit in UNITS:
            words = link.read(0x0002, 1, unit=unit).registers()
            if words:
                return words[0], baud, link
        link.close()
    return None


def read_state(link: Link, unit: int) -> dict[str, object]:
    """Read address, speed, auto-report, corrections and measurement."""
    return {
        "address": link.read(0x0002, 1, unit=unit).registers(),
        "speed": link.read(0x0003, 1, unit=unit).registers(),
        "auto": link.read(0x0006, 1, unit=unit).registers(),
        "temp": link.read(0x0000, 1, unit=unit).registers(),
        "res": link.read(0x0001, 1, unit=unit).registers(),
    }


def prepare(psu: Dp800, port: str) -> tuple[Link, int]:
    """Set address 5, 19200, auto-report 1 and the wrong 120 ohm correction."""
    found = find(port)
    if found is None:
        power_cycle(psu)
        found = find(port)
    if found is None:
        raise RuntimeError("module not found before preparation")
    unit, _baud, link = found

    link.write(0x0002, TARGET_ADDRESS, unit=unit)
    time.sleep(0.3)
    link.write(0x0003, 4, unit=TARGET_ADDRESS)  # 19200
    link.close()

    power_cycle(psu)
    link = Link(port, 19200, timeout=2.0)
    link.write(0x0006, 1, unit=TARGET_ADDRESS)
    link.write(0x0005, 1200, unit=TARGET_ADDRESS)  # wrong: 120.0 ohm
    time.sleep(1.0)
    state = read_state(link, TARGET_ADDRESS)
    print("prepared:", state)
    assert state["address"] == [TARGET_ADDRESS], state
    assert state["speed"] == [4], state
    assert state["auto"] == [1], state
    assert state["res"] and abs(state["res"][0] / 10 - 120.0) < 1.0, state
    return link, TARGET_ADDRESS


def run_variant(psu: Dp800, port: str, variant: str) -> dict[str, object]:
    """Prepare, apply one reset, then find and read the module."""
    link, unit = prepare(psu, port)
    result = link.write(0x0003, 5, unit=0xFF if variant == "broadcast" else unit)
    print(f"{variant} response:", hexdump(result.response) or "-", result.error or "ok")
    link.close()
    time.sleep(3.0)

    found = find(port)
    cycled = False
    if found is None:
        power_cycle(psu)
        cycled = True
        found = find(port)
    if found is None:
        return {"variant": variant, "found": False, "cycled": cycled}

    new_unit, baud, new_link = found
    state = read_state(new_link, new_unit)
    new_link.close()
    return {
        "variant": variant,
        "found": True,
        "cycled": cycled,
        "unit": new_unit,
        "baud": baud,
        **state,
    }


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    with Dp800(PSU, "DP832") as psu:
        for variant in ("direct", "broadcast"):
            print(f"\n=== {variant} ===")
            try:
                print(run_variant(psu, port, variant))
            except Exception as error:  # noqa: BLE001
                print(f"{variant} failed: {type(error).__name__}: {error}")
            power_cycle(psu)


if __name__ == "__main__":
    main()
