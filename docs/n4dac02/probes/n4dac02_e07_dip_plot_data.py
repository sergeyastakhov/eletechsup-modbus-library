"""Collect clean 20 ms/div CH2 startup waveforms for dip plots at 2.5, 5 and 10 V."""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
sys.path.insert(0, r"D:\AI\HomeAssistantDev\.scratch")

import numpy as np
import serial
from bench_config import load_bench_config
from lab_bench import open_instrument
from n4dac02_e07_e08 import write

OUT = Path(r"D:\AI\HomeAssistantDev\.scratch\n4dac02_e07_dip_plot_data.json")


def scale_for(raw: int) -> float:
    if raw <= 250:
        return 1.0
    if raw <= 500:
        return 2.0
    return 5.0


def configure(scope: object, raw: int) -> None:
    scope.set_channel(1, display=True, probe=10.0, scale=scale_for(raw), coupling="DC")
    scope.write(":CHANnel1:BWLimit OFF")
    scope.set_timebase(0.02)
    scope.write(":TRIGger:SWEep AUTO")
    scope.edge_trigger(1, slope="POSitive", level=1.0)
    scope.set_acquire_type("NORMal")


def main() -> None:
    bench = load_bench_config()
    results: list[dict[str, object]] = []
    with open_instrument(bench, bench.default_for("psu")) as psu, open_instrument(
        bench, bench.default_for("load")
    ) as load, open_instrument(bench, bench.default_for("scope")) as scope:
        with load.input_disabled(), psu.outputs_disabled():
            port = serial.Serial("COM6", 9600, bytesize=8, parity="N", stopbits=1, timeout=0.4)
            try:
                psu.apply(1, 24.0, 0.1)
                psu.output(1, True)
                time.sleep(1.0)
                write(port, 0x0001, 500)
                time.sleep(1.0)
                psu.output(1, False)
                time.sleep(3.0)
                for raw in (250, 500, 1000):
                    psu.output(1, True)
                    time.sleep(1.0)
                    write(port, 0x0001, raw)
                    time.sleep(1.0)
                    psu.output(1, False)
                    time.sleep(3.0)
                    configure(scope, raw)
                    scope.stop()
                    for loaded in (False, True):
                        if loaded:
                            load.set_mode("CC")
                            load.set_level(0.02, "CC")
                            load.input(True)
                            time.sleep(3.0)
                        for attempt in range(3):
                            scope.write(":TRIGger:SWEep AUTO")
                            scope.run()
                            time.sleep(0.2)
                            scope.single()
                            time.sleep(1.0)
                            print("armed", raw, loaded, attempt, scope.trigger_status())
                            psu.output(1, True)
                            time.sleep(2.0)
                            status = scope.trigger_status()
                            if status == "STOP":
                                break
                            scope.stop()
                            psu.output(1, False)
                            time.sleep(3.0)
                        if status != "STOP":
                            raise SystemExit(f"capture failed for raw={raw} loaded={loaded}: {status}")
                        scope.stop()
                        time.sleep(0.2)
                        wf = scope.waveform(1)
                        v = np.asarray(wf.voltage, dtype=float)
                        t = np.asarray(wf.time, dtype=float)
                        entry = {
                            "time": datetime.now().isoformat(timespec="seconds"),
                            "supply_v": 24.0,
                            "setpoint_v": raw / 100,
                            "load": "20mA" if loaded else "no-load",
                            "status": status,
                            "scale": scale_for(raw),
                            "x_increment": float(wf.x_increment),
                            "time_start": float(t[0]),
                            "time_end": float(t[-1]),
                            "voltage": [round(float(x), 6) for x in v],
                            "psu": {"voltage": psu.measure(1).voltage, "current": psu.measure(1).current},
                            "load_reading": {"voltage": load.measure().voltage, "current": load.measure().current},
                        }
                        results.append(entry)
                        print({k: entry[k] for k in ("setpoint_v", "load", "status", "psu", "load_reading")})
                        psu.output(1, False)
                        time.sleep(3.0)
                        if loaded:
                            load.input(False)
                            time.sleep(1.0)
                psu.apply(1, 12.0, 0.1)
                psu.output(1, True)
                time.sleep(1.0)
                write(port, 0x0000, 500)
                write(port, 0x0001, 500)
            finally:
                port.close()
            print("PSU state at end", psu.output_state(1), psu.measure(1))
    OUT.write_text(json.dumps(results, ensure_ascii=False) + "\n", encoding="utf-8")
    print("saved", OUT)


if __name__ == "__main__":
    main()
