"""E15: what happens above the rated 1 A.

The load sinks a little more than the module's rated current in short bursts (2 s)
with the supply limited to 3 A. Between bursts the current goes back to 0,5 A so
the recovery is visible. The register is watched during the burst: a saturated
value, a wrapped one and a dropped frame are three different failure modes and
only the raw number tells them apart.

Risky by design: the shunt and the load warm up. Bursts are short and the last
one is the biggest.

Usage: python probe_overload.py COM6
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


def read_pair(link: Link, unit: int) -> dict[str, int] | None:
    currents = link.read_holding(0x0000, 2, unit=unit).registers()
    voltages = link.read_holding(0x0020, 2, unit=unit).registers()
    if len(currents) != 2 or len(voltages) != 2:
        return None
    return {"i0": currents[0], "i1": currents[1], "u0": voltages[0], "u1": voltages[1]}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--bench-scripts", default=None)
    parser.add_argument("--psu", default=DEFAULT_PSU)
    parser.add_argument("--load", default=DEFAULT_LOAD)
    parser.add_argument("--channel", type=int, default=1)
    parser.add_argument("--supply-channel", type=int, default=2)
    parser.add_argument("--volts", type=float, default=5.0)
    parser.add_argument("--limit", type=float, default=3.0)
    parser.add_argument("--bursts", default="1.05,1.10", help="currents above 1 A, A")
    parser.add_argument("--burst-seconds", type=float, default=2.0)
    parser.add_argument("--baseline", type=float, default=0.5)
    parser.add_argument("--settle", type=float, default=1.2)
    parser.add_argument("--samples", type=int, default=3)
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
        psu.set_current(args.channel, args.limit)
        psu.set_voltage(args.channel, args.volts)
        psu.output(args.channel, True)
        load.set_current_range(6.0)
        load.ensure_fixed_mode()
        load.set_mode("CC")
        load.set_von(0.0)
        load.input(False)
        time.sleep(0.5)

        print("| stage | set, mA | load, mA | psu, mA | raw i0 | module, mA | raw u0 | module, V |")
        print("|---|---|---|---|---|---|---|---|")

        def observe(stage: str, amps: float) -> None:
            readings: list[dict[str, int]] = []
            started = time.monotonic()
            while time.monotonic() - started < args.burst_seconds:
                snapshot = read_pair(link, args.unit)
                if snapshot is not None:
                    readings.append(snapshot)
                time.sleep(0.05)
            drained = load.measure()
            supplied = psu.measure(args.channel)
            if not readings:
                print(f"| {stage} | {amps * 1000:.0f} | {drained.current * 1000:.1f} | "
                      f"{supplied.current * 1000:.1f} | no answer | | | |")
                return
            raw = round(statistics.median([item["i0"] for item in readings]))
            raw_voltage = round(statistics.median([item["u0"] for item in readings]))
            print(
                f"| {stage} | {amps * 1000:.0f} | {drained.current * 1000:.1f} | "
                f"{supplied.current * 1000:.1f} | {raw} | {decode_current(raw):.0f} | "
                f"{raw_voltage} | {decode_voltage(raw_voltage):.2f} |"
            )
            low = min(item["i0"] for item in readings)
            high = max(item["i0"] for item in readings)
            if low != high:
                print(f"| {stage} spread | | | | {low}..{high} | | | |")

        load.set_level(args.baseline)
        load.input(True)
        time.sleep(2.5)  # the load soft-starts
        baseline = read_pair(link, args.unit)
        if baseline is None:
            print("no answer at the baseline current")
            raise SystemExit(3)
        if load.measure().current < args.baseline * 0.8:
            print(
                f"the load does not sink {args.baseline * 1000:.0f} mA: it shows "
                f"{load.measure().current * 1000:.1f} mA — stopping"
            )
            raise SystemExit(3)
        observe("baseline", args.baseline)

        for burst in [float(value) for value in args.bursts.split(",") if value.strip()]:
            load.set_level(burst)
            observe(f"burst {burst:.2f} A", burst)
            load.input(False)
            time.sleep(1.0)
            load.set_level(args.baseline)
            load.input(True)
            time.sleep(args.settle)
            observe("recovery", args.baseline)
    finally:
        try:
            load.set_level(0.0)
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
