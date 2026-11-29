import sys, statistics, time
from probe import Link
from probe2 import precise

ADDRESSES = (1, 2, 3, 4, 5)
link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6", timeout=1.0)
try:
    print("=== по 50 чтений на адрес подряд ===")
    for unit in ADDRESSES:
        errors = 0
        samples = []
        for _ in range(50):
            _rsp, elapsed, error = precise(link, bytes([unit, 0x03, 0x00, 0xF7, 0x00, 0x01]))
            if error:
                errors += 1
            else:
                samples.append(elapsed)
        median = statistics.median(samples) if samples else 0
        print(f"  адрес {unit}: {errors}/50 ошибок, медиана {median:5.1f} мс")

    print()
    print("=== смешанный опрос пяти адресов, 15 кругов по 2 запроса ===")
    errors = 0
    by_unit = {unit: 0 for unit in ADDRESSES}
    samples = []
    for _ in range(15):
        for unit in ADDRESSES:
            for address in (0x0080, 0x0090):
                body = bytes([unit, 0x03]) + address.to_bytes(2, "big") + (1).to_bytes(2, "big")
                _rsp, elapsed, error = precise(link, body)
                if error:
                    errors += 1
                    by_unit[unit] += 1
                else:
                    samples.append(elapsed)
    print(f"  150 запросов: {errors} ошибок, по адресам {by_unit}")
    if samples:
        print(f"  медиана {statistics.median(samples):.1f} мс, максимум {max(samples):.1f} мс")
finally:
    link.close()
