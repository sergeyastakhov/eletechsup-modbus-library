import sys, time
from probe import Link
from probe2 import precise

UNIT = 5
GEN = 2      # реле 3
TARGET = 0   # реле 1

def rw(link, address):
    words = link.read_holding(address, 1, unit=UNIT).registers()
    return words[0] if words else None

def relay(link, channel, on):
    precise(link, bytes([UNIT, 0x05, 0x00, channel]) + (b"\xff\x00" if on else b"\x00\x00"))

def mode(link, value):
    precise(link, bytes([UNIT, 0x06, 0x00, 0xFA, 0x00, value]))

def show(link, label):
    print(f"    {label:<38} DO=0x{(rw(link, 0x0080) or 0):04X} DI=0x{(rw(link, 0x0090) or 0):04X}")

link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6", timeout=1.0)
try:
    print("=== режим 4: реле 1 выключено, реле 2 и 4 включены ===")
    mode(link, 4)
    for ch in range(4): relay(link, ch, False)
    relay(link, 1, True)
    relay(link, 3, True)
    time.sleep(0.1)
    show(link, "старт: реле 2 и 4 включены")
    relay(link, GEN, True); time.sleep(0.12)
    show(link, "вход 1 замкнут")
    relay(link, GEN, False); time.sleep(0.12)
    show(link, "вход 1 разомкнут")

    print()
    print("=== режим 4: реле 1 включено, реле 2 выключено — что сделает вход 1 ===")
    for ch in range(4): relay(link, ch, False)
    relay(link, 0, True)
    time.sleep(0.1)
    show(link, "старт: только реле 1 включено")
    relay(link, GEN, True); time.sleep(0.12)
    show(link, "вход 1 замкнут")
    relay(link, GEN, False); time.sleep(0.12)
    show(link, "вход 1 разомкнут")

    print()
    print("=== режим 3: реле 1 выключено — импульс включает его? ===")
    mode(link, 3)
    for ch in range(4): relay(link, ch, False)
    time.sleep(0.1)
    show(link, "старт")
    relay(link, GEN, True); time.sleep(0.06); relay(link, GEN, False)
    started = time.perf_counter()
    transitions = []
    previous = 0
    while time.perf_counter() - started < 1.5:
        mask = rw(link, 0x0080) or 0
        bit = (mask >> TARGET) & 1
        if bit != previous:
            transitions.append((round(time.perf_counter() - started, 3), bit))
            previous = bit
    print("    переходы реле 1:", transitions)

    print()
    print("=== восстановление ===")
    mode(link, 0)
    for ch in range(4): relay(link, ch, False)
    show(link, "итог")
finally:
    link.close()
