"""Probe the module after the power cycle with M0 shorted (command set 2)."""

from __future__ import annotations

import sys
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


def request(function: int, address: int, value: int) -> bytes:
    """A frame for functions 01, 02, 03, 05 and 06."""
    payload = bytes([SLAVE, function, address >> 8, address & 0xFF, value >> 8, value & 0xFF])
    crc = crc16(payload)
    return payload + bytes([crc & 0xFF, crc >> 8])


class Link:
    """The board on COM6."""

    def __init__(self) -> None:
        self.port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=0.5)

    def close(self) -> None:
        self.port.close()

    def _exchange(self, frame: bytes, length: int) -> bytes:
        self.port.reset_input_buffer()
        self.port.write(frame)
        self.port.flush()
        answer = self.port.read(length)
        time.sleep(0.02)
        return answer

    def read_registers(self, address: int, count: int) -> list[int] | str:
        """Function 03."""
        answer = self._exchange(request(3, address, count), 3 + count * 2 + 2)
        if len(answer) < 5:
            return "no answer"
        if answer[1] & 0x80:
            return f"exception {answer[2]}"
        data = answer[3 : 3 + answer[2]]
        return [int.from_bytes(data[i : i + 2], "big") for i in range(0, len(data), 2)]

    def read_bits(self, function: int, address: int, count: int) -> list[int] | str:
        """Functions 01 and 02."""
        answer = self._exchange(request(function, address, count), 3 + (count + 7) // 8 + 2)
        if len(answer) < 5:
            return "no answer"
        if answer[1] & 0x80:
            return f"exception {answer[2]}"
        return [answer[3 + index // 8] >> (index % 8) & 1 for index in range(count)]

    def write_register(self, address: int, value: int) -> str:
        """Function 06."""
        answer = self._exchange(request(6, address, value), 8)
        if len(answer) < 8:
            return "no answer"
        if answer[1] & 0x80:
            return f"exception {answer[2]}"
        return "ok"

    def write_coil(self, address: int, on: bool) -> str:
        """Function 05."""
        answer = self._exchange(request(5, address, 0xFF00 if on else 0x0000), 8)
        if len(answer) < 8:
            return "no answer"
        if answer[1] & 0x80:
            return f"exception {answer[2]}"
        return "ok"


def main() -> int:
    link = Link()
    try:
        print("product 0x00F7:", link.read_registers(0x00F7, 1))
        print("address 0x00FD:", link.read_registers(0x00FD, 1))
        print("baudrate 0x00FE:", link.read_registers(0x00FE, 1))
        print("parity 0x00FF:", link.read_registers(0x00FF, 1))
        print("auto-report 0x00F8:", link.read_registers(0x00F8, 1))
        print("relation 0x00FA:", link.read_registers(0x00FA, 1))
        print("delay 0x00FC:", link.read_registers(0x00FC, 1))

        print("\nmode probes")
        print("  command register 0x0000 (FC03):", link.read_registers(0x0000, 1))
        print("  mask 0x0080 (outputs in mode 2):", link.read_registers(0x0080, 2))
        print("  mask 0x0090 (inputs in mode 2):", link.read_registers(0x0090, 2))
        print("  mode-1 output mask 0x0070:", link.read_registers(0x0070, 2))
        print("  mode-1 input bits 0x00C0:", link.read_registers(0x00C0, 2))

        print("\ncoils and discrete inputs")
        print("  FC01 coils 0x0000 x8:", link.read_bits(1, 0x0000, 8))
        print("  FC02 inputs 0x0000 x8:", link.read_bits(2, 0x0000, 8))
        print("  FC02 inputs 0x0080 x8:", link.read_bits(2, 0x0080, 8))

        print("\nwrite paths")
        print("  FC05 coil 0x0000 on:", link.write_coil(0x0000, True))
        time.sleep(0.2)
        print("  mask 0x0080 after:", link.read_registers(0x0080, 2))
        print("  FC01 coils after:", link.read_bits(1, 0x0000, 8))
        print("  FC05 coil 0x0000 off:", link.write_coil(0x0000, False))
        time.sleep(0.2)
        print("  mask 0x0080 after:", link.read_registers(0x0080, 2))
        print("  FC06 0x0000=0x0100 (mode-1 command):", link.write_register(0x0000, 0x0100))
        print("  FC03 0x0000 after:", link.read_registers(0x0000, 1))
    finally:
        link.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
