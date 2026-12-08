"""Where do the 28 ms come from: the module, or the USB-RS485 adapter?

The scope's decoder shows the module answering about 1.7 ms after the end of the
request, and the whole exchange on the wire lasting about 17.5 ms. The host, however,
sees an answer after roughly 28 ms (E01, E22). This measures the host side directly:
the frame is written, then the port is polled every 0.2 ms, so the arrival of the first
byte and of the last byte are both known to a fraction of a millisecond.

Comparing the two gives the adapter's own delay - a USB serial bridge holds received
bytes until its latency timer expires, which is typically 16 ms.

Usage: python probe_adapter_latency.py COM6 --frames 20
"""

from __future__ import annotations

import argparse
import statistics
import time

from probe import Link, crc16, hexdump

# On the wire, 8N1 at 9600: 10 bits per byte.
BYTE_TIME_MS = 10 / 9600 * 1000


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--frames", type=int, default=20)
    parser.add_argument("--pause", type=float, default=0.15, help="between frames, s")
    parser.add_argument("--timeout", type=float, default=1.0)
    args = parser.parse_args()

    body = bytes((args.unit, 0x03, 0x00, 0x00, 0x00, 0x02))
    request = body + crc16(body).to_bytes(2, "little")
    print(f"request: {hexdump(request)} ({len(request)} bytes, {len(request) * BYTE_TIME_MS:.2f} ms on the wire)")

    link = Link(args.port, 9600, "N", timeout=args.timeout)
    firsts: list[float] = []
    lasts: list[float] = []
    lengths: list[int] = []
    try:
        time.sleep(0.3)
        for index in range(args.frames):
            link.port.reset_input_buffer()
            started = time.perf_counter()
            link.port.write(request)
            link.port.flush()
            first: float | None = None
            received = bytearray()
            last_change = started
            while time.perf_counter() - started < args.timeout:
                waiting = link.port.in_waiting
                if waiting:
                    received += link.port.read(waiting)
                    now = time.perf_counter()
                    if first is None:
                        first = now
                    last_change = now
                elif received and (time.perf_counter() - last_change) * 1000 > 5:
                    break
                else:
                    time.sleep(0.0002)
            if first is None:
                print(f"  frame {index + 1}: no answer")
            else:
                firsts.append((first - started) * 1000)
                lasts.append((time.perf_counter() - started) * 1000)
                lengths.append(len(received))
            time.sleep(args.pause)

        if not firsts:
            print("no answers at all: check power and the bus")
            raise SystemExit(3)

        def report(title: str, values: list[float]) -> None:
            ordered = sorted(values)
            print(
                f"{title}: min {ordered[0]:.2f} ms, median {statistics.median(values):.2f} ms, "
                f"max {ordered[-1]:.2f} ms (n={len(values)})"
            )

        print()
        report("first byte at the host", firsts)
        report("last byte at the host", lasts)
        print(f"answer length: {sorted(set(lengths))} bytes, "
              f"that is {statistics.median(lengths) * BYTE_TIME_MS:.2f} ms on the wire")

        request_ms = len(request) * BYTE_TIME_MS
        answer_ms = statistics.median(lengths) * BYTE_TIME_MS
        turnaround_ms = statistics.median(firsts) - request_ms - answer_ms
        print()
        print(f"on the wire the host would see the answer at about {request_ms:.2f} ms "
              f"(request) + turnaround; the answer itself takes {answer_ms:.2f} ms")
        print(f"measured: first byte at {statistics.median(firsts):.2f} ms, "
              f"so the adapter plus the module add {statistics.median(firsts) - request_ms:.2f} ms")
        print(f"last byte at {statistics.median(lasts):.2f} ms against "
              f"{request_ms + 1.7 + answer_ms:.2f} ms expected on the wire")
        print("the difference between the two is the delay the host sees but the wire does not")
    finally:
        link.close()


if __name__ == "__main__":
    main()
