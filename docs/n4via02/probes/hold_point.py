"""Hold a current point energised with the instrument sessions kept open.

Both instruments keep their state when a session closes - the load input, its level and
the supply output all survive, checked from a second process. This script exists for a
simpler reason: it keeps the point up while the reading is taken by hand, without any
timing to coordinate.

Usage: python hold_point.py --amps 0.5 --seconds 300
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
    parser.add_argument("--volts", type=float, default=5.0)
    parser.add_argument("--amps", type=float, default=0.5)
    parser.add_argument("--seconds", type=float, default=300.0)
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dl3000 import Dl3000  # noqa: PLC0415
    from drivers.dp800 import Dp800  # noqa: PLC0415

    from probe import Link, decode_current  # noqa: PLC0415

    psu = Dp800(args.psu, "DP832")
    load = Dl3000(args.load, "DL3031A")
    link = Link(args.port, 9600, "N", timeout=0.5)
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
        load.set_level(args.amps)
        load.input(True)
        time.sleep(3.0)

        supply = psu.measure(args.psu_channel)
        drained = load.measure()
        words = link.read_holding(0x0000, 2, unit=args.unit).registers()
        module_ma = decode_current(words[0]) if words else float("nan")
        print(f"point held: source {supply.voltage:.3f} V, {supply.current * 1000:.1f} mA; "
              f"load {drained.current * 1000:.1f} mA; module {module_ma:.0f} mA")
        print(f"read the DMM now: DC millivolts across I1- / O1-; the point stays up for {args.seconds:.0f} s")
        started = time.monotonic()
        while time.monotonic() - started < args.seconds:
            time.sleep(5.0)
            current = load.measure().current
            if current < args.amps * 0.5:
                print(f"  warning: the load now shows {current * 1000:.0f} mA")
        print("done: turning the point off")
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


if __name__ == "__main__":
    main()
