import sys
from pathlib import Path

sys.path.insert(1, str(Path(__file__).parent.parent))

import gpiozero
import serial
import main
import arduino_link
import turn_counter
from config import PROX_PINS, DEFAULT_ROUTE

LAYOUT = {
    "CT-101": {"length": 6.0, "openings": [("R", 2.0, 2.6, "CT-102"), ("L", 4.0, 4.6, "CT-103"), ("R", 5.4, 6.0, "CT-104")]},
    "CT-102": {"length": 2.2, "openings": []},
    "CT-103": {"length": 1.5, "openings": []},
    "CT-104": {"length": 2.5, "openings": []},
}
ACTUAL_SPEED_M_S = 0.19


class World:
    def __init__(self):
        self.t = 0.0
        self.tray = "CT-101"
        self.x = 0.0
        self.driving = False
        self.seen = 0
        self.update_sensors()

    def time(self):
        return self.t

    def sleep(self, s):
        while self.seen < len(serial.LOG):
            self.on_command(serial.LOG[self.seen])
            self.seen += 1
        self.t += s
        if self.driving:
            self.x += ACTUAL_SPEED_M_S * s
        self.update_sensors()

    def sensors(self):
        tray = LAYOUT[self.tray]
        side = {"L": 1, "R": 1}
        for s, a, b, _ in tray["openings"]:
            if a <= self.x <= b:
                side[s] = 0
        return {"front": int(self.x <= tray["length"]), "left": side["L"], "right": side["R"]}

    def update_sensors(self):
        for name, v in self.sensors().items():
            gpiozero.STATE[PROX_PINS[name]] = v

    def row(self, text):
        s = self.sensors()
        print(f"{self.t:6.1f}  {self.tray}  {self.x:5.2f}   {s['front']} {s['left']} {s['right']}   {text}")

    def on_command(self, cmd):
        self.row(cmd)
        parts = cmd.split(",")
        if parts[0] in ("DRIVE", "STOP"):
            self.driving = parts[0] == "DRIVE"
        if parts[0] == "TURN" and parts[1] == "1":
            self.tray = next(o[3] for o in LAYOUT[self.tray]["openings"] if o[0] == parts[2] and o[1] <= self.x <= o[2])
            self.x = 0.0


route = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_ROUTE
world = World()
main.time = world
arduino_link.time = world
arduino_link.print = lambda *args: None
turn_counter.print = lambda msg: world.row("   " + msg)

print(f"Route: {route}\n")
print("  t(s)  tray    x(m)   F L R   event")
main.main(route)
world.sleep(0)
print(f"\nFinished on {world.tray} at x = {world.x:.2f} m, t = {world.t:.1f} s")
