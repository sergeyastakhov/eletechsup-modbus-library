"""E07/E08: power-on transients and CH1 step response, no load, with MSO5074 channel 1."""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")

import numpy as np
import serial
from bench_config import load_bench_config
from lab_bench import open_instrument

PORT = "COM6"
TIMEOUT = 0.4
PAUSE = 0.035
OUT = Path(r"D:\AI\HomeAssistantDev\.scratch\n4dac02_e07_e08.json")


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def frame(slave: int, function: int, address: int, value: int) -> bytes:
    body = bytes((slave, function, address >> 8, address & 0xFF, value >> 8, value & 0xFF))
    crc = crc16(body)
    return body + bytes((crc & 0xFF, crc >> 8))


def write(port: serial.Serial, address: int, value: int) -> float:
    started = time.monotonic()
    port.reset_input_buffer()
    port.write(frame(1, 6, address, value))
    port.flush()
    response = port.read(8)
    time.sleep(PAUSE)
    return time.monotonic() - started


def analyze(wf: object, thresholds: tuple[float, ...]) -> dict[str, object]:
    v = np.asarray(wf.voltage, dtype=float)  # type: ignore[attr-defined]
    t = np.asarray(wf.time, dtype=float)  # type: ignore[attr-defined]
    result: dict[str, object] = {
        "points": len(v),
        "t_start": float(t[0]),
        "t_end": float(t[-1]),
        "dt": float(wf.x_increment),  # type: ignore[attr-defined]
        "vmin": float(v.min()),
        "vmax": float(v.max()),
        "vmean": float(v.mean()),
        "vmax_time": float(t[int(v.argmax())]),
        "vmin_time": float(t[int(v.argmin())]),
    }
    for threshold in thresholds:
        indices = np.where(v > threshold)[0]
        if len(indices):
            result[f"first_above_{threshold}"] = float(t[int(indices[0])])
            result[f"last_above_{threshold}"] = float(t[int(indices[-1])])
        else:
            result[f"first_above_{threshold}"] = None
            result[f"last_above_{threshold}"] = None
    return result


def main() -> None:
    bench = load_bench_config()
    results: dict[str, object] = {"power_on": [], "step": []}
    with (
        open_instrument(bench, bench.default_for("psu")) as psu,
        open_instrument(bench, bench.default_for("dmm")) as dmm,
        open_instrument(bench, bench.default_for("load")) as load,
        open_instrument(bench, bench.default_for("scope")) as scope,
    ):
        with load.input_disabled(), psu.outputs_disabled():
            port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)
            try:
                write(port, 0x0000, 500)
                write(port, 0x0001, 500)
                time.sleep(1.0)
                scope.set_channel(1, display=True, probe=10.0, scale=2.0, coupling="DC")
                scope.write(":CHANnel1:BWLimit 20M")
                scope.set_timebase(0.01)
                scope.edge_trigger(1, slope="POSitive", level=1.0)
                scope.set_acquire_type("NORMal")
                for supply in (12.0, 24.0):
                    psu.apply(1, supply, 0.1)
                    psu.output(1, False)
                    time.sleep(1.0)
                    for cycle in range(5):
                        scope.write(":TRIGger:SWEep NORMal")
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
                            "kind": "power_on",
                            "supply_v": supply,
                            "cycle": cycle,
                            "time": datetime.now().isoformat(timespec="seconds"),
                            "trigger_status": status,
                            "stats": analyze(wf, (1.0, 4.5, 4.9, 5.0)),
                            "psu": {"voltage": psu.measure(1).voltage, "current": psu.measure(1).current},
                            "appa": dmm.read().value,  # type: ignore[attr-defined]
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
                        write(port, 0x0000, 5)
                        time.sleep(2.0)
                        scope.write(":TRIGger:SWEep NORMal")
                        scope.run()
                        time.sleep(0.2)
                        scope.single()
                        time.sleep(0.2)
                        write_duration = write(port, 0x0000, 500)
                        time.sleep(1.0)
                        status = scope.trigger_status()
                        scope.stop()
                        time.sleep(0.2)
                        wf = scope.waveform(1)
                        entry = {
                            "kind": "step",
                            "supply_v": supply,
                            "cycle": cycle,
                            "time": datetime.now().isoformat(timespec="seconds"),
                            "trigger_status": status,
                            "write_duration_s": write_duration,
                            "stats": analyze(wf, (0.1, 1.0, 4.5, 4.9, 5.0)),
                            "psu": {"voltage": psu.measure(1).voltage, "current": psu.measure(1).current},
                            "appa": dmm.read().value,  # type: ignore[attr-defined]
                        }
                        results["step"].append(entry)
                        print(entry)
                    write(port, 0x0000, 500)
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
