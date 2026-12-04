"""Drive the analog voltage inputs from DP832 CH3 (V1) and CH2 (V2) and read them.

Wiring on the bench: CH3 feeds V1 (the 0-10 V terminal), CH2 feeds V2 (the 0-24 V
terminal), both referenced to the module GND.

The manual maps 0x00A1 to the 0-10 V input and 0x00A2 to the 0-24 V input. The
live module does the opposite: 0x00A1 follows V2 (checked up to 24 V) and
0x00A2 follows V1. Both FC03 and FC04 return the same words, so the script reads
both and prints them side by side.

Usage: python probe_analog_voltage.py [COM6] [--unit 1]
"""

from __future__ import annotations

import argparse
import sys
import time

from probe import Link

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
from drivers.dp800 import Dp800  # noqa: E402


def read_inputs(link: Link, unit: int) -> tuple[list[int], list[int]]:
    holding = link.read_holding(0x00A0, 3, unit=unit)
    inputs = link.read_input(0x0000, 3, unit=unit)
    holding_words = holding.registers()
    input_words = []
    if inputs.ok and inputs.response[1] == 0x04 and len(inputs.response) >= 3:
        count = inputs.response[2]
        payload = inputs.response[3 : 3 + count]
        input_words = [int.from_bytes(payload[i : i + 2], "big") for i in range(0, count - 1, 2)]
    return holding_words, input_words


def step(psu: Dp800, link: Link, unit: int, channel: int, volts: float) -> None:
    psu.set_voltage(channel, volts)
    time.sleep(1.0)
    measured = psu.measure_voltage(channel)
    current = psu.measure_current(channel)
    holding, inputs = read_inputs(link, unit)
    print(
        f"  CH{channel} set {volts:5.1f} V, measured {measured:6.3f} V, I {current * 1000:5.2f} mA"
        f" | FC03 {holding} | FC04 {inputs}"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    args = parser.parse_args()

    link = Link(args.port)
    unit = args.unit
    try:
        with Dp800("192.168.1.90", "DP832") as psu:
            # CH1 keeps powering the module; only CH2 and CH3 are driven here.
            try:
                psu.set_voltage(3, 0.0)
                psu.set_current(3, 0.05)
                psu.set_ovp(3, 5.5)
                psu.output(3, True)

                psu.set_voltage(2, 0.0)
                psu.set_current(2, 0.05)
                psu.set_ovp(2, 33.0)
                psu.output(2, True)

                print(f"port {args.port} unit {unit}")

                print("\n--- V1 (0-10 V terminal) from CH3; expect 0x00A2 ---")
                for volts in (0.0, 1.0, 2.0, 3.0, 4.0, 5.0):
                    step(psu, link, unit, 3, volts)

                print("\n--- V2 (0-24 V terminal) from CH2; expect 0x00A1 ---")
                for volts in (0.0, 2.0, 5.0, 10.0, 12.0, 15.0, 20.0, 24.0):
                    step(psu, link, unit, 2, volts)

                print("\n--- Repeat V1 at 5.0 V to check repeatability ---")
                for _ in range(3):
                    step(psu, link, unit, 3, 5.0)
            finally:
                psu.set_voltage(3, 0.0)
                psu.set_voltage(2, 0.0)
                psu.output(3, False)
                psu.output(2, False)
    finally:
        link.close()


if __name__ == "__main__":
    main()
