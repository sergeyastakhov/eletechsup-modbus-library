"""Test every reset variant of the 25IO and what a reset restores."""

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
RESET_REGISTER = 0x00FB
BAUD = 0x00FE
PARITY = 0x00FF
ADDRESS = 0x00FD
RELATION = 0x00FA
DELAY = 0x00FC
AUTO = 0x00F8
OUTPUT_MASK = 0x0070
PRODUCT = 0x00F7
OPEN = 0x0100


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


def read_register(slave: int, address: int) -> int | None:
    """Read one register."""
    answer = exchange(frame(slave, 3, address, 1), 7)
    if answer and len(answer) == 7 and not answer[1] & 0x80:
        return int.from_bytes(answer[3:5], "big")
    return None


def write_register(slave: int, address: int, value: int) -> str:
    """Write one register and report the answer."""
    answer = exchange(frame(slave, 6, address, value), 8)
    if answer is None:
        return "no answer"
    if answer[1] & 0x80:
        return f"exception {answer[2]}"
    return "ok"


def snapshot() -> str:
    """The settings that a reset would touch."""
    return (
        f"product={read_register(IO, PRODUCT)} addr={read_register(IO, ADDRESS)} "
        f"baud={read_register(IO, BAUD)} parity={read_register(IO, PARITY)} "
        f"rel={read_register(IO, RELATION)} delay={read_register(IO, DELAY)} "
        f"auto={read_register(IO, AUTO)} mask={read_register(IO, OUTPUT_MASK)} "
        f"ryr={read_register(RYR, 0x00FD)}"
    )


def set_non_default() -> None:
    """Make the state clearly non-default."""
    print("  set rel=2 delay=7 open ch2:",
          write_register(IO, RELATION, 2),
          write_register(IO, DELAY, 7),
          write_register(IO, 0x0000 + 1, OPEN))
    time.sleep(0.3)


def run(title: str, action) -> None:
    """Set the state, run the action, and show what changed."""
    print(f"\n{title}")
    set_non_default()
    print("  before:", snapshot())
    print("  action:", action())
    time.sleep(1.5)
    print("  after (no power cycle):", snapshot())
    power_cycle()
    print("  after power cycle:", snapshot())


def main() -> int:
    print("reset register the module keeps at 0x00FB; baud 0x00FE")
    run("0x00FB = 0 at slave 1", lambda: write_register(IO, RESET_REGISTER, 0))
    run("0x00FB = 1 at slave 1", lambda: write_register(IO, RESET_REGISTER, 1))
    run("0x00FB = 255 at slave 1", lambda: write_register(IO, RESET_REGISTER, 255))
    run("0x00FE = 8 at slave 1", lambda: write_register(IO, BAUD, 8))
    run("0x00FE = 9 at slave 1", lambda: write_register(IO, BAUD, 9))
    run("broadcast 0xFF: 0x00FB = 0", lambda: write_register(255, RESET_REGISTER, 0))
    run("broadcast 0x00: 0x00FB = 0", lambda: write_register(0, RESET_REGISTER, 0))
    print("\nfinal:", snapshot())
    return 0


if __name__ == "__main__":
    sys.exit(main())
