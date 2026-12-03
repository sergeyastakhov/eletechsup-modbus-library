"""Raw Modbus RTU probe for an Eletechsup PTDNC04 four-channel PT100/PT1000 sensor.

Read-only: it never writes a register. The module on the bench is at address 2,
9600 8N1, with `0x00F5 = 1` (0.01 °C mode).

Usage: python probe.py [COM6] [--unit 2]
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

    def read_holding(self, address: int, count: int = 1, unit: int = 2) -> Result:
        return self.transact(
            bytes((unit, 0x03)) + address.to_bytes(2, "big") + count.to_bytes(2, "big")
        )

    def write_register(self, address: int, value: int, unit: int = 2) -> Result:
        return self.transact(
            bytes((unit, 0x06)) + address.to_bytes(2, "big") + value.to_bytes(2, "big")
        )


def show(label: str, result: Result) -> None:
    status = result.error or "ok"
    print(f"  {label:<24} req {hexdump(result.request)}")
    print(
        f"  {'':<24} rsp {hexdump(result.response) or '<none>':<48} {status:<12}"
        f" {result.elapsed_ms:6.1f} ms"
    )
    if result.registers():
        print(f"  {'':<24} words {result.registers()}")
    if result.exception_code() is not None:
        print(f"  {'':<24} exception {result.exception_code():02X}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=2)
    args = parser.parse_args()

    link = Link(args.port)
    unit = args.unit
    try:
        print(f"port {args.port} unit {unit}")
        print("\n--- Address via broadcast ---")
        show("0x00FD via FF", link.read_holding(0x00FD, 1, unit=0xFF))
        print("\n--- Measurements ---")
        for address, label in (
            (0x0000, "temperature ch0-3"),
            (0x0020, "resistance ch0-3"),
            (0x0040, "temperature correction"),
            (0x0060, "resistance correction"),
        ):
            show(label, link.read_holding(address, 4, unit=unit))
        print("\n--- Settings 0x00F3..0x00FF ---")
        show("0x00F3 x13", link.read_holding(0x00F3, 13, unit=unit))
        print("\n--- Block boundaries ---")
        for address, count in ((0x0000, 5), (0x0000, 8), (0x0000, 9), (0x00FA, 6), (0x00FA, 7)):
            show(f"0x{address:04X} x{count}", link.read_holding(address, count, unit=unit))
        print("\n--- Decoded (scale from 0x00F5) ---")
        scale = link.read_holding(0x00F5, 1, unit=unit).registers()
        divisor = 100 if scale and scale[0] == 1 else 10
        temps = link.read_holding(0x0000, 4, unit=unit).registers()
        ohms = link.read_holding(0x0020, 4, unit=unit).registers()
        print(f"  0x00F5={scale}, divisor={divisor}")
        print(f"  temperatures {[round(signed(item) / divisor, 2) for item in temps]}")
        print(f"  resistances  {[round(item / 10, 1) for item in ohms]}")
    finally:
        link.close()


if __name__ == "__main__":
    main()
