class Rotation:
    def __init__(self, slides):
        self.slides = slides
        self.index = -1
        self.active = None
        self.deadline = 0
        self.seen = set()
        self.priority = 0

    def select(self, now, states):
        ready = [
            (i, s)
            for i, s in enumerate(self.slides)
            if s["id"] in states and states[s["id"]].visible
        ]
        if not ready:
            self.active = None
            self.priority = 0
            return None
        running = now < self.deadline and any(s["id"] == self.active for _, s in ready)
        pending = [
            (s["interrupt"]["priority"], -i, s)
            for i, s in ready
            if "interrupt" in s and set(states[s["id"]].events) - self.seen
        ]
        if pending and (not running or max(pending)[0] > self.priority):
            self.priority, _, slide = max(pending)
            self.seen.update(states[slide["id"]].events)
        elif running:
            return self.active
        else:
            self.priority = 0
            choices = [(i, s) for i, s in ready if s["id"] != self.active] or ready
            self.index, slide = next(
                ((i, s) for i, s in choices if i > self.index), choices[0]
            )
        self.deadline = now + slide["duration_seconds"]
        self.active = slide["id"]
        return self.active
