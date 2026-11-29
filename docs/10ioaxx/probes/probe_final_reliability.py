import sys, statistics
from probe import Link
from probe2 import precise

ADDRESSES = (1, 2, 4, 5)
link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6", timeout=1.0)
try:
    print("=== по 100 чтений на адрес (без адреса 3) ===")
    for unit in ADDRESSES:
        errors = 0
        samples = []
        for _ in range(100):
            _rsp, elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]))
            if error: errors += 1
            else: samples.append(elapsed)
        print(f"  адрес {unit}: {errors}/100 ошибок, медиана {statistics.median(samples) if samples else 0:.1f} мс")

    print()
    print("=== смешанный опрос: 25 кругов, по 2 запроса на адрес ===")
    errors = 0
    by_unit = {unit: 0 for unit in ADDRESSES}
    samples = []
    for _ in range(25):
        for unit in ADDRESSES:
            for address in (0x0080, 0x0090):
                body = bytes([unit, 0x03]) + address.to_bytes(2, "big") + (1).to_bytes(2, "big")
                _rsp, elapsed, error = precise(link, body)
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
