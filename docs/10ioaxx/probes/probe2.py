"""Timing, pacing and write-behaviour probe for an Eletechsup 10IOAxx module.

Writes only reversible values: relay 8 state, relation mode, and the address register
written with the value it already holds.
"""

from __future__ import annotations

import statistics
import sys
import time

from probe import Link, hexdump


def precise(link: Link, body: bytes) -> tuple[bytes, float, str | None]:
    """Send one request and read exactly the response the function code implies."""
    from probe import crc16, frame

    request = frame(body)
    time.sleep(0.005)
    link.port.reset_input_buffer()
    started = time.perf_counter()
    link.port.write(request)
    link.port.flush()

    first = link.port.read(1)
    if not first:
        return b"", (time.perf_counter() - started) * 1000, "no answer"
    head = first + link.port.read(2)
    if len(head) < 3:
        return head, (time.perf_counter() - started) * 1000, "short frame"
    function = head[1]
    if function & 0x80:
        rest = link.port.read(2)
        response = head + rest
    elif function in (0x03, 0x04):
        payload = link.port.read(head[2] + 2)
        response = head + payload
    elif function in (0x01, 0x02):
        payload = link.port.read(head[2] + 2)
        response = head + payload
    else:  # echo of a write
        response = head + link.port.read(5)
    elapsed = (time.perf_counter() - started) * 1000
    if len(response) < 5:
        return response, elapsed, "short frame"
    if response[-2:] != crc16(response[:-2]).to_bytes(2, "little"):
        return response, elapsed, "bad crc"
    return response, elapsed, None


def section(title: str) -> None:
    print()
    print(f"=== {title} ===")


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port)
    try:
        section("A. Response time, one request at a time")
        for label, body in (
            ("0x00F7 x1", bytes([1, 0x03, 0x00, 0xF7, 0x00, 0x01])),
            ("0x0080 x1", bytes([1, 0x03, 0x00, 0x80, 0x00, 0x01])),
            ("0x0080 x17", bytes([1, 0x03, 0x00, 0x80, 0x00, 0x11])),
            ("0x00F7 x9", bytes([1, 0x03, 0x00, 0xF7, 0x00, 0x09])),
        ):
            samples = []
            errors = 0
            for _ in range(15):
                _rsp, elapsed, error = precise(link, body)
                if error:
                    errors += 1
                else:
                    samples.append(elapsed)
                time.sleep(0.15)
            print(
                f"  {label:>11}: min {min(samples):6.1f}  median {statistics.median(samples):6.1f}"
                f"  max {max(samples):6.1f} ms, errors {errors}"
            )

        section("B. Back-to-back requests: failure rate by inter-frame gap")
        alternating = (
            bytes([1, 0x03, 0x00, 0x80, 0x00, 0x01]),
            bytes([1, 0x03, 0x00, 0x90, 0x00, 0x01]),
        )
        for gap_ms in (0, 2, 5, 10, 15, 20, 30, 50, 100):
            errors = 0
            total = 60
            started = time.perf_counter()
            for index in range(total):
                if gap_ms:
                    time.sleep(gap_ms / 1000)
                _rsp, _elapsed, error = precise(link, alternating[index % 2])
                if error:
                    errors += 1
            span = time.perf_counter() - started
            print(
                f"  gap {gap_ms:>3} ms: {errors:>2}/{total} failed,"
                f" {span / total * 1000:6.1f} ms per request"
            )

        section("B2. Back-to-back merged read (0x0080 x17)")
        for gap_ms in (0, 10, 50):
            errors = 0
            total = 40
            for _ in range(total):
                if gap_ms:
                    time.sleep(gap_ms / 1000)
                _rsp, _elapsed, error = precise(link, bytes([1, 0x03, 0x00, 0x80, 0x00, 0x11]))
                if error:
                    errors += 1
            print(f"  gap {gap_ms:>3} ms: {errors:>2}/{total} failed")

        section("C. Relay write: FC05, mirror update, coils")
        print("  before:", link.read_holding(0x0080).registers(), link.read_coils(0, 12).bits()[:12])
        rsp, elapsed, error = precise(link, bytes([1, 0x05, 0x00, 0x07, 0xFF, 0x00]))  # relay 8 on
        print(f"  FC05 relay 8 ON  -> {hexdump(rsp)} ({error or 'ok'}, {elapsed:.1f} ms)")
        for wait_ms in (0, 0, 0, 5, 20, 50, 100):
            if wait_ms:
                time.sleep(wait_ms / 1000)
            mask = link.read_holding(0x0080).registers()
            coils = link.read_coils(0, 12)
            print(f"    after +{wait_ms:>3} ms: mask {mask} coils8 {coils.bits()[7] if coils.bits() else None}")
        rsp, elapsed, error = precise(link, bytes([1, 0x05, 0x00, 0x07, 0x00, 0x00]))  # relay 8 off
        print(f"  FC05 relay 8 OFF -> {hexdump(rsp)} ({error or 'ok'}, {elapsed:.1f} ms)")
        print("  after:", link.read_holding(0x0080).registers(), link.read_coils(0, 12).bits()[:12])

        section("D. Relation register 0x00FA: immediate effect and readback")
        original = link.read_holding(0x00FA).registers()[0]
        print(f"  original relation = {original}")
        rsp, elapsed, error = precise(link, bytes([1, 0x06, 0x00, 0xFA, 0x00, 0x00]))
        print(f"  write 0 -> {hexdump(rsp)} ({error or 'ok'}, {elapsed:.1f} ms)")
        print("  read back immediately:", link.read_holding(0x00FA).registers())
        print("  full block relation:", link.read_holding(0x00F7, 9).registers()[3])
        rsp, elapsed, error = precise(
            link, bytes([1, 0x06, 0x00, 0xFA]) + original.to_bytes(2, "big")
        )
        print(f"  restore {original} -> {hexdump(rsp)} ({error or 'ok'})")
        print("  read back:", link.read_holding(0x00FA).registers())

        section("E. Address register 0x00FD: writable or read-only")
        print("  address now:", link.read_holding(0x00FD).registers())
        rsp, elapsed, error = precise(link, bytes([1, 0x06, 0x00, 0xFD, 0x00, 0x01]))
        print(f"  write 1 (same value) -> {hexdump(rsp) if rsp else '-'} ({error or 'ok'})")
        print("  address after:", link.read_holding(0x00FD).registers())

        section("F. Auto-report 0x00F8: enable for 2 s, listen, disable")
        print("  auto_report now:", link.read_holding(0x00F8).registers())
        rsp, _elapsed, error = precise(link, bytes([1, 0x06, 0x00, 0xF8, 0x00, 0x01]))
        print(f"  write 1 -> {hexdump(rsp) if rsp else '-'} ({error or 'ok'})")
        print("  read back:", link.read_holding(0x00F8).registers())
        link.port.reset_input_buffer()
        deadline = time.time() + 3.0
        frames = []
        while time.time() < deadline:
            waiting = link.port.in_waiting
            if waiting:
                frames.append(link.port.read(waiting))
            else:
                time.sleep(0.02)
        print(f"  unsolicited chunks over 3 s: {len(frames)}")
        for chunk in frames[:6]:
            print("   ", hexdump(chunk))
        rsp, _elapsed, error = precise(link, bytes([1, 0x06, 0x00, 0xF8, 0x00, 0x00]))
        print(f"  disable -> {hexdump(rsp) if rsp else '-'} ({error or 'ok'})")
        print("  read back:", link.read_holding(0x00F8).registers())
        link.port.reset_input_buffer()
        time.sleep(2.5)
        print("  unsolicited chunks after disabling:", link.port.in_waiting)
    finally:
        link.close()


if __name__ == "__main__":
    main()
