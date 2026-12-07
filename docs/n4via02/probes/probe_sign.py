"""E13: does the module report reverse current, or clamp it to zero?

The wiring is deliberately reversed: the source sits on O1 and the load on I1.
The current then runs PSU+ -> O1+ -> I1+ -> load -> I1- -> shunt -> O1- -> PSU-,
which is the opposite direction through the module's shunt. Two magnitudes are
used: a 1 kOhm resistor on I1 (a few mA) and the electronic load on I1 (up to an
amp). The small currents tell a clamp from a dead zone; the large ones tell a
clamp from wraparound, and those are very different things for the library.

Every mapped read-only register is read at each point, so a hidden sign or
direction flag cannot hide: whatever moves between the zero point and full drive
is printed as a diff.

Usage:
  python probe_sign.py COM6 --resistor 999.91 --volts 0,3,5,8,12
  python probe_sign.py COM6 --resistor 999.91 --load-points 0,0.05,0.1,0.3,0.5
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
DEFAULT_LOAD = "TCPIP0::192.168.1.98::5555::SOCKET"
SHUNT_OHM = 0.107

# Read-only blocks that answer on this firmware; settings are skipped on purpose.
BLOCKS = (
    (0x0000, 2),
    (0x0020, 2),
    (0x00A0, 4),
)


def bench_scripts(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    from_env = os.environ.get("LAB_BENCH_SCRIPTS")
    return Path(from_env) if from_env else DEFAULT_BENCH


def read_map(link: Link, unit: int) -> dict[str, int] | None:
    """Read every answering read-only register once; None if the module is silent."""
    snapshot: dict[str, int] = {}
    for address, count in BLOCKS:
        words = link.read_holding(address, count, unit=unit).registers()
        if len(words) != count:
            return None
        for offset, word in enumerate(words):
            snapshot[f"0x{address + offset:04X}"] = word
    return snapshot


def diff_points(snapshots: dict[float, dict[str, int]], label: str) -> None:
    if len(snapshots) < 2:
        return
    print(f"\nregister diff against the lowest point ({min(snapshots):g} {label}):")
    reference_point = min(snapshots)
    reference = snapshots[reference_point]
    changes = 0
    for address, value in reference.items():
        for point in sorted(snapshots):
            other = snapshots[point].get(address, value)
            if other != value:
                print(f"  {address}: {value} at {reference_point:g} -> {other} at {point:g} {label}")
                changes += 1
                break
    if not changes:
        print("  no register moved: no sign bit, no direction flag, no wrap")


def run_volts(args: argparse.Namespace, psu, link) -> None:
    points = [float(value) for value in args.volts.split(",") if value.strip()]
    total = args.resistor + SHUNT_OHM
    print(
        "\n| set, V | psu, V | psu, mA | reverse I (U/R), mA | raw I CH0 | module, mA | "
        "raw U CH0 | module, V |"
    )
    print("|---|---|---|---|---|---|---|---|")
    snapshots: dict[float, dict[str, int]] = {}
    for volts in points:
        psu.set_voltage(args.channel, volts)
        psu.output(args.channel, volts > 0.0)
        time.sleep(args.settle)
        driven = psu.measure(args.channel)
        expected_ma = driven.voltage / total * 1000.0 if volts > 0.0 else 0.0
        snapshot = read_map(link, args.unit)
        if snapshot is None:
            print(f"| {volts:.2f} | {driven.voltage:.4f} | | {expected_ma:.2f} | no answer | | | |")
            continue
        snapshots[volts] = snapshot
        raw_current = snapshot["0x0000"]
        raw_voltage = snapshot["0x0020"]
        print(
            f"| {volts:.2f} | {driven.voltage:.4f} | {driven.current * 1000.0:.2f} | "
            f"{expected_ma:.2f} | {raw_current} | {decode_current(raw_current):.0f} | "
            f"{raw_voltage} | {decode_voltage(raw_voltage):.2f} |"
        )
    diff_points(snapshots, "V")


def run_load(args: argparse.Namespace, psu, load, link) -> None:
    points = [float(value) for value in args.load_points.split(",") if value.strip()]
    total = args.resistor + SHUNT_OHM
    print(
        f"\nsource CH{args.channel} {args.source_volts:g} V, load in CC on I1 "
        f"(resistor {args.resistor:.4f} Ohm stays in parallel)"
    )
    print("\n| set load, mA | load, mA | psu, mA | reverse I, mA | raw I CH0 | module, mA | raw U CH0 | module, V |")
    print("|---|---|---|---|---|---|---|---|")
    snapshots: dict[float, dict[str, int]] = {}
    load.set_current_range(6.0)
    load.ensure_fixed_mode()
    load.set_mode("CC")
    load.set_von(0.0)
    load.set_level(points[0])
    load.input(points[0] > 0.0)
    time.sleep(args.settle)
    for amps in points:
        load.set_level(amps)
        load.input(amps > 0.0)
        time.sleep(args.settle)
        drained = load.measure()
        supplied = psu.measure(args.channel)
        expected_ma = drained.current * 1000.0 + supplied.voltage / total * 1000.0
        snapshot = read_map(link, args.unit)
        if snapshot is None:
            print(f"| {amps * 1000:.0f} | | | {expected_ma:.1f} | no answer | | | |")
            continue
        snapshots[amps] = snapshot
        raw_current = snapshot["0x0000"]
        raw_voltage = snapshot["0x0020"]
        print(
            f"| {amps * 1000:.0f} | {drained.current * 1000.0:.1f} | "
            f"{supplied.current * 1000.0:.1f} | {expected_ma:.1f} | {raw_current} | "
            f"{decode_current(raw_current):.0f} | {raw_voltage} | {decode_voltage(raw_voltage):.2f} |"
        )
    diff_points(snapshots, "A of load")
    load.set_level(0.0)
    load.input(False)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--bench-scripts", default=None)
    parser.add_argument("--psu", default=DEFAULT_PSU)
    parser.add_argument("--load", default=DEFAULT_LOAD)
    parser.add_argument("--channel", type=int, default=1, help="source channel wired to O1")
    parser.add_argument("--supply-channel", type=int, default=2, help="module power channel")
    parser.add_argument("--supply-volts", type=float, default=12.0)
    parser.add_argument("--resistor", type=float, required=True, help="measured R on I1, ohm")
    parser.add_argument("--volts", default="0,3,5,8,12", help="mode A: drive voltages")
    parser.add_argument("--load-points", default=None, help="mode B: load currents, A")
    parser.add_argument("--source-volts", type=float, default=5.0, help="mode B: fixed source")
    parser.add_argument("--limit", type=float, default=0.05)
    parser.add_argument("--settle", type=float, default=1.2)
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dl3000 import Dl3000  # noqa: PLC0415
    from drivers.dp800 import Dp800  # noqa: PLC0415

    if args.load_points:
        args.limit = max(args.limit, max(float(v) for v in args.load_points.split(",") if v.strip()) * 1.5)
    total = args.resistor + SHUNT_OHM
    if not args.load_points:
        worst = max(float(v) * float(v) / total for v in args.volts.split(",") if v.strip())
        print(
            f"reversed wiring: source on O1, resistor {args.resistor:.4f} Ohm on I1 "
            f"(+{SHUNT_OHM} shunt = {total:.4f}); resistor power stays below {worst:.3f} W"
        )
        if worst > 0.2:
            print("refusing: more than 0,2 W in a 0,25 W resistor")
            raise SystemExit(2)
    else:
        print(
            f"reversed wiring: source on O1, load and {args.resistor:.4f} Ohm resistor on I1 "
            f"(+{SHUNT_OHM} shunt)"
        )

    psu = Dp800(args.psu, "DP832")
    load = Dl3000(args.load, "DL3031A") if args.load_points else None
    link = Link(args.port, 9600, "N", timeout=0.5)
    try:
        psu.set_current(args.supply_channel, 0.1)
        psu.set_voltage(args.supply_channel, args.supply_volts)
        psu.output(args.supply_channel, True)
        psu.set_current(args.channel, args.limit)
        if load is not None:
            psu.set_voltage(args.channel, args.source_volts)
            psu.output(args.channel, True)
        time.sleep(0.5)

        probe = read_map(link, args.unit)
        if probe is None:
            print("the module does not answer: check its power (supply channel) first")
            raise SystemExit(3)

        if load is not None:
            run_load(args, psu, load, link)
        else:
            run_volts(args, psu, link)
    finally:
        # The module supply stays on: switching every channel off is what made the
        # module look dead in earlier runs.
        try:
            if load is not None:
                load.input(False)
                load.close()
        finally:
            try:
                psu.output(args.channel, False)
            finally:
                psu.close()
                link.close()


if __name__ == "__main__":
    main()
