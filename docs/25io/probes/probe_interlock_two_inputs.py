"""Interlocking modes 2 and 4 with two independently switched inputs."""

from __future__ import annotations

import sys
import time

import serial

PORT = "COM6"
IO = 1
RYR = 2
RELATION = 0x00FA
INPUT_MASK = 0x00C0
OUTPUT_MASK = 0x0070
COMMAND = 0x0000
OPEN = 0x0100
CLOSE_ALL = 0x0800
RELAY_1 = 0x0000
RELAY_2 = 0x0001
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


def show(bus: Bus, title: str) -> None:
    """Inputs, outputs and the command registers 1..3."""
    inputs = bus.read(IO, INPUT_MASK, 1)
    outputs = bus.read(IO, OUTPUT_MASK, 1)
    commands = bus.read(IO, COMMAND, 3)
    print(f"  {title:24s} in=0x{inputs[0]:04X} out=0x{outputs[0]:04X} cmd={commands}")


def relays(bus: Bus, first: bool, second: bool) -> None:
    """Switch both relays to the requested states."""
    bus.write(RYR, RELAY_1, RELAY_OPEN if first else RELAY_CLOSE)
    bus.write(RYR, RELAY_2, RELAY_OPEN if second else RELAY_CLOSE)


def main() -> int:
    bus = Bus()
    try:
        for mode in (2, 4):
            print(f"\nrelation {mode}")
            relays(bus, False, False)
            bus.write(IO, RELATION, mode)
            bus.write(IO, COMMAND, CLOSE_ALL)
            bus.write(IO, COMMAND + 1, OPEN)
            bus.write(IO, COMMAND + 2, OPEN)
            time.sleep(0.4)
            show(bus, "O2+O3 on, inputs off")
            relays(bus, True, False)
            time.sleep(0.5)
            show(bus, "IN1 on")
            relays(bus, False, False)
            time.sleep(0.3)

            bus.write(IO, COMMAND, CLOSE_ALL)
            bus.write(IO, COMMAND, OPEN)
            bus.write(IO, COMMAND + 2, OPEN)
            time.sleep(0.4)
            show(bus, "O1+O3 on, inputs off")
            relays(bus, False, True)
            time.sleep(0.5)
            show(bus, "IN2 on")
            relays(bus, False, False)
            time.sleep(0.3)

        bus.write(IO, RELATION, 0)
        bus.write(IO, COMMAND, CLOSE_ALL)
        relays(bus, False, False)
        time.sleep(0.3)
        print("\nrestored")
        show(bus, "final")
    finally:
        bus.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
