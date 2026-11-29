import sys, time
from probe import Link, hexdump
from probe2 import precise

UNIT = 1

def rw(link, address):
    words = link.read_holding(address, 1).registers()
    return words[0] if words else None

link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6")
try:
    for address in (0x0081, 0x008F, 0x00F6, 0x00F9, 0x0100, 0x0101):
        rsp, _e, err = precise(link, bytes([UNIT, 0x06]) + address.to_bytes(2, "big") + (5).to_bytes(2, "big"))
        time.sleep(0.15)
        print(f"write 0x{address:04X} = 5 -> {hexdump(rsp) if rsp else '-'} ({err or 'ok'}), reads back {rw(link, address)}")
    print()
    print("write 0x00FF = 2 (valid) and back to 0:")
    print(" ", hexdump(precise(link, bytes([UNIT, 0x06, 0x00, 0xFF, 0x00, 0x02]))[0]))
    print("  parity:", rw(link, 0x00FF))
    print(" ", hexdump(precise(link, bytes([UNIT, 0x06, 0x00, 0xFF, 0x00, 0x00]))[0]))
    print("  parity:", rw(link, 0x00FF))
finally:
    link.close()
