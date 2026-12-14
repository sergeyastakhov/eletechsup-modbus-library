"""Capture the auto-report with both inputs closed: the value must be the mask 3."""

from __future__ import annotations

import sys
import time

import serial

PORT = "COM6"
IO = 1
RYR = 2
INPUT_MASK = 0x00C0
INPUT_REGS = 0x0080
AUTO_REPORT = 0x00F8
RELAY_OPEN = 0x0100
RELAY_CLOSE = 0x0200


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
        self.port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=0.3)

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


def capture(bus: Bus, seconds: float) -> list[str]:
    """Collect the auto-report frames."""
    frames: list[str] = []
    start = time.monotonic()
    buffer = b""
    while time.monotonic() - start < seconds:
        chunk = bus.port.read(bus.port.in_waiting or 1)
        if not chunk:
            continue
        buffer += chunk
        while len(buffer) >= 7:
            piece, buffer = buffer[:7], buffer[7:]
            frames.append(f"{piece.hex(' ')} value={int.from_bytes(piece[3:5], 'big')}")
    return frames


def main() -> int:
    bus = Bus()
    try:
        bus.write(RYR, 0x0000, RELAY_OPEN)
        bus.write(RYR, 0x0001, RELAY_OPEN)
        time.sleep(0.5)
        mask = bus.read(IO, INPUT_MASK, 2)
        regs = bus.read(IO, INPUT_REGS, 8)
        print(f"both relays on: mask=0x{mask[0]:04X} 0x{mask[1]:04X} regs={regs}")

        bus.write(IO, AUTO_REPORT, 1)
        for line in capture(bus, 3.5):
            print("  ", line)
        bus.write(IO, AUTO_REPORT, 0)
        time.sleep(0.2)

        bus.write(RYR, 0x0000, RELAY_CLOSE)
        bus.write(RYR, 0x0001, RELAY_CLOSE)
        time.sleep(0.4)
        mask = bus.read(IO, INPUT_MASK, 2)
        regs = bus.read(IO, INPUT_REGS, 8)
        print(f"relays off: mask=0x{mask[0]:04X} 0x{mask[1]:04X} regs={regs}")
        print("auto-report after off:", bus.read(IO, AUTO_REPORT, 1))
    finally:
        bus.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
