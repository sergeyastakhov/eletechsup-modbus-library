"""E03/E04: write CH2 raw values, read them back and measure O2 with APPA."""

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
CH2 = 0x0001
VALUES = (0, 1, 9, 10, 50, 100, 500, 1000, 1001, 1050, 1100, 500)
OUT = Path(r"D:\AI\HomeAssistantDev\.scratch\n4dac02_e03_ch2.json")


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
        return None, f"no header {header.hex(' ')}"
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


def stable_dmm(dmm: object) -> tuple[float | None, list[dict[str, object]]]:
    readings: list[dict[str, object]] = []
    previous: float | None = None
    for _ in range(10):
        r = dmm.read()  # type: ignore[attr-defined]
        readings.append({"value": r.value, "range": r.range_name, "mode": r.mode.name, "overload": r.overload})
        if previous is not None and abs(r.value - previous) <= max(0.004, abs(previous) * 0.002):
            return r.value, readings
        previous = r.value
        time.sleep(0.25)
    return previous, readings


def main() -> None:
    bench = load_bench_config()
    results: list[dict[str, object]] = []
    with open_instrument(bench, bench.default_for("psu")) as psu, open_instrument(
        bench, bench.default_for("dmm")
    ) as dmm:
        with psu.outputs_disabled():
            psu.apply(1, 12.0, 0.1)
            psu.output(1, True)
            time.sleep(1.0)
            print("PSU initial", psu.measure(1), "DMM initial", dmm.read())
            port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)
            try:
                for raw in VALUES:
                    tx = write(port, CH2, raw)
                    time.sleep(2.0)
                    stored, status = read(port, CH2)
                    actual, readings = stable_dmm(dmm)
                    entry = {
                        "setpoint_raw": raw,
                        "setpoint_v": raw / 100,
                        "tx": tx,
                        "stored_raw": stored,
                        "status": status,
                        "appa": actual,
                        "readings": readings,
                        "psu": {"voltage": psu.measure(1).voltage, "current": psu.measure(1).current},
                    }
                    results.append(entry)
                    print(entry)
                print("restore CH2=500:", write(port, CH2, 500))
                time.sleep(2.0)
                print("restored:", read(port, CH2), "APPA", dmm.read().value)
            finally:
                port.close()
            print("PSU end", psu.measure(1))
    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("saved", OUT)


if __name__ == "__main__":
    main()
