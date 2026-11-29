"""Raw traffic dump for one unit: every byte with its inter-byte gap."""

from __future__ import annotations

import sys
import time

from probe import crc16, frame, hexdump


def dump(link, body: bytes, label: str, window: float = 0.6) -> None:
    request = frame(body)
    link.port.reset_input_buffer()
    started = time.perf_counter()
    link.port.write(request)
    link.port.flush()
    chunks: list[tuple[float, bytes]] = []
    last = started
    while time.perf_counter() - started < window:
        waiting = link.port.in_waiting
        if waiting:
            data = link.port.read(waiting)
            now = time.perf_counter()
            chunks.append((now - started, data))
            last = now
        else:
            time.sleep(0.002)
    print(f"  {label}: запрос {hexdump(request)}")
    if not chunks:
        print("    ответа нет")
        return
    for offset, data in chunks:
        gap = ""
        print(f"    +{offset * 1000:7.1f} мс  {hexdump(data)}  ({len(data)} байт)")
    total = b"".join(data for _offset, data in chunks)
    print(f"    всего {len(total)} байт за {(chunks[-1][0]) * 1000:.0f} мс, crc ок: "
          f"{len(total) >= 4 and total[-2:] == crc16(total[:-2]).to_bytes(2, 'little')}")


def main() -> None:
    import serial

    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    unit = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    link = type("L", (), {})()
    link.port = serial.Serial(port, baudrate=9600, bytesize=8, parity="N", stopbits=1, timeout=0.6)
    try:
        print(f"=== адрес {unit} ===")
        dump(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]), "чтение 0x00F7")
        dump(link, bytes([unit, 0x06, 0x00, 0xFC, 0x00, 0x05]), "запись 0x00FC = 5")
        dump(link, bytes([unit, 0x03, 0x00, 0xFC, 0x00, 0x01]), "чтение 0x00FC")
        dump(link, bytes([unit, 0x03, 0x00, 0x80, 0x00, 0x01]), "чтение 0x0080")
        time.sleep(0.3)
        link.port.reset_input_buffer()
        time.sleep(0.5)
        leftover = link.port.in_waiting
        print(f"  байт в буфере после паузы: {leftover}")
    finally:
        link.port.close()


if __name__ == "__main__":
    main()
