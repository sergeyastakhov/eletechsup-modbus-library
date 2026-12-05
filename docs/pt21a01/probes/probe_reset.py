"""PT21A01 reset matrix: what does each reset clear?

State before every variant: address 5, 19200 8E1, return time 100 ms,
auto-report 1 s, calibration written for a 100.0 ohm resistor. After the
reset the script searches the likely address/baud/parity combinations and
reads address, settings, calibration and measurement.

Usage: python probe_reset.py [COM6]
"""

from __future__ import annotations

import sys
import time

from probe import Link, hexdump, signed

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
from drivers.dp800 import Dp800  # noqa: E402

PSU = "TCPIP0::192.168.1.90::5555::SOCKET"
COMBOS = ((9600, "N"), (19200, "E"), (9600, "E"), (19200, "N"), (9600, "O"), (19200, "O"))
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


def find(port: str) -> tuple[int, int, str, Link] | None:
    """Find the module at the likely address/baud/parity combinations."""
    for baud, parity in COMBOS:
        link = Link(port, baud, parity, timeout=1.0)
        for unit in UNITS:
            words = link.read_holding(0x00FD, 1, unit=unit).registers()
            if words:
                return words[0], baud, parity, link
        link.close()
    return None


def read_state(link: Link, unit: int) -> dict[str, object]:
    """Read address, settings and measurement of the module."""
    settings = link.read_holding(0x00F9, 7, unit=unit).registers()
    temp = link.read_holding(0x0000, 1, unit=unit).registers()
    ohms = link.read_holding(0x0020, 1, unit=unit).registers()
    return {
        "address": link.read_holding(0x00FD, 1, unit=unit).registers(),
        "settings": settings,
        "temp": temp,
        "res": ohms,
        "decoded": (
            signed(temp[0]) / 10 if temp else None,
            ohms[0] / 10 if ohms else None,
        ),
    }


def prepare(psu: Dp800, port: str) -> tuple[Link, int]:
    """Put the module into the non-default state used for every reset variant."""
    found = find(port)
    if found is None:
        power_cycle(psu)
        found = find(port)
    if found is None:
        raise RuntimeError("module not found before preparation")
    unit, _baud, _parity, link = found

    link.write_register(0x00FD, TARGET_ADDRESS, unit=unit)
    time.sleep(0.3)
    link.write_register(0x00FE, 4, unit=TARGET_ADDRESS)  # 19200
    link.write_register(0x00FF, 1, unit=TARGET_ADDRESS)  # even
    link.close()

    power_cycle(psu)
    link = Link(port, 19200, "E", timeout=2.0)
    link.write_register(0x00FC, 100, unit=TARGET_ADDRESS)
    link.write_register(0x00FA, 1, unit=TARGET_ADDRESS)
    link.write_register(0x0060, 1000, unit=TARGET_ADDRESS)  # calibrate 100.0 ohm
    time.sleep(1.0)
    state = read_state(link, TARGET_ADDRESS)
    print("prepared:", state)
    assert state["address"] == [TARGET_ADDRESS], state
    assert state["settings"] == [0, 1, 0, 100, 5, 4, 1], state
    assert state["decoded"][1] is not None and abs(state["decoded"][1] - 100.0) < 0.5, state
    return link, TARGET_ADDRESS


def reset_variant(psu: Dp800, port: str, variant: str) -> dict[str, object]:
    """Prepare the state, apply one reset and record what survived."""
    link, unit = prepare(psu, port)
    if variant == "FB@FF":
        result = link.write_register(0x00FB, 0, unit=0xFF)
    elif variant == "FB@direct":
        result = link.write_register(0x00FB, 0, unit=unit)
    elif variant == "speed8":
        result = link.write_register(0x00FE, 8, unit=unit)
    else:
        raise ValueError(variant)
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

    new_unit, baud, parity, new_link = found
    state = read_state(new_link, new_unit)
    new_link.close()
    return {
        "variant": variant,
        "found": True,
        "cycled": cycled,
        "unit": new_unit,
        "baud": baud,
        "parity": parity,
        **state,
    }


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    with Dp800(PSU, "DP832") as psu:
        for variant in ("FB@FF", "FB@direct", "speed8"):
            print(f"\n=== {variant} ===")
            try:
                print(reset_variant(psu, port, variant))
            except Exception as error:  # noqa: BLE001
                print(f"{variant} failed: {type(error).__name__}: {error}")
            # Return to a known state for the next variant; the next prepare
            # finds the module wherever it landed.
            power_cycle(psu)


if __name__ == "__main__":
    main()
