"""E08: the zero point — open input, driven 0 V, and what the noise looks like.

The input pair I1 is driven by DP832 CH1. Three states are compared: the supply
channel switched off (the output relay opens, the pair is left floating), the
channel on at 0 V (a low-impedance zero), and a few samples in each state so the
spread is visible instead of a single number. The current channel is read too:
with O1 open it must stay at zero in all three states.

Usage: python probe_zero.py COM6 [--samples 5]
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from probe import Link, decode_current, decode_voltage

DEFAULT_BENCH = Path(r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
DEFAULT_PSU = "TCPIP0::192.168.1.90::5555::SOCKET"


def bench_scripts(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    from_env = os.environ.get("LAB_BENCH_SCRIPTS")
    return Path(from_env) if from_env else DEFAULT_BENCH


def sample(link: Link, unit: int, samples: int, gap: float) -> tuple[list[int], list[int]]:
    voltages: list[int] = []
    currents: list[int] = []
    for _ in range(samples):
        words = link.read_holding(0x0020, 2, unit=unit).registers()
        if len(words) == 2:
            voltages.append(words[0])
        raw_current = link.read_holding(0x0000, 2, unit=unit).registers()
        if len(raw_current) == 2:
            currents.append(raw_current[0])
        time.sleep(gap)
    return voltages, currents


def spread(values: list[int]) -> str:
    if not values:
        return "no answer"
    if len(set(values)) == 1:
        return f"{values[0]} (all {len(values)})"
    return f"{min(values)}..{max(values)}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--bench-scripts", default=None)
    parser.add_argument("--psu", default=DEFAULT_PSU)
    parser.add_argument("--channel", type=int, default=1)
    parser.add_argument("--supply-channel", type=int, default=2)
    parser.add_argument("--samples", type=int, default=5)
    parser.add_argument("--sample-gap", type=float, default=0.3)
    parser.add_argument("--settle", type=float, default=0.8)
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dp800 import Dp800  # noqa: PLC0415

    psu = Dp800(args.psu, "DP832")
    link = Link(args.port, 9600, "N", timeout=0.5)
    try:
        psu.output(args.supply_channel, True)
        psu.set_current(args.channel, 0.05)

        print("| state | excitation | voltage raw | module, V | current raw | module, mA |")
        print("|---|---|---|---|---|---|")

        psu.output(args.channel, False)
        time.sleep(args.settle)
        voltages, currents = sample(link, args.unit, args.samples, args.sample_gap)
        raw_voltage = max(voltages) if voltages else 0
        raw_current = max(currents) if currents else 0
        print(
            f"| open input | output off | {spread(voltages)} | {decode_voltage(raw_voltage):.2f} | "
            f"{spread(currents)} | {decode_current(raw_current):.0f} |"
        )

        psu.set_voltage(args.channel, 0.0)
        psu.output(args.channel, True)
        time.sleep(args.settle)
        voltages, currents = sample(link, args.unit, args.samples, args.sample_gap)
        raw_voltage = max(voltages) if voltages else 0
        raw_current = max(currents) if currents else 0
        print(
            f"| driven zero | 0,000 V on | {spread(voltages)} | {decode_voltage(raw_voltage):.2f} | "
            f"{spread(currents)} | {decode_current(raw_current):.0f} |"
        )
    finally:
        try:
            psu.output(args.channel, False)
            psu.close()
        finally:
            link.close()


if __name__ == "__main__":
    main()
