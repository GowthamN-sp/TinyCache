"""Both the terminal and the server use the same command rules."""

from collections.abc import Callable

from .store import Store


class CommandError(Exception):
    """A command the caller can correct and retry."""


def ping() -> str:
    return "PONG"


class Commands:
    def __init__(self, store: Store, save: Callable | None = None):
        # Each pair holds the expected argument count and a bound method.
        self.handlers = {
            "PING": (0, ping),
            "SETEX": (3, store.setex),
            "SET": (2, store.set),
            "GET": (1, store.get),
            "DEL": (1, store.delete),
            "DELETE": (1, store.delete),
            "EXISTS": (1, store.exists),
            "EXPIRE": (2, store.expire),
            "TTL": (1, store.ttl),
            "PERSIST": (1, store.persist),
            "INCR": (1, store.incr),
            "DECR": (1, store.decr),
            "KEYS": (1, store.keys),
            "DBSIZE": (0, store.size),
            "FLUSHDB": (0, store.clear),
        }
        if save is not None:
            self.handlers["SAVE"] = (0, save)

    def execute(self, parts: list[str]):
        if not parts:
            raise CommandError("Empty command")

        name = parts[0].upper()
        arguments = parts[1:]
        if name not in self.handlers:
            raise CommandError("Unknown or unavailable command")

        count, handler = self.handlers[name]
        if len(arguments) != count:
            raise CommandError(f"{name} expects {count} argument(s)")

        try:
            return handler(*arguments)
        except ValueError as error:
            raise CommandError("Invalid integer or value outside allowed range") from error
        except OSError as error:
            raise CommandError("Cannot save snapshot. Check the file path.") from error
