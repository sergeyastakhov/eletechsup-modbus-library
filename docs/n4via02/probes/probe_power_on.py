"""E01: power the module up and measure the time to its first answer.

The plan asks for the delay between applying 12 V and the first Modbus frame,
because it becomes the wait inside async_setup_entry. The script powers the
module from the bench PSU, polls every few milliseconds, then dumps the factory
settings. It leaves the PSU output off.

Usage: python probe_power_on.py [COM6] [--channel 2] [--volts 12] [--amps 0.1]
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from probe import BAUD_CODES, PARITY_CODES, SETTINGS, Link, hexdump

DEFAULT_BENCH = Path(r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
DEFAULT_PSU = "TCPIP0::192.168.1.90::5555::SOCKET"


def bench_scripts(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    from_env = os.environ.get("LAB_BENCH_SCRIPTS")
    return Path(from_env) if from_env else DEFAULT_BENCH


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--baud", type=int, default=9600)
    parser.add_argument("--parity", default="N")
    parser.add_argument("--bench-scripts", default=None)
    parser.add_argument("--psu", default=DEFAULT_PSU)
    parser.add_argument("--model", default="DP832")
    parser.add_argument("--channel", type=int, default=2)
    parser.add_argument("--volts", type=float, default=12.0)
    parser.add_argument("--amps", type=float, default=0.1)
    parser.add_argument("--off-seconds", type=float, default=3.0)
    parser.add_argument("--poll-ms", type=float, default=20.0)
    parser.add_argument("--limit-seconds", type=float, default=8.0)
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}; pass --bench-scripts or set LAB_BENCH_SCRIPTS")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dp800 import Dp800  # noqa: PLC0415 - the bench path is resolved at runtime

    link = Link(args.port, args.baud, args.parity, timeout=0.2)
    psu = Dp800(args.psu, args.model)
    try:
        print(f"port {args.port} unit={args.unit} {args.baud} 8{args.parity}1")
        print(f"psu {psu.idn} channel {args.channel}: {args.volts} V / {args.amps} A")

        print("\n--- 0. Before power: is anything answering? ---")
        before = link.read_holding(0x00FD, 1, unit=args.unit)
        print(f"  0x00FD -> {before.error or hexdump(before.response)}")

        print("\n--- 1. Power cycle and first answer ---")
        psu.outputs_off()
        time.sleep(args.off_seconds)
        psu.set_current(args.channel, args.amps)
        psu.set_voltage(args.channel, args.volts)
        psu.output(args.channel, True)
        started = time.perf_counter()
        first = None
        attempts = 0
        while (time.perf_counter() - started) < args.limit_seconds:
            attempts += 1
            result = link.read_holding(0x00FD, 1, unit=args.unit)
            if result.ok:
                first = (time.perf_counter() - started) * 1000.0
                print(
                    f"  first answer after {first:.0f} ms "
                    f"(attempt {attempts}, request {hexdump(result.request)}, "
                    f"response {hexdump(result.response)})"
                )
                break
            time.sleep(args.poll_ms / 1000)
        if first is None:
            print(f"  no answer within {args.limit_seconds:.0f} s ({attempts} attempts)")
            print("  check power wiring, A/B polarity and the adapter")
            return

        time.sleep(1.0)
        supply = psu.measure(args.channel)
        print(
            f"  psu: {supply.voltage:.3f} V, {supply.current * 1000:.1f} mA, "
            f"mode {psu.mode(args.channel)}"
        )
        print(f"  wait 0-2 ms before the first frame is pointless: first answer ~{first:.0f} ms")

        print("\n--- 2. Factory settings after power up ---")
        settings = link.read_holding(0x00FA, 6, unit=args.unit)
        print(f"  0x00FA x6 -> {hexdump(settings.response) or settings.error}")
        for index, word in enumerate(settings.registers()):
            address = 0x00FA + index
            extra = ""
            if address == 0x00FE:
                extra = f" -> {BAUD_CODES.get(word, '?')} baud"
            elif address == 0x00FF:
                extra = f" -> parity {PARITY_CODES.get(word, '?')}"
            print(f"     0x{address:04X} {SETTINGS[address]:<20} = {word}{extra}")

        print("\n--- 3. Measurements right after power up ---")
        print(f"  current -> {hexdump(link.read_holding(0x0000, 2, unit=args.unit).response)}")
        print(f"  voltage -> {hexdump(link.read_holding(0x0020, 2, unit=args.unit).response)}")
    finally:
        try:
            psu.outputs_off()
            psu.close()
        finally:
            link.close()


if __name__ == "__main__":
    main()
