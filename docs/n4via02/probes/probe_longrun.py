"""E31: a long run in the integration's pace, then a burst.

Two frames per cycle (current pair, voltage pair) every five seconds, as a
coordinator with a five-second interval would do it, for ten minutes by default.
Every frame's latency is measured, every failure is recorded with its address and
reason, so a single lost frame in the middle of an hour cannot hide in an average.
The run ends with a burst of frames back to back, which is where a module that
hangs under traffic would show it.

No instruments are touched: the module must already be powered.

Usage: python probe_longrun.py COM6 --minutes 10
"""

from __future__ import annotations

import argparse
import statistics
import time

from probe import Link

CYCLES_PER_MINUTE = 12  # one cycle every five seconds


def timed_read(link: Link, address: int, unit: int) -> tuple[float, list[int], str | None]:
    started = time.monotonic()
    result = link.read_holding(address, 2, unit=unit)
    elapsed = (time.monotonic() - started) * 1000.0
    words = result.registers()
    if len(words) == 2:
        return elapsed, words, None
    reason = result.error or (
        f"exception {result.exception_code():02X}" if result.exception_code() is not None else "short"
    )
    return elapsed, [], reason


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--minutes", type=float, default=10.0)
    parser.add_argument("--interval", type=float, default=5.0)
    parser.add_argument("--burst", type=int, default=200)
    args = parser.parse_args()

    link = Link(args.port, 9600, "N", timeout=0.5)
    latencies: list[float] = []
    failures: list[tuple[float, str, str]] = []
    started = time.monotonic()
    deadline = started + args.minutes * 60.0
    cycles = 0
    try:
        print(
            f"long run: {args.minutes:g} min, one cycle every {args.interval:g} s, "
            f"two frames per cycle"
        )
        next_cycle = time.monotonic()
        while time.monotonic() < deadline:
            for address in (0x0000, 0x0020):
                elapsed, words, reason = timed_read(link, address, args.unit)
                latencies.append(elapsed)
                if reason is not None:
                    failures.append((time.monotonic() - started, f"0x{address:04X}", reason))
            cycles += 1
            if cycles % 12 == 0:
                print(f"  cycle {cycles}, elapsed {time.monotonic() - started:.0f} s, "
                      f"failures {len(failures)}", flush=True)
            next_cycle += args.interval
            time.sleep(max(0.0, next_cycle - time.monotonic()))

        print(f"\nlong run done: {cycles} cycles, {len(latencies)} frames")
        print("\nburst: frames back to back")
        burst_latencies: list[float] = []
        burst_failures = 0
        for _ in range(args.burst):
            for address in (0x0000, 0x0020):
                elapsed, _words, reason = timed_read(link, address, args.unit)
                burst_latencies.append(elapsed)
                if reason is not None:
                    burst_failures += 1
                    failures.append((time.monotonic() - started, "burst", reason))
        print(f"burst done: {len(burst_latencies)} frames, {burst_failures} failures")

        def report(title: str, values: list[float]) -> None:
            if not values:
                print(f"{title}: no frames")
                return
            ordered = sorted(values)
            p95 = ordered[int(len(ordered) * 0.95) - 1]
            print(
                f"{title}: min {ordered[0]:.1f} ms, median {statistics.median(values):.1f} ms, "
                f"p95 {p95:.1f} ms, max {ordered[-1]:.1f} ms"
            )

        report("\nlong run latency", latencies)
        report("burst latency", burst_latencies)
        if failures:
            print("\nfailures:")
            for when, where, reason in failures[:20]:
                print(f"  {when:.0f} s, {where}: {reason}")
            if len(failures) > 20:
                print(f"  ... and {len(failures) - 20} more")
        else:
            print("\nno failures")
        leftovers = link.read_holding(0x0000, 2, unit=args.unit).registers()
        print(f"module still answers: {leftovers}")
    finally:
        link.close()


if __name__ == "__main__":
    main()
