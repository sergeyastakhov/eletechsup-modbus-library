"""Test all baud-rate codes: write, power-cycle, find the rate that answers, restore."""

from __future__ import annotations

import sys
import time

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.scratch")
sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")

import io25_lib as io25  # noqa: E402
from drivers.dp800 import Dp800  # noqa: E402

PSU = "TCPIP0::192.168.1.90::5555::SOCKET"
CHANNEL = 2
BAUD = 0x00FE
RATES = {0: 1200, 1: 2400, 2: 4800, 3: 9600, 4: 19200, 5: 38400, 6: 57600, 7: 115200}


def power_cycle() -> None:
    """Off 3 s, on and settle."""
    with Dp800(PSU, "DP832") as psu:
        psu.clear_protection(CHANNEL)
        psu.set_ocp(CHANNEL, 1.0)
        psu.output(CHANNEL, False)
        time.sleep(3.0)
        try:
            psu.output(CHANNEL, True)
        except Exception as exc:  # noqa: BLE001 - retried after clearing
            print("  power on failed:", exc)
            psu.clear_protection(CHANNEL)
            psu.output(CHANNEL, True)
        time.sleep(2.5)


def probe_baud() -> int | None:
    """The rate the module answers at, parity none."""
    for code, rate in RATES.items():
        port = io25.Port(rate, "N", 1)
        if port.probe_product():
            return rate
    return None


def main() -> int:
    for code, rate in RATES.items():
        port = io25.Port(9600, "N", 1)
        written = port.write_register(BAUD, code)
        stored = port.read_registers(BAUD, 1)
        print(f"code {code} ({rate}): write {written}, stored {stored}")
        power_cycle()
        found = probe_baud()
        print(f"  answers at {found}")
        if found is not None and found != 9600:
            port = io25.Port(found, "N", 1)
            print("  restore 3 (9600):", port.write_register(BAUD, 3))
            power_cycle()
            print("  answers at:", probe_baud())
        elif found is None:
            print("  no answer at any rate; power-cycle and try again")
            power_cycle()
            print("  answers at:", probe_baud())
    return 0


if __name__ == "__main__":
    sys.exit(main())
