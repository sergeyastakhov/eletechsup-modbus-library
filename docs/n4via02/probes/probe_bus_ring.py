"""E40: a picture of the ringing, for the report.

Two captures are taken from the same line: the whole frame at 1 MSa/s, and the
first bit edge at 100 MSa/s. The second one is what the report needs - on an
unterminated line the edge overshoots far below the settled low level and comes
back before it settles, which a 10-90 % rise time cannot express.

The scope's own screen is saved next to the plot, so the picture can be checked
against the instrument instead of being trusted as a drawing.

The module must be powered and answering at 9600 8N1.

Usage: python probe_bus_ring.py COM6 --label "no terminator"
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


def capture(
    scope,
    channel: int,
    depth: int,
    frame: bytes,
    link,
    attempts: int = 8,
    screenshot: Path | None = None,
) -> tuple[tuple[float, ...], tuple[float, ...], bool]:
    """Arm the scope and send frames until it actually triggers.

    A trigger placed below the normal low level fires only on the rare deep ring, so
    one attempt is not enough: the frame is repeated until the scope reports STOP.
    The screen is saved right after the trigger, before the memory is read: reading
    it switches the scope to RAW transfer and leaves the previous picture on screen.
    """
    from probe_bus_wire import capture_raw  # noqa: PLC0415

    triggered = False
    for attempt in range(attempts):
        scope.single()
        # Wait until the scope is actually armed: right after the previous capture it
        # reports STOP, and sending the frame then would capture nothing new.
        armed = time.monotonic() + 1.0
        while time.monotonic() < armed and scope.trigger_status() != "WAIT":
            time.sleep(0.02)
        time.sleep(0.25)
        link.port.reset_input_buffer()
        link.port.write(frame)
        link.port.flush()
        deadline = time.monotonic() + 1.0
        while time.monotonic() < deadline:
            if scope.trigger_status() == "STOP":
                break
            time.sleep(0.02)
        time.sleep(0.15)
        if scope.trigger_status() == "STOP":
            print(f"  triggered on attempt {attempt + 1}")
            triggered = True
            if screenshot is not None:
                save_screen(scope, screenshot)
                print(f"  screen {screenshot.name}")
            break
    if not triggered:
        print(f"  no trigger in {attempts} frames at this level")
    time_axis, voltage = capture_raw(scope, channel, depth)
    return time_axis, voltage, triggered


def save_screen(scope, path: Path) -> Path:
    """The scope hands out BMP whatever the extension says, so convert it properly."""
    raw = scope.screenshot(path.with_suffix(".bmp"))
    try:
        from PIL import Image  # noqa: PLC0415

        with Image.open(raw) as image:
            image.save(path, format="PNG")
        raw.unlink(missing_ok=True)
    except Exception:  # noqa: BLE001 - keep the BMP if Pillow is missing
        return raw
    return path


def busy_capture(scope, channel: int, depth: int, frame: bytes, link, tries: int = 12, want: str = "edges"):
    """Free-run the scope while frames go out and keep the most informative capture.

    A trigger is avoided on purpose: after a reboot the level, the sweep mode and the
    displayed acquisition all drift, and a wrong level silently captures idle. Here
    the scope just free-runs, frames are sent in a loop, and the capture with the most
    transitions (or the deepest excursion) wins.
    """
    from probe_bus_wire import capture_raw, levels  # noqa: PLC0415

    scope.write(":TRIGger:SWEep AUTO")
    scope.run()
    time.sleep(0.5)
    best_capture = None
    best_score = float("-inf")
    for _attempt in range(tries):
        # capture_raw stops the scope, so every iteration has to start it again,
        # otherwise all the reads return the same stale acquisition.
        scope.run()
        time.sleep(0.2)
        for _ in range(4):
            link.port.write(frame)
            link.port.flush()
            time.sleep(0.03)
        time.sleep(0.15)
        time_axis, voltage = capture_raw(scope, channel, depth)
        high, low, threshold = levels(voltage)
        crossings = sum(
            1 for index in range(1, len(voltage))
            if (voltage[index - 1] > threshold) != (voltage[index] > threshold)
        )
        if crossings < 4:
            continue
        score = crossings if want == "edges" else (high - min(voltage)) + crossings / 1000.0
        if score > best_score:
            best_score = score
            best_capture = (time_axis, voltage)
            print(f"  capture {_attempt + 1}: {crossings} crossings, min {min(voltage):+.2f} V, max {max(voltage):+.2f} V")
    if best_capture is None:
        print("  no capture with transitions: check the probe and the module power")
        return (), (), False
    return best_capture[0], best_capture[1], True


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--bench-scripts", default=None)
    parser.add_argument("--scope", default=DEFAULT_SCOPE)
    parser.add_argument("--channel", type=int, default=1)
    parser.add_argument("--scale", type=float, default=2.0)
    parser.add_argument("--offset", type=float, default=0.0, help="vertical offset, V")
    parser.add_argument("--edge-scale", type=float, default=None, help="V/div for the edge capture")
    parser.add_argument("--edge-offset", type=float, default=None, help="offset for the edge capture")
    parser.add_argument("--probe", type=float, default=10.0)
    parser.add_argument("--level", type=float, default=-0.5, help="trigger level, V; between idle and active for both termination cases")
    parser.add_argument(
        "--spike-level",
        type=float,
        default=-4.0,
        help="trigger level below the normal low level, so the ring itself is captured",
    )
    parser.add_argument("--request", default="010300000002")
    parser.add_argument("--label", default="")
    parser.add_argument("--name", default="n4via02-bus-ringing")
    parser.add_argument(
        "--no-screens",
        action="store_true",
        help="plots only: the scope's own screen keeps drawing its menus over the trace",
    )
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.mso5000 import Mso5000  # noqa: PLC0415

    from probe import Link  # noqa: PLC0415
    from probe_bus_wire import capture_raw, edge_report, levels  # noqa: PLC0415

    import matplotlib  # noqa: PLC0415

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt  # noqa: PLC0415

    IMAGES.mkdir(exist_ok=True)
    scope = Mso5000(args.scope, "MSO5074")
    link = Link(args.port, 9600, "N", timeout=0.5)
    try:
        scope.set_channel(
            args.channel, display=True, scale=args.scale, offset=args.offset, coupling="DC", probe=args.probe
        )
        scope.write(f":CHANnel{args.channel}:BWLimit 20M")
        scope.set_acquire_type("NORM")
        scope.write(":ACQuire:MDEPth 100000")
        scope.write(":TRIGger:SWEep NORMal")
        # Only the first edge of a frame: the holdoff is longer than the short gaps
        # between bits, so weak transitions inside the frame cannot trigger.
        scope.write(":TRIGger:HOLDoff 0.002")
        scope.run()
        time.sleep(1.0)
        print(f"scope {scope.idn}")
        state = scope.channel(args.channel)
        if abs(state.scale - args.scale) > 1e-9 or abs(state.probe - args.probe) > 1e-9:
            # After a reboot the scope sometimes keeps its own scale for the first
            # command; the capture is worthless at 20 V/div, so set it again.
            scope.set_channel(args.channel, scale=args.scale, probe=args.probe, offset=args.offset)
            state = scope.channel(args.channel)
        print(
            f"CH{args.channel}: {state.scale:g} V/div, offset {state.offset:+.3f} V, "
            f"{state.coupling}, probe {state.probe:g}X"
        )

        body = bytes.fromhex(args.request)
        frame = body + crc16(body).to_bytes(2, "little")
        print(f"request: {hexdump(frame)}")
        depth = int(scope.memory_depth())

        # A fixed trigger level is a trap: with 120 Ohm the idle is +0.25 V, so a
        # level of 1.5 V sits above the signal and the scope fires on noise. -0.5 V
        # lies between the levels in both termination cases.
        scope.edge_trigger(args.channel, slope="NEG", level=args.level)
        print(f"trigger: falling {args.level:+.2f} V")
        # The pictures are about the waveform: keep the decode bus off the screen so
        # its panel and labels do not cover the trace.
        scope.write(":BUS1:DISPlay OFF")
        scope.write(":BUS1:EVENt OFF")
        # Hide the right-side menu so it does not eat a quarter of the picture.
        scope.write(":SYSTem:KEY:PRESs MOFF")
        print(f"label: {args.label or '-'}")

        # 1. The whole frame: 10 ms across, one sample per microsecond, captured in
        # free-running mode while frames go out (no trigger to get wrong).
        scope.set_timebase(0.01, 0.0)
        time.sleep(0.4)
        frame_time, frame_volts, frame_ok = busy_capture(
            scope, args.channel, depth, frame, link, want="edges"
        )

        # 2. The same for the edge view: 1 ms across, ten samples per microsecond. The
        # deepest excursion decides which capture is kept, so the ring, when it exists,
        # is the one that ends up in the picture.
        scope.set_timebase(0.0001, 0.0)
        if args.edge_scale is not None:
            args.scale = args.edge_scale
        if args.edge_offset is not None:
            args.offset = args.edge_offset
        if args.edge_scale is not None or args.edge_offset is not None:
            scope.set_channel(args.channel, scale=args.scale, offset=args.offset)
            print(f"  edge view: {args.scale:g} V/div, offset {args.offset:+.2f} V")
        time.sleep(0.4)
        # A separate fast capture is only worth it when there is a deep ring to catch:
        # it is triggered below the normal low level. Otherwise the zoom is taken from
        # the frame capture, which already holds the levels and the edges.
        frame_high, frame_low, _frame_mid = levels(frame_volts)
        print(
            f"levels on the line: idle {frame_high:+.2f} V, active {frame_low:+.2f} V"
        )
        edge_time, edge_volts = frame_time, frame_volts
        if abs(args.spike_level - args.offset) <= 4.0 * args.scale:
            scope.write(":TRIGger:SWEep NORMal")
            scope.edge_trigger(args.channel, slope="NEG", level=args.spike_level)
            time.sleep(0.3)
            spike_time, spike_volts, spike_ok = capture(
                scope, args.channel, depth, frame, link, attempts=8
            )
            if spike_ok and spike_volts:
                print(f"  deep excursion caught, minimum {min(spike_volts):+.2f} V")
                edge_time, edge_volts = spike_time, spike_volts
            else:
                print("  no excursion below the spike level: zooming the frame instead")
        else:
            print(f"  {args.spike_level:+.1f} V is off screen at this scale: zooming the frame")
        if not edge_volts:
            raise SystemExit(3)

        high, low, threshold = levels(edge_volts)
        report = edge_report(edge_time, edge_volts, threshold)
        print(
            f"idle {report['idle']:+.2f} V, settled {report['settled']:+.2f} V, "
            f"undershoot {report['undershoot']:+.2f} V, rebound {report['rebound']:+.2f} V, "
            f"settle {report['settle_ns']:.0f} ns"
        )

        # The zoom keeps a fixed time window so both resolutions look alike: 40 us
        # around the deepest sample is 40 points at 1 MSa/s and 4000 at 100 MSa/s.
        worst = min(range(len(edge_volts)), key=lambda index: edge_volts[index])
        dt = edge_time[1] - edge_time[0]
        half = int(20e-6 / dt)
        start = max(0, worst - half)
        stop = min(len(edge_volts), worst + half)
        window = edge_volts[start:stop]
        worst_volts = min(window)
        peak_index = start + window.index(worst_volts)
        tail = window[-max(1, len(window) // 5) :]
        settled = sorted(tail)[len(tail) // 2]
        undershoot = worst_volts - settled
        print(
            f"deepest sample {worst_volts:+.2f} V, settled {settled:+.2f} V, "
            f"undershoot {undershoot:+.2f} V (window {len(window)} points, {dt * 1e9:.0f} ns each)"
        )

        figure, (top, bottom) = plt.subplots(2, 1, figsize=(10, 7), constrained_layout=True)
        top.plot(
            [(value - frame_time[0]) * 1000 for value in frame_time],
            frame_volts,
            linewidth=0.9,
            color="#1f4e79",
        )
        top.set_title(f"RS485 A-B, whole frame — {args.label or 'N/A'}")
        top.set_xlabel("time from the start of the capture, ms")
        top.set_ylabel("differential, V")
        top.grid(True, alpha=0.3)

        times_us = [(value - edge_time[peak_index]) * 1e6 for value in edge_time[start:stop]]
        bottom.plot(times_us, window, linewidth=1.2, color="#a61c00")
        bottom.axhline(settled, color="#666666", linestyle="--", linewidth=0.8)
        bottom.annotate(
            f"{worst_volts:+.2f} V",
            xy=(0.0, worst_volts),
            xytext=(times_us[int(len(times_us) * 0.25)], worst_volts + 0.6),
            arrowprops={"arrowstyle": "->", "color": "#333333"},
            fontsize=10,
        )
        bottom.annotate(
            f"settled {settled:+.2f} V",
            xy=(times_us[int(len(times_us) * 0.75)], settled),
            xytext=(times_us[int(len(times_us) * 0.25)], settled + 1.0),
            arrowprops={"arrowstyle": "->", "color": "#333333"},
            fontsize=10,
        )
        bottom.set_title(
            f"zoom on the deepest sample, {dt * 1e9:.0f} ns per sample"
        )
        bottom.set_xlabel("time from the deepest sample, us")
        bottom.set_ylabel("differential, V")
        bottom.grid(True, alpha=0.3)

        plot = IMAGES / f"{args.name}.png"
        figure.savefig(plot, dpi=150)
        plt.close(figure)
        print(f"plot   {plot}")
    finally:
        link.close()
        scope.close()


if __name__ == "__main__":
    main()
