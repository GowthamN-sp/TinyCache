"""Read statistics without changing LRU order or counting dashboard polls."""

import time
from collections import deque


class Monitor:
    def __init__(self, store):
        self.store = store
        self.clients = 0
        self.hits = 0
        self.misses = 0
        self.total = 0
        self.last_total = 0
        self.save_error = False
        self.history = deque(maxlen=60)
        self.events = deque(maxlen=30)
        self.last_tick = time.monotonic()

    def record(self, parts, result):
        name = parts[0].upper()
        self.total += 1
        status = "OK"
        if name == "GET":
            if result is None:
                self.misses += 1
                status = "MISS"
            else:
                self.hits += 1
                status = "HIT"

        key = parts[1][:80] if len(parts) > 1 else ""
        self.events.appendleft([time.strftime("%H:%M:%S"), name, key, status])

    def tick(self):
        now = time.monotonic()
        elapsed = max(now - self.last_tick, 0.001)
        self.history.append(round((self.total - self.last_total) / elapsed, 1))
        self.last_total = self.total
        self.last_tick = now

    def state(self):
        self.store.purge()
        rows = []
        for key in reversed(list(self.store.entries)[-100:]):
            entry = self.store.entries[key]
            ttl = self.store.ttl(key)
            if ttl != -2:
                rows.append([key[:100], entry.value[:120], ttl])

        return {
            "keys": rows,
            "count": len(self.store.entries),
            "capacity": self.store.capacity,
            "clients": self.clients,
            "hits": self.hits,
            "misses": self.misses,
            "history": list(self.history),
            "events": list(self.events),
            "total": self.total,
            "save_error": self.save_error,
        }
