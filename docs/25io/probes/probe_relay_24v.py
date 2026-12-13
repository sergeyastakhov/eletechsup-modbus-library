"""Raise CH2 to 24 V and retest the relay against the 25IO input."""

from __future__ import annotations

import sys
import time

import serial

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")

from drivers.dp800 import Dp800  # noqa: E402

PSU = "TCPIP0::192.168.1.90::5555::SOCKET"
CHANNEL = 2
PORT = "COM6"
IO = 1
RYR = 2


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


def main() -> int:
    with Dp800(PSU, "DP832") as psu:
        psu.clear_protection(CHANNEL)
        psu.set_ocp(CHANNEL, 1.0)
        psu.set_ovp(CHANNEL, 26.0)
        psu.set_voltage(CHANNEL, 24.0)
        time.sleep(1.0)
        reading = psu.measure(CHANNEL)
        print(f"CH2 now: {reading.voltage:.3f} V {reading.current * 1000:.1f} mA")

    bus = Bus()
    try:
        print("25IO product:", bus.read(IO, 0x00F7, 1))
        print("25IO inputs:", bus.read(IO, 0x00C0, 2))
        for name, command in (("close", 0x0200), ("open", 0x0100), ("close", 0x0200), ("open", 0x0100)):
            echo = bus.write(RYR, 0x0000, command)
            time.sleep(0.5)
            print(
                f"relay {name:5s} {echo:4s} relay mask {bus.read(RYR, 0x0080, 2)} "
                f"25IO inputs {bus.read(IO, 0x00C0, 2)}"
            )
    finally:
        bus.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
