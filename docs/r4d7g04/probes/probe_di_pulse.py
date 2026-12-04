"""DI pulse width and scan latency of the R4D7G04.

Wiring: CH3 drives IN1+ / IN1- (5 V pulse = active). In self-locking mode one
pulse toggles relay 1, so a toggle is proof that a pulse of that width was seen.
Then the script measures how quickly 0x0090 follows the input.

Usage: python probe_di_pulse.py [COM6] [--unit 1]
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
            try:
                for channel in (2, 3):
                    psu.set_voltage(channel, 0.0)
                    psu.set_current(channel, 0.05)
                    psu.output(channel, True)

                def relay() -> int:
                    return link.read_holding(0x0080, 1, unit=unit).registers()[0]

                def digital() -> int:
                    return link.read_holding(0x0090, 1, unit=unit).registers()[0]

                link.write_register(0x00FA, 1, unit=unit)
                link.write_register(0x0080, 0, unit=unit)
                time.sleep(0.5)
                print("mode 1 self-locking, pulse width on IN1")
                for width_ms in (50, 100, 150, 200, 300, 500, 800):
                    before = relay()
                    psu.set_voltage(3, 5.0)
                    time.sleep(width_ms / 1000)
                    psu.set_voltage(3, 0.0)
                    time.sleep(0.5)
                    after = relay()
                    verdict = "toggled" if before != after else "missed"
                    print(f"  pulse {width_ms:4d} ms -> DO {before} -> {after}  {verdict}")
                    if before != after:
                        psu.set_voltage(3, 5.0)
                        time.sleep(1.0)
                        psu.set_voltage(3, 0.0)
                        time.sleep(0.5)

                link.write_register(0x00FA, 0, unit=unit)
                link.write_register(0x0080, 0, unit=unit)
                print("\n--- DI scan latency ---")
                start = time.perf_counter()
                psu.set_voltage(3, 5.0)
                while digital() == 0 and time.perf_counter() - start < 2:
                    time.sleep(0.02)
                print(f"  asserted after {(time.perf_counter() - start) * 1000:.0f} ms")
                start = time.perf_counter()
                psu.set_voltage(3, 0.0)
                while digital() == 1 and time.perf_counter() - start < 2:
                    time.sleep(0.02)
                print(f"  released after {(time.perf_counter() - start) * 1000:.0f} ms")
            finally:
                for channel in (2, 3):
                    psu.set_voltage(channel, 0.0)
                    psu.output(channel, False)
    finally:
        link.close()


if __name__ == "__main__":
    main()
