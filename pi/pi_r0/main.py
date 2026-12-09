import sys
import time
from config import DRIVE_SPEED, SPEED_M_S, TURN_OFFSET_M, MODULE_PITCH_M, TURN_TIME_S, NUM_SEGMENTS, DEFAULT_ROUTE, LOOP_DT
from sensors import read_prox, motor_power, get_scan, obstacle_ahead
from guidance import Route
from turn_counter import TurnCounter
from arduino_link import Arduino


def main(route_text):
    route = Route(route_text)
    ard = Arduino()
    counter = TurnCounter(read_prox())
    state = "DRIVE"
    seg = 0
    dist = 0.0
    t_turn = 0.0
    last = time.time()

    ard.send("SPOOL", 1)

    while state != "DONE":
        time.sleep(LOOP_DT)
        now = time.time()
        dt, last = now - last, now

        if obstacle_ahead(get_scan()):
            motor_power.off()
            continue
        motor_power.on()

        p = read_prox()
        step = route.current()

        if state == "DRIVE":
            if p["front"] == 0:
                ard.send("STOP")
                if step is None:
                    state = "DONE"
                continue
            ard.send("DRIVE", "F", DRIVE_SPEED)
            counter.update(p)
            if step and counter.count[step[1]] == step[0]:
                seg, dist = 0, 0.0
                state = "APPROACH"

        elif state == "APPROACH":
            ard.send("DRIVE", "F", DRIVE_SPEED)
            dist += SPEED_M_S * dt
            if dist >= (TURN_OFFSET_M if seg == 0 else MODULE_PITCH_M):
                ard.send("STOP")
                ard.send("TURN", seg + 1, step[1])
                t_turn = now
                state = "TURNING"

        elif state == "TURNING":
            if now - t_turn >= TURN_TIME_S:
                ard.send("TURN_DONE", seg + 1)
                seg, dist = seg + 1, 0.0
                if seg < NUM_SEGMENTS:
                    state = "APPROACH"
                else:
                    route.advance()
                    counter = TurnCounter(p)
                    state = "DRIVE"

    ard.send("SPOOL", 0)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_ROUTE)
