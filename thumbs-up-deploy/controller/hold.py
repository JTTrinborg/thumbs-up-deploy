"""Decides when a gesture counts. No camera code here, so it is easy to test."""


class HoldToConfirm:
    """Fires once when the same gesture is held for `seconds`.

    The hand must then leave the pose before anything can fire again.
    A short flicker (under `grace` seconds) does not reset the timer.
    """

    def __init__(self, seconds=2.0, grace=0.3):
        self.seconds, self.grace = seconds, grace
        self.gesture, self.started, self.last_seen = None, 0.0, 0.0
        self.fired = False

    def update(self, gesture, now):
        """Returns (progress from 0 to 1, gesture to act on or None)."""
        if gesture is not None and gesture == self.gesture:
            self.last_seen = now
        elif self.gesture is None or gesture is not None or now - self.last_seen > self.grace:
            self.gesture, self.started, self.last_seen = gesture, now, now
            self.fired = False
        if self.gesture is None:
            return 0.0, None
        progress = min((now - self.started) / self.seconds, 1.0)
        if progress >= 1.0 and not self.fired and gesture is not None:
            self.fired = True
            return 1.0, self.gesture
        return progress, None
