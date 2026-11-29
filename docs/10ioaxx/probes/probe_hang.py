import sys, time
from probe import Link
from probe2 import precise

def ask(link, unit):
    rsp, elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]))
    if error:
        return f"молчит ({error})"
    return f"OK {int.from_bytes(rsp[3:5], 'big')} за {elapsed:.0f} мс"

link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6", timeout=0.6)
try:
    print("до сканирования, модуль 3:", ask(link, 3))
    print("сканирую 1..63 ...")
    answered = []
    for unit in range(1, 64):
        if link.read_holding(0x00F7, 1, unit=unit).ok:
            answered.append(unit)
    print("  ответили:", answered)
    print("сразу после сканирования, модуль 3:", ask(link, 3))
    time.sleep(2)
    print("через 2 с, модуль 3:", ask(link, 3))
finally:
    link.close()
