import unittest
from unittest.mock import Mock

from tinycache.commands import CommandError, Commands
from tinycache.store import Store


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.clock = Mock(return_value=100)
        self.store = Store(capacity=2, clock=self.clock)
        self.execute = Commands(self.store).execute

    def test_missing_and_empty_are_distinct(self):
        self.assertIsNone(self.store.get("a"))
        self.execute(["set", "a", ""])
        self.assertEqual(self.store.get("a"), "")
        self.assertEqual(self.store.delete("a"), 1)
        self.assertEqual(self.store.delete("a"), 0)

    def test_expiration_boundary_without_sleep(self):
        self.store.set("user", "Gowtham")
        self.assertEqual(self.store.ttl("user"), -1)
        self.store.expire("user", "10")
        self.clock.return_value = 109
        self.assertEqual(self.store.ttl("user"), 1)
        self.clock.return_value = 110
        self.assertEqual(self.store.ttl("user"), -2)
        self.assertIsNone(self.store.get("user"))

    def test_overwrite_resets_deadline(self):
        self.store.set("a", "first")
        self.store.expire("a", "3")
        self.store.set("a", "second")
        self.assertEqual(self.store.ttl("a"), -1)

    def test_counter_keeps_deadline(self):
        self.assertEqual(self.store.incr("hits"), 1)
        self.store.expire("hits", "5")
        self.assertEqual(self.store.decr("hits"), 0)
        self.assertEqual(self.store.ttl("hits"), 5)
        self.assertEqual(self.store.persist("hits"), 1)
        self.assertEqual(self.store.ttl("hits"), -1)

    def test_bad_counter_keeps_original_value(self):
        self.store.set("a", "hello")
        with self.assertRaises(CommandError):
            self.execute(["INCR", "a"])
        self.assertEqual(self.store.get("a"), "hello")

    def test_recent_read_protects_key(self):
        self.store.set("a", "1")
        self.store.set("b", "2")
        self.store.get("a")
        self.store.set("c", "3")
        self.assertEqual(self.store.keys("*"), ["a", "c"])

    def test_expired_keys_leave_before_live_ones(self):
        self.store.set("a", "1")
        self.store.set("b", "2")
        self.store.expire("b", "1")
        self.clock.return_value = 101
        self.store.set("c", "3")
        self.assertEqual(self.store.exists("a"), 1)
        self.assertEqual(self.store.size(), 2)

    def test_invalid_commands(self):
        for parts in ([], ["GET"], ["UNKNOWN"], ["SAVE"], ["SET", "x"]):
            with self.subTest(parts=parts), self.assertRaises(CommandError):
                self.execute(parts)

    def test_pattern_and_clear(self):
        self.store.set("chat:1", "hi")
        self.store.set("user:1", "Gowtham")
        self.assertEqual(self.store.keys("chat:*"), ["chat:1"])
        self.execute(["FLUSHDB"])
        self.assertEqual(self.store.size(), 0)
