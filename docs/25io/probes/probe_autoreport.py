"""Listen to the bus with the input auto-report enabled and capture whatever arrives."""

from __future__ import annotations

import sys
import time

import serial

PORT = "COM6"
SLAVE = 1
AUTO_REPORT = 0x00F8


def crc16(data: bytes) -> int:
    """Modbus RTU CRC, low byte first on the wire."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def frame(function: int, address: int, value: int) -> bytes:
    """A frame for functions 03 and 06."""
    payload = bytes([SLAVE, function, address >> 8, address & 0xFF, value >> 8, value & 0xFF])
    crc = crc16(payload)
    return payload + bytes([crc & 0xFF, crc >> 8])


def exchange(port: serial.Serial, payload: bytes, length: int) -> bytes:
    """Send a frame and read the answer."""
    port.reset_input_buffer()
    port.write(payload)
    port.flush()
    answer = port.read(length)
    time.sleep(0.02)
    return answer


def main() -> int:
    with serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=0.2) as port:
        echo = exchange(port, frame(6, AUTO_REPORT, 1), 8)
        print("auto-report on:", "ok" if len(echo) == 8 and not echo[1] & 0x80 else echo.hex(" "))

        start = time.monotonic()
        received = b""
        while time.monotonic() - start < 8.0:
            chunk = port.read(port.in_waiting or 1)
            if chunk:
                received += chunk
                print(f"  {time.monotonic() - start:6.2f} s: {chunk.hex(' ')}")

        print(f"total {len(received)} bytes")
        echo = exchange(port, frame(6, AUTO_REPORT, 0), 8)
        print("auto-report off:", "ok" if len(echo) == 8 and not echo[1] & 0x80 else echo.hex(" "))
        check = exchange(port, frame(3, AUTO_REPORT, 1), 7)
        print("read back 0x00F8:", check.hex(" "))
    return 0


if __name__ == "__main__":
    sys.exit(main())
