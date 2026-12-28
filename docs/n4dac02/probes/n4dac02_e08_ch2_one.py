"""One CH2 step 0.10 -> 10.00 V capture at 12 V."""
from __future__ import annotations

import sys
import time

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")
sys.path.insert(0, r"D:\AI\HomeAssistantDev\.scratch")

import serial
from bench_config import load_bench_config
from lab_bench import open_instrument
from n4dac02_e07_e08 import analyze, write


def main() -> None:
    bench = load_bench_config()
    with open_instrument(bench, bench.default_for("psu")) as psu, open_instrument(
        bench, bench.default_for("load")
    ) as load, open_instrument(bench, bench.default_for("scope")) as scope:
        with load.input_disabled(), psu.outputs_disabled():
            psu.apply(1, 12.0, 0.1)
            psu.output(1, True)
            time.sleep(1.0)
            port = serial.Serial("COM6", 9600, bytesize=8, parity="N", stopbits=1, timeout=0.4)
            try:
                print("low", write(port, 0x0001, 10))
                time.sleep(2.0)
                scope.set_channel(1, display=True, probe=10.0, scale=2.0, coupling="DC")
                scope.write(":CHANnel1:BWLimit 20M")
                scope.set_timebase(0.01)
                scope.write(":TRIGger:SWEep NORMal")
                scope.edge_trigger(1, slope="POSitive", level=1.0)
                scope.set_acquire_type("NORMal")
                scope.run(); time.sleep(0.2); scope.single(); time.sleep(0.2)
                print("write", write(port, 0x0001, 1000)); time.sleep(1.0)
                print("status", scope.trigger_status())
                scope.stop(); time.sleep(0.2)
                wf = scope.waveform(1)
                print(analyze(wf, (0.1, 1.0, 4.5, 9.0, 9.8, 10.0)))
                print(scope.measure_many(1))
                write(port, 0x0001, 500)
            finally:
                port.close()


if __name__ == "__main__":
    main()
