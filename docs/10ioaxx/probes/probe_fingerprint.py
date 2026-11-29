"""Fingerprint one module: defaults after a factory reset plus the small behavioural markers.

Usage: python probe_fingerprint.py COM6 10IOA08-B 2

The third argument is the bus address. Run it with one module answering at that address. The
script records the current settings, checks a few behaviours that differ between firmware
builds, resets the module and records the defaults. Auto-report is switched off explicitly before
the reset, because on some firmware the reset command does not touch it.
"""

from __future__ import annotations

import json
import sys
import time

import serial

from probe import Link
from probe2 import precise

UNIT = 1
BAUD_CODES = {0: 1200, 1: 2400, 2: 4800, 3: 9600, 4: 19200, 5: 38400, 6: 57600, 7: 115200}
PARITY_CODES = {0: "N", 1: "O", 2: "E"}


def open_link(port: str, baudrate: int, parity: str) -> Link | None:
    try:
        return Link(port, baudrate=baudrate, parity=parity, timeout=0.4)
    except serial.SerialException:
        return None


def rw(link: Link, address: int) -> int | None:
    words = link.read_holding(address, 1, unit=UNIT).registers()
    return words[0] if words else None


def write(link: Link, address: int, value: int) -> str:
    _rsp, _elapsed, error = precise(
        link, bytes([UNIT, 0x06]) + address.to_bytes(2, "big") + value.to_bytes(2, "big")
    )
    return error or "ok"


def write_coil(link: Link, channel: int, on: bool) -> str:
    _rsp, _elapsed, error = precise(
        link,
        bytes([UNIT, 0x05, 0x00, channel]) + (b"\xff\x00" if on else b"\x00\x00"),
    )
    return error or "ok"


def settings(link: Link) -> dict[str, int | None]:
    block: list[int] = []
    for _ in range(4):
        block = link.read_holding(0x00F7, 9, unit=UNIT).registers()
        if len(block) == 9:
            break
        time.sleep(0.2)
    names = ["product_id", "auto_report", "reserved_f9", "relation",
             "factory_reset", "return_time", "address", "baud_code", "parity_code"]
    result: dict[str, int | None] = dict(zip(names, block)) if len(block) == 9 else {}
    result["f9_read"] = rw(link, 0x00F9)
    result["do_mask"] = rw(link, 0x0080)
    result["di_mask"] = rw(link, 0x0090)
    return result


def find(port: str) -> tuple[Link, int, str] | None:
    for parity_code in sorted(PARITY_CODES):
        parity = PARITY_CODES[parity_code]
        for baud_code in sorted(BAUD_CODES):
            link = open_link(port, BAUD_CODES[baud_code], parity)
            if link is None:
                continue
            if rw(link, 0x00F7) is not None:
                return link, BAUD_CODES[baud_code], parity
            link.close()
    return None


def behaviour(link: Link) -> dict[str, object]:
    marks: dict[str, object] = {}
    marks["hole_0x0081_reads"] = rw(link, 0x0081)
    marks["above_map_0x0100"] = "exception 02" if rw(link, 0x0100) is None else "answered"

    write(link, 0x0090, 1)
    time.sleep(0.1)
    marks["di_write_sticks"] = bool((rw(link, 0x0090) or 0) & 1)

    write(link, 0x0081, 5)
    time.sleep(0.1)
    marks["hole_write_sticks"] = rw(link, 0x0081) == 5

    # In momentary mode a command must keep the relay on: the one-shot fires on inputs only.
    write(link, 0x00FA, 3)
    time.sleep(0.1)
    write_coil(link, 0, True)
    time.sleep(0.8)
    marks["momentary_manual_stays_on"] = bool((rw(link, 0x0080) or 0) & 1)
    write_coil(link, 0, False)
    time.sleep(0.1)

    # Auto-report must be turned off explicitly: on some firmware the reset leaves it alone,
    # and a module that keeps reporting looks like a unit that answers foreign addresses.
    write(link, 0x00F8, 0)
    write(link, 0x00FA, 1)
    marks["auto_report_after_probe"] = rw(link, 0x00F8)
    return marks


def main() -> None:
    global UNIT
    port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    label = sys.argv[2] if len(sys.argv) > 2 else "unit"
    if len(sys.argv) > 3:
        UNIT = int(sys.argv[3])

    found = find(port)
    if found is None:
        print(f"{label}: module at address {UNIT} does not answer at any link setting")
        raise SystemExit(1)
    link, baudrate, parity = found
    try:
        print(f"{label} (address {UNIT}): found at {baudrate} baud, parity {parity}")
        print("  current:", json.dumps(settings(link), ensure_ascii=False))

        marks = behaviour(link)
        print("  behaviour:", json.dumps(marks, ensure_ascii=False))

        print("  factory reset")
        write(link, 0x00FB, 0)
        time.sleep(0.8)
        link.close()
        link = None

        defaults: dict[str, int | None] = {}
        for _ in range(8):
            link = open_link(port, 9600, "N")
            if link is not None:
                defaults = settings(link)
                if "product_id" in defaults:
                    break
                link.close()
                link = None
            time.sleep(0.4)
        print("  defaults:", json.dumps(defaults, ensure_ascii=False))
        print("  summary:", json.dumps(
            {
                "label": label,
                "unit": UNIT,
                "product_id": defaults.get("product_id"),
                "default_relation": defaults.get("relation"),
                "default_auto_report": defaults.get("auto_report"),
                "default_return_time": defaults.get("return_time"),
                "default_baud_code": defaults.get("baud_code"),
                "default_parity_code": defaults.get("parity_code"),
                **marks,
            },
            ensure_ascii=False,
        ))
    finally:
        if link is not None:
            link.close()


if __name__ == "__main__":
    main()
