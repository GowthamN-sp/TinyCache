import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from tinycache import Store
from tinycache.snapshot import Snapshot


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.json"

    @patch("tinycache.snapshot.time.time")
    def test_downtime_counts_toward_ttl(self, wall_clock):
        wall_clock.return_value = 1000
        original = Store(clock=Mock(return_value=55))
        original.set("short", "expires")
        original.expire("short", "5")
        original.set("long", "survives")
        original.expire("long", "30")
        original.set("forever", "stays")
        Snapshot(self.path, original).save()

        wall_clock.return_value = 1010
        restored = Store(clock=Mock(return_value=2))
        Snapshot(self.path, restored).load()
        self.assertIsNone(restored.get("short"))
        self.assertEqual(restored.ttl("long"), 20)
        self.assertEqual(restored.get("forever"), "stays")

    def test_corrupt_file_does_not_replace_state(self):
        self.path.write_text('[["valid","1",null],["invalid"]]', encoding="utf-8")
        store = Store()
        store.set("original", "data")
        with self.assertRaises(ValueError):
            Snapshot(self.path, store).load()
        self.assertEqual(store.keys("*"), ["original"])

    def test_restart_preserves_lru_order(self):
        original = Store(2)
        original.set("a", "1")
        original.set("b", "2")
        original.get("a")
        Snapshot(self.path, original).save()
        restored = Store(2)
        Snapshot(self.path, restored).load()
        restored.set("c", "3")
        self.assertEqual(restored.keys("*"), ["a", "c"])
