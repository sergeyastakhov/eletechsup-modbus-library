"""E13: CH2 at 10 V into DL3031A CC levels 5..25 mA; APPA on O2."""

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
OUT = Path(r"D:\AI\HomeAssistantDev\.scratch\n4dac02_e13_ch2_load.json")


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


def write(port: serial.Serial, slave: int, address: int, value: int) -> str:
    port.reset_input_buffer()
    port.write(frame(slave, 6, address, value))
    port.flush()
    response = port.read(8)
    time.sleep(PAUSE)
    return response.hex(" ").upper() if response else "no answer"


def read(port: serial.Serial, slave: int, address: int) -> tuple[int | None, str]:
    port.reset_input_buffer()
    port.write(frame(slave, 3, address, 1))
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


def dmm_value(dmm: object):
    r = dmm.read()  # type: ignore[attr-defined]
    return r.value, r.range_name, r.mode.name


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
            port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)
            try:
                print("set CH2=1000:", write(port, 1, 0x0001, 1000))
                time.sleep(2.0)
                print("read CH2:", read(port, 1, 0x0001))
            finally:
                port.close()
            print("no load PSU:", psu.measure(1), "APPA:", dmm_value(dmm))
            load.set_mode("CC")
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
            port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)
            try:
                print("restore CH2=500:", write(port, 1, 0x0001, 500))
                time.sleep(2.0)
                print("restored CH2:", read(port, 1, 0x0001), "APPA:", dmm_value(dmm))
            finally:
                port.close()
            print("final PSU:", psu.measure(1))
    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("saved", OUT)


if __name__ == "__main__":
    main()
