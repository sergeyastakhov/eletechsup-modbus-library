"""E41: what the module's supply looks like in AC, and whether it moves the readings.

E28 showed the readings do not depend on the supply voltage, but ripple was never
measured. The differential probe sits across VIN+/VIN-, the scope is AC coupled so the
12 V itself is removed, and the residual is measured as VPP and VRMS at several supply
voltages while the module keeps reading its own input.

Usage: python probe_supply_ripple.py COM6 --points 8,12,16,20,25
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

DEFAULT_BENCH = Path(r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
DEFAULT_PSU = "TCPIP0::192.168.1.90::5555::SOCKET"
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
    parser.add_argument("--scope", default=DEFAULT_SCOPE)
    parser.add_argument("--channel", type=int, default=1)
    parser.add_argument("--supply-channel", type=int, default=2)
    parser.add_argument("--scale", type=float, default=0.02, help="V/div, AC coupled")
    parser.add_argument("--points", default="8,12,16,20,25")
    parser.add_argument("--settle", type=float, default=1.5)
    parser.add_argument("--probe", type=float, default=10.0)
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dp800 import Dp800  # noqa: PLC0415
    from drivers.mso5000 import Mso5000  # noqa: PLC0415

    from probe import Link, decode_voltage  # noqa: PLC0415

    points = [float(value) for value in args.points.split(",") if value.strip()]
    psu = Dp800(args.psu, "DP832")
    scope = Mso5000(args.scope, "MSO5074")
    link = Link(args.port, 9600, "N", timeout=0.5)
    try:
        scope.set_channel(
            args.channel, display=True, scale=args.scale, offset=0.0, coupling="AC", probe=args.probe
        )
        scope.write(f":CHANnel{args.channel}:BWLimit 20M")
        scope.set_acquire_type("AVER")
        scope.write(":ACQuire:AVERages 64")
        scope.set_timebase(0.01, 0.0)
        scope.write(":TRIGger:SWEep AUTO")
        scope.run()
        time.sleep(1.0)
        print(f"scope {scope.idn}")
        channel = scope.channel(args.channel)
        print(
            f"CH{args.channel}: {channel.scale * 1000:.0f} mV/div, {channel.coupling}, "
            f"probe {channel.probe:g}X, 20 MHz; probe across VIN+/VIN-"
        )

        psu.set_current(args.supply_channel, 0.1)
        print("\n| supply, V | readback, V | module, V | VPP, mV | VRMS, mV | module current, mA |")
        print("|---|---|---|---|---|---|")
        for volts in points:
            psu.set_voltage(args.supply_channel, volts)
            psu.output(args.supply_channel, True)
            time.sleep(args.settle)
            measured = psu.measure(args.supply_channel)
            scope.run()
            time.sleep(0.4)
            vpp = scope.measure("VPP", args.channel)
            vrms = scope.measure("VRMS", args.channel)
            words = link.read_holding(0x0020, 2, unit=args.unit).registers()
            module_v = decode_voltage(words[0]) if words else float("nan")
            print(
                f"| {volts:.1f} | {measured.voltage:.3f} | {module_v:.2f} | "
                f"{(vpp or 0.0) * 1000:.1f} | {(vrms or 0.0) * 1000:.2f} | "
                f"{measured.current * 1000:.1f} |"
            )
        print(
            "\nthe module measures 0 V here because its input I1 is open: "
            "the point of the table is the supply's own AC content"
        )
    finally:
        try:
            psu.output(args.supply_channel, True)
            psu.set_voltage(args.supply_channel, 12.0)
        finally:
            psu.close()
            link.close()
            scope.close()


if __name__ == "__main__":
    main()
