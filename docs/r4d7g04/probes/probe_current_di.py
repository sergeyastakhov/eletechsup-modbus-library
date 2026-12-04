"""Current input (I1) and digital input (IN1) on the R4D7G04.

Wiring for this run:
  CH2+ -> 100 ohm -> I1, CH2- -> GND      (current loop)
  CH3+ -> IN1+, CH3- -> IN1-              (digital input, 0/5 V)

The script sweeps the current loop, compares the DP832 measured current with the
module's 0x00A0 reading (raw / 100 = mA), then drives IN1 and reads both 0x0090
and FC02.

Usage: python probe_current_di.py [COM6] [--unit 1]
"""

from __future__ import annotations

import argparse
import sys
import time

from probe import Link

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
from drivers.dp800 import Dp800  # noqa: E402


def read_all(link: Link, unit: int) -> tuple[list[int], int, int]:
    analog = link.read_holding(0x00A0, 3, unit=unit).registers()
    di = link.read_holding(0x0090, 1, unit=unit).registers()
    discrete = link.read_discrete(0x0000, 2, unit=unit)
    di_bits = discrete.response[3] if discrete.ok and len(discrete.response) >= 4 else -1
    return analog, di[0] if di else -1, di_bits


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    args = parser.parse_args()

    link = Link(args.port)
    unit = args.unit
    try:
        with Dp800("192.168.1.90", "DP832") as psu:
            try:
                for channel in (2, 3):
                    psu.set_voltage(channel, 0.0)
                    psu.set_current(channel, 0.05)
                    psu.output(channel, True)

                print(f"port {args.port} unit {unit}")
                print("\n--- Current loop: CH2 -> 100 ohm -> I1 -> GND ---")
                for volts in (0.0, 0.5, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0):
                    psu.set_voltage(2, volts)
                    time.sleep(1.5)
                    measured_v = psu.measure_voltage(2)
                    measured_i = psu.measure_current(2)
                    analog, di_mask, di_bits = read_all(link, unit)
                    print(
                        f"  CH2 set {volts:4.1f} V, measured {measured_v:5.3f} V / {measured_i * 1000:6.2f} mA"
                        f" | A0 raw {analog[0]:5d} -> {analog[0] / 100:6.2f} mA"
                        f" | A1 {analog[1]:4d} A2 {analog[2]:4d} | DI {di_mask} FC02 {di_bits}"
                    )

                print("\n--- Digital input IN1 from CH3 ---")
                for volts in (0.0, 1.0, 2.0, 3.0, 5.0):
                    psu.set_voltage(3, volts)
                    time.sleep(1.2)
                    analog, di_mask, di_bits = read_all(link, unit)
                    print(
                        f"  CH3 set {volts:4.1f} V, measured {psu.measure_voltage(3):5.3f} V"
                        f" / {psu.measure_current(3) * 1000:5.2f} mA | DI 0x0090={di_mask} FC02={di_bits}"
                    )
            finally:
                for channel in (2, 3):
                    psu.set_voltage(channel, 0.0)
                    psu.output(channel, False)
    finally:
        link.close()


if __name__ == "__main__":
    main()
