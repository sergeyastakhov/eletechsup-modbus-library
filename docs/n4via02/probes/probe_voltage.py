"""E06/E07: voltage staircase on the input pair I1 (the source side).

The reference is the DP832 readback (its own tolerance is printed next to the
error, so a verdict is never overstated). The module power stays on; only the
excitation channel is switched. O1 stays open, so the current is zero.

Usage: python probe_voltage.py [COM6] [--channel 1] [--supply-channel 2]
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
DEFAULT_POINTS = "0.1,0.5,1,2,5,10,12,15,20,24,28,30"


def bench_scripts(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    from_env = os.environ.get("LAB_BENCH_SCRIPTS")
    return Path(from_env) if from_env else DEFAULT_BENCH


def reference_tolerance(volts: float) -> float:
    """DP832 CH1/CH2 readback: 0.05 % + 10 mV."""
    return 0.0005 * volts + 0.010


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--bench-scripts", default=None)
    parser.add_argument("--psu", default=DEFAULT_PSU)
    parser.add_argument("--model", default="DP832")
    parser.add_argument("--channel", type=int, default=1, help="excitation channel")
    parser.add_argument("--supply-channel", type=int, default=2, help="module power channel")
    parser.add_argument("--points", default=DEFAULT_POINTS)
    parser.add_argument("--settle", type=float, default=0.5)
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument("--sample-gap", type=float, default=0.3)
    parser.add_argument("--limit", type=float, default=0.05, help="excitation current limit")
    parser.add_argument("--reverse", action="store_true", help="also sweep backwards (E07)")
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dp800 import Dp800  # noqa: PLC0415

    points = [float(value) for value in args.points.split(",") if value.strip()]
    link = Link(args.port, 9600, "N", timeout=0.5)
    psu = Dp800(args.psu, args.model)
    try:
        print(f"psu {psu.idn}; module power on CH{args.supply_channel} stays on")
        print(
            f"excitation CH{args.channel}, limit {args.limit} A; "
            f"{len(points)} points x {args.samples} samples, settle {args.settle} s"
        )
        psu.output(args.supply_channel, True)
        psu.set_current(args.channel, args.limit)

        def sweep(order: list[float], title: str) -> None:
            print(f"\n--- {title} ---")
            print("| set, V | ref, V | raw CH0 | module, V | delta, mV | delta, % | ref tol, mV |")
            print("|---|---|---|---|---|---|---|")
            for volts in order:
                psu.set_voltage(args.channel, volts)
                time.sleep(args.settle)
                reference = psu.measure(args.channel).voltage
                raws = []
                for _ in range(args.samples):
                    result = link.read_holding(0x0020, 2, unit=args.unit)
                    words = result.registers()
                    if len(words) == 2:
                        raws.append(words[0])
                    time.sleep(args.sample_gap)
                if not raws:
                    print(f"| {volts:.2f} | {reference:.4f} | no answer | — | — | — | — |")
                    continue
                raw = round(statistics.median(raws))
                module = raw / 100.0
                delta_mv = (module - reference) * 1000.0
                delta_pct = (module - reference) / reference * 100.0 if reference else 0.0
                print(
                    f"| {volts:.2f} | {reference:.4f} | {raw} | {module:.2f} | "
                    f"{delta_mv:+.0f} | {delta_pct:+.2f} | {reference_tolerance(reference) * 1000:.1f} |"
                )
                other = link.read_holding(0x0020, 2, unit=args.unit).registers()
                if len(other) == 2 and other[1] != 0:
                    print(f"|   CH1 voltage moved: {other[1] / 100:.2f} V | | | | | | |")
        psu.output(args.channel, True)
        sweep(points, "E06 forward")
        if args.reverse:
            sweep(list(reversed(points)), "E07 reverse")
    finally:
        try:
            psu.output(args.channel, False)
            psu.close()
        finally:
            link.close()
        print("\nexcitation off; module power left as it was on the supply")


if __name__ == "__main__":
    main()
