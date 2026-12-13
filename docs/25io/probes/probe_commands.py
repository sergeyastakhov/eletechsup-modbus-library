"""Exercise mode-1 output commands on the 25IOA08 and read the state back.

Only writes to the command registers of free outputs and to no settings register.
Each step prints the output mask 0x0070 and the command register 0x0000.
"""

from __future__ import annotations

import sys
import time

import serial

PORT = "COM6"
SLAVE = 1
PAUSE = 0.02
TIMEOUT = 0.4

COMMAND = 0x0000
OUTPUT_MASK = 0x0070

OPEN = 0x0100
CLOSE = 0x0200
TOGGLE = 0x0300
LATCH = 0x0400
MOMENTARY = 0x0500
DELAY = 0x0600
OPEN_ALL = 0x0700
CLOSE_ALL = 0x0800


def crc16(data: bytes) -> int:
    """Modbus RTU CRC, low byte first on the wire."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def frame(slave: int, function: int, address: int, value: int) -> bytes:
    """A write-single-register frame."""
    payload = bytes([slave, function, address >> 8, address & 0xFF, value >> 8, value & 0xFF])
    crc = crc16(payload)
    return payload + bytes([crc & 0xFF, crc >> 8])


def read_frame(slave: int, address: int, count: int) -> bytes:
    """A read-holding-registers frame."""
    payload = bytes([slave, 3, address >> 8, address & 0xFF, count >> 8, count & 0xFF])
    crc = crc16(payload)
    return payload + bytes([crc & 0xFF, crc >> 8])


class Link:
    """The serial link with the two operations the experiment needs."""

    def __init__(self, port: str) -> None:
        self.port = serial.Serial(port, 9600, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)

    def close(self) -> None:
        self.port.close()

    def write_register(self, address: int, value: int) -> str:
        """Write one register and report the echo or the exception."""
        self.port.reset_input_buffer()
        self.port.write(frame(SLAVE, 6, address, value))
        self.port.flush()
        reply = self.port.read(8)
        time.sleep(PAUSE)
        if len(reply) < 8:
            return "no echo"
        if reply[1] & 0x80:
            return f"exception {reply[2]}"
        return "ok"

    def read_registers(self, address: int, count: int) -> list[int] | None:
        """Read holding registers."""
        self.port.reset_input_buffer()
        self.port.write(read_frame(SLAVE, address, count))
        self.port.flush()
        header = self.port.read(3)
        if len(header) < 3:
            time.sleep(PAUSE)
            return None
        body = self.port.read(header[2] + 2)
        time.sleep(PAUSE)
        if len(body) < header[2] + 2:
            return None
        data = body[: header[2]]
        return [int.from_bytes(data[i : i + 2], "big") for i in range(0, len(data), 2)]


def mask(link: Link) -> str:
    """The output state mask as a bit string."""
    values = link.read_registers(OUTPUT_MASK, 2)
    if values is None:
        return "?"
    return f"0x{values[0]:04X} 0x{values[1]:04X}  bits={values[0]:016b}"


def step(link: Link, title: str, channel: int, command: int) -> None:
    """Send one command and show the state it leaves."""
    echo = link.write_register(COMMAND + channel - 1, command)
    time.sleep(0.15)
    reply = link.read_registers(COMMAND + channel - 1, 1)
    print(
        f"{title:28s} ch{channel} cmd=0x{command:04X} write={echo:12s} "
        f"cmd_read={reply[0] if reply else '?':>5} mask={mask(link)}"
    )


def main() -> int:
    link = Link(PORT)
    try:
        print("start:", mask(link))
        step(link, "Open ch1", 1, OPEN)
        step(link, "Close ch1", 1, CLOSE)
        step(link, "Open ch2", 2, OPEN)
        step(link, "Toggle ch1", 1, TOGGLE)
        step(link, "Toggle ch1 again", 1, TOGGLE)
        step(link, "Latch ch1 (pair 1-2)", 1, LATCH)
        step(link, "Latch ch2 (pair 1-2)", 2, LATCH)
        step(link, "Momentary ch1", 1, MOMENTARY)
        print("  after momentary, 0.1 s:", mask(link))
        time.sleep(1.0)
        print("  after momentary, 1.1 s:", mask(link))
        step(link, "Delay 1 s ch1", 1, DELAY | 1)
        print("  delay, right away:", mask(link))
        time.sleep(1.5)
        print("  delay, after 1.5 s:", mask(link))
        step(link, "Open all", 1, OPEN_ALL)
        step(link, "Close all", 1, CLOSE_ALL)
        print("end:", mask(link))
    finally:
        link.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
