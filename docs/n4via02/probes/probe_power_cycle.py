"""E32: losing power in the middle of polling.

The module's supply (DP832 CH2) is switched off while polling, kept off for three
seconds and switched back on. Three things are written down: what the bus carries
while the module is dead, how long the first answer takes after power returns (the
link hunts with a 50 ms timeout so the number is not rounded to a poll interval),
and whether the settings and the calibration survived. The calibration cannot be
read back, so its witness is the voltage reading at a known input: it is 1199 with
the calibration in place and about 1196 without it.

The second part repeats the cycle with the auto-report left on, which is the
dangerous case: if the report survives the reset, every power blink floods the bus.

Usage: python probe_power_cycle.py COM6
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from probe import Link, decode_current, decode_voltage

DEFAULT_BENCH = Path(r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
DEFAULT_PSU = "TCPIP0::192.168.1.90::5555::SOCKET"
SETTINGS = ("0x00FA", "0x00FB", "0x00FC", "0x00FD", "0x00FE", "0x00FF")


def bench_scripts(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    from_env = os.environ.get("LAB_BENCH_SCRIPTS")
    return Path(from_env) if from_env else DEFAULT_BENCH


def settings_snapshot(link: Link, unit: int) -> list[int]:
    return link.read_holding(0x00FA, 6, unit=unit).registers()


def measurements(link: Link, unit: int) -> tuple[int, int]:
    currents = link.read_holding(0x0000, 2, unit=unit).registers()
    voltages = link.read_holding(0x0020, 2, unit=unit).registers()
    if len(currents) != 2 or len(voltages) != 2:
        return -1, -1
    return currents[0], voltages[0]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--bench-scripts", default=None)
    parser.add_argument("--psu", default=DEFAULT_PSU)
    parser.add_argument("--supply-channel", type=int, default=2)
    parser.add_argument("--supply-volts", type=float, default=12.0)
    parser.add_argument("--channel", type=int, default=1, help="input source channel")
    parser.add_argument("--input-volts", type=float, default=12.0)
    parser.add_argument("--off-seconds", type=float, default=3.0)
    parser.add_argument("--auto-report", type=int, default=1, help="period for part B, s")
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dp800 import Dp800  # noqa: PLC0415

    psu = Dp800(args.psu, "DP832")
    link = Link(args.port, 9600, "N", timeout=0.5)
    try:
        psu.set_current(args.supply_channel, 0.1)
        psu.set_voltage(args.supply_channel, args.supply_volts)
        psu.output(args.supply_channel, True)
        psu.set_current(args.channel, 0.05)
        psu.set_voltage(args.channel, args.input_volts)
        psu.output(args.channel, True)
        time.sleep(1.0)
        if link.read_holding(0x00FA, 1, unit=args.unit).registers() != [0]:
            link.write_register(0x00FA, 0, unit=args.unit)
            time.sleep(0.2)

        before_settings = settings_snapshot(link, args.unit)
        before_current, before_voltage = measurements(link, args.unit)
        print(
            f"before: settings {before_settings}, current {before_current} mA, "
            f"voltage {before_voltage} ({decode_voltage(before_voltage):.2f} V)"
        )

        def power_cycle(title: str) -> None:
            print(f"\n--- {title} ---")
            psu.output(args.supply_channel, False)
            time.sleep(0.3)
            dead = link.read_holding(0x0000, 2, unit=args.unit)
            print(f"while dead: {dead.error or 'answer'} after {dead.elapsed_ms:.0f} ms")
            time.sleep(args.off_seconds)
            hunt_started = time.perf_counter()
            psu.output(args.supply_channel, True)
            link.port.timeout = 0.05
            first_answer: float | None = None
            attempts = 0
            try:
                while time.perf_counter() - hunt_started < 5.0:
                    attempts += 1
                    result = link.read_holding(0x0000, 2, unit=args.unit)
                    if result.ok and result.registers():
                        first_answer = (time.perf_counter() - hunt_started) * 1000.0
                        break
                    time.sleep(0.01)
            finally:
                link.port.timeout = 0.5
            if first_answer is None:
                print("no answer within 5 s after power returned")
                return
            print(f"first answer after {first_answer:.0f} ms ({attempts} polls)")
            time.sleep(0.3)
            after_settings = settings_snapshot(link, args.unit)
            after_current, after_voltage = measurements(link, args.unit)
            print(
                f"after: settings {after_settings}, current {decode_current(after_current):.0f} mA, "
                f"voltage {after_voltage} ({decode_voltage(after_voltage):.2f} V)"
            )
            print(f"settings kept: {after_settings == before_settings}")
            # The calibration cannot be read back, so the voltage at a known input is its
            # witness: with the correction in place it reads 1199-1200, without it about 1196.
            drift = after_voltage - before_voltage
            intact = abs(drift) <= 2
            print(
                f"calibration witness: {after_voltage} vs {before_voltage} "
                f"({drift:+d} counts), {'kept' if intact else 'LOST — readings fell back'}"
            )

        power_cycle("A. polling, auto-report off")

        link.write_register(0x00FA, args.auto_report, unit=args.unit)
        time.sleep(0.3)
        echo = link.read_holding(0x00FA, 1, unit=args.unit).registers()
        print(f"\nauto-report set to {args.auto_report} s, reads back {echo}")
        power_cycle("B. auto-report on, power cycle")
        link.port.timeout = 1.5
        listened = 0
        started = time.monotonic()
        while time.monotonic() - started < 3.0:
            waiting = link.port.in_waiting
            if waiting:
                link.port.read(waiting)
                listened += 1
            time.sleep(0.01)
        link.port.timeout = 0.5
        print(f"passive listening for 3 s after the cycle: {listened} chunks arrived")
        link.write_register(0x00FA, 0, unit=args.unit)
        print(f"auto-report switched off again, reads back "
              f"{link.read_holding(0x00FA, 1, unit=args.unit).registers()}")
    finally:
        try:
            link.write_register(0x00FA, 0, unit=args.unit)
        except Exception:  # noqa: BLE001 - best effort, the port may be gone
            pass
        psu.output(args.channel, False)
        psu.close()
        link.close()


if __name__ == "__main__":
    main()
