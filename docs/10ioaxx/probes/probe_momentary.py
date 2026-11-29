"""Measure momentary (0x0003) timing with the jumper relay 5 -> IN4.

Relay 5 (coil 4) drives input 4, and the module answers by driving relay 4 (bit 3), so the
generated pulse and the observed relay are different channels and do not interfere.
"""

from __future__ import annotations

import sys
import time

from probe import Link, hexdump
from probe2 import precise

UNIT = 1
GENERATOR = 4  # relay 5
TARGET_BIT = 3  # relay 4 / input 4
POLL = bytes([UNIT, 0x03, 0x00, 0x80, 0x00, 0x01])


def rw(link: Link, address: int) -> int | None:
    words = link.read_holding(address, 1).registers()
    return words[0] if words else None


def write_relay(link: Link, channel: int, on: bool) -> None:
    value = b"\xff\x00" if on else b"\x00\x00"
    precise(link, bytes([UNIT, 0x05]) + channel.to_bytes(2, "big") + value)


def read_do(link: Link) -> int:
    response, _elapsed, error = precise(link, POLL)
    if error or len(response) < 5:
        return -1
    return int.from_bytes(response[3:5], "big")


def run_cycle(link: Link, hold_ms: int) -> None:
    """Close the generator for hold_ms, then watch the target relay for 3 s."""
    write_relay(link, TARGET_BIT, False)
    write_relay(link, GENERATOR, False)
    time.sleep(0.3)

    schedule = [(0.30, "close"), (0.30 + hold_ms / 1000, "open")]
    deadline = 0.30 + hold_ms / 1000 + 3.0
    started = time.perf_counter()
    events: list[tuple[float, str]] = []
    samples: list[tuple[float, int]] = []
    index = 0
    last = read_do(link)
    while True:
        now = time.perf_counter() - started
        if index < len(schedule) and now >= schedule[index][0]:
            action = schedule[index][1]
            write_relay(link, GENERATOR, action == "close")
            events.append((time.perf_counter() - started, action))
            index += 1
            continue
        if now > deadline:
            break
        mask = read_do(link)
        if mask >= 0:
            samples.append((time.perf_counter() - started, mask))
            last = mask

    close_at = next((t for t, a in events if a == "close"), None)
    open_at = next((t for t, a in events if a == "open"), None)
    transitions: list[tuple[float, int]] = []
    previous = 0
    for t, mask in samples:
        bit = mask >> TARGET_BIT & 1
        if bit != previous:
            transitions.append((t, bit))
            previous = bit
    rise = next((t for t, bit in transitions if bit == 1), None)
    fall = next((t for t, bit in transitions if bit == 0 and rise is not None and t > rise), None)
    parts = [f"hold {hold_ms:>4} ms"]
    if close_at is not None and rise is not None:
        parts.append(f"rise +{(rise - close_at) * 1000:5.0f} ms")
    if open_at is not None and fall is not None:
        parts.append(f"fall {(fall - open_at) * 1000:5.0f} ms after release")
        if rise is not None:
            parts.append(f"total on {(fall - rise) * 1000:5.0f} ms")
    if rise is None:
        parts.append("relay never turned on")
    print("  " + ", ".join(parts) + f"   transitions={[(round(t - started, 2), b) for t, b in transitions]}")


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port)
    try:
        print("=== jumper check: relay 5 -> input 4 ===")
        write_relay(link, GENERATOR, False)
        time.sleep(0.1)
        print("  DI mask idle:", rw(link, 0x0090))
        write_relay(link, GENERATOR, True)
        time.sleep(0.2)
        print("  DI mask with relay 5 closed:", rw(link, 0x0090), "(bit 3 expected)")
        write_relay(link, GENERATOR, False)
        time.sleep(0.1)
        print("  DI mask again:", rw(link, 0x0090))

        print()
        print("=== mode 0x0003 (momentary) ===")
        rsp, _e, err = precise(link, bytes([UNIT, 0x06, 0x00, 0xFA, 0x00, 0x03]))
        print("  relation -> 3:", hexdump(rsp) if rsp else "-", err or "ok")
        for hold in (30, 60, 100, 200, 500, 1000, 2000, 3000):
            run_cycle(link, hold)

        print()
        print("=== retrigger: two 60 ms pulses 200 ms apart ===")
        write_relay(link, TARGET_BIT, False)
        write_relay(link, GENERATOR, False)
        time.sleep(0.3)
        started = time.perf_counter()
        samples: list[tuple[float, int]] = []
        actions = [(0.30, True), (0.36, False), (0.56, True), (0.62, False)]
        index = 0
        deadline = 4.0
        while True:
            now = time.perf_counter() - started
            if index < len(actions) and now >= actions[index][0]:
                write_relay(link, GENERATOR, actions[index][1])
                index += 1
                continue
            if now > deadline:
                break
            mask = read_do(link)
            if mask >= 0:
                samples.append((time.perf_counter() - started, mask))
        transitions = []
        previous = 0
        for t, mask in samples:
            bit = mask >> TARGET_BIT & 1
            if bit != previous:
                transitions.append((round(t, 3), bit))
                previous = bit
        print("  target relay transitions:", transitions)

        print()
        print("=== restore ===")
        write_relay(link, GENERATOR, False)
        write_relay(link, TARGET_BIT, False)
        precise(link, bytes([UNIT, 0x06, 0x00, 0xFB, 0x00, 0x00]))
        time.sleep(0.5)
        print("  relation:", rw(link, 0x00FA), "DO:", rw(link, 0x0080), "DI:", rw(link, 0x0090),
              "baud:", rw(link, 0x00FE), "parity:", rw(link, 0x00FF), "address:", rw(link, 0x00FD))
    finally:
        link.close()


if __name__ == "__main__":
    main()
