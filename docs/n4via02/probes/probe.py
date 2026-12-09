"""Raw Modbus RTU probe for an Eletechsup N4VIA02 module.

Read-only: it never writes a register. Every call prints the raw frames, the
elapsed time and the decoded words, so a finding can be quoted and repeated.

Usage: python probe.py [COM6] [--baud 9600] [--parity N] [--unit 1]
"""

from __future__ import annotations

import argparse
import time
from dataclasses import dataclass

import serial

SETTINGS = {
    0x00FA: "auto_report_period",
    0x00FB: "factory_reset",
    0x00FC: "return_delay_ms",
    0x00FD: "address",
    0x00FE: "baudrate_code",
    0x00FF: "parity_code",
}

BAUD_CODES = {
    0: 1200,
    1: 2400,
    2: 4800,
    3: 9600,
    4: 19200,
    5: 38400,
    6: 57600,
    7: 115200,
    8: "factory reset",
}

PARITY_CODES = {0: "N", 1: "E", 2: "O"}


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
        return self.transact(
            bytes((unit, 0x03)) + address.to_bytes(2, "big") + count.to_bytes(2, "big")
        )

    def read_input(self, address: int, count: int = 1, unit: int = 1) -> Result:
        return self.transact(
            bytes((unit, 0x04)) + address.to_bytes(2, "big") + count.to_bytes(2, "big")
        )

    def read_coils(self, address: int, count: int = 1, unit: int = 1) -> Result:
        return self.transact(
            bytes((unit, 0x01)) + address.to_bytes(2, "big") + count.to_bytes(2, "big")
        )

    def read_discrete(self, address: int, count: int = 1, unit: int = 1) -> Result:
        return self.transact(
            bytes((unit, 0x02)) + address.to_bytes(2, "big") + count.to_bytes(2, "big")
        )

    def write_register(self, address: int, value: int, unit: int = 1) -> Result:
        return self.transact(
            bytes((unit, 0x06)) + address.to_bytes(2, "big") + value.to_bytes(2, "big")
        )


def show(label: str, result: Result, *, decode: str = "words") -> None:
    status = result.error or "ok"
    print(f"  {label:<28} req {hexdump(result.request)}")
    print(
        f"  {'':<28} rsp {hexdump(result.response) or '<none>':<60} {status:<14} "
        f"{result.elapsed_ms:6.1f} ms"
    )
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


def decode_current(raw: int) -> float:
    """Signed 16-bit, 1 mA per unit; the module documents two's complement."""
    return (raw - 0x10000 if raw & 0x8000 else raw) / 1.0


def decode_voltage(raw: int) -> float:
    """Unsigned, 0.01 V per unit."""
    return raw / 100.0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--baud", type=int, default=9600)
    parser.add_argument("--parity", default="N")
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--timeout", type=float, default=1.0)
    args = parser.parse_args()

    link = Link(args.port, args.baud, args.parity, timeout=args.timeout)
    unit = args.unit
    try:
        print(
            f"port {args.port} open={link.port.is_open} baud={args.baud} "
            f"parity={args.parity} unit={unit}"
        )

        print("\n--- 1. Settings block 0x00FA..0x00FF ---")
        settings = link.read_holding(0x00FA, 6, unit=unit)
        show("0x00FA x6", settings)
        words = settings.registers()
        for index, word in enumerate(words):
            address = 0x00FA + index
            name = SETTINGS[address]
            extra = ""
            if address == 0x00FE:
                extra = f" -> {BAUD_CODES.get(word, '?')}"
            elif address == 0x00FF:
                extra = f" -> {PARITY_CODES.get(word, '?')}"
            print(f"     0x{address:04X} {name:<20} = {word}{extra}")

        print("\n--- 2. Measurements ---")
        current = link.read_holding(0x0000, 2, unit=unit)
        show("current 0x0000 x2", current)
        for channel, raw in enumerate(current.registers()):
            print(f"     CH{channel} current raw=0x{raw:04X} -> {decode_current(raw)} mA")
        voltage = link.read_holding(0x0020, 2, unit=unit)
        show("voltage 0x0020 x2", voltage)
        for channel, raw in enumerate(voltage.registers()):
            print(f"     CH{channel} voltage raw=0x{raw:04X} -> {decode_voltage(raw)} V")

        print("\n--- 3. Calibration registers (write-only, expect 0xFFFF) ---")
        show("corr current 0x0040 x2", link.read_holding(0x0040, 2, unit=unit))
        show("corr voltage 0x0060 x2", link.read_holding(0x0060, 2, unit=unit))

        print("\n--- 4. Undocumented block 0x00A0..0x00A3 ---")
        show("service 0x00A0 x4", link.read_holding(0x00A0, 4, unit=unit))

        print("\n--- 5. Address via broadcast ---")
        show("0x00FD via FF", link.read_holding(0x00FD, 1, unit=0xFF))
    finally:
        link.close()


if __name__ == "__main__":
    main()
