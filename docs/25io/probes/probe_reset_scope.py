"""Does a factory reset restore baud and parity that were changed but not applied?"""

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
BAUD = 0x00FE
PARITY = 0x00FF
RESET_REGISTER = 0x00FB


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


def exchange(payload: bytes, length: int, attempts: int = 4) -> bytes | None:
    """Send a frame with retries."""
    for _ in range(attempts):
        with serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=0.35) as port:
            time.sleep(0.08)
            port.reset_input_buffer()
            port.write(payload)
            port.flush()
            answer = port.read(length)
        time.sleep(0.08)
        if answer:
            return answer
    return None


def read(address: int) -> int | None:
    """Read one register."""
    answer = exchange(frame(IO, 3, address, 1), 7)
    if answer and len(answer) == 7 and not answer[1] & 0x80:
        return int.from_bytes(answer[3:5], "big")
    return None


def write(address: int, value: int) -> str:
    """Write one register."""
    answer = exchange(frame(IO, 6, address, value), 8)
    if answer is None:
        return "no answer"
    if answer[1] & 0x80:
        return f"exception {answer[2]}"
    return "ok"


def power_cycle() -> None:
    """Off 3 s, on and settle."""
    with Dp800(PSU, "DP832") as psu:
        psu.clear_protection(CHANNEL)
        psu.set_ocp(CHANNEL, 1.0)
        psu.output(CHANNEL, False)
        time.sleep(3.0)
        try:
            psu.output(CHANNEL, True)
        except Exception as exc:  # noqa: BLE001 - retried after clearing
            print("  power on failed:", exc)
            psu.clear_protection(CHANNEL)
            psu.output(CHANNEL, True)
        time.sleep(2.5)


def main() -> int:
    print("write baud 4:", write(BAUD, 4))
    print("write parity 1:", write(PARITY, 1))
    print("stored baud/parity:", read(BAUD), read(PARITY))
    print("reset via 0x00FB=0:", write(RESET_REGISTER, 0))
    time.sleep(1.0)
    print("after reset baud/parity:", read(BAUD), read(PARITY))
    power_cycle()
    print("after power cycle baud/parity:", read(BAUD), read(PARITY))
    return 0


if __name__ == "__main__":
    sys.exit(main())
