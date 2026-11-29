import sys, time
from probe import Link
from probe2 import precise

link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6", timeout=1.2)
try:
    for unit in (100, 101, 0):
        answers = 0
        times = []
        for _ in range(5):
            rsp, elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]))
            if not error:
                answers += 1
                times.append(round(elapsed))
            time.sleep(0.4)
        print(f"адрес {unit:>3}: ответов {answers}/5, времена {times}")
    print()
    print("проверка: отвечает ли он на запись по чужому адресу")
    for attempt in range(3):
        precise(link, bytes([100, 0x05, 0x00, 0x00, 0xFF, 0x00]))
        time.sleep(0.4)
        rsp, elapsed, error = precise(link, bytes([100, 0x03, 0x00, 0x80, 0x00, 0x01]))
        value = int.from_bytes(rsp[3:5], "big") if not error and len(rsp) >= 5 else None
        print(f"  попытка {attempt + 1}: DO по адресу 100 = {value}")
        precise(link, bytes([100, 0x05, 0x00, 0x00, 0x00, 0x00]))
        time.sleep(0.3)
finally:
    link.close()
