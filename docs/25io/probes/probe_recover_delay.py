"""Recover the link after the response delay was raised: wait long, then reset 0x00FC.

Every request may be answered with the delay the module was just given, so the
timeout here is 15 s and the raw answer is printed.
"""

from __future__ import annotations

import sys
import time

import serial

PORT = "COM6"


def crc16(data: bytes) -> int:
    """Modbus RTU CRC, low byte first on the wire."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def frame(slave: int, function: int, address: int, value: int) -> bytes:
    """A Modbus frame for function 03 or 06."""
    payload = bytes([slave, function, address >> 8, address & 0xFF, value >> 8, value & 0xFF])
    crc = crc16(payload)
    return payload + bytes([crc & 0xFF, crc >> 8])


def exchange(port: serial.Serial, payload: bytes, timeout: float) -> bytes:
    """Send a frame and collect whatever arrives within the timeout."""
    port.reset_input_buffer()
    port.write(payload)
    port.flush()
    deadline = time.monotonic() + timeout
    received = b""
    while time.monotonic() < deadline:
        chunk = port.read(port.in_waiting or 1)
        if chunk:
            received += chunk
            if len(received) >= 8:
                break
    return received


def main() -> int:
    with serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=0.5) as port:
        for slave in range(1, 6):
            answer = exchange(port, frame(slave, 3, 0x00F7, 1), 12.0)
            print(f"slave {slave}: {answer.hex(' ') if answer else 'nothing'} ({len(answer)} bytes)")
            if len(answer) >= 7 and answer[0] == slave:
                print(f"  product: {int.from_bytes(answer[3:5], 'big')}")
                reset = exchange(port, frame(slave, 6, 0x00FC, 0), 12.0)
                print(f"  reset 0x00FC=0 echo: {reset.hex(' ') if reset else 'nothing'}")
                check = exchange(port, frame(slave, 3, 0x00FC, 1), 12.0)
                print(f"  read 0x00FC: {check.hex(' ') if check else 'nothing'}")
                break
    return 0


if __name__ == "__main__":
    sys.exit(main())
