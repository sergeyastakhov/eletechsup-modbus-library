"""E10: test address 0 and recover to address 1 if it is accepted."""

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


def main() -> None:
    bench = load_bench_config()
    with open_instrument(bench, bench.default_for("psu")) as psu:
        with psu.outputs_disabled():
            psu.apply(1, 12.0, 0.1)
            psu.output(1, True)
            time.sleep(1.0)
            print("PSU", psu.measure(1))
            port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)
            try:
                print("before broadcast:", read(port, 0xFF, 0x000E), "at 1:", read(port, 1, 0x000E))
                print("write address 0 at slave 1:", write(port, 1, 0x000E, 0))
                time.sleep(0.25)
                print("after broadcast:", read(port, 0xFF, 0x000E))
                print("read at slave 1:", read(port, 1, 0x000E))
                print("read at slave 0:", read(port, 0, 0x000E))
                # A broadcast write may be executed without a response: try restoring 1 both ways.
                print("restore 1 at slave 1:", write(port, 1, 0x000E, 1))
                print("restore 1 at slave 0 (broadcast write):", write(port, 0, 0x000E, 1))
                time.sleep(0.3)
                print("after restore broadcast:", read(port, 0xFF, 0x000E))
                # If the address became 0, code 5 via a broadcast write may reset it after the cycle.
                print("reset code 5 at slave 0 (broadcast write):", write(port, 0, 0x000F, 5))
                power_cycle(psu)
                print("after reset cycle broadcast:", read(port, 0xFF, 0x000E))
                print("read at slave 1:", read(port, 1, 0x000E))
            finally:
                port.close()
            print("PSU end", psu.measure(1))


if __name__ == "__main__":
    main()
