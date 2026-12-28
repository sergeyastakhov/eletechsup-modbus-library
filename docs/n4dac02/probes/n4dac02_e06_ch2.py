"""E06: CH2 AC ripple at 12 V and 24 V, unloaded and with DL3031A 20 mA.

APPA is disconnected during this run; scope is on O2 and the load is on O2.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")

import serial
from bench_config import load_bench_config
from lab_bench import open_instrument

PORT = "COM6"
TIMEOUT = 0.4
PAUSE = 0.035
OUT = Path(r"D:\AI\HomeAssistantDev\.scratch\n4dac02_e06_ch2.json")
POINTS = (10, 100, 190, 200, 1000)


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


def write(port: serial.Serial, address: int, value: int) -> str:
    port.reset_input_buffer()
    port.write(frame(1, 6, address, value))
    port.flush()
    response = port.read(8)
    time.sleep(PAUSE)
    return response.hex(" ").upper() if response else "no answer"


def read(port: serial.Serial, address: int) -> tuple[int | None, str]:
    port.reset_input_buffer()
    port.write(frame(1, 3, address, 1))
    port.flush()
    header = port.read(3)
    if len(header) < 3:
        time.sleep(PAUSE)
        return None, "no header"
    if header[1] & 0x80:
        rest = port.read(2)
        time.sleep(PAUSE)
        return None, f"exception {header[2]} ({rest.hex(' ')})"
    byte_count = header[2]
    body = port.read(byte_count + 2)
    time.sleep(PAUSE)
    if len(body) < byte_count + 2:
        return None, f"short {body.hex(' ')}"
    return int.from_bytes(body[:2], "big"), "ok"


def measure(scope: object) -> dict[str, float | None]:
    result = scope.measure_many(1)  # type: ignore[attr-defined]
    return {
        "vpp": result.get("VPP"),
        "vmax": result.get("VMAX"),
        "vmin": result.get("VMIN"),
        "vavg": result.get("VAVG"),
        "vrms": result.get("VRMS"),
        "frequency": result.get("FREQuency"),
        "period": result.get("PERIod"),
        "rtime": result.get("RTIMe"),
    }


def main() -> None:
    bench = load_bench_config()
    results: list[dict[str, object]] = []
    with (
        open_instrument(bench, bench.default_for("psu")) as psu,
        open_instrument(bench, bench.default_for("load")) as load,
        open_instrument(bench, bench.default_for("scope")) as scope,
    ):
        with load.input_disabled(), psu.outputs_disabled():
            psu.apply(1, 12.0, 0.1)
            psu.output(1, True)
            time.sleep(1.0)
            port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)
            try:
                scope.set_channel(1, display=True, probe=10.0, scale=0.1, coupling="AC")
                scope.write(":CHANnel1:BWLimit 20M")
                scope.set_timebase(0.02)
                for supply in (12.0, 24.0):
                    psu.apply(1, supply, 0.1)
                    time.sleep(1.0)
                    for loaded in (False, True):
                        if loaded:
                            load.set_mode("CC")
                            load.set_level(0.02, "CC")
                            load.input(True)
                            time.sleep(3.0)
                        label = "20mA" if loaded else "no-load"
                        for raw in POINTS:
                            write(port, 0x0001, raw)
                            time.sleep(2.0)
                            scope.run()
                            time.sleep(1.0)
                            psu_reading = psu.measure(1)
                            load_reading = load.measure()
                            entry = {
                                "supply_v": supply,
                                "load": label,
                                "setpoint_v": raw / 100,
                                "stored": read(port, 0x0001),
                                "scope": measure(scope),
                                "psu": {"voltage": psu_reading.voltage, "current": psu_reading.current},
                                "load_reading": {"voltage": load_reading.voltage, "current": load_reading.current},
                            }
                            results.append(entry)
                            print(entry)
                        if loaded:
                            load.input(False)
                            time.sleep(1.0)
            finally:
                port.close()
            load.input(False)
            psu.apply(1, 12.0, 0.1)
            time.sleep(1.0)
            port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)
            try:
                print("restore CH1=500:", write(port, 0x0000, 500))
                print("restore CH2=500:", write(port, 0x0001, 500))
                time.sleep(1.0)
                print("final CH1:", read(port, 0x0000), "CH2:", read(port, 0x0001))
            finally:
                port.close()
            print("PSU end", psu.measure(1))
    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("saved", OUT)


if __name__ == "__main__":
    main()
