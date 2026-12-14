"""Verify that relay 1 drives IN1 and relay 2 drives IN2 independently."""

from __future__ import annotations

import sys
import time

import serial

PORT = "COM6"
IO = 1
RYR = 2
INPUT_MASK = 0x00C0
INPUT_REGS = 0x0080
RELAY_MASK = 0x0080
RELAY_1 = 0x0000
RELAY_2 = 0x0001
OPEN = 0x0100
CLOSE = 0x0200


def crc16(data: bytes) -> int:
    """Modbus RTU CRC, low byte first on the wire."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def frame(slave: int, function: int, address: int, value: int) -> bytes:
    """A frame for functions 03 and 06."""
    payload = bytes([slave, function, address >> 8, address & 0xFF, value >> 8, value & 0xFF])
    crc = crc16(payload)
    return payload + bytes([crc & 0xFF, crc >> 8])


class Bus:
    """The shared bus."""

    def __init__(self) -> None:
        self.port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=0.4)

    def close(self) -> None:
        self.port.close()

    def read(self, slave: int, address: int, count: int) -> list[int] | None:
        """Function 03."""
        self.port.reset_input_buffer()
        self.port.write(frame(slave, 3, address, count))
        self.port.flush()
        header = self.port.read(3)
        if len(header) < 3 or header[1] & 0x80:
            time.sleep(0.02)
            return None
        body = self.port.read(header[2] + 2)
        time.sleep(0.02)
        data = body[: header[2]]
        if len(data) < header[2]:
            return None
        return [int.from_bytes(data[i : i + 2], "big") for i in range(0, len(data), 2)]

    def write(self, slave: int, address: int, value: int) -> bool:
        """Function 06."""
        self.port.reset_input_buffer()
        self.port.write(frame(slave, 6, address, value))
        self.port.flush()
        answer = self.port.read(8)
        time.sleep(0.02)
        return len(answer) == 8 and not answer[1] & 0x80


def state(bus: Bus) -> str:
    """Inputs, command registers and relay mask."""
    inputs = bus.read(IO, INPUT_MASK, 2)
    regs = bus.read(IO, INPUT_REGS, 2)
    relay = bus.read(RYR, RELAY_MASK, 1)
    return f"in=0x{inputs[0]:04X} regs={regs} relay=0x{relay[0]:02X}"


def main() -> int:
    bus = Bus()
    try:
        print("product:", bus.read(IO, 0x00F7, 1))
        print("start:", state(bus))
        for name, register, command in (
            ("relay1 on", RELAY_1, OPEN),
            ("relay1 off", RELAY_1, CLOSE),
            ("relay2 on", RELAY_2, OPEN),
            ("relay2 off", RELAY_2, CLOSE),
            ("both on", RELAY_1, OPEN),
        ):
            bus.write(RYR, register, command)
            if name == "both on":
                bus.write(RYR, RELAY_2, OPEN)
            time.sleep(0.4)
            print(f"{name:11s} -> {state(bus)}")
        bus.write(RYR, RELAY_1, CLOSE)
        bus.write(RYR, RELAY_2, CLOSE)
        time.sleep(0.4)
        print("all off   ->", state(bus))
    finally:
        bus.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
