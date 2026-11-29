import sys, time
from probe import Link, hexdump

link = Link(sys.argv[1] if len(sys.argv) > 1 else "COM6", timeout=0.3)
try:
    print("пассивное слушание шины 3 с:")
    link.port.reset_input_buffer()
    time.sleep(3.0)
    waiting = link.port.in_waiting
    if waiting:
        print("  услышано:", hexdump(link.port.read(waiting)))
    else:
        print("  тишина")
    print()
    print("повторный опрос адресов 1..8:")
    for unit in range(1, 9):
        result = link.read_holding(0x00F7, 1, unit=unit)
        print(f"  адрес {unit}: {'OK ' + str(result.registers()) if result.ok else 'молчит'}")
finally:
    link.close()
