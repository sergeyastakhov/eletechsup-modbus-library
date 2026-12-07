"""Map the N4VIA02 registers: blocks, holes, function codes and read counts.

Read-only. Answers two questions from the plan: what lives in the documented
gaps (E03) and whether one register or a pair is returned for a single-value
read (E04, the manual contradicts itself here).

Usage: python probe_map.py [COM6] [--unit 1]
"""

from __future__ import annotations

import argparse

from probe import Link, decode_current, decode_voltage, show

# Documented registers, the gaps between them, and read-only edge probes.
SINGLE_READS = (
    (0x0000, "current CH0"),
    (0x0001, "current CH1"),
    (0x0002, "gap after current"),
    (0x0010, "gap 0x0010"),
    (0x0020, "voltage CH0"),
    (0x0021, "voltage CH1"),
    (0x0022, "gap after voltage"),
    (0x0030, "gap 0x0030"),
    (0x0040, "correction current CH0"),
    (0x0041, "correction current CH1"),
    (0x0060, "correction voltage CH0"),
    (0x0061, "correction voltage CH1"),
    (0x0080, "gap 0x0080"),
    (0x00A0, "gap 0x00A0"),
    (0x00C0, "gap 0x00C0"),
    (0x00E0, "gap 0x00E0"),
    (0x00FA, "auto report period"),
    (0x00FB, "factory reset"),
    (0x00FC, "return delay"),
    (0x00FD, "address"),
    (0x00FE, "baudrate code"),
    (0x00FF, "parity code"),
    (0x0100, "past the settings block"),
    (0xFFFF, "last address"),
)

PAIR_READS = (
    (0x0000, 1, "current, count 1"),
    (0x0000, 2, "current, count 2"),
    (0x0000, 3, "current, count 3"),
    (0x0001, 1, "current CH1 alone"),
    (0x0020, 1, "voltage, count 1"),
    (0x0020, 2, "voltage, count 2"),
    (0x0021, 1, "voltage CH1 alone"),
    (0x0040, 2, "correction block"),
    (0x0060, 2, "correction block"),
    (0x00FA, 6, "settings block"),
)

FUNCTION_PROBES = (
    ("FC01 coils", lambda link, unit: link.read_coils(0x0000, 1, unit=unit)),
    ("FC02 discrete", lambda link, unit: link.read_discrete(0x0000, 1, unit=unit)),
    ("FC04 input 0x0000", lambda link, unit: link.read_input(0x0000, 1, unit=unit)),
    ("FC04 input 0x0020", lambda link, unit: link.read_input(0x0020, 1, unit=unit)),
    ("FC03 0x0000", lambda link, unit: link.read_holding(0x0000, 1, unit=unit)),
)


def report_words(result, kind: str) -> None:
    words = result.registers()
    if not words:
        return
    if kind == "current":
        decoded = ", ".join(f"{decode_current(word):.0f} mA" for word in words)
    elif kind == "voltage":
        decoded = ", ".join(f"{decode_voltage(word):.2f} V" for word in words)
    else:
        decoded = ""
    if decoded:
        print(f"  {'':<28} decoded {decoded}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--timeout", type=float, default=1.0)
    args = parser.parse_args()

    link = Link(args.port, 9600, "N", timeout=args.timeout)
    unit = args.unit
    try:
        print(f"port {args.port} unit={unit} 9600 8N1")

        print("\n--- 1. Single-register reads: documented, gaps, edges ---")
        for address, label in SINGLE_READS:
            show(f"0x{address:04X} {label}", link.read_holding(address, 1, unit=unit))

        print("\n--- 2. Read counts and pair semantics (E04) ---")
        for address, count, label in PAIR_READS:
            result = link.read_holding(address, count, unit=unit)
            show(f"0x{address:04X} x{count} {label}", result)
            kind = "current" if address in (0x0000, 0x0001) else ""
            if address == 0x0020 or address == 0x0021:
                kind = "voltage"
            report_words(result, kind)

        print("\n--- 3. Function codes ---")
        for label, call in FUNCTION_PROBES:
            result = call(link, unit)
            show(label, result, decode="bits")

        print("\n--- 4. Block boundaries ---")
        for address, count in ((0x0000, 4), (0x0020, 4), (0x0040, 4), (0x00F8, 8)):
            show(f"0x{address:04X} x{count}", link.read_holding(address, count, unit=unit))
    finally:
        link.close()


if __name__ == "__main__":
    main()
