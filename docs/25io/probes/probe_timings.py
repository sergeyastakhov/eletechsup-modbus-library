"""Measure the mode-1 timings, the relation register and the delay register limits."""

from __future__ import annotations

import sys
import time

import serial

PORT = "COM6"
SLAVE = 1
COMMAND = 0x0000
OUTPUT_MASK = 0x0070
RELATION = 0x00FA
RESPONSE_DELAY = 0x00FC

OPEN = 0x0100
CLOSE = 0x0200
MOMENTARY = 0x0500
DELAY = 0x0600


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

    def write(self, address: int, value: int) -> str:
        """Write one register and report the echo."""
        self.port.reset_input_buffer()
        self.port.write(frame(6, address, value))
        self.port.flush()
        reply = self.port.read(8)
        time.sleep(0.02)
        if len(reply) < 8:
            return "no echo"
        if reply[1] & 0x80:
            return f"exception {reply[2]}"
        return "ok"

    def state(self) -> int:
        """The output state mask."""
        return self.read(OUTPUT_MASK, 1)[0]


def wait_clear(board: Board, limit: float) -> float | None:
    """Seconds until the first bit clears, or nothing when it stays."""
    start = time.monotonic()
    while time.monotonic() - start < limit:
        if board.state() & 0x0001 == 0:
            return time.monotonic() - start
        time.sleep(0.05)
    return None


def main() -> int:
    board = Board()
    try:
        board.write(COMMAND, CLOSE)
        print("state:", f"0x{board.state():04X}")

        for attempt in range(3):
            board.write(COMMAND, MOMENTARY)
            elapsed = wait_clear(board, 3.0)
            print(f"momentary {attempt + 1}: bit cleared after {elapsed:.2f} s" if elapsed else "momentary: still on")
            time.sleep(0.5)

        for seconds in (2, 3):
            board.write(COMMAND, DELAY | seconds)
            start = time.monotonic()
            on = board.state() & 0x0001
            elapsed = wait_clear(board, seconds + 3)
            print(
                f"delay {seconds} s: bit immediately {'on' if on else 'off'}, "
                f"cleared after {elapsed:.2f} s" if elapsed else f"delay {seconds}: still on"
            )
            time.sleep(0.3)

        print("\nrelation register")
        for mode in (0, 1, 2, 3, 4, 5, 0):
            echo = board.write(RELATION, mode)
            time.sleep(0.3)
            stored = board.read(RELATION, 1)[0]
            mask = board.state()
            print(f"  relation={mode} write={echo} stored={stored} mask=0x{mask:04X}")

        print("\nresponse delay register 0x00FC")
        for value in (0, 1, 25, 26, 40, 255, 1000, 0):
            echo = board.write(RESPONSE_DELAY, value)
            time.sleep(0.1)
            stored = board.read(RESPONSE_DELAY, 1)[0]
            print(f"  write {value:4d} -> {echo:11s} stored {stored}")
    finally:
        board.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
