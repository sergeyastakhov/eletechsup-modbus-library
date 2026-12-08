"""E35: the auto-report as it looks on the wire, with nobody polling.

The scope window is widened to one second (100 ms/div with 100 kpoints at 100 kSa/s,
ten microseconds per sample) so a periodic report cannot be missed, and the stream is
decoded from the samples. The question is what the module actually sends: two ordinary
FC03 answers, as the driver saw, or something of its own.

Usage: python probe_autoreport_wire.py COM6 --seconds 1
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from probe import Link, crc16, hexdump

DEFAULT_BENCH = Path(r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
DEFAULT_SCOPE = "TCPIP0::192.168.1.51::5555::SOCKET"


def bench_scripts(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    from_env = os.environ.get("LAB_BENCH_SCRIPTS")
    return Path(from_env) if from_env else DEFAULT_BENCH


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--bench-scripts", default=None)
    parser.add_argument("--scope", default=DEFAULT_SCOPE)
    parser.add_argument("--channel", type=int, default=1)
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument("--offset", type=float, default=-0.8)
    parser.add_argument("--probe", type=float, default=10.0)
    parser.add_argument("--seconds", type=float, default=1.0, help="auto-report period")
    parser.add_argument("--baud", type=int, default=9600)
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.mso5000 import Mso5000  # noqa: PLC0415

    from probe_bus_wire import capture_raw, decode_frames, levels  # noqa: PLC0415

    scope = Mso5000(args.scope, "MSO5074")
    link = Link(args.port, 9600, "N", timeout=0.5)
    try:
        scope.set_channel(
            args.channel, display=True, scale=args.scale, offset=args.offset, coupling="DC", probe=args.probe
        )
        scope.write(f":CHANnel{args.channel}:BWLimit 20M")
        # One second across: at 9600 baud a whole report cannot hide in the window.
        scope.write(":ACQuire:MDEPth 100000")
        scope.set_timebase(0.1, 0.0)
        scope.write(":TRIGger:SWEep AUTO")
        scope.run()
        time.sleep(0.5)
        print(f"scope {scope.idn}")
        print(
            f"window {args.seconds:g} s, {scope.sample_rate() / 1e3:.0f} kSa/s, "
            f"{(1 / scope.sample_rate()) * 1e6:.0f} us per sample"
        )

        print(f"\nenabling auto-report, period {args.seconds:g} s")
        link.write_register(0x00FA, int(args.seconds), unit=args.unit)
        echo = link.read_holding(0x00FA, 1, unit=args.unit).registers()
        print(f"  0x00FA reads back {echo}")

        # Listen only: no frames from the host at all.
        found = False
        for attempt in range(6):
            scope.run()
            time.sleep(1.2)
            time_axis, voltage = capture_raw(scope, args.channel, int(scope.memory_depth()))
            high, low, _mid = levels(voltage, 0.99, 0.01)
            # A quarter of the way down from idle: the shallow low (short zero) must
            # already count as low, so the midpoint of the extremes is too deep.
            threshold = high - 0.25 * (high - low)
            crossings = sum(
                1
                for index in range(1, len(voltage))
                if (voltage[index - 1] > threshold) != (voltage[index] > threshold)
            )
            frames, fall = decode_frames(time_axis, voltage, args.baud, threshold=threshold)
            interesting = [frame for frame in frames if len(frame) >= 4]
            print(
                f"  attempt {attempt + 1}: {crossings} crossings, levels {high:+.2f}/{low:+.2f} V, "
                f"threshold {threshold:+.2f} V, {len(frames)} frames, {len(interesting)} of 4+ bytes"
            )
            if interesting:
                found = True
                break

        if not found:
            print("no report seen: check that 0x00FA is set and the module is powered")
        for number, frame in enumerate(frames, start=1):
            raw = bytes(frame)
            text = f"    frame {number}: {len(frame)} bytes, {hexdump(raw)}"
            if len(frame) >= 4 and raw[-2:] == crc16(raw[:-2]).to_bytes(2, "little"):
                text += " [crc ok]"
                if raw[1] == 0x03 and raw[2] and len(raw) >= 5 + raw[2]:
                    payload = raw[3 : 3 + raw[2]]
                    words = [
                        int.from_bytes(payload[i : i + 2], "big")
                        for i in range(0, len(payload) - 1, 2)
                    ]
                    text += f" FC03 from {raw[0]:02X}, words {words}"
            print(text)

        long_frames = [frame for frame in frames if len(frame) >= 4]
        if len(long_frames) >= 2:
            print(
                f"\n{len(long_frames)} answer frames in one window "
                f"(period {args.seconds:g} s): the report is not a single frame"
            )

        print("\nswitching the auto-report off")
        link.write_register(0x00FA, 0, unit=args.unit)
        print(f"  0x00FA reads back {link.read_holding(0x00FA, 1, unit=args.unit).registers()}")
    finally:
        try:
            link.write_register(0x00FA, 0, unit=args.unit)
        except Exception:  # noqa: BLE001 - best effort
            pass
        link.close()
        scope.close()


if __name__ == "__main__":
    main()
