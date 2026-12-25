class HoldToConfirm:
    def __init__(self, seconds=2.0, grace=0.3):
        self.seconds = seconds
        self.grace = grace

    def update(self, gesture, now):
        return 0.0, None  # TODO Omid
