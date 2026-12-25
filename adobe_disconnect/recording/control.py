from threading import Event


class RecorderControl:
    """One recorder runs at a time. Resume cannot undo a stop already sent to FFmpeg."""

    def __init__(self):
        self.paused = False
        self.current: Event | None = None

    def stop(self):
        self.paused = True
        self.skip()

    def skip(self):
        if self.current is not None:
            self.current.set()

    def resume(self):
        self.paused = False


control = RecorderControl()
