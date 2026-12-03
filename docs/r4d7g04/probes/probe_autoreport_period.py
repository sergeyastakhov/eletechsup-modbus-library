"""Auto-report period of the R4D7G04 for several 0x00F8 values.

The module sends an unsolicited FC03 answer every period; the script listens
passively and reports the intervals. The register is restored to 0 at the end.

Usage: python probe_autoreport_period.py [COM6]
"""

from __future__ import annotations

import time

from probe import Link, hexdump


def listen(link: Link, seconds: float) -> list[tuple[float, bytes]]:
    frames: list[tuple[float, bytes]] = []
    buffer = bytearray()
    last_at = 0.0
    started = time.perf_counter()
    while time.perf_counter() - started < seconds:
        waiting = link.port.in_waiting
        if waiting:
            buffer += link.port.read(waiting)
            now = time.perf_counter() - started
            if buffer[:2] == b"\x01\x03" and len(buffer) >= 5:
                length = 5 + buffer[2]
                if len(buffer) >= length:
                    frames.append((now * 1000, bytes(buffer[:length])))
                    del buffer[:length]
                    last_at = now * 1000
        else:
            time.sleep(0.01)
    return frames


def main() -> None:
    link = Link("COM6")
    try:
        for value in (1, 2, 3, 5):
            link.write_register(0x00F8, value)
            time.sleep(0.2)
            link.port.reset_input_buffer()
            frames = listen(link, max(6.0, value * 2.5))
            intervals = [round(frames[i + 1][0] - frames[i][0]) for i in range(len(frames) - 1)]
            print(f"0x00F8={value}: {len(frames)} frames, intervals {intervals} ms")
            if frames:
                print(f"  first frame {hexdump(frames[0][1])}, last {hexdump(frames[-1][1])}")
        link.write_register(0x00F8, 0)
        time.sleep(0.2)
        print("restored 0x00F8", link.read_holding(0x00F8, 1).registers())
    finally:
        link.close()


if __name__ == "__main__":
    main()
