import sys
from probe import Link, hexdump
from probe2 import precise

UNIT = 1

def read_word(link, address):
    words = link.read_holding(address, 1).registers()
    return words[0] if words else None

def write_word(link, address, value):
    rsp, _elapsed, error = precise(link, bytes([UNIT, 0x06]) + address.to_bytes(2, "big") + value.to_bytes(2, "big"))
    return hexdump(rsp), error

link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6")
try:
    print("state before:", "baud", read_word(link, 0x00FE), "parity", read_word(link, 0x00FF),
          "relation", read_word(link, 0x00FA), "address", read_word(link, 0x00FD))
    print("write baud code 4 (19200):", write_word(link, 0x00FE, 4))
    print("write parity code 1 (odd):", write_word(link, 0x00FF, 1))
    print("stored: baud", read_word(link, 0x00FE), "parity", read_word(link, 0x00FF))
    print("still answering at 9600 N:", read_word(link, 0x00F7))
    print("relation:", read_word(link, 0x00FA), "auto_report:", read_word(link, 0x00F8))
finally:
    link.close()
