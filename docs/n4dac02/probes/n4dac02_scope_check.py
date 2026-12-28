"""Verify that the MSO5074 channel 1 sees the 5 V O1 output with a 10X passive probe."""

from __future__ import annotations

import sys
import time

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")

from bench_config import load_bench_config
from lab_bench import open_instrument


def main() -> None:
    bench = load_bench_config()
    with (
        open_instrument(bench, bench.default_for("psu")) as psu,
        open_instrument(bench, bench.default_for("dmm")) as dmm,
        open_instrument(bench, bench.default_for("scope")) as scope,
    ):
        psu.apply(1, 12.0, 0.1)
        psu.output(1, True)
        time.sleep(1.0)
        print("PSU", psu.measure(1), "APPA", dmm.read().value)
        scope.set_channel(1, display=True, probe=10.0, scale=1.0, coupling="DC")
        scope.set_timebase(0.001)
        scope.run()
        time.sleep(2.0)
        print("channel state", scope.channel(1))
        print("timebase", scope.timebase())
        print("measure", scope.measure_many(1))
        print("trigger", scope.trigger_status())


if __name__ == "__main__":
    main()
