import time
import serial
from config import SERIAL_PORT, BAUD


class Arduino:
    def __init__(self):
        self.ser = serial.Serial(SERIAL_PORT, BAUD, timeout=0.1)
        self.last = None
        time.sleep(2)  # Arduino resets when the port opens

    def send(self, *parts):
        msg = ",".join(str(p) for p in parts)
        if msg != self.last:
            print(msg)
            self.ser.write((msg + "\n").encode())
            self.last = msg
