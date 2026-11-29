"""Try to drive the DI side from software: is register 0x0090 writable, and does it feed the logic?"""

from __future__ import annotations

import sys
import time

from probe import Link, hexdump
from probe2 import precise

UNIT = 1


def read_word(link: Link, address: int) -> int | None:
    words = link.read_holding(address, 1).registers()
    return words[0] if words else None


def write_word(link: Link, address: int, value: int) -> str:
    rsp, _elapsed, error = precise(
        link, bytes([UNIT, 0x06]) + address.to_bytes(2, "big") + value.to_bytes(2, "big")
    )
    return f"{hexdump(rsp) if rsp else '-'} ({error or 'ok'})"


def state(link: Link) -> str:
    return (
        f"relation={read_word(link, 0x00FA)} DO=0x{(read_word(link, 0x0080) or 0):04X} "
        f"DI_reg=0x{(read_word(link, 0x0090) or 0):04X} "
        f"FC02={hexdump(link.read_discrete(0, 12).response)}"
    )


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port)
    try:
        print("=== 1. Is 0x0090 writable? ===")
        print("  before:", state(link))
        print("  write 0x0090 = 1:", write_word(link, 0x0090, 1))
        time.sleep(0.1)
        print("  after 0.1 s:", state(link))
        time.sleep(0.5)
        print("  after 0.6 s:", state(link))
        print("  write 0x0090 = 0:", write_word(link, 0x0090, 0))
        print("  after:", state(link))

        print()
        print("=== 2. Same for the coil/discrete space ===")
        rsp, _elapsed, error = precise(link, bytes([UNIT, 0x05, 0x00, 0x08, 0xFF, 0x00]))
        print(f"  FC05 coil 8 ON: {hexdump(rsp) if rsp else '-'} ({error or 'ok'})")
        print("  ", state(link))
        rsp, _elapsed, error = precise(link, bytes([UNIT, 0x05, 0x00, 0x08, 0x00, 0x00]))
        print(f"  FC05 coil 8 OFF: {hexdump(rsp) if rsp else '-'} ({error or 'ok'})")

        print()
        print("=== 3. Relation logic driven by a register write ===")
        for mode in (2, 4, 1, 3, 5):
            print(f"  -- relation 0x{mode:04X} --")
            print("  set relation:", write_word(link, 0x00FA, mode))
            print("   ", state(link))
            print("  write DI=1:", write_word(link, 0x0090, 1))
            for delay in (0.05, 0.2, 0.6):
                time.sleep(delay)
                print(f"    +{delay*1000:.0f} ms:", state(link))
            print("  write DI=0:", write_word(link, 0x0090, 0))
            time.sleep(0.2)
            print("    after DI=0:", state(link))

        print()
        print("=== 4. Reset to factory defaults ===")
        print("  reset:", write_word(link, 0x00FB, 0))
        time.sleep(0.5)
        print("  final:", state(link), "baud", read_word(link, 0x00FE), "parity", read_word(link, 0x00FF))
    finally:
        link.close()


if __name__ == "__main__":
    main()
