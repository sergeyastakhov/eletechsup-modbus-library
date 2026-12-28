"""E08: one CH1 step 0.05 -> 5 V at 12 V and 24 V, with scope channel 1."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
sys.path.insert(0, r"D:\AI\HomeAssistantDev\.scratch")

import numpy as np
import serial
from bench_config import load_bench_config
from lab_bench import open_instrument

from n4dac02_e07_e08 import analyze, write

PORT = "COM6"
TIMEOUT = 0.4
OUT = Path(r"D:\AI\HomeAssistantDev\.scratch\n4dac02_e08_steps.json")


def main() -> None:
    bench = load_bench_config()
    results: list[dict[str, object]] = []
    with open_instrument(bench, bench.default_for("psu")) as psu, open_instrument(
        bench, bench.default_for("load")
    ) as load, open_instrument(bench, bench.default_for("scope")) as scope:
        with load.input_disabled(), psu.outputs_disabled():
            port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)
            try:
                for supply in (12.0, 24.0):
                    psu.apply(1, supply, 0.1)
                    psu.output(1, True)
                    time.sleep(1.0)
                    print("low:", write(port, 0x0000, 5))
                    time.sleep(2.0)
                    scope.set_channel(1, display=True, probe=10.0, scale=2.0, coupling="DC")
                    scope.write(":CHANnel1:BWLimit 20M")
                    scope.set_timebase(0.01)
                    scope.write(":TRIGger:SWEep NORMal")
                    scope.edge_trigger(1, slope="POSitive", level=1.0)
                    scope.set_acquire_type("NORMal")
                    scope.run()
                    time.sleep(0.2)
                    scope.single()
                    time.sleep(0.2)
                    print("armed", scope.trigger_status(), "sweep", scope.query(":TRIGger:SWEep?"))
                    write_duration = write(port, 0x0000, 500)
                    time.sleep(1.0)
                    status = scope.trigger_status()
                    scope.stop()
                    time.sleep(0.2)
                    wf = scope.waveform(1)
                    stats = analyze(wf, (0.1, 1.0, 4.5, 4.9, 5.0))
                    v = np.asarray(wf.voltage, dtype=float)
                    t = np.asarray(wf.time, dtype=float)
                    # Find the last sample outside the +-1 % band after the peak.
                    outside = np.where(np.abs(v - 5.0) > 0.05)[0]
                    late = outside[outside > int(v.argmax())]
                    stats["last_outside_1pct_after_peak"] = float(t[late[-1]]) if len(late) else None
                    results.append({
                        "supply_v": supply,
                        "write_duration_s": write_duration,
                        "trigger_status": status,
                        "stats": stats,
                        "psu": {"voltage": psu.measure(1).voltage, "current": psu.measure(1).current},
                    })
                    print(results[-1])
                    write(port, 0x0000, 500)
                    time.sleep(1.0)
                write(port, 0x0001, 500)
            finally:
                port.close()
            print("PSU off", psu.output_state(1), psu.measure(1))
    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("saved", OUT)


if __name__ == "__main__":
    main()
