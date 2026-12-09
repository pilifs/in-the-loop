"""Cheap regression controls for the last-copy and interrupted-purge decisions."""
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import storage


class Release(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        base = Path(work.name)
        # A test host may place its fixtures on tmpfs. The volume-substitution exercise
        # checks admission on a real disk; these tests exercise the generation transitions.
        guard = patch.object(storage, "check_folder") if base.is_relative_to(Path("/tmp")) else None
        if guard:
            guard.start()
            self.addCleanup(guard.stop)
        self.router = storage.Router(base / "disk", base / "journal")
        self.router.initialize()

    def test_changed_input_is_pinned_even_with_a_clean_release_plan(self):
        r = self.router
        with r.staging("resolver", "fixture") as tmp:
            stage = tmp / "verified"
            stage.mkdir()
            (stage / "input").write_bytes(b"verified")
            key = hashlib.sha256(b"key").hexdigest()
            ref = r.publish(stage, key, "resolver", role="test")
        r.record_review(key, "producer finished")
        generation = r.explain(allocation=key)[0]["generation"]
        with self.assertRaises(storage.Held):
            r.release(key, generation, lambda row: None)
        with r.writer() as db:
            db.execute("UPDATE allocations SET archive=? WHERE id=?", ("test receipt", key))
            file = r.live(r.get(db, key)) / "input"
        file.chmod(0o644)
        file.write_bytes(b"unique changed bytes")
        with self.assertRaisesRegex(storage.Held, "differs"):
            r.release(key, generation, lambda row: None)
        self.assertEqual(file.read_bytes(), b"unique changed bytes")
        self.assertTrue(ref["manifestDigest"])

    def test_interrupted_purge_preserves_an_unexpected_new_member(self):
        r = self.router
        a = r.allocate("scratch", "case", "reviewed probe")
        (Path(a["path"]) / "probe").write_bytes(b"retired")
        r.record_review(a["id"], "retained in the case")
        r.release(a["id"], a["generation"], now=1)
        with patch.object(storage.shutil, "rmtree", side_effect=InterruptedError):
            with self.assertRaises(InterruptedError):
                r.purge(a["id"], now=storage.GRACE + 2, enabled=True)
        unexpected = r.root / "recycle" / a["generation"] / "new"
        unexpected.write_bytes(b"new evidence")
        with self.assertRaisesRegex(storage.Held, "changed material"):
            r.purge(a["id"], now=storage.GRACE + 3, enabled=True)
        self.assertEqual(unexpected.read_bytes(), b"new evidence")


if __name__ == "__main__":
    unittest.main()
