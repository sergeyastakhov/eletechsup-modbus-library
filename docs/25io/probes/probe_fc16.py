"""Check function 16 (write multiple registers) on the command registers in mode 1."""

from __future__ import annotations

import sys
import time

import serial

PORT = "COM6"
SLAVE = 1
COMMAND = 0x0000
OUTPUT_MASK = 0x0070


def crc16(data: bytes) -> int:
    """Modbus RTU CRC, low byte first on the wire."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def exchange(port: serial.Serial, payload: bytes, length: int) -> bytes:
    """Send a frame and read the answer."""
    port.reset_input_buffer()
    port.write(payload)
    port.flush()
    answer = port.read(length)
    time.sleep(0.02)
    return answer


def read_registers(port: serial.Serial, address: int, count: int) -> list[int] | str:
    """Function 03."""
    payload = bytes([SLAVE, 3, address >> 8, address & 0xFF, count >> 8, count & 0xFF])
    crc = crc16(payload)
    answer = exchange(port, payload + bytes([crc & 0xFF, crc >> 8]), 3 + count * 2 + 2)
    if len(answer) < 5:
        return "no answer"
    if answer[1] & 0x80:
        return f"exception {answer[2]}"
    data = answer[3 : 3 + answer[2]]
    return [int.from_bytes(data[i : i + 2], "big") for i in range(0, len(data), 2)]


def write_registers(port: serial.Serial, address: int, values: list[int]) -> str:
    """Function 16."""
    count = len(values)
    data = b"".join(value.to_bytes(2, "big") for value in values)
    payload = bytes(
        [
            SLAVE,
            16,
            address >> 8,
            address & 0xFF,
            count >> 8,
            count & 0xFF,
            len(data),
        ]
    ) + data
    crc = crc16(payload)
    answer = exchange(port, payload + bytes([crc & 0xFF, crc >> 8]), 8)
    if len(answer) < 8:
        return "no answer"
    if answer[1] & 0x80:
        return f"exception {answer[2]}"
    return "ok"


def main() -> int:
    with serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=0.5) as port:
        print("mask before:", read_registers(port, OUTPUT_MASK, 2))
        print("FC16 all eight channels open:", write_registers(port, COMMAND, [0x0100] * 8))
        time.sleep(0.3)
        print("mask after:", read_registers(port, OUTPUT_MASK, 2))
        print("FC16 all eight channels close:", write_registers(port, COMMAND, [0x0200] * 8))
        time.sleep(0.3)
        print("mask after close:", read_registers(port, OUTPUT_MASK, 2))
        print("FC16 mixed open/close:", write_registers(port, COMMAND, [0x0100, 0x0200, 0x0100]))
        time.sleep(0.3)
        print("mask after mixed:", read_registers(port, OUTPUT_MASK, 2))
        print("FC16 close all:", write_registers(port, COMMAND, [0x0200] * 8))
        time.sleep(0.3)
        print("mask final:", read_registers(port, OUTPUT_MASK, 2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
