"""Input/output relation modes of the R4D7G04 (register 0x00FA).

Wiring: CH3 drives IN1+ / IN1- (0 V = released, 5 V = active). Relays are read
back through 0x0080 and FC01, so every mode is described by the transitions of
the relay mask while DI1 changes.

Usage: python probe_relation.py [COM6] [--unit 1]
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


def relay_mask(link: Link, unit: int) -> int:
    words = link.read_holding(0x0080, 1, unit=unit).registers()
    return words[0] if words else -1


def di_mask(link: Link, unit: int) -> int:
    words = link.read_holding(0x0090, 1, unit=unit).registers()
    return words[0] if words else -1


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
                psu.set_voltage(3, 0.0)
                psu.set_current(3, 0.05)
                psu.output(3, True)

                print(f"port {args.port} unit {unit}")
                for mode, name in MODES.items():
                    link.write_register(0x00FA, mode, unit=unit)
                    link.write_register(0x0080, 0, unit=unit)
                    time.sleep(0.4)
                    print(f"\n--- 0x00FA={mode} {name} ---")
                    print(f"  idle: DI={di_mask(link, unit)} DO={relay_mask(link, unit):#06x}")
                    psu.set_voltage(3, 5.0)
                    for step in range(3):
                        time.sleep(0.4)
                        print(f"  DI high +{0.4 * (step + 1):.1f}s: DI={di_mask(link, unit)} DO={relay_mask(link, unit):#06x}")
                    psu.set_voltage(3, 0.0)
                    for step in range(3):
                        time.sleep(0.4)
                        print(f"  DI low  +{0.4 * (step + 1):.1f}s: DI={di_mask(link, unit)} DO={relay_mask(link, unit):#06x}")
                    # A second pulse shows toggling behaviour in self-locking mode.
                    psu.set_voltage(3, 5.0)
                    time.sleep(0.5)
                    psu.set_voltage(3, 0.0)
                    time.sleep(0.5)
                    print(f"  after 2nd pulse: DI={di_mask(link, unit)} DO={relay_mask(link, unit):#06x}")

                link.write_register(0x00FA, 0, unit=unit)
                link.write_register(0x0080, 0, unit=unit)
                print("\nrestored 0x00FA=0, DO=0")
            finally:
                psu.set_voltage(3, 0.0)
                psu.output(3, False)
    finally:
        link.close()


if __name__ == "__main__":
    main()
