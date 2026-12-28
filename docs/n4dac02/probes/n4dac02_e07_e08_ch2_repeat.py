"""Repeat E07/E08 on CH2 with a fresh MSO session for every capture."""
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
OUT = Path(r"D:\AI\HomeAssistantDev\.scratch\n4dac02_e07_e08_ch2_repeat.json")


def fresh_scope(bench):
    return open_instrument(bench, bench.default_for("scope"))


def main() -> None:
    bench = load_bench_config()
    results: dict[str, object] = {"power_on": [], "step": []}
    with open_instrument(bench, bench.default_for("psu")) as psu, open_instrument(
        bench, bench.default_for("load")
    ) as load:
        with load.input_disabled(), psu.outputs_disabled():
            port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)
            try:
                psu.apply(1, 12.0, 0.1)
                psu.output(1, True)
                time.sleep(1.0)
                write(port, 0x0001, 1000)  # 10.00 V for CH2
                time.sleep(1.0)
                psu.output(1, False)
                time.sleep(1.0)
                for supply in (12.0, 24.0):
                    psu.apply(1, supply, 0.1)
                    psu.output(1, False)
                    time.sleep(1.0)
                    for cycle in range(5):
                        with fresh_scope(bench) as scope:
                            scope.set_channel(1, display=True, probe=10.0, scale=5.0, coupling="DC")
                            scope.write(":CHANnel1:BWLimit 20M")
                            scope.set_timebase(0.01)
                            scope.write(":TRIGger:SWEep NORMal")
                            scope.edge_trigger(1, slope="POSitive", level=5.0)
                            scope.set_acquire_type("NORMal")
                            scope.run()
                            time.sleep(0.2)
                            scope.single()
                            time.sleep(0.2)
                            psu.output(1, True)
                            time.sleep(1.0)
                            status = scope.trigger_status()
                            scope.stop()
                            time.sleep(0.2)
                            wf = scope.waveform(1)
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
                        time.sleep(0.8)
                for supply in (12.0, 24.0):
                    psu.apply(1, supply, 0.1)
                    psu.output(1, True)
                    time.sleep(1.0)
                    for cycle in range(2):
                        write(port, 0x0001, 10)  # 0.10 V
                        time.sleep(2.0)
                        with fresh_scope(bench) as scope:
                            scope.set_channel(1, display=True, probe=10.0, scale=5.0, coupling="DC")
                            scope.write(":CHANnel1:BWLimit 20M")
                            scope.set_timebase(0.01)
                            scope.write(":TRIGger:SWEep NORMal")
                            scope.edge_trigger(1, slope="POSitive", level=5.0)
                            scope.set_acquire_type("NORMal")
                            scope.run()
                            time.sleep(0.2)
                            scope.single()
                            time.sleep(0.2)
                            write_duration = write(port, 0x0001, 1000)
                            time.sleep(1.0)
                            status = scope.trigger_status()
                            scope.stop()
                            time.sleep(0.2)
                            wf = scope.waveform(1)
                            entry = {
                                "kind": "step_ch2_0.10_to_10.00v",
                                "supply_v": supply,
                                "cycle": cycle,
                                "time": datetime.now().isoformat(timespec="seconds"),
                                "trigger_status": status,
                                "write_duration_s": write_duration,
                                "stats": analyze(wf, (0.1, 1.0, 4.5, 9.0, 9.8, 10.0)),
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
            print("PSU off", psu.output_state(1), psu.measure(1))
    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("saved", OUT)


if __name__ == "__main__":
    main()
