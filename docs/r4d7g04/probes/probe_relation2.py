"""Relation modes with both digital inputs wired.

Wiring: CH3 -> IN1+ / IN1-, CH2 -> IN2+ / IN2- (0 V = released, 5 V = active).

For every 0x00FA mode the script walks both inputs through the four
combinations and prints the DI mask (0x0090) and the relay mask (0x0080) after
each change, so the pairing and the latching behaviour are visible.

Usage: python probe_relation2.py [COM6] [--unit 1]
"""

from __future__ import annotations

import argparse
import sys
import time

from probe import Link

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
from drivers.dp800 import Dp800  # noqa: E402

MODES = {
    0: "unrelated",
    1: "self-locking",
    2: "interlocking",
    3: "momentary",
    4: "interlocking (2 ch)",
    5: "output = input",
}


def masks(link: Link, unit: int) -> tuple[int, int]:
    di = link.read_holding(0x0090, 1, unit=unit).registers()
    do = link.read_holding(0x0080, 1, unit=unit).registers()
    return (di[0] if di else -1), (do[0] if do else -1)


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

                def drive(ch1: float, ch2: float, label: str, wait: float = 0.7) -> None:
                    psu.set_voltage(3, 5.0 if ch1 else 0.0)
                    psu.set_voltage(2, 5.0 if ch2 else 0.0)
                    time.sleep(wait)
                    di, do = masks(link, unit)
                    print(f"    {label:<22} DI={di:#06x} DO={do:#06x}")

                print(f"port {args.port} unit {unit}")
                print("\n--- input mapping, mode 0 ---")
                link.write_register(0x00FA, 0, unit=unit)
                link.write_register(0x0080, 0, unit=unit)
                drive(False, False, "both low")
                drive(True, False, "IN1 high")
                drive(True, True, "IN1+IN2 high")
                drive(False, True, "IN2 high")

                for mode, name in MODES.items():
                    link.write_register(0x00FA, mode, unit=unit)
                    link.write_register(0x0080, 0, unit=unit)
                    time.sleep(0.4)
                    print(f"\n--- 0x00FA={mode} {name} ---")
                    drive(False, False, "idle")
                    drive(True, False, "IN1 high")
                    drive(True, True, "IN2 also high")
                    drive(False, True, "IN1 low, IN2 high")
                    drive(False, False, "both low")
                    drive(True, False, "IN1 pulse 1 (high)")
                    drive(False, False, "IN1 pulse 1 (low)")
                    drive(True, False, "IN1 pulse 2 (high)")
                    drive(False, False, "IN1 pulse 2 (low)")

                link.write_register(0x00FA, 0, unit=unit)
                link.write_register(0x0080, 0, unit=unit)
                print("\nrestored 0x00FA=0, DO=0")
            finally:
                for channel in (2, 3):
                    psu.set_voltage(channel, 0.0)
                    psu.output(channel, False)
    finally:
        link.close()


if __name__ == "__main__":
    main()
