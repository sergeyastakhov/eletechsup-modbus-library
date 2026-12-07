"""E02: what is actually between the terminals, with the module unpowered.

The LCR meter measures one pair at a time, because the pairs have to be clipped by
hand. Each run takes three readings at 1 kHz on the slow speed and prints the
median, so a wandering value is visible instead of hidden. The module must be
unpowered and the source and load leads taken off.

Usage:
  python probe_continuity.py --label "I1- to O1-" --expect 0.107
  python probe_continuity.py --label "I1+ to O1+"
"""

from __future__ import annotations

import argparse
import os
import statistics
import sys
import time
from pathlib import Path

DEFAULT_BENCH = Path(r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
DEFAULT_METER = "ASRL7::INSTR"


def bench_scripts(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    from_env = os.environ.get("LAB_BENCH_SCRIPTS")
    return Path(from_env) if from_env else DEFAULT_BENCH


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", required=True, help="which pair is clipped, for the record")
    parser.add_argument("--expect", type=float, default=None, help="expected ohms")
    parser.add_argument("--meter", default=DEFAULT_METER)
    parser.add_argument("--bench-scripts", default=None)
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument("--frequency", type=int, default=1000)
    parser.add_argument(
        "--supply-off",
        action="store_true",
        help="switch the source and module-supply channels off first (the leads must still be taken off)",
    )
    parser.add_argument("--psu", default="TCPIP0::192.168.1.90::5555::SOCKET")
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    if args.supply_off:
        from drivers.dp800 import Dp800  # noqa: PLC0415

        psu = Dp800(args.psu, "DP832")
        try:
            for channel in (1, 2):
                psu.output(channel, False)
        finally:
            psu.close()
        print("source and module supply switched off")

    from drivers.ut622 import Ut622  # noqa: PLC0415

    meter = Ut622(args.meter, "UT622C")
    readings: list[float] = []
    try:
        meter.set_primary("R")
        meter.set_secondary("Q")
        meter.set_frequency(args.frequency)
        meter.set_speed("SLOW")
        meter.set_auto_range(True)
        time.sleep(0.5)
        for _ in range(args.samples):
            readings.append(meter.trigger().primary)
            time.sleep(0.4)
    finally:
        meter.close()

    median = statistics.median(readings)
    spread = f"{min(readings):.4f}..{max(readings):.4f}"
    line = f"{args.label}: {median:.4f} Ohm (spread {spread}, {len(readings)} readings)"
    if args.expect is not None:
        delta = median - args.expect
        percent = delta / args.expect * 100.0 if args.expect else 0.0
        line += f", expected {args.expect:.4f} ({delta:+.4f} Ohm, {percent:+.1f} %)"
    print(line)


if __name__ == "__main__":
    main()
