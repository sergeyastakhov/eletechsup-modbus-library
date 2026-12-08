"""The clamp's real sensitivity: 100 mV/A (10 A range) or 10 mV/A (100 A range)?

The manual gives exactly two values, 0.1 V/A for the 10 A range and 0.01 V/A for the
100 A range, so a measured 30 mV/A belongs to neither. This measures the output with
one straight conductor through the jaw at a known loop current, with the channel at 1X
so the reading is the probe's own output.

The zero is taken with the conductor already in the jaw, because a DC clamp holds
whatever field it was last zeroed in.

Wiring: source CH1 drives the loop, the load sinks it, and one straight lead of the
loop passes through the jaw. The wire must be the only conductor inside.

Usage: python probe_clamp_scale.py --points 0,0.2,0.3,0.5,0.8
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

DEFAULT_BENCH = Path(r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
DEFAULT_PSU = "TCPIP0::192.168.1.90::5555::SOCKET"
DEFAULT_LOAD = "TCPIP0::192.168.1.98::5555::SOCKET"
DEFAULT_SCOPE = "TCPIP0::192.168.1.51::5555::SOCKET"


def bench_scripts(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    from_env = os.environ.get("LAB_BENCH_SCRIPTS")
    return Path(from_env) if from_env else DEFAULT_BENCH


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bench-scripts", default=None)
    parser.add_argument("--psu", default=DEFAULT_PSU)
    parser.add_argument("--load", default=DEFAULT_LOAD)
    parser.add_argument("--scope", default=DEFAULT_SCOPE)
    parser.add_argument("--channel", type=int, default=2)
    parser.add_argument("--psu-channel", type=int, default=1)
    parser.add_argument("--supply-channel", type=int, default=2)
    parser.add_argument("--volts", type=float, default=5.0)
    parser.add_argument("--points", default="0,0.2,0.3,0.5,0.8")
    parser.add_argument("--scale", type=float, default=0.02, help="V/div, channel at 1X")
    parser.add_argument("--settle", type=float, default=2.0)
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dl3000 import Dl3000  # noqa: PLC0415
    from drivers.dp800 import Dp800  # noqa: PLC0415
    from drivers.mso5000 import Mso5000  # noqa: PLC0415

    points = [float(value) for value in args.points.split(",") if value.strip()]
    psu = Dp800(args.psu, "DP832")
    load = Dl3000(args.load, "DL3031A")
    scope = Mso5000(args.scope, "MSO5074")
    try:
        psu.set_current(args.supply_channel, 0.1)
        psu.output(args.supply_channel, True)
        psu.set_current(args.psu_channel, 1.2)
        psu.set_voltage(args.psu_channel, args.volts)
        psu.output(args.psu_channel, True)

        load.set_current_range(6.0)
        load.ensure_fixed_mode()
        load.set_mode("CC")
        load.set_von(0.0)
        load.set_level(0.0)
        load.input(False)

        scope.set_channel(
            args.channel, display=True, scale=args.scale, offset=0.0, coupling="DC", probe=1.0
        )
        scope.write(f":CHANnel{args.channel}:BWLimit 20M")
        scope.set_acquire_type("AVER")
        scope.write(":ACQuire:AVERages 64")
        scope.set_timebase(0.01, 0.0)
        scope.write(":TRIGger:SWEep AUTO")
        scope.run()
        time.sleep(1.0)
        print(f"scope {scope.idn}; clamp on CH{args.channel} at 1X, {args.scale * 1000:.0f} mV/div")
        print("the conductor must be the only one inside the jaw\n")

        zero: float | None = None
        print("| set, A | load, A | probe out, mV | sensitivity, mV/A | looks like |")
        print("|---|---|---|---|---|")
        for amps in points:
            load.set_level(amps)
            load.input(amps > 0.0)
            time.sleep(args.settle if amps > 0 else 1.5)
            scope.run()
            time.sleep(0.4)
            value = scope.measure("VAVG", args.channel)
            output_mv = (value or 0.0) * 1000.0
            measured = load.measure().current if amps > 0 else 0.0
            if amps == 0.0 or zero is None:
                zero = output_mv
            delta = output_mv - zero
            sensitivity = abs(delta) / (measured * 1000.0) * 1000.0 if measured else 0.0
            guess = ""
            if sensitivity:
                if abs(sensitivity - 100) < 15:
                    guess = "10 A range (0,1 V/A)"
                elif abs(sensitivity - 10) < 5:
                    guess = "100 A range (0,01 V/A)"
                else:
                    guess = "neither range"
            print(
                f"| {amps:.2f} | {measured:.3f} | {output_mv:+.3f} | {sensitivity:.1f} | {guess} |"
            )
        load.set_level(0.0)
        load.input(False)
    finally:
        try:
            load.set_level(0.0)
            load.input(False)
            load.close()
        finally:
            try:
                psu.output(args.psu_channel, False)
            finally:
                psu.close()
                scope.close()


if __name__ == "__main__":
    main()
