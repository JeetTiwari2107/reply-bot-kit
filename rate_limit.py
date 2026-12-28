"""Small bounded fixed-window limiter for customer chat submissions."""

from threading import Lock
from time import monotonic


class ChatLimits:
    def __init__(self, per_session=30, total=1800, window=60, clock=monotonic):
        self.per_session = per_session
        self.total = total
        self.window = window
        self.clock = clock
        self.lock = Lock()
        self.started = clock()
        self.count = 0
        self.sessions = {}

    def retry_after(self, session):
        with self.lock:
            now = self.clock()
            if now - self.started >= self.window:
                self.started = now
                self.count = 0
                self.sessions.clear()
            used = self.sessions.get(session, 0)
            if used >= self.per_session or self.count >= self.total:
                return max(1, int(self.window - (now - self.started) + 0.999))
            self.sessions[session] = used + 1
            self.count += 1
            return None
