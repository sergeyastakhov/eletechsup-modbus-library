"""E45, second pass: the deviation drift instead of the absolute readings.

Two corrections against the first pass:

* after the stack is set, the DP832's output capacitors charge through the current
  limit, so the readback sags for a while. The script waits until the current falls
  back to the microampere floor and the voltage stops moving, and only then reads;
* module 1 was calibrated for voltage (0x0060), module 2 was not, so their absolute
  readings differ by the calibration, not by the hardware. What matters is how each
  module's *deviation* from the input changes with the input, so the deviation at 12 V
  is taken as the reference for each unit and the drift is reported against it.

Usage: python probe_hv_slope.py --units 1,2 --points 12,20,30,34,36,37,38,40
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
    parser.add_argument("--units", default="1,2")
    parser.add_argument("--high-channel", type=int, default=1)
    parser.add_argument("--low-channel", type=int, default=2)
    parser.add_argument("--points", default="12,20,30,34,36,37,38,40")
    parser.add_argument("--limit", type=float, default=0.02)
    parser.add_argument("--settle-max", type=float, default=20.0)
    parser.add_argument("--current-floor-ma", type=float, default=2.0)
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

    def stack_voltage() -> float:
        return psu.measure(args.high_channel).voltage + psu.measure(args.low_channel).voltage

    def settle() -> float:
        """Wait out the charging of the supply's output capacitors."""
        started = time.monotonic()
        previous = None
        stable_since = None
        while time.monotonic() - started < args.settle_max:
            current = max(
                psu.measure(args.high_channel).current,
                psu.measure(args.low_channel).current,
            ) * 1000.0
            value = stack_voltage()
            if previous is not None and abs(value - previous) < 0.02:
                stable_since = stable_since or time.monotonic()
                if time.monotonic() - stable_since > 0.8 and current <= args.current_floor_ma:
                    return value
            else:
                stable_since = None
            previous = value
            time.sleep(0.2)
        print(f"  warning: the stack did not settle in {args.settle_max:g} s")
        return stack_voltage()

    try:
        for channel in (args.high_channel, args.low_channel):
            psu.set_current(channel, args.limit)
        psu.set_voltage(args.high_channel, 0.0)
        psu.set_voltage(args.low_channel, 0.0)
        psu.output(args.low_channel, True)
        psu.output(args.high_channel, True)
        time.sleep(1.0)

        header = "| set, V | stack, V | " + " | ".join(f"u{unit}, V" for unit in units)
        header += " | " + " | ".join(f"dev{unit}, mV" for unit in units)
        header += " | " + " | ".join(f"drift{unit}, mV" for unit in units) + " |"
        print(header)
        print("|" + "---|" * (2 + 3 * len(units)))

        reference: dict[int, float] = {}
        for volts in points:
            high = min(volts, 30.0)
            low = max(0.0, round(volts - high, 2))
            psu.set_voltage(args.high_channel, high)
            psu.set_voltage(args.low_channel, low)
            stack = settle()
            values = {unit: read_voltage(unit) for unit in units}
            deviations = {
                unit: (values[unit] - stack) * 1000.0 if values[unit] is not None else float("nan")
                for unit in units
            }
            if volts == points[0]:
                reference = dict(deviations)
            drifts = {unit: deviations[unit] - reference.get(unit, 0.0) for unit in units}
            print(
                f"| {volts:.1f} | {stack:.2f} | "
                + " | ".join(
                    "-" if values[unit] is None else f"{values[unit]:.2f}" for unit in units
                )
                + " | "
                + " | ".join(f"{deviations[unit]:+.0f}" for unit in units)
                + " | "
                + " | ".join(f"{drifts[unit]:+.0f}" for unit in units)
                + " |"
            )

        print(f"\ndeviation is taken against the first point ({points[0]:g} V) for each unit")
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
