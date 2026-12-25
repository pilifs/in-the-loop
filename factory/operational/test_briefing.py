"""End-to-end preview and comparison. Only isolated queues, jobs, runs and ledger rows."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory import ROOT, commands, run
from factory.base.refs import key
from factory.briefs import queue_state
from factory.commands import now
from factory.operational import activity_events, briefing, database, disclosure, observe
from factory.operational.test_activity import queue, write
from factory.operational.test_admissions import AdmissionFixture
from factory.operational.test_observe import ONE, spec
from factory.operational.test_source import fixture
from records import layout
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


def checks(at, *, root=None):
    return dict(at=at, landed={"last": None, "maintenance": {"state": None}}, held=[], gaps=None, told=[],
                unsaved=[], beside=None, beside_jobs=None, dark_lines=["checked live"])


class Briefing(AdmissionFixture, unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.root = base / "repo"
        self.enterContext(patch.dict(os.environ, XDG_STATE_HOME=str(base / "state"), VERIFY_CONFIG="",
                                     VERIFY_MACHINE_CONFIG="", VERIFY_REPO_STORE=str(base / "absent"),
                                     VERIFY_READINESS_DIR=str(base / "readiness")))
        self.authority = fixture(self.root)
        self.enterContext(patch.object(commands.store, "ROOT", self.root))
        self.enterContext(patch.object(queue_state, "watcher_root", return_value=self.root))
        self.enterContext(patch.object(observe, "pipeline", return_value=observe.pipeline(self.root)))
        self.live = self.enterContext(patch.object(now, "live", side_effect=checks))
        (self.root / ".itl").mkdir()
        shutil.copy(ROOT / ".itl/operational-store.toml", self.root / ".itl")
        self.cfg = database.config(self.root)
        head = self.land({layout.job_rel(ONE): json.dumps(spec(ONE)).encode()})
        subprocess.run(["git", "update-ref", "HEAD", head], cwd=self.root, check=True)
        self.queue = queue(self.root)
        write(self.queue.parent / "single-private-run/watch.json",
              dict(session="private-session", workspace="private-alias", loop=dict(ended="2026-01-01T00:00:00Z")))
        with self.authority.ledger() as ledger:
            doc = dict(generation="older-generation", digest=key("private-ticket"))
            aggregate = "brief/private-ticket"
            command = key([activity_events.BRIEF, aggregate, doc])
            ledger.issue("fixture", command, activity_events.BRIEF, aggregate, doc, [])
        self.ask("init")

    def ask(self, *words, code=0):
        out = []
        actual = run.run(["store", *words, "--json"], out=out.append)
        self.assertEqual(actual, code, out)
        return json.loads(out[0])

    @cost("tool")
    def test_shared_live_checks_typed_rows_and_full_comparison(self):
        self.assertEqual(self.ask("now", code=3)["state"], "briefing-unread")
        data = self.ask("ingest", "--briefing")["briefing"]
        self.assertEqual([data[k] for k in ("state", "briefs", "runs", "job_origins", "brief_events")],
                         ["observed", 2, 1, 1, 1])
        with database.reader(self.cfg) as db:
            saved = " ".join(db.iterdump())
            for text in ("private-session", "private-alias", "private-ticket", "private-run", "private-source"):
                self.assertNotIn(text, saved)
        self.assertEqual(self.ask("compare", "--briefing")["state"], "agrees")
        self.live.assert_called_once()
        answer = self.ask("now")
        self.assertEqual(answer["runs"][0]["session"], "private-session")
        self.assertEqual(answer["jobs"][0]["id"], ONE)
        self.assertNotIn("reason_code", answer["jobs"][0])
        self.assertIn("darkRun", answer)
        self.assertEqual(self.live.call_count, 2)

    @cost("tool")
    def test_replay_covers_history_and_rebuild_forgets_observations(self):
        self.ask("ingest", "--briefing")
        self.assertEqual(self.ask("compare")["state"], "agrees")
        with database.writer(self.cfg, "local", False) as db:
            db.execute("DELETE FROM brief_events")
        self.assertEqual(self.ask("compare", code=1)["differences"], ["brief_events"])
        self.ask("rebuild")
        status = self.ask("status")["briefing"]
        self.assertEqual((status["brief_events"], status["briefs"], status["state"]), (1, 0, "briefing-unread"))
        self.assertEqual(self.ask("now", code=3)["state"], "briefing-unread")
        self.assertEqual(self.ask("compare")["state"], "agrees")

    @cost("tool")
    def test_unrelated_tail_is_checked_and_never_advanced_by_a_read(self):
        position = self.ask("ingest", "--briefing")["position"]
        with self.authority.ledger() as ledger:
            ledger.fact("fixture", "Unrelated", "misc/test", "first", {})
        self.land()  # SubmissionSatisfied names the same line and cannot change job ownership.
        self.assertIn("jobs", self.ask("now"))
        self.assertEqual(self.ask("status")["briefing"]["through"], position["seq"])
        with self.authority.ledger() as ledger:
            ledger.fact("fixture", "JobActionObserved", "job/a", "second", {})
        self.assertEqual(self.ask("now", code=3)["state"], "writer-behind")

    @cost("tool")
    def test_hold_or_changed_inputs_never_release_the_saved_answer(self):
        self.ask("ingest", "--briefing")
        before = disclosure.read(self.root)
        after = disclosure.read(self.root)
        after.stamp = ("changed", None)
        with patch.object(disclosure, "read", side_effect=[before, after]):
            self.assertEqual(self.ask("now", code=3), {"state": "policy-changed"})
        after.restricted = True
        with patch.object(disclosure, "read", return_value=after):
            self.assertEqual(self.ask("now", code=3), {"state": "withheld"})
        with patch.object(briefing.time, "time", return_value=3000000000):
            self.assertEqual(self.ask("now", code=3), {"state": "stale"})
        queue(self.root, "moved")
        self.assertEqual(self.ask("now", code=3), {"state": "inputs-changed"})
        self.queue.unlink()
        self.assertEqual(self.ask("ingest", "--briefing", code=3), {"state": "activity-unavailable"})
        self.assertEqual(self.ask("status")["briefing"]["briefs"], 2)

    @cost("tool")
    def test_tampering_or_interrupted_publication_keeps_the_old_cut(self):
        self.ask("ingest", "--briefing")
        with patch.object(briefing, "publish", side_effect=database.Error("stopped")):
            self.assertEqual(self.ask("ingest", "--briefing", code=3)["state"], "stopped")
        self.assertEqual(self.ask("compare", "--briefing")["state"], "agrees")
        with database.writer(self.cfg, "local", False) as db:
            db.execute("DELETE FROM job_origins")
        self.assertEqual(self.ask("now", code=3)["state"], "bad-briefing")


class Formatter(unittest.TestCase):
    def test_quiet_follower_renews_only_the_verification_time(self):
        scope = "fixture:" + "a"*64
        with database.scratch() as db:
            database.enable_briefing(db)
            previous = dict(observed=100, instance=database.instance(db))
            docs = {table: {} for table in database.BRIEFING_TABLES if table != "briefing_cuts"}
            briefing.publish(db, scope, docs, json.dumps(previous), "a"*64)
            writes = db.total_changes
            briefing.rechecked(db, scope, previous, "a"*64, 129, 60)
            self.assertEqual(db.total_changes, writes)
            briefing.rechecked(db, scope, previous, "a"*64, 130, 60)
            row = briefing._cut(db, scope)
            self.assertEqual((row["observed"], row["verified"]), (100, 130))
            with self.assertRaisesRegex(database.Error, "inputs-changed"):
                briefing.rechecked(db, scope, previous, "b"*64, 160, 60)

    def test_a_foreign_checkout_cannot_borrow_the_callers_live_checks(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaisesRegex(ValueError, "scope"):
            now.live(datetime.now(timezone.utc), root=Path(d))

    def test_a_malformed_job_has_the_same_alias_in_both_readings(self):
        from factory.operational import local_views
        from types import SimpleNamespace
        scope = "fixture:" + "a"*64
        work = dict(snapshot={"views": {"queue": "available"}}, runner={"atWork": False},
                    jobs=[dict(id="my draft", state="invalid", reason_code="invalid", why="not JSON")])
        docs, _, _ = local_views.project_view(scope, SimpleNamespace(heads=()), work)
        briefing._check_jobs(scope, docs["jobs_by_state"], work)
        self.assertNotIn("my draft", json.dumps(docs))
        work["jobs"][0]["why"] = "changed"
        with self.assertRaisesRegex(database.Error, "jobs-changed"):
            briefing._check_jobs(scope, docs["jobs_by_state"], work)

    def test_warning_priority_truncation_and_json_are_separate_comparisons(self):
        at = datetime(2026, 12, 25, tzinfo=timezone.utc)
        live = dict(checks(at), unsaved=["late", "offsite"], dark_lines=["needs a person: look", "coverage"])
        queue_data = dict(queue=[], deadLetter=[], needsAPerson=[dict(run="one", reason="duplicate")])
        runs = [dict(name="one", needs="own reason", running=False)]
        jobs = dict(jobs=[], runner=dict(atWork=False))
        for n in range(20):
            runs.append(dict(name=f"run{n}", running=True, workspace="here", started="2026-12-24T23:59:00Z"))
        result = now.assemble(queue_data, jobs, runs, live)
        self.assertEqual(result.lines[:4], ["needs a person: one: own reason", "needs a person: late",
                                            "needs a person: offsite", "needs a person: look"])
        self.assertEqual(result.data["backup"], "late\noffsite")
        self.assertIn("duplicate", run.render(result, as_json=True))
        self.assertIn("24 Dec 23:59Z", run.render(result))
        self.assertIn("more lines with --full", run.render(result))
        self.assertNotIn("more lines with --full", run.render(result, full=True))
        other = run.Answer([*result.lines[:-1], "changed"], result.data)
        self.assertEqual(briefing._differences(other, result), ["full"])
        self.assertEqual(briefing._differences(run.Answer(result.lines, {}), result), ["json"])
        other.lines[:2] = reversed(other.lines[:2])
        self.assertIn("warnings", briefing._differences(other, result))


if __name__ == "__main__":
    unittest.main()
