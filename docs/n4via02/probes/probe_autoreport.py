"""E19/E20: the auto-report frame format, its period, and switching it off.

Enables 0x00FA, listens passively (nothing is transmitted), prints every frame
with its timestamp, then writes zero back and proves the bus went quiet.

Usage: python probe_autoreport.py [COM6] --period 1 [--listen 8]
"""

from __future__ import annotations

import argparse
import statistics
import time

from probe import Link, crc16, frame, hexdump


def read_frame(link: Link, deadline: float, quiet_ms: float = 40.0) -> tuple[bytes, float]:
    """Collect bytes until the line stays quiet; return the frame and its start time."""
    started = None
    chunks = bytearray()
    last = time.perf_counter()
    while time.perf_counter() < deadline:
        waiting = link.port.in_waiting
        if waiting:
            if started is None:
                started = time.perf_counter()
            chunks += link.port.read(waiting)
            last = time.perf_counter()
        elif chunks and (time.perf_counter() - last) * 1000 >= quiet_ms:
            break
        else:
            time.sleep(0.002)
    return bytes(chunks), (started or time.perf_counter())


def split_frames(data: bytes) -> list[bytes]:
    """Split a run of back-to-back Modbus answers into frames.

    The auto-report sends two frames with almost no gap, so the quiet window
    merges them into one byte run; the length comes from the byte count field.
    """
    frames: list[bytes] = []
    offset = 0
    while offset + 4 <= len(data):
        function = data[offset + 1]
        count = data[offset + 2]
        if function & 0x80:
            length = 5
        elif function in (0x03, 0x04):
            length = 3 + count + 2
        elif function in (0x01, 0x02):
            length = 3 + count + 2
        else:
            length = len(data) - offset
        frames.append(data[offset : offset + length])
        offset += length
    if offset < len(data):
        frames.append(data[offset:])
    return frames


def listen(link: Link, seconds: float, label: str) -> list[tuple[float, bytes]]:
    print(f"\n--- {label}: passive listening for {seconds:.0f} s ---")
    link.port.reset_input_buffer()
    deadline = time.perf_counter() + seconds
    frames: list[tuple[float, bytes]] = []
    first = time.perf_counter()
    while time.perf_counter() < deadline:
        data, started = read_frame(link, deadline)
        if data:
            frames.append((started - first, data))
    for offset, data in frames:
        for part in split_frames(data):
            valid = len(part) >= 4 and crc16(part[:-2]).to_bytes(2, "little") == part[-2:]
            payload = part[3:-2] if len(part) >= 5 else b""
            words = [
                int.from_bytes(payload[index : index + 2], "big")
                for index in range(0, max(len(payload) - 1, 0), 2)
            ]
            print(
                f"  +{offset:6.3f} s  {hexdump(part):<32} len={len(part):2d} "
                f"crc={'ok' if valid else 'BAD'} words={words}"
            )
    print(f"  runs: {len(frames)}")
    if len(frames) > 1:
        gaps = [
            (frames[index][0] - frames[index - 1][0]) * 1000 for index in range(1, len(frames))
        ]
        print(
            f"  interval: min {min(gaps):.0f} / median {statistics.median(gaps):.0f} / "
            f"max {max(gaps):.0f} ms"
        )
    return frames


def poll_during_report(link: Link, unit: int, count: int) -> None:
    """E21: poll while the module is also sending its own frames."""
    print(f"\n--- polling {count} times while the auto-report is on ---")
    outcomes: dict[str, int] = {}
    for index in range(count):
        result = link.read_holding(0x0000, 2, unit=unit)
        code = result.exception_code()
        if result.error:
            key = result.error
        elif code is not None:
            key = f"exception {code:02X}"
        else:
            key = "ok"
        outcomes[key] = outcomes.get(key, 0) + 1
        if index < 3 or (index % 10 == 0):
            print(f"  poll {index:2d}: {key}")
    print(f"  outcomes: {outcomes}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--period", type=int, default=1, help="seconds, 1..255")
    parser.add_argument("--listen", type=float, default=8.0)
    parser.add_argument("--off-listen", type=float, default=5.0)
    parser.add_argument("--poll", type=int, default=0, help="also poll N times (E21)")
    parser.add_argument(
        "--wrong-frame",
        action="store_true",
        help="send the manual's misprinted disable frame (0x0006) and report the answer",
    )
    parser.add_argument(
        "--no-off",
        action="store_true",
        help="leave the auto-report on (default is to switch it off and verify)",
    )
    args = parser.parse_args()

    link = Link(args.port, 9600, "N", timeout=0.5)
    unit = args.unit
    try:
        print(f"port {args.port} unit={unit} 9600 8N1")

        before = link.read_holding(0x00FA, 1, unit=unit)
        print(f"auto report before: {before.registers()}")

        request = frame(bytes((unit, 0x06)) + (0x00FA).to_bytes(2, "big") + args.period.to_bytes(2, "big"))
        link.port.reset_input_buffer()
        link.port.write(request)
        link.port.flush()
        time.sleep(0.2)
        echo = link.port.read(link.port.in_waiting)
        print(f"enable {args.period} s: req {hexdump(request)} rsp {hexdump(echo) or '<none>'}")
        print(f"read back: {link.read_holding(0x00FA, 1, unit=unit).registers()}")

        listen(link, args.listen, f"period {args.period} s")

        if args.poll:
            poll_during_report(link, unit, args.poll)

        if args.wrong_frame:
            # The manual prints 0x0006 where the CRC belongs to 0x00FA; send it as printed.
            misprinted = bytes.fromhex("010600060000A9FB")
            link.port.reset_input_buffer()
            link.port.write(misprinted)
            link.port.flush()
            time.sleep(0.3)
            answer = link.port.read(link.port.in_waiting)
            print(f"\nmisprinted disable ({hexdump(misprinted)}) -> {hexdump(answer) or '<none>'}")
            print(f"  read back 0x00FA: {link.read_holding(0x00FA, 1, unit=unit).registers()}")
            listen(link, 3.0, "after the misprinted frame")

        if not args.no_off:
            off = link.read_holding(0x00FA, 1, unit=unit)
            off_request = frame(bytes((unit, 0x06)) + (0x00FA).to_bytes(2, "big") + (0).to_bytes(2, "big"))
            link.port.reset_input_buffer()
            link.port.write(off_request)
            link.port.flush()
            time.sleep(0.2)
            echo = link.port.read(link.port.in_waiting)
            print(
                f"\ndisable: req {hexdump(off_request)} rsp {hexdump(echo) or '<none>'} "
                f"(was {off.registers()})"
            )
            print(f"read back: {link.read_holding(0x00FA, 1, unit=unit).registers()}")
            listen(link, args.off_listen, "after disable")
    finally:
        link.close()


if __name__ == "__main__":
    main()
