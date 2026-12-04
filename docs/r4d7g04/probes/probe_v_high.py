"""Sweep the terminal the operator connected to CH2 up to 24 V.

The script prints the measured voltage, the current the input draws and both
analog registers at every step, so the saturation point and the register that
follows the terminal are visible together. It stops early if the input starts
drawing more than 15 mA, which would mean a clamp is conducting.

Usage: python probe_v_high.py [COM6]
"""

from __future__ import annotations

import sys
import time

from probe import Link

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
from drivers.dp800 import Dp800  # noqa: E402


def main() -> None:
    link = Link("COM6")
    try:
        with Dp800("192.168.1.90", "DP832") as psu:
            try:
                psu.set_voltage(2, 0.0)
                psu.set_current(2, 0.02)
                psu.output(2, True)
                print("step  set V  measured V   current mA   A1     A2")
                for volts in range(0, 25):
                    psu.set_voltage(2, float(volts))
                    time.sleep(1.0)
                    measured = psu.measure_voltage(2)
                    current = psu.measure_current(2)
                    analog = link.read_holding(0x00A0, 3).registers()
                    print(
                        f"{volts:4d} {volts:6.1f} {measured:9.3f} {current * 1000:10.2f}"
                        f" {analog[1]:6d} {analog[2]:6d}"
                    )
                    if current > 0.015:
                        print("  input draws more than 15 mA: stop")
                        break
            finally:
                psu.set_voltage(2, 0.0)
                psu.output(2, False)
    finally:
        link.close()


if __name__ == "__main__":
    main()
