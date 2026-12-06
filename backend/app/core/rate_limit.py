from collections import OrderedDict, deque
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request


class RateLimiter:
    def __init__(self):
        self.entries = OrderedDict()
        self.lock = Lock()

    def check(self, bucket, client, limit, window):
        now = monotonic()
        key = (bucket, client)
        with self.lock:
            events = self.entries.setdefault(key, deque())
            self.entries.move_to_end(key)
            while events and events[0] <= now - window:
                events.popleft()
            while len(self.entries) > 1024:
                self.entries.popitem(last=False)
            if len(events) >= limit:
                remaining = max(1, int(events[0] + window - now) + 1)
                raise HTTPException(429, "Too many requests. Try again shortly.",
                                    headers={"Retry-After": str(remaining)})
            events.append(now)


def limit(request: Request, bucket, maximum, seconds):
    address = request.client.host if request.client else "local"
    request.app.state.rate_limiter.check(bucket, address, maximum, seconds)
