import sys
from probe import Link

BAUD = {0: 1200, 1: 2400, 2: 4800, 3: 9600, 4: 19200, 5: 38400, 6: 57600, 7: 115200}
PARITY = {0: "N", 1: "O", 2: "E"}
port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
seen = {}
for pcode, parity in PARITY.items():
    for bcode, baudrate in BAUD.items():
        try:
            link = Link(port, baudrate=baudrate, parity=parity, timeout=0.12)
        except Exception as error:
            print(f"{baudrate} {parity}: не открыть ({error})")
            continue
        try:
            hits = []
            for unit in range(1, 17):
                result = link.read_holding(0x00F7, 1, unit=unit)
                if result.ok:
                    hits.append((unit, result.registers()))
            if hits:
                print(f"{baudrate:>6} {parity}8N1: {hits}")
                for unit, product in hits:
                    seen[(baudrate, parity, unit)] = product
        finally:
            link.close()
print()
print("итог:", seen if seen else "ничего не найдено на 1..16 во всех режимах")
