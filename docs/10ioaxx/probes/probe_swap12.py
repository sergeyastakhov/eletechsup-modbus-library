import sys, statistics, time
from probe import Link
from probe2 import precise

def ask(link, unit):
    rsp, elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]))
    return "молчит" if error else f"OK {int.from_bytes(rsp[3:5], 'big')} ({elapsed:.0f} мс)"

link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6", timeout=1.5)
try:
    print("=== состояние после перестановки адресов ===")
    for unit in (1, 2, 3, 4, 5):
        print(f"  адрес {unit}: {ask(link, unit)}")

    print()
    print("=== поток к соседям с паузой 100 мс, следим за 1 и 2 каждые 25 кадров ===")
    errors = 0
    for index in range(200):
        target = (3, 4, 5)[index % 3]
        time.sleep(0.1)
        _rsp, _e, error = precise(link, bytes([target, 0x03, 0x00, 0x80, 0x00, 0x01]))
        if error:
            errors += 1
        if (index + 1) % 25 == 0:
            print(f"  {index + 1:>3} кадров (ошибок {errors}): 1 -> {ask(link, 1)} | 2 -> {ask(link, 2)}")
finally:
    link.close()
