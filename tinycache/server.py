"""One JSON array per request line. One JSON object per response line."""

import asyncio
import json
import os
import signal

from .commands import CommandError, Commands
from .dashboard import Dashboard
from .monitor import Monitor
from .store import Store


class Server:
    def __init__(self, commands: Commands, monitor=None):
        self.monitor = monitor
        self.commands = commands

    def process(self, line: bytes) -> dict:
        try:
            parts = json.loads(line.decode("utf-8"))
        except (ValueError, RecursionError):
            return {"error": "Invalid JSON"}

        if not isinstance(parts, list) or not all(isinstance(p, str) for p in parts):
            return {"error": "Expected an array of strings"}

        try:
            # No await inside execution. Another client cannot interrupt INCR.
            for part in parts:
                part.encode("utf-8")
            result = self.commands.execute(parts)
            if self.monitor:
                self.monitor.record(parts, result)
            return {"result": result}
        except UnicodeError:
            return {"error": "Invalid UTF-8 string"}
        except CommandError as error:
            return {"error": str(error)}

    async def handle(self, reader, writer):
        if self.monitor:
            self.monitor.clients += 1
        try:
            while True:
                try:
                    line = await reader.readline()
                except ValueError:
                    writer.write(b'{"error":"Request too long"}\n')
                    await writer.drain()
                    break

                if not line:
                    break

                response = self.process(line)
                writer.write(json.dumps(response).encode() + b"\n")
                await writer.drain()
        except ConnectionError:
            pass
        finally:
            if self.monitor:
                self.monitor.clients -= 1
            writer.close()


async def serve(commands: Commands, store: Store, args, snapshot):
    monitor = Monitor(store)
    server = Server(commands, monitor)
    host = "0.0.0.0" if os.getenv("TINYCACHE_CONTAINER") == "1" else "127.0.0.1"
    listener = await asyncio.start_server(server.handle, host, args.port)
    loop = asyncio.get_running_loop()
    stop = asyncio.Event()
    if os.name != "nt":
        loop.add_signal_handler(signal.SIGTERM, stop.set)

    async with listener:
        dashboard = None
        if args.dashboard:
            dashboard = Dashboard(host, args.dashboard, loop, server, monitor)
            dashboard.start()
            print(f"Dashboard at http://127.0.0.1:{args.dashboard}")

        print(f"TinyCache on port {args.port}. Press Ctrl+C to stop.", flush=True)
        next_save = loop.time() + args.autosave
        try:
            while not stop.is_set():
                try:
                    await asyncio.wait_for(stop.wait(), timeout=1)
                except asyncio.TimeoutError:
                    store.purge()
                    monitor.tick()
                    if args.autosave and loop.time() >= next_save:
                        try:
                            snapshot.save()
                            monitor.save_error = False
                        except OSError as error:
                            monitor.save_error = True
                            print(f"Autosave failed: {error}", flush=True)
                        next_save = loop.time() + args.autosave
        finally:
            if dashboard:
                dashboard.close()
