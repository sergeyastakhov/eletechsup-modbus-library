"""A clean picture of the screen: signal visible, no menus, no decoder panel.

The scope's own screen is a poor witness when it is captured by a script: reading the
deep memory switches it to RAW transfer, the menus re-open on some commands, and the
displayed acquisition can be a stale one. This script takes the picture without any
memory read at all - it free-runs, sends a few frames, hides the menu and captures the
screen - and then checks with one RAW read that the frame really was on the screen.

Usage:
  python probe_bus_shot.py COM6 --label "120 Ohm at the module" --scale 1.0 --offset -0.8
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from probe import crc16, hexdump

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
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument("--offset", type=float, default=-0.8)
    parser.add_argument("--probe", type=float, default=10.0)
    parser.add_argument("--timebase", type=float, default=0.01)
    parser.add_argument("--request", default="010300000002")
    parser.add_argument("--label", default="")
    parser.add_argument("--name", default="n4via02-bus-screen")
    parser.add_argument("--tries", type=int, default=12)
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.mso5000 import Mso5000  # noqa: PLC0415

    from probe import Link  # noqa: PLC0415
    from probe_bus_ring import save_screen  # noqa: PLC0415
    from probe_bus_wire import capture_raw, levels  # noqa: PLC0415

    IMAGES.mkdir(exist_ok=True)
    scope = Mso5000(args.scope, "MSO5074")
    link = Link(args.port, 9600, "N", timeout=0.5)
    try:
        scope.set_channel(
            args.channel, display=True, scale=args.scale, offset=args.offset, coupling="DC", probe=args.probe
        )
        scope.write(f":CHANnel{args.channel}:BWLimit 20M")
        scope.set_timebase(args.timebase, 0.0)
        scope.write(":BUS1:DISPlay OFF")
        scope.write(":BUS1:EVENt OFF")
        scope.write(":TRIGger:SWEep AUTO")
        print(f"scope {scope.idn}")
        print(
            f"CH{args.channel}: {args.scale:g} V/div, offset {args.offset:+.2f} V, "
            f"{args.timebase * 1000:g} ms/div; label: {args.label or '-'}"
        )
        body = bytes.fromhex(args.request)
        frame = body + crc16(body).to_bytes(2, "little")
        print(f"request: {hexdump(frame)}")

        depth = int(scope.memory_depth())
        shot = IMAGES / f"{args.name}-{(args.label or 'as-wired').replace(' ', '-')}.png"

        # 1. Measure the levels with a free-running capture: the trigger level has to
        #    come from the signal, not from a guess (with 120 Ohm the idle is +0.25 V).
        scope.write(":TRIGger:SWEep AUTO")
        scope.run()
        time.sleep(0.4)
        best_volts: tuple[float, ...] = ()
        best_crossings = 0
        for _attempt in range(8):
            scope.run()
            time.sleep(0.2)
            for _ in range(4):
                link.port.write(frame)
                link.port.flush()
                time.sleep(0.03)
            time.sleep(0.15)
            _t, voltage = capture_raw(scope, args.channel, depth)
            _high, _low, threshold = levels(voltage)
            crossings = sum(
                1
                for index in range(1, len(voltage))
                if (voltage[index - 1] > threshold) != (voltage[index] > threshold)
            )
            if crossings > best_crossings:
                best_crossings, best_volts = crossings, voltage
            if crossings >= 20:
                break
        if best_crossings < 4:
            print("no transitions in the capture: check the probe and the module power")
            raise SystemExit(3)
        high, low, _mid = levels(best_volts)
        level = round((high + low) / 2.0, 2)
        print(f"levels: idle {high:+.2f} V, active {low:+.2f} V; trigger {level:+.2f} V")

        # 2. One triggered acquisition, then the picture immediately: the display holds
        #    exactly this one, and no RAW read has touched it yet.
        scope.write(":TRIGger:SWEep NORMal")
        scope.edge_trigger(args.channel, slope="NEG", level=level)
        for attempt in range(8):
            scope.single()
            armed = time.monotonic() + 1.0
            while time.monotonic() < armed and scope.trigger_status() != "WAIT":
                time.sleep(0.02)
            time.sleep(0.2)
            link.port.write(frame)
            link.port.flush()
            deadline = time.monotonic() + 1.0
            while time.monotonic() < deadline:
                if scope.trigger_status() == "STOP":
                    break
                time.sleep(0.02)
            if scope.trigger_status() == "STOP":
                print(f"triggered on attempt {attempt + 1}")
                break
        else:
            print("the scope did not trigger: the picture would show idle")
            raise SystemExit(3)
        scope.write(":SYSTem:KEY:PRESs MOFF")
        time.sleep(0.25)
        save_screen(scope, shot)
        print(f"screen {shot}")

        # 3. Only now read the memory, to confirm the picture is not idle.
        _t, check = capture_raw(scope, args.channel, depth)
        _high, _low, threshold = levels(check)
        crossings = sum(
            1
            for index in range(1, len(check))
            if (check[index - 1] > threshold) != (check[index] > threshold)
        )
        print(f"check: {crossings} transitions, swing {max(check) - min(check):.2f} V")
    finally:
        link.close()
        scope.close()


if __name__ == "__main__":
    main()
