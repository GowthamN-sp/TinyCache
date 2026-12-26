"""Keep absolute expiration times on disk so downtime counts toward TTL."""

import json
import math
import os
import time
from pathlib import Path
from tempfile import NamedTemporaryFile

from .store import Store


class Snapshot:
    def __init__(self, path: Path, store: Store):
        self.path = path
        self.store = store

    def save(self) -> str:
        self.store.purge()
        offset = time.time() - self.store.clock()
        rows = []
        for key, entry in self.store.entries.items():
            expires = None
            if entry.deadline is not None:
                expires = offset + entry.deadline
            rows.append([key, entry.value, expires])

        self.path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=self.path.parent, delete=False) as temp:
            temporary_path = Path(temp.name)

        try:
            temporary_path.write_text(json.dumps(rows), encoding="utf-8")
            os.replace(temporary_path, self.path)
        finally:
            temporary_path.unlink(missing_ok=True)
        return "OK"

    def load(self) -> None:
        if not self.path.exists():
            return

        rows = json.loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(rows, list):
            raise ValueError("Expected a list of snapshot entries")

        # Validate in a separate store to avoid partially restoring damaged files.
        restored = Store(self.store.capacity, self.store.clock)
        offset = time.time() - restored.clock()
        for row in rows:
            if not isinstance(row, list) or len(row) != 3:
                raise ValueError("Invalid snapshot row")
            key, value, expires = row
            if not isinstance(key, str) or not isinstance(value, str):
                raise ValueError("Keys and values must be strings")
            if expires is not None:
                if type(expires) not in (int, float) or not math.isfinite(expires):
                    raise ValueError("Invalid expiration time")
                if expires <= time.time():
                    continue

            if len(restored.entries) >= restored.capacity:
                raise ValueError("Snapshot exceeds capacity. Increase --capacity")
            restored.set(key, value)
            if expires is not None:
                restored.entries[key].deadline = expires - offset

        self.store.entries = restored.entries
