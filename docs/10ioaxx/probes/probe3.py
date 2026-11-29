"""Stress, coil-map and auto-report-interference probe for an Eletechsup 10IOAxx module."""

from __future__ import annotations

import sys
import time

from probe import Link, hexdump
from probe2 import precise


def stress(link: Link, body: bytes, count: int, gap_ms: float = 0.0) -> tuple[int, list[str]]:
    errors = 0
    samples: list[str] = []
    for _ in range(count):
        if gap_ms:
            time.sleep(gap_ms / 1000)
        response, _elapsed, error = precise(link, body)
        if error:
            errors += 1
            if len(samples) < 6:
                samples.append(f"{error}: {hexdump(response)}")
    return errors, samples


def dump(link: Link, label: str) -> None:
    mask_do = link.read_holding(0x0080).registers()
    mask_di = link.read_holding(0x0090).registers()
    coils = link.read_coils(0, 12)
    discrete = link.read_discrete(0, 12)
    print(f"  {label}: DO {mask_do} DI {mask_di} coils {coils.bits()[:12] if coils.bits() else None}"
          f" discrete {discrete.bits()[:12] if discrete.bits() else None}")


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port)
    try:
        print("=== 1. Long stress without auto-report, zero gap ===")
        body = bytes([1, 0x03, 0x00, 0x80, 0x00, 0x01])
        started = time.perf_counter()
        errors, samples = stress(link, body, 500)
        span = time.perf_counter() - started
        print(f"  500 requests, 0 ms gap: {errors} errors, {span / 500 * 1000:.1f} ms each")
        for line in samples:
            print("   ", line)

        print("=== 2. Coil space versus register mirror ===")
        dump(link, "idle")
        for channel in (0, 7):
            rsp, _elapsed, error = precise(link, bytes([1, 0x05, 0x00, channel, 0xFF, 0x00]))
            print(f"  FC05 coil {channel} ON: {hexdump(rsp)} ({error or 'ok'})")
            dump(link, f"after coil {channel} ON")
            rsp, _elapsed, error = precise(link, bytes([1, 0x05, 0x00, channel, 0x00, 0x00]))
            print(f"  FC05 coil {channel} OFF: {hexdump(rsp)} ({error or 'ok'})")
            dump(link, f"after coil {channel} OFF")

        print("=== 3. FC15 (write multiple coils) then both maps ===")
        # 0x0F: address 0, quantity 1, byte count 1, value 0x01 (relay 1 on)
        rsp, _elapsed, error = precise(link, bytes([1, 0x0F, 0x00, 0x00, 0x00, 0x01, 0x01, 0x01]))
        print(f"  FC15 coil 0 ON: {hexdump(rsp)} ({error or 'ok'})")
        dump(link, "after FC15 ON")
        rsp, _elapsed, error = precise(link, bytes([1, 0x0F, 0x00, 0x00, 0x00, 0x01, 0x01, 0x00]))
        print(f"  FC15 coil 0 OFF: {hexdump(rsp)} ({error or 'ok'})")
        dump(link, "after FC15 OFF")

        print("=== 4. Single coil reads after a write ===")
        precise(link, bytes([1, 0x05, 0x00, 0x07, 0xFF, 0x00]))
        print("  coil 7 count 1:", link.read_coils(7, 1).bits())
        print("  coil 0 count 8:", link.read_coils(0, 8).bits())
        print("  coil 0 count 12:", link.read_coils(0, 12).bits())
        print("  mask 0x0080:", link.read_holding(0x0080).registers())
        rsp, _elapsed, error = precise(link, bytes([1, 0x05, 0x00, 0x07, 0x00, 0x00]))
        print(f"  restored coil 7 OFF: {hexdump(rsp)} ({error or 'ok'})")

        print("=== 5. Polling with auto-report enabled ===")
        precise(link, bytes([1, 0x06, 0x00, 0xF8, 0x00, 0x01]))
        print("  auto-report on, read back:", link.read_holding(0x00F8).registers())
        for gap_ms in (0, 100):
            errors, samples = stress(link, body, 50, gap_ms)
            print(f"  gap {gap_ms:>3} ms with auto-report: {errors}/50 errors")
            for line in samples:
                print("   ", line)
        # Read a register while the report is arriving.
        link.port.reset_input_buffer()
        time.sleep(0.4)
        print("  buffered bytes before request:", link.port.in_waiting)
        print("  read 0x00F8 while reporting:", link.read_holding(0x00F8).registers(), link.read_holding(0x00F8).error)
        precise(link, bytes([1, 0x06, 0x00, 0xF8, 0x00, 0x00]))
        print("  auto-report off, read back:", link.read_holding(0x00F8).registers())
    finally:
        link.close()


if __name__ == "__main__":
    main()
