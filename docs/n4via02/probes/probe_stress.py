"""E29: how the bus behaves under load and with bad frames.

Four conditions, counted by outcome: a paced series, an unpaced series, frames
to an absent address and a frame with a broken CRC.
"""

from __future__ import annotations

import argparse
import time
from collections import Counter

from probe import Link, frame, hexdump


def run(link: Link, unit: int, count: int, gap_ms: float, label: str) -> Counter[str]:
    previous_gap = link.gap_ms
    link.gap_ms = gap_ms
    outcomes: Counter[str] = Counter()
    try:
        for _ in range(count):
            result = link.read_holding(0x0000, 2, unit=unit)
            code = result.exception_code()
            if result.error:
                outcomes[result.error] += 1
            elif code is not None:
                outcomes[f"exception {code:02X}"] += 1
            else:
                outcomes["ok"] += 1
    finally:
        link.gap_ms = previous_gap
    print(f"{label:<42} {dict(outcomes)}")
    return outcomes


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--paced", type=int, default=500)
    parser.add_argument("--unpaced", type=int, default=100)
    parser.add_argument("--absent", type=int, default=50)
    args = parser.parse_args()

    link = Link(args.port, 9600, "N", timeout=0.3)
    try:
        print(f"port {args.port} unit={args.unit}")
        run(link, args.unit, args.paced, 5.0, f"{args.paced} frames, gap 5 ms")
        run(link, args.unit, args.unpaced, 0.0, f"{args.unpaced} frames, gap 0 ms")
        run(link, args.unit + 2, args.absent, 5.0, f"{args.absent} frames to absent unit {args.unit + 2}")

        print("\nframe with a broken CRC:")
        body = bytes((args.unit, 0x03, 0x00, 0x00, 0x00, 0x01))
        broken = bytearray(frame(body))
        broken[-1] ^= 0xFF
        link.port.reset_input_buffer()
        link.port.write(bytes(broken))
        link.port.flush()
        time.sleep(0.2)  # the module needs a moment before it answers again
        answer = link.port.read(link.port.in_waiting) if link.port.in_waiting else b""
        print(f"  sent {hexdump(bytes(broken))} -> {hexdump(answer) or '<none>'}")
        print(f"  module still answers: {link.read_holding(0x0000, 1, unit=args.unit).error or 'yes'}")
    finally:
        link.close()


if __name__ == "__main__":
    main()
