"""From recorded writer events to guarded answers in a private database. No installed service."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory import ROOT, calls, commands, run
from factory.base.refs import LINE, key
from factory.briefs.writer_attention import record_job_actions
from factory.operational import database, disclosure, follow, project, query, revision, source, wake
from build.observability.test_admissions import AdmissionFixture
from build.observability.test_source import fixture
import held_results as held
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401


def issue(name, job="job1"):
    return {name: dict(job=job, source="collector", reason="collection-hook", level="action",
                       observedAt="2026-12-24T10:10:00Z", hook="not retained", occurrence="internal")}


class Store(unittest.TestCase):
    def setUp(self):
        self.top = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.root = self.top / "checkout"
        self.state = self.top / "state"
        self.enterContext(patch.dict(os.environ, XDG_STATE_HOME=str(self.state)))
        self.enterContext(patch.object(commands.store, "ROOT", self.root))
        self.authority = fixture(self.root)
        self.refs = self.writer_refs()
        (self.root / ".itl").mkdir()
        shutil.copy(ROOT / ".itl/operational-store.toml", self.root / ".itl")
        self.cfg = database.config(self.root)
        self.before = {}

    def writer_refs(self):
        return subprocess.check_output(["git", "for-each-ref", "refs/itl/writer"], cwd=self.root)

    def tearDown(self):
        self.assertEqual(self.writer_refs(), self.refs)  # no admission, reconciliation or writer control change

    def call(self, *words, code=0):
        out = []
        self.assertEqual(run.run(["store", *words, "--json"], out=out.append, record=calls.keep), code, out)
        return json.loads(out[0])

    def write(self, actions):
        with self.authority.ledger() as ledger:
            record_job_actions(ledger, "fixture", {"jobActions": self.before}, actions)
        self.before = actions

    @cost("tool")
    def test_independent_blockers_recurrence_and_page_membership(self):
        self.assertEqual(self.call("status", code=3)["state"], "missing")
        self.assertFalse(self.state.exists())
        self.call("init")
        empty = self.call("status", code=3)
        self.assertIsNone(empty["counts"])
        first, other = issue("private-one"), issue("private-two")
        self.write(first | other)
        self.call("ingest")
        page = self.call("actions", "--job", "job1", "--open", "--limit", "1")
        self.assertTrue(page["more"])
        cursor = page["after"]
        self.assertFalse(self.call("actions", "--job", "job1", "--open", "--after", cursor)["more"])
        self.assertEqual(self.call("actions", "--after", cursor, code=3)["state"], "cursor-expired")
        self.write(other)
        self.assertEqual(self.call("status")["state"], "catching-up")
        self.write(other | first)
        self.call("ingest")
        self.assertEqual(self.call("actions", "--job", "job1", "--open", "--after", cursor, code=3)["state"],
                         "cursor-expired")
        rows = self.call("actions")
        self.assertEqual(rows["counts"], dict(observed=3, cleared=1, open=2))
        a, b, c = rows["items"]
        self.assertEqual(c["previous"], a["clear"])
        self.assertEqual(self.call("actions", "--open")["items"], [b, c])
        self.assertNotEqual(a["observation"], c["observation"])
        self.assertEqual(self.call("actions", "--job", "other")["items"], [])
        self.assertEqual(self.call("actions", "--limit", "101", code=2)["state"], "bad-query")
        self.assertEqual(self.call("changes", "--after", page["changes_after"])["items"][0]["observation"],
                         a["observation"])
        all_changes = self.call("changes", "--after", empty["changes_after"])
        self.assertEqual([x["id"] for x in all_changes["items"]],
                         [a["observation"], b["observation"], a["clear"], c["observation"]])
        with database.writer(self.cfg, "local", False) as db:
            project.catch_up(db, self.root, "fixture")
            self.assertEqual(db.total_changes, 0)
            stored = " ".join(db.iterdump())
            for word in ("private-one", "private-two", "not retained", "internal"):
                self.assertNotIn(word, stored)
            db.execute("UPDATE metadata SET doc=json_set(doc,'$.instance',?)", ("a" * 32,))
        self.assertEqual(self.call("changes", "--after", all_changes["after"], code=3)["state"], "cursor-expired")

    @cost("tool")
    def test_roll_back_resume_conflict_and_orphan_clear(self):
        database.init(self.cfg)
        self.write(issue("one"))
        head = source.pin(self.root, None)
        at, event = next(source.transitions(self.root, None, head))
        with database.writer(self.cfg, "local", False) as db:
            instance = database.instance(db)
            db.execute("CREATE TEMP TRIGGER fail BEFORE INSERT ON positions BEGIN SELECT RAISE(ABORT,'stop'); END")
            with self.assertRaises(sqlite3.IntegrityError):
                project.catch_up(db, self.root, "fixture")
            self.assertFalse(db.in_transaction)
            for table in project.FIELDS:
                self.assertEqual(db.execute(f"SELECT count(*) FROM {table}").fetchone(), (0,))
            db.execute("DROP TRIGGER fail")
            project.catch_up(db, self.root, "fixture")
            before = db.total_changes
            saved = project.apply(db, instance, None, at, event, time.time())
            with self.assertRaises(project.Moved):
                project.apply(db, instance, None, at, None, time.time())
            with self.assertRaises(project.Moved):
                project.apply(db, "old", saved, at, event, time.time())
            with self.assertRaisesRegex(source.Gap, "conflicting-event"):
                project.apply(db, instance, saved, dict(at, digest="0" * 64), event, time.time())
            self.assertEqual(db.total_changes, before)
            with self.authority.ledger() as ledger:
                ledger.fact("fixture", project.CLEAR, "job/job1", key(["missing", None]), {"blocker": "missing"})
            with self.assertRaisesRegex(source.Gap, "orphan-clear"):
                project.catch_up(db, self.root, "fixture")
        status = self.call("status", code=3)
        self.assertEqual((status["gap"], status["position"]["id"], status["counts"]["open"]),
                         ("orphan-clear", event["id"], 1))
        # Restoring only up to the saved anchor loses an interval that we know existed.
        with self.authority.ledger() as ledger:
            ledger.db.execute("DELETE FROM events WHERE seq>?", (at["seq"],))
        self.assertEqual(self.call("ingest", code=3)["state"], "gap")
        self.assertEqual(self.call("status", code=3)["gap_through"], status["gap_through"])

    @cost("tool")
    def test_a_position_and_change_cannot_mask_old_counts_after_a_split_commit(self):
        database.init(self.cfg)
        self.write(issue("one"))
        self.call("ingest")
        with database.reader(self.cfg) as db:
            old = db.execute("SELECT doc FROM counts").fetchone()[0]
        self.write({})
        self.call("ingest")
        with database.writer(self.cfg, "local", False) as db:
            db.execute("UPDATE counts SET doc=?", (old,))
        self.assertEqual(query.read(self.root, "actions"), {"state": "inconsistent-position"})

    @cost("tool")
    def test_stalled_consumer_and_live_holds_even_when_no_event_arrives(self):
        database.init(self.cfg)
        self.write(issue("a"))
        self.call("ingest")
        with database.writer(self.cfg, "local", False) as db:
            stream = follow.changes(self.root, follow=True)
            self.addCleanup(stream.close)
            row = next(stream)
            self.assertEqual(len(row["items"]), 1)
            self.write({})
            project.catch_up(db, self.root, "fixture")
            self.assertEqual(db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone(), (0, 0, 0))
            self.assertEqual(next(stream)["items"][0]["kind"], project.CLEAR)
            case = "verification/projects/a/one"
            (self.root / case).mkdir(parents=True)
            held.add(self.root, case, "private")
            self.assertEqual(next(stream), {"state": "cursor-expired"})
            self.assertEqual(self.call("status")["counts"], dict(observed=0, cleared=0, open=0))
            for question in ("actions", "changes"):
                page = self.call(question)
                self.assertFalse(page["items"])
                self.assertNotIn("job1", json.dumps(page))
                self.assertIsNone(page["counts"])
            held_stream = follow.changes(self.root, follow=True)
            self.addCleanup(held_stream.close)
            self.assertEqual(next(held_stream)["withheld"], 2)
            with patch.object(held.person, "at_terminal", return_value=True):
                held.decide(self.root, "H1", held.CLEARED, "cleared")
            self.assertEqual(next(held_stream), {"state": "cursor-expired"})
            self.assertEqual(self.call("status")["counts"]["observed"], 1)
            (held.home() / "H1/hold.json").write_text("?")
            self.assertEqual(self.call("actions", code=3), {"state": "policy-unavailable"})

    @cost("tool")
    def test_policy_change_after_snapshot_discards_the_page(self):
        database.init(self.cfg)
        self.write(issue("one"))
        self.call("ingest")
        before, after = disclosure.read(self.root), disclosure.read(self.root)
        previous = query.read(self.root)["changes_after"]
        after.stamp = ("changed", None)
        with patch.object(disclosure, "read", side_effect=[before, after]):
            self.assertEqual(query.read(self.root, "actions"), {"state": "policy-changed"})
        with patch.object(disclosure, "read", return_value=after):
            self.assertEqual(query.read(self.root, "changes", after=previous), {"state": "cursor-expired"})

    @cost("tool")
    def test_follower_rechecks_after_lost_wake_and_releases_on_code_change(self):
        database.init(self.cfg)
        change = database.Error("restart-required")
        with patch.object(follow, "Code") as code, patch.object(wake, "watch") as watch:
            code.return_value.revision = "a" * 40
            stream = follow.ingest(self.root, follow=True)
            self.assertEqual(next(stream)["producer"]["state"], "following")
            self.assertEqual(self.call("ingest", code=3)["state"], "busy")
            self.write(issue("new"))
            watch.return_value.__enter__.return_value.side_effect = [False, change]
            self.assertEqual(next(stream), {"state": "restart-required"})
            self.assertEqual(self.call("status")["producer"]["state"], "stopped")
            self.assertEqual(self.call("actions")["counts"]["open"], 1)


class FollowerStart(AdmissionFixture, unittest.TestCase):
    """A disposable integrated checkout with a real writer head and synthetic code."""

    def checkout(self, *sources):
        top = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, XDG_STATE_HOME=str(top / "state")))
        self.root = top / "checkout"
        self.authority = fixture(self.root)
        paths = revision.FILES + revision.LOCAL_FILES + revision.BRIEFING_FILES + revision.PAIR_FILES
        files = {name: b"# fixture\n" for name in paths if name != "factory/operational"}
        files["build/observability/revision.py"] = files["build/observability/pairs_read.py"] = b"pass\n"
        files[".itl/operational-store.toml"] = (
            'name = "operational"\nformat = 1\nlocation = "in-the-loop/operational.sqlite"\n'
            f'max_age_seconds = 60\nsources = {json.dumps(["writer", *sources])}\n').encode()
        self.tip = self.land(files)
        database.init(database.config(self.root))
        self.tool = self.enterContext(patch.object(revision, "_itl", return_value="fixture"))

    def start(self, **flags):
        # Let the real Code constructor finish, then stop before ownership or any source monitor.
        with patch.object(source, "path", side_effect=database.Error("code-checked")):
            return next(follow.ingest(self.root, follow=True, **flags))["state"]

    @contextmanager
    def edit(self, name):
        path = self.root / name
        before = path.read_bytes()
        path.write_bytes(b"# edit")
        try:
            yield
        finally:
            path.write_bytes(before)

    def check(self, expected):
        self.tool.reset_mock()
        status = query.read(self.root)
        self.tool.assert_not_called()
        tip = subprocess.check_output(["git", "rev-parse", LINE], cwd=self.root, text=True).strip()
        self.assertEqual((status["head"]["tip_line"], tip), (self.tip, self.tip))
        self.assertEqual(self.start(), "code-checked" if expected == "ready" else expected)
        self.assertEqual(status["follower_start"], expected)
        return status

    # guards: esc-8894aa3bf21c48818507da9d6644a5a7
    @cost("tool")
    def test_declared_local_drift_requires_restart_at_the_same_tip(self):
        self.checkout("local")
        self.check("ready")
        (self.root / "jobs/pipeline.py").write_bytes(b"# edit")
        self.check("restart-required")

    @cost("tool")
    def test_writer_ignores_optional_inputs_but_invocation_flags_still_select_them(self):
        self.checkout()
        for name, flag in (("jobs/pipeline.py", "local"), ("factory/briefs/queue_state.py", "briefing"),
                           ("factory/base/pairing.py", "pairs"), ("build/observability/pairs_read.py", "pairs")):
            with self.subTest(name=name), self.edit(name):
                self.check("ready")
                self.assertEqual(self.start(**{flag: True}), "restart-required")

    @cost("tool")
    def test_briefing_checks_both_jobs_and_briefs(self):
        self.checkout("briefing")
        (self.root / "other.py").write_bytes(b"# unrelated")
        self.check("ready")
        for name in ("jobs/pipeline.py", "factory/briefs/queue_state.py"):
            with self.subTest(name=name), self.edit(name):
                self.check("restart-required")

    @cost("tool")
    def test_pairs_adds_files_without_probing_a_tool_in_status(self):
        self.checkout("pairs", "unknown")
        self.assertEqual(self.check("ready")["unavailable_sources"], ["unknown"])
        self.tool.assert_called_once_with()
        with self.edit("build/observability/pairs_read.py"):
            self.check("restart-required")
        (self.root / "factory/base/pairing.py").unlink()
        self.check("restart-required")

    @cost("tool")
    def test_status_uses_the_reported_tip_despite_index_lag_and_a_later_landing(self):
        self.checkout("local")
        old = self.tip
        with patch.object(self.authority, "reconcile"):
            self.tip = self.land({"jobs/pipeline.py": b"# new"})
        head = source.pin(self.root, None)
        self.assertEqual((head["line"], head["tip_line"]), (old, self.tip))
        self.check("ready")
        self.land({"jobs/pipeline.py": b"# later"})
        with patch.object(source, "pin", return_value=head):
            self.assertEqual(query.read(self.root)["follower_start"], "restart-required")
        with patch.object(source, "pin", side_effect=source.Unavailable):
            status = query.read(self.root)
            self.assertEqual(status["state"], "unverified")
            self.assertNotIn("follower_start", status)


class Notifications(unittest.TestCase):
    def test_shm_and_siblings_never_wake_a_reader_but_overflow_and_loss_do(self):
        event = wake.EVENT.pack
        names = {1: {b"x", b"x-wal"}}
        noise = event(1, 2, 0, 5) + b"x-shm" + event(2, 2, 0, 1) + b"x"
        self.assertFalse(wake._relevant(names, noise))
        for mask in (0x4000, 0x8000, 0x800):
            self.assertTrue(wake._relevant(names, noise + event(-1, mask, 0, 0)))
        self.assertTrue(wake._relevant(names, noise + event(1, 2, 0, 5) + b"x-wal"))

    def test_real_notifications_before_waiting(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "x"
            with wake.watch(path) as wait:
                (path.parent / "x-shm").touch()
                self.assertFalse(wait(0.01))
                (path.parent / "x-wal").touch()
                self.assertTrue(wait(0.1))


if __name__ == "__main__":
    unittest.main()
