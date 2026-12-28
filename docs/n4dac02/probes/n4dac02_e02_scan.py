"""Scan the N4DAC02 holding-register map and a few unauthorised function codes."""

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
PAUSE = 0.02
OUT = Path(r"D:\AI\HomeAssistantDev\.scratch\n4dac02_e02_scan.json")


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def request(slave: int, function: int, payload: bytes) -> bytes:
    body = bytes((slave, function)) + payload
    crc = crc16(body)
    return body + bytes((crc & 0xFF, crc >> 8))


def read_holding(port: serial.Serial, address: int, count: int = 1) -> tuple[str, object]:
    port.reset_input_buffer()
    port.write(request(1, 3, bytes(((address >> 8) & 0xFF, address & 0xFF, (count >> 8) & 0xFF, count & 0xFF))))
    port.flush()
    header = port.read(3)
    if len(header) < 3:
        return "no answer", header.hex(" ")
    if header[1] & 0x80:
        rest = port.read(2)
        return "exception", header[2]
    byte_count = header[2]
    body = port.read(byte_count + 2)
    if len(body) < byte_count + 2:
        return "short", (header + body).hex(" ")
    data = body[:byte_count]
    return "ok", [int.from_bytes(data[i : i + 2], "big") for i in range(0, len(data), 2)]


def raw_request(port: serial.Serial, slave: int, function: int, payload: bytes) -> str:
    port.reset_input_buffer()
    port.write(request(slave, function, payload))
    port.flush()
    header = port.read(3)
    if len(header) < 3:
        return f"no answer ({len(header)} bytes)"
    if header[1] & 0x80:
        return f"exception {header[2]}"
    byte_count = header[2]
    body = port.read(byte_count + 2)
    return f"ok header={header.hex(' ').upper()} bytes={len(body)} body={body.hex(' ').upper()}"


def main() -> None:
    bench = load_bench_config()
    results: dict[str, object] = {}
    with open_instrument(bench, bench.default_for("psu")) as psu:
        with psu.outputs_disabled():
            psu.apply(1, 12.0, 0.1)
            psu.output(1, True)
            time.sleep(0.5)
            print("PSU:", psu.measure(1), "mode", psu.mode(1))
            port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)
            try:
                ok: dict[str, list[int]] = {}
                exceptions: dict[str, int] = {}
                no_answer: list[str] = []
                for address in range(0x0000, 0x0100):
                    kind, value = read_holding(port, address)
                    time.sleep(PAUSE)
                    if kind == "ok":
                        ok[f"0x{address:04X}"] = value  # type: ignore[assignment]
                    elif kind == "exception":
                        exceptions[f"0x{address:04X}"] = int(value)  # type: ignore[arg-type]
                    else:
                        no_answer.append(f"0x{address:04X}: {kind} {value}")
                results["ok"] = ok
                results["exceptions"] = exceptions
                results["no_answer"] = no_answer
                print("responding:", ok)
                print("exceptions:", exceptions)
                print("no_answer:", no_answer[:20], "count", len(no_answer))
                print("FC03 count2:", read_holding(port, 0x0000, 2))
                print("FC04 @0000:", raw_request(port, 1, 4, bytes((0, 0, 0, 1))))
                print("FC01 @0000:", raw_request(port, 1, 1, bytes((0, 0, 0, 1))))
                print("FC02 @0000:", raw_request(port, 1, 2, bytes((0, 0, 0, 1))))
                print("FC05 @0000=0:", raw_request(port, 1, 5, bytes((0, 0, 0, 0))))
                time.sleep(0.1)
                print("CH1 after FC05:", read_holding(port, 0x0000))
            finally:
                port.close()
            print("PSU end:", psu.measure(1))
    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("saved", OUT)


if __name__ == "__main__":
    main()
