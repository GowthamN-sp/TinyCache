import argparse
import asyncio
from pathlib import Path

from .cli import shell
from .client import TinyCache
from .commands import Commands
from .server import serve
from .snapshot import Snapshot
from .store import Store


def parse_args():
    parser = argparse.ArgumentParser(description="TinyCache learning database")
    modes = parser.add_subparsers(dest="mode", required=True)
    local = modes.add_parser("local", help="Start a private in-memory shell")
    server = modes.add_parser("server", help="Start the localhost server")
    server.add_argument("--dashboard", type=int, help="Local dashboard port")
    server.add_argument("--autosave", type=int, default=0, help="Seconds between snapshots")
    client = modes.add_parser("cli", help="Connect to a running server")

    for mode in (local, server):
        mode.add_argument("--capacity", type=int, default=10000)
        mode.add_argument("--snapshot", type=Path)

    for mode in (server, client):
        mode.add_argument("--port", type=int, default=6380)

    args = parser.parse_args()
    if args.mode == "server":
        if args.autosave < 0 or (args.autosave and not args.snapshot):
            parser.error("--autosave needs a positive interval and --snapshot")
    return args


def main():
    args = parse_args()
    if args.mode == "cli":
        with TinyCache(args.port) as client:
            def send(parts):
                return client.execute(*parts)

            shell(send)
        return

    store = Store(args.capacity)
    snapshot = None
    if args.snapshot:
        snapshot = Snapshot(args.snapshot, store)
        snapshot.load()

    commands = Commands(store, snapshot.save if snapshot else None)
    try:
        if args.mode == "local":
            shell(commands.execute)
        else:
            asyncio.run(serve(commands, store, args, snapshot))
    except KeyboardInterrupt:
        print("Stopping TinyCache")

    if snapshot:
        snapshot.save()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Disconnected")
    except (OSError, ValueError, OverflowError, RecursionError) as error:
        raise SystemExit(f"TinyCache: {error}") from error
