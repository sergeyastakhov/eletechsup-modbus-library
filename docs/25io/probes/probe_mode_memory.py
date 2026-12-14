"""Does a per-channel command set a mode for input reactions, or is it one-shot?

Checks: a command's effect on its own; whether the channel reacts to the input after it;
whether the global relation overrides it; and what survives a power cycle.
"""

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
COMMAND = 0x0000
OUTPUT_MASK = 0x0070
INPUT_MASK = 0x00C0
RELATION = 0x00FA
OPEN = 0x0100
CLOSE = 0x0200
TOGGLE = 0x0300
LATCH = 0x0400
MOMENTARY = 0x0500
DELAY = 0x0600
CLOSE_ALL = 0x0800
RELAY_1 = 0x0000
RELAY_2 = 0x0001
RELAY_OPEN = 0x0100
RELAY_CLOSE = 0x0200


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

    def read(self, slave: int, address: int, count: int) -> list[int] | None:
        """Function 03."""
        self.port.reset_input_buffer()
        self.port.write(frame(slave, 3, address, count))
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

    def write(self, slave: int, address: int, value: int) -> bool:
        """Function 06."""
        self.port.reset_input_buffer()
        self.port.write(frame(slave, 6, address, value))
        self.port.flush()
        answer = self.port.read(8)
        time.sleep(0.02)
        return len(answer) == 8 and not answer[1] & 0x80


def state(bus: Bus) -> str:
    """Inputs, outputs, relation, the first four commands and the service tail."""
    inputs = bus.read(IO, INPUT_MASK, 1)
    outputs = bus.read(IO, OUTPUT_MASK, 1)
    relation = bus.read(IO, RELATION, 1)
    commands = bus.read(IO, COMMAND, 4)
    tail = bus.read(IO, 0x00F0, 10)
    return (
        f"in=0x{inputs[0]:04X} out=0x{outputs[0]:04X} rel={relation[0]} "
        f"cmd={commands} tail={tail}"
    )


def relay(bus: Bus, number: int, on: bool) -> None:
    """Switch one relay of the RYR board."""
    register = RELAY_1 if number == 1 else RELAY_2
    bus.write(RYR, register, RELAY_OPEN if on else RELAY_CLOSE)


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
    bus = Bus()
    try:
        relay(bus, 1, False)
        relay(bus, 2, False)
        bus.write(IO, RELATION, 0)
        bus.write(IO, COMMAND, CLOSE_ALL)

        print("1. one-shot under relation 0")
        print("  before:            ", state(bus))
        bus.write(IO, COMMAND, MOMENTARY)
        time.sleep(0.1)
        print("  momentary running: ", state(bus))
        time.sleep(1.0)
        print("  after momentary:   ", state(bus))
        relay(bus, 1, True)
        time.sleep(0.3)
        print("  input IN1 on:      ", state(bus))
        relay(bus, 1, False)
        time.sleep(0.3)
        print("  input off:         ", state(bus))

        bus.write(IO, COMMAND, DELAY | 2)
        time.sleep(0.2)
        print("  delay 2s running:  ", state(bus))
        time.sleep(2.5)
        print("  after delay:       ", state(bus))
        relay(bus, 1, True)
        time.sleep(0.3)
        print("  input on after:    ", state(bus))
        relay(bus, 1, False)
        time.sleep(0.3)

        print("\n2. relation 1 with a per-channel command written before")
        bus.write(IO, RELATION, 1)
        bus.write(IO, COMMAND, CLOSE_ALL)
        time.sleep(0.2)
        print("  relation 1 set:    ", state(bus))
        bus.write(IO, COMMAND, TOGGLE)
        time.sleep(0.2)
        print("  toggle ch1:        ", state(bus))
        relay(bus, 1, True)
        time.sleep(0.3)
        print("  IN1 on:            ", state(bus))
        relay(bus, 1, False)
        time.sleep(0.3)
        print("  IN1 off:           ", state(bus))
        bus.write(IO, COMMAND, MOMENTARY)
        time.sleep(1.0)
        print("  momentary ch1:     ", state(bus))
        relay(bus, 1, True)
        time.sleep(0.3)
        print("  IN1 on after:      ", state(bus))
        relay(bus, 1, False)
        time.sleep(0.3)
        print("  IN1 off:           ", state(bus))

        print("\n3. relation 5 with a delay command")
        bus.write(IO, RELATION, 5)
        bus.write(IO, COMMAND, CLOSE_ALL)
        time.sleep(0.2)
        print("  relation 5 set:    ", state(bus))
        bus.write(IO, COMMAND, DELAY | 2)
        time.sleep(0.2)
        print("  delay 2s ch1:      ", state(bus))
        time.sleep(2.5)
        print("  after delay:       ", state(bus))
        relay(bus, 1, True)
        time.sleep(0.3)
        print("  IN1 on:            ", state(bus))
        relay(bus, 1, False)
        time.sleep(0.3)
        print("  IN1 off:           ", state(bus))

        print("\n4. persistence across a power cycle")
        bus.write(IO, RELATION, 5)
        relay(bus, 1, True)
        time.sleep(0.4)
        print("  before cycle:      ", state(bus))
        power_cycle()
        print("  after cycle:       ", state(bus))
        relay(bus, 1, False)
        time.sleep(0.3)
        print("  IN1 off:           ", state(bus))
        relay(bus, 1, True)
        time.sleep(0.3)
        print("  IN1 on:            ", state(bus))

        bus.write(IO, RELATION, 0)
        bus.write(IO, COMMAND, CLOSE_ALL)
        bus.write(IO, COMMAND, LATCH)
        time.sleep(0.2)
        print("  latch ch1 before cycle:", state(bus))
        power_cycle()
        print("  after cycle:       ", state(bus))
        relay(bus, 1, True)
        time.sleep(0.3)
        print("  IN1 on after cycle:", state(bus))
        relay(bus, 1, False)
        time.sleep(0.3)

        print("\n5. a command after a power cycle: is the previous mode remembered?")
        bus.write(IO, COMMAND, MOMENTARY)
        time.sleep(0.8)
        relay(bus, 1, True)
        time.sleep(0.3)
        print("  IN1 on after momentary:", state(bus))
        relay(bus, 1, False)
        bus.write(IO, COMMAND, CLOSE_ALL)
        print("  restored:          ", state(bus))
    finally:
        bus.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
