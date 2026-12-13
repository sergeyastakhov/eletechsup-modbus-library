"""Clean relation test for modes 2, 3 and 4."""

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
CLOSE_ALL = 0x0800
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


def state(bus: Bus) -> str:
    """Inputs and outputs of the 25IO."""
    inputs = bus.read(IO, INPUT_MASK, 1)
    outputs = bus.read(IO, OUTPUT_MASK, 1)
    return f"in={inputs[0]:04b} out={outputs[0]:04b}"


def main() -> int:
    bus = Bus()
    try:
        for mode in (2, 3, 4):
            bus.write(RYR, 0x0000, RELAY_CLOSE)
            bus.write(IO, RELATION, mode)
            bus.write(IO, COMMAND, CLOSE_ALL)
            time.sleep(0.4)
            start = state(bus)
            bus.write(RYR, 0x0000, RELAY_OPEN)
            time.sleep(0.4)
            opened = state(bus)
            bus.write(RYR, 0x0000, RELAY_CLOSE)
            time.sleep(0.4)
            closed = state(bus)
            bus.write(RYR, 0x0000, RELAY_OPEN)
            time.sleep(0.4)
            opened_again = state(bus)
            time.sleep(0.6)
            settled = state(bus)
            print(
                f"relation {mode}: start[{start}] open[{opened}] close[{closed}] "
                f"open[{opened_again}] settled[{settled}]"
            )
        bus.write(IO, RELATION, 0)
        bus.write(IO, COMMAND, CLOSE_ALL)
        bus.write(RYR, 0x0000, RELAY_CLOSE)
        print("restored:", state(bus), "relation:", bus.read(IO, RELATION, 1))
    finally:
        bus.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
