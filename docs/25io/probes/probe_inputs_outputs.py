"""Read inputs with IN1 closed and measure O1 with the meter after it settles.

The APPA switches range on a step, and its first frame after the switch is
transitional: every reading is repeated after a pause, as references/appa-facts.md says.
"""

from __future__ import annotations

import sys
import time

import serial

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")

from drivers.appa100 import Appa100  # noqa: E402

PORT = "COM6"
SLAVE = 1
COMMAND = 0x0000
OUTPUT_MASK = 0x0070
INPUT_BITS = 0x00C0
INPUT_REGS = 0x0080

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


def frame(function: int, address: int, value: int) -> bytes:
    """A Modbus frame for function 03 or 06."""
    payload = bytes([SLAVE, function, address >> 8, address & 0xFF, value >> 8, value & 0xFF])
    crc = crc16(payload)
    return payload + bytes([crc & 0xFF, crc >> 8])


class Board:
    """The 25IO board on COM6."""

    def __init__(self) -> None:
        self.port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=0.4)

    def close(self) -> None:
        self.port.close()

    def read(self, address: int, count: int = 1) -> list[int]:
        """Read holding registers."""
        self.port.reset_input_buffer()
        self.port.write(frame(3, address, count))
        self.port.flush()
        header = self.port.read(3)
        if len(header) < 3:
            raise RuntimeError(f"no answer at 0x{address:04X}")
        body = self.port.read(header[2] + 2)
        time.sleep(0.02)
        data = body[: header[2]]
        return [int.from_bytes(data[i : i + 2], "big") for i in range(0, len(data), 2)]

    def write(self, address: int, value: int) -> None:
        """Write one register."""
        self.port.reset_input_buffer()
        self.port.write(frame(6, address, value))
        self.port.flush()
        reply = self.port.read(8)
        time.sleep(0.02)
        if len(reply) < 8 or reply[1] & 0x80:
            raise RuntimeError(f"write 0x{address:04X}=0x{value:04X} failed: {reply.hex(' ')}")


def frames(meter: Appa100, count: int, pause: float = 0.5) -> list[str]:
    """Several settled readings of the meter."""
    samples: list[str] = []
    for _ in range(count):
        sample = meter.read()
        if sample.overload:
            samples.append(f"{sample.mode.name} overload")
        else:
            samples.append(f"{sample.mode.name} {sample.value_si:.3f} V [{sample.range_name}]")
        time.sleep(pause)
    return samples


def main() -> int:
    board = Board()
    meter = Appa100("COM8", "APPA 109N")
    try:
        with meter:
            bits = board.read(INPUT_BITS, 2)
            regs = board.read(INPUT_REGS, 8)
            print(f"inputs: mask 0x{bits[0]:04X} 0x{bits[1]:04X}, regs {regs}")

            print("O1 off:", frames(meter, 3, 0.3))
            board.write(COMMAND, OPEN)
            print("mask:", [f"0x{value:04X}" for value in board.read(OUTPUT_MASK, 2)])
            time.sleep(1.0)
            print("O1 Open:", frames(meter, 4, 0.6))
            board.write(COMMAND, CLOSE)
            print("mask:", [f"0x{value:04X}" for value in board.read(OUTPUT_MASK, 2)])
            time.sleep(1.0)
            print("O1 Close:", frames(meter, 4, 0.6))
    finally:
        meter.close()
        board.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
