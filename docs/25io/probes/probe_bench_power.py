"""Bring the bench back up: CH1 24 V for the relay board, CH2 12 V for the 25IO."""

from __future__ import annotations

import sys
import time

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")

from drivers.dp800 import Dp800  # noqa: E402

PSU = "TCPIP0::192.168.1.90::5555::SOCKET"

SETUP = {
    1: {"volts": 24.0, "amps": 1.0, "ovp": 26.0},
    2: {"volts": 12.0, "amps": 1.0, "ovp": 14.0},
}

with Dp800(PSU, "DP832") as psu:
    for channel, values in SETUP.items():
        psu.clear_protection(channel)
        psu.set_ovp(channel, values["ovp"])
        psu.set_ocp(channel, values["amps"])
        psu.set_current(channel, values["amps"])
        psu.set_voltage(channel, values["volts"])
        try:
            psu.output(channel, True)
        except Exception as exc:  # noqa: BLE001 - the state is printed below
            print(f"CH{channel} on failed: {exc}")
            psu.clear_protection(channel)
            psu.output(channel, True)
    time.sleep(1.5)
    for channel in SETUP:
        reading = psu.measure(channel)
        print(
            f"CH{channel}: state={psu.output_state(channel)} "
            f"protection={psu.protection_tripped(channel)} "
            f"{reading.voltage:.3f} V {reading.current * 1000:.1f} mA"
        )
