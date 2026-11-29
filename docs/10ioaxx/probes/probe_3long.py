import sys, time
from probe import Link
from probe2 import precise
link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6", timeout=3.0)
try:
    for attempt in range(3):
        rsp, elapsed, error = precise(link, bytes([3, 0x03, 0x00, 0xF7, 0x00, 0x01]))
        print("  ", "OK" if not error else f"молчит ({error})", f"{elapsed:.0f} мс")
        time.sleep(1)
finally:
    link.close()
