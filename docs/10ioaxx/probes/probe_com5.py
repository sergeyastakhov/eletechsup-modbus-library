import sys, time
from probe import Link

print("=== адрес 3 с длинным таймаутом, 5 попыток на COM6 ===")
link = Link("COM6", timeout=3.0)
try:
    for _ in range(5):
        result = link.read_holding(0x00F7, 1, unit=3)
        print("  ", "OK " + str(result.registers()) if result.ok else "молчит")
        time.sleep(0.2)
finally:
    link.close()

print()
print("=== проверка COM5 (второй адаптер), адреса 1..16 ===")
try:
    link = Link("COM5", timeout=0.3)
except Exception as error:
    print("  COM5 не открылся:", error)
else:
    try:
        found = []
        for unit in range(1, 17):
            result = link.read_holding(0x00F7, 1, unit=unit)
            if result.ok:
                print(f"  адрес {unit}: {result.registers()}")
                found.append(unit)
        print("  ответили:", found if found else "никто")
    finally:
        link.close()
