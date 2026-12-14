"""Does writing the relation register cancel commands or output states?"""

from __future__ import annotations

import sys
import time

import serial

PORT = "COM6"
IO = 1
RYR = 2
COMMAND = 0x0000
OUTPUT_MASK = 0x0070
INPUT_MASK = 0x00C0
RELATION = 0x00FA
OPEN = 0x0100
CLOSE_ALL = 0x0800
DELAY = 0x0600
RELAY_1 = 0x0000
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
    """Print the masks and the relation."""
    inputs = bus.read(IO, INPUT_MASK, 1)
    outputs = bus.read(IO, OUTPUT_MASK, 1)
    relation = bus.read(IO, RELATION, 1)
    print(f"  {title:34s} in=0x{inputs[0]:04X} out=0x{outputs[0]:04X} rel={relation[0]}")


def relay(bus: Bus, on: bool) -> None:
    """Switch relay 1 (IN1)."""
    bus.write(RYR, RELAY_1, RELAY_OPEN if on else RELAY_CLOSE)


def main() -> int:
    bus = Bus()
    try:
        relay(bus, False)
        bus.write(IO, COMMAND, CLOSE_ALL)
        bus.write(IO, RELATION, 0)
        bus.write(IO, COMMAND, OPEN)
        bus.write(IO, COMMAND + 1, OPEN)
        time.sleep(0.3)
        show(bus, "rel 0, O1+O2 open")
        for mode in (5, 2, 1, 3, 4, 0):
            bus.write(IO, RELATION, mode)
            time.sleep(0.3)
            show(bus, f"relation {mode} written")
        relay(bus, True)
        time.sleep(0.3)
        show(bus, "IN1 on")
        bus.write(IO, RELATION, 0)
        time.sleep(0.3)
        show(bus, "relation 0 written with IN1 on")
        relay(bus, False)
        time.sleep(0.3)
        show(bus, "IN1 off")

        print("\ndelay command across a relation write")
        bus.write(IO, COMMAND, CLOSE_ALL)
        bus.write(IO, RELATION, 0)
        bus.write(IO, COMMAND, DELAY | 2)
        time.sleep(0.3)
        show(bus, "delay 2s running")
        bus.write(IO, RELATION, 5)
        time.sleep(0.3)
        show(bus, "relation 5 written")
        time.sleep(2.0)
        show(bus, "after 2s total")

        bus.write(IO, RELATION, 0)
        bus.write(IO, COMMAND, CLOSE_ALL)
        relay(bus, False)
        time.sleep(0.3)
        show(bus, "restored")
    finally:
        bus.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
