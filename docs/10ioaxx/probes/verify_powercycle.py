import sys, time
from probe import Link, hexdump

UNIT = 1
COMBOS = [(9600, "N"), (19200, "N"), (9600, "O"), (19200, "O"), (4800, "N"), (115200, "N")]

def read_word(link, address):
    words = link.read_holding(address, 1).registers()
    return words[0] if words else None

port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
found = None
for baudrate, parity in COMBOS:
    try:
        link = Link(port, baudrate=baudrate, parity=parity, timeout=0.5)
    except Exception as error:
        print(f"{baudrate:>6} {parity}8N1: cannot open: {error}")
        continue
    try:
        product = read_word(link, 0x00F7)
        print(f"{baudrate:>6} {parity}8N1: product={product}")
        if product is not None:
            print(f"    baud reg={read_word(link, 0x00FE)} parity reg={read_word(link, 0x00FF)} "
                  f"address={read_word(link, 0x00FD)} relation={read_word(link, 0x00FA)} "
                  f"auto_report={read_word(link, 0x00F8)} return_time={read_word(link, 0x00FC)}")
            if found is None:
                found = (link, baudrate, parity)
                continue
    finally:
        if found is None or found[0] is not link:
            link.close()

if found is None:
    print("module does not answer at any tried setting")
    raise SystemExit(1)

link, baudrate, parity = found
print()
print(f"module answers at {baudrate} {parity}8N1")
if (baudrate, parity) != (9600, "N"):
    print("=> stored baud and parity took effect after the power cycle")
else:
    print("=> stored baud and parity did NOT take effect after the power cycle")

print("issuing factory reset at the working setting")
rsp, _elapsed, error = __import__("probe2").precise(link, bytes([UNIT, 0x06, 0x00, 0xFB, 0x00, 0x00]))
print("  reset ->", hexdump(rsp) if rsp else "-", error or "ok")
time.sleep(0.5)
link.close()

print("probing 9600 N after the reset")
for _ in range(6):
    try:
        link = Link(port, baudrate=9600, parity="N", timeout=0.5)
    except Exception as error:
        print("  cannot open:", error)
        time.sleep(0.3)
        continue
    try:
        product = read_word(link, 0x00F7)
        if product is not None:
            print("  product:", product, "baud:", read_word(link, 0x00FE), "parity:", read_word(link, 0x00FF),
                  "address:", read_word(link, 0x00FD), "relation:", read_word(link, 0x00FA),
                  "auto_report:", read_word(link, 0x00F8), "return_time:", read_word(link, 0x00FC),
                  "DO:", read_word(link, 0x0080), "DI:", read_word(link, 0x0090))
            break
        print("  no answer yet")
    finally:
        link.close()
    time.sleep(0.5)
