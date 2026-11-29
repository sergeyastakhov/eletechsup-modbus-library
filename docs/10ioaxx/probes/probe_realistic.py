"""Realistic polling: every 5 s two requests per address, like the integration will do."""

from __future__ import annotations

import statistics
import sys
import time

from probe import Link
from probe2 import precise

ADDRESSES = (1, 2, 3, 4, 5)
CYCLE_SECONDS = 5.0
DURATION_SECONDS = 300.0


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port, timeout=1.5)
    try:
        errors = {unit: 0 for unit in ADDRESSES}
        samples: dict[int, list[float]] = {unit: [] for unit in ADDRESSES}
        started = time.perf_counter()
        cycles = 0
        while time.perf_counter() - started < DURATION_SECONDS:
            cycle_started = time.perf_counter()
            for unit in ADDRESSES:
                for address in (0x0080, 0x0090):
                    _rsp, elapsed, error = precise(
                        link, bytes([unit, 0x03]) + address.to_bytes(2, "big") + (1).to_bytes(2, "big")
                    )
                    if error:
                        errors[unit] += 1
                    else:
                        samples[unit].append(elapsed)
            cycles += 1
            if cycles % 6 == 0:
                summary = ", ".join(
                    f"{unit}:{len(samples[unit])}/{len(samples[unit]) + errors[unit]}" for unit in ADDRESSES
                )
                print(f"  цикл {cycles:>2} ({int(time.perf_counter() - started)} с): успешных {summary}", flush=True)
            rest = CYCLE_SECONDS - (time.perf_counter() - cycle_started)
            if rest > 0:
                time.sleep(rest)

        print()
        print(f"всего циклов: {cycles}")
        for unit in ADDRESSES:
            total = len(samples[unit]) + errors[unit]
            median = statistics.median(samples[unit]) if samples[unit] else 0
            print(f"  адрес {unit}: ошибок {errors[unit]}/{total}, медиана {median:.0f} мс")
    finally:
        link.close()


if __name__ == "__main__":
    main()
