"""E45: where the voltage scale stops following the input, well above the 30 V spec.

The measurement stack is CH1 + CH2 in series (up to 60 V, the two channels are isolated
from each other). The modules are powered from a separate source, so the stack is free
and both modules - their I1 pairs wired in parallel - see the same input and can be
compared at every point.

The supply is not controlled here: whatever the external source gives is checked first,
and the sweep stops on the first sign of trouble:
  * a module stops answering;
  * the reading stops tracking the stack (below 90 % of it, or no growth while the input
    grows), which is saturation;
  * the two modules disagree with each other by more than the allowed percentage.

Usage: python probe_hv_range.py --units 1,2 --points 25,30,35,40,45,50,55,60
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

DEFAULT_BENCH = Path(r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
DEFAULT_PSU = "TCPIP0::192.168.1.90::5555::SOCKET"


def bench_scripts(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    from_env = os.environ.get("LAB_BENCH_SCRIPTS")
    return Path(from_env) if from_env else DEFAULT_BENCH


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--bench-scripts", default=None)
    parser.add_argument("--psu", default=DEFAULT_PSU)
    parser.add_argument("--units", default="1,2", help="module addresses to compare")
    parser.add_argument("--high-channel", type=int, default=1, help="top of the stack")
    parser.add_argument("--low-channel", type=int, default=2, help="bottom of the stack")
    parser.add_argument("--supply-channel", type=int, default=0, help="0: module power is external")
    parser.add_argument("--points", default="25,30,35,40,45,50,55,60")
    parser.add_argument("--limit", type=float, default=0.02)
    parser.add_argument("--settle", type=float, default=1.2)
    parser.add_argument("--max-spread", type=float, default=1.0, help="allowed difference between units, percent")
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dp800 import Dp800  # noqa: PLC0415

    from probe import Link, decode_voltage  # noqa: PLC0415

    units = [int(value) for value in args.units.split(",") if value.strip()]
    points = [float(value) for value in args.points.split(",") if value.strip()]
    psu = Dp800(args.psu, "DP832")
    link = Link(args.port, 9600, "N", timeout=0.5)

    def read_voltage(unit: int) -> float | None:
        words = link.read_holding(0x0020, 2, unit=unit).registers()
        return decode_voltage(words[0]) if words else None

    def set_stack(volts: float) -> float:
        high = min(volts, 30.0)
        low = max(0.0, round(volts - high, 2))
        psu.set_voltage(args.high_channel, high)
        psu.set_voltage(args.low_channel, low)
        psu.output(args.low_channel, True)
        psu.output(args.high_channel, True)
        time.sleep(args.settle)
        return psu.measure(args.high_channel).voltage + psu.measure(args.low_channel).voltage

    try:
        for channel in (args.high_channel, args.low_channel):
            psu.set_current(channel, args.limit)
        psu.set_voltage(args.high_channel, 0.0)
        psu.set_voltage(args.low_channel, 0.0)
        time.sleep(0.5)

        print("modules are powered from the external source; checking that they answer")
        for unit in units:
            settings = link.read_holding(0x00FA, 6, unit=unit).registers()
            print(f"  unit {unit}: {settings or 'no answer'}")
            if not settings:
                print("a module does not answer: check its power before the sweep")
                raise SystemExit(3)

        header = "| set, V | stack, V | " + " | ".join(f"unit {unit}, V" for unit in units)
        header += " | " + " | ".join(f"d{unit}, mV" for unit in units) + " | spread, mV |"
        print("\n" + header)
        print("|" + "---|" * (3 + 2 * len(units)))
        previous: dict[int, float] = {}
        for volts in points:
            stack = set_stack(volts)
            values = {unit: read_voltage(unit) for unit in units}
            if any(value is None for value in values.values()):
                missing = [unit for unit, value in values.items() if value is None]
                print(f"| {volts:.0f} | {stack:.2f} | " + " | ".join(
                    "-" if values[unit] is None else f"{values[unit]:.2f}" for unit in units
                ) + " | " + " | ".join("-" for _ in units) + " | - |")
                print(f"\nunit {missing} stopped answering: that is the limit")
                break
            deltas = {unit: (values[unit] - stack) * 1000.0 for unit in units}
            spread = (max(values.values()) - min(values.values())) * 1000.0
            print(
                f"| {volts:.0f} | {stack:.2f} | "
                + " | ".join(f"{values[unit]:.2f}" for unit in units)
                + " | "
                + " | ".join(f"{deltas[unit]:+.0f}" for unit in units)
                + f" | {spread:.0f} |"
            )
            if stack > 1.0 and min(values.values()) < 0.9 * stack:
                print("\nthe reading is far below the input: saturation, stopping")
                break
            if previous and all(
                values[unit] <= previous[unit] + 0.005 for unit in units
            ) and stack > max(previous.values()) + 0.5:
                print("\nneither reading grew while the input did: saturation, stopping")
                break
            if spread / 1000.0 > args.max_spread / 100.0 * stack:
                print(f"\nthe units disagree by {spread:.0f} mV, above the {args.max_spread:g} % allowance")
                break
            previous = values

        print("\nback to zero")
        set_stack(0.0)
        for unit in units:
            print(f"  unit {unit}: {read_voltage(unit)} V")
    finally:
        try:
            psu.set_voltage(args.high_channel, 0.0)
            psu.set_voltage(args.low_channel, 0.0)
            psu.output(args.high_channel, False)
            psu.output(args.low_channel, False)
        finally:
            psu.close()
            link.close()


if __name__ == "__main__":
    main()
