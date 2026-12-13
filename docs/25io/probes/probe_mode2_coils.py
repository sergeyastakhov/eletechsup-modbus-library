"""Check function 15 (write multiple coils) in the second command set."""

from __future__ import annotations

import sys
import time

import serial

PORT = "COM6"
SLAVE = 1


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


def read_coils(port: serial.Serial, address: int, count: int) -> list[int] | str:
    """Function 01."""
    payload = bytes([SLAVE, 1, address >> 8, address & 0xFF, count >> 8, count & 0xFF])
    crc = crc16(payload)
    answer = exchange(port, payload + bytes([crc & 0xFF, crc >> 8]), 3 + (count + 7) // 8 + 2)
    if len(answer) < 5:
        return "no answer"
    if answer[1] & 0x80:
        return f"exception {answer[2]}"
    return [answer[3 + index // 8] >> (index % 8) & 1 for index in range(count)]


def write_coils(port: serial.Serial, address: int, values: list[int]) -> str:
    """Function 15: set the given coils to the given levels."""
    count = len(values)
    packed = 0
    for index, value in enumerate(values):
        if value:
            packed |= 1 << index
    payload = bytes(
        [
            SLAVE,
            15,
            address >> 8,
            address & 0xFF,
            count >> 8,
            count & 0xFF,
            1,
            packed,
        ]
    )
    crc = crc16(payload)
    answer = exchange(port, payload + bytes([crc & 0xFF, crc >> 8]), 8)
    if len(answer) < 8:
        return "no answer"
    if answer[1] & 0x80:
        return f"exception {answer[2]}"
    return "ok"


def main() -> int:
    with serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=0.5) as port:
        print("mask before:", read_registers(port, 0x0080, 2))
        print("write coils 1,3,5:", write_coils(port, 0x0000, [1, 0, 1, 0, 1, 0, 0, 0]))
        time.sleep(0.3)
        print("mask after:", read_registers(port, 0x0080, 2))
        print("coils after:", read_coils(port, 0x0000, 8))
        print("write all off:", write_coils(port, 0x0000, [0] * 8))
        time.sleep(0.3)
        print("mask after off:", read_registers(port, 0x0080, 2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
