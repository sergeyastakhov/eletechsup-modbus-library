import sys, statistics
from probe import Link
from probe2 import precise

def ask(link, unit):
    rsp, elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]))
    return "молчит" if error else f"OK {int.from_bytes(rsp[3:5], 'big')} ({elapsed:.0f} мс)"

def burst(link, unit, count):
    errors = 0
    for _ in range(count):
        _rsp, _elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0x80, 0x00, 0x01]))
        if error:
            errors += 1
    return errors

link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6", timeout=1.0)
try:
    print("=== исходное состояние после перестановки ===")
    for unit in (1, 2, 3, 4, 5):
        print(f"  адрес {unit}: {ask(link, unit)}")

    print()
    print("=== нагрузка на соседей, следим за 3 и 4 ===")
    for stage, unit, count in (("50 к адресу 1", 1, 50), ("50 к адресу 2", 2, 50),
                               ("200 к адресу 5", 5, 200), ("200 к адресу 1", 1, 200)):
        errors = burst(link, unit, count)
        print(f"  {stage} (ошибок {errors}): адрес 3 -> {ask(link, 3)} | адрес 4 -> {ask(link, 4)}")
finally:
    link.close()
