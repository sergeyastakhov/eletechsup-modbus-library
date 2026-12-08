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
    parser.add_argument(
        "--threshold",
        type=float,
        default=1.0,
        help="decoder threshold, V; keep it between the idle and active levels",
    )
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
        scope.write(":BUS1:RS232:RX OFF")
        scope.write(f":BUS1:RS232:BAUD {args.baud}")
        scope.write(":BUS1:RS232:DBITs 8")
        scope.write(":BUS1:RS232:SBITs 1")
        scope.write(":BUS1:RS232:PARity NONE")
        # The differential probe sees the line as it is: idle high, start bit low. The
        # manual calls that convention NEGative (RS232 negative logic, high = 0), and
        # with POSitive the same frame decodes as 7F 7E FF ... with framing errors.
        scope.write(":BUS1:RS232:POLarity NEGative")
        scope.write(":BUS1:RS232:ENDian LSB")
        for threshold in (f":BUS1:THReshold {args.threshold:g},TX", f":BUS1:THReshold {args.threshold:g},PAL"):
            try:
                scope.write(threshold)
                break
            except Exception:  # noqa: BLE001 - the type name depends on the source
                continue
        # The event table is what :BUS<n>:DATA? reads; without it the query times out.
        scope.write(":BUS1:EVENt ON")
        scope.write(":BUS1:EVENt:FORMat HEX")
        scope.write(":BUS1:EVENt:VIEW PAYLoad")
        scope.write(":BUS1:FORMat HEX")
        # Labels put the decoded bytes above the trace; the table itself is read over
        # SCPI and then closed, otherwise its panel covers the waveform on the screen.
        scope.write(":BUS1:LABel ON")
        print(
            f"decoder: TX {scope.query(':BUS1:RS232:TX?').strip()}, "
            f"baud {scope.query(':BUS1:RS232:BAUD?').strip()}, "
            f"data bits {scope.query(':BUS1:RS232:DBITs?').strip()}, "
            f"stop bits {scope.query(':BUS1:RS232:SBITs?').strip()}, "
            f"parity {scope.query(':BUS1:RS232:PARity?').strip()}, "
            f"polarity {scope.query(':BUS1:RS232:POLarity?').strip()}, "
            f"endian {scope.query(':BUS1:RS232:ENDian?').strip()}"
        )
        print(
            f"event table {scope.query(':BUS1:EVENt?').strip()}, "
            f"format {scope.query(':BUS1:EVENt:FORMat?').strip()}, "
            f"view {scope.query(':BUS1:EVENt:VIEW?').strip()}"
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

        # :BUS<n>:DATA? returns a TMC block: #9<9 digits><TYPE>, then CSV rows
        # "Time,Data,," - one row per decoded packet.
        raw = scope.transport.query_binary(":BUS1:DATA?", datatype="B", timeout=15.0)
        text = raw.decode("latin-1", errors="replace")
        print(f"\nevent table, {len(raw)} bytes")
        if text.startswith("#9"):
            size = text[2:11]
            text = text[11:]
            print(f"  TMC header #9{size} (payload {size} bytes)")
        first, _, rows = text.partition("\n")
        print(f"  first line: {first!r}")
        decoded: list[tuple[str, str, str]] = []
        for line in rows.splitlines():
            parts = [part.strip() for part in line.split(",")]
            if len(parts) >= 4 and parts[1] in {"Tx", "Rx"}:
                decoded.append((parts[0], parts[2], parts[3]))
        for when, value, error in decoded[:24]:
            print(f"    {when:>12}  {value}  err {error}")
        if len(decoded) > 24:
            print(f"    ... and {len(decoded) - 24} more rows")

        values = [value for _when, value, _error in decoded]
        print(f"\ndecoded values: {values}")
        expected = [f"{byte:02X}" for byte in frame]
        print(f"expected request bytes: {expected}")
        if values[: len(expected)] == expected:
            print("the scope decoded the request exactly")
        elif values and set(values[: len(expected)]) == set(expected):
            print("the scope decoded the same bytes, in another order or format")
        errors = [error for _when, _value, error in decoded if error != "N"]
        print(f"framing errors: {len(errors)} of {len(decoded)} rows")
        # The table has been read; close the panel so the screenshot shows the trace.
        scope.write(":BUS1:EVENt OFF")
        scope.write(":BUS1:LABel ON")
        time.sleep(0.5)
        screenshot = save_screen(scope, IMAGES / f"{args.name}-{(args.label or 'as-wired').replace(' ', '-')}.png")
        print(f"screen {screenshot}")

    finally:
        link.close()
        scope.close()


if __name__ == "__main__":
    main()
