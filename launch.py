"""Start the local learning instance and open its dashboard once ready."""

import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen


def main():
    url = "http://127.0.0.1:8787"
    command = [
        sys.executable, "-m", "tinycache", "server",
        "--dashboard", "8787",
        "--snapshot", "data/cache.json",
        "--autosave", "15",
    ]
    process = subprocess.Popen(command, cwd=Path(__file__).resolve().parent)
    try:
        for _ in range(50):
            if process.poll() is not None:
                return process.returncode
            try:
                with urlopen(url + "/api/state", timeout=1) as response:
                    response.read()
            except URLError:
                time.sleep(0.1)
                continue

            webbrowser.open(url)
            break
        return process.wait()
    except KeyboardInterrupt:
        # Ctrl+C reaches both console processes. Allow the server to save.
        return process.wait(timeout=15)


if __name__ == "__main__":
    sys.exit(main())
