"""E33: the probe-plus-channel path — zero, noise and drift.

Nothing is connected to the circuit yet: the differential probe has its two inputs
shorted and the current probe has an empty closed jaw, which is what a "zero" looks
like for each. Both probes feed the scope, the channels are set the way the manual
for the probes asks (1 MOhm, DC, 20 MHz bandwidth, 10X attenuation for the 10 A
range), and the averaged measurements are taken every minute so the warm-up drift
is visible instead of being assumed.

After the warm-up the same numbers are taken once more: if the zero wandered, that
number is the floor for every later measurement.

Usage: python probe_scope_chain.py --minutes 20 --step 60
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

DEFAULT_BENCH = Path(r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
DEFAULT_SCOPE = "TCPIP0::192.168.1.51::5555::SOCKET"
ITEMS = ("VAVG", "VPP", "VRMS", "VMAX", "VMIN")


def bench_scripts(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    from_env = os.environ.get("LAB_BENCH_SCRIPTS")
    return Path(from_env) if from_env else DEFAULT_BENCH


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scope", default=DEFAULT_SCOPE)
    parser.add_argument("--bench-scripts", default=None)
    parser.add_argument("--minutes", type=float, default=20.0, help="warm-up window")
    parser.add_argument("--step", type=float, default=60.0, help="seconds between points")
    parser.add_argument("--averages", type=int, default=64)
    parser.add_argument("--ch1-scale", type=float, default=0.05, help="V/div for the volt probe")
    parser.add_argument("--ch2-scale", type=float, default=0.05, help="V/div for the current probe")
    parser.add_argument("--probe", type=float, default=10.0, help="channel attenuation for both")
    args = parser.parse_args()

    scripts = bench_scripts(args.bench_scripts)
    if not scripts.is_dir():
        print(f"no bench scripts at {scripts}")
        raise SystemExit(2)
    sys.path.insert(0, str(scripts))

    from drivers.mso5000 import Mso5000  # noqa: PLC0415

    scope = Mso5000(args.scope, "MSO5074")
    try:
        print(f"scope {scope.idn}")
        for channel, scale in ((1, args.ch1_scale), (2, args.ch2_scale)):
            scope.set_channel(
                channel, display=True, scale=scale, offset=0.0, coupling="DC", probe=args.probe
            )
            scope.write(f":CHANnel{channel}:BWLimit 20M")
        scope.set_acquire_type("AVER")
        scope.write(f":ACQuire:AVERages {args.averages}")
        scope.write(":TRIGger:EDGE:SOURce CHANnel1")
        scope.write(":TIMebase:MAIN:SCALe 0.0005")
        scope.run()
        time.sleep(2.0)

        for channel in (1, 2):
            state = scope.channel(channel)
            print(
                f"CH{state.channel}: {state.scale * 1000:.0f} mV/div, offset {state.offset:.3f} V, "
                f"{state.coupling}, probe {state.probe:g}X, "
                f"bandwidth {scope.query(f':CHANnel{state.channel}:BWLimit?').strip()}"
            )
        print(f"acquire {scope.acquire_type()}, averages {args.averages}")

        print("\n| t, min | CH1 VAVG, mV | CH1 VPP, mV | CH1 VRMS, mV | CH2 VAVG, mV | CH2 VPP, mV |")
        print("|---|---|---|---|---|---|")
        started = time.monotonic()
        first: dict[int, float | None] = {}
        rows = 0
        while time.monotonic() - started <= args.minutes * 60.0:
            values = {}
            for channel in (1, 2):
                values[channel] = {item: scope.measure(item, channel) for item in ITEMS}
            if not first:
                first = {channel: values[channel]["VAVG"] for channel in (1, 2)}
            elapsed = (time.monotonic() - started) / 60.0
            print(
                f"| {elapsed:.1f} | "
                f"{(values[1]['VAVG'] or 0) * 1000:+.3f} | {(values[1]['VPP'] or 0) * 1000:.3f} | "
                f"{(values[1]['VRMS'] or 0) * 1000:.3f} | {(values[2]['VAVG'] or 0) * 1000:+.3f} | "
                f"{(values[2]['VPP'] or 0) * 1000:.3f} |"
            )
            rows += 1
            time.sleep(max(0.0, args.step - ((time.monotonic() - started) % args.step)))

        print(f"\n{rows} points; comparing the first and the last VAVG")
        for channel in (1, 2):
            values = {item: scope.measure(item, channel) for item in ITEMS}
            delta = (values["VAVG"] or 0) - (first.get(channel) or 0)
            print(
                f"  CH{channel}: first {(first.get(channel) or 0) * 1000:+.3f} mV, "
                f"last {(values['VAVG'] or 0) * 1000:+.3f} mV, drift {delta * 1000:+.3f} mV, "
                f"noise {((values['VPP'] or 0)) * 1000:.3f} mV peak to peak"
            )
    finally:
        scope.close()


if __name__ == "__main__":
    main()
