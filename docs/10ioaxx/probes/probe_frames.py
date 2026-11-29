"""Count the complete frames a single request produces, per address."""

from __future__ import annotations

import sys
import time

from probe import crc16, frame, hexdump


def collect(link, body: bytes, window: float) -> list[tuple[float, bytes]]:
    request = frame(body)
    link.port.reset_input_buffer()
    started = time.perf_counter()
    link.port.write(request)
    link.port.flush()
    buffer = bytearray()
    stamps: list[float] = []
    frames: list[tuple[float, bytes]] = []
    while time.perf_counter() - started < window:
        waiting = link.port.in_waiting
        if waiting:
            buffer += link.port.read(waiting)
            stamps.append(time.perf_counter() - started)
        else:
            time.sleep(0.002)
            if buffer and (time.perf_counter() - started) - stamps[-1] > 0.03:
                break
    # Split into candidate frames: a frame starts with the unit id and is 7 or 5 bytes long.
    index = 0
    while index < len(buffer) - 3:
        unit = buffer[index]
        function = buffer[index + 1]
        if function & 0x80:
            length = 5
        elif function in (0x03, 0x04, 0x01, 0x02):
            length = 3 + buffer[index + 2] + 2
        elif function in (0x05, 0x06, 0x0F, 0x10):
            length = 8
        else:
            index += 1
            continue
        chunk = bytes(buffer[index : index + length])
        if len(chunk) == length and chunk[-2:] == crc16(chunk[:-2]).to_bytes(2, "little"):
            frames.append((round(stamps[min(index, len(stamps) - 1)] * 1000, 1), chunk))
            index += length
        else:
            index += 1
    return frames


def main() -> None:
    import serial

    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = type("L", (), {})()
    link.port = serial.Serial(port, baudrate=9600, bytesize=8, parity="N", stopbits=1, timeout=0.6)
    try:
        for unit in (1, 2, 4, 5):
            print(f"=== адрес {unit}: чтение 0x00F7, окно 1.5 с, три попытки ===")
            for attempt in range(3):
                frames = collect(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]), 1.5)
                described = ", ".join(f"+{t:.0f}мс {hexdump(data)}" for t, data in frames)
                payload = [data[3 : 3 + data[2]] for t, data in frames if data[1] == 0x03]
                print(f"  попытка {attempt + 1}: кадров {len(frames)} | {described}")
                print(f"    значения: {[hexdump(p) for p in payload]}")
                time.sleep(0.3)
            print()
    finally:
        link.port.close()


if __name__ == "__main__":
    main()
