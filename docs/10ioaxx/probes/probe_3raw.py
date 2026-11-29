import sys, time
import serial
from probe import crc16, frame, hexdump

port = sys.argv[1] if len(sys.argv) > 1 else "COM6"
link = serial.Serial(port, 9600, bytesize=8, parity="N", stopbits=1, timeout=0.5)
try:
    for label, body in (
        ("FC03 0x00F7", bytes([3, 0x03, 0x00, 0xF7, 0x00, 0x01])),
        ("FC03 0x0080", bytes([3, 0x03, 0x00, 0x80, 0x00, 0x01])),
        ("FC01 катушки", bytes([3, 0x01, 0x00, 0x00, 0x00, 0x04])),
        ("FC02 входы", bytes([3, 0x02, 0x00, 0x00, 0x00, 0x04])),
        ("FC06 запись режима", bytes([3, 0x06, 0x00, 0xFA, 0x00, 0x01])),
    ):
        request = frame(body)
        link.reset_input_buffer()
        link.write(request)
        link.flush()
        time.sleep(0.5)
        answer = link.read(link.in_waiting or 1)
        print(f"  {label:<20} запрос {hexdump(request)}")
        print(f"  {'':<20} ответ  {hexdump(answer) if answer else '-'}")
finally:
    link.close()
