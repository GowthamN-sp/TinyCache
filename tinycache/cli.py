"""Keep input parsing and output formatting separate from the database."""

import json
import shlex

from .commands import CommandError

HELP = """
SETEX key seconds value
SET key value     GET key          DEL key        EXISTS key
INCR key          DECR key         KEYS pattern   DBSIZE
EXPIRE key secs   TTL key          PERSIST key    PING
SAVE (requires --snapshot)         FLUSHDB (clears everything)
HELP              EXIT
Use quotes for spaces. Try SET name "Gowtham N" followed by GET name.
"""


def shell(execute):
    print("TinyCache | HELP for commands | EXIT to quit")
    while True:
        try:
            parts = shlex.split(input("tinycache> "))
            if not parts:
                continue

            name = parts[0].upper()
            if name in ("EXIT", "QUIT"):
                return
            if name == "HELP":
                print(HELP)
                continue

            result = execute(parts)
            if result is None:
                print("(nil)")
            else:
                print(json.dumps(result, ensure_ascii=False))
        except EOFError:
            return
        except (CommandError, ValueError) as error:
            print(f"Error: {error}")
