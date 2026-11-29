import sys
from probe import Link

link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6", timeout=0.8)
try:
    for unit in range(1, 9):
        block = link.read_holding(0x00F7, 9, unit=unit).registers()
        if len(block) == 9:
            print(f"  адрес {unit}: product={block[0]} auto_report={block[1]} relation={block[3]} "
                  f"return_time={block[5]} baud={block[7]} parity={block[8]}")
finally:
    link.close()
