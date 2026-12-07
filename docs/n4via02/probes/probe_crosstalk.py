"""E14: do the two channels influence each other?

Both channels are wired at once. Channel 0 sits on I1/O1 with the electronic load
sinking from O1; channel 1 sits on I2/I2 with a 1 kOhm resistor across the pair,
so its voltage is driven by DP832 CH3 while its current stays zero (the resistor
bypasses the shunt). Part A steps the current in channel 0 and watches channel 1;
part B steps the voltage on channel 1 and watches channel 0. Everything is read
as pairs, because a single read of an odd address silently returns channel 0.

Usage: python probe_crosstalk.py COM6 --resistor 999.91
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
DEFAULT_LOAD = "TCPIP0::192.168.1.98::5555::SOCKET"


def bench_scripts(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    from_env = os.environ.get("LAB_BENCH_SCRIPTS")
    return Path(from_env) if from_env else DEFAULT_BENCH


def read_all(link: Link, unit: int, samples: int, gap: float) -> dict[str, int] | None:
    rows: list[tuple[int, int, int, int]] = []
    for _ in range(samples):
        currents = link.read_holding(0x0000, 2, unit=unit).registers()
        voltages = link.read_holding(0x0020, 2, unit=unit).registers()
        if len(currents) == 2 and len(voltages) == 2:
            rows.append((currents[0], currents[1], voltages[0], voltages[1]))
        time.sleep(gap)
    if not rows:
        return None
    median = [round(statistics.median(column)) for column in zip(*rows, strict=True)]
    return {"i0": median[0], "i1": median[1], "u0": median[2], "u1": median[3]}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--bench-scripts", default=None)
    parser.add_argument("--psu", default=DEFAULT_PSU)
    parser.add_argument("--load", default=DEFAULT_LOAD)
    parser.add_argument("--channel", type=int, default=1, help="source for channel 0")
    parser.add_argument("--other-channel", type=int, default=3, help="source for channel 1")
    parser.add_argument("--supply-channel", type=int, default=2, help="module power channel")
    parser.add_argument("--resistor", type=float, default=999.91, help="R across I2, ohm")
    parser.add_argument("--volts", type=float, default=5.0)
    parser.add_argument("--other-volts", type=float, default=5.0)
    parser.add_argument("--load-points", default="0,0.1,0.3,0.5")
    parser.add_argument("--other-points", default="5,10,15,20")
    parser.add_argument("--settle", type=float, default=1.2)
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument("--sample-gap", type=float, default=0.25)
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dl3000 import Dl3000  # noqa: PLC0415
    from drivers.dp800 import Dp800  # noqa: PLC0415

    psu = Dp800(args.psu, "DP832")
    load = Dl3000(args.load, "DL3031A")
    link = Link(args.port, 9600, "N", timeout=0.5)
    try:
        psu.output(args.supply_channel, True)
        psu.set_current(args.channel, 1.2)
        psu.set_voltage(args.channel, args.volts)
        psu.output(args.channel, True)
        psu.set_current(args.other_channel, 0.05)
        psu.set_voltage(args.other_channel, args.other_volts)
        psu.output(args.other_channel, True)
        time.sleep(args.settle)

        load.set_current_range(6.0)
        load.ensure_fixed_mode()
        load.set_mode("CC")
        load.set_von(0.0)
        load.set_level(0.0)
        load.input(False)

        print(
            f"channel 0: CH{args.channel} {args.volts:g} V on I1, load on O1; "
            f"channel 1: CH{args.other_channel} {args.other_volts:g} V on I2 with "
            f"{args.resistor:.2f} Ohm across"
        )

        print("\n--- A. current in channel 0, look at channel 1 ---")
        print("| load, mA | psu CH1, mA | i0 (mA) | u1 raw | u1, V | i1 raw | i1, mA |")
        print("|---|---|---|---|---|---|---|")
        limit = max(float(value) for value in args.load_points.split(",") if value.strip())
        load.set_level(limit)
        load.input(limit > 0.0)
        time.sleep(args.settle * 2)
        drained = load.measure()
        if limit > 0.0 and drained.current < limit * 0.5:
            print(
                f"the load does not sink: asked {limit * 1000:.0f} mA, it shows "
                f"{drained.current * 1000:.0f} mA at {drained.voltage:.2f} V — part A gives nothing"
            )
            load.input(False)

        before = None
        for amps in [float(value) for value in args.load_points.split(",") if value.strip()]:
            load.set_level(amps)
            load.input(amps > 0.0)
            time.sleep(args.settle)
            snapshot = read_all(link, args.unit, args.samples, args.sample_gap)
            if snapshot is None:
                print(f"| {amps * 1000:.0f} | | no answer | | | | |")
                continue
            if before is None:
                before = snapshot
            print(
                f"| {amps * 1000:.0f} | {psu.measure(args.channel).current * 1000.0:.1f} | "
                f"{decode_current(snapshot['i0']):.0f} | {snapshot['u1']} | "
                f"{decode_voltage(snapshot['u1']):.2f} | {snapshot['i1']} | "
                f"{decode_current(snapshot['i1']):.0f} |"
            )
        load.set_level(0.0)
        load.input(False)

        print("\n--- B. voltage in channel 1, look at channel 0 ---")
        print("| CH3, V | psu CH3, V | u1 raw | u1, V | i0 raw | i0, mA | u0 raw | u0, V |")
        print("|---|---|---|---|---|---|---|---|")
        first = None
        for volts in [float(value) for value in args.other_points.split(",") if value.strip()]:
            psu.set_voltage(args.other_channel, volts)
            time.sleep(args.settle)
            snapshot = read_all(link, args.unit, args.samples, args.sample_gap)
            if snapshot is None:
                print(f"| {volts:.2f} | | no answer | | | | | |")
                continue
            if first is None:
                first = snapshot
            print(
                f"| {volts:.2f} | {psu.measure(args.other_channel).voltage:.4f} | {snapshot['u1']} | "
                f"{decode_voltage(snapshot['u1']):.2f} | {snapshot['i0']} | "
                f"{decode_current(snapshot['i0']):.0f} | {snapshot['u0']} | "
                f"{decode_voltage(snapshot['u0']):.2f} |"
            )
    finally:
        try:
            load.input(False)
            load.close()
        finally:
            try:
                psu.output(args.channel, False)
                psu.output(args.other_channel, False)
            finally:
                psu.close()
                link.close()


if __name__ == "__main__":
    main()
