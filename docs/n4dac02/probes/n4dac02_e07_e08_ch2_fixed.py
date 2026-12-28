"""E07/E08 CH2 repeat using Single in AUTO sweep, 20 ms/div and 20 Mpts."""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
sys.path.insert(0, r"D:\AI\HomeAssistantDev\.scratch")

import serial
from bench_config import load_bench_config
from lab_bench import open_instrument
from n4dac02_e07_e08 import analyze, write

PORT = "COM6"
TIMEOUT = 0.4
OUT = Path(r"D:\AI\HomeAssistantDev\.scratch\n4dac02_e07_e08_ch2_fixed.json")


def configure(scope: object) -> None:
    scope.set_channel(1, display=True, probe=10.0, scale=5.0, coupling="DC")  # type: ignore[attr-defined]
    scope.write(":CHANnel1:BWLimit OFF")  # type: ignore[attr-defined]
    scope.set_timebase(0.02)  # type: ignore[attr-defined]
    scope.write(":TRIGger:SWEep AUTO")  # type: ignore[attr-defined]
    scope.edge_trigger(1, slope="POSitive", level=1.0)  # type: ignore[attr-defined]
    scope.set_acquire_type("NORMal")  # type: ignore[attr-defined]


def capture_after(scope: object, action, wait: float = 1.0) -> tuple[str, object]:
    scope.write(":TRIGger:SWEep AUTO")  # type: ignore[attr-defined]
    scope.run()  # type: ignore[attr-defined]
    time.sleep(0.2)
    scope.single()  # type: ignore[attr-defined]
    time.sleep(1.0)
    print("armed status", scope.trigger_status())  # type: ignore[attr-defined]
    action()
    time.sleep(wait)
    status = scope.trigger_status()  # type: ignore[attr-defined]
    if status != "STOP":
        scope.stop()  # type: ignore[attr-defined]
        time.sleep(0.2)
    wf = scope.waveform(1)  # type: ignore[attr-defined]
    return str(status), wf


def main() -> None:
    bench = load_bench_config()
    results: dict[str, object] = {"power_on": [], "step": []}
    with (
        open_instrument(bench, bench.default_for("psu")) as psu,
        open_instrument(bench, bench.default_for("load")) as load,
        open_instrument(bench, bench.default_for("scope")) as scope,
    ):
        with load.input_disabled(), psu.outputs_disabled():
            port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)
            try:
                psu.apply(1, 12.0, 0.1)
                psu.output(1, True)
                time.sleep(1.0)
                write(port, 0x0001, 1000)
                time.sleep(1.0)
                psu.output(1, False)
                time.sleep(3.0)
                scope.stop()
                configure(scope)
                print("memory", scope.memory_depth(), "sample", scope.sample_rate(), "timebase", scope.timebase())
                for supply in (12.0, 24.0):
                    psu.apply(1, supply, 0.1)
                    psu.output(1, False)
                    time.sleep(3.0)
                    for cycle in range(5):
                        status, wf = capture_after(scope, lambda: psu.output(1, True))
                        entry = {
                            "kind": "power_on_ch2_10v",
                            "supply_v": supply,
                            "cycle": cycle,
                            "time": datetime.now().isoformat(timespec="seconds"),
                            "trigger_status": status,
                            "stats": analyze(wf, (1.0, 4.5, 9.0, 9.8, 10.0)),
                            "psu": {"voltage": psu.measure(1).voltage, "current": psu.measure(1).current},
                        }
                        results["power_on"].append(entry)
                        print(entry)
                        psu.output(1, False)
                        time.sleep(3.0)
                for supply in (12.0, 24.0):
                    psu.apply(1, supply, 0.1)
                    psu.output(1, True)
                    time.sleep(1.0)
                    for cycle in range(2):
                        write(port, 0x0001, 10)
                        time.sleep(2.0)
                        def do_step():
                            print("write", write(port, 0x0001, 1000))
                        status, wf = capture_after(scope, do_step)
                        entry = {
                            "kind": "step_ch2_0.10_to_10.00v",
                            "supply_v": supply,
                            "cycle": cycle,
                            "time": datetime.now().isoformat(timespec="seconds"),
                            "trigger_status": status,
                            "stats": analyze(wf, (0.1, 1.0, 4.5, 5.0, 9.0, 9.8, 10.0)),
                            "psu": {"voltage": psu.measure(1).voltage, "current": psu.measure(1).current},
                        }
                        results["step"].append(entry)
                        print(entry)
                        write(port, 0x0001, 1000)
                        time.sleep(1.0)
                psu.apply(1, 12.0, 0.1)
                write(port, 0x0000, 500)
                write(port, 0x0001, 500)
            finally:
                port.close()
            print("PSU state at end", psu.output_state(1), psu.measure(1))
    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("saved", OUT)


if __name__ == "__main__":
    main()
