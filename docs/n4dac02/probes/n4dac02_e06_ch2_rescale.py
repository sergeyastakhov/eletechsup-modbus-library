"""E06 CH2: re-measure the 10 V points with a wider scope range."""
from __future__ import annotations

import sys
import time

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
sys.path.insert(0, r"D:\AI\HomeAssistantDev\.scratch")

import serial
from bench_config import load_bench_config
from lab_bench import open_instrument
from n4dac02_e06_ch2 import read, write, measure

PORT = "COM6"
TIMEOUT = 0.4


def main() -> None:
    bench = load_bench_config()
    with open_instrument(bench, bench.default_for("psu")) as psu, open_instrument(
        bench, bench.default_for("load")
    ) as load, open_instrument(bench, bench.default_for("scope")) as scope:
        with load.input_disabled(), psu.outputs_disabled():
            port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)
            try:
                psu.apply(1, 12.0, 0.1)
                psu.output(1, True)
                time.sleep(1.0)
                scope.set_channel(1, display=True, probe=10.0, scale=0.5, coupling="AC")
                scope.write(":CHANnel1:BWLimit 20M")
                scope.set_timebase(0.02)
                for supply in (12.0, 24.0):
                    psu.apply(1, supply, 0.1)
                    time.sleep(1.0)
                    for loaded in (False, True):
                        if loaded:
                            load.set_mode("CC")
                            load.set_level(0.02, "CC")
                            load.input(True)
                            time.sleep(3.0)
                        write(port, 0x0001, 1000)
                        time.sleep(2.0)
                        scope.run()
                        time.sleep(1.0)
                        print(supply, "load" if loaded else "no-load", measure(scope), "PSU", psu.measure(1), "load", load.measure(), "stored", read(port, 0x0001))
                        if loaded:
                            load.input(False)
                            time.sleep(1.0)
            finally:
                port.close()
            load.input(False)
            psu.apply(1, 12.0, 0.1)
            time.sleep(0.5)
            port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)
            try:
                write(port, 0x0001, 500)
            finally:
                port.close()


if __name__ == "__main__":
    main()
