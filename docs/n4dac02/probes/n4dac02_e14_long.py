"""E14: 30 minute stability run, 15 min at 12 V and 15 min at 24 V.

CH1 is held at 5 V with DL3031A CC 20 mA; CH2 is held at 10 V without a load.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")

import serial
from bench_config import load_bench_config
from lab_bench import open_instrument

OUT = Path(r"D:\AI\HomeAssistantDev\.scratch\n4dac02_e14_long.jsonl")
PORT = "COM6"
TIMEOUT = 0.4
PAUSE = 0.035
SEGMENT_SECONDS = 15 * 60
SAMPLE_SECONDS = 5


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def frame(slave: int, function: int, address: int, value: int) -> bytes:
    body = bytes((slave, function, address >> 8, address & 0xFF, value >> 8, value & 0xFF))
    crc = crc16(body)
    return body + bytes((crc & 0xFF, crc >> 8))


def write(port: serial.Serial, address: int, value: int) -> str:
    port.reset_input_buffer()
    port.write(frame(1, 6, address, value))
    port.flush()
    response = port.read(8)
    time.sleep(PAUSE)
    return response.hex(" ").upper() if response else "no answer"


def read(port: serial.Serial, address: int) -> tuple[int | None, str]:
    port.reset_input_buffer()
    port.write(frame(1, 3, address, 1))
    port.flush()
    header = port.read(3)
    if len(header) < 3:
        time.sleep(PAUSE)
        return None, "no header"
    if header[1] & 0x80:
        rest = port.read(2)
        time.sleep(PAUSE)
        return None, f"exception {header[2]} ({rest.hex(' ')})"
    byte_count = header[2]
    body = port.read(byte_count + 2)
    time.sleep(PAUSE)
    if len(body) < byte_count + 2:
        return None, f"short {body.hex(' ')}"
    return int.from_bytes(body[:2], "big"), "ok"


def sample(psu: object, load: object, dmm: object, serial_port: serial.Serial) -> dict[str, object]:
    r = dmm.read()  # type: ignore[attr-defined]
    psu_m = psu.measure(1)  # type: ignore[attr-defined]
    load_m = load.measure()  # type: ignore[attr-defined]
    return {
        "time": datetime.now().isoformat(timespec="seconds"),
        "psu_v": psu_m.voltage,
        "psu_i": psu_m.current,
        "psu_p": psu_m.power,
        "load_v": load_m.voltage,
        "load_i": load_m.current,
        "load_p": load_m.power,
        "appa": r.value,
        "appa_range": r.range_name,
        "ch1": read(serial_port, 0x0000),
        "ch2": read(serial_port, 0x0001),
    }


def main() -> None:
    bench = load_bench_config()
    with (
        open_instrument(bench, bench.default_for("psu")) as psu,
        open_instrument(bench, bench.default_for("dmm")) as dmm,
        open_instrument(bench, bench.default_for("load")) as load,
    ):
        with load.input_disabled(), psu.outputs_disabled():
            psu.apply(1, 12.0, 0.1)
            psu.output(1, True)
            time.sleep(1.0)
            port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)
            try:
                print("CH1 set 500:", write(port, 0x0000, 500))
                print("CH2 set 1000:", write(port, 0x0001, 1000))
                time.sleep(2.0)
            finally:
                port.close()
            load.set_mode("CC")
            load.set_level(0.02, "CC")
            load.input(True)
            time.sleep(3.0)
            with OUT.open("w", encoding="utf-8") as stream:
                for segment, supply in enumerate((12.0, 24.0)):
                    if segment:
                        psu.apply(1, supply, 0.1)
                        time.sleep(10.0)
                    start = time.monotonic()
                    print(f"segment {supply:.0f} V starts at {datetime.now().isoformat(timespec='seconds')}")
                    last_print = 0.0
                    while True:
                        elapsed = time.monotonic() - start
                        if elapsed >= SEGMENT_SECONDS:
                            break
                        port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)
                        try:
                            entry = sample(psu, load, dmm, port)
                        finally:
                            port.close()
                        entry["elapsed_s"] = round(elapsed, 1)
                        entry["supply_set"] = supply
                        stream.write(json.dumps(entry, ensure_ascii=False) + "\n")
                        stream.flush()
                        if elapsed - last_print >= 60:
                            print(f"t={elapsed:.0f}s supply={supply:.0f} {entry}")
                            last_print = elapsed
                        time.sleep(max(0.0, SAMPLE_SECONDS - (time.monotonic() - start - elapsed)))
            load.input(False)
            psu.apply(1, 12.0, 0.1)
            time.sleep(1.0)
            port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)
            try:
                print("restore CH1=500:", write(port, 0x0000, 500))
                print("restore CH2=500:", write(port, 0x0001, 500))
                time.sleep(1.0)
                print("final:", read(port, 0x0000), read(port, 0x0001), "APPA", dmm.read().value)
            finally:
                port.close()
            print("PSU end", psu.measure(1))


if __name__ == "__main__":
    main()
