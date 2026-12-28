"""First contact with N4DAC02: power CH1 at 12 V and read the documented registers."""

from __future__ import annotations

import sys
import time

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")

import serial
from bench_config import load_bench_config
from lab_bench import open_instrument

PORT = "COM6"
BAUDRATE = 9600
TIMEOUT = 0.5
PAUSE = 0.02


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def frame(slave: int, function: int, address: int, count: int) -> bytes:
    body = bytes(
        [
            slave,
            function,
            (address >> 8) & 0xFF,
            address & 0xFF,
            (count >> 8) & 0xFF,
            count & 0xFF,
        ]
    )
    crc = crc16(body)
    return body + bytes((crc & 0xFF, crc >> 8))


def read(port: serial.Serial, slave: int, address: int, count: int = 1) -> tuple[bytes, list[int] | None]:
    request = frame(slave, 3, address, count)
    port.reset_input_buffer()
    port.write(request)
    port.flush()
    header = port.read(3)
    if len(header) < 3:
        time.sleep(PAUSE)
        return header, None
    if header[1] & 0x80:
        rest = port.read(2)
        time.sleep(PAUSE)
        return header + rest, None
    byte_count = header[2]
    body = port.read(byte_count + 2)
    time.sleep(PAUSE)
    if len(body) < byte_count + 2:
        return header + body, None
    data = body[:byte_count]
    return header + body, [int.from_bytes(data[i : i + 2], "big") for i in range(0, len(data), 2)]


def main() -> None:
    bench = load_bench_config()
    psu_name = bench.default_for("psu")
    with open_instrument(bench, psu_name) as psu:
        with psu.outputs_disabled():
            psu.apply(1, 12.0, 0.1)
            psu.output(1, True)
            time.sleep(0.5)
            print("PSU after power on:", psu.measure(1), "mode", psu.mode(1))
            port = serial.Serial(
                PORT, BAUDRATE, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT
            )
            try:
                for slave in (1, 0xFF):
                    print(f"--- slave 0x{slave:02X} ---")
                    for name, address, count in (
                        ("CH1", 0x0000, 1),
                        ("CH2", 0x0001, 1),
                        ("CH1+CH2", 0x0000, 2),
                        ("ratio CH1", 0x0007, 1),
                        ("ratio CH2", 0x0008, 1),
                        ("address", 0x000E, 1),
                        ("speed", 0x000F, 1),
                    ):
                        raw, registers = read(port, slave, address, count)
                        print(f"{name:10s} @0x{address:04X}[{count}] tx={frame(slave, 3, address, count).hex(' ').upper()} rx={raw.hex(' ').upper()} regs={registers}")
            finally:
                port.close()
            time.sleep(0.2)
            print("PSU before shutdown:", psu.measure(1))


if __name__ == "__main__":
    main()
