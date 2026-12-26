"""Synchronous client. Use one connection per thread."""

import json
import socket

from .commands import CommandError


class TinyCache:
    def __init__(self, port: int = 6380, timeout: float = 5):
        self.socket = socket.create_connection(("127.0.0.1", port), timeout)
        self.reader = self.socket.makefile("rb")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def close(self):
        self.reader.close()
        self.socket.close()

    def execute(self, *parts):
        request = [str(part) for part in parts]
        self.socket.sendall(json.dumps(request).encode() + b"\n")
        line = self.reader.readline()
        if not line:
            raise ConnectionError("TinyCache closed the connection")

        response = json.loads(line)
        if "error" in response:
            raise CommandError(response["error"])
        return response["result"]

    def set(self, key: str, value: str) -> str:
        return self.execute("SET", key, value)

    def setex(self, key: str, seconds: int, value: str) -> str:
        return self.execute("SETEX", key, seconds, value)

    def get(self, key: str) -> str | None:
        return self.execute("GET", key)

    def delete(self, key: str) -> int:
        return self.execute("DEL", key)

    def expire(self, key: str, seconds: int) -> int:
        return self.execute("EXPIRE", key, seconds)

    def ttl(self, key: str) -> int:
        return self.execute("TTL", key)

    def incr(self, key: str) -> int:
        return self.execute("INCR", key)

    def decr(self, key: str) -> int:
        return self.execute("DECR", key)
