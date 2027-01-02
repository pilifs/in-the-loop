"""Separate brief and run history from an isolated writer, including interruptions and old command shapes."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory.base.refs import key
from factory.operational import activity_events as events, database, project, source
from build.observability.test_admissions import AdmissionFixture
from build.observability.test_source import fixture
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401

RUN, ENTRY = "fixture-domain", "fixture-entry"
MEMBER = "older-generation"
REPO = "fixture"


class Activity(AdmissionFixture, unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.authority = fixture(self.root)
        self.ledger = self.enterContext(self.authority.ledger())
        self.db = self.enterContext(database.scratch())
        database.enable_briefing(self.db)
        self.base = self.head()
        self.assertEqual(self.base["journal"], subprocess.check_output(
            ["git", "rev-parse", "refs/itl/writer/v1/journal"], cwd=self.root, text=True).strip())

    def head(self):
        return source.pin(self.root, None)

    def read(self, target=None):
        events.catch_up(self.db, self.root, REPO, target or self.head())
        return events.position(self.db, REPO)

    def issue(self, kind, **payload):
        aggregate = events.PREFIX[kind] + (ENTRY if kind == events.BRIEF else RUN)
        if kind != events.BRIEF:
            payload["run"] = RUN
        command = key([kind, aggregate, payload])
        self.ledger.issue(REPO, command, kind, aggregate, payload, [], select=kind != events.FINISH)
        return command

    def leg(self, **more):
        return self.issue(events.CONTINUE, entry=ENTRY, brief={"digest": key(ENTRY)}, leg="private-leg",
                          parent=self.base["line"], phase="domain", memberGeneration=MEMBER,
                          session="private-session", **more)

    def fact(self, kind, command, **fields):
        aggregate = events.PREFIX[events.REQUEST[kind]] + RUN
        return self.ledger.fact(REPO, kind, aggregate, command, dict(fields, run=RUN))["id"]

    def snapshot(self, db):
        return {table: dict(db.execute(f"SELECT key,doc FROM {table}")) for table in database.EVENT_TABLES}

    @cost("tool")
    def test_exact_links_across_restart_and_no_free_text_or_live_state(self):
        self.issue(events.BRIEF, generation=MEMBER, digest=key(ENTRY), copy="private-copy")
        self.issue(events.SELECT, parent=self.base["line"], memberGeneration=MEMBER)
        first = self.leg()
        linked = dict(reservation=first, leg="private-leg", parent=self.base["line"])
        launch = self.fact(events.LAUNCH, first, **linked)
        pin = self.head()
        self.fact(events.UNKNOWN, first, reservation=first, reason="private-note")
        started = self.fact(events.START, first, **linked, pid=31337)
        ended = self.fact(events.END, first, memberGeneration=MEMBER, leg="private-leg", outcome="clean")
        self.issue(events.CANCEL, leg=first)
        handover = dict(leg=first, stage="domain", memberGeneration=MEMBER)
        finish = self.issue(events.FINISH, **handover)
        self.fact(events.FINISHED, finish, **handover, steps=["private-step"])
        self.leg(dependency=ended)
        self.assertEqual(self.read(pin)["id"], launch)
        self.assertEqual(self.db.execute("SELECT count(*) FROM run_events").fetchone()[0], 3)
        at = self.read()
        rows = self.snapshot(self.db)
        self.assertEqual((len(rows["brief_events"]), len(rows["run_events"])), (1, 10))
        body = json.loads(rows["run_events"][REPO + ":" + ended])
        self.assertEqual((body["request"], body["previous"]), (key([REPO, events.CONTINUE, first]), started))
        self.assertEqual((body["brief"], body["run"], body["member"]), (key(ENTRY), key(RUN), key(MEMBER)))
        self.assertEqual(json.loads(rows["run_events"][REPO + ":" + at["id"]])["previous"], ended)
        for text in (RUN, ENTRY, MEMBER, "private-", '"pid"'):
            self.assertNotIn(text, str(rows))
        writes = self.db.total_changes
        self.assertEqual(self.read(at), at)
        self.assertEqual(self.db.total_changes, writes)
        self.assertIsNone(project.get(self.db, "positions", REPO))
        with database.scratch() as replay:
            database.enable_briefing(replay)
            events.catch_up(replay, self.root, REPO, at)
            self.assertEqual(self.snapshot(replay), rows)

    @cost("tool")
    def test_historical_line_and_old_finish_with_no_leg_survive_filtered_tail_and_skipped_sequence(self):
        self.issue(events.BRIEF, digest=key(ENTRY), memberGeneration=1)
        line = self.land({"notes": b"unrelated"})
        old = self.issue(events.FINISH, stage="setup", memberGeneration=1)
        done = self.fact(events.FINISHED, old, stage="setup", memberGeneration=1)
        self.land({"notes": b"again"})
        ignored = self.ledger.fact(REPO, "Other", "other", "x", {})
        self.ledger.db.execute("UPDATE events SET seq=20 WHERE id=?", (ignored["id"],))
        at = self.read()
        self.assertEqual((at["seq"], at["id"]), (20, ignored["id"]))
        rows = self.snapshot(self.db)
        self.assertEqual(json.loads(next(iter(rows["brief_events"].values())))["line"], self.base["line"])
        finish = json.loads(rows["run_events"][REPO + ":" + done])
        self.assertEqual(finish["line"], line)
        self.assertIsNone(finish["leg"])
        self.assertEqual(finish["request"], key([REPO, events.FINISH, old]))
        with self.assertRaisesRegex(source.Gap, "activity-regressed"):
            self.read(self.base)

    @cost("tool")
    def test_unmatched_receipt_and_changed_bytes_preserve_the_previous_cut(self):
        command = self.leg()
        previous = self.read()
        self.fact(events.START, command, reservation=command, parent=self.base["line"], leg="private-leg")
        with self.assertRaisesRegex(source.Gap, "missing-activity-link"):
            self.read()  # no launch reservation
        self.assertEqual(events.position(self.db, REPO), previous)
        self.ledger.db.execute("UPDATE events SET payload=payload || ' ' WHERE id=?", (previous["id"],))
        with self.assertRaisesRegex(source.Gap, "changed-anchor"):
            self.read()
        with self.assertRaisesRegex(source.Gap, "changed-anchor"):
            self.read(previous)
        self.assertEqual(events.position(self.db, REPO), previous)

    @cost("tool")
    def test_interruption_and_stale_predecessor_never_publish_half_a_transition(self):
        previous = self.read()
        self.leg()
        check = Mock(side_effect=database.Error("restart-required"))
        with self.assertRaisesRegex(database.Error, "restart-required"):
            events.catch_up(self.db, self.root, REPO, self.head(), check=check)
        check.assert_called_once_with()
        self.assertEqual(events.position(self.db, REPO), previous)
        self.db.execute("CREATE TEMP TRIGGER fail BEFORE INSERT ON activity_positions BEGIN SELECT RAISE(ABORT,'cut'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.read()
        self.db.execute("DROP TRIGGER fail")
        self.assertEqual(events.position(self.db, REPO), previous)
        self.assertFalse(self.snapshot(self.db)["run_events"])
        with patch.object(database, "instance", side_effect=["one", "two"]), self.assertRaisesRegex(database.Error, "activity-moved"):
            self.read()
        self.assertFalse(self.snapshot(self.db)["run_events"])
        self.assertEqual(self.read()["seq"], self.head()["seq"])


if __name__ == "__main__":
    unittest.main()
