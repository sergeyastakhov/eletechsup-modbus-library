"""E34, E40: frames as they look on the wire, decoded from the waveform.

The scope's own UART decoder is not available on this firmware (``:BUS1:MODE UART``
is rejected and the UART subsystem answers nothing), so the stream is decoded here.
The differential probe sees A-B; RS485 idles high, so every frame starts with a
falling edge. One request is sent from COM6 while the scope is armed on that edge,
the capture is wide enough to hold the request and the answer, and every frame in it
is decoded at 9600 baud and checked against its CRC.

The same capture gives the edges for E40: the fall time of the first edge between 10
and 90 % of the swing, and the level swing. Run it with and without the 120 Ohm
terminator at the far end and compare - the label is only a label, the terminator is
physical.

Usage:
  python probe_bus_wire.py --label "no terminator"
  python probe_bus_wire.py --label "120 Ohm at the far end"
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


def bench_scripts(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    from_env = os.environ.get("LAB_BENCH_SCRIPTS")
    return Path(from_env) if from_env else DEFAULT_BENCH


def _percentile(ordered: list[float], fraction: float) -> float:
    if not ordered:
        return 0.0
    position = min(len(ordered) - 1, max(0, int(len(ordered) * fraction)))
    return ordered[position]


def levels(
    volts: tuple[float, ...], high_fraction: float = 0.75, low_fraction: float = 0.10
) -> tuple[float, float, float]:
    """Idle and active levels from percentiles, so ringing spikes do not skew them.

    In a capture that is almost entirely idle both percentiles land on the idle level
    and the threshold collapses; the caller then passes fractions closer to the ends
    (0.99 and 0.01) to still see the short active part.
    """
    ordered = sorted(volts)
    high = _percentile(ordered, high_fraction)
    low = _percentile(ordered, low_fraction)
    return high, low, (high + low) / 2.0


def decode_frames(
    time_axis: tuple[float, ...],
    volts: tuple[float, ...],
    baud: int,
    threshold: float | None = None,
) -> tuple[list[list[int]], float]:
    """Decode every 8N1 frame in the capture; returns the frames and the fall time.

    Byte positions are computed from the time axis in floating point, so the framing
    cannot drift along the frame; the idle and active levels come from percentiles,
    so the overshoot on an unterminated line does not move the threshold.
    """
    if len(volts) < 40:
        return [], 0.0
    high, low, computed = levels(volts)
    if threshold is None:
        threshold = computed
    span = high - low
    if span <= 0:
        return [], 0.0
    dt = time_axis[1] - time_axis[0]
    bit_samples = (1.0 / baud) / dt

    def level_at(index: int) -> int:
        if index >= len(volts) or index < 0:
            return 1
        window = volts[max(0, index - 1) : index + 2]
        return 1 if sum(window) / len(window) > threshold else 0

    raw_edges = [
        index for index in range(1, len(volts)) if volts[index - 1] > threshold >= volts[index]
    ]
    # Ringing makes several crossings out of one transition: keep the first of a burst.
    edges: list[int] = []
    for edge in raw_edges:
        if not edges or edge - edges[-1] > 0.5 * bit_samples:
            edges.append(edge)

    def decode_byte(edge: int) -> int | None:
        if level_at(int(edge + 0.5 * bit_samples)) != 0:
            return None
        bits = [level_at(int(edge + (position + 1.5) * bit_samples)) for position in range(9)]
        if bits[8] != 1:
            return None
        return sum(bit << position for position, bit in enumerate(bits[:8]))

    frames: list[list[int]] = []
    index = 0
    while index < len(edges):
        value = decode_byte(edges[index])
        if value is None:
            index += 1
            continue
        frame = [value]
        cursor = edges[index] + 10 * bit_samples
        index += 1
        while True:
            # Edges inside the byte just decoded sit before the cursor; skip them.
            while index < len(edges) and edges[index] < cursor - 0.35 * bit_samples:
                index += 1
            if index >= len(edges) or abs(edges[index] - cursor) > 0.35 * bit_samples:
                break
            following = decode_byte(edges[index])
            if following is None:
                index += 1
                break
            frame.append(following)
            cursor = edges[index] + 10 * bit_samples
            index += 1
        frames.append(frame)

    fall_time = 0.0
    if edges:
        first = edges[0]
        before = max(volts[max(0, first - int(2 * bit_samples)) : first] or [high])
        after = min(volts[first : first + int(2 * bit_samples)] or [low])
        top = before - 0.1 * (before - after)
        bottom = after + 0.1 * (before - after)
        start_index = first
        while start_index > 0 and volts[start_index] < top:
            start_index -= 1
        end_index = start_index
        while end_index < len(volts) and volts[end_index] > bottom:
            end_index += 1
        if end_index > start_index:
            fall_time = (time_axis[end_index] - time_axis[start_index]) * 1e9
    return frames, fall_time


def describe(frame: list[int]) -> str:
    raw = bytes(frame)
    text = f"{len(frame)} bytes: {hexdump(raw)}"
    if len(frame) >= 4 and raw[-2:] == crc16(raw[:-2]).to_bytes(2, "little"):
        text += " [crc ok]"
        if raw[1] == 0x03 and raw[2] and len(raw) >= 3 + raw[2] + 2:
            payload = raw[3 : 3 + raw[2]]
            words = [int.from_bytes(payload[i : i + 2], "big") for i in range(0, len(payload) - 1, 2)]
            text += f" FC03 from {raw[0]:02X}, words {words}"
        elif raw[1] == 0x06:
            text += f" FC06 echo from {raw[0]:02X}"
    else:
        text += " [crc mismatch]"
    return text


def capture_raw(scope, channel: int, depth: int, block: int = 50_000) -> tuple[tuple[float, ...], tuple[float, ...]]:
    """Read the whole deep memory: the scope only gives it out in RAW blocks.

    The acquisition must be stopped first - while it is armed the scope refuses to
    serve the memory and every transfer ends in a timeout.
    """
    scope.stop()
    time.sleep(0.3)
    scope.write(f":WAVeform:SOURce CHANnel{channel}")
    scope.write(":WAVeform:MODE RAW")
    scope.write(":WAVeform:FORMat BYTE")
    samples = bytearray()
    start = 1
    while start <= depth:
        stop = min(start + block - 1, depth)
        scope.write(f":WAVeform:STARt {start}")
        scope.write(f":WAVeform:STOP {stop}")
        chunk = scope.transport.query_binary(":WAVeform:DATA?", datatype="B", timeout=30.0)
        if not chunk:
            break
        samples += chunk
        start = stop + 1
    x_increment = scope.transport.query_float(":WAVeform:XINCrement?")
    x_origin = scope.transport.query_float(":WAVeform:XORigin?")
    x_reference = scope.transport.query_float(":WAVeform:XREFerence?")
    y_increment = scope.transport.query_float(":WAVeform:YINCrement?")
    y_origin = scope.transport.query_float(":WAVeform:YORigin?")
    y_reference = scope.transport.query_float(":WAVeform:YREFerence?")
    voltage = tuple((sample - y_origin - y_reference) * y_increment for sample in samples)
    time_axis = tuple(
        (index - x_reference) * x_increment + x_origin for index in range(len(voltage))
    )
    return time_axis, voltage


def profile(voltage: tuple[float, ...]) -> str:
    if not voltage:
        return "no samples"
    ordered = sorted(voltage)
    def at(fraction: float) -> float:
        return ordered[min(len(ordered) - 1, int(len(ordered) * fraction))]
    return (
        f"p1 {at(0.01):+.2f}, p25 {at(0.25):+.2f}, median {at(0.5):+.2f}, "
        f"p75 {at(0.75):+.2f}, p99 {at(0.99):+.2f}, min {ordered[0]:+.2f}, "
        f"max {ordered[-1]:+.2f} V"
    )


def edge_times(
    time_axis: tuple[float, ...], volts: tuple[float, ...], threshold: float
) -> tuple[float, float]:
    """10-90 % time of the first falling and the first rising edge, in nanoseconds."""

    def transition(index: int, rising: bool) -> float:
        window = int(len(volts) * 0.002) + 5
        before_slice = volts[max(0, index - window) : index] or [volts[index]]
        after_slice = volts[index : index + window] or [volts[index]]
        start_level = sum(before_slice) / len(before_slice)
        end_level = sum(after_slice) / len(after_slice)
        if abs(end_level - start_level) < 1e-6:
            return 0.0
        low = min(start_level, end_level)
        high = max(start_level, end_level)
        ten = low + 0.1 * (high - low)
        ninety = low + 0.9 * (high - low)
        cursor = index
        while cursor > 0 and (
            volts[cursor] > ninety if not rising else volts[cursor] < ninety
        ):
            cursor -= 1
        ninety_index = cursor
        while cursor < len(volts) and (
            volts[cursor] > ten if not rising else volts[cursor] < ten
        ):
            cursor += 1
        ten_index = cursor
        if ten_index <= ninety_index:
            return 0.0
        return (time_axis[ten_index] - time_axis[ninety_index]) * 1e9

    falling = [
        index for index in range(1, len(volts)) if volts[index - 1] > threshold >= volts[index]
    ]
    rising = [
        index for index in range(1, len(volts)) if volts[index - 1] <= threshold < volts[index]
    ]
    fall = transition(falling[0], False) if falling else 0.0
    rise = 0.0
    if falling:
        later = [index for index in rising if index > falling[0]]
        if later:
            rise = transition(later[0], True)
    return fall, rise


def edge_report(
    time_axis: tuple[float, ...], volts: tuple[float, ...], threshold: float
) -> dict[str, float]:
    """Ringing on an unterminated line is the finding, so measure it, not 10-90 %.

    The measurement stays inside the low period of the first falling edge: the line
    goes back high on the next bit, and a settle time computed across that would be
    meaningless.
    """
    falling = [
        index for index in range(1, len(volts)) if volts[index - 1] > threshold >= volts[index]
    ]
    report = {
        "idle": 0.0,
        "settled": 0.0,
        "undershoot": 0.0,
        "rebound": 0.0,
        "settle_ns": 0.0,
        "low_ns": 0.0,
    }
    if not falling:
        return report
    edge = falling[0]
    idle_slice = volts[max(0, edge - 2000) : edge] or [volts[0]]
    report["idle"] = sum(idle_slice) / len(idle_slice)
    end = len(volts)
    for index in range(edge + 1, len(volts)):
        if volts[index] > threshold:
            end = index
            break
    window = volts[edge:end]
    if not window:
        return report
    report["low_ns"] = (time_axis[min(end, len(time_axis) - 1)] - time_axis[edge]) * 1e9
    tail = window[-max(1, len(window) // 5) :]
    settled = sorted(tail)[len(tail) // 2]
    report["settled"] = settled
    report["undershoot"] = min(window) - settled
    report["rebound"] = max(window) - settled
    band = 0.1 * abs(report["idle"] - settled)
    last = edge
    for offset, value in enumerate(window):
        if abs(value - settled) > band:
            last = edge + offset
    report["settle_ns"] = (time_axis[last] - time_axis[edge]) * 1e9
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", default="COM6")
    parser.add_argument("--bench-scripts", default=None)
    parser.add_argument("--scope", default=DEFAULT_SCOPE)
    parser.add_argument("--channel", type=int, default=1)
    parser.add_argument("--scale", type=float, default=2.0, help="V/div for the differential probe")
    parser.add_argument("--probe", type=float, default=10.0)
    parser.add_argument("--level", type=float, default=1.5, help="trigger level, V")
    parser.add_argument("--timebase", type=float, default=0.01, help="s/div")
    parser.add_argument(
        "--edges-only",
        action="store_true",
        help="short window for the edges: measures rise and fall instead of decoding",
    )
    parser.add_argument("--baud", type=int, default=9600)
    parser.add_argument("--label", default="", help="what is connected right now, for the record")
    parser.add_argument("--request", default="010300000002")
    parser.add_argument("--attempts", type=int, default=3)
    args = parser.parse_args()
    if args.edges_only and args.timebase == 0.01:
        args.timebase = 0.0001

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.mso5000 import Mso5000  # noqa: PLC0415

    from probe import Link  # noqa: PLC0415

    scope = Mso5000(args.scope, "MSO5074")
    link = Link(args.port, args.baud, "N", timeout=1.0)
    try:
        scope.set_channel(
            args.channel, display=True, scale=args.scale, offset=0.0, coupling="DC", probe=args.probe
        )
        scope.write(f":CHANnel{args.channel}:BWLimit 20M")
        scope.set_acquire_type("NORM")
        # One sample per bit is not a decode: the screen-resolution mode gives 1000
        # points over the whole window, so the deep memory is requested explicitly.
        scope.write(":ACQuire:MDEPth 100000")
        scope.set_timebase(args.timebase, 0.0)
        scope.edge_trigger(args.channel, slope="NEG", level=args.level)
        # AUTO sweep fires on its own before the frame arrives and captures idle;
        # NORMAL waits for the real edge.
        scope.write(":TRIGger:SWEep NORMal")
        scope.run()
        time.sleep(1.5)
        print(f"scope {scope.idn}")
        print(
            f"CH{args.channel}: {args.scale:g} V/div, probe {args.probe:g}X, "
            f"{args.timebase * 1000:g} ms/div, trigger falling {args.level:g} V"
        )
        print(f"memory depth {scope.memory_depth() / 1000:.0f} kpts, "
              f"sample rate {scope.sample_rate() / 1e6:.1f} MSa/s")
        print(f"label: {args.label or '-'}")

        body = bytes.fromhex(args.request)
        frame = body + crc16(body).to_bytes(2, "little")
        print(f"request to send: {hexdump(frame)}")

        frames: list[list[int]] = []
        fall = 0.0
        swing = 0.0
        depth = int(scope.memory_depth())
        for attempt in range(args.attempts):
            scope.single()
            time.sleep(0.3)
            link.port.reset_input_buffer()
            link.port.write(frame)
            link.port.flush()
            deadline = time.monotonic() + 2.5
            status = ""
            while time.monotonic() < deadline:
                status = scope.trigger_status()
                if status == "TRIGGERED":
                    break
                time.sleep(0.02)
            time.sleep(0.2)
            time_axis, voltage = capture_raw(scope, args.channel, depth)
            high, low, threshold = levels(voltage)
            crossings = sum(
                1
                for index in range(1, len(voltage))
                if (voltage[index - 1] > threshold) != (voltage[index] > threshold)
            )
            print(f"  trigger {status}, capture from {time_axis[0] * 1000:+.3f} ms, "
                  f"crossings {crossings}")
            swing = high - low
            if args.edges_only:
                report = edge_report(time_axis, voltage, threshold)
                print(
                    f"attempt {attempt + 1}: idle {report['idle']:+.2f} V, "
                    f"settled {report['settled']:+.2f} V, "
                    f"undershoot {report['undershoot']:+.2f} V, "
                    f"rebound {report['rebound']:+.2f} V, "
                    f"settle {report['settle_ns']:.0f} ns"
                )
                print(
                    f"  scope says VTOP {scope.measure('VTOP', args.channel)}, "
                    f"VBASE {scope.measure('VBASE', args.channel)}, "
                    f"rise {scope.measure('RTIMe', args.channel)}, "
                    f"fall {scope.measure('FTIMe', args.channel)}"
                )
                if attempt + 1 >= args.attempts:
                    break
                continue
            frames, fall = decode_frames(time_axis, voltage, args.baud)
            print(
                f"attempt {attempt + 1}: {len(voltage)} samples, swing {swing:.3f} V, "
                f"fall 10-90 % {fall:.0f} ns, frames {len(frames)}"
            )
            print(f"  levels: {profile(voltage)}")
            if len(frames) >= 2:
                break

        if args.edges_only:
            return

        if not frames:
            print("nothing decoded: check that the probe is on A(+)/B(-) and the trigger level")
            raise SystemExit(3)

        print()
        for number, decoded in enumerate(frames, start=1):
            print(f"  frame {number}: {describe(decoded)}")
        print(f"\nlevels: swing {swing:.3f} V, first fall time 10-90 % {fall:.0f} ns")

        expected = frame
        if frames and bytes(frames[0]) == expected:
            print("the first frame on the wire is exactly the request that was sent")
        if len(frames) >= 2 and len(frames[1]) >= 4:
            answer = bytes(frames[1])
            if answer[-2:] == crc16(answer[:-2]).to_bytes(2, "little"):
                elapsed = "answer decoded and its CRC is valid"
                print(elapsed)
    finally:
        link.close()
        scope.close()


if __name__ == "__main__":
    main()
