"""Test interlocking modes with relay 5 wired to input IN5.

Relay 5 (coil 4) is the signal generator: closing it activates DI5. Everything else is read
from the DO mask, so the reaction of the module is visible without a human.
"""

from __future__ import annotations

import sys
import time

from probe import Link, hexdump
from probe2 import precise

UNIT = 1
GENERATOR = 4  # coil index of relay 5 / input IN5


def rw(link: Link, address: int) -> int | None:
    words = link.read_holding(address, 1).registers()
    return words[0] if words else None


def masks(link: Link) -> tuple[int, int]:
    do = rw(link, 0x0080) or 0
    di = rw(link, 0x0090) or 0
    return do, di


def show(link: Link, label: str) -> tuple[int, int]:
    do, di = masks(link)
    print(f"    {label:<28} DO=0x{do:04X} DI=0x{di:04X}")
    return do, di


def set_relays(link: Link, channels: list[int], on: bool) -> None:
    for channel in channels:
        value = b"\xff\x00" if on else b"\x00\x00"
        precise(link, bytes([UNIT, 0x05]) + channel.to_bytes(2, "big") + value)
        time.sleep(0.03)


def set_relation(link: Link, mode: int) -> None:
    rsp, _e, err = precise(link, bytes([UNIT, 0x06, 0x00, 0xFA, 0x00, mode]))
    print(f"  relation -> 0x{mode:04X}: {hexdump(rsp) if rsp else '-'} ({err or 'ok'})")


def pulse(link: Link, label: str = "") -> tuple[int, int]:
    print(f"  -- generator pulse {label} --")
    precise(link, bytes([UNIT, 0x05, 0x00, GENERATOR, 0xFF, 0x00]))
    time.sleep(0.15)
    state = show(link, "DI5 active (relay 5 closed)")
    precise(link, bytes([UNIT, 0x05, 0x00, GENERATOR, 0x00, 0x00]))
    time.sleep(0.15)
    show(link, "DI5 released (relay 5 open)")
    return state


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port)
    try:
        print("=== 0. Jumper check ===")
        set_relation(link, 0)
        set_relays(link, list(range(8)), False)
        show(link, "all relays off")
        precise(link, bytes([UNIT, 0x05, 0x00, GENERATOR, 0xFF, 0x00]))
        time.sleep(0.15)
        do, di = show(link, "relay 5 closed")
        precise(link, bytes([UNIT, 0x05, 0x00, GENERATOR, 0x00, 0x00]))
        time.sleep(0.15)
        show(link, "relay 5 opened")
        print(f"  jumper works: DI bit 4 follows relay 5 = {bool(di >> 4 & 1)}")

        print()
        print("=== 1. Mode 0x0002 (interlocking) ===")
        set_relation(link, 2)
        set_relays(link, [0, 1, 2, 3, 5, 6, 7], False)
        set_relays(link, [1, 2, 3, 5], True)
        show(link, "relays 2,3,4,6 on")
        pulse(link, "DI5")
        set_relays(link, [1], True)
        show(link, "relay 2 on again")
        pulse(link, "DI5 second time")

        print()
        print("=== 2. Mode 0x0004 (interlocking, 2 channels) ===")
        set_relation(link, 4)
        set_relays(link, list(range(8)), False)
        set_relays(link, [0, 1, 2, 3, 5, 6, 7], True)
        show(link, "all but relay 5 on")
        pulse(link, "DI5")
        set_relays(link, list(range(8)), False)
        set_relays(link, [5, 6, 7], True)
        show(link, "relays 6,7,8 on")
        pulse(link, "DI5 with 6,7,8 on")

        print()
        print("=== 3. Control: mode 0x0000 ===")
        set_relation(link, 0)
        set_relays(link, list(range(8)), False)
        set_relays(link, [1, 3, 5], True)
        show(link, "relays 2,4,6 on")
        pulse(link, "DI5")

        print()
        print("=== 4. Restore ===")
        set_relays(link, list(range(8)), False)
        precise(link, bytes([UNIT, 0x06, 0x00, 0xFB, 0x00, 0x00]))
        time.sleep(0.5)
        show(link, "after factory reset")
        print(f"  relation={rw(link, 0x00FA)} baud={rw(link, 0x00FE)} parity={rw(link, 0x00FF)} address={rw(link, 0x00FD)}")
    finally:
        link.close()


if __name__ == "__main__":
    main()
