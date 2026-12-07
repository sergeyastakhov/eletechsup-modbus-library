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
    scope, channel: int, depth: int, frame: bytes, link, attempts: int = 8
) -> tuple[tuple[float, ...], tuple[float, ...], bool]:
    """Arm the scope and send frames until it actually triggers.

    A trigger placed below the normal low level fires only on the rare deep ring, so
    one attempt is not enough: the frame is repeated until the scope reports STOP.
    Returns the capture and whether a trigger happened at all.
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


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--bench-scripts", default=None)
    parser.add_argument("--scope", default=DEFAULT_SCOPE)
    parser.add_argument("--channel", type=int, default=1)
    parser.add_argument("--scale", type=float, default=2.0)
    parser.add_argument("--probe", type=float, default=10.0)
    parser.add_argument("--level", type=float, default=1.5)
    parser.add_argument(
        "--spike-level",
        type=float,
        default=-4.0,
        help="trigger level below the normal low level, so the ring itself is captured",
    )
    parser.add_argument("--request", default="010300000002")
    parser.add_argument("--label", default="")
    parser.add_argument("--name", default="n4via02-bus-ringing")
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.mso5000 import Mso5000  # noqa: PLC0415

    from probe import Link  # noqa: PLC0415
    from probe_bus_wire import edge_report, levels  # noqa: PLC0415

    import matplotlib  # noqa: PLC0415

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt  # noqa: PLC0415

    IMAGES.mkdir(exist_ok=True)
    scope = Mso5000(args.scope, "MSO5074")
    link = Link(args.port, 9600, "N", timeout=0.5)
    try:
        scope.set_channel(
            args.channel, display=True, scale=args.scale, offset=0.0, coupling="DC", probe=args.probe
        )
        scope.write(f":CHANnel{args.channel}:BWLimit 20M")
        scope.set_acquire_type("NORM")
        scope.write(":ACQuire:MDEPth 100000")
        scope.edge_trigger(args.channel, slope="NEG", level=args.level)
        scope.write(":TRIGger:SWEep NORMal")
        # Only the first edge of a frame: the holdoff is longer than the short gaps
        # between bits, so weak transitions inside the frame cannot trigger.
        scope.write(":TRIGger:HOLDoff 0.002")
        scope.run()
        time.sleep(1.0)
        print(f"scope {scope.idn}")
        print(f"label: {args.label or '-'}")

        body = bytes.fromhex(args.request)
        frame = body + crc16(body).to_bytes(2, "little")
        print(f"request: {hexdump(frame)}")

        depth = int(scope.memory_depth())

        # 1. The whole frame: 10 ms across, one sample per microsecond.
        scope.set_timebase(0.01, 0.0)
        time.sleep(0.5)
        frame_time, frame_volts, _frame_triggered = capture(scope, args.channel, depth, frame, link)
        save_screen(scope, IMAGES / f"{args.name}-scope-frame.png")

        # 2. The worst excursion: 1 ms across, ten samples per microsecond, triggered
        # below the normal low level so the capture centres on the ring itself. On a
        # terminated line that level may never be reached, which is the finding; the
        # edge is then captured at the ordinary level instead.
        scope.set_timebase(0.0001, 0.0)
        scope.edge_trigger(args.channel, slope="NEG", level=args.spike_level)
        time.sleep(0.5)
        edge_time: tuple[float, ...] = ()
        edge_volts: tuple[float, ...] = ()
        spike_seen = False
        for attempt in range(3):
            edge_time, edge_volts, triggered = capture(
                scope, args.channel, depth, frame, link, attempts=8
            )
            if triggered:
                spike_seen = True
                break
            print(
                f"  no excursion below {args.spike_level:+.1f} V in 8 frames "
                f"(try {attempt + 1} of 3)"
            )
        if spike_seen:
            print(f"  the line went below {args.spike_level:+.1f} V")
        else:
            print("  no deep ring: capturing the ordinary edge instead")
            scope.edge_trigger(args.channel, slope="NEG", level=args.level)
            time.sleep(0.3)
            edge_time, edge_volts, _triggered = capture(scope, args.channel, depth, frame, link)
        screenshot = save_screen(scope, IMAGES / f"{args.name}-scope-edge.png")

        high, low, threshold = levels(edge_volts)
        report = edge_report(edge_time, edge_volts, threshold)
        print(
            f"idle {report['idle']:+.2f} V, settled {report['settled']:+.2f} V, "
            f"undershoot {report['undershoot']:+.2f} V, rebound {report['rebound']:+.2f} V, "
            f"settle {report['settle_ns']:.0f} ns"
        )

        worst = min(range(len(edge_volts)), key=lambda index: edge_volts[index])
        dt = edge_time[1] - edge_time[0]
        start = max(0, worst - int(1e-6 / dt))
        stop = min(len(edge_volts), worst + int(6e-6 / dt))
        window = edge_volts[start:stop]
        worst_volts = min(window)
        peak_index = start + window.index(worst_volts)
        tail = edge_volts[min(len(edge_volts) - 1, stop + int(2e-6 / dt)) :]
        recovered = sorted(tail)[len(tail) // 2] if tail else 0.0
        recovery_ns = 0.0
        band = 0.1 * abs(report["idle"] - recovered)
        for index in range(peak_index, min(len(edge_volts), peak_index + int(60e-6 / dt))):
            if abs(edge_volts[index] - recovered) > band:
                recovery_ns = (edge_time[index] - edge_time[peak_index]) * 1e9
        print(
            f"worst excursion {worst_volts:+.2f} V at {(edge_time[peak_index] - edge_time[0]) * 1e3:+.2f} ms "
            f"into the capture, back to {recovered:+.2f} V after {recovery_ns:.0f} ns"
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
        bottom.axhline(recovered, color="#666666", linestyle="--", linewidth=0.8)
        bottom.annotate(
            f"{worst_volts:+.2f} V",
            xy=(0.0, worst_volts),
            xytext=(times_us[int(len(times_us) * 0.35)], worst_volts + 0.8),
            arrowprops={"arrowstyle": "->", "color": "#333333"},
            fontsize=10,
        )
        bottom.annotate(
            f"back to {recovered:+.2f} V after {recovery_ns:.0f} ns",
            xy=(times_us[int(len(times_us) * 0.6)], recovered),
            xytext=(times_us[int(len(times_us) * 0.3)], recovered + 2.0),
            arrowprops={"arrowstyle": "->", "color": "#333333"},
            fontsize=10,
        )
        bottom.set_title("the worst excursion, 10 ns per sample")
        bottom.set_xlabel("time from the worst sample, us")
        bottom.set_ylabel("differential, V")
        bottom.grid(True, alpha=0.3)

        plot = IMAGES / f"{args.name}.png"
        figure.savefig(plot, dpi=150)
        plt.close(figure)
        print(f"plot   {plot}")
        print(f"screen {screenshot}")
    finally:
        link.close()
        scope.close()


if __name__ == "__main__":
    main()
