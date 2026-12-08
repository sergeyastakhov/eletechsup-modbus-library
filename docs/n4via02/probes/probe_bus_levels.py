"""Who drives the line: the adapter or the module? The levels give it away.

The two drivers on this bench do not produce the same differential levels, so a frame
can be attributed to its sender by its levels alone. Three situations are measured:

1. the module talks on its own (auto-report on, nothing sent by the host);
2. only the host talks (frames to an address nobody answers);
3. a normal exchange, where both talk.

For every low run in the capture the median level is taken, and the runs are grouped by
value: one group is one driver. The group seen in case 1 is the module's, the group in
case 2 is the adapter's, and case 3 should contain both.

Usage: python probe_bus_levels.py COM6
"""

from __future__ import annotations

import argparse
import os
import statistics
import sys
import time
from pathlib import Path

from probe import Link, crc16

DEFAULT_BENCH = Path(r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
DEFAULT_SCOPE = "TCPIP0::192.168.1.51::5555::SOCKET"


def bench_scripts(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    from_env = os.environ.get("LAB_BENCH_SCRIPTS")
    return Path(from_env) if from_env else DEFAULT_BENCH


def runs(time_axis, voltage, threshold, minimum_samples: int = 3):
    """Split the capture into high and low runs; return (level, samples) per run."""
    result = []
    state = voltage[0] > threshold
    start = 0
    for index in range(1, len(voltage)):
        current = voltage[index] > threshold
        if current != state:
            if index - start >= minimum_samples:
                result.append((state, statistics.median(voltage[start:index]), index - start))
            state = current
            start = index
    if len(voltage) - start >= minimum_samples:
        result.append((state, statistics.median(voltage[start:]), len(voltage) - start))
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--absent", type=int, default=3)
    parser.add_argument("--bench-scripts", default=None)
    parser.add_argument("--scope", default=DEFAULT_SCOPE)
    parser.add_argument("--channel", type=int, default=1)
    parser.add_argument("--scale", type=float, default=2.0)
    parser.add_argument("--probe", type=float, default=10.0)
    parser.add_argument("--timebase", type=float, default=0.01)
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.mso5000 import Mso5000  # noqa: PLC0415

    from probe_bus_wire import capture_raw, levels  # noqa: PLC0415

    scope = Mso5000(args.scope, "MSO5074")
    link = Link(args.port, 9600, "N", timeout=0.5)

    def grab(send=None, count=4) -> tuple[float, float, list[tuple[bool, float, int]]]:
        scope.run()
        time.sleep(0.2)
        if send is not None:
            for _ in range(count):
                link.port.write(send)
                link.port.flush()
                time.sleep(0.03)
        time.sleep(0.2)
        time_axis, voltage = capture_raw(scope, args.channel, int(scope.memory_depth()))
        high, low, threshold = levels(voltage)
        return high, low, runs(time_axis, voltage, threshold)

    def summarise(title: str, high: float, low: float, parts) -> None:
        lows = [level for is_high, level, _samples in parts if not is_high]
        highs = [level for is_high, level, _samples in parts if is_high and level < high - 0.05]
        print(f"\n{title}: {len(parts)} runs, percentile levels high {high:+.2f} V, low {low:+.2f} V")
        if lows:
            print(f"  low runs: {len(lows)}, levels {sorted(round(value, 2) for value in set(lows))[:8]}")
        if highs:
            print(f"  high runs below the idle: {len(highs)}, levels {sorted(round(value, 2) for value in set(highs))[:8]}")

    try:
        scope.set_channel(
            args.channel, display=True, scale=args.scale, offset=0.0, coupling="DC", probe=args.probe
        )
        scope.write(f":CHANnel{args.channel}:BWLimit 20M")
        scope.set_timebase(args.timebase, 0.0)
        scope.write(":TRIGger:SWEep AUTO")
        print(f"scope {scope.idn}")

        body = bytes((args.unit, 0x03, 0x00, 0x00, 0x00, 0x02))
        frame = body + crc16(body).to_bytes(2, "little")
        absent = bytes((args.absent, 0x03, 0x00, 0x00, 0x00, 0x02))
        absent_frame = absent + crc16(absent).to_bytes(2, "little")

        print("\n--- 1. only the module talks: auto-report on, host silent ---")
        link.write_register(0x00FA, 1, unit=args.unit)
        time.sleep(1.5)
        high, low, parts = grab()
        summarise("auto-report", high, low, parts)
        module_units = sorted({round(level, 2) for is_high, level, _ in parts if not is_high})
        link.write_register(0x00FA, 0, unit=args.unit)
        time.sleep(0.5)

        print("\n--- 2. only the host talks: frames to an absent unit ---")
        high, low, parts = grab(send=absent_frame)
        summarise("host only", high, low, parts)
        host_units = sorted({round(level, 2) for is_high, level, _ in parts if not is_high})

        print("\n--- 3. a normal exchange ---")
        high, low, parts = grab(send=frame)
        summarise("exchange", high, low, parts)

        print("\nresult:")
        print(f"  module-only low levels: {module_units}")
        print(f"  host-only  low levels:  {host_units}")
        if module_units and host_units and set(module_units) != set(host_units):
            print("  the two drivers drive the line to different levels")
        elif module_units and host_units:
            print("  the two drivers look the same at this resolution")
    finally:
        try:
            link.write_register(0x00FA, 0, unit=args.unit)
        except Exception:  # noqa: BLE001 - best effort
            pass
        link.close()
        scope.close()


if __name__ == "__main__":
    main()
