import sys, time
from probe import Link, hexdump
from probe2 import precise

UNIT = 1
NAMES = {0x00F7: "product_id", 0x00F8: "auto_report", 0x00FA: "relation", 0x00FC: "return_time",
         0x00FD: "address", 0x00FE: "baud_code", 0x00FF: "parity_code", 0x0080: "DO", 0x0090: "DI"}

def snapshot(link, label):
    print(f"  [{label}] " + ", ".join(
        f"{name}={link.read_holding(address).registers()}" for address, name in NAMES.items()))

def write_word(link, address, value):
    rsp, _elapsed, error = precise(link, bytes([UNIT, 0x06]) + address.to_bytes(2, "big") + value.to_bytes(2, "big"))
    return hexdump(rsp), error

def read_word(link, address):
    words = link.read_holding(address, 1).registers()
    return words[0] if words else None

link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6")
try:
    print("=== state after the user's hardware reset ===")
    snapshot(link, "now")

    print()
    print("=== factory reset command 0x00FB at unit address 1 ===")
    default_relation = read_word(link, 0x00FA)
    print("  relation before tampering:", default_relation)
    print("  write relation 0:", write_word(link, 0x00FA, 0))
    print("  relation now:", read_word(link, 0x00FA))
    rsp, error = write_word(link, 0x00FB, 0)
    print(f"  write 0x00FB = 0 -> {rsp} ({error or 'ok'})")
    for delay in (0.0, 0.2, 1.0):
        time.sleep(delay)
        print(f"  after +{delay*1000:.0f} ms: relation={read_word(link, 0x00FA)}, baud={read_word(link, 0x00FE)}, "
              f"parity={read_word(link, 0x00FF)}, auto_report={read_word(link, 0x00F8)}, "
              f"return_time={read_word(link, 0x00FC)}, address={read_word(link, 0x00FD)}")
    print("  link still alive:", read_word(link, 0x00F7))
finally:
    link.close()
