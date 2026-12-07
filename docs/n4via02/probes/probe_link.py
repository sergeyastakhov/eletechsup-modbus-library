"""Find an Eletechsup N4VIA02 on the bus: scan baudrate x parity.

The manual says 9600 8N1, address 1, but the baudrate takes effect only after a
power cycle, so a module that was switched to a different speed answers nothing
on the factory setting. The scan is read-only.

Usage: python probe_link.py [COM6] [--unit 1] [--register 0x00FD]
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from probe import BAUD_CODES, Link, Result, hexdump, show

DEFAULT_BAUDS = tuple(BAUD_CODES[key] for key in sorted(BAUD_CODES) if key < 8)
DEFAULT_PARITIES = ("N", "E", "O")


def probe(link: Link, register: int, unit: int) -> Result:
    return link.read_holding(register, 1, unit=unit)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--register", default="0x00FD")
    parser.add_argument("--bauds", default=",".join(str(rate) for rate in DEFAULT_BAUDS))
    parser.add_argument("--parities", default=",".join(DEFAULT_PARITIES))
    parser.add_argument("--timeout", type=float, default=0.3)
    args = parser.parse_args()

    register = int(args.register, 0)
    bauds: Sequence[int] = [int(rate) for rate in args.bauds.split(",") if rate.strip()]
    parities: Sequence[str] = [p.strip().upper() for p in args.parities.split(",") if p.strip()]

    print(f"port {args.port} unit={args.unit} register=0x{register:04X}")
    print(f"scanning {len(bauds)} x {len(parities)} = {len(bauds) * len(parities)} combinations\n")

    found: list[tuple[int, str]] = []
    for baudrate in bauds:
        for parity in parities:
            try:
                link = Link(args.port, baudrate, parity, timeout=args.timeout)
            except Exception as error:  # noqa: BLE001 - a busy port must not stop the scan
                print(f"  {baudrate:>6} 8{parity}1  cannot open: {error}")
                continue
            try:
                result = probe(link, register, args.unit)
            finally:
                link.close()
            label = f"{baudrate:>6} 8{parity}1"
            if result.ok:
                found.append((baudrate, parity))
                print(f"  {label}  ANSWER {hexdump(result.response)}  {result.elapsed_ms:.1f} ms")
                show(f"0x{register:04X}", result)
            else:
                print(f"  {label}  {result.error}")

    print(f"\nfound {len(found)}: {found if found else 'nothing'}")
    if len(found) > 1:
        print("more than one combination answered: the module may echo on several settings")
    if not found:
        print(
            "nothing answered: check power (8-25 V, 12 V is nominal), A/B wiring, "
            "the USB-RS485 adapter and that the module is the only one on the bus"
        )


if __name__ == "__main__":
    main()
