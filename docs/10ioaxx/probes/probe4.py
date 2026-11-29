"""Bus-parameter behaviour probe: return time, parity, baud rate, bus address.

Every written value is reversible; the original is restored and verified. If the module
stops answering at the expected settings, the script sweeps link settings until it finds
the module again and restores the originals there.
"""

from __future__ import annotations

import sys
import time

import serial

from probe import Link, hexdump
from probe2 import precise

UNIT = 1
BAUD_CODES = {0: 1200, 1: 2400, 2: 4800, 3: 9600, 4: 19200, 5: 38400, 6: 57600, 7: 115200}
BAUD_INV = {baud: code for code, baud in BAUD_CODES.items()}
PARITY_CODES = {0: "N", 1: "O", 2: "E"}


def open_link(port: str, baudrate: int, parity: str) -> Link | None:
    try:
        return Link(port, baudrate=baudrate, parity=parity, timeout=0.4)
    except serial.SerialException as error:
        print(f"    cannot open {baudrate} {parity}8N1: {error}")
        return None


def read_word(link: Link, address: int, unit: int = UNIT) -> int | None:
    response = link.read_holding(address, 1, unit=unit)
    words = response.registers()
    return words[0] if words else None


def write_word(link: Link, address: int, value: int, unit: int = UNIT) -> tuple[bytes, str | None]:
    response, _elapsed, error = precise(
        link, bytes([unit, 0x06]) + address.to_bytes(2, "big") + value.to_bytes(2, "big")
    )
    return response, error


def find_module(port: str) -> tuple[Link, int, str] | None:
    for parity_code, parity in PARITY_CODES.items():
        for baud_code, baudrate in BAUD_CODES.items():
            link = open_link(port, baudrate, parity)
            if link is None:
                continue
            if read_word(link, 0x00FD) is not None:
                print(f"    found module at {baudrate} baud, parity {parity}")
                return link, baudrate, parity
            link.close()
    return None


def main() -> None:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    link = open_link(port, 9600, "N")
    if link is None:
        print("no link at 9600 N")
        return

    original = {
        "return_time": read_word(link, 0x00FC),
        "address": read_word(link, 0x00FD),
        "baud_code": read_word(link, 0x00FE),
        "parity_code": read_word(link, 0x00FF),
    }
    print("start state:", original)

    try:
        print()
        print("=== 1. Command return time 0x00FC ===")
        for value in (5, 25, 26):
            response, error = write_word(link, 0x00FC, value)
            stored = read_word(link, 0x00FC)
            samples = []
            for _ in range(5):
                _response, elapsed, err = precise(link, bytes([UNIT, 0x03, 0x00, 0xFD, 0x00, 0x01]))
                samples.append(None if err else round(elapsed, 1))
            print(f"  write {value:>2} ({error or 'ok'}) -> stored {stored}, times {samples}")
        write_word(link, 0x00FC, original["return_time"])
        print("  restored:", read_word(link, 0x00FC))

        print()
        print("=== 2. Parity 0x00FF: immediate or after power-on ===")
        original_parity = original["parity_code"]
        new_parity = 1 if original_parity != 1 else 0
        response, error = write_word(link, 0x00FF, new_parity)
        print(f"  write parity {new_parity} ({PARITY_CODES[new_parity]}) -> {hexdump(response)} ({error or 'ok'})")
        link.close()
        immediate = False
        for parity_code in (original_parity, new_parity):
            probe_port = open_link(port, 9600, PARITY_CODES[parity_code])
            if probe_port is None:
                continue
            address = read_word(probe_port, 0x00FD)
            print(f"  answering at parity {PARITY_CODES[parity_code]}: {address is not None}")
            if address is not None:
                immediate = parity_code == new_parity
                write_word(probe_port, 0x00FF, original_parity)
                probe_port.close()
                break
            probe_port.close()
        print(f"  parity applies immediately: {immediate}")
        link = open_link(port, 9600, PARITY_CODES[original_parity])
        if link is None:
            print("  module lost, sweeping")
            found = find_module(port)
            if found is None:
                print("  MODULE NOT FOUND: power cycle needed")
                return
            link = found[0]
            write_word(link, 0x00FF, original_parity)
            write_word(link, 0x00FE, original["baud_code"])
            link.close()
            link = open_link(port, BAUD_CODES[original["baud_code"]], PARITY_CODES[original_parity])
            assert link is not None
        print("  parity register now:", read_word(link, 0x00FF), "| address:", read_word(link, 0x00FD))

        print()
        print("=== 3. Baud rate 0x00FE: immediate or after power-on ===")
        original_baud = original["baud_code"]
        target_code = 4 if original_baud != 4 else 3
        response, error = write_word(link, 0x00FE, target_code)
        print(
            f"  write baud code {target_code} ({BAUD_CODES[target_code]}) -> "
            f"{hexdump(response)} ({error or 'ok'})"
        )
        link.close()
        immediate = False
        for code in (original_baud, target_code):
            probe_port = open_link(port, BAUD_CODES[code], PARITY_CODES[original_parity])
            if probe_port is None:
                continue
            address = read_word(probe_port, 0x00FD)
            print(f"  answering at {BAUD_CODES[code]} baud: {address is not None}")
            if address is not None:
                immediate = code == target_code
                write_word(probe_port, 0x00FE, original_baud)
                probe_port.close()
                break
            probe_port.close()
        print(f"  baud applies immediately: {immediate}")
        link = open_link(port, BAUD_CODES[original_baud], PARITY_CODES[original_parity])
        if link is None:
            print("  module lost, sweeping")
            found = find_module(port)
            if found is None:
                print("  MODULE NOT FOUND: power cycle needed")
                return
            link = found[0]
            write_word(link, 0x00FE, original_baud)
            write_word(link, 0x00FF, original_parity)
            link.close()
            link = open_link(port, BAUD_CODES[original_baud], PARITY_CODES[original_parity])
            assert link is not None
        print("  baud register now:", read_word(link, 0x00FE), "| address:", read_word(link, 0x00FD))

        print()
        print("=== 4. Bus address 0x00FD: read-only or writable ===")
        print("  address now:", read_word(link, 0x00FD))
        response, error = write_word(link, 0x00FD, 2)
        print(f"  write 2 -> {hexdump(response) if response else '-'} ({error or 'ok'})")
        print("  answer at address 1:", read_word(link, 0x00FD, unit=1))
        at_two = read_word(link, 0x00FD, unit=2)
        print("  answer at address 2:", at_two)
        if at_two is not None:
            print("  address is writable, restoring 1 at address 2")
            write_word(link, 0x00FD, 1, unit=2)
            time.sleep(0.1)
            print("  answer at address 1:", read_word(link, 0x00FD, unit=1))
        else:
            print("  address is read-only (DIP switches), restoring write anyway")
            write_word(link, 0x00FD, original["address"])
    finally:
        print()
        print("=== final state ===")
        for label, address in (
            ("product_id", 0x00F7),
            ("auto_report", 0x00F8),
            ("relation", 0x00FA),
            ("return_time", 0x00FC),
            ("address", 0x00FD),
            ("baud", 0x00FE),
            ("parity", 0x00FF),
            ("DO", 0x0080),
            ("DI", 0x0090),
        ):
            print(f"  {label:>12}: {read_word(link, address)}")
        link.close()


if __name__ == "__main__":
    main()
