"""E45: where the voltage scale stops following the input, well above the 30 V spec.

The measurement stack is CH1 + CH2 in series (up to 60 V, both channels isolated from
each other), while the module itself is powered from CH3 - it has to be, because CH2 is
now part of the stack. That is right at the module's lower supply limit found in E44
(about 4.9 V), so the script first checks that the module answers at 5 V and reports its
draw; a rise there means the input started clamping and the sweep stops.

Stop conditions, in order of appearance:
  * the module stops answering;
  * its supply draw jumps (input clamp or protection);
  * the reading stops tracking the stack (below 90 % of it, or a jump backwards).

Usage: python probe_hv_range.py COM6 --points 25,30,35,40,45,50,55,60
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
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--bench-scripts", default=None)
    parser.add_argument("--psu", default=DEFAULT_PSU)
    parser.add_argument("--high-channel", type=int, default=1, help="top of the stack")
    parser.add_argument("--low-channel", type=int, default=2, help="bottom of the stack")
    parser.add_argument("--supply-channel", type=int, default=3, help="module power")
    parser.add_argument("--supply-volts", type=float, default=5.0)
    parser.add_argument("--points", default="25,30,35,40,45,50,55,60")
    parser.add_argument("--limit", type=float, default=0.02)
    parser.add_argument("--settle", type=float, default=1.2)
    parser.add_argument("--max-draw-ma", type=float, default=20.0)
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dp800 import Dp800  # noqa: PLC0415

    from probe import Link, decode_voltage  # noqa: PLC0415

    points = [float(value) for value in args.points.split(",") if value.strip()]
    psu = Dp800(args.psu, "DP832")
    link = Link(args.port, 9600, "N", timeout=0.5)

    def module_voltage() -> float | None:
        words = link.read_holding(0x0020, 2, unit=args.unit).registers()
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
        # The module lives on CH3 now: check it is alive at 5 V and how much it draws.
        psu.set_current(args.supply_channel, 0.2)
        psu.set_voltage(args.supply_channel, args.supply_volts)
        psu.output(args.supply_channel, True)
        for channel in (args.high_channel, args.low_channel):
            psu.set_current(channel, args.limit)
        psu.set_voltage(args.high_channel, 0.0)
        psu.set_voltage(args.low_channel, 0.0)
        time.sleep(1.5)
        supply = psu.measure(args.supply_channel)
        print(
            f"module powered from CH{args.supply_channel} at {supply.voltage:.3f} V, "
            f"drawing {supply.current * 1000:.1f} mA"
        )
        first = module_voltage()
        if first is None:
            print("the module does not answer at this supply: raise it or check the wiring")
            raise SystemExit(3)
        if supply.current * 1000 > args.max_draw_ma:
            print(f"the draw is already {supply.current * 1000:.1f} mA, above the {args.max_draw_ma:.0f} mA limit")
            raise SystemExit(3)

        print("\n| set, V | stack, V | module, V | delta, mV | delta, % | module draw, mA |")
        print("|---|---|---|---|---|---|")
        previous: float | None = None
        for volts in points:
            stack = set_stack(volts)
            measured = module_voltage()
            supply = psu.measure(args.supply_channel)
            draw_ma = supply.current * 1000.0
            if measured is None:
                print(f"| {volts:.0f} | {stack:.2f} | no answer | | | {draw_ma:.1f} |")
                print("\nthe module stopped answering: that is the limit")
                break
            delta_mv = (measured - stack) * 1000.0
            delta_pct = (measured - stack) / stack * 100.0 if stack else 0.0
            print(
                f"| {volts:.0f} | {stack:.2f} | {measured:.2f} | {delta_mv:+.0f} | "
                f"{delta_pct:+.2f} | {draw_ma:.1f} |"
            )
            if draw_ma > args.max_draw_ma:
                print(f"\nthe module draw jumped to {draw_ma:.1f} mA: the input is clamping, stopping")
                break
            if previous is not None and measured <= previous + 0.005 and stack > previous + 0.5:
                print("\nthe reading stopped growing while the input did: saturation, stopping")
                break
            if stack > 1.0 and measured < 0.9 * stack:
                print("\nthe reading is far below the input: saturation, stopping")
                break
            previous = measured

        print("\nback to zero")
        set_stack(0.0)
        supply = psu.measure(args.supply_channel)
        print(f"  module still answers: {module_voltage()}, supply draw {supply.current * 1000:.1f} mA")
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
