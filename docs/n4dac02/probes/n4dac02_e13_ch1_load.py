"""E13: CH1 at 5 V into DL3031A CC levels 0..25 mA."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")

from bench_config import load_bench_config
from lab_bench import open_instrument

OUT = Path(r"D:\AI\HomeAssistantDev\.scratch\n4dac02_e13_ch1_load.json")


def dmm_value(dmm: object) -> float:
    r = dmm.read()  # type: ignore[attr-defined]
    return r.value


def main() -> None:
    bench = load_bench_config()
    results: list[dict[str, object]] = []
    with (
        open_instrument(bench, bench.default_for("psu")) as psu,
        open_instrument(bench, bench.default_for("dmm")) as dmm,
        open_instrument(bench, bench.default_for("load")) as load,
    ):
        with load.input_disabled(), psu.outputs_disabled():
            psu.apply(1, 12.0, 0.1)
            psu.output(1, True)
            time.sleep(1.0)
            print("no load PSU:", psu.measure(1), "APPA:", dmm_value(dmm))
            load.set_mode("CC")
            print("input off point:", load.input_state(), load.mode(), load.level())
            for amps in (0.005, 0.010, 0.015, 0.020, 0.025):
                load.set_level(amps, "CC")
                load.input(True)
                time.sleep(3.0)
                psu_reading = psu.measure(1)
                load_reading = load.measure()
                entry = {
                    "setpoint_a": amps,
                    "psu": {"voltage": psu_reading.voltage, "current": psu_reading.current, "power": psu_reading.power},
                    "load": {"voltage": load_reading.voltage, "current": load_reading.current, "power": load_reading.power},
                    "appa": dmm_value(dmm),
                }
                results.append(entry)
                print(entry)
                load.input(False)
                time.sleep(0.3)
            print("final input:", load.input_state(), "PSU:", psu.measure(1))
    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("saved", OUT)


if __name__ == "__main__":
    main()
