"""E12: set non-default address/speed/coefficients/output, write speed code 5, observe reset."""

from __future__ import annotations

import sys
import time

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")

import serial
from bench_config import load_bench_config
from lab_bench import open_instrument

PORT = "COM6"
TIMEOUT = 0.4
PAUSE = 0.035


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


def open_port(baud: int) -> serial.Serial:
    return serial.Serial(PORT, baud, bytesize=8, parity="N", stopbits=1, timeout=TIMEOUT)


def write(port: serial.Serial, slave: int, address: int, value: int) -> str:
    port.reset_input_buffer()
    port.write(frame(slave, 6, address, value))
    port.flush()
    response = port.read(8)
    time.sleep(PAUSE)
    return response.hex(" ").upper() if response else "no answer"


def read(port: serial.Serial, slave: int, address: int) -> tuple[int | None, str]:
    port.reset_input_buffer()
    port.write(frame(slave, 3, address, 1))
    port.flush()
    header = port.read(3)
    if len(header) < 3:
        time.sleep(PAUSE)
        return None, f"no header {header.hex(' ')}"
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


def power_cycle(psu: object) -> None:
    psu.output(1, False)  # type: ignore[attr-defined]
    time.sleep(0.4)
    psu.output(1, True)  # type: ignore[attr-defined]
    time.sleep(2.0)


def main() -> None:
    bench = load_bench_config()
    with open_instrument(bench, bench.default_for("psu")) as psu, open_instrument(
        bench, bench.default_for("dmm")
    ) as dmm:
        with psu.outputs_disabled():
            psu.apply(1, 12.0, 0.1)
            psu.output(1, True)
            time.sleep(1.0)
            print("PSU", psu.measure(1))
            port = open_port(9600)
            try:
                print("defaults:", read(port, 1, 0x000E), read(port, 1, 0x000F), read(port, 1, 0x0007), read(port, 1, 0x0008), read(port, 1, 0x0000), read(port, 1, 0x0001))
                print("write address 2 at slave 1:", write(port, 1, 0x000E, 2))
                time.sleep(0.3)
                print("write speed 4 at slave 2:", write(port, 2, 0x000F, 4))
                time.sleep(0.3)
                print("read before cycle at 9600 slave 2:", read(port, 2, 0x000F))
            finally:
                port.close()
            power_cycle(psu)
            port = open_port(19200)
            try:
                print("after cycle 19200 slave 2:", read(port, 2, 0x000E), read(port, 2, 0x000F))
                print("write coeff CH1 1010:", write(port, 2, 0x0007, 1010))
                print("write coeff CH2 990:", write(port, 2, 0x0008, 990))
                print("write CH1 100:", write(port, 2, 0x0000, 100))
                print("write CH2 200:", write(port, 2, 0x0001, 200))
                time.sleep(2.0)
                print("before reset:", read(port, 2, 0x0007), read(port, 2, 0x0008), read(port, 2, 0x0000), read(port, 2, 0x0001), "APPA", dmm.read())
                print("write speed code 5 at slave 2:", write(port, 2, 0x000F, 5))
                time.sleep(0.4)
                print("read before cycle after code 5:", read(port, 2, 0x000F))
            finally:
                port.close()
            power_cycle(psu)
            for baud in (9600, 19200):
                for slave in (1, 2):
                    port = open_port(baud)
                    try:
                        print(f"after reset probe baud={baud} slave={slave}: addr=", read(port, slave, 0x000E))
                    finally:
                        port.close()
            print("APPA after reset:", dmm.read())
            # Try defaults at 9600/1, then leave the module in the documented default state.
            port = open_port(9600)
            try:
                for address, name in ((0x000E, "addr"), (0x000F, "speed"), (0x0007, "coeff1"), (0x0008, "coeff2"), (0x0000, "CH1"), (0x0001, "CH2")):
                    print(f"reset read {name}:", read(port, 1, address))
                print("restore CH1=500:", write(port, 1, 0x0000, 500))
                print("restore CH2=500:", write(port, 1, 0x0001, 500))
                time.sleep(2.0)
                print("final APPA:", dmm.read())
            finally:
                port.close()
            print("PSU end", psu.measure(1))


if __name__ == "__main__":
    main()
