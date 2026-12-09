"""Raw Modbus RTU probe for an Eletechsup 10IOAxx module on a serial port.

Read-only by default. Every call returns the raw frames so the report can quote them.
"""

from __future__ import annotations

import sys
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
    return body + crc16(body).to_bytes(2, "little")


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
        return self.error is None and len(self.response) >= 5

    def registers(self) -> list[int]:
        """Decode an FC03 response body into words."""
        if not self.ok or self.response[1] != 0x03:
            return []
        count = self.response[2]
        payload = self.response[3 : 3 + count]
        return [int.from_bytes(payload[i : i + 2], "big") for i in range(0, count - 1, 2)]

    def bits(self) -> list[bool] | None:
        """Decode an FC01/FC02 response body into bits.

        Modbus packs coils starting from the least significant bit of the first
        byte, so the first byte holds channels 0-7.
        """
        if not self.ok or self.response[1] not in (0x01, 0x02):
            return None
        count = self.response[2]
        payload = self.response[3 : 3 + count]
        value = int.from_bytes(payload, "little") if payload else 0
        return [bool(value >> i & 1) for i in range(count * 8)]

    def exception_code(self) -> int | None:
        if len(self.response) >= 5 and self.response[1] & 0x80:
            return self.response[2]
        return None


class Link:
    def __init__(self, port: str, baudrate: int = 9600, parity: str = "N", timeout: float = 0.8):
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
            return Result(request, response, elapsed, "wrong address")
        return Result(request, response, elapsed)

    # -- requests -----------------------------------------------------------
    def read_holding(self, address: int, count: int = 1, unit: int = 1) -> Result:
        return self.transact(bytes([unit, 0x03]) + address.to_bytes(2, "big") + count.to_bytes(2, "big"))

    def read_coils(self, address: int, count: int = 1, unit: int = 1) -> Result:
        return self.transact(bytes([unit, 0x01]) + address.to_bytes(2, "big") + count.to_bytes(2, "big"))

    def read_discrete(self, address: int, count: int = 1, unit: int = 1) -> Result:
        return self.transact(bytes([unit, 0x02]) + address.to_bytes(2, "big") + count.to_bytes(2, "big"))

    def write_coil(self, address: int, on: bool, unit: int = 1) -> Result:
        value = b"\xff\x00" if on else b"\x00\x00"
        return self.transact(bytes([unit, 0x05]) + address.to_bytes(2, "big") + value)

    def write_register(self, address: int, value: int, unit: int = 1) -> Result:
        return self.transact(bytes([unit, 0x06]) + address.to_bytes(2, "big") + value.to_bytes(2, "big"))


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port)
    try:
        print("port", port, "opened", link.port.is_open)
        print()
        print("--- 1. Product ID 0x00F7 (single) ---")
        r = link.read_holding(0x00F7)
        print("  req", hexdump(r.request), "| rsp", hexdump(r.response), "|", r.error or "ok", f"{r.elapsed_ms:.1f} ms")
        print("  words", [hex(v) for v in r.registers()], "dec", r.registers())

        print("--- 2. Settings block 0x00F7..0x00FF (9 regs) ---")
        r = link.read_holding(0x00F7, 9)
        words = r.registers()
        print("  req", hexdump(r.request), "| rsp", hexdump(r.response), "|", r.error or "ok", f"{r.elapsed_ms:.1f} ms")
        names = ["product_id", "auto_report", "reserved_F9", "relation", "factory_reset", "return_time", "address", "baud", "parity"]
        for index, (name, word) in enumerate(zip(names, words)):
            print(f"    0x{0x00F7 + index:04X} {name:>14} = {word} (0x{word:04X})")

        print("--- 3. DO mask 0x0080 and DI mask 0x0090 (separate) ---")
        for address, label in ((0x0080, "DO"), (0x0090, "DI")):
            r = link.read_holding(address, 1)
            print(f"  {label} req", hexdump(r.request), "| rsp", hexdump(r.response), "|", r.error or "ok", f"{r.elapsed_ms:.1f} ms", "->", r.registers())

        print("--- 4. Merged block 0x0080..0x0090 (17 regs) ---")
        r = link.read_holding(0x0080, 17)
        print("  req", hexdump(r.request), "| rsp", hexdump(r.response[:24]), "...", "|", r.error or "ok", f"{r.elapsed_ms:.1f} ms")
        print("  exception", r.exception_code(), "words", len(r.registers()))

        print("--- 5. FC01 coils 0..11 and FC02 discrete 0..11 ---")
        r = link.read_coils(0x0000, 12)
        print("  FC01", hexdump(r.request), "| rsp", hexdump(r.response), "|", r.error or "ok", "->", r.bits()[:12] if r.bits() else None)
        r = link.read_discrete(0x0000, 12)
        print("  FC02", hexdump(r.request), "| rsp", hexdump(r.response), "|", r.error or "ok", "->", r.bits()[:12] if r.bits() else None)

        print("--- 6. Reserved/unmapped probes (read-only) ---")
        for address in (0x0081, 0x008F, 0x00F9, 0x0000, 0x00FF, 0x0100):
            r = link.read_holding(address, 1)
            print(f"  0x{address:04X}:", hexdump(r.response) if r.response else "-", "|", r.error or "ok", "->", r.registers(), "exc", r.exception_code())
    finally:
        link.close()


if __name__ == "__main__":
    main()
