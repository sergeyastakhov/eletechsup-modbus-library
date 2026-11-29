"""Map which units answer which address: sweep 1..8 and show every valid frame."""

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
    while time.perf_counter() - started < window:
        waiting = link.port.in_waiting
        if waiting:
            buffer += link.port.read(waiting)
            stamps.append(time.perf_counter() - started)
        else:
            time.sleep(0.002)
            if buffer and (time.perf_counter() - started) - stamps[-1] > 0.04:
                break
    frames: list[tuple[float, bytes]] = []
    index = 0
    while index < len(buffer) - 3:
        function = buffer[index + 1]
        if function & 0x80:
            length = 5
        elif function in (0x03, 0x04, 0x01, 0x02):
            length = 3 + buffer[index + 2] + 2
        elif function in (0x05, 0x06):
            length = 8
        else:
            index += 1
            continue
        chunk = bytes(buffer[index : index + length])
        if len(chunk) == length and chunk[-2:] == crc16(chunk[:-2]).to_bytes(2, "little"):
            frames.append((stamps[min(index, len(stamps) - 1)] * 1000, chunk))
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
        for unit in range(1, 9):
            rows = []
            for _attempt in range(2):
                frames = collect(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]), 1.2)
                rows.append(frames)
                time.sleep(0.2)
            print(f"адрес {unit}:")
            for attempt, frames in enumerate(rows, 1):
                if not frames:
                    print(f"  попытка {attempt}: ответа нет")
                    continue
                parts = [f"+{t:.0f}мс unit={data[0]} value=0x{int.from_bytes(data[3:5], 'big'):04X}"
                         for t, data in frames]
                print(f"  попытка {attempt}: " + " | ".join(parts))
    finally:
        link.port.close()


if __name__ == "__main__":
    main()
