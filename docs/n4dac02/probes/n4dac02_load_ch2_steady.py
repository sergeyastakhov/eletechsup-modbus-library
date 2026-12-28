"""Follow CH2 under a steady 20 mA electronic load for several seconds."""

from __future__ import annotations

import sys
import time

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")

import serial
from bench_config import load_bench_config
from lab_bench import open_instrument

PORT = "COM6"
TIMEOUT = 0.4
PAUSE = 0.035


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


def main() -> None:
    bench = load_bench_config()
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
                print("set CH2=1000:", write(port, 0x0001, 1000))
                time.sleep(2.0)
            finally:
                port.close()
            print("no load APPA:", dmm.read().value, "PSU:", psu.measure(1))
            load.set_mode("CC")
            load.set_level(0.02, "CC")
            load.input(True)
            for i in range(8):
                time.sleep(0.75)
                r = dmm.read()
                lr = load.measure()
                pr = psu.measure(1)
                print(i, "APPA", r.value, r.range_name, "load", lr, "PSU", pr, "input", load.input_state(), "mode", load.mode())
            load.input(False)
            time.sleep(1.0)
            port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)
            try:
                print("restore CH2=500:", write(port, 0x0001, 500))
            finally:
                port.close()
            print("done; PSU", psu.measure(1))


if __name__ == "__main__":
    main()
