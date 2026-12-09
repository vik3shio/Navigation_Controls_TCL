from gpiozero import DigitalInputDevice, DigitalOutputDevice
from config import PROX_PINS, MOTOR_RELAY_PIN, OBSTACLE_DIST_M, FRONT_ARC_DEG

prox = {name: DigitalInputDevice(pin) for name, pin in PROX_PINS.items()}
motor_power = DigitalOutputDevice(MOTOR_RELAY_PIN, initial_value=True)


def read_prox():
    return {name: int(s.value) for name, s in prox.items()}


def get_scan():
    return []  # TODO: LiDAR driver -> list of (angle_deg, distance_m)


def obstacle_ahead(scan):
    return any(0 < d < OBSTACLE_DIST_M for a, d in scan if a <= FRONT_ARC_DEG or a >= 360 - FRONT_ARC_DEG)
