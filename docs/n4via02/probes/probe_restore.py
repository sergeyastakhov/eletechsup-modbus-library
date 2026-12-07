"""Recovery: find the module whatever its link settings are, then bring it back.

Tries every speed and parity the module supports, reports where it answered, and
with ``--force`` writes the known-good state back: address 1, 9600, no parity,
auto-report off, response delay 0. It never touches the calibration.

Usage:
  python probe_restore.py COM6                 # only look
  python probe_restore.py COM6 --force         # look and set 9600 8N1, address 1
"""

from __future__ import annotations

import argparse

from probe import BAUD_CODES, Link

SPEEDS = (1200, 2400, 4800, 9600, 19200, 38400, 57600, 115200)
PARITIES = ("N", "E", "O")
CODES = {value: code for code, value in BAUD_CODES.items() if isinstance(value, int)}


def find(port: str, unit: int, timeout: float) -> tuple[int, str, list[int]] | None:
    for baud in SPEEDS:
        for parity in PARITIES:
            try:
                link = Link(port, baud, parity, timeout=timeout)
            except Exception as error:  # noqa: BLE001 - a busy port or a bad parameter
                print(f"  cannot open {baud} 8{parity}1: {error}")
                continue
            try:
                result = link.read_holding(0x00FA, 6, unit=unit)
                words = result.registers()
                if len(words) == 6:
                    return baud, parity, words
            finally:
                link.close()
    return None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--timeout", type=float, default=0.3)
    parser.add_argument("--force", action="store_true", help="write 9600 8N1, address 1")
    args = parser.parse_args()

    print(f"looking for unit {args.unit} on {args.port}, every speed and parity")
    found = find(args.port, args.unit, args.timeout)
    if found is None:
        print("no answer anywhere: check power, the adapter and the A/B wires")
        raise SystemExit(2)
    baud, parity, words = found
    print(f"found at {baud} 8{parity}1: {words}")
    if not args.force:
        return

    link = Link(args.port, baud, parity, timeout=0.5)
    try:
        for address, value, label in (
            (0x00FA, 0, "auto-report off"),
            (0x00FC, 0, "response delay 0"),
            (0x00FF, 0, "parity none"),
            (0x00FE, CODES[9600], "speed 9600"),
            (0x00FD, args.unit, f"address {args.unit}"),
        ):
            result = link.write_register(address, value, unit=args.unit)
            print(f"  write 0x{address:04X} = {value} ({label}): {result.error or 'echo ok'}")
    finally:
        link.close()

    print("checking at 9600 8N1")
    link = Link(args.port, 9600, "N", timeout=0.5)
    try:
        words = link.read_holding(0x00FA, 6, unit=args.unit).registers()
        print(f"  settings now: {words}")
        if words[:3] == [0, 0, 0] and words[3:] == [args.unit, CODES[9600], 0]:
            print("  restored")
        else:
            print("  NOT restored — a power cycle may be needed for the speed to apply")
    finally:
        link.close()


if __name__ == "__main__":
    main()
