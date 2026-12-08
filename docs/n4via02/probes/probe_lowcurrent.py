"""E12 (low part): small currents through a calibration resistor on O1.

The load cannot sink below ~10 mA, so a resistor across O1 carries the current
instead and the reference is I = U / (R + R_shunt): the supply voltage readback
is accurate, the resistor is measured with the DMM, and the module's own shunt
(0,107 Ohm) is added. Power in the resistor stays far below its 0,25 W rating.

Usage: python probe_lowcurrent.py COM6 --resistor 1000 --volts 5,12
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from probe import Link, decode_current

DEFAULT_BENCH = Path(r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
DEFAULT_PSU = "TCPIP0::192.168.1.90::5555::SOCKET"
SHUNT_OHM = 0.107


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
    parser.add_argument("--channel", type=int, default=1)
    parser.add_argument("--supply-channel", type=int, default=2)
    parser.add_argument("--resistor", type=float, required=True, help="measured R, ohm")
    parser.add_argument("--resistor-tolerance", type=float, default=0.5, help="percent")
    parser.add_argument("--volts", default="5,12")
    parser.add_argument("--limit", type=float, default=0.05)
    parser.add_argument("--settle", type=float, default=1.0)
    parser.add_argument(
        "--settle-max",
        type=float,
        default=15.0,
        help="wait for the supply to finish charging its output capacitors, s",
    )
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dp800 import Dp800  # noqa: PLC0415

    points = [float(value) for value in args.volts.split(",") if value.strip()]
    total = args.resistor + SHUNT_OHM
    print(
        f"resistor {args.resistor:.4f} Ohm (+{SHUNT_OHM} shunt = {total:.4f}), "
        f"tolerance {args.resistor_tolerance:.2f} %; power stays below "
        f"{max(v * v / total for v in points):.3f} W"
    )
    if max(v * v / total for v in points) > 0.2:
        print("refusing: more than 0,2 W in a 0,25 W resistor")
        raise SystemExit(2)

    psu = Dp800(args.psu, "DP832")
    link = Link(args.port, 9600, "N", timeout=0.5)
    try:
        psu.set_current(args.supply_channel, 0.1)
        psu.set_voltage(args.supply_channel, 12.0)
        psu.output(args.supply_channel, True)
        psu.set_current(args.channel, args.limit)
        psu.output(args.channel, True)
        time.sleep(0.5)

        print("\n| set, V | psu, V | current (U/R), mA | module raw | module, mA | delta, mA | delta, % |")
        print("|---|---|---|---|---|---|---|")
        for volts in points:
            psu.set_voltage(args.channel, volts)
            time.sleep(args.settle)
            # The DP832 charges its output capacitors through the current limit, so at
            # small currents the reading creeps for a while. Wait until it stops.
            started = time.monotonic()
            previous = None
            while time.monotonic() - started < args.settle_max:
                now = psu.measure(args.channel)
                if previous is not None and abs(now.current - previous) < max(2e-6, 0.01 * now.current):
                    break
                previous = now.current
                time.sleep(0.3)
            supply = psu.measure(args.channel)
            expected_ma = supply.voltage / total * 1000.0
            result = link.read_holding(0x0000, 2, unit=args.unit)
            words = result.registers()
            if not words:
                print(f"| {volts:.2f} | {supply.voltage:.4f} | {expected_ma:.2f} | no answer | | | |")
                continue
            module_ma = decode_current(words[0])
            delta = module_ma - expected_ma
            delta_pct = delta / expected_ma * 100.0 if expected_ma else 0.0
            print(
                f"| {volts:.2f} | {supply.voltage:.4f} | {expected_ma:.2f} | {words[0]} | "
                f"{module_ma:.0f} | {delta:+.1f} | {delta_pct:+.1f} |"
            )
    finally:
        psu.outputs_off()
        psu.close()
        link.close()


if __name__ == "__main__":
    main()
