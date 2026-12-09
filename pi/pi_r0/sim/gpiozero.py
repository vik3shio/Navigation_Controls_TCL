STATE = {}


class DigitalInputDevice:
    def __init__(self, pin, **kwargs):
        self.pin = pin

    @property
    def value(self):
        return STATE.get(self.pin, 1)


class DigitalOutputDevice:
    def __init__(self, pin, initial_value=False, **kwargs):
        self.value = initial_value

    def on(self):
        self.value = True

    def off(self):
        self.value = False
