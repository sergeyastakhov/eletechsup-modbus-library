"""E11: test N4DAC02 speed codes 4, 2, 0, 1 and restore 3 (9600)."""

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
BAUD_BY_CODE = {0: 1200, 1: 2400, 2: 4800, 3: 9600, 4: 19200, 5: 9600}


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


def power_cycle(psu: object) -> None:
    psu.output(1, False)  # type: ignore[attr-defined]
    time.sleep(0.4)
    psu.output(1, True)  # type: ignore[attr-defined]
    time.sleep(2.0)


def try_read(baud: int) -> tuple[int | None, str]:
    port = open_port(baud)
    try:
        result = read(port, 0x000F)
        return result
    finally:
        port.close()


def write_at(baud: int, value: int) -> str:
    port = open_port(baud)
    try:
        return write(port, 0x000F, value)
    finally:
        port.close()


def main() -> None:
    bench = load_bench_config()
    with open_instrument(bench, bench.default_for("psu")) as psu:
        with psu.outputs_disabled():
            psu.apply(1, 12.0, 0.1)
            psu.output(1, True)
            time.sleep(1.0)
            print("PSU", psu.measure(1))
            current_baud = 9600
            try:
                port = open_port(current_baud)
                print("initial speed:", read(port, 0x000F), "address:", read(port, 0x000E))
                port.close()
                for code in (4, 2, 0, 1):
                    new_baud = BAUD_BY_CODE[code]
                    print(f"--- write speed code {code} ({new_baud} baud) at {current_baud}")
                    print("write:", write_at(current_baud, code))
                    port = open_port(current_baud)
                    print("speed before cycle:", read(port, 0x000F))
                    port.close()
                    power_cycle(psu)
                    print("read old speed after cycle:", try_read(current_baud))
                    print("read new speed after cycle:", try_read(new_baud))
                    current_baud = new_baud
                print("--- restore speed code 3 (9600)")
                print("write:", write_at(current_baud, 3))
                power_cycle(psu)
                print("read 9600 after cycle:", try_read(9600))
                print("read old speed after cycle:", try_read(current_baud))
                current_baud = 9600
                port = open_port(current_baud)
                print("final speed:", read(port, 0x000F), "address:", read(port, 0x000E))
                port.close()
            finally:
                print("PSU end", psu.measure(1))


if __name__ == "__main__":
    main()
