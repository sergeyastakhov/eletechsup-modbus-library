import sys, statistics, time
from probe import Link
from probe2 import precise

link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6", timeout=0.8)
ADDRESSES = (1, 2, 4, 5)
try:
    print("=== по 100 чтений на адрес подряд ===")
    for unit in ADDRESSES:
        errors = 0
        samples = []
        for _ in range(100):
            _rsp, elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]))
            if error:
                errors += 1
            else:
                samples.append(elapsed)
        median = statistics.median(samples) if samples else 0
        print(f"  адрес {unit}: {errors}/100 ошибок, медиана {median:5.1f} мс")

    print()
    print("=== смешанный опрос: 25 кругов по всем адресам ===")
    errors = 0
    by_unit = {unit: 0 for unit in ADDRESSES}
    samples = []
    for _ in range(25):
        for unit in ADDRESSES:
            for address in (0x0080, 0x0090):
                _rsp, elapsed, error = precise(link, bytes([unit, 0x03, address.to_bytes(2, "big") + b"\x00\x01"]))
                if error:
                    errors += 1
                    by_unit[unit] += 1
                else:
                    samples.append(elapsed)
    print(f"  200 запросов: {errors} ошибок, по адресам {by_unit}")
    if samples:
        print(f"  медиана {statistics.median(samples):.1f} мс, максимум {max(samples):.1f} мс")
finally:
    link.close()
