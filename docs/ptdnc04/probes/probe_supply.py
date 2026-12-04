"""PTDNC04 supply-voltage sweep with a 99.99 ohm reference on CH3.

The supply is DP832 CH1; the module accepts 6-25 V. The script records the
reported resistance and temperature plus the actual supply voltage/current.

Usage: python probe_supply.py [COM6]
"""

from __future__ import annotations

import sys
import time

from probe import Link, signed

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
from drivers.dp800 import Dp800  # noqa: E402

PSU = "192.168.1.90"
VOLTAGES = (6.0, 8.0, 10.0, 12.0, 15.0, 18.0, 20.0, 24.0, 25.0)


def read_ch3(link: Link) -> tuple[list[int], list[int]]:
    temps = link.read_holding(0x0000, 4, unit=1).registers()
    ohms = link.read_holding(0x0020, 4, unit=1).registers()
    return temps, ohms


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    with Dp800(PSU, "DP832") as psu:
        psu.set_current(1, 0.1)
        psu.set_voltage(1, 12.0)
        psu.output(1, True)
        link = Link(port, timeout=2.5)
        try:
            print("V_set  V_meas  I_meas   CH3 resistance   CH3 temperature   all resistances")
            for volts in VOLTAGES:
                psu.set_voltage(1, volts)
                time.sleep(2.0)
                measurement = psu.measure(1)
                temps, ohms = read_ch3(link)
                if not ohms:
                    print(f"{volts:5.1f}  {measurement.voltage:6.3f}  {measurement.current:7.4f}   no answer")
                    continue
                samples = []
                for _ in range(3):
                    time.sleep(0.5)
                    t, r = read_ch3(link)
                    if r:
                        samples.append((signed(t[3]) / 10, r[3] / 10))
                if not samples:
                    print(f"{volts:5.1f}  {measurement.voltage:6.3f}  {measurement.current:7.4f}   lost")
                    continue
                avg_r = sum(item[1] for item in samples) / len(samples)
                avg_t = sum(item[0] for item in samples) / len(samples)
                print(
                    f"{volts:5.1f}  {measurement.voltage:6.3f}  {measurement.current:7.4f}"
                    f"   {avg_r:8.2f} Ohm     {avg_t:8.2f} C    {[round(x / 10, 1) for x in ohms]}"
                )
        finally:
            link.close()
            psu.set_voltage(1, 12.0)


if __name__ == "__main__":
    main()
