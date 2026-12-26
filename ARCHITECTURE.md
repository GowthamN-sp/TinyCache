# Following one command through TinyCache

## Phase 1 · Local ownership

The local shell owns its Store. Two local shells have separate data. Start with GET and follow this path.

1. **cli.py** splits quoted text into words with shlex. The shell owns prompts and formatting.
2. **commands.py** looks up the command, checks its argument count and calls the matching method. It turns invalid requests into CommandError.
3. **store.py** finds the entry, checks its deadline and moves a live hit to the most recently used position. None represents a miss, so an empty string remains a valid value.
4. **__main__.py** chooses the execution mode and wires the pieces together.

### Why OrderedDict?

A dictionary gives average constant-time lookup. OrderedDict also lets us move a key to the end and pop the oldest item efficiently. SET, successful GET and counter updates count as usage. Metadata checks leave the order alone.

Before evicting a live key, a full store scans for expired entries. This makes insertion at capacity O(n). KEYS, DBSIZE and cleanup also scan the store. For a larger cache, experiment with a heap of expiration times and check stale deadlines after overwrites.

## Phase 2 · Shared ownership

The server owns one Store. Every connection reaches that same object through Commands.

- **client.py** converts arguments to strings and sends one JSON array per line.
- **server.py** uses asyncio to wait for many sockets. Each command runs synchronously between waits. Four clients each issuing 50 increments should produce 200. See tests/test_server.py.
- **snapshot.py** converts monotonic deadlines into wall-clock timestamps when saving. It writes a temporary file beside the destination and replaces the destination after the write succeeds. Startup validates the snapshot in a separate store before switching to it.
- **examples/chat_presence.py** demonstrates temporary online status and a persistent counter when snapshots are enabled.

### Wire example

Each line below is a separate message, alternating request and response.

```jsonl
["SET","city","Bengaluru"]
{"result":"OK"}
["GET","city"]
{"result":"Bengaluru"}
["GET","missing"]
{"result":null}
["GET"]
{"error":"GET expects 1 argument(s)"}
```

The server checks expiration on access and also sweeps once per second. The local shell checks on access and during scans. Expired keys may occupy memory briefly but reads treat them as missing. Large scans and snapshot writes block other requests because they share the event loop.

## Exercises

1. Add a test where EXPIRE uses zero seconds. Predict the following DEL result before running it.
2. Add GETDEL to Store and the command table. Test a present key, an expired key and an empty string. Keep the read and delete inside one server command.
3. Read SETEX and write a test proving that a bad duration cannot evict another key at full capacity.
4. Measure how long 1,000 local increments take versus 1,000 client calls over a single connection. Use time.perf_counter and explain what extra work the client does.

## Dashboard and runtime

The browser sends commands to dashboard.py. Its HTTP worker submits each request to the main asyncio loop, where Server.process uses the same command path as TCP clients. The HTTP workers never update the store directly. Monitor.record tracks successful operations. Monitor.state reads a preview without calling GET, so opening the dashboard does not promote keys or count reads.

Every second the server purges expired keys and samples throughput. Autosave runs on the same loop and can pause requests during large writes. A normal Ctrl+C or Linux SIGTERM triggers a final snapshot when configured. SIGKILL, forced console closure and power loss can lose recent writes. The JSON snapshot is unencrypted. A snapshot only belongs to one process.

Run the units independently with `py -m unittest tests.test_dashboard -v`. Read the shared-store test first. It writes via TCP, reads over HTTP and checks the counters while the TCP client remains connected.
