"""E39: the current as the clamp sees it, against the load and the module.

The CP2100B sits on the wire that carries the load current (the shunt lead), on the
10 A range: 0.1 V per amp, and the channel is told 10X, so the displayed value is
one volt per ampere. A DC clamp drifts with the earth's field, so the zero-current
reading is taken with the wire already inside the jaw and subtracted.

The point of the experiment is a fourth, independent opinion on how much current
actually flows, next to the load's own readback and the module's 0x0000.

Usage: python probe_clamp.py COM6 --points 0,0.2,0.5,0.8,1.0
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
VOLTS_PER_AMP = 1.0  # 0.1 V/A from the clamp, 10X on the channel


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
    parser.add_argument("--channel", type=int, default=2, help="scope channel with the clamp")
    parser.add_argument("--psu-channel", type=int, default=1)
    parser.add_argument("--supply-channel", type=int, default=2)
    parser.add_argument("--volts", type=float, default=5.0)
    parser.add_argument("--limit", type=float, default=1.2)
    parser.add_argument("--points", default="0,0.2,0.5,0.8,1.0")
    parser.add_argument("--settle", type=float, default=1.5)
    parser.add_argument("--probe", type=float, default=10.0)
    parser.add_argument("--scale", type=float, default=0.2, help="V/div on the clamp channel")
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dl3000 import Dl3000  # noqa: PLC0415
    from drivers.dp800 import Dp800  # noqa: PLC0415
    from drivers.mso5000 import Mso5000  # noqa: PLC0415

    from probe import Link, decode_current  # noqa: PLC0415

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

        scope.set_channel(
            args.channel, display=True, scale=args.scale, offset=0.0, coupling="DC", probe=args.probe
        )
        scope.write(f":CHANnel{args.channel}:BWLimit 20M")
        scope.set_acquire_type("AVER")
        scope.write(":ACQuire:AVERages 64")
        scope.set_timebase(0.01, 0.0)
        scope.write(":TRIGger:SWEep AUTO")
        scope.run()
        time.sleep(1.0)
        print(f"scope {scope.idn}; clamp on CH{args.channel}, {args.probe:g}X, {args.scale * 1000:.0f} mV/div")
        print(f"loop: CH{args.psu_channel} {args.volts:g} V, load on O1; clamp {VOLTS_PER_AMP:g} V per amp")

        zero = None
        print("\n| set, A | load, A | clamp, A | module, mA | clamp minus load, A | module minus load, mA |")
        print("|---|---|---|---|---|---|")
        for amps in points:
            load.set_level(amps)
            load.input(amps > 0.0)
            time.sleep(args.settle if amps > 0 else 1.0)
            scope.run()
            time.sleep(0.4)
            average = scope.measure("VAVG", args.channel)
            clamp_amps = (average or 0.0) / VOLTS_PER_AMP
            measured = load.measure().current if amps > 0 else 0.0
            if amps == 0.0 or zero is None:
                zero = clamp_amps
            clamp_amps -= zero
            words = link.read_holding(0x0000, 2, unit=args.unit).registers()
            module_ma = decode_current(words[0]) if words else float("nan")
            print(
                f"| {amps:.2f} | {measured:.3f} | {clamp_amps:+.3f} | {module_ma:.0f} | "
                f"{clamp_amps - measured:+.3f} | {module_ma - measured * 1000:+.1f} |"
            )
        print(
            "\nthe clamp is a coarse witness: its own accuracy is 3 % plus 50 mA, and the "
            "zero it holds depends on the earth's field, so the 0 A point is subtracted"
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
