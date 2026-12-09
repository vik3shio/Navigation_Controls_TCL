class Route:
    def __init__(self, text):
        self.steps = [(int(t[:-1]), t[-1].upper()) for t in text.split()]
        self.i = 0

    def current(self):
        return self.steps[self.i] if self.i < len(self.steps) else None

    def advance(self):
        self.i += 1
