"""How fast 0x0090 follows IN1, with the PSU call timed separately.

Usage: python probe_di_latency.py [COM6]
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
                psu.set_voltage(3, 0.0)
                psu.set_current(3, 0.05)
                psu.output(3, True)
                time.sleep(1.0)

                started = time.perf_counter()
                psu.set_voltage(3, 5.0)
                print(f"set_voltage call took {(time.perf_counter() - started) * 1000:.0f} ms")
                print("measured", psu.measure_voltage(3))

                last = None
                start = time.perf_counter()
                while time.perf_counter() - start < 10:
                    now = link.read_holding(0x0090, 1).registers()
                    elapsed = (time.perf_counter() - start) * 1000
                    if now != last:
                        print(f"  +{elapsed:6.0f} ms DI={now}")
                        last = now
                    time.sleep(0.05)

                psu.set_voltage(3, 0.0)
                last = None
                start = time.perf_counter()
                while time.perf_counter() - start < 10:
                    now = link.read_holding(0x0090, 1).registers()
                    elapsed = (time.perf_counter() - start) * 1000
                    if now != last:
                        print(f"  release +{elapsed:6.0f} ms DI={now}")
                        last = now
                    time.sleep(0.05)
            finally:
                psu.set_voltage(3, 0.0)
                psu.output(3, False)
    finally:
        link.close()


if __name__ == "__main__":
    main()
