"""Conservative runtime veto for ambiguous Absent predictions, not a classifier."""


class PresenceGuard:
    def __init__(self, absence_seconds=3.0):
        self.absence_seconds = absence_seconds
        self.missing_since = self.previous = None

    def update(self, state, score, face_detected, person_detected, now):
        if self.previous is not None and (now-self.previous > 2 or now < self.previous):
            self.missing_since = None
        self.previous = now
        present = bool(face_detected or person_detected)
        if present:
            self.missing_since = None
        elif self.missing_since is None:
            self.missing_since = now
        if state != 'Absent':
            return state, score, 'model'
        if present:
            return 'Unknown', 0.0, 'person_or_face_present'
        if now-self.missing_since < self.absence_seconds:
            return 'Unknown', 0.0, 'waiting_for_absence'
        return state, score, 'absence_candidate'
