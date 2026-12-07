"""E18: what the correction register does with values it should never see.

The module takes an absolute value in 0.01 V and rebuilds its scale from it. The
question is what happens with 0 and with the top of the range: does it clamp, does
it divide by zero, does it keep the old scale? The reference is the DP832 stack
(CH1 + CH3, 0-35 V) and the module is left at 12.00 V the whole time.

The experiment always ends by writing the known-good value back and checking it at
two input voltages, so a broken scale cannot be left behind.

Usage: python probe_correction_limits.py COM6 --calibration 1199 --volts 12
"""

from __future__ import annotations

import argparse
import os
import statistics
import sys
import time
from pathlib import Path

from probe import Link, decode_voltage

DEFAULT_BENCH = Path(r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
DEFAULT_PSU = "TCPIP0::192.168.1.90::5555::SOCKET"
REGISTER = 0x0060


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
    parser.add_argument("--high-channel", type=int, default=1)
    parser.add_argument("--stack-channel", type=int, default=3)
    parser.add_argument("--supply-channel", type=int, default=2)
    parser.add_argument("--volts", type=float, default=12.0, help="input voltage for the test")
    parser.add_argument("--calibration", type=int, default=1199, help="known-good raw value")
    parser.add_argument("--limit", type=float, default=0.02)
    parser.add_argument("--settle", type=float, default=1.0)
    parser.add_argument("--samples", type=int, default=3)
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dp800 import Dp800  # noqa: PLC0415

    psu = Dp800(args.psu, "DP832")
    link = Link(args.port, 9600, "N", timeout=0.5)

    def set_input(volts: float) -> float:
        high = min(volts, 30.0)
        low = round(volts - high, 3)
        psu.set_voltage(args.high_channel, high)
        psu.set_voltage(args.stack_channel, low)
        psu.output(args.high_channel, True)
        psu.output(args.stack_channel, True)
        time.sleep(args.settle)
        return psu.measure(args.high_channel).voltage + psu.measure(args.stack_channel).voltage

    def read_voltage() -> int:
        raws: list[int] = []
        for _ in range(args.samples):
            words = link.read_holding(0x0020, 2, unit=args.unit).registers()
            if len(words) == 2:
                raws.append(words[0])
            time.sleep(0.25)
        return round(statistics.median(raws)) if raws else -1

    try:
        psu.set_current(args.supply_channel, 0.1)
        psu.output(args.supply_channel, True)
        for channel in (args.high_channel, args.stack_channel):
            psu.set_current(channel, args.limit)

        stack = set_input(args.volts)
        baseline = read_voltage()
        print(f"input {stack:.4f} V (stack), module {baseline} -> {decode_voltage(baseline):.2f} V")
        print("0x0060 reads back as", link.read_holding(REGISTER, 2, unit=args.unit).registers())

        print("\n| written to 0x0060 | echo | raw after | module, V | what happened |")
        print("|---|---|---|---|---|")
        trials = (
            (args.calibration, "the same value again, idempotency"),
            (0, "zero"),
            (0xFFFF, "top of the range"),
            (int(round(stack * 100)), "exactly the input, another route to the same scale"),
            (int(round(stack * 200)), "twice the input"),
            (1, "one count"),
            (args.calibration, "back to the known-good value"),
        )
        for value, note in trials:
            result = link.write_register(REGISTER, value, unit=args.unit)
            echo = result.error or "echo ok"
            time.sleep(0.4)
            raw = read_voltage()
            shown = f"{decode_voltage(raw):.2f}" if raw >= 0 else "no answer"
            print(f"| {value} | {echo} | {raw} | {shown} | {note} |")

        print("\nchecking the restored scale at two inputs")
        for volts in (args.volts, 5.0):
            stack = set_input(volts)
            raw = read_voltage()
            delta = raw / 100.0 - stack
            print(
                f"  input {stack:.4f} V, module {raw} -> {decode_voltage(raw):.2f} V, "
                f"delta {delta * 1000:+.0f} mV"
            )
        print("0x0060 reads back as", link.read_holding(REGISTER, 2, unit=args.unit).registers())
    finally:
        try:
            link.write_register(REGISTER, args.calibration, unit=args.unit)
        except Exception:  # noqa: BLE001 - best effort, the port may be gone
            pass
        psu.output(args.high_channel, False)
        psu.output(args.stack_channel, False)
        psu.close()
        link.close()


if __name__ == "__main__":
    main()
