"""E03/E04 with long settling: CH1 setpoint, readback and APPA output."""

from __future__ import annotations

import sys
import time

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")

import serial
from bench_config import load_bench_config
from lab_bench import open_instrument

PORT = "COM6"
TIMEOUT = 0.4
CH1 = 0x0000
VALUES = (5, 10, 50, 100, 250, 500, 501, 540, 1000, 0, 1, 4, 500)
SETTLE = 2.0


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


def read_holding(port: serial.Serial, address: int) -> tuple[int | None, str]:
    port.reset_input_buffer()
    port.write(frame(1, 3, address, 1))
    port.flush()
    header = port.read(3)
    if len(header) < 3:
        return None, f"no header {header.hex(' ')}"
    if header[1] & 0x80:
        return None, f"exception {header[2]}"
    byte_count = header[2]
    body = port.read(byte_count + 2)
    if len(body) < byte_count + 2:
        return None, f"short {body.hex(' ')}"
    return int.from_bytes(body[:2], "big"), "ok"


def write_holding(port: serial.Serial, address: int, value: int) -> str:
    port.reset_input_buffer()
    port.write(frame(1, 6, address, value))
    port.flush()
    response = port.read(8)
    return response.hex(" ").upper() if response else "no answer"


def stable_dmm(dmm: object, expected: float) -> tuple[float | None, list[tuple[str, float, str]]]:
    readings: list[tuple[str, float, str]] = []
    previous: float | None = None
    deadline = time.monotonic() + 6.0
    while time.monotonic() < deadline:
        r = dmm.read()  # type: ignore[attr-defined]
        readings.append((r.mode.name, r.value, r.range_name))
        if previous is not None and abs(r.value - previous) <= max(0.003, abs(expected) * 0.002):
            return r.value, readings
        previous = r.value
        time.sleep(0.25)
    return previous, readings


def main() -> None:
    bench = load_bench_config()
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
                    tx = write_holding(port, CH1, raw)
                    time.sleep(SETTLE)
                    stored, status = read_holding(port, CH1)
                    actual, readings = stable_dmm(dmm, raw / 100)
                    print(
                        f"write {raw:4d} -> tx={tx} stored={stored} {status} "
                        f"APPA={actual} ({len(readings)} reads) {readings}"
                    )
                print("restore CH1=500:", write_holding(port, CH1, 500))
                time.sleep(SETTLE)
                print("restored read:", read_holding(port, CH1), "APPA:", dmm.read())
            finally:
                port.close()
            print("PSU end", psu.measure(1))


if __name__ == "__main__":
    main()
