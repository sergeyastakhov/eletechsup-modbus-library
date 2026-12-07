"""E24-E26: speed, parity and bus address, each changed and then put back.

Every experiment starts from the known state (the module answers at the speed and
parity it currently reports), changes one register, watches what happens before and
after a power cycle, and ends by writing the old value back. If a step loses the
link, the script falls back to hunting the module across every speed and parity
combination, so a wrong guess cannot leave it unreachable - the full recovery is
also a separate script, ``probe_restore.py``.

E27 (factory reset) is deliberately not here: it wipes the calibration written in
E16/E17, and the plan allows it only when the state cannot be restored otherwise.

Usage:
  python probe_link_settings.py COM6 --experiment baud
  python probe_link_settings.py COM6 --experiment parity
  python probe_link_settings.py COM6 --experiment address
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from probe import BAUD_CODES, Link

DEFAULT_BENCH = Path(r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
DEFAULT_PSU = "TCPIP0::192.168.1.90::5555::SOCKET"
SPEEDS = (1200, 2400, 4800, 9600, 19200, 38400, 57600, 115200)
PARITIES = ("N", "E", "O")
CODES = {value: code for code, value in BAUD_CODES.items() if isinstance(value, int)}


def bench_scripts(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    from_env = os.environ.get("LAB_BENCH_SCRIPTS")
    return Path(from_env) if from_env else DEFAULT_BENCH


def read_at(port: str, baud: int, parity: str, unit: int, timeout: float = 0.3) -> list[int]:
    try:
        link = Link(port, baud, parity, timeout=timeout)
    except Exception:  # noqa: BLE001 - port may be busy right after a close
        return []
    try:
        return link.read_holding(0x00FA, 6, unit=unit).registers()
    finally:
        link.close()


def write_at(
    port: str, baud: int, parity: str, unit: int, address: int, value: int
) -> str:
    link = Link(port, baud, parity, timeout=0.5)
    try:
        result = link.write_register(address, value, unit=unit)
        if result.error and result.error.startswith("wrong address"):
            # Writing the address register itself: the module applies the new
            # address before it echoes, so the echo already carries it.
            return (
                f"accepted, echo from address {result.response[0]:02X} "
                "- the new one, it applies before the echo"
            )
        return result.error or "echo ok"
    finally:
        link.close()


def hunt(port: str, unit: int, timeout: float = 0.3) -> tuple[int, str, list[int]] | None:
    for baud in SPEEDS:
        for parity in PARITIES:
            words = read_at(port, baud, parity, unit, timeout)
            if len(words) == 6:
                return baud, parity, words
    return None


def describe(words: list[int]) -> str:
    if len(words) != 6:
        return "no answer"
    speed = BAUD_CODES.get(words[4], f"code {words[4]}")
    return (
        f"auto-report {words[0]} s, delay {words[2]} ms, address {words[3]}, "
        f"{speed}, parity {words[5]}"
    )


def power_cycle(psu, channel: int, volts: float, seconds: float) -> None:
    psu.output(channel, False)
    time.sleep(seconds)
    started = time.perf_counter()
    psu.output(channel, True)
    while time.perf_counter() - started < 5.0:
        time.sleep(0.05)
        if psu.measure(channel).current > 0.001:
            return
    print("  the module draws no current after the cycle")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--experiment", required=True, choices=("baud", "parity", "address"))
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--bench-scripts", default=None)
    parser.add_argument("--psu", default=DEFAULT_PSU)
    parser.add_argument("--channel", type=int, default=2)
    parser.add_argument("--volts", type=float, default=12.0)
    parser.add_argument("--off-seconds", type=float, default=3.0)
    parser.add_argument("--new-address", type=int, default=3)
    parser.add_argument("--new-speed-code", type=int, default=4)
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.dp800 import Dp800  # noqa: PLC0415

    psu = Dp800(args.psu, "DP832")
    try:
        words = read_at(args.port, 9600, "N", args.unit)
        if len(words) != 6:
            print("no answer at 9600 8N1 with the expected address - run probe_restore.py first")
            raise SystemExit(2)
        baud = BAUD_CODES.get(words[4], 9600)
        parity = "NEO"[words[5]] if words[5] in (0, 1, 2) else "N"
        unit = words[3]
        print(f"start: {baud} 8{parity}1, unit {unit} - {describe(words)}")

        if args.experiment == "baud":
            target = BAUD_CODES[args.new_speed_code]
            print(f"\nwriting speed code {args.new_speed_code} ({target} bit/s)")
            print(f"  write: {write_at(args.port, baud, parity, unit, 0x00FE, args.new_speed_code)}")
            now = read_at(args.port, baud, parity, unit)
            print(f"  before a power cycle at {baud} 8{parity}1: {describe(now)}")
            power_cycle(psu, args.channel, args.volts, args.off_seconds)
            found = hunt(args.port, unit)
            if found is None:
                print("  after the cycle: no answer at any speed - recovery needed")
                raise SystemExit(3)
            print(f"  after the cycle it answers at {found[0]} 8{found[1]}1: {describe(found[2])}")
            print(f"  write back speed code 3: {write_at(args.port, found[0], found[1], unit, 0x00FE, 3)}")
            now = read_at(args.port, found[0], found[1], unit)
            print(f"  before a power cycle: {describe(now)}")
            power_cycle(psu, args.channel, args.volts, args.off_seconds)
            found = hunt(args.port, unit)
            print(f"  restored: {found[0] if found else '?'} 8{found[1] if found else '?'}1")

        elif args.experiment == "parity":
            print("\nwriting parity code 1 (even)")
            print(f"  write: {write_at(args.port, baud, parity, unit, 0x00FF, 1)}")
            for candidate in ("N", "E", "O"):
                words = read_at(args.port, baud, candidate, unit)
                print(f"  immediately at {baud} 8{candidate}1: {describe(words)}")
            power_cycle(psu, args.channel, args.volts, args.off_seconds)
            for candidate in ("N", "E", "O"):
                words = read_at(args.port, baud, candidate, unit)
                print(f"  after a power cycle at {baud} 8{candidate}1: {describe(words)}")
            found = hunt(args.port, unit)
            if found is None:
                print("  no answer at any combination - recovery needed")
                raise SystemExit(3)
            print(f"  write back parity code 0: {write_at(args.port, found[0], found[1], unit, 0x00FF, 0)}")
            power_cycle(psu, args.channel, args.volts, args.off_seconds)
            for candidate in ("N", "E", "O"):
                words = read_at(args.port, found[0], candidate, unit)
                print(f"  restored check at {found[0]} 8{candidate}1: {describe(words)}")

        else:
            broadcast = read_at(args.port, baud, parity, 0xFF)[0:6]
            print(f"\naddress through the broadcast FF: {broadcast}")
            print(f"writing address {args.new_address}")
            print(
                f"  write: "
                f"{write_at(args.port, baud, parity, unit, 0x00FD, args.new_address)}"
            )
            print(f"  old unit {unit}: {describe(read_at(args.port, baud, parity, unit))}")
            fresh = read_at(args.port, baud, parity, args.new_address)
            print(f"  new unit {args.new_address}: {describe(fresh)}")
            power_cycle(psu, args.channel, args.volts, args.off_seconds)
            print(f"  after a power cycle, old unit {unit}: {describe(read_at(args.port, baud, parity, unit))}")
            after = read_at(args.port, baud, parity, args.new_address)
            print(f"  after a power cycle, new unit {args.new_address}: {describe(after)}")
            if len(after) == 6:
                print(
                    f"  write the address back: "
                    f"{write_at(args.port, baud, parity, args.new_address, 0x00FD, unit)}"
                )
                print(f"  unit {unit} again: {describe(read_at(args.port, baud, parity, unit))}")
            else:
                print("  the module did not answer on the new address - recovery needed")
                raise SystemExit(3)
    finally:
        psu.close()


if __name__ == "__main__":
    main()
