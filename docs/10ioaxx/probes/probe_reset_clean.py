import sys, time
from probe import Link, hexdump
from probe2 import precise

def rw(link, address, unit):
    words = link.read_holding(address, 1, unit=unit).registers()
    return words[0] if words else None

def wr(link, address, value, unit):
    rsp, _e, error = precise(link, bytes([unit, 0x06]) + address.to_bytes(2, "big") + value.to_bytes(2, "big"))
    return error or "ok"

link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6", timeout=1.0)
try:
    for unit in (4, 5):
        print(f"  адрес {unit}: до — relation={rw(link, 0x00FA, unit)}, auto_report={rw(link, 0x00F8, unit)}")
        wr(link, 0x00FA, 5, unit)
        wr(link, 0x00F8, 0, unit)
        print(f"    выставил relation=5, auto_report=0: relation={rw(link, 0x00FA, unit)}")
        wr(link, 0x00FB, 0, unit)
        time.sleep(1.0)
        print(f"    после сброса: relation={rw(link, 0x00FA, unit)}, auto_report={rw(link, 0x00F8, unit)}")
        # вернуть режим по умолчанию этой прошивки: 1 для медленной, 0 для быстрой
        wr(link, 0x00FA, 1 if unit == 4 else 0, unit)
        wr(link, 0x00F8, 0, unit)
        print(f"    восстановлено: relation={rw(link, 0x00FA, unit)}, auto_report={rw(link, 0x00F8, unit)}")
finally:
    link.close()
