"""E42: whose reference is right - the supply, the DMM or the module?

Two points are set up and held for a while so the readings from three instruments can
be taken at the same moment:

A. 12.000 V on I1 with the load off: the PSU readback, the module's 0x0020 and the
   APPA 109N on DC volts across I1.
B. 0.5 A through the shunt: the load readback, the PSU readback, the module's 0x0000
   and the APPA 109N on DC millivolts across I1-/O1-.

The DMM has no interface, so the script prints what to read, holds for the time given
by --hold, then records its own numbers. Read the DMM during the hold and pass the
values back with --dmm-volts and --dmm-mv on a second run, or just keep them next to
the printed table.

Usage:
  python probe_reference_check.py COM6 --hold 25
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
    parser.add_argument("--psu-channel", type=int, default=1)
    parser.add_argument("--supply-channel", type=int, default=2)
    parser.add_argument("--hold", type=float, default=25.0, help="seconds to read the DMM")
    parser.add_argument("--dmm-volts", type=float, default=None)
    parser.add_argument("--dmm-mv", type=float, default=None)
    parser.add_argument("--point", choices=("A", "B", "both"), default="both")
    parser.add_argument(
        "--leave-on",
        action="store_true",
        help="keep the point energised and exit, so the DMM can be read without a timer",
    )
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dl3000 import Dl3000  # noqa: PLC0415
    from drivers.dp800 import Dp800  # noqa: PLC0415

    from probe import Link, decode_current, decode_voltage  # noqa: PLC0415

    psu = Dp800(args.psu, "DP832")
    load = Dl3000(args.load, "DL3031A")
    link = Link(args.port, 9600, "N", timeout=0.5)

    def hold(title: str, prompt: str, seconds: float) -> None:
        print()
        print("=" * 70)
        print(f"  {title}")
        print(f"  {prompt}")
        print("=" * 70)
        for remaining in range(int(seconds), 0, -1):
            if remaining % 5 == 0 or remaining <= 5:
                print(f"  ... {remaining:2d} s", flush=True)
            time.sleep(1.0)
        print("  --- time is up, readings taken ---")

    try:
        psu.set_current(args.supply_channel, 0.1)
        psu.output(args.supply_channel, True)
        psu.set_current(args.psu_channel, 1.2)

        # A. voltage
        do_a = args.point in ("A", "both")
        do_b = args.point in ("B", "both")
        load.set_current_range(6.0)
        load.ensure_fixed_mode()
        load.set_mode("CC")
        load.set_von(0.0)
        load.set_level(0.0)
        load.input(False)
        psu.set_voltage(args.psu_channel, 12.0)
        psu.output(args.psu_channel, do_a)
        time.sleep(2.0)
        if do_a:
            hold(
                "POINT A: 12 V, load OFF",
                "APPA on I1+ / I1-, DC volts, 20 V range",
                args.hold,
            )
        supply = psu.measure(args.psu_channel)
        words = link.read_holding(0x0020, 2, unit=args.unit).registers()
        module_volts = decode_voltage(words[0]) if words else float("nan")
        print("\nA. voltage point")
        print(f"  DP832 readback : {supply.voltage:.4f} V")
        print(f"  module 0x0020  : {words[0] if words else '-'} -> {module_volts:.2f} V")
        if args.dmm_volts is not None:
            print(f"  APPA 109N      : {args.dmm_volts:.4f} V")
            print(f"  PSU - DMM      : {(supply.voltage - args.dmm_volts) * 1000:+.1f} mV")
            print(f"  module - DMM   : {(module_volts - args.dmm_volts) * 1000:+.1f} mV")

        # B. current through the shunt
        if not do_b:
            return
        hold(
            "POINT B step 1: move the probes",
            "APPA on I1- / O1- (the shunt), DC millivolts, 200 mV range; current still off",
            20.0,
        )
        psu.set_voltage(args.psu_channel, 5.0)
        psu.output(args.psu_channel, True)
        load.set_level(0.5)
        load.input(True)
        time.sleep(2.5)
        hold(
            "POINT B step 2: 0.5 A is on",
            "read the same probes in millivolts: that is the shunt drop",
                args.hold,
            )
        supply = psu.measure(args.psu_channel)
        drained = load.measure()
        words = link.read_holding(0x0000, 2, unit=args.unit).registers()
        module_ma = decode_current(words[0]) if words else float("nan")
        print(f"\nB. current point")
        print(f"  DP832 current  : {supply.current * 1000:.2f} mA")
        print(f"  load readback  : {drained.current * 1000:.2f} mA")
        print(f"  module 0x0000  : {words[0] if words else '-'} -> {module_ma:.0f} mA")
        if args.dmm_mv is not None:
            r_from_dmm = args.dmm_mv / drained.current if drained.current else 0.0
            print(f"  APPA 109N      : {args.dmm_mv:.2f} mV -> R = {r_from_dmm * 1000:.1f} mOhm")
            print(f"  module - load  : {module_ma - drained.current * 1000:+.1f} mA")
            print(f"  load - DMM     : {drained.current * 1000 - args.dmm_mv / r_from_dmm:+.1f} mA"
                  if r_from_dmm else "")
        if not args.leave_on:
            load.set_level(0.0)
            load.input(False)
    finally:
        try:
            if args.leave_on:
                print("leaving the point energised: turn the outputs off after the reading")
            else:
                load.set_level(0.0)
                load.input(False)
            load.close()
        finally:
            try:
                if not args.leave_on:
                    psu.output(args.psu_channel, False)
            finally:
                psu.close()
                link.close()


if __name__ == "__main__":
    main()
