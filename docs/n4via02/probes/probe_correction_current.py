"""E18, current half: what the current correction does with impossible values.

Same experiment as the voltage one, on the other register. The source drives the
loop from I1, the load sinks from O1, so the module measures a current it can
compare with the load's own readback. The register is written with 0, with the top
of the range, with the true current and with twice the true current, and after each
write the current register is read back.

Restoring is iterative on purpose: after the nonsense writes the reading is wrong,
and the register adjusts the slope against the reading, so the true value has to be
written until the reading agrees with the reference.

The source is the CH1 + CH3 stack set to a low voltage, so the series link can stay
as it is; both channels share the loop current and must have equal limits.

Usage: python probe_correction_current.py COM6 --volts 5 --amps 0.5
"""

from __future__ import annotations

import argparse
import os
import statistics
import sys
import time
from pathlib import Path

from probe import Link, decode_current

DEFAULT_BENCH = Path(r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
DEFAULT_PSU = "TCPIP0::192.168.1.90::5555::SOCKET"
DEFAULT_LOAD = "TCPIP0::192.168.1.98::5555::SOCKET"
REGISTER = 0x0040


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
    parser.add_argument("--high-channel", type=int, default=1)
    parser.add_argument("--stack-channel", type=int, default=3)
    parser.add_argument("--supply-channel", type=int, default=2)
    parser.add_argument("--volts", type=float, default=5.0, help="source voltage across the loop")
    parser.add_argument("--amps", type=float, default=0.5, help="current for the correction")
    parser.add_argument(
        "--no-stack",
        action="store_true",
        help="one source channel only (CH1 on I1); CH3 is left alone",
    )
    parser.add_argument("--limit", type=float, default=1.2)
    parser.add_argument("--settle", type=float, default=1.5)
    parser.add_argument("--samples", type=int, default=3)
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dl3000 import Dl3000  # noqa: PLC0415
    from drivers.dp800 import Dp800  # noqa: PLC0415

    psu = Dp800(args.psu, "DP832")
    load = Dl3000(args.load, "DL3031A")
    link = Link(args.port, 9600, "N", timeout=0.5)

    def read_current() -> int:
        readings: list[int] = []
        for _ in range(args.samples):
            words = link.read_holding(0x0000, 2, unit=args.unit).registers()
            if len(words) == 2:
                readings.append(words[0])
            time.sleep(0.25)
        return round(statistics.median(readings)) if readings else -1

    def true_ma() -> float:
        return load.measure().current * 1000.0

    try:
        psu.set_current(args.supply_channel, 0.1)
        psu.output(args.supply_channel, True)
        source_channels = (args.high_channel,) if args.no_stack else (
            args.high_channel,
            args.stack_channel,
        )
        for channel in source_channels:
            psu.set_current(channel, args.limit)
        psu.set_voltage(args.high_channel, args.volts)
        if not args.no_stack:
            psu.set_voltage(args.stack_channel, 0.0)
            psu.output(args.stack_channel, True)
        psu.output(args.high_channel, True)

        load.set_current_range(6.0)
        load.ensure_fixed_mode()
        load.set_mode("CC")
        load.set_von(0.0)
        load.set_level(args.amps)
        load.input(True)
        time.sleep(2.5)

        if load.measure().current < args.amps * 0.5:
            print(
                f"the load does not sink: asked {args.amps * 1000:.0f} mA, it shows "
                f"{load.measure().current * 1000:.0f} mA — stopping"
            )
            raise SystemExit(3)

        baseline = read_current()
        source_volts = psu.measure(args.high_channel).voltage
        if not args.no_stack:
            source_volts += psu.measure(args.stack_channel).voltage
        print(
            f"input {source_volts:.3f} V, load {true_ma():.1f} mA, "
            f"module {baseline} -> {decode_current(baseline):.0f} mA"
        )

        print("\n| written to 0x0040 | echo | raw after | module, mA | load, mA | what happened |")
        print("|---|---|---|---|---|---|")
        trials = (
            (args.amps * 1000.0, "the true current, idempotency"),
            (0, "zero"),
            (0xFFFF, "top of the range"),
            (args.amps * 1000.0, "the true current again"),
            (args.amps * 2000.0, "twice the true current"),
            (1, "one count"),
        )
        for value, note in trials:
            written = int(round(value))
            result = link.write_register(REGISTER, written, unit=args.unit)
            time.sleep(0.5)
            raw = read_current()
            print(
                f"| {written} | {result.error or 'echo ok'} | {raw} | "
                f"{decode_current(raw):.0f} | {true_ma():.1f} | {note} |"
            )

        print("\nrestoring by iteration")
        for step in range(6):
            raw = read_current()
            reference = round(true_ma())
            print(f"  step {step}: module {raw} mA, reference {reference} mA, error {raw - reference:+d}")
            if abs(raw - reference) <= 2:
                break
            result = link.write_register(REGISTER, reference, unit=args.unit)
            print(f"    write {reference}: {result.error or 'echo ok'}")
            time.sleep(0.6)

        print("\nchecking the restored scale at three currents")
        for amps in (0.2, 0.5, 0.8):
            load.set_level(amps)
            time.sleep(args.settle)
            raw = read_current()
            reference = true_ma()
            print(
                f"  {amps * 1000:.0f} mA: load {reference:.1f}, module {raw} "
                f"({decode_current(raw):.0f}), delta {decode_current(raw) - reference:+.1f} mA"
            )
    finally:
        try:
            link.write_register(REGISTER, round(args.amps * 1000), unit=args.unit)
        except Exception:  # noqa: BLE001 - best effort
            pass
        load.set_level(0.0)
        load.input(False)
        load.close()
        psu.output(args.high_channel, False)
        if not args.no_stack:
            psu.output(args.stack_channel, False)
        psu.close()
        link.close()


if __name__ == "__main__":
    main()
