# TinyCache

**A Python in-memory key-value store with a live dashboard.** Set a key from Python, watch its lifetime count down in the browser, and read it from a second client. All three use the same cache.

[Quick start](#quick-start) · [Python client](#python-client) · [Docker Compose](#docker-compose) · [Commands](#commands) · [Architecture](ARCHITECTURE.md)

TinyCache uses Python 3.10+ and the standard library. It supports per-key expiration, least recently used (LRU) eviction, atomic counters, and optional JSON snapshots.

> [!IMPORTANT]
> Run TinyCache on a trusted local machine. The server has no authentication or TLS, and the dashboard displays stored values. Keep both ports private and use sample data.

## Quick start

```bash
git clone https://github.com/GowthamN-sp/TinyCache.git
cd TinyCache
```

Run `py launch.py` on Windows or `python3 launch.py` on macOS and Linux. The launcher starts the TCP server on port `6380` and opens the [dashboard](http://127.0.0.1:8787). Keep the terminal open. Press Ctrl+C to stop the server.

### Watch a key expire

Click **Run presence demo** in the dashboard. The demo writes a temporary online status, reads it immediately, and reads it again after its eight-second lifetime. **Activity** shows a hit followed by a miss. **Key explorer** shows the countdown and removes the expired key.

To try it yourself, open a second terminal in the repository root and run `py -m tinycache cli`. Substitute `python3` for `py` on macOS and Linux.

```text
tinycache> SETEX presence:42 30 online
"OK"
tinycache> GET presence:42
"online"
tinycache> INCR visits
1
tinycache> GET visits
"1"
```

This example assumes a fresh cache. Values are stored as strings. Counter commands return integers. After 30 seconds, `GET presence:42` returns `(nil)`. Type `EXIT` to disconnect.

## Python client

Run this example from the repository root with the server running. The client opens a TCP connection and closes it when the context manager exits.

```python
from tinycache import TinyCache

with TinyCache(port=6380) as cache:
    cache.setex("presence:42", 30, "online")
    status = cache.get("presence:42")
    visits = cache.incr("visits")

    print(f"Status: {status}")
    print(f"Visits: {visits}")
```

A missing key returns `None`. Use one client per thread. Each command runs atomically, so `INCR` avoids the race between separate reads and writes. Use `SETEX` when a value must have an expiry from the moment it is written.

See the [chat presence example](examples/chat_presence.py) for a runnable client.

## Docker Compose

Stop the Python launcher first. Both options use the same host ports.

```bash
docker compose up -d --build
docker compose ps
docker compose exec tinycache python -m tinycache cli
```

The [Compose configuration](compose.yaml) publishes both ports on loopback. The container stores snapshots in the `cache_data` volume, separate from the launcher's local file. Use `docker compose logs tinycache` to inspect startup and `docker compose down` to stop the service. Adding `-v` deletes the volume.

## Configuration

For direct control over the server, run this command instead of the launcher.

```bash
py -m tinycache server --port 6380 --dashboard 8787 --capacity 10000 --snapshot data/cache.json --autosave 15
```

| Option | Default for a bare server | Purpose |
| --- | --- | --- |
| `--port` | `6380` | TCP port for the CLI and Python client |
| `--dashboard` | Disabled | HTTP port for the dashboard and command console |
| `--capacity` | `10000` | Maximum live key count, independent of value size |
| `--snapshot` | Disabled | File to load on startup and save on clean shutdown |
| `--autosave` | Disabled | Seconds between saves. Requires a snapshot path |

The launcher enables the dashboard and saves every 15 seconds. A crash can lose writes since the last snapshot. Time spent offline counts toward expiration. Use a separate snapshot file for each running instance.

To experiment without a server, run `py -m tinycache local --capacity 2`. This shell owns an isolated cache. Try `SET a 1`, `SET b 2`, `GET a`, then `SET c 3`. Reading `a` makes it the most recently used key, so the cache evicts `b`.

## Commands

Commands ignore case. Keys preserve case. Quote values that contain spaces.

| Command | Behavior |
| --- | --- |
| `PING` | Returns `PONG` |
| `SET key value` | Writes a string and clears any previous expiry |
| `SETEX key seconds value` | Writes a string with a positive lifetime |
| `GET key` | Reads a string or returns a missing result |
| `DEL key` / `DELETE key` | Removes one key and returns 1 if it existed |
| `EXISTS key` | Returns 1 if the key exists, otherwise 0 |
| `INCR key` / `DECR key` | Changes an integer by one, starting from zero for a missing key |
| `EXPIRE key seconds` | Sets a deadline. Zero or negative values delete the key immediately |
| `TTL key` | Remaining seconds rounded up, −1 for no expiry, −2 for a missing key |
| `PERSIST key` | Removes a deadline |
| `KEYS pattern` | Lists matching keys in LRU order, for example `KEYS presence:*` |
| `DBSIZE` | Counts live keys |
| `SAVE` | Writes a snapshot if configured |
| `FLUSHDB` | Removes every key in the instance. Disabled in the browser console |

## How it works

```mermaid
flowchart TD
    A[CLI and Python clients] -->|TCP| B[Asyncio server]
    C[Browser dashboard] -->|HTTP| D[Dashboard adapter]
    D -->|Commands| B
    B --> E[Command handler]
    E --> F[In-memory store]
    F --> G[JSON snapshots]
    B --> H[Activity and metrics]
    H --> D
```

- **Concurrency.** The server waits for multiple sockets with `asyncio`. It executes each command on one event loop. Large scans and snapshot writes can delay other clients.
- **Eviction.** An ordered dictionary tracks usage. At capacity, the store removes expired entries before evicting the least recently used live key.
- **Observability.** The dashboard refreshes once per second. Only `GET` contributes to the hit rate. Dashboard polling leaves the usage order and hit rate unchanged.
- **Protocol.** TCP requests use newline-delimited JSON. TinyCache uses its own protocol, so Redis clients such as `redis-cli` cannot connect directly.

Read the [architecture guide](ARCHITECTURE.md) for the command lifecycle, wire format, and implementation trade-offs.

## Tests

```bash
py -m unittest discover -v
```

The suite covers expiration boundaries, eviction order, concurrent increments, snapshot recovery, and shared state between the dashboard and TCP clients. Network tests start their own local listeners.
