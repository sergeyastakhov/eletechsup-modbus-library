"""E10: confirm that every address 1..254 can be selected and restore 1."""

from __future__ import annotations

import sys
import time

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")

import serial
from bench_config import load_bench_config
from lab_bench import open_instrument

PORT = "COM6"
TIMEOUT = 0.35
PAUSE = 0.03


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


def main() -> None:
    bench = load_bench_config()
    with open_instrument(bench, bench.default_for("psu")) as psu:
        with psu.outputs_disabled():
            psu.apply(1, 12.0, 0.1)
            psu.output(1, True)
            time.sleep(1.0)
            port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)
            try:
                current = 1
                failed: list[int] = []
                for target in range(1, 255):
                    if target != current:
                        response = write(port, current, 0x000E, target)
                        if response == "no answer":
                            failed.append(target)
                            print("no response writing", target)
                            continue
                    seen, state = read(port, 0xFF, 0x000E)
                    if seen == target:
                        current = target
                    else:
                        failed.append(target)
                        print("mismatch", target, seen, state)
                print("selected all; failed:", failed, "current:", current)
                print("restore address 1 at", current, ":", write(port, current, 0x000E, 1))
                time.sleep(0.3)
                print("broadcast final:", read(port, 0xFF, 0x000E))
            finally:
                port.close()
            print("PSU end", psu.measure(1))


if __name__ == "__main__":
    main()
