"""First contact with the 25IO module: scan the bus and read it, no writes.

Only function 03 (read holding registers) is used. Frames are separated by a pause
longer than 3.5 characters at 9600 baud, as conventions/protocol-probing requires.
"""

from __future__ import annotations

import sys
import time
from dataclasses import dataclass

import serial

PORT = "COM6"
BAUDRATE = 9600
TIMEOUT = 0.4
PAUSE = 0.02

PRODUCT_ID = 0x00F7


def crc16(data: bytes) -> int:
    """Modbus RTU CRC, low byte first on the wire."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x0001:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc


def build(slave: int, function: int, address: int, count: int) -> bytes:
    """A read request frame."""
    payload = bytes(
        [slave, function, (address >> 8) & 0xFF, address & 0xFF, (count >> 8) & 0xFF, count & 0xFF]
    )
    crc = crc16(payload)
    return payload + bytes([crc & 0xFF, (crc >> 8) & 0xFF])


@dataclass
class Answer:
    """What came back: registers, an exception, or nothing."""

    registers: list[int] | None = None
    exception: int | None = None
    error: str | None = None


class Bus:
    """A serial link that speaks just enough Modbus RTU to read registers."""

    def __init__(self, port: str) -> None:
        self.port = serial.Serial(port, BAUDRATE, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)

    def close(self) -> None:
        self.port.close()

    def read(self, slave: int, address: int, count: int = 1, attempts: int = 2) -> Answer:
        frame = build(slave, 3, address, count)
        for _ in range(attempts):
            self.port.reset_input_buffer()
            self.port.write(frame)
            self.port.flush()
            header = self.port.read(3)
            if len(header) < 3:
                time.sleep(PAUSE)
                continue
            if header[1] & 0x80:
                rest = self.port.read(2)
                time.sleep(PAUSE)
                return Answer(exception=header[2], error="exception")
            byte_count = header[2]
            body = self.port.read(byte_count + 2)
            time.sleep(PAUSE)
            if len(body) < byte_count + 2:
                continue
            data = body[:byte_count]
            return Answer(registers=[int.from_bytes(data[i : i + 2], "big") for i in range(0, len(data), 2)])
        return Answer(error="no answer")


def main() -> int:
    bus = Bus(PORT)
    try:
        print(f"port {PORT}, 9600 8N1, scan 1..63 for 0x{PRODUCT_ID:04X}")
        found: list[tuple[int, int]] = []
        for slave in range(1, 64):
            answer = bus.read(slave, PRODUCT_ID, 1, attempts=1)
            if answer.registers:
                found.append((slave, answer.registers[0]))
                print(f"  slave {slave:2d}: product {answer.registers[0]}")
        if not found:
            print("no answer on any address")
            return 2

        for slave, product in found:
            print(f"\n=== slave {slave}, product {product} ===")
            for name, address, count in (
                ("address 0x00FD", 0x00FD, 1),
                ("baudrate 0x00FE", 0x00FE, 1),
                ("parity 0x00FF", 0x00FF, 1),
                ("auto-report 0x00F8", 0x00F8, 1),
                ("relation 0x00FA", 0x00FA, 1),
                ("delay 0x00FC", 0x00FC, 1),
                ("input mask 0x00C0", 0x00C0, 2),
                ("input regs 0x0080", 0x0080, 8),
                ("output mask 0x0070", 0x0070, 2),
                ("command 0x0000", 0x0000, 1),
                ("output mask mode2 0x0080", 0x0080, 2),
                ("input mask mode2 0x0090", 0x0090, 2),
            ):
                answer = bus.read(slave, address, count)
                if answer.registers is not None:
                    values = " ".join(str(value) for value in answer.registers)
                    print(f"  {name:24s} = {values}")
                elif answer.exception is not None:
                    print(f"  {name:24s} -> exception {answer.exception}")
                else:
                    print(f"  {name:24s} -> {answer.error}")
    finally:
        bus.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
