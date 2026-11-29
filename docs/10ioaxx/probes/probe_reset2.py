import sys, time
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
    print("defaults now: relation", read_word(link, 0x00FA), "return_time", read_word(link, 0x00FC),
          "auto_report", read_word(link, 0x00F8))
    print("make the module non-default:")
    for address, value in ((0x00FA, 5), (0x00FC, 50), (0x00F8, 3)):
        print(f"  write 0x{address:04X} = {value}:", write_word(link, address, value))
    print("  now: relation", read_word(link, 0x00FA), "return_time", read_word(link, 0x00FC),
          "auto_report", read_word(link, 0x00F8))
    print("factory reset:")
    print("  write 0x00FB = 0:", write_word(link, 0x00FB, 0))
    for delay in (0.0, 0.1, 0.3, 1.0, 2.0):
        time.sleep(delay)
        print(f"  after +{delay*1000:.0f} ms: relation={read_word(link, 0x00FA)}, "
              f"return_time={read_word(link, 0x00FC)}, auto_report={read_word(link, 0x00F8)}, "
              f"baud={read_word(link, 0x00FE)}, parity={read_word(link, 0x00FF)}")
finally:
    link.close()
