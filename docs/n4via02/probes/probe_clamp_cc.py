"""The clamp's sensitivity on a plain wire loop, no module involved.

The supply runs in constant current (the loop is a wire plus the meter's burden), the
clamp sits on that wire, and the multimeter in the loop is the current reference. The
channel is at 1X, so what is measured is the probe's own output.

The point is held with the sessions open, so the meter can be read without a timer.

Usage:
  python probe_clamp_cc.py --amps 0.5 --seconds 300
  python probe_clamp_cc.py --amps 0.5 --dmm-ma 499.2 --report-only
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
    parser.add_argument("--bench-scripts", default=None)
    parser.add_argument("--psu", default=DEFAULT_PSU)
    parser.add_argument("--scope", default=DEFAULT_SCOPE)
    parser.add_argument("--channel", type=int, default=2, help="scope channel with the clamp")
    parser.add_argument("--psu-channel", type=int, default=1)
    parser.add_argument("--volts", type=float, default=5.0)
    parser.add_argument("--amps", type=float, default=0.5)
    parser.add_argument("--scale", type=float, default=0.02, help="V/div, channel at 1X")
    parser.add_argument("--seconds", type=float, default=300.0)
    parser.add_argument("--dmm-ma", type=float, default=None, help="the meter reading, for the verdict")
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dp800 import Dp800  # noqa: PLC0415
    from drivers.mso5000 import Mso5000  # noqa: PLC0415

    psu = Dp800(args.psu, "DP832")
    scope = Mso5000(args.scope, "MSO5074")
    try:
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

        psu.set_voltage(args.psu_channel, args.volts)
        psu.set_current(args.psu_channel, args.amps)
        psu.output(args.psu_channel, True)
        time.sleep(2.0)
        supplied = psu.measure(args.psu_channel)
        scope.run()
        time.sleep(0.4)
        output = scope.measure("VAVG", args.channel)
        print(
            f"loop set to {args.amps:.3f} A: supply {supplied.voltage:.3f} V at "
            f"{supplied.current * 1000:.1f} mA ({psu.mode(args.psu_channel)})"
        )
        print(f"clamp output on CH{args.channel} at 1X: {(output or 0.0) * 1000:+.2f} mV")
        print(f"read the DMM in the loop now; the point stays up for {args.seconds:.0f} s")

        started = time.monotonic()
        while time.monotonic() - started < args.seconds:
            time.sleep(10.0)
            current = psu.measure(args.psu_channel)
            if current.current < args.amps * 0.8:
                print(f"  warning: the supply now shows {current.current * 1000:.0f} mA")

        supplied = psu.measure(args.psu_channel)
        scope.run()
        time.sleep(0.4)
        output = scope.measure("VAVG", args.channel)
        print(f"\nat the end: {supplied.current * 1000:.1f} mA, clamp {(output or 0.0) * 1000:+.2f} mV")
        if args.dmm_ma:
            sensitivity = abs((output or 0.0) * 1000.0) / args.dmm_ma * 1000.0
            print(f"sensitivity: {sensitivity:.1f} mV/A with the meter reading {args.dmm_ma:.1f} mA")
            if abs(sensitivity - 100) < 15:
                print("  that is the 10 A range (0,1 V/A)")
            elif abs(sensitivity - 10) < 5:
                print("  that is the 100 A range (0,01 V/A)")
            else:
                print("  that is neither range of the manual")
    finally:
        try:
            psu.output(args.psu_channel, False)
        finally:
            psu.close()
            scope.close()


if __name__ == "__main__":
    main()
