"""Run with python -m examples.chat_presence while the server is running."""

from tinycache import TinyCache


def main():
    with TinyCache() as cache:
        key = "chat:online:gowtham"
        cache.setex(key, 30, "online")
        print("Status:", cache.get(key))
        print("Seconds remaining:", cache.ttl(key))
        print("Connections so far:", cache.incr("chat:connections"))


if __name__ == "__main__":
    main()
