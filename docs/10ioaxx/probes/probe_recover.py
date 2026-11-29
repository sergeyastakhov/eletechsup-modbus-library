import sys, time
from probe import Link
from probe2 import precise

link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6", timeout=1.0)
try:
    print("=== самовосстановление модуля 3: опрос раз в 2 с, до 60 с ===")
    for attempt in range(30):
        rsp, elapsed, error = precise(link, bytes([3, 0x03, 0x00, 0xF7, 0x00, 0x01]))
        state = "молчит" if error else f"OK {int.from_bytes(rsp[3:5], 'big')} ({elapsed:.0f} мс)"
        print(f"  {attempt * 2:>2} с: {state}")
        if not error:
            break
        time.sleep(2)
finally:
    link.close()
