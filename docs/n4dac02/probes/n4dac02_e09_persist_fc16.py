"""E09 persistence and E02 FC16 with safe same-value writes."""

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


def open_port(baud: int) -> serial.Serial:
    return serial.Serial(PORT, baud, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)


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


def write_multiple(port: serial.Serial, address: int, values: list[int]) -> str:
    body = bytearray((1, 0x10, address >> 8, address & 0xFF, 0, len(values), 2 * len(values)))
    for value in values:
        body.extend((value >> 8, value & 0xFF))
    crc = crc16(bytes(body))
    body.extend((crc & 0xFF, crc >> 8))
    port.reset_input_buffer()
    port.write(bytes(body))
    port.flush()
    response = port.read(8)
    time.sleep(PAUSE)
    return response.hex(" ").upper() if response else "no answer"


def power_cycle(psu: object) -> None:
    psu.output(1, False)  # type: ignore[attr-defined]
    time.sleep(0.4)
    psu.output(1, True)  # type: ignore[attr-defined]
    time.sleep(2.0)


def main() -> None:
    bench = load_bench_config()
    with open_instrument(bench, bench.default_for("psu")) as psu:
        with psu.outputs_disabled():
            psu.apply(1, 12.0, 0.1)
            psu.output(1, True)
            time.sleep(1.0)
            print("PSU", psu.measure(1))
            port = open_port(9600)
            try:
                print("coeff before:", read(port, 0x0007), read(port, 0x0008))
                print("write coeff1 1010:", write(port, 0x0007, 1010))
                print("write coeff2 990:", write(port, 0x0008, 990))
                time.sleep(0.5)
                print("coeff before cycle:", read(port, 0x0007), read(port, 0x0008))
            finally:
                port.close()
            power_cycle(psu)
            port = open_port(9600)
            try:
                print("coeff after cycle:", read(port, 0x0007), read(port, 0x0008))
                print("FC16 CH1+CH2 same values [500,500]:", write_multiple(port, 0x0000, [500, 500]))
                print("read back:", read(port, 0x0000), read(port, 0x0001))
                print("FC16 coeffs same values [1000,1000]:", write_multiple(port, 0x0007, [1000, 1000]))
                print("read back:", read(port, 0x0007), read(port, 0x0008))
                print("restore coeff:", write(port, 0x0007, 1000), write(port, 0x0008, 1000))
                time.sleep(1.0)
                print("final coeff:", read(port, 0x0007), read(port, 0x0008))
            finally:
                port.close()
            print("PSU end", psu.measure(1))


if __name__ == "__main__":
    main()
