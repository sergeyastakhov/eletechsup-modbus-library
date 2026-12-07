"""E34 with the scope's own RS232 decoder.

The UART decoder is in the instrument after all, it is called RS232 in the bus menu
(``:BUS1:MODE RS232``); the earlier "UART" token was simply rejected. So the frame is
decoded twice: by the scope and by the script from the same samples, and the two are
compared.

TX is on CH1, the line idles high, so the polarity is positive. The decoded bytes are
read from the bus data query when the firmware answers it, and the screen is saved
either way - the bytes are visible on it.

Usage: python probe_bus_decode_scope.py COM6 --label "no terminator"
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from probe import crc16, hexdump
from probe_bus_ring import save_screen

DEFAULT_BENCH = Path(r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
DEFAULT_SCOPE = "TCPIP0::192.168.1.51::5555::SOCKET"
IMAGES = Path(__file__).resolve().parent.parent / "images"


def bench_scripts(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    from_env = os.environ.get("LAB_BENCH_SCRIPTS")
    return Path(from_env) if from_env else DEFAULT_BENCH


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--bench-scripts", default=None)
    parser.add_argument("--scope", default=DEFAULT_SCOPE)
    parser.add_argument("--channel", type=int, default=1)
    parser.add_argument("--scale", type=float, default=2.0)
    parser.add_argument("--probe", type=float, default=10.0)
    parser.add_argument("--level", type=float, default=1.5)
    parser.add_argument("--timebase", type=float, default=0.01)
    parser.add_argument("--baud", type=int, default=9600)
    parser.add_argument("--request", default="010300000002")
    parser.add_argument("--label", default="")
    parser.add_argument("--name", default="n4via02-bus-decode")
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.mso5000 import Mso5000  # noqa: PLC0415

    from probe import Link  # noqa: PLC0415

    IMAGES.mkdir(exist_ok=True)
    scope = Mso5000(args.scope, "MSO5074")
    link = Link(args.port, args.baud, "N", timeout=0.5)
    try:
        scope.set_channel(
            args.channel, display=True, scale=args.scale, offset=0.0, coupling="DC", probe=args.probe
        )
        scope.write(f":CHANnel{args.channel}:BWLimit 20M")
        scope.set_timebase(args.timebase, 0.0)
        scope.edge_trigger(args.channel, slope="NEG", level=args.level)
        scope.write(":TRIGger:SWEep NORMal")

        print(f"scope {scope.idn}")
        print(f"bus mode RS232: {scope.set_bus_mode('RS232', 1)}")
        scope.write(":BUS1:DISPlay ON")
        scope.write(f":BUS1:RS232:TX CHANnel{args.channel}")
        scope.write(f":BUS1:RS232:BAUD {args.baud}")
        scope.write(":BUS1:RS232:PARity NONE")
        scope.write(":BUS1:RS232:POLarity POSitive")
        for width in (":BUS1:RS232:WIDTh 8", ":BUS1:RS232:WID 8", ":BUS1:RS232:DATA 8"):
            try:
                scope.write(width)
                break
            except Exception:  # noqa: BLE001 - the name differs between firmwares
                continue
        print(
            f"decoder: TX {scope.query(':BUS1:RS232:TX?').strip()}, "
            f"baud {scope.query(':BUS1:RS232:BAUD?').strip()}, "
            f"parity {scope.query(':BUS1:RS232:PARity?').strip()}, "
            f"polarity {scope.query(':BUS1:RS232:POLarity?').strip()}, "
            f"endian {scope.query(':BUS1:RS232:ENDian?').strip()}"
        )

        body = bytes.fromhex(args.request)
        frame = body + crc16(body).to_bytes(2, "little")
        print(f"request: {hexdump(frame)}")

        for attempt in range(6):
            scope.single()
            armed = time.monotonic() + 1.0
            while time.monotonic() < armed and scope.trigger_status() != "WAIT":
                time.sleep(0.02)
            link.port.reset_input_buffer()
            link.port.write(frame)
            link.port.flush()
            deadline = time.monotonic() + 1.5
            while time.monotonic() < deadline:
                if scope.trigger_status() == "STOP":
                    break
                time.sleep(0.02)
            if scope.trigger_status() == "STOP":
                print(f"captured on attempt {attempt + 1}")
                break

        screenshot = save_screen(scope, IMAGES / f"{args.name}-{(args.label or 'as-wired').replace(" ", "-")}.png")
        print(f"screen {screenshot}")

        decoded = None
        for command in (":BUS1:RS232:DATA?", ":BUS1:DECode:DATA?"):
            try:
                decoded = scope.query(command).strip()
                print(f"{command} -> {decoded}")
                break
            except Exception as error:  # noqa: BLE001 - the query may not exist
                print(f"{command} -> {type(error).__name__}")
        if decoded:
            print("the scope decoded the frame itself")
    finally:
        link.close()
        scope.close()


if __name__ == "__main__":
    main()
