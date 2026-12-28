"""E10 first step: does address 2 apply immediately, and can it return to 1?"""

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


def probe_addresses(port: serial.Serial) -> None:
    for slave in (1, 2, 0xFF):
        print(f"  read addr via 0x{slave:02X}:", read(port, slave, 0x000E))
        print(f"  read CH1 via 0x{slave:02X}:", read(port, slave, 0x0000))


def power_cycle(psu: object) -> None:
    with psu.outputs_disabled():  # type: ignore[attr-defined]
        psu.apply(1, 12.0, 0.1)  # type: ignore[attr-defined]
        psu.output(1, True)  # type: ignore[attr-defined]
        time.sleep(1.0)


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
                print("before:")
                probe_addresses(port)
                print("write address=2 at slave 1 ->", write(port, 1, 0x000E, 2))
                print("after write, without power cycle:")
                probe_addresses(port)
                print("write address=1 at slave 1 (if still reachable) ->", write(port, 1, 0x000E, 1))
                print("after restore attempt without cycle:")
                probe_addresses(port)
                print("power cycle now")
                psu.output(1, False)
                time.sleep(0.5)
                psu.output(1, True)
                time.sleep(2.0)
                print("after power cycle:")
                probe_addresses(port)
                print("write address=1 at slave 1 ->", write(port, 1, 0x000E, 1))
                print("write address=1 at slave 2 ->", write(port, 2, 0x000E, 1))
                print("after restore at whatever address:")
                probe_addresses(port)
            finally:
                port.close()
            print("PSU end", psu.measure(1))


if __name__ == "__main__":
    main()
