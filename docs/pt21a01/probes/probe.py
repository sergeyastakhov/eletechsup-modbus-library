"""Raw Modbus RTU probe for an Eletechsup PT21A01 / PT22B01 sensor.

Read-only: it never writes a register. Every call prints the raw frames, the
elapsed time and the decoded value, so a finding can be quoted and repeated.

Usage: python probe.py [COM6] [--baud 9600] [--unit 1]
"""

from __future__ import annotations

import argparse
import time
from dataclasses import dataclass

import serial


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def frame(body: bytes) -> bytes:
    crc = crc16(body)
    return body + bytes((crc & 0xFF, crc >> 8))


def hexdump(data: bytes) -> str:
    return " ".join(f"{b:02X}" for b in data)


def signed(word: int) -> int:
    return word - 0x10000 if word & 0x8000 else word


@dataclass
class Result:
    request: bytes
    response: bytes
    elapsed_ms: float
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None

    def registers(self) -> list[int]:
        if not self.ok or self.response[1] != 0x03:
            return []
        count = self.response[2]
        payload = self.response[3 : 3 + count]
        return [int.from_bytes(payload[i : i + 2], "big") for i in range(0, count - 1, 2)]

    def exception_code(self) -> int | None:
        if len(self.response) >= 5 and self.response[1] & 0x80:
            return self.response[2]
        return None


class Link:
    def __init__(self, port: str, baudrate: int = 9600, parity: str = "N", timeout: float = 1.0):
        self.port = serial.Serial(
            port=port,
            baudrate=baudrate,
            bytesize=8,
            parity=parity,
            stopbits=1,
            timeout=timeout,
            write_timeout=1.0,
        )
        # 3.5 characters of silence on the bus, rounded up.
        self.gap_ms = 5.0

    def close(self) -> None:
        self.port.close()

    def transact(self, body: bytes, *, quiet_ms: float = 40.0) -> Result:
        if self.gap_ms:
            time.sleep(self.gap_ms / 1000)
        request = frame(body)
        self.port.reset_input_buffer()
        self.port.reset_output_buffer()
        started = time.perf_counter()
        self.port.write(request)
        self.port.flush()
        chunks = bytearray()
        deadline = started + self.port.timeout
        last = time.perf_counter()
        while time.perf_counter() < deadline:
            waiting = self.port.in_waiting
            if waiting:
                chunks += self.port.read(waiting)
                last = time.perf_counter()
            elif chunks and (time.perf_counter() - last) * 1000 >= quiet_ms:
                break
            else:
                time.sleep(0.002)
        elapsed = (time.perf_counter() - started) * 1000
        response = bytes(chunks)
        if not response:
            return Result(request, b"", elapsed, "no answer")
        if len(response) < 4:
            return Result(request, response, elapsed, "short frame")
        expected = crc16(response[:-2]).to_bytes(2, "little")
        if response[-2:] != expected:
            return Result(request, response, elapsed, "bad crc")
        if response[0] != body[0]:
            return Result(request, response, elapsed, f"wrong address {response[0]:02X}")
        return Result(request, response, elapsed)

    def read_holding(self, address: int, count: int = 1, unit: int = 1) -> Result:
        return self.transact(
            bytes((unit, 0x03)) + address.to_bytes(2, "big") + count.to_bytes(2, "big")
        )

    def write_register(self, address: int, value: int, unit: int = 1) -> Result:
        return self.transact(
            bytes((unit, 0x06)) + address.to_bytes(2, "big") + value.to_bytes(2, "big")
        )


def show(label: str, result: Result) -> None:
    status = result.error or "ok"
    print(f"  {label:<28} req {hexdump(result.request)}")
    print(
        f"  {'':<28} rsp {hexdump(result.response) or '<none>':<50} {status:<12}"
        f" {result.elapsed_ms:6.1f} ms"
    )
    words = result.registers()
    if words:
        print(f"  {'':<28} words {words}")
    exc = result.exception_code()
    if exc is not None:
        print(f"  {'':<28} exception {exc:02X}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--baud", type=int, default=9600)
    parser.add_argument("--parity", default="N")
    parser.add_argument("--unit", type=int, default=1)
    args = parser.parse_args()

    link = Link(args.port, args.baud, args.parity)
    unit = args.unit
    try:
        print(f"port {args.port} open={link.port.is_open} baud={args.baud} unit={unit}")

        print("\n--- 1. Address (broadcast read of 0x00FD) ---")
        show("0x00FD via FF", link.read_holding(0x00FD, 1, unit=0xFF))

        print("\n--- 2. Measurement and correction registers ---")
        for address, label in (
            (0x0000, "temperature CH0"),
            (0x0020, "resistance CH0"),
            (0x0040, "temperature correction"),
            (0x0060, "resistance correction"),
        ):
            show(label, link.read_holding(address, 1, unit=unit))

        print("\n--- 3. Settings block 0x00F9..0x00FF ---")
        show("0x00F9 x7", link.read_holding(0x00F9, 7, unit=unit))
        names = [
            "temperature unit",
            "auto report",
            "factory reset",
            "return time",
            "address",
            "baud",
            "parity",
        ]
        result = link.read_holding(0x00F9, 7, unit=unit)
        for index, (name, word) in enumerate(zip(names, result.registers())):
            print(f"     0x{0x00F9 + index:04X} {name:<20} = {word} (0x{word:04X})")

        print("\n--- 4. Product ID candidates and gaps ---")
        for address, count in (
            (0x0000, 2),
            (0x0000, 4),
            (0x0020, 2),
            (0x0020, 4),
            (0x0040, 2),
            (0x0060, 2),
            (0x00F7, 1),
            (0x00F7, 9),
            (0x00F8, 1),
            (0x0001, 1),
            (0x001F, 1),
            (0x0021, 1),
            (0x003F, 1),
            (0x0041, 1),
            (0x005F, 1),
            (0x0061, 1),
            (0x0100, 1),
        ):
            show(f"0x{address:04X} x{count}", link.read_holding(address, count, unit=unit))

        print("\n--- 5. Decoded values ---")
        temp = link.read_holding(0x0000, 1, unit=unit).registers()
        resistance = link.read_holding(0x0020, 1, unit=unit).registers()
        if temp:
            print(f"  temperature: raw {temp[0]} -> {signed(temp[0]) / 10:.1f} °C")
        if resistance:
            print(f"  resistance:  raw {resistance[0]} -> {resistance[0] / 10:.1f} Ohm")
    finally:
        link.close()


if __name__ == "__main__":
    main()
