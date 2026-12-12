"""Gesture fishing. The Pi owns timing, catches and the shared aquarium."""
import random

if __package__:
    from .stars import HandControl
else:
    from stars import HandControl


class Fishing(HandControl):
    protocol = 'FISH1'
    SEEK, NIBBLE, CAUGHT = 0, 1, 3  # Existing FISH1 display protocol
    durations = {SEEK: 0, NIBBLE: .75, CAUGHT: 1.6}
    points = (1, 2, 5)

    def __init__(self, t, collection):
        super().__init__(t)
        self.collection = collection
        self.score = 0
        self.positions = [23., 65., 104.]
        self.velocity = [11., -16., 21.]
        self.target = -1
        self.phase = self.SEEK
        self.since = t
        self.manual_until = t
        self.next_cast = None

    def change(self, phase, t):
        self.phase = phase
        self.since = t
        if phase == self.SEEK:
            self.target = -1
            if self.next_cast is not None:
                self.aim(self.next_cast, t)
                self.next_cast = None

    def aim(self, x, t):
        if self.phase == self.CAUGHT:
            self.next_cast = x
        elif self.phase in (self.SEEK, self.NIBBLE):
            self.x = max(10, min(118, x))
            self.manual_until = t + 1
            self.targets.clear()

    def reel(self, t):
        if self.phase == self.NIBBLE and abs(self.x-self.cast_x) <= 9:
            self.collection[self.target] += 1
            self.score += self.points[self.target]
            self.change(self.CAUGHT, t)

    def step(self, frame, t):
        dt = min(.15, max(0, t-self.last))
        hook = self.x
        self.track(frame, t)
        if t < self.manual_until or self.phase == self.CAUGHT:
            self.x = hook
        for i, speed in enumerate(self.velocity):
            if i == self.target:
                self.positions[i] += (self.x-self.positions[i])*min(1, dt*6)
                continue
            self.positions[i] += speed*dt
            if self.positions[i] < 10 or self.positions[i] > 118:
                self.velocity[i] = -speed
                self.positions[i] = max(10, min(118, self.positions[i]))

        elapsed = t-self.since
        if self.phase == self.SEEK:
            nearest = min(range(3), key=lambda i: abs(self.positions[i]-self.x))
            if abs(self.positions[nearest]-self.x) <= 8:
                self.target = nearest
                self.cast_x = self.x
                self.change(self.NIBBLE, t)
        elif self.phase == self.NIBBLE:
            if abs(self.x-self.cast_x) > 9:
                self.change(self.SEEK, t)
            elif elapsed >= self.durations[self.NIBBLE]:
                self.reel(t)
        elif elapsed >= self.durations[self.phase]:
            # Move the released or replaced fish away from the hook.
            i = self.target
            self.positions[i] = 110 if self.x<64 else 18
            self.velocity[i] = random.choice((-1,1))*abs(self.velocity[i])
            self.change(self.SEEK, t)

    def state(self):
        duration = self.durations[self.phase]
        remaining = max(0, min(100, round(100*(1-(self.last-self.since)/duration)))) if duration else 0
        # Signed positions encode swimming direction for both displays.
        fish = [round(x) if v>0 else -round(x) for x,v in zip(self.positions,self.velocity)]
        return [round(self.x), self.phase, self.target, remaining, self.score, *fish]

    def display_packet(self, native, counters):
        state = self.state()
        if native:
            return ('FISH1,' + ','.join(map(str,state)) + '\n').encode()
        hook, phase, selected, remaining, score, *positions = state
        if selected < 0:
            selected = min(range(3), key=lambda i: abs(abs(positions[i])-hook))
        hint = ('FISH_CAUGHT' if phase == self.CAUGHT else
                'FISH_HOLD' if phase == self.NIBBLE else
                'FISH_LEFT' if abs(positions[selected])<hook else 'FISH_RIGHT')
        return ('MODE,STATS\nTIME1,%s,%d,%d,%d\n' %
                (hint,counters['uptime'],counters['UP'],counters['DOWN'])).encode()
