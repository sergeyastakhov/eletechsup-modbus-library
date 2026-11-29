import sys, time
from probe import Link, hexdump, frame
from probe2 import precise

UNIT = 1

def rw(link, address):
    words = link.read_holding(address, 1).registers()
    return words[0] if words else None

def state(link):
    return (f"relation={rw(link, 0x00FA)} DO=0x{(rw(link, 0x0080) or 0):04X} "
            f"DI=0x{(rw(link, 0x0090) or 0):04X} F9=0x{(rw(link, 0x00F9) or 0):04X} "
            f"FC02={hexdump(link.read_discrete(0, 12).response)}")

link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6")
try:
    print("baseline:", state(link))
    print()
    print("=== write 0x0090 = 0x00FF (FC06) ===")
    print(" ", precise(link, bytes([UNIT, 0x06, 0x00, 0x90, 0x00, 0xFF]))[0].hex(" "))
    time.sleep(0.2); print("  ", state(link))
    print("=== write 0x0090 = 1 with FC16 ===")
    body = bytes([UNIT, 0x10, 0x00, 0x90, 0x00, 0x01, 0x02, 0x00, 0x01])
    rsp, _e, err = precise(link, body)
    print(" ", hexdump(rsp) if rsp else "-", err or "ok")
    time.sleep(0.2); print("  ", state(link))
    print()
    print("=== reserved 0x00F9: try 1, 2, 3 ===")
    for value in (1, 2, 3):
        rsp, _e, err = precise(link, bytes([UNIT, 0x06, 0x00, 0xF9, 0x00, value]))
        print(f"  write {value}:", hexdump(rsp) if rsp else "-", err or "ok")
        time.sleep(0.2)
        print("   ", state(link))
    print()
    print("=== coil space beyond the relays: 0x0008..0x000F ===")
    for coil in range(8, 12):
        rsp, _e, err = precise(link, bytes([UNIT, 0x05, 0x00, coil, 0xFF, 0x00]))
        print(f"  coil {coil} ON:", hexdump(rsp) if rsp else "-", err or "ok", "->", state(link))
        precise(link, bytes([UNIT, 0x05, 0x00, coil, 0x00, 0x00]))
    print()
    print("reset:", precise(link, bytes([UNIT, 0x06, 0x00, 0xFB, 0x00, 0x00]))[0].hex(" "))
    time.sleep(0.5)
    print("final:", state(link), "baud", rw(link, 0x00FE), "parity", rw(link, 0x00FF), "address", rw(link, 0x00FD))
finally:
    link.close()
