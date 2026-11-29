import sys
from probe import Link
link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6")
try:
    names = {0x00F7: "product_id", 0x00F8: "auto_report", 0x00FA: "relation", 0x00FC: "return_time",
             0x00FD: "address", 0x00FE: "baud", 0x00FF: "parity", 0x0080: "DO", 0x0090: "DI"}
    for address, name in names.items():
        print(f"  {name:>12}: {link.read_holding(address).registers()}")
finally:
    link.close()
