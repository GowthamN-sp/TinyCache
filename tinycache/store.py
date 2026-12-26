"""Phase 1. The storage engine has no knowledge of files, sockets or terminals."""

import math
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from fnmatch import fnmatchcase


@dataclass
class Entry:
    value: str
    deadline: float | None = None


class Store:
    def __init__(self, capacity: int = 10000, clock: Callable = time.monotonic):
        if capacity < 1:
            raise ValueError("Capacity must be positive")

        self.capacity = capacity
        self.clock = clock
        self.entries: OrderedDict[str, Entry] = OrderedDict()

    def _lookup(self, key: str) -> Entry | None:
        entry = self.entries.get(key)
        if entry is None:
            return None

        if entry.deadline is not None and self.clock() >= entry.deadline:
            del self.entries[key]
            return None

        return entry

    def purge(self) -> None:
        # Iterate over a copy because lookup may delete expired keys.
        for key in list(self.entries):
            self._lookup(key)

    def set(self, key: str, value: str) -> str:
        if key not in self.entries and len(self.entries) >= self.capacity:
            self.purge()
            if len(self.entries) >= self.capacity:
                self.entries.popitem(last=False)

        # Replacing a key also clears its previous expiration.
        self.entries[key] = Entry(value)
        self.entries.move_to_end(key)
        return "OK"

    def setex(self, key: str, seconds: str, value: str) -> str:
        duration = int(seconds)
        if not 1 <= duration <= 2**31 - 1:
            raise ValueError("Invalid lifetime")

        self.set(key, value)
        self.entries[key].deadline = self.clock() + duration
        return "OK"

    def get(self, key: str) -> str | None:
        entry = self._lookup(key)
        if entry is None:
            return None

        self.entries.move_to_end(key)
        return entry.value

    def delete(self, key: str) -> int:
        if self._lookup(key) is None:
            return 0

        del self.entries[key]
        return 1

    def exists(self, key: str) -> int:
        return int(self._lookup(key) is not None)

    def expire(self, key: str, seconds: str) -> int:
        duration = int(seconds)
        entry = self._lookup(key)
        if entry is None:
            return 0
        if duration <= 0:
            return self.delete(key)
        if duration > 2**31 - 1:
            raise ValueError("Expiration exceeds 2147483647 seconds")

        entry.deadline = self.clock() + duration
        return 1

    def ttl(self, key: str) -> int:
        entry = self._lookup(key)
        if entry is None:
            return -2
        if entry.deadline is None:
            return -1

        return max(0, math.ceil(entry.deadline - self.clock()))

    def persist(self, key: str) -> int:
        entry = self._lookup(key)
        if entry is None or entry.deadline is None:
            return 0

        entry.deadline = None
        return 1

    def change(self, key: str, step: int) -> int:
        entry = self._lookup(key)
        if entry is None:
            self.set(key, str(step))
            return step

        # Convert before mutating so invalid counters keep their original value.
        number = int(entry.value) + step
        entry.value = str(number)
        self.entries.move_to_end(key)
        return number

    def incr(self, key: str) -> int:
        return self.change(key, 1)

    def decr(self, key: str) -> int:
        return self.change(key, -1)

    def keys(self, pattern: str) -> list[str]:
        self.purge()
        return [key for key in self.entries if fnmatchcase(key, pattern)]

    def size(self) -> int:
        self.purge()
        return len(self.entries)

    def clear(self) -> str:
        self.entries.clear()
        return "OK"
