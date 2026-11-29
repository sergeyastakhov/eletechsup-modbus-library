"""Watch what a DI pulse does to the relays in each input-output relation mode.

Samples the merged block 0x0080..0x0090 about 20 times a second, switches the relation mode
between windows, and prints every transition with its offset from the start of the window.
"""

from __future__ import annotations

import sys
import time

from probe import Link
from probe2 import precise

UNIT = 1
MODES = {0: "unrelated", 1: "self-locking", 3: "momentary", 5: "output = input"}
WINDOW_SECONDS = 12.0
SETTLE_SECONDS = 1.2


def read_block(link: Link) -> tuple[int, int]:
    response, _elapsed, error = precise(link, bytes([UNIT, 0x03, 0x00, 0x80, 0x00, 0x11]))
    if error:
        return -1, -1
    words = [int.from_bytes(response[3 + i : 5 + i], "big") for i in range(0, 34, 2)]
    return words[0], words[16]


def write_mode(link: Link, mode: int) -> None:
    precise(link, bytes([UNIT, 0x06, 0x00, 0xFA, 0x00, mode]))


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = Link(port)
    try:
        print("default relation:", link.read_holding(0x00FA).registers())
        for mode, label in MODES.items():
            write_mode(link, mode)
            time.sleep(SETTLE_SECONDS)
            print()
            print(f"=== mode 0x{mode:04X} ({label}), window {WINDOW_SECONDS:.0f} s ===")
            started = time.perf_counter()
            last_do, last_di = read_block(link)
            print(f"  t=0.000  DO=0x{max(last_do, 0):04X} DI=0x{max(last_di, 0):04X}")
            while True:
                now = time.perf_counter()
                elapsed = now - started
                if elapsed >= WINDOW_SECONDS:
                    break
                do_mask, di_mask = read_block(link)
                if do_mask < 0:
                    print(f"  t={elapsed:6.3f}  no answer")
                    continue
                if do_mask != last_do or di_mask != last_di:
                    print(f"  t={elapsed:6.3f}  DO=0x{do_mask:04X} DI=0x{di_mask:04X}")
                    last_do, last_di = do_mask, di_mask
        print()
        print("restoring factory defaults with the reset command")
        precise(link, bytes([UNIT, 0x06, 0x00, 0xFB, 0x00, 0x00]))
        time.sleep(0.4)
        print("  relation:", link.read_holding(0x00FA).registers(),
              "return_time:", link.read_holding(0x00FC).registers(),
              "auto_report:", link.read_holding(0x00F8).registers(),
              "DO:", link.read_holding(0x0080).registers(),
              "DI:", link.read_holding(0x0090).registers())
    finally:
        link.close()


if __name__ == "__main__":
    main()
