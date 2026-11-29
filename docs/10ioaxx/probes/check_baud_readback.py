import sys
from probe import Link
from probe2 import precise

UNIT = 1

def read_word(link, address):
    words = link.read_holding(address, 1).registers()
    return words[0] if words else None

def write_word(link, address, value):
    rsp, _elapsed, error = precise(link, bytes([UNIT, 0x06]) + address.to_bytes(2, "big") + value.to_bytes(2, "big"))
    return error

link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6")
try:
    print("before: baud", read_word(link, 0x00FE), "parity", read_word(link, 0x00FF), "address", read_word(link, 0x00FD))
    print("write baud 4:", write_word(link, 0x00FE, 4))
    print("  baud register now:", read_word(link, 0x00FE))
    print("  still answering at 9600:", read_word(link, 0x00FD) is not None)
    print("restore baud 3:", write_word(link, 0x00FE, 3))
    print("  baud register now:", read_word(link, 0x00FE))
    print("write parity 1:", write_word(link, 0x00FF, 1))
    print("  parity register now:", read_word(link, 0x00FF))
    print("  still answering at parity N:", read_word(link, 0x00FD) is not None)
    print("restore parity 0:", write_word(link, 0x00FF, 0))
    print("  parity register now:", read_word(link, 0x00FF))
    print("final: baud", read_word(link, 0x00FE), "parity", read_word(link, 0x00FF), "address", read_word(link, 0x00FD),
          "relation", read_word(link, 0x00FA), "auto_report", read_word(link, 0x00F8),
          "return_time", read_word(link, 0x00FC), "DO", read_word(link, 0x0080), "DI", read_word(link, 0x0090))
finally:
    link.close()
