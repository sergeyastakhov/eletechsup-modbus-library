"""E28: sweep the module supply from 8 to 25 V and watch the readings.

The input pair I1 stays at a fixed 10 V, the load on O1 stays off, so only the
module supply changes. '7 V' is below the spec and is included on purpose: the
module may reset there.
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
    parser.add_argument("--supply-channel", type=int, default=2)
    parser.add_argument("--source-channel", type=int, default=1)
    parser.add_argument("--input-volts", type=float, default=10.0)
    parser.add_argument("--points", default="8,9,10,12,15,18,20,22,24,25,7,12")
    parser.add_argument("--settle", type=float, default=2.0)
    parser.add_argument("--samples", type=int, default=3)
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dp800 import Dp800  # noqa: PLC0415

    points = [float(value) for value in args.points.split(",") if value.strip()]
    psu = Dp800(args.psu, "DP832")
    link = Link(args.port, 9600, "N", timeout=0.5)
    try:
        print(f"psu {psu.idn}")
        psu.set_current(args.supply_channel, 0.1)
        psu.set_voltage(args.supply_channel, 12.0)
        psu.output(args.supply_channel, True)
        psu.set_current(args.source_channel, 0.05)
        psu.set_voltage(args.source_channel, args.input_volts)
        psu.output(args.source_channel, True)
        time.sleep(1.0)

        print(
            f"\ninput pair I1 at {args.input_volts:.2f} V; "
            f"module supply on CH{args.supply_channel}\n"
        )
        print("| supply, V | supply, mA | raw CH0 | module, V | delta, mV | notes |")
        print("|---|---|---|---|---|---|")
        for volts in points:
            psu.set_voltage(args.supply_channel, volts)
            time.sleep(args.settle)
            readings = []
            for _ in range(args.samples):
                result = link.read_holding(0x0020, 2, unit=args.unit)
                words = result.registers()
                if len(words) == 2:
                    readings.append(words[0])
                time.sleep(0.3)
            supply = psu.measure(args.supply_channel)
            note = ""
            if volts < 8:
                note = "below spec"
            if not readings:
                print(f"| {volts:.2f} | {supply.current * 1000:.1f} | no answer | | | {note} |")
                continue
            raw = round(statistics.median(readings))
            module = raw / 100.0
            delta = (module - args.input_volts) * 1000.0
            spread = ""
            if len(set(readings)) > 1:
                spread = f"spread {min(readings)}..{max(readings)}"
            print(
                f"| {volts:.2f} | {supply.current * 1000:.1f} | {raw} | {module:.2f} | "
                f"{delta:+.0f} | {note} {spread} |"
            )
    finally:
        psu.outputs_off()
        psu.close()
        link.close()


if __name__ == "__main__":
    main()
