"""Confirm the momentary one-shot model: retrigger per rising edge, minimum pulse width."""

from __future__ import annotations

import sys
import time

from probe import Link, hexdump
from probe2 import precise

UNIT = 1
GENERATOR = 4  # relay 5
TARGET_BIT = 3  # relay 4
POLL = bytes([UNIT, 0x03, 0x00, 0x80, 0x00, 0x01])


def write_relay(link: Link, channel: int, on: bool) -> None:
    value = b"\xff\x00" if on else b"\x00\x00"
    precise(link, bytes([UNIT, 0x05]) + channel.to_bytes(2, "big") + value)


def read_do(link: Link) -> int:
    response, _elapsed, error = precise(link, POLL)
    if error or len(response) < 5:
        return -1
    return int.from_bytes(response[3:5], "big")


def run(link: Link, actions: list[tuple[float, bool]], duration: float) -> list[tuple[float, int]]:
    write_relay(link, TARGET_BIT, False)
    write_relay(link, GENERATOR, False)
    time.sleep(0.4)
    started = time.perf_counter()
    transitions: list[tuple[float, int]] = []
    previous = 0
    index = 0
    while True:
        now = time.perf_counter() - started
        if index < len(actions) and now >= actions[index][0]:
            write_relay(link, GENERATOR, actions[index][1])
            index += 1
            continue
        if now > duration:
            break
        mask = read_do(link)
        if mask < 0:
            continue
        bit = mask >> TARGET_BIT & 1
        if bit != previous:
            transitions.append((round(time.perf_counter() - started, 3), bit))
            previous = bit
    return transitions


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port)
    try:
        rsp, _e, err = precise(link, bytes([UNIT, 0x06, 0x00, 0xFA, 0x00, 0x03]))
        print("relation -> 3:", hexdump(rsp) if rsp else "-", err or "ok")

        print("\n=== two pulses 600 ms apart (should be two separate pulses) ===")
        print("  ", run(link, [(0.30, True), (0.36, False), (0.90, True), (0.96, False)], 2.6))

        print("\n=== two pulses 200 ms apart (should merge into one) ===")
        print("  ", run(link, [(0.30, True), (0.36, False), (0.56, True), (0.62, False)], 2.2))

        print("\n=== minimum pulse width ===")
        for hold in (10, 20, 30, 40, 50, 80):
            transitions = run(link, [(0.30, True), (0.30 + hold / 1000, False)], 1.6)
            on = [t for t, bit in transitions if bit == 1]
            print(f"  hold {hold:>3} ms -> transitions {transitions} {'ON' if on else 'MISSED'}")

        print("\n=== restore ===")
        write_relay(link, GENERATOR, False)
        write_relay(link, TARGET_BIT, False)
        precise(link, bytes([UNIT, 0x06, 0x00, 0xFB, 0x00, 0x00]))
        time.sleep(0.5)
        words = link.read_holding(0x00FA, 1).registers()
        print("  relation:", words, "DO:", link.read_holding(0x0080).registers(),
              "DI:", link.read_holding(0x0090).registers())
    finally:
        link.close()


if __name__ == "__main__":
    main()
