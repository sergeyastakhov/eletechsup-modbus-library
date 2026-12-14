"""Test whether the bus address register 0x00FD is writable and when it applies."""

from __future__ import annotations

import sys
import time

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.scratch")
sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")

import serial  # noqa: E402

from drivers.dp800 import Dp800  # noqa: E402

PSU = "TCPIP0::192.168.1.90::5555::SOCKET"
CHANNEL = 2
PORT = "COM6"
ADDRESS = 0x00FD
PRODUCT = 0x00F7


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


def exchange(payload: bytes, length: int, attempts: int = 4) -> bytes | None:
    """Send a frame with retries and return the answer."""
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


def read_register(slave: int, address: int) -> int | None:
    """Read one register from the given slave."""
    answer = exchange(frame(slave, 3, address, 1), 7)
    if answer and len(answer) == 7 and not answer[1] & 0x80:
        return int.from_bytes(answer[3:5], "big")
    return None


def write_register(slave: int, address: int, value: int) -> bool:
    """Write one register to the given slave."""
    answer = exchange(frame(slave, 6, address, value), 8)
    return bool(answer and len(answer) == 8 and not answer[1] & 0x80)


def scan() -> list[tuple[int, int]]:
    """Every slave that answers the product read."""
    found: list[tuple[int, int]] = []
    for slave in range(1, 16):
        product = read_register(slave, PRODUCT)
        if product is not None:
            found.append((slave, product))
    return found


def main() -> int:
    print("scan before:", scan())
    print("address register at 1:", read_register(1, ADDRESS))

    print("write 5 to 0x00FD at slave 1:", write_register(1, ADDRESS, 5))
    time.sleep(0.3)
    print("  read 0x00FD at 1:", read_register(1, ADDRESS))
    print("  scan:", scan())

    power_cycle()
    print("  after power cycle scan:", scan())

    for slave, _product in scan():
        if slave != 1:
            print(f"restore address 1 at slave {slave}:", write_register(slave, ADDRESS, 1))
            time.sleep(0.3)
            break
    power_cycle()
    print("final scan:", scan())
    print("final address register:", read_register(1, ADDRESS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
