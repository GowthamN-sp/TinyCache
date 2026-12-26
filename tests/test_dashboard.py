import asyncio
import json
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from tinycache import Store, TinyCache
from tinycache.commands import Commands
from tinycache.dashboard import Dashboard
from tinycache.monitor import Monitor
from tinycache.server import Server


class DashboardTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.store = Store(capacity=2)
        self.monitor = Monitor(self.store)
        self.server = Server(Commands(self.store), self.monitor)
        self.listener = await asyncio.start_server(self.server.handle, "127.0.0.1", 0)
        self.port = self.listener.sockets[0].getsockname()[1]
        self.dashboard = Dashboard(
            "127.0.0.1", 0, asyncio.get_running_loop(), self.server, self.monitor
        )
        self.dashboard.start()
        self.url = f"http://127.0.0.1:{self.dashboard.http.server_port}"

    async def asyncTearDown(self):
        self.listener.close()
        await self.listener.wait_closed()
        await asyncio.to_thread(self.dashboard.close)

    def fetch(self, path, command=None, origin=None):
        headers = {"X-TinyCache": "console"}
        if origin:
            headers["Origin"] = origin
        body = command.encode() if command else None
        request = Request(self.url + path, data=body, headers=headers)
        with urlopen(request, timeout=3) as response:
            return response.read()

    async def test_dashboard_and_tcp_share_one_store(self):
        def exercise():
            with TinyCache(self.port) as client:
                client.setex("status", 60, "online")
                reply = self.fetch("/api/command", "GET status")
                self.assertEqual(json.loads(reply)["result"], "online")
                self.assertIsNone(client.get("absent"))
                state = json.loads(self.fetch("/api/state"))
                self.assertEqual(state["hits"], 1)
                self.assertEqual(state["misses"], 1)
                self.assertEqual(state["clients"], 1)
                self.assertEqual(state["total"], 3)
                self.assertEqual(state["keys"][0][:2], ["status", "online"])

        await asyncio.to_thread(exercise)

    async def test_reject_other_origin(self):
        with self.assertRaises(HTTPError) as error:
            await asyncio.to_thread(self.fetch, "/api/command", "PING", "https://example.org")
        self.assertEqual(error.exception.code, 403)

    async def test_live_assets(self):
        for path, expected in (("/", b"Cache monitor"), ("/app.js", b"refresh"), ("/style.css", b"body")):
            self.assertIn(expected, await asyncio.to_thread(self.fetch, path))

    async def test_view_does_not_change_eviction_order(self):
        self.store.set("a", "1")
        self.store.set("b", "2")
        await asyncio.to_thread(self.fetch, "/api/state")
        self.store.set("c", "3")
        self.assertEqual(self.store.keys("*"), ["b", "c"])

    async def test_failed_setex_does_not_replace_data(self):
        self.store.set("key", "old")
        reply = await asyncio.to_thread(self.fetch, "/api/command", "SETEX key 0 new")
        self.assertIn("error", json.loads(reply))
        self.assertEqual(self.store.get("key"), "old")
