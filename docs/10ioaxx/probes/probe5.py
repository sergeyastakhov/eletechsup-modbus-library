"""Return-time law, coil bit order, and register readback probe."""

from __future__ import annotations

import sys
import time

from probe import Link, hexdump
from probe2 import precise

UNIT = 1


def read_word(link: Link, address: int) -> int | None:
    response = link.read_holding(address, 1)
    words = response.registers()
    return words[0] if words else None


def write_word(link: Link, address: int, value: int) -> str:
    _response, _elapsed, error = precise(
        link, bytes([UNIT, 0x06]) + address.to_bytes(2, "big") + value.to_bytes(2, "big")
    )
    return error or "ok"


def decode_coils(response: bytes) -> list[bool]:
    """Decode an FC01/FC02 payload the Modbus way: byte 0 holds coils 0..7, LSB first."""
    if len(response) < 5 or response[1] not in (0x01, 0x02):
        return []
    payload = response[3 : 3 + response[2]]
    bits: list[bool] = []
    for index in range(len(payload) * 8):
        bits.append(bool(payload[index // 8] >> (index % 8) & 1))
    return bits


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port)
    try:
        print("=== 1. Return time 0x00FC: stored value and measured delay ===")
        original = read_word(link, 0x00FC)
        print("  original:", original)
        for value in (0, 1, 2, 3, 5, 10, 20, 25, 26, 30, 50, 100, 255):
            status = write_word(link, 0x00FC, value)
            stored = read_word(link, 0x00FC)
            samples = []
            for _ in range(4):
                _response, elapsed, error = precise(link, bytes([UNIT, 0x03, 0x00, 0xFD, 0x00, 0x01]))
                if not error:
                    samples.append(round(elapsed, 1))
            base = min(samples) if samples else None
            print(f"  write {value:>3} -> stored {stored:>3}, delay {base} ms, samples {samples}")
        write_word(link, 0x00FC, original)
        print("  restored:", read_word(link, 0x00FC))

        print()
        print("=== 2. Register readback for bus parameters ===")
        address_before = read_word(link, 0x00FD)
        print("  address before:", address_before)
        print("  write address 2:", write_word(link, 0x00FD, 2))
        print("  address register now:", read_word(link, 0x00FD))
        print("  restore address 1:", write_word(link, 0x00FD, address_before))
        print("  address register now:", read_word(link, 0x00FD))

        parity_before = read_word(link, 0x00FF)
        print("  parity before:", parity_before)
        print("  write parity 1:", write_word(link, 0x00FF, 1))
        print("  parity register now:", read_word(link, 0x00FF))
        print("  restore parity 0:", write_word(link, 0x00FF, parity_before))
        print("  parity register now:", read_word(link, 0x00FF))

        print()
        print("=== 3. Coil bit order and agreement of both maps ===")
        for channel in (0, 3, 7):
            _response, _elapsed, error = precise(link, bytes([UNIT, 0x05, 0x00, channel, 0xFF, 0x00]))
            coils8 = link.read_coils(0, 8)
            coils12 = link.read_coils(0, 12)
            mask = read_word(link, 0x0080)
            print(
                f"  coil {channel} ON ({error or 'ok'}): mask {mask}, "
                f"coils0-7 {decode_coils(coils8.response)[:8]}, "
                f"coils0-11 {decode_coils(coils12.response)[:12]}"
            )
            print(f"    raw FC01 frame: {hexdump(coils12.response)}")
            precise(link, bytes([UNIT, 0x05, 0x00, channel, 0x00, 0x00]))
        print("  final mask:", read_word(link, 0x0080))

        print()
        print("=== 4. Discrete inputs and DI mask ===")
        response = link.read_discrete(0, 12)
        print("  FC02 raw:", hexdump(response.response), "decoded:", decode_coils(response.response)[:12])
        print("  DI mask:", read_word(link, 0x0090))
    finally:
        print()
        print("=== final state ===")
        for label, address in (
            ("auto_report", 0x00F8),
            ("relation", 0x00FA),
            ("return_time", 0x00FC),
            ("address", 0x00FD),
            ("baud", 0x00FE),
            ("parity", 0x00FF),
            ("DO", 0x0080),
            ("DI", 0x0090),
        ):
            print(f"  {label:>12}: {read_word(link, address)}")
        link.close()


if __name__ == "__main__":
    main()
