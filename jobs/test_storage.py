"""Cheap regression controls for the last-copy and interrupted-purge decisions."""
import fcntl
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import storage
import storage_capacity
import storage_copy


class ProjectOccupancy(unittest.TestCase):
    def test_overlapping_queries_count_hard_links_and_measure_the_readiness_symlink_itself(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case, peer = root / "case", root / "peer"
            case.mkdir()
            peer.mkdir()
            jar = case / "jar"
            jar.write_bytes(b"original" * 1024)
            os.link(jar, peer / "jar")
            (case / "readiness").symlink_to(peer, target_is_directory=True)
            (case / "missing").symlink_to(peer / "absent")
            blocks = jar.stat().st_blocks * 512
            self.assertGreater(blocks, 0)
            one = storage_capacity.footprint([case, jar, case], ownership=True)
            self.assertEqual(one["inodes"], 4)
            self.assertEqual(one["sharedOutsideSelectionBytes"], blocks)
            self.assertEqual(one["exclusiveBytes"], one["allocatedBytes"] - blocks)
            both = storage_capacity.footprint([case, peer], ownership=True)
            self.assertEqual(both["inodes"], 5)
            self.assertEqual(both["sharedOutsideSelectionBytes"], 0)
            self.assertEqual(both["exclusiveBytes"], both["allocatedBytes"])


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

    def test_allocation_can_finish_during_both_plan_walks_and_the_owner_check(self):
        r = self.router
        flock, measure, members = fcntl.flock, storage.measure, storage.members
        completed = []

        def allocate(stage):
            # Turn a lock wait into an immediate failure. No thread scheduling or sleep.
            with patch.object(fcntl, "flock", lambda fd, how: flock(fd, how | fcntl.LOCK_NB)):
                r.allocate("scratch", stage, "independent")
            completed.append(stage)

        with patch.object(r, "backup"), patch.object(os, "fsync"):
            first = r.allocate("work", "job", "test")
            with patch.object(storage, "measure", lambda path: allocate("measure") or measure(path)):
                plan = r.plan(lambda _: allocate("owner"))
            self.assertEqual([row["id"] for row in plan], [first["id"]])
            with patch.object(storage, "members", lambda path: allocate("accounting") or members(path)):
                totals = storage_capacity.accounting(r, plan)
            self.assertEqual(completed, ["owner", "measure", "accounting"])
            self.assertEqual(totals["uniqueInodes"], 1)
            self.assertEqual(storage_capacity.accounting(r, [{**plan[0], "generation": "old"}])["uniqueInodes"], 0)
            with r.reader() as db:
                self.assertEqual(db.execute("SELECT count(*) FROM events WHERE action='plan'").fetchone()[0], 1)

    def test_a_question_checks_the_volume_once_and_a_writer_every_time(self):
        with patch.object(self.router, "check_mount") as look:
            with storage.one_look():
                volume = {self.router.verify() for _ in range(3)}
                self.assertEqual((len(volume), look.call_count), (1, 1))
                look.side_effect = storage.Held("gone")     # what was seen holds for this question
                self.assertEqual({self.router.verify()}, volume)
                with self.assertRaisesRegex(storage.Held, "gone"), self.router.input_writer("0" * 64, "seal"):
                    self.fail("the input writer reused a cached volume check")
                self.assertFalse((self.router.control / "seal-locks").exists())
                with self.assertRaisesRegex(storage.Held, "gone"), self.router.writer():
                    self.fail("the write reused a cached volume check")
                self.assertEqual({self.router.verify()}, volume)
            for _ in range(2):
                self.assertRaises(storage.Held, self.router.verify)
            self.assertEqual(look.call_count, 5)
            with storage.one_look():                        # a no holds as well
                self.assertEqual({self.router.wait_reason() for _ in range(3)}, {"proof storage: gone"})
            self.assertEqual(look.call_count, 6)
        other = storage.Router(self.router.root, self.router.control, mount=self.router.root.parent, filesystem_uuid="other")
        with storage.one_look(), patch.object(other, "check_mount", side_effect=storage.Held("wrong mount")):
            self.assertEqual({self.router.verify()}, volume)
            self.assertEqual(other.wait_reason(), "proof storage: wrong mount")

    def test_binding_copy_verifies_links_across_areas_and_preserves_the_old_writer_on_failure(self):
        old = self.router
        one = old.root / "inputs" / "member"
        one.write_bytes(b"shared input")
        os.link(one, old.root / "scratch" / "member")
        (old.root / "work" / "readiness").symlink_to(one)
        new = storage.Router(old.root.with_name("copy"), old.control)
        shutil.copytree(old.root, new.root, symlinks=True)
        with self.assertRaisesRegex(storage.Held, "copied scratch differs"):
            new.bind_copy(old.root)
        self.assertIsNone(old.wait_reason())
        other = new.root / "scratch" / "member"
        other.unlink()
        os.link(new.root / "inputs" / "member", other)
        os.setxattr(one, "user.proof-policy", b"retained")
        with self.assertRaisesRegex(storage.Held, "copied inputs differs"):
            new.bind_copy(old.root)
        os.setxattr(other, "user.proof-policy", b"retained")
        receipt = new.bind_copy(old.root)
        self.assertEqual(receipt["areas"]["scratch"]["hardLinks"], 1)
        with self.assertRaises(storage.Held):
            old.allocate("scratch", "old", "stale write")

    def test_a_cut_after_commit_requires_the_exact_copy_and_preserves_rollback(self):
        old = self.router
        a = old.allocate("work", "trial", "copy")
        folder = Path(a["path"])
        (folder / "work").mkdir()
        note = {"schema": "repository-copy/v2", "state": "trimmed", "attempt": a["id"], "generation": a["generation"],
                "work": storage.identity(folder / "work"), "source": "a" * 40, "kept": ["deleted"]}
        (folder / storage_copy.NOTE).write_text(json.dumps(note))
        new = storage.Router(old.root.with_name("copy"), old.control)
        shutil.copytree(old.root, new.root)
        other = new.root / folder.relative_to(old.root)
        original = os.replace

        def cut(src, dst):
            if dst == new.binding:
                raise InterruptedError()
            original(src, dst)

        with patch.object(storage.os, "replace", cut), self.assertRaises(InterruptedError):
            new.bind_copy(old.root)
        for router in (new, old):
            self.assertRaises(storage.Held, router.verify)
        third = storage.Router(old.root.with_name("third"), old.control)
        with self.assertRaisesRegex(storage.Held, "journal does not match"):
            third.bind_copy(old.root, copy=True)
        self.assertFalse(third.root.exists())
        for path in (folder, other):
            (path / "extra").touch()
        with self.assertRaisesRegex(storage.Held, "journal does not match"):
            new.bind_copy(old.root)
        for path in (folder, other):
            (path / "extra").unlink()
        self.assertEqual(new.bind_copy(old.root)["trimmedExports"], 1)

        def check(router, path):
            with router.reader() as db:
                row = router.get(db, a["id"])
                return storage_copy.verify_export(db, router, row, path, *storage_copy.read_note(path))

        self.assertEqual(check(new, other), storage.identity(other / "work"))
        copied = other / storage_copy.NOTE
        copied.write_text(json.dumps({**note, "kept": []}))
        self.assertRaises(storage.Held, check, new, other)
        copied.write_text(json.dumps(note))
        (other / "work").rename(other / "saved")
        (other / "work").mkdir()
        self.assertRaises(storage.Held, check, new, other)
        (other / "work").rmdir()
        (other / "saved").rename(other / "work")
        self.assertEqual(old.bind_copy(new.root)["trimmedExports"], 1)
        self.assertEqual(check(old, folder), note["work"])
        with old.reader() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM events WHERE action='bind verified copy'").fetchone()[0], 2)

    def test_a_switch_holds_unfinished_mismatched_and_busy_exports(self):
        old = self.router
        a = old.allocate("work", "job", "trial")
        folder = Path(a["path"])
        (folder / "work").mkdir()
        new = storage.Router(old.root.with_name("copy"), old.control)
        shutil.copytree(old.root, new.root)
        lease = old.lease(a["id"], "busy")
        with self.assertRaisesRegex(storage.Held, "holders"):
            new.bind_copy(old.root)
        old.finish(lease)
        note = {"schema": "repository-copy/v2", "attempt": a["id"], "state": "trimmed", "generation": a["generation"],
                "source": "a" * 40, "work": storage.identity(folder / "work"), "kept": []}
        for wrong in ({"state": "trimming"}, {"generation": "previous"}, {"work": [0, 1]}, {"schema": "unknown"}):
            for root in (old.root, new.root):
                (root / folder.relative_to(old.root) / storage_copy.NOTE).write_text(json.dumps({**note, **wrong}))
            with patch.object(storage_copy, "inventory", side_effect=AssertionError("hashed first")):
                with self.assertRaisesRegex(storage.Held, a["id"]):
                    new.bind_copy(old.root, copy=True)
            old.verify()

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
        with patch.object(r, "holds", side_effect=ValueError("unavailable")) as holds:
            stale = {}
            with self.assertRaises(storage.Held):
                r.release(key, "stale", seen=stale)
            self.assertEqual(stale["allocation"]["generation"], generation)
            self.assertNotIn("holds", stale)
            with self.assertRaises(storage.Held):
                r.purge(key, enabled=False)
            holds.assert_not_called()
        seen = {}
        with self.assertRaises(storage.Held):
            r.release(key, generation, lambda row: None, seen=seen)
        self.assertEqual((seen["allocation"]["generation"], seen["holds"]), (generation, ["unverified archive custody"]))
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
