import sys, time
from probe import Link, hexdump
from probe2 import precise

link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6", timeout=0.8)
ADDRESSES = (1, 2, 4, 5)
try:
    for round_index in range(6):
        print(f"--- круг {round_index + 1} ---")
        for unit in ADDRESSES:
            for address in (0x0080, 0x0090):
                body = bytes([unit, 0x03]) + address.to_bytes(2, "big") + (1).to_bytes(2, "big")
                rsp, elapsed, error = precise(link, body)
                mark = "OK " if not error else f"{error}"
                print(f"  addr {unit} reg 0x{address:04X}: {mark:>11} {elapsed:6.1f} мс  {hexdump(rsp) if rsp else '-'}")
        time.sleep(0.2)
finally:
    link.close()
