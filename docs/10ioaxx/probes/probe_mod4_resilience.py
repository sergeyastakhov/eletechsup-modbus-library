import sys, time
from probe import Link
from probe2 import precise

def ask(link, unit):
    rsp, elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]))
    return "молчит" if error else f"OK {int.from_bytes(rsp[3:5], 'big')} ({elapsed:.0f} мс)"

def burst(link, unit, count):
    for _ in range(count):
        precise(link, bytes([unit, 0x03, 0x00, 0x80, 0x00, 0x01]))

link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6", timeout=1.0)
try:
    print("модуль 4 до нагрузки:", ask(link, 4))
    for round_index in range(3):
        for neighbour in (1, 2, 5):
            burst(link, neighbour, 20)
            print(f"  круг {round_index + 1}, 20 запросов к {neighbour}: модуль 4 -> {ask(link, 4)}")
    print()
    print("модуль 3 после того же:", ask(link, 3))
    print("модуль 1:", ask(link, 1), "| модуль 2:", ask(link, 2), "| модуль 5:", ask(link, 5))
finally:
    link.close()
