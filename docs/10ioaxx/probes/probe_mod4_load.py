import sys, statistics
from probe import Link
from probe2 import precise

def ask(link, unit):
    rsp, elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]))
    return "молчит" if error else f"OK {int.from_bytes(rsp[3:5], 'big')} ({elapsed:.0f} мс)"

def burst(link, unit, count):
    errors = 0
    samples = []
    for _ in range(count):
        _rsp, elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0x80, 0x00, 0x01]))
        if error: errors += 1
        else: samples.append(elapsed)
    return errors, (statistics.median(samples) if samples else 0)

link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6", timeout=1.0)
try:
    print("=== контроль: модуль 4 (та же медленная прошивка) под большой нагрузкой ===")
    print("  до:", ask(link, 4))
    for count in (100, 200, 300):
        errors, median = burst(link, 1, count)
        print(f"  {count} запросов к адресу 1 ({errors} ошибок, медиана {median:.0f} мс): модуль 4 -> {ask(link, 4)}")
    errors, median = burst(link, 5, 300)
    print(f"  300 запросов к адресу 5 ({errors} ошибок): модуль 4 -> {ask(link, 4)}")
    print()
    print("=== модуль 3 всё ещё молчит? ===", ask(link, 3))
finally:
    link.close()
