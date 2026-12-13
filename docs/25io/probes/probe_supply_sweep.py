"""Full supply sweep with settled meter readings and the lower-bound search."""

from __future__ import annotations

import sys
import time

import serial

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")

from drivers.appa100 import Appa100  # noqa: E402
from drivers.dp800 import Dp800  # noqa: E402

PSU = "TCPIP0::192.168.1.90::5555::SOCKET"
CHANNEL = 2
PORT = "COM6"
SLAVE = 1
COMMAND = 0x0000
OUTPUT_MASK = 0x0070
PRODUCT = 0x00F7
OPEN = 0x0100
CLOSE_ALL = 0x0800
VOLTAGES = (5.0, 5.5, 6.0, 6.3, 6.5, 7.0, 8.0, 9.0, 10.0, 12.0, 15.0, 18.0, 21.0, 24.0, 25.0)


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


class Board:
    """The 25IO on COM6."""

    def __init__(self) -> None:
        self.port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=0.5)

    def close(self) -> None:
        self.port.close()

    def read(self, address: int, count: int) -> list[int] | None:
        """Function 03."""
        self.port.reset_input_buffer()
        self.port.write(frame(3, address, count))
        self.port.flush()
        header = self.port.read(3)
        if len(header) < 3 or header[1] & 0x80:
            time.sleep(0.02)
            return None
        body = self.port.read(header[2] + 2)
        time.sleep(0.02)
        data = body[: header[2]]
        if len(data) < header[2]:
            return None
        return [int.from_bytes(data[i : i + 2], "big") for i in range(0, len(data), 2)]

    def write(self, address: int, value: int) -> bool:
        """Function 06."""
        self.port.reset_input_buffer()
        self.port.write(frame(6, address, value))
        self.port.flush()
        answer = self.port.read(8)
        time.sleep(0.02)
        return len(answer) == 8 and not answer[1] & 0x80


def settled_voltage(meter: Appa100) -> float | None:
    """The last of three readings, by which the auto-range has settled."""
    value: float | None = None
    for _ in range(3):
        sample = meter.read()
        time.sleep(0.8)
        if not sample.overload:
            value = sample.value_si
    return value


def main() -> int:
    with Dp800(PSU, "DP832") as psu:
        psu.clear_protection(CHANNEL)
        psu.set_ocp(CHANNEL, 1.0)
        board = Board()
        meter = Appa100("COM8", "APPA 109N")
        try:
            with meter:
                print(f"{'set':>5} {'actual':>7} {'mA':>6} {'alive':>6} {'off':>8} {'on':>8} {'drop':>6}")
                for volts in VOLTAGES:
                    psu.set_voltage(CHANNEL, volts)
                    time.sleep(2.0)
                    supply = psu.measure(CHANNEL)
                    product = board.read(PRODUCT, 1)
                    if product is None:
                        print(
                            f"{volts:5.1f} {supply.voltage:7.2f} {supply.current * 1000:6.1f} "
                            f"{'no':>6}"
                        )
                        continue
                    board.write(COMMAND, CLOSE_ALL)
                    time.sleep(0.5)
                    off = settled_voltage(meter)
                    board.write(COMMAND, OPEN)
                    time.sleep(0.5)
                    on = settled_voltage(meter)
                    board.write(COMMAND, CLOSE_ALL)
                    time.sleep(0.3)
                    drop = (supply.voltage - on) if on is not None else None
                    print(
                        f"{volts:5.1f} {supply.voltage:7.2f} {supply.current * 1000:6.1f} "
                        f"{'yes':>6} {off if off is not None else -1:8.3f} "
                        f"{on if on is not None else -1:8.3f} {drop if drop is not None else -1:6.2f}"
                    )
                psu.set_voltage(CHANNEL, 12.0)
                time.sleep(1.0)
                final = psu.measure(CHANNEL)
                print(f"restored to 12 V: {final.voltage:.2f} V {final.current * 1000:.1f} mA")
        finally:
            meter.close()
            board.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
