"""E22: how fast the reported voltage follows a step on the input pair I1.

Steps I1 from 5 V to 25 V while polling 0x0020, then prints every change with
its timestamp: the delay to the first new value, the settle time and the
plateau structure (an averaging module shows several intermediate steps).
"""

from __future__ import annotations

import argparse
import os
import statistics
import sys
import time
from pathlib import Path

from probe import Link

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
    parser.add_argument("--model", default="DP832")
    parser.add_argument("--channel", type=int, default=1)
    parser.add_argument("--supply-channel", type=int, default=2)
    parser.add_argument("--from-volts", type=float, default=5.0)
    parser.add_argument("--to-volts", type=float, default=25.0)
    parser.add_argument("--before", type=float, default=1.5, help="seconds at the low level")
    parser.add_argument("--after", type=float, default=4.0, help="seconds at the high level")
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dp800 import Dp800  # noqa: PLC0415

    psu = Dp800(args.psu, args.model)
    link = Link(args.port, 9600, "N", timeout=0.3)
    samples: list[tuple[float, int]] = []
    try:
        psu.output(args.supply_channel, True)
        psu.set_current(args.channel, 0.05)
        psu.set_voltage(args.channel, args.from_volts)
        psu.output(args.channel, True)
        time.sleep(1.0)

        started = time.perf_counter()
        step_at = None
        while time.perf_counter() - started < args.before + args.after:
            now = time.perf_counter() - started
            if step_at is None and now >= args.before:
                psu.set_voltage(args.channel, args.to_volts)
                step_at = time.perf_counter() - started
            result = link.read_holding(0x0020, 2, unit=args.unit)
            words = result.registers()
            if len(words) == 2:
                samples.append((time.perf_counter() - started, words[0]))
    finally:
        psu.output(args.channel, False)
        psu.close()
        link.close()

    if not samples or step_at is None:
        print("no samples or no step")
        raise SystemExit(1)

    intervals = [(samples[i][0] - samples[i - 1][0]) * 1000 for i in range(1, len(samples))]
    print(
        f"samples {len(samples)}, poll interval median {statistics.median(intervals):.0f} ms, "
        f"step at {step_at:.3f} s"
    )
    print("changes:")
    previous = None
    first_new = None
    for timestamp, raw in samples:
        if previous is None or raw != previous:
            mark = ""
            if timestamp >= step_at and first_new is None:
                first_new = timestamp
                mark = "  <- first value after the step"
            print(f"  {timestamp:6.3f} s  raw={raw:5d} ({raw / 100:5.2f} V){mark}")
            previous = raw
    final = samples[-1][1]
    settled = next(
        (timestamp for timestamp, raw in samples if timestamp >= step_at and abs(raw - final) <= 1),
        None,
    )
    print(f"final raw {final} ({final / 100:.2f} V)")
    if first_new is not None:
        print(f"delay step -> first new value: {(first_new - step_at) * 1000:.0f} ms")
    if settled is not None:
        print(f"settle to within 1 LSB: {(settled - step_at) * 1000:.0f} ms")


if __name__ == "__main__":
    main()
