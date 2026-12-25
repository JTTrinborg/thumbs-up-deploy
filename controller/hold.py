class HoldToConfirm:

    def __init__(self, seconds=2.0, grace=0.3):
        self.seconds = seconds
        self.grace = grace
        self._start_over()

    def _start_over(self):
        self.gesture = None      # the gesture being held, None when nothing is held
        self.started = None      # when the hold began
        self.last_seen = None    # when we last saw that gesture
        self.fired = False       # True once this hold has triggered its action

    def update(self, gesture, now):
        """Call once per frame. Returns (progress from 0 to 1, gesture to act on or None)."""
        if gesture is None:
            # The hand is gone. The model can miss a frame or two, so wait a moment.
            if self.gesture is not None and now - self.last_seen > self.grace:
                self._start_over()
        elif gesture == self.gesture:
            self.last_seen = now
        else:
            # The first gesture, or a different one: begin a new hold.
            self._start_over()
            self.gesture = gesture
            self.started = now
            self.last_seen = now

        if self.gesture is None:
            return 0.0, None

        progress = min((now - self.started) / self.seconds, 1.0)

        # Only fire while the hand is really in view, and only once per hold.
        if progress >= 1.0 and gesture is not None and not self.fired:
            self.fired = True
            return progress, self.gesture
        return progress, None