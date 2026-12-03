"""Watch the R4D7G04 auto-report frames and disable them again.

The register map has two auto-report periods (0x00F6 for the analog inputs and
0x00F8 for the digital inputs), but the manual does not describe the frames they
produce. This script enables one period at a time, listens passively, then writes
zero back and verifies it.

Usage: python probe_autoreport.py [COM6] [--unit 1] [--seconds 6]
"""

from __future__ import annotations

import argparse
import time
from dataclasses import dataclass

from probe import Link, crc16, frame, hexdump


@dataclass
class Chunk:
    at_ms: float
    data: bytes


def listen(link: Link, seconds: float) -> list[Chunk]:
    chunks: list[Chunk] = []
    started = time.perf_counter()
    buffer = bytearray()
    last = started
    while time.perf_counter() - started < seconds:
        waiting = link.port.in_waiting
        if waiting:
            data = link.port.read(waiting)
            buffer += data
            chunks.append(Chunk((time.perf_counter() - started) * 1000, data))
            last = time.perf_counter()
        else:
            time.sleep(0.005)
    return chunks


def decode_frames(data: bytes) -> list[bytes]:
    """Split a byte stream into plausible Modbus RTU frames by CRC."""
    frames: list[bytes] = []
    index = 0
    while index + 4 <= len(data):
        length = 5
        function = data[index + 1]
        if function in (0x01, 0x02, 0x03, 0x04):
            length = 5 + data[index + 2]
        elif function in (0x05, 0x06, 0x0F, 0x10):
            length = 8
        candidate = data[index : index + length]
        if len(candidate) == length and crc16(candidate[:-2]) == int.from_bytes(candidate[-2:], "little"):
            frames.append(candidate)
            index += length
        else:
            index += 1
    return frames


def set_register(link: Link, address: int, value: int, unit: int) -> None:
    result = link.transact(bytes((unit, 0x06)) + address.to_bytes(2, "big") + value.to_bytes(2, "big"))
    readback = link.read_holding(address, 1, unit=unit)
    print(
        f"    write 0x{address:04X}={value}: {hexdump(result.response)} {result.error or 'ok'};"
        f" readback {readback.registers()}"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--seconds", type=float, default=6.0)
    args = parser.parse_args()

    link = Link(args.port)
    unit = args.unit
    try:
        print(f"port {args.port} unit {unit}")
        try:
            for address, label in ((0x00F8, "DI"), (0x00F6, "AI")):
                print(f"\n--- auto-report {label} 0x{address:04X} = 2 s ---")
                set_register(link, address, 2, unit)
                link.port.reset_input_buffer()
                chunks = listen(link, args.seconds)
                raw = b"".join(chunk.data for chunk in chunks)
                print(f"    raw bytes ({len(raw)}): {hexdump(raw)}")
                for chunk in chunks:
                    print(f"      +{chunk.at_ms:8.1f} ms  {hexdump(chunk.data)}")
                frames = decode_frames(raw)
                print(f"    frames ({len(frames)}):")
                for item in frames:
                    print(f"      {hexdump(item)}")
                set_register(link, address, 0, unit)
        finally:
            for address in (0x00F8, 0x00F6):
                set_register(link, address, 0, unit)
    finally:
        link.close()


if __name__ == "__main__":
    main()
