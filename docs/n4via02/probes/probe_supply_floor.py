"""E44: how low the supply can go before the modules stop working.

Both modules sit on the bus and both are fed from CH2. The supply is walked down from
8 V (the bottom of the spec) to 0.5 V and at every point three things are recorded:
whether each module answers at all (three attempts, so a slow start is not mistaken for
a failure), what it reports for the applied input voltage, and whether it still answers
after the supply is raised again.

The input voltage comes from CH1 through the modules' I1 pairs, which are wired in
parallel, so both should read the same number at every point.

Usage: python probe_supply_floor.py COM6 --first 1 --second 2 --volts 5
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
    parser.add_argument("--first", type=int, default=1)
    parser.add_argument("--second", type=int, default=2)
    parser.add_argument("--supply-channel", type=int, default=2)
    parser.add_argument("--input-channel", type=int, default=1)
    parser.add_argument("--volts", type=float, default=5.0, help="input voltage for both channels")
    parser.add_argument("--points", default="8,7,6,5.5,5,4.5,4,3.5,3,2.5,2,1.5,1,0.5")
    parser.add_argument("--settle", type=float, default=1.5)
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

    def read_voltage(unit: int) -> tuple[str, float | None]:
        for _attempt in range(3):
            result = link.read_holding(0x0020, 2, unit=unit)
            words = result.registers()
            if len(words) == 2:
                return "ok", decode_voltage(words[0])
            time.sleep(0.1)
        return "no answer", None

    try:
        # A known input on both channels: the modules' I1 pairs are in parallel.
        psu.set_current(args.input_channel, 0.05)
        psu.set_voltage(args.input_channel, args.volts)
        psu.output(args.input_channel, True)
        time.sleep(1.0)
        print(f"input for both modules: {args.volts:g} V on their I1 pairs")

        print(
            "\n| supply, V | answer 1 | volts 1 | answer 2 | volts 2 | draw, mA |"
        )
        print("|---|---|---|---|---|---|")
        for volts in points:
            psu.set_voltage(args.supply_channel, volts)
            psu.output(args.supply_channel, True)
            time.sleep(args.settle)
            state_one, value_one = read_voltage(args.first)
            state_two, value_two = read_voltage(args.second)
            drawn = psu.measure(args.supply_channel).current * 1000.0
            print(
                f"| {volts:.1f} | {state_one} | "
                f"{'-' if value_one is None else f'{value_one:.2f}'} | {state_two} | "
                f"{'-' if value_two is None else f'{value_two:.2f}'} | {drawn:.1f} |"
            )

        print("\nback to 12 V:")
        psu.set_voltage(args.supply_channel, 12.0)
        time.sleep(2.0)
        for unit in (args.first, args.second):
            state, value = read_voltage(unit)
            settings = link.read_holding(0x00FA, 6, unit=unit).registers()
            print(f"  unit {unit}: {state}, reads {value}, settings {settings}")
    finally:
        try:
            psu.set_voltage(args.supply_channel, 12.0)
        finally:
            psu.output(args.input_channel, False)
            psu.close()
            link.close()


if __name__ == "__main__":
    main()
