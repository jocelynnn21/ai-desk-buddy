"""USB serial status output. ESP32 drives display/buzzer, host runs inference."""
import math
import time

STATES = ('Focused', 'Distracted', 'Absent', 'Unknown')


def packet(state, score, alert=False):
    if state not in STATES or not math.isfinite(score) or not 0 <= score <= 1:
        raise ValueError('Invalid state or score')
    return f'BUDDY1,{state},{round(score*100)},{int(bool(alert))}\n'.encode('ascii')


class AlertPolicy:
    """Require continuous Distracted predictions, then rate-limit reminders."""
    def __init__(self, sustain=5.0, cooldown=30.0):
        self.sustain, self.cooldown = sustain, cooldown
        self.since = self.previous = self.last_alert = None

    def update(self, state, now):
        if self.previous is not None and now-self.previous > 3:
            self.since = None
        self.previous = now
        if state != 'Distracted':
            self.since = None
            return False
        if self.since is None:
            self.since = now
        if now-self.since >= self.sustain and (self.last_alert is None or now-self.last_alert >= self.cooldown):
            self.last_alert = now
            return True
        return False


class SerialOutput:
    def __init__(self, port, serial_factory=None):
        if serial_factory is None:
            import serial
            serial_factory = serial.Serial
        self.serial = serial_factory(port, 115200, timeout=.2, write_timeout=1)
        # Opening USB serial can reset a Feather; allow firmware to start.
        time.sleep(2)
        self.serial.reset_input_buffer()
        self.policy = AlertPolicy()

    def send(self, state, score, now):
        self.serial.write(packet(state, score, self.policy.update(state, now)))

    def close(self):
        try:
            self.serial.write(packet('Unknown', 0))
        finally:
            self.serial.close()
