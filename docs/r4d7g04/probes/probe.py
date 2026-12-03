"""Raw Modbus RTU probe for an Eletechsup R4D7G04 module.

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

    def bits(self, width: int = 8) -> list[bool] | None:
        if not self.ok or self.response[1] not in (0x01, 0x02):
            return None
        count = self.response[2]
        payload = self.response[3 : 3 + count]
        value = int.from_bytes(payload, "big") if payload else 0
        return [bool(value >> i & 1) for i in range(max(count * 8, width))]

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
        # 3.5 characters of silence on the bus, rounded up, as the convention asks.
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
        return self.transact(bytes((unit, 0x03)) + address.to_bytes(2, "big") + count.to_bytes(2, "big"))

    def read_input(self, address: int, count: int = 1, unit: int = 1) -> Result:
        return self.transact(bytes((unit, 0x04)) + address.to_bytes(2, "big") + count.to_bytes(2, "big"))

    def read_coils(self, address: int, count: int = 1, unit: int = 1) -> Result:
        return self.transact(bytes((unit, 0x01)) + address.to_bytes(2, "big") + count.to_bytes(2, "big"))

    def read_discrete(self, address: int, count: int = 1, unit: int = 1) -> Result:
        return self.transact(bytes((unit, 0x02)) + address.to_bytes(2, "big") + count.to_bytes(2, "big"))

    def write_coil(self, address: int, on: bool, unit: int = 1) -> Result:
        value = b"\xff\x00" if on else b"\x00\x00"
        return self.transact(bytes((unit, 0x05)) + address.to_bytes(2, "big") + value)

    def write_register(self, address: int, value: int, unit: int = 1) -> Result:
        return self.transact(bytes((unit, 0x06)) + address.to_bytes(2, "big") + value.to_bytes(2, "big"))


def show(label: str, result: Result, *, decode: str = "words") -> None:
    status = result.error or "ok"
    print(f"  {label:<28} req {hexdump(result.request)}")
    print(f"  {'':<28} rsp {hexdump(result.response) or '<none>':<60} {status:<14} {result.elapsed_ms:6.1f} ms")
    if result.ok and decode == "words":
        words = result.registers()
        print(f"  {'':<28} words {[f'0x{w:04X}' for w in words]} {words}")
    elif result.ok and decode == "bits":
        bits = result.bits()
        if bits is not None:
            print(f"  {'':<28} bits {[i for i, value in enumerate(bits) if value]}")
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
        print(f"port {args.port} open={link.port.is_open} baud={args.baud} parity={args.parity} unit={unit}")

        print("\n--- 1. Address and presence (broadcast read of 0x00FD) ---")
        show("0x00FD via FF", link.read_holding(0x00FD, 1, unit=0xFF))

        print("\n--- 2. Settings block 0x00F6..0x00FF ---")
        show("0x00F6 x10", link.read_holding(0x00F6, 10, unit=unit))
        names = [
            "auto_report_ai",
            "unknown_F7",
            "auto_report_di",
            "unknown_F9",
            "relation",
            "factory_reset",
            "return_time",
            "address",
            "baud",
            "parity",
        ]
        result = link.read_holding(0x00F6, 10, unit=unit)
        for index, (name, word) in enumerate(zip(names, result.registers())):
            print(f"     0x{0x00F6 + index:04X} {name:<14} = {word} (0x{word:04X})")

        print("\n--- 3. Product ID candidates (read-only) ---")
        for address in (0x00F7, 0x00F5, 0x00F4):
            show(f"0x{address:04X}", link.read_holding(address, 1, unit=unit))

        print("\n--- 4. State registers ---")
        for address, label in ((0x0080, "DO mask"), (0x0090, "DI mask"), (0x00A0, "AI0 current"), (0x00A1, "AI1 0-10V"), (0x00A2, "AI2 0-24V")):
            show(label, link.read_holding(address, 1, unit=unit))

        print("\n--- 5. Analog block 0x00A0 x3 (FC03) and FC04 0x0000 x3 ---")
        show("AI block FC03", link.read_holding(0x00A0, 3, unit=unit))
        show("AI block FC04", link.read_input(0x0000, 3, unit=unit))

        print("\n--- 6. Coils / discrete inputs ---")
        show("FC01 coils 0..3", link.read_coils(0x0000, 4, unit=unit), decode="bits")
        show("FC01 coils 0..7", link.read_coils(0x0000, 8, unit=unit), decode="bits")
        show("FC02 discrete 0..1", link.read_discrete(0x0000, 2, unit=unit), decode="bits")

        print("\n--- 7. Block boundaries and unmapped reads ---")
        for address, count in (
            (0x0080, 17),
            (0x0080, 33),
            (0x0090, 19),
            (0x00A0, 4),
            (0x00A0, 6),
            (0x00C0, 3),
            (0x00F6, 10),
            (0x0000, 1),
            (0x00FF, 2),
            (0x0100, 1),
        ):
            show(f"0x{address:04X} x{count}", link.read_holding(address, count, unit=unit))
    finally:
        link.close()


if __name__ == "__main__":
    main()
