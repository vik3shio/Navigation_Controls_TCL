class TurnCounter:
    def __init__(self, p):
        self.count = {"L": 0, "R": 0}
        self.prev = {"L": p["left"], "R": p["right"]}

    def update(self, p):
        now = {"L": p["left"], "R": p["right"]}
        for side in ("L", "R"):
            if self.prev[side] == 1 and now[side] == 0:
                self.count[side] += 1
                print(f"{side} opening #{self.count[side]}")
        self.prev = now
