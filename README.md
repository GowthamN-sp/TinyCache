# TinyCache

Build a mental model of a cache in two passes. Start with one process, then let several clients share the same data over TCP. Python 3.10+ and the standard library are enough.

Extract the ZIP and open PowerShell in the folder containing this README. On macOS or Linux use `python3` in place of `py`.

## Start here · Live dashboard

Run `py launch.py` from the project folder. Keep the terminal open. The launcher starts one local server and opens [the dashboard](http://127.0.0.1:8787). If the browser doesn't open, visit that address manually. Use Ctrl+C to stop. Choose either this launcher or Docker, since both use the same ports.

1. Click **Run presence demo**. A new key represents a user online for eight seconds. Watch the countdown, then check Activity for a hit and a miss. On a new instance the GET hit rate will be 50%. The demo writes one key, which can evict a key at capacity.
2. In a second PowerShell window run `py -m tinycache cli`. Type `INCR visits` twice. Watch the value change in your browser. Run `GET visits` to add a hit.
3. Enter `SAVE` in the dashboard. Stop and reopen the launcher. The visits key should return. The graph and activity start fresh each time.

The dashboard refreshes every second and shows up to 100 recent keys. Names and values are shortened for display. The activity log tracks the last 30 successful commands. Failed commands and dashboard polling are excluded. Only GET counts toward hit rate. In the browser, use the Run button or click a sample to execute it immediately.

### Run the same server manually

```powershell
py -m tinycache server --dashboard 8787 --snapshot data/cache.json --autosave 15
```

The default launcher saves every 15 seconds and on a clean stop. For other ports, add `--port 6381` and change the dashboard argument to 8788. Use the same TCP port in the CLI and Python client. Skip --dashboard to run without HTTP. Do not set TINYCACHE_CONTAINER on the host.

### Local Docker deployment

Start Docker Desktop in Linux container mode. Stop the Python launcher before using Docker. From the folder containing compose.yaml, run:

```powershell
docker compose up -d --build
docker compose ps
docker compose exec tinycache python -m tinycache cli
```

Open http://127.0.0.1:8787 and run the same demo. Use EXIT to leave the CLI. Use `docker compose logs tinycache` to inspect startup and `docker compose down` to stop. The named volume survives normal shutdowns. The volume and the Python launcher's data folder are separate. Avoid the -v removal flag if you want to keep your data.

Both published ports are bound to loopback. Other containers on the same Docker network can also reach the service. Keep the network private and never expose either port to the internet. This demo has no login or TLS.

## Phase 1 · Run the storage engine locally

```powershell
py -m tinycache local --capacity 2
```

Enter these commands one at a time.

```text
SET name "Gowtham N"
SET project TinyCache
GET name
SET language Python
KEYS *
GET project
```

Predict which key disappears before you run KEYS. Reading name moved it to the end of the usage order. The third write evicts project, so GET project prints (nil).

Now try expiration.

```text
INCR visits
EXPIRE visits 10
INCR visits
TTL visits
```

The counter is now 2. The second increment keeps the original deadline. Wait ten seconds, then run GET visits and TTL visits. Expect (nil) and -2. Use EXIT to close this private session.

Read tinycache/store.py first, then commands.py and cli.py. Run the engine tests with `py -m unittest tests.test_store -v`.

## Phase 2 · Share the cache

Start the server in terminal A.

```powershell
py -m tinycache server --snapshot data/cache.json
```

In terminal B, from the same directory, run the ChatU-style presence example and connect to the server.

```powershell
py -m examples.chat_presence
py -m tinycache cli
```

```text
GET chat:online:gowtham
TTL chat:online:gowtham
GET chat:connections
SAVE
EXIT
```

The status lasts 30 seconds. The count has no expiration. Stop terminal A with Ctrl+C, start it again with the same snapshot path, and reconnect. Check both keys after 30 seconds. Time spent offline counts toward the deadline.

Use --port 6381 on both server and cli if 6380 is busy. The example uses the default port. Without --snapshot all data disappears when the owning process exits. Only one process should own a snapshot path. Use a dedicated new file.

## Use the Python client

Run from the project root while the server is listening.

```python
from tinycache import TinyCache

with TinyCache() as cache:
    cache.set("menu:today", "Masala dosa")
    cache.expire("menu:today", 60)

    menu = cache.get("menu:today")
    print(menu)
    print(cache.execute("KEYS", "menu:*"))
```

One client per thread. A single command runs uninterrupted. A sequence such as SET followed by EXPIRE is two separate operations.

## Command reference

| Input | Result |
| --- | --- |
| PING | PONG |
| SET key value | OK, replaces the value and clears any deadline |
| SETEX key seconds value | Set a value with a positive lifetime in one command |
| GET key | String or (nil) if absent |
| DEL key or DELETE key | 1 if deleted, otherwise 0 |
| EXISTS key | 1 if present, otherwise 0 |
| INCR key or DECR key | Updated integer, starting from zero for a missing key |
| EXPIRE key seconds | 1 if present, otherwise 0. Nonpositive durations delete immediately |
| TTL key | Seconds rounded up, -1 for no deadline, -2 for absent |
| PERSIST key | 1 if a deadline was removed, otherwise 0 |
| KEYS pattern | Matching keys from least to most recently used. Try KEYS * |
| DBSIZE | Number of live keys |
| FLUSHDB | Removes every key in this instance |
| SAVE | Writes a snapshot when configured |
| HELP, EXIT | Shell controls |

Commands ignore case. Keys preserve case. Use double quotes around values with spaces. In the Python client, missing values return None.

## Verification and limits

Run `py -m unittest discover -v` from this directory. The network tests choose a free loopback port and launch their own server.

This is a learning project for trusted local use. It uses newline-delimited JSON, so redis-cli and redis-py cannot connect directly. There is no authentication or encryption. Any local client can clear the database. Use sample data. Requests should stay below 64 KiB. Capacity limits the key count, not memory in bytes. A crash can lose changes since the last SAVE. See ARCHITECTURE.md for design decisions and exercises.
