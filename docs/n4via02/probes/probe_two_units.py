"""E43: two modules on one bus - addressing, collisions and the broadcast trap.

Both modules are on A+/B- with one 120 Ohm terminator at the far end. The script walks
through what the library will have to live with:

A. both addresses answer their own settings, an absent address stays silent;
B. five hundred frames alternating between the two addresses, five milliseconds apart;
C. the broadcast read of the address register, which both modules answer at once;
D. the auto-report enabled on one module and then on both, counted by address.

The broadcast write is never used here: it would change both addresses at once.

Usage: python probe_two_units.py COM6 --first 1 --second 2
"""

from __future__ import annotations

import argparse
import time
from collections import Counter

from probe import Link


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--first", type=int, default=1)
    parser.add_argument("--second", type=int, default=2)
    parser.add_argument("--absent", type=int, default=3)
    parser.add_argument("--frames", type=int, default=500)
    parser.add_argument("--gap", type=float, default=5.0)
    parser.add_argument("--listen", type=float, default=5.0)
    args = parser.parse_args()

    link = Link(args.port, 9600, "N", timeout=0.5)

    def settings(unit: int) -> str:
        result = link.read_holding(0x00FA, 6, unit=unit)
        return result.error or str(result.registers())

    try:
        print("--- A. addresses ---")
        for unit in (args.first, args.second, args.absent):
            print(f"  unit {unit}: {settings(unit)}")

        print(f"\n--- B. {args.frames} frames alternating, gap {args.gap:g} ms ---")
        previous = link.gap_ms
        link.gap_ms = args.gap
        outcomes: Counter[str] = Counter()
        per_unit: dict[int, Counter[str]] = {args.first: Counter(), args.second: Counter()}
        try:
            for index in range(args.frames):
                unit = args.first if index % 2 == 0 else args.second
                result = link.read_holding(0x0000, 2, unit=unit)
                code = result.exception_code()
                if result.error:
                    outcomes[result.error] += 1
                    per_unit[unit][result.error] += 1
                elif code is not None:
                    outcomes[f"exception {code:02X}"] += 1
                    per_unit[unit][f"exception {code:02X}"] += 1
                else:
                    outcomes["ok"] += 1
                    per_unit[unit]["ok"] += 1
        finally:
            link.gap_ms = previous
        print(f"  total: {dict(outcomes)}")
        for unit, counter in per_unit.items():
            print(f"  unit {unit}: {dict(counter)}")

        print("\n--- C. broadcast read of the address register, ten attempts ---")
        replies: Counter[str] = Counter()
        for _ in range(10):
            result = link.read_holding(0x00FD, 1, unit=0xFF)
            replies[result.error or ("ok " + " ".join(f"{byte:02X}" for byte in result.response))] += 1
        for reply, count in replies.items():
            print(f"  {count} x {reply}")

        print(f"\n--- D. auto-report on one module, then on both ---")
        link.write_register(0x00FA, 1, unit=args.first)
        time.sleep(0.3)
        seen: Counter[int] = Counter()
        started = time.monotonic()
        while time.monotonic() - started < args.listen:
            if link.port.in_waiting:
                chunk = link.port.read(link.port.in_waiting)
                if chunk:
                    seen[chunk[0]] += len(chunk) // 9 or 1
            time.sleep(0.01)
        print(f"  report on unit {args.first} only: chunks by address {dict(seen)}")
        link.write_register(0x00FA, 0, unit=args.first)
        time.sleep(0.5)

        link.write_register(0x00FA, 1, unit=args.first)
        link.write_register(0x00FA, 1, unit=args.second)
        time.sleep(0.3)
        seen = Counter()
        started = time.monotonic()
        while time.monotonic() - started < args.listen:
            if link.port.in_waiting:
                chunk = link.port.read(link.port.in_waiting)
                if chunk:
                    seen[chunk[0]] += 1
            time.sleep(0.01)
        print(f"  report on both: chunks by address {dict(seen)}")
        link.write_register(0x00FA, 0, unit=args.first)
        link.write_register(0x00FA, 0, unit=args.second)
        time.sleep(0.5)
        print(f"\n  after switching the reports off: unit {args.first} {settings(args.first)}, "
              f"unit {args.second} {settings(args.second)}")
    finally:
        for unit in (args.first, args.second):
            try:
                link.write_register(0x00FA, 0, unit=unit)
            except Exception:  # noqa: BLE001 - best effort
                pass
        link.close()


if __name__ == "__main__":
    main()
