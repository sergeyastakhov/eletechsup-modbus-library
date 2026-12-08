"""Does the bus activity show up on the module's supply?

The probe is on VIN+/VIN-, the channel is AC coupled, so what is measured is the
ripple alone. Three states are compared: the bus silent for a second, the host polling
at about ten frames per second, and the host sending frames back to back. Averaging is
off on purpose: an averaging acquisition would hide exactly the kind of short bump that
a transmit burst would cause.

For each capture the peak-to-peak of the ripple is taken, and the median over ten
captures per state is reported. If transmitting loads the supply, the busy states must
show a clearly larger peak-to-peak than the silent one.

Usage: python probe_ripple_vs_bus.py COM6
"""

from __future__ import annotations

import argparse
import os
import statistics
import sys
import time
from pathlib import Path

from probe import crc16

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
    parser.add_argument("--scale", type=float, default=0.01, help="V/div, AC coupled")
    parser.add_argument("--probe", type=float, default=10.0)
    parser.add_argument("--captures", type=int, default=10)
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.mso5000 import Mso5000  # noqa: PLC0415

    from probe import Link  # noqa: PLC0415
    from probe_bus_wire import capture_raw  # noqa: PLC0415

    body = bytes((args.unit, 0x03, 0x00, 0x00, 0x00, 0x02))
    frame = body + crc16(body).to_bytes(2, "little")

    scope = Mso5000(args.scope, "MSO5074")
    link = Link(args.port, 9600, "N", timeout=0.5)

    def grab(label: str, send, pause: float) -> tuple[float, float, float]:
        peaks: list[float] = []
        rms: list[float] = []
        for _ in range(args.captures):
            scope.run()
            time.sleep(0.12)
            if send is not None:
                send(pause)
            time.sleep(0.05)
            # The scope's own measurement is used instead of reading the deep memory:
            # after a RAW transfer the instrument keeps serving the same buffer, which
            # made three different states look identical.
            peak = scope.measure("VPP", args.channel)
            value = scope.measure("VRMS", args.channel)
            peaks.append((peak or 0.0) * 1000.0)
            rms.append((value or 0.0) * 1000.0)
        print(
            f"{label}: VPP median {statistics.median(peaks):5.2f} mV (min {min(peaks):.2f}, "
            f"max {max(peaks):.2f}), VRMS median {statistics.median(rms):5.2f} mV"
        )
        return statistics.median(peaks), max(peaks), statistics.median(rms)

    try:
        scope.set_channel(
            args.channel, display=True, scale=args.scale, offset=0.0, coupling="AC", probe=args.probe
        )
        scope.write(f":CHANnel{args.channel}:BWLimit 20M")
        scope.set_acquire_type("NORM")
        scope.write(":ACQuire:MDEPth 100000")
        scope.set_timebase(0.01, 0.0)
        scope.write(":TRIGger:SWEep AUTO")
        scope.run()
        time.sleep(1.0)
        print(f"scope {scope.idn}; CH{args.channel} {args.scale * 1000:.0f} mV/div, AC, {args.probe:g}X")
        print("probe on VIN+/VIN-, no averaging\n")

        def paced(pause: float) -> None:
            started = time.monotonic()
            while time.monotonic() - started < 0.09:
                link.port.write(frame)
                link.port.flush()
                time.sleep(pause)

        def burst(pause: float) -> None:
            started = time.monotonic()
            while time.monotonic() - started < 0.09:
                link.port.write(frame)
                link.port.flush()

        silent_median, silent_max, silent_rms = grab("bus silent   ", None, 0.0)
        time.sleep(0.5)
        paced_median, paced_max, paced_rms = grab("polling 10/s ", paced, 0.1)
        time.sleep(0.5)
        burst_median, burst_max, burst_rms = grab("back to back ", burst, 0.0)

        print()
        print(f"difference against silent: polling {paced_median - silent_median:+.2f} mV, "
              f"back to back {burst_median - silent_median:+.2f} mV")
        print(f"VRMS against silent: polling {paced_rms - silent_rms:+.2f} mV, "
              f"back to back {burst_rms - silent_rms:+.2f} mV")
        if max(paced_max, burst_max) - silent_max < 1.0:
            print("no correlation: the bus activity does not change the supply ripple")
        else:
            print("there is a difference: transmitting does load the supply")
    finally:
        link.close()
        scope.close()


if __name__ == "__main__":
    main()
