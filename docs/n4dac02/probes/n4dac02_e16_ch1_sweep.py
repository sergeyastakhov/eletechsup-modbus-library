"""E16: lower the supply and follow CH1/CH2 readback and CH1 APPA output."""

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
TIMEOUT = 0.35
PAUSE = 0.035
OUT = Path(r"D:\AI\HomeAssistantDev\.scratch\n4dac02_e16_ch1_sweep.json")
SUPPLIES = (
    [round(12.0 - 0.5 * i, 2) for i in range(9)]
    + [round(7.8 - 0.2 * i, 2) for i in range(21)]
    + [round(3.6 - 0.2 * i, 2) for i in range(18)]
    + [0.0]
)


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


def read(port: serial.Serial, slave: int, address: int) -> tuple[int | None, str]:
    port.reset_input_buffer()
    port.write(frame(slave, 3, address, 1))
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


def write(port: serial.Serial, slave: int, address: int, value: int) -> str:
    port.reset_input_buffer()
    port.write(frame(slave, 6, address, value))
    port.flush()
    response = port.read(8)
    time.sleep(PAUSE)
    return response.hex(" ").upper() if response else "no answer"


def dmm_twice(dmm: object) -> list[dict[str, object]]:
    readings: list[dict[str, object]] = []
    for _ in range(2):
        r = dmm.read()  # type: ignore[attr-defined]
        readings.append({"value": r.value, "unit": r.unit, "range": r.range_name, "mode": r.mode.name, "overload": r.overload})
        time.sleep(0.2)
    return readings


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
            port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)
            try:
                print("initial CH1:", write(port, 1, 0x0000, 500))
                print("initial CH2:", write(port, 1, 0x0001, 1000))
                time.sleep(2.0)
                print("initial:", read(port, 1, 0x0000), read(port, 1, 0x0001), read(port, 1, 0x000E), read(port, 1, 0x000F), "APPA", dmm_twice(dmm))
                for supply in SUPPLIES:
                    psu.apply(1, supply, 0.1)
                    time.sleep(0.7)
                    measurement = psu.measure(1)
                    ch1 = read(port, 1, 0x0000)
                    ch2 = read(port, 1, 0x0001)
                    addr = read(port, 1, 0x000E)
                    speed = read(port, 1, 0x000F)
                    appa = dmm_twice(dmm)
                    entry = {
                        "supply_v": supply,
                        "psu": {"voltage": measurement.voltage, "current": measurement.current, "mode": psu.mode(1)},
                        "ch1": ch1,
                        "ch2": ch2,
                        "address": addr,
                        "speed": speed,
                        "appa": appa,
                    }
                    results.append(entry)
                    print(entry)
                psu.apply(1, 12.0, 0.1)
                time.sleep(2.0)
                print("after returning to 12 V:", read(port, 1, 0x0000), read(port, 1, 0x0001), read(port, 1, 0x000E), read(port, 1, 0x000F), "APPA", dmm_twice(dmm))
                print("restore CH2=500:", write(port, 1, 0x0001, 500))
                time.sleep(1.0)
                print("final CH2:", read(port, 1, 0x0001))
            finally:
                port.close()
                print("PSU end", psu.measure(1))
    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("saved", OUT)


if __name__ == "__main__":
    main()
