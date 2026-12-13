"""Identify the RYR relay at address 2 and find which command closes IN1 of the 25IO."""

from __future__ import annotations

import sys
import time

import serial

PORT = "COM6"
IO = 1
RYR = 2
INPUT_BITS = 0x00C0
RELAY_MASK = 0x0080
RELAY_COMMAND = 0x0000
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
    """The shared serial bus."""

    def __init__(self) -> None:
        self.port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=0.4)

    def close(self) -> None:
        self.port.close()

    def read(self, slave: int, address: int, count: int) -> list[int] | str:
        """Function 03."""
        self.port.reset_input_buffer()
        self.port.write(frame(slave, 3, address, count))
        self.port.flush()
        header = self.port.read(3)
        if len(header) < 3:
            time.sleep(0.02)
            return "no answer"
        if header[1] & 0x80:
            time.sleep(0.02)
            return f"exception {header[2]}"
        body = self.port.read(header[2] + 2)
        time.sleep(0.02)
        data = body[: header[2]]
        return [int.from_bytes(data[i : i + 2], "big") for i in range(0, len(data), 2)]

    def write(self, slave: int, address: int, value: int) -> str:
        """Function 06."""
        self.port.reset_input_buffer()
        self.port.write(frame(slave, 6, address, value))
        self.port.flush()
        answer = self.port.read(8)
        time.sleep(0.02)
        if len(answer) < 8:
            return "no answer"
        if answer[1] & 0x80:
            return f"exception {answer[2]}"
        return "ok"


def inputs(bus: Bus) -> str:
    """The 25IO input mask as bits."""
    values = bus.read(IO, INPUT_BITS, 2)
    if isinstance(values, str):
        return values
    return f"0x{values[0]:04X} ({values[0]:08b})"


def main() -> int:
    bus = Bus()
    try:
        print("25IO inputs now:", inputs(bus))
        print("RYR 0x0080 mask:", bus.read(RYR, RELAY_MASK, 2))
        print("RYR 0x0000:", bus.read(RYR, RELAY_COMMAND, 1))

        for name, command in (("open", OPEN), ("close", CLOSE), ("open again", OPEN), ("close again", CLOSE)):
            echo = bus.write(RYR, RELAY_COMMAND, command)
            time.sleep(0.3)
            print(
                f"RYR {name:11s} cmd=0x{command:04X}: write {echo:9s} "
                f"relay mask {bus.read(RYR, RELAY_MASK, 2)} 25IO inputs {inputs(bus)}"
            )
    finally:
        bus.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
