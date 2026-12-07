"""E09: the top of the voltage range, using CH1 and CH3 in series.

The module is rated 0-30 V, so the interesting question is what happens just above
that: does the scale saturate, wrap, or keep counting? DP832 CH1 (0-30 V) is
isolated from CH3 (0-5 V), while CH2 and CH3 share the minus, so CH1 in series
with CH3 gives 0-35 V referenced to the module's own ground, and CH2 stays free for
the module supply. That keeps the power cycling automatic and puts no stress on the
supply's isolation.

Series rules from the manual: equal current limits, all channels in CV. The load
here is the module's 34,7 MOhm divider, about 1 uA at 35 V, so CV holds trivially.

Usage: python probe_voltage_stack.py COM6 --points 25,28,30,30.5,31,32,33,34,35
"""

from __future__ import annotations

import argparse
import os
import statistics
import sys
import time
from pathlib import Path

from probe import Link, decode_current, decode_voltage

DEFAULT_BENCH = Path(r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
DEFAULT_PSU = "TCPIP0::192.168.1.90::5555::SOCKET"
# Above this the module is outside its documented range; the plan asked for a small
# overshoot, not for a stress test.
CEILING_V = 35.0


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
    parser.add_argument("--high-channel", type=int, default=1, help="the 0-30 V channel on top")
    parser.add_argument("--stack-channel", type=int, default=3, help="the 0-5 V channel below")
    parser.add_argument("--supply-channel", type=int, default=2, help="module power")
    parser.add_argument("--supply-volts", type=float, default=12.0)
    parser.add_argument("--points", default="25,28,30,30.5,31,32,33,34,35")
    parser.add_argument("--limit", type=float, default=0.01)
    parser.add_argument("--settle", type=float, default=0.8)
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument("--sample-gap", type=float, default=0.3)
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dp800 import Dp800  # noqa: PLC0415

    points = [float(value) for value in args.points.split(",") if value.strip()]
    if max(points) > CEILING_V:
        print(f"refusing: {max(points):g} V is above the {CEILING_V:g} V ceiling of this test")
        raise SystemExit(2)

    psu = Dp800(args.psu, "DP832")
    link = Link(args.port, 9600, "N", timeout=0.5)
    try:
        psu.set_current(args.supply_channel, 0.1)
        psu.set_voltage(args.supply_channel, args.supply_volts)
        psu.output(args.supply_channel, True)
        for channel in (args.high_channel, args.stack_channel):
            psu.set_current(channel, args.limit)
        time.sleep(0.5)

        print(
            f"stack: CH{args.high_channel} (0-30 V) on top, CH{args.stack_channel} (0-5 V) below, "
            f"module power on CH{args.supply_channel} stays on"
        )
        print(
            "\n| set, V | CH1 set | CH3 set | CH1, V | CH3, V | stack, V | raw | module, V | "
            "delta, mV | delta, % |"
        )
        print("|---|---|---|---|---|---|---|---|---|---|")
        for target in points:
            high = min(target, 30.0)
            low = round(target - high, 3)
            psu.set_voltage(args.high_channel, high)
            psu.set_voltage(args.stack_channel, low)
            psu.output(args.high_channel, True)
            psu.output(args.stack_channel, True)
            time.sleep(args.settle)
            measured_high = psu.measure(args.high_channel)
            measured_low = psu.measure(args.stack_channel)
            stack = measured_high.voltage + measured_low.voltage
            raws: list[int] = []
            for _ in range(args.samples):
                words = link.read_holding(0x0020, 2, unit=args.unit).registers()
                if len(words) == 2:
                    raws.append(words[0])
                time.sleep(args.sample_gap)
            if not raws:
                print(
                    f"| {target:.2f} | {high:.2f} | {low:.2f} | {measured_high.voltage:.4f} | "
                    f"{measured_low.voltage:.4f} | {stack:.4f} | no answer | | | |"
                )
                continue
            raw = round(statistics.median(raws))
            module = decode_voltage(raw)
            delta_mv = (module - stack) * 1000.0
            delta_percent = (module - stack) / stack * 100.0 if stack else 0.0
            spread = ""
            if len(set(raws)) > 1:
                spread = f" (spread {min(raws)}..{max(raws)})"
            print(
                f"| {target:.2f} | {high:.2f} | {low:.2f} | {measured_high.voltage:.4f} | "
                f"{measured_low.voltage:.4f} | {stack:.4f} | {raw}{spread} | {module:.2f} | "
                f"{delta_mv:+.0f} | {delta_percent:+.2f} |"
            )

        currents = link.read_holding(0x0000, 2, unit=args.unit).registers()
        if len(currents) == 2:
            print(f"\ncurrent channel while only the divider is connected: "
                  f"{decode_current(currents[0]):.0f} mA")
        print(f"supply CH{args.supply_channel}: {psu.measure(args.supply_channel).current * 1000:.1f} mA "
              f"(the module itself)")
    finally:
        try:
            psu.output(args.high_channel, False)
            psu.output(args.stack_channel, False)
        finally:
            psu.close()
            link.close()


if __name__ == "__main__":
    main()
