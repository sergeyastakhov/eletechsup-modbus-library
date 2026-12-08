"""E11/E12: current staircase through the shunt, load on O1.

The source sits on I1, the electronic load sinks from O1, so the current flows
through the module's shunt. The module reading is compared with the load and
the supply readbacks; neither is a certified reference, so the verdict is
"agrees within X".

Usage: python probe_current.py [COM6] [--points 0.05,0.1,0.2,0.4,0.6,0.8,1]
"""

from __future__ import annotations

import argparse
import os
import statistics
import sys
import time
from pathlib import Path

from probe import Link, decode_current, hexdump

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
    parser.add_argument("--channel", type=int, default=1, help="source channel into I1")
    parser.add_argument("--supply-channel", type=int, default=2, help="module power channel")
    parser.add_argument("--volts", type=float, default=12.0)
    parser.add_argument("--limit", type=float, default=1.2)
    parser.add_argument("--points", default="0.05,0.1,0.2,0.4,0.6,0.8,1.0")
    parser.add_argument("--settle", type=float, default=1.2)
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument(
        "--keep-on",
        action="store_true",
        help="leave the source on and the load sinking for manual checks",
    )
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dl3000 import Dl3000  # noqa: PLC0415
    from drivers.dp800 import Dp800  # noqa: PLC0415

    points = [float(value) for value in args.points.split(",") if value.strip()]
    psu = Dp800(args.psu, "DP832")
    load = Dl3000(args.load, "DL3031A")
    link = Link(args.port, 9600, "N", timeout=0.5)
    try:
        print(f"psu {psu.idn}; load {load.idn}")
        print(f"source CH{args.channel} {args.volts} V, limit {args.limit} A; module power CH{args.supply_channel}")

        load.input(False)
        load.set_current_range(6.0)
        load.ensure_fixed_mode()
        load.set_mode("CC")
        load.set_von(0.0)
        load.set_level(0.0)

        mode = load.function_mode()
        if mode != "FIX":
            print(
                f"note: the load reports function mode {mode}, but on this firmware the query is "
                "unreliable (the load still follows static levels); checking by behaviour instead"
            )

        psu.output(args.supply_channel, True)
        psu.set_current(args.channel, args.limit)
        psu.set_voltage(args.channel, args.volts)
        psu.output(args.channel, True)
        time.sleep(0.5)
        load.set_level(points[0])
        load.input(True)
        time.sleep(2.5)  # the load soft-starts, 1 s is not enough at 50 mA

        supplied = psu.measure(args.channel)
        if supplied.current < points[0] * 0.8:
            print(
                f"load does not sink: asked {points[0] * 1000:.0f} mA, supply delivers "
                f"{supplied.current * 1000:.1f} mA at {supplied.voltage:.2f} V — stopping, nothing "
                "useful would come out"
            )
            raise SystemExit(3)
        print(
            f"functional check at {points[0] * 1000:.0f} mA: supply gives "
            f"{supplied.current * 1000:.1f} mA, load sees {load.measure().voltage:.3f} V"
        )

        pairs: list[tuple[float, float]] = []
        print("\n| set, mA | load, mA | psu, mA | raw CH0 | module, mA | delta vs load, mA | delta vs load, % | psu mode |")
        print("|---|---|---|---|---|---|---|---|")
        for amps in points:
            load.set_level(amps)
            time.sleep(args.settle)
            # The load soft-starts and the supply charges its output capacitors
            # through the limit, so the loop current creeps for a while. Wait until
            # the load's own readback stops moving before believing the module.
            started = time.monotonic()
            previous = None
            while time.monotonic() - started < 12.0:
                now = load.measure().current
                if previous is not None and abs(now - previous) < max(3e-4, 0.003 * now):
                    break
                previous = now
                time.sleep(0.4)
            readings = []
            for _ in range(args.samples):
                result = link.read_holding(0x0000, 2, unit=args.unit)
                words = result.registers()
                if len(words) == 2:
                    readings.append(words[0])
                time.sleep(0.3)
            if not readings:
                print(f"| {amps * 1000:.0f} | no answer | | | | | | |")
                continue
            raw = round(statistics.median(readings))
            drained = load.measure()
            supplied = psu.measure(args.channel)
            module_ma = decode_current(raw)
            load_ma = drained.current * 1000.0
            psu_ma = supplied.current * 1000.0
            delta = module_ma - load_ma
            delta_pct = delta / load_ma * 100.0 if load_ma else 0.0
            print(
                f"| {amps * 1000:.0f} | {load_ma:.1f} | {psu_ma:.1f} | {raw} | {module_ma:.0f} | "
                f"{delta:+.1f} | {delta_pct:+.1f} | {psu.mode(args.channel)} |"
            )
            pairs.append((load_ma, module_ma))
            if len(readings) > 1 and len(set(readings)) > 1:
                print(f"| | | | spread {min(readings)}..{max(readings)} | | | | |")

        if len(pairs) >= 2:
            xs = [pair[0] for pair in pairs]
            ys = [pair[1] for pair in pairs]
            mean_x = sum(xs) / len(xs)
            mean_y = sum(ys) / len(ys)
            numerator = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True))
            denominator = sum((x - mean_x) ** 2 for x in xs)
            slope = numerator / denominator if denominator else 0.0
            offset = mean_y - slope * mean_x
            print(
                f"\nfit against the load over {len(pairs)} points: "
                f"slope {slope:.4f}, offset {offset:+.1f} mA"
            )
        load.set_level(0.0)
        time.sleep(0.5)
        print(f"\nback to zero: 0x0000 = {link.read_holding(0x0000, 2, unit=args.unit).registers()}")
    finally:
        try:
            if args.keep_on:
                print("\n--keep-on: source and load input left as they are")
            else:
                load.input(False)
                psu.output(args.channel, False)
            load.close()
            psu.close()
        finally:
            link.close()


if __name__ == "__main__":
    main()
