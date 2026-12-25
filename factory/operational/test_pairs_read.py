"""Refusal and recovery without a running producer, Git command or live source."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory import ROOT, commands, run
from factory.base.refs import BASE, encoded
from factory.operational import database, pairs, pairs_policy as policy, pairs_read as guard, pairs_wire
from factory.operational.test_pairs_store import SCOPE
from factory.operational.test_pairs_wire import example
import held_results


class Guard(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.state = base / "state"
        self.root = base / "checkout"
        self.enterContext(patch.dict(os.environ, XDG_STATE_HOME=str(self.state)))
        self.enterContext(patch.object(commands.store, "ROOT", self.root))
        self.enterContext(patch.object(policy, "tool", return_value="fixture"))
        self.enterContext(patch("factory.operational.source.repository", return_value="synthetic"))
        self.enterContext(patch("subprocess.run", side_effect=AssertionError("not on the read path")))
        self.enterContext(patch.object(pairs, "now", return_value=1000))
        (self.root / ".itl").mkdir(parents=True)
        shutil.copy(ROOT / ".itl/operational-store.toml", self.root / ".itl")
        self.cfg = database.config(self.root)
        database.init(self.cfg)
        work = "a"*32
        self.pointer = self.root / ".git/itl/repository"
        for path, text in [(self.pointer, work), (self.root / ".git" / BASE, "f"*40),
                           (self.state / "itl/repositories" / work / "home", "fixture")]:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)

    def allow(self, kept="strict"):
        policy.configure(self.root, self.cfg, "allow", scope=SCOPE, audience="fixture", kept=kept)

    def publish(self):
        with database.writer(self.cfg, "local", False) as db:
            database.enable_pairs(db)
            access = policy.permit(self.root, self.cfg)
            epoch, serial = pairs.next_version(db, self.cfg, access)
            board = dict(example("01-open"), scope=SCOPE, epoch=epoch, version=serial, checkedAtMs=1000, expiresAtMs=61000)
            payload = pairs_wire.encode(board)
            pairs.publish(db, self.cfg, access, database.instance(db), payload)
            return payload

    def hold(self, state):
        path = held_results.home() / "H1/hold.json"
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(encoded(dict(schema=held_results.SCHEMA, id="H1", repository=str(self.root), state=state,
                                     case="fixture/private", sessions=[], why="fixture", by="fixture", at=0,
                                     decided=None if state == held_results.WAITS else dict(why="fixture", at="then"))))
        return path

    def test_disabled_and_revoked_even_when_the_data_is_absent(self):
        self.assertEqual(guard.read(self.root), guard.WITHHELD)
        self.allow()
        self.assertEqual(guard.read(self.root), guard.UNAVAILABLE)
        raw = self.publish()
        self.assertEqual(guard.read(self.root), (200, raw))
        said = []
        self.assertEqual(run.run(["store", "pairs", "--json"], out=said.append), 0)
        self.assertEqual(json.loads(said[0]), json.loads(raw))
        self.assertEqual(run.run(["store", "pairs-access", "deny"], out=said.append), 0)
        self.assertEqual(guard.read(self.root), guard.WITHHELD)
        self.allow()
        self.assertEqual(guard.read(self.root), guard.WITHHELD)
        new = self.publish()
        self.assertNotEqual(json.loads(raw)["epoch"], json.loads(new)["epoch"])
        self.assertEqual(guard.read(self.root), (200, new))
        self.pointer.write_text("b"*32)
        self.assertEqual(guard.read(self.root), guard.WITHHELD)

    def test_a_grant_for_different_names_cannot_be_reused(self):
        with patch.object(policy, "ALIASES", "neutral-v1"):
            self.allow()
            old = self.publish()
        self.assertEqual(guard.read(self.root), guard.WITHHELD)
        self.allow()
        self.assertEqual(guard.read(self.root), guard.WITHHELD)
        new = self.publish()
        self.assertNotEqual(json.loads(new)["epoch"], json.loads(old)["epoch"])
        self.assertEqual(guard.read(self.root), (200, new))

    def test_the_baseline_is_found_in_a_large_packed_file(self):
        self.allow()
        raw = self.publish()
        loose = self.root / ".git" / BASE
        loose.unlink()
        many = b"".join(b"%040x refs/heads/%064d\n" % (i, i) for i in range(50_000))  # over 5 MB. One real repository has 26.
        line = b"f"*40 + b" " + BASE.encode()
        packed = self.root / ".git/packed-refs"
        packed.write_bytes(b"# pack-refs with: peeled fully-peeled sorted\n" + many + line + b"\n")
        self.assertEqual(guard.read(self.root), (200, raw))
        with patch.object(policy.os, "pread", wraps=os.pread) as checked:
            self.assertEqual(guard.read(self.root), (200, raw))
            self.assertEqual(checked.call_count, 2)  # The offset alone cannot authorize a read.
        for other in (many, many + line + b"-other\n", many + line.replace(b"f", b"e", 40) + b"\n",
                      line + b"\n" + line + b"\n", b""):
            packed.write_bytes(other)
            self.assertEqual(guard.read(self.root), guard.WITHHELD)

    def test_a_publication_in_progress_is_no_outage(self):
        self.allow()
        raw = self.publish()
        actual = pairs.snapshot
        for failures, answer in ((2, (200, raw)), (3, guard.UNAVAILABLE)):
            with patch.object(pairs, "snapshot", side_effect=[*[ValueError()]*failures, unittest.mock.DEFAULT], wraps=actual) as reads:
                self.assertEqual(guard.read(self.root), answer)
                self.assertEqual(reads.call_count, 3)

    def test_withdrawal_wins_even_during_a_failed_sqlite_read(self):
        self.allow()
        self.publish()
        actual = guard._read
        for success in (True, False):
            self.allow()
            self.publish()
            def during(*args):
                result = actual(*args)
                policy.configure(self.root, self.cfg, "deny")
                if not success:
                    raise ValueError("not public")
                return result
            with patch.object(guard, "_read", side_effect=during):
                self.assertEqual(guard.read(self.root), guard.WITHHELD)

    def test_a_hold_that_has_already_cleared_and_two_permanent_hold_policies(self):
        self.allow()
        self.publish()
        self.hold(held_results.WAITS)
        self.hold(held_results.CLEARED)
        self.assertEqual(guard.read(self.root), guard.WITHHELD)
        self.publish()
        self.hold(held_results.KEPT)
        self.assertEqual(guard.read(self.root), guard.WITHHELD)
        self.allow("independent")
        self.assertEqual(guard.read(self.root), guard.WITHHELD)
        raw = self.publish()
        self.assertEqual(guard.read(self.root), (200, raw))
        path = self.hold(held_results.WAITS)
        self.assertEqual(guard.read(self.root), guard.WITHHELD)
        path.write_bytes(b'{}')
        self.assertEqual(guard.read(self.root), guard.WITHHELD)
        path.unlink()
        path.symlink_to("missing")
        self.assertEqual(guard.read(self.root), guard.WITHHELD)

    def test_no_stale_future_or_rebuilt_answer(self):
        self.allow()
        self.publish()
        for when, code in [(999, 503), (1000, 200), (41000, 200), (41001, 503), (61000, 503)]:
            with patch.object(pairs, "now", return_value=when):
                self.assertEqual(guard.read(self.root)[0], code)
        actual = pairs.snapshot
        def rebuild(*args):
            data = actual(*args)
            with database.writer(self.cfg, "local", False) as db, db:
                db.execute("BEGIN IMMEDIATE")
                database.renew(db)
            return data
        with patch.object(pairs, "snapshot", side_effect=rebuild):
            self.assertEqual(guard.read(self.root), guard.UNAVAILABLE)
        self.assertEqual(guard.read(self.root), guard.UNAVAILABLE)
