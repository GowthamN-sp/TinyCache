import asyncio
import json
import unittest

from tinycache import CommandError, Store, TinyCache
from tinycache.commands import Commands
from tinycache.server import Server


class ServerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.store = Store()
        server = Server(Commands(self.store))
        self.listener = await asyncio.start_server(server.handle, "127.0.0.1", 0)
        self.port = self.listener.sockets[0].getsockname()[1]

    async def asyncTearDown(self):
        self.listener.close()
        await self.listener.wait_closed()

    async def test_invalid_input_then_two_commands(self):
        reader, writer = await asyncio.open_connection("127.0.0.1", self.port)
        try:
            writer.write(b'bad\n[1]\n["PING"]\n["GET","missing"]\n')
            await writer.drain()
            self.assertIn("error", json.loads(await reader.readline()))
            self.assertIn("error", json.loads(await reader.readline()))
            self.assertEqual(json.loads(await reader.readline()), {"result": "PONG"})
            self.assertEqual(json.loads(await reader.readline()), {"result": None})
        finally:
            writer.close()
            await writer.wait_closed()

    async def test_clients_share_data(self):
        def round_trip():
            with TinyCache(self.port) as first, TinyCache(self.port) as second:
                first.set("message", "Hello\nಬೆಂಗಳೂರು")
                self.assertEqual(second.get("message"), "Hello\nಬೆಂಗಳೂರು")
                with self.assertRaises(CommandError):
                    second.incr("message")
                self.assertEqual(second.delete("message"), 1)
                self.assertIsNone(first.get("message"))

        await asyncio.to_thread(round_trip)

    async def test_concurrent_increments(self):
        def increment():
            with TinyCache(self.port) as client:
                for _ in range(50):
                    client.incr("views")

        workers = [asyncio.to_thread(increment) for _ in range(4)]
        await asyncio.gather(*workers)
        self.assertEqual(self.store.get("views"), "200")
