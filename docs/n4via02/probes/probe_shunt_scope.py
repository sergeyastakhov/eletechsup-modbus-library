"""E38: the shunt drop seen by the differential probe, not by a voltmeter.

The probe is clipped straight across the shunt (I1- and O1-), the source drives the
loop from I1 and the load sinks from O1. Each point is the mean of a 100 ms capture at
1 MSa/s, and the zero-current point is subtracted: the probe's own offset is a couple of
millivolts, which is percent-level on a 50 mV drop and must not be counted as shunt.

The scale is chosen per point so the drop stays on screen: 20 mV/div up to 0.5 A,
50 mV/div above that.

Usage: python probe_shunt_scope.py COM6 --points 0,0.2,0.5,0.8,1.0
"""

from __future__ import annotations

import argparse
import os
import statistics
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
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--bench-scripts", default=None)
    parser.add_argument("--psu", default=DEFAULT_PSU)
    parser.add_argument("--load", default=DEFAULT_LOAD)
    parser.add_argument("--scope", default=DEFAULT_SCOPE)
    parser.add_argument("--channel", type=int, default=1)
    parser.add_argument("--psu-channel", type=int, default=1)
    parser.add_argument("--supply-channel", type=int, default=2)
    parser.add_argument("--volts", type=float, default=5.0)
    parser.add_argument("--limit", type=float, default=1.2)
    parser.add_argument("--points", default="0,0.2,0.5,0.8,1.0")
    parser.add_argument("--settle", type=float, default=1.5)
    parser.add_argument("--probe", type=float, default=10.0)
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dl3000 import Dl3000  # noqa: PLC0415
    from drivers.dp800 import Dp800  # noqa: PLC0415
    from drivers.mso5000 import Mso5000  # noqa: PLC0415

    from probe import Link  # noqa: PLC0415
    from probe_bus_wire import capture_raw, levels  # noqa: PLC0415

    points = [float(value) for value in args.points.split(",") if value.strip()]
    psu = Dp800(args.psu, "DP832")
    load = Dl3000(args.load, "DL3031A")
    scope = Mso5000(args.scope, "MSO5074")
    link = Link(args.port, 9600, "N", timeout=0.5)
    try:
        psu.set_current(args.supply_channel, 0.1)
        psu.output(args.supply_channel, True)
        psu.set_current(args.psu_channel, args.limit)
        psu.set_voltage(args.psu_channel, args.volts)
        psu.output(args.psu_channel, True)

        load.set_current_range(6.0)
        load.ensure_fixed_mode()
        load.set_mode("CC")
        load.set_von(0.0)
        load.set_level(0.0)
        load.input(False)

        scope.set_channel(args.channel, display=True, scale=0.02, offset=0.0, coupling="DC", probe=args.probe)
        scope.write(f":CHANnel{args.channel}:BWLimit 20M")
        scope.set_acquire_type("AVER")
        scope.write(":ACQuire:AVERages 64")
        scope.write(":ACQuire:MDEPth 100000")
        scope.set_timebase(0.01, 0.0)
        scope.write(":TRIGger:SWEep AUTO")
        scope.run()
        time.sleep(1.0)
        print(f"scope {scope.idn}, probe {args.probe:g}X")
        print(f"loop: CH{args.psu_channel} {args.volts:g} V, load on O1")

        zero = None
        print("\n| set, A | load, A | scale, mV/div | VAVG, mV | drop minus zero, mV | R, mOhm | VPP, mV |")
        print("|---|---|---|---|---|---|---|")
        for amps in points:
            scale = 0.02 if amps <= 0.5 else 0.05
            scope.set_channel(args.channel, scale=scale)
            load.set_level(amps)
            load.input(amps > 0.0)
            time.sleep(args.settle if amps > 0 else 1.0)
            # The scope's own averaged measurement is used on purpose: reading the deep
            # memory switches it to RAW transfer and the next capture can come back
            # stale, which is exactly how this experiment first produced zeros.
            scope.run()
            time.sleep(0.4)
            average = scope.measure("VAVG", args.channel)
            ripple = scope.measure("VPP", args.channel)
            average_mv = (average or 0.0) * 1000.0
            ripple_mv = (ripple or 0.0) * 1000.0
            measured = load.measure().current if amps > 0 else 0.0
            if amps == 0.0 or zero is None:
                zero = average_mv
            drop = average_mv - zero
            resistance = abs(drop) / (measured * 1000.0) * 1000.0 if measured else 0.0
            print(
                f"| {amps:.2f} | {measured:.3f} | {scale * 1000:.0f} | {average_mv:+.3f} | "
                f"{drop:+.3f} | {resistance:.2f} | {ripple_mv:.1f} |"
            )
        print(
            "\nthe drop is negative because the probe sits with + on I1- and - on O1-, "
            "and the current pushes I1- above O1-; the resistance is taken by magnitude"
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
                link.close()
                scope.close()


if __name__ == "__main__":
    main()
