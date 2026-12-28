"""E16 refinement: CH1 accuracy boundary near 7 V, three up/down cycles."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")

import serial
from bench_config import load_bench_config
from lab_bench import open_instrument

PORT = "COM6"
TIMEOUT = 0.35
PAUSE = 0.035
OUT = Path(r"D:\AI\HomeAssistantDev\.scratch\n4dac02_e16_ch1_threshold.json")
DOWN = [round(7.2 - 0.02 * i, 2) for i in range(31)]
UP = [round(6.6 + 0.02 * i, 2) for i in range(31)]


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


def read(port: serial.Serial, slave: int, address: int) -> tuple[int | None, str]:
    port.reset_input_buffer()
    port.write(frame(slave, 3, address, 1))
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


def main() -> None:
    bench = load_bench_config()
    results: list[dict[str, object]] = []
    with open_instrument(bench, bench.default_for("psu")) as psu, open_instrument(
        bench, bench.default_for("dmm")
    ) as dmm:
        with psu.outputs_disabled():
            psu.apply(1, 12.0, 0.1)
            psu.output(1, True)
            time.sleep(1.0)
            port = serial.Serial(PORT, 9600, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)
            try:
                for direction, supplies in (("down", DOWN), ("up", UP), ("down2", DOWN), ("up2", UP), ("down3", DOWN), ("up3", UP)):
                    for supply in supplies:
                        psu.apply(1, supply, 0.1)
                        time.sleep(0.5)
                        m = psu.measure(1)
                        ch1 = read(port, 1, 0x0000)
                        values = []
                        for _ in range(2):
                            r = dmm.read()
                            values.append(r.value)
                            time.sleep(0.2)
                        entry = {"direction": direction, "set_supply": supply, "psu_voltage": m.voltage, "psu_current": m.current, "ch1": ch1, "appa": values}
                        results.append(entry)
                        print(entry)
                psu.apply(1, 12.0, 0.1)
                time.sleep(1.0)
                print("final:", read(port, 1, 0x0000), dmm.read().value)
            finally:
                port.close()
                print("PSU end", psu.measure(1))
    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("saved", OUT)


if __name__ == "__main__":
    main()
