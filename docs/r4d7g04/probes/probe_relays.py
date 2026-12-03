"""Relay (DO) write paths of the R4D7G04, checked against both state maps.

Covers FC05 (single coil), FC06 (single holding register 0x0080) and FC16
(multiple registers), and checks that the coil map (FC01) and the holding map
(0x0080) always agree.

Usage: python probe_relays.py [COM6] [--unit 1]
"""

from __future__ import annotations

import argparse

from probe import Link, hexdump


def state(link: Link, unit: int, label: str) -> tuple[int, int]:
    mask = link.read_holding(0x0080, 1, unit=unit)
    coils = link.read_coils(0x0000, 4, unit=unit)
    mask_value = mask.registers()[0] if mask.ok and mask.registers() else -1
    coil_value = -1
    if coils.ok and len(coils.response) >= 4:
        coil_value = coils.response[3]
    print(f"    {label:<26} 0x0080={mask_value:>2} (0x{mask_value & 0xFFFF:04X})  FC01 byte=0x{coil_value & 0xFF:02X}")
    return mask_value, coil_value


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    args = parser.parse_args()

    link = Link(args.port)
    unit = args.unit
    try:
        print(f"port {args.port} unit {unit}")
        print("\n--- 0. Initial state ---")
        state(link, unit, "initial")

        print("\n--- 1. FC05 single coil, one channel at a time ---")
        for channel in range(4):
            on = link.write_coil(channel, on=True, unit=unit)
            print(f"    FC05 coil {channel} on  rsp {hexdump(on.response)} {on.error or 'ok'}")
            state(link, unit, f"after coil {channel} on")
            off = link.write_coil(channel, on=False, unit=unit)
            print(f"    FC05 coil {channel} off rsp {hexdump(off.response)} {off.error or 'ok'}")
            state(link, unit, f"after coil {channel} off")

        print("\n--- 2. FC05 all four coils on, then read both maps ---")
        for channel in range(4):
            link.write_coil(channel, on=True, unit=unit)
        state(link, unit, "all coils on")
        for channel in range(4):
            link.write_coil(channel, on=False, unit=unit)

        print("\n--- 3. FC06 register 0x0080 with a mask ---")
        for value in (0x0009, 0x000A, 0x000F):
            result = link.write_register(0x0080, value, unit=unit)
            print(f"    FC06 0x0080={value:#06x} rsp {hexdump(result.response)} {result.error or 'ok'}")
            state(link, unit, f"after 0x0080={value:#06x}")
        link.write_register(0x0080, 0, unit=unit)

        print("\n--- 4. FC16 register 0x0080 with a mask ---")
        body = bytes((unit, 0x10)) + (0x0080).to_bytes(2, "big") + (0x0001).to_bytes(2, "big") + b"\x02" + (0x0005).to_bytes(2, "big")
        result = link.transact(body)
        print(f"    FC16 0x0080=0x0005 rsp {hexdump(result.response)} {result.error or 'ok'}")
        state(link, unit, "after FC16 0x0005")
        body = bytes((unit, 0x10)) + (0x0080).to_bytes(2, "big") + (0x0001).to_bytes(2, "big") + b"\x02" + (0x0000).to_bytes(2, "big")
        link.transact(body)

        print("\n--- 5. Out-of-range and reserved-bit writes ---")
        for label, body in (
            ("FC05 coil 4 on", bytes((unit, 0x05)) + (0x0004).to_bytes(2, "big") + b"\xff\x00"),
            ("FC05 coil 3 value 0x1234", bytes((unit, 0x05)) + (0x0003).to_bytes(2, "big") + b"\x12\x34"),
            ("FC06 0x0080=0x00FF", bytes((unit, 0x06)) + (0x0080).to_bytes(2, "big") + b"\x00\xff"),
            ("FC06 0x0080=0xFFFF", bytes((unit, 0x06)) + (0x0080).to_bytes(2, "big") + b"\xff\xff"),
            ("FC16 0x0080 x2", bytes((unit, 0x10)) + (0x0080).to_bytes(2, "big") + b"\x00\x02\x04\x00\x0f\x00\x00"),
        ):
            result = link.transact(body)
            print(f"    {label:<24} rsp {hexdump(result.response)} {result.error or 'ok'} exc={result.exception_code()}")
            state(link, unit, label)

        print("\n--- 6. Restore all outputs off ---")
        link.write_register(0x0080, 0, unit=unit)
        state(link, unit, "restored")

        print("\n--- 7. Leave relays 0 and 2 on for the power-cycle check ---")
        link.write_register(0x0080, 0x0005, unit=unit)
        state(link, unit, "before power cycle")
    finally:
        link.close()


if __name__ == "__main__":
    main()
