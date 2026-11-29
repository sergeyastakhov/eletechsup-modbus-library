import sys, time
from probe import Link, hexdump
from probe2 import precise

UNIT = 1
GEN = 4      # relay 5
TARGET = 3   # relay 4 / input 4

def wr(link, ch, on):
    precise(link, bytes([UNIT, 0x05]) + ch.to_bytes(2, "big") + (b"\xff\x00" if on else b"\x00\x00"))

def read(link, address):
    words = link.read_holding(address, 1).registers()
    return words[0] if words else None

def rel(link, mode):
    precise(link, bytes([UNIT, 0x06, 0x00, 0xFA, 0x00, mode]))

link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6")
try:
    print("=== 1. mode 3: manual relay 4 ON — does the module keep it? ===")
    rel(link, 3); wr(link, GEN, False); wr(link, TARGET, False); time.sleep(0.3)
    wr(link, TARGET, True)
    for delay in (0, 0.2, 0.5, 1.0, 2.0):
        if delay: time.sleep(delay)
        print(f"  +{delay*1000:>4.0f} ms: DO=0x{(read(link, 0x0080) or 0):04X} DI=0x{(read(link, 0x0090) or 0):04X}")
    wr(link, TARGET, False)

    print()
    print("=== 2. mode 0: 50 ms pulse on IN4 — does DI latch? ===")
    rel(link, 0); time.sleep(0.2)
    wr(link, GEN, True); time.sleep(0.05); wr(link, GEN, False)
    for delay in (0.05, 0.2, 0.5, 1.0, 2.0):
        time.sleep(delay)
        print(f"  after pulse +{delay*1000:>4.0f} ms: DI=0x{(read(link, 0x0090) or 0):04X}")

    print()
    print("=== 3. mode 3: pulse, then 300 ms pulse again during the tail ===")
    rel(link, 3); time.sleep(0.2)
    wr(link, GEN, True); time.sleep(0.05); wr(link, GEN, False)
    time.sleep(0.3)
    wr(link, GEN, True); time.sleep(0.05); wr(link, GEN, False)
    for delay in (0.1, 0.3, 0.5, 0.7):
        time.sleep(delay)
        print(f"  +{delay*1000:>4.0f} ms after second pulse: DO=0x{(read(link, 0x0080) or 0):04X}")

    print()
    print("=== restore ===")
    wr(link, GEN, False); wr(link, TARGET, False)
    precise(link, bytes([UNIT, 0x06, 0x00, 0xFB, 0x00, 0x00])); time.sleep(0.5)
    print("  relation:", read(link, 0x00FA), "DO:", read(link, 0x0080), "DI:", read(link, 0x0090),
          "baud:", read(link, 0x00FE), "parity:", read(link, 0x00FF))
finally:
    link.close()
