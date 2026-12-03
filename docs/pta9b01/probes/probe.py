"""Raw Modbus RTU probe for an Eletechsup PTA9B01 or a clone.

Read-only. The map is 0x0000 temperature, 0x0001 resistance, 0x0002 address,
0x0003 speed, 0x0004/0x0005 corrections, 0x0006 auto-report. Do not read past
0x0006 on clones: they return random words instead of an exception.

Usage: python probe.py [COM6] [--unit 1] [--baud 9600]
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

    def registers(self) -> list[int]:
        if self.error or self.response[1] != 0x03:
            return []
        count = self.response[2]
        payload = self.response[3 : 3 + count]
        return [int.from_bytes(payload[i : i + 2], "big") for i in range(0, count - 1, 2)]

    def exception_code(self) -> int | None:
        if len(self.response) >= 5 and self.response[1] & 0x80:
            return self.response[2]
        return None


class Link:
    def __init__(self, port: str, baudrate: int = 9600, timeout: float = 1.0):
        self.port = serial.Serial(
            port=port,
            baudrate=baudrate,
            bytesize=8,
            parity="N",
            stopbits=1,
            timeout=timeout,
            write_timeout=1.0,
        )

    def close(self) -> None:
        self.port.close()

    def transact(self, body: bytes) -> Result:
        time.sleep(0.005)
        request = frame(body)
        self.port.reset_input_buffer()
        self.port.reset_output_buffer()
        started = time.perf_counter()
        self.port.write(request)
        self.port.flush()
        chunks = bytearray()
        deadline = started + self.port.timeout
        last = started
        while time.perf_counter() < deadline:
            if self.port.in_waiting:
                chunks += self.port.read(self.port.in_waiting)
                last = time.perf_counter()
            elif chunks and (time.perf_counter() - last) * 1000 >= 40:
                break
            else:
                time.sleep(0.002)
        elapsed = (time.perf_counter() - started) * 1000
        response = bytes(chunks)
        if not response:
            return Result(request, b"", elapsed, "no answer")
        if len(response) < 5:
            return Result(request, response, elapsed, "short frame")
        if crc16(response[:-2]) != int.from_bytes(response[-2:], "little"):
            return Result(request, response, elapsed, "bad crc")
        return Result(request, response, elapsed)

    def read(self, address: int, count: int = 1, unit: int = 1) -> Result:
        return self.transact(bytes((unit, 0x03)) + address.to_bytes(2, "big") + count.to_bytes(2, "big"))

    def write(self, address: int, value: int, unit: int = 1) -> Result:
        return self.transact(bytes((unit, 0x06)) + address.to_bytes(2, "big") + value.to_bytes(2, "big"))


def show(label: str, result: Result) -> None:
    print(f"  {label:<24} {hexdump(result.response) or '-':<40} {result.error or 'ok'}")
    if result.registers():
        print(f"  {'':<24} words {result.registers()}")
    if result.exception_code() is not None:
        print(f"  {'':<24} exception {result.exception_code():02X}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--baud", type=int, default=9600)
    args = parser.parse_args()

    link = Link(args.port, args.baud)
    try:
        print(f"port {args.port} unit {args.unit} baud {args.baud}")
        show("0x0002 via broadcast", link.read(0x0002, 1, unit=0xFF))
        for address, label in (
            (0x0000, "temperature"),
            (0x0001, "resistance"),
            (0x0002, "address"),
            (0x0003, "speed"),
            (0x0004, "temperature correction"),
            (0x0005, "resistance correction"),
            (0x0006, "auto report"),
        ):
            show(label, link.read(address, 1, unit=args.unit))
        show("block 0x0000 x7", link.read(0x0000, 7, unit=args.unit))
        temp = link.read(0x0000, 1, unit=args.unit).registers()
        ohms = link.read(0x0001, 1, unit=args.unit).registers()
        print(f"  decoded: {signed(temp[0]) / 10 if temp else None} C, {ohms[0] / 10 if ohms else None} Ohm")
    finally:
        link.close()


if __name__ == "__main__":
    main()
