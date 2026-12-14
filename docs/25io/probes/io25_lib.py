"""Shared helpers for the 25IO line-settings tests, with retries against a flaky link."""

from __future__ import annotations

import time

import serial

PORT = "COM6"
SLAVE = 1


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


class Port:
    """One open serial port; closes after each exchange."""

    def __init__(self, baudrate: int = 9600, parity: str = "N", stopbits: int = 1) -> None:
        self.baudrate = baudrate
        self.parity = parity
        self.stopbits = stopbits

    def _open(self) -> serial.Serial:
        port = serial.Serial(
            PORT,
            self.baudrate,
            bytesize=8,
            parity=self.parity,
            stopbits=self.stopbits,
            timeout=0.35,
        )
        time.sleep(0.08)
        return port

    def read_registers(self, address: int, count: int = 1, attempts: int = 4) -> list[int] | None:
        """Function 03 with retries."""
        for _ in range(attempts):
            port = self._open()
            try:
                port.reset_input_buffer()
                port.write(frame(3, address, count))
                port.flush()
                header = port.read(3)
                if len(header) >= 3 and not header[1] & 0x80:
                    body = port.read(header[2] + 2)
                    if len(body) >= header[2] + 2:
                        data = body[: header[2]]
                        return [
                            int.from_bytes(data[i : i + 2], "big")
                            for i in range(0, len(data), 2)
                        ]
            finally:
                port.close()
                time.sleep(0.08)
        return None

    def write_register(self, address: int, value: int, attempts: int = 5) -> bool:
        """Function 06 with retries."""
        for _ in range(attempts):
            port = self._open()
            try:
                port.reset_input_buffer()
                port.write(frame(6, address, value))
                port.flush()
                echo = port.read(8)
                if len(echo) == 8 and not echo[1] & 0x80:
                    time.sleep(0.05)
                    return True
            finally:
                port.close()
                time.sleep(0.08)
        return False

    def close(self) -> None:
        """Nothing to close: the port is opened per exchange."""

    def probe_product(self) -> bool:
        """Whether the module answers a product read."""
        return bool(self.read_registers(0x00F7, 1, attempts=3))


def probe_parity(baudrate: int = 9600) -> list[str]:
    """Parities and stop-bit counts that answer the product read."""
    hits: list[str] = []
    for parity in ("N", "E", "O"):
        for stopbits in (1, 2):
            port = Port(baudrate, parity, stopbits)
            if port.probe_product():
                hits.append(f"{parity}{stopbits}")
    return hits
