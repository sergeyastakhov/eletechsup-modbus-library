"""Switch each relay and watch the DP832 supply current step.

The manual gives the standby and per-relay current (12 mA idle, +29 mA for each
open relay), so a current step is independent evidence that the coil really
pulls in, not only that the register changed. The relays are toggled slowly so
the clicks can be heard at the bench.

Usage: python probe_relay_current.py [COM6] [--unit 1]
"""

from __future__ import annotations

import argparse
import sys
import time

from probe import Link

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
from drivers.dp800 import Dp800  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    args = parser.parse_args()

    link = Link(args.port)
    unit = args.unit
    try:
        with Dp800("192.168.1.90", "DP832") as psu:
            def current() -> float:
                return psu.measure(1).current

            print(f"port {args.port} unit {unit}")
            print(f"standby current        {current() * 1000:7.2f} mA")
            for channel in range(4):
                link.write_coil(channel, on=True, unit=unit)
                time.sleep(0.8)
                on_current = current()
                link.write_coil(channel, on=False, unit=unit)
                time.sleep(0.6)
                off_current = current()
                print(
                    f"relay {channel}: on {on_current * 1000:7.2f} mA,"
                    f" off {off_current * 1000:7.2f} mA, step {(on_current - off_current) * 1000:+6.2f} mA"
                )

            print("\nall four on:")
            link.write_register(0x0080, 0x000F, unit=unit)
            time.sleep(0.8)
            print(f"  current {current() * 1000:7.2f} mA")
            link.write_register(0x0080, 0x0000, unit=unit)
            time.sleep(0.6)
            print(f"all off: current {current() * 1000:7.2f} mA")
    finally:
        link.close()


if __name__ == "__main__":
    main()
