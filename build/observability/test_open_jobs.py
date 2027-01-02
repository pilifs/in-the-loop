"""From retained evidence and transient queue observations to local, guarded answers."""

import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory import ROOT, commands, run
from factory.commands.open_jobs import REASON
from factory.operational import database, disclosure, local, local_inputs, local_views, observe, open_jobs
from build.observability.test_admissions import AdmissionFixture
from build.observability.test_observe import ONE, TWO, THREE, put, spec
from build.observability.test_source import fixture
import attempts
import claim_owner
import held_results
from records import layout
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401


class Workspace(AdmissionFixture, unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.root = base / "repo"
        self.enterContext(patch.dict(os.environ, XDG_STATE_HOME=str(base / "xdg"), VERIFY_CONFIG="",
                                     VERIFY_MACHINE_CONFIG="", VERIFY_REPO_STORE=str(base / "absent"),
                                     VERIFY_READINESS_DIR=str(base / "readiness")))
        self.enterContext(patch.object(commands.store, "ROOT", self.root))
        self.authority = fixture(self.root)
        self.state = self.root / "verification/.state"
        (self.root / ".itl").mkdir()
        shutil.copy(ROOT / ".itl/operational-store.toml", self.root / ".itl")
        self.cfg = database.config(self.root)
        # Reuse the fixture's trusted reader for the successive in-process CLI calls.
        self.enterContext(patch.object(observe, "pipeline", return_value=observe.pipeline(self.root)))
        self.scope = local.scope_of(self.root, "fixture")
        self.head = self.land({layout.job_rel(ONE): json.dumps(spec(ONE, case="one")).encode(),
                               layout.job_rel(TWO): json.dumps(spec(TWO, case="two", needs=[{"job": ONE}])).encode()})
        subprocess.run(["git", "update-ref", "HEAD", self.head], cwd=self.root, check=True)
        self.ask("init")

    def ask(self, *args, code=0):
        out = []
        self.assertEqual(run.run(["store", *args, "--json"], out=out.append), code, out)
        return json.loads(out[0])

    @cost("tool")
    def test_a_malformed_job_file_on_one_head_is_one_row_of_the_observation(self):
        def git(*args, **options):
            return subprocess.check_output(["git", "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid", *args],
                                           cwd=self.root, **options).decode().strip()

        for name, doc in (("my draft", spec("my draft")), (THREE, spec(THREE, supersedes="my job")), (THREE, spec(THREE, supersedes=5)),
                          (THREE, spec(THREE, needs=[{"job": "my job"}]))):
            with self.subTest(name=name, doc=doc):
                git("read-tree", self.head)
                blob = git("hash-object", "-w", "--stdin", input=json.dumps(doc).encode())
                git("update-index", "--add", "--cacheinfo", f"100644,{blob},{layout.job_rel(name)}")
                head = git("commit-tree", git("write-tree"), "-p", self.head, "-m", "never landed")
                git("update-ref", "HEAD", head)
                self.assertEqual(self.ask("ingest", "--local")["local"]["state"], "observed")
                rows = {row["job"]: row for row in self.ask("open")["items"]}
                self.assertEqual(len(rows), 3)
                odd, = rows.keys() - {ONE, TWO}
                self.assertRegex(odd, "^unnamed-[a-f0-9]{12}$" if name != THREE else THREE)
                self.assertEqual(rows[odd]["origin"], head)
                if doc.get("needs") and rows[odd]["needs"]:
                    self.assertEqual(rows[odd]["dependencies"][0]["outcome"], "unknown")
                self.assertEqual(self.ask("compare", "--local")["state"], "agrees")

    @cost("tool")
    def test_dated_observations_receipt_dependencies_and_cursor_invalidation(self):
        self.ask("ingest")
        self.assertEqual(self.ask("open", code=3)["state"], "local-unread")
        declaration = self.root / ".itl/operational-store.toml"
        declaration.write_text(declaration.read_text().replace('["writer"]', '["writer", "local"]'))
        self.assertEqual(self.ask("ingest")["local"]["state"], "observed")
        current = self.ask("open", "--limit", "1")
        self.assertEqual(current["open"], 2)
        self.assertTrue(current["more"])
        self.assertFalse(self.ask("open", "--after", current["after"])["more"])
        row, = self.ask("open", "--state", "waiting")["items"]
        self.assertEqual((row["job"], row["origin"], row["dependencies"][0]["target"]), (TWO, self.head, ONE))
        self.assertEqual(self.ask("compare", "--local")["state"], "agrees")
        put(self.state / "results" / ONE / "result.json", {"status": "failed", "summary": "private"})
        self.assertEqual(self.ask("compare", "--local", code=3)["state"], "inputs-changed")
        self.assertEqual(self.ask("open", TWO)["items"][0]["state"], "waiting")
        self.ask("ingest", "--local")
        self.assertEqual(self.ask("open", TWO)["items"][0]["state"], "blocked")
        self.assertEqual(self.ask("open", "--after", current["after"], code=3)["state"], "cursor-expired")
        put(self.state / "results" / ONE / "result.json", {"status": "passed"})
        self.ask("ingest", "--local")
        self.assertEqual(self.ask("open", TWO)["items"][0]["state"], "queued")
        self.assertIsNone(self.ask("result", ONE)["record"]["receipt"])
        self.assertEqual(self.ask("compare", "--local")["state"], "agrees")

    @cost("tool")
    def test_runner_loss_attempt_history_and_workspace_isolation(self):
        attempts.begin(self.state, ONE, self.head, "private-host").finished("failed")
        attempts.begin(self.state, ONE, self.head, "private-host").finished("cancelled")
        put(self.state / "claims" / ONE, dict(at="2026-01-01T00:00:00Z", pid=os.getpid(), host=socket.gethostname(),
                                             processIdentity=claim_owner.identity(os.getpid())))
        self.ask("ingest", "--local")
        running = self.ask("open", ONE)
        self.assertTrue(running["items"][0]["claim"]["alive"])
        self.assertEqual(running["attempts"][0]["status"], "cancelled")
        self.assertTrue(self.ask("open", ONE, "--limit", "1")["attempts_truncated"])
        self.assertNotIn("private-host", json.dumps(running))
        put(self.state / "claims" / ONE, dict(at="2026-01-01T00:00:00Z", pid=2**31 - 1, host=socket.gethostname()))
        self.ask("ingest", "--local")
        self.assertEqual(self.ask("open", ONE)["items"][0]["reason"], "claim-lost")
        with patch.object(local, "scope_of", return_value="fixture:" + "0"*64):
            self.assertEqual(self.ask("open", ONE, code=3)["state"], "local-unread")
        self.ask("rebuild")
        self.assertEqual(self.ask("open", code=3)["state"], "local-unread")
        self.ask("ingest", "--local")
        self.assertEqual(self.ask("open", ONE)["attempts"], running["attempts"])

    @cost("tool")
    def test_failed_refresh_keeps_the_previous_cut_and_comparison_finds_a_missing_edge(self):
        self.ask("ingest", "--local")
        before = self.ask("open")
        put(self.state / "drain.json", {"reason": "private operator text"})
        with patch.object(local_views, "replace", side_effect=database.Error("interrupted")):
            self.assertEqual(self.ask("ingest", "--local", code=3)["state"], "interrupted")
        self.assertEqual(self.ask("open")["after"], before["after"])
        self.ask("ingest", "--local")
        self.assertTrue(self.ask("open")["runner"]["drain"])
        self.assertEqual(self.ask("open", ONE)["items"][0]["reason"], "drain")
        with database.writer(self.cfg, "local", False) as db:
            self.assertNotIn("private operator text", " ".join(db.iterdump()))
            self.assertEqual(db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone(), (0, 0, 0))
            db.execute("DELETE FROM job_needs")
        self.assertEqual(self.ask("compare", "--local", code=1)["differences"], ["job_needs"])
        self.assertEqual(self.ask("open", TWO, code=3)["state"], "inconsistent-prerequisites")

    @cost("tool")
    def test_unrelated_job_survives_holds_without_the_held_dependency(self):
        attempts.begin(self.state, TWO, self.head, "private-host").save(spec=spec(TWO, case="one")).finished("passed")
        self.ask("ingest", "--local")
        case = "verification/projects/tool/one"
        (self.root / case).mkdir(parents=True)
        held_results.add(self.root, case, "private")
        response = self.ask("open")
        self.assertEqual([r["job"] for r in response["items"]], [TWO])
        self.assertNotIn(ONE, json.dumps(response))
        self.assertNotIn("open", response)
        self.assertEqual(self.ask("open", ONE, code=3), {"state": "withheld"})
        self.assertEqual(self.ask("open", TWO, code=3), {"state": "withheld"})
        self.assertEqual(self.ask("open", THREE, code=3), {"state": "withheld"})
        with patch.object(disclosure, "read", side_effect=disclosure.Unavailable):
            self.assertEqual(self.ask("open", code=3), {"state": "policy-unavailable"})

    @cost("tool")
    def test_expiry_racing_inputs_no_idle_rewrite_and_earlier_clock_comparison(self):
        from dataclasses import replace
        import datetime as dt
        at = 1798159400
        put(self.state / "results" / TWO / "result.json",
            {"status": "passed", "finishedAt": dt.datetime.fromtimestamp(at-5, dt.timezone.utc).isoformat()})
        self.ask("ingest")
        with database.writer(self.cfg, "local", False) as db, local_inputs.Tracker(self.root) as tracker:
            session = local.Session(self.root, "fixture", tracker)
            with patch.object(local.time, "time", return_value=at):
                self.assertTrue(session.refresh(db))
                writes = db.total_changes
                self.assertFalse(session.refresh(db))
                self.assertEqual(db.total_changes, writes)
                self.assertEqual(self.ask("open")["next_deadline"], at + 1795)
                self.assertEqual(session.wait_time(3600), 1795)
            self.assertEqual(local.compare(self.root)["state"], "agrees")
            with patch.object(local.time, "time", return_value=at + 1800):
                self.assertEqual(open_jobs.read(self.root)["state"], "deadline-reached")
                self.assertTrue(session.refresh(db))
                self.assertIsNone(session.deadline)
            cut = tracker.probe()
            with patch.object(tracker, "probe", side_effect=[replace(cut, stamp="a"*64), cut]):
                with self.assertRaisesRegex(database.Error, "inputs-moved"):
                    session.refresh(db)


class Prerequisites(unittest.TestCase):
    """What the text says of made-up rows, in the form the reader returns them."""

    def row(self, *outcomes, needs=None, state="blocked", reason="blocked"):
        return dict(job=TWO, state=state, reason=reason, cancelled=False, origin="a" * 40, result_head=None, closed_by=None, supersedes=None,
                    deadline=None, needs=len(outcomes) if needs is None else needs,
                    dependencies=[dict(kind="job", target=f"n{i}", outcome=outcome, by=None) for i, outcome in enumerate(outcomes, 1)])

    def said(self, row, **data):
        data = dict(state="observed", observed_at=0, age_seconds=1, restricted=False, items=[row], attempts=[], more=False, after=None, **data)
        before = json.dumps(data)
        answer = commands.store.answer(data)
        self.assertEqual((json.dumps(data), answer.data, answer.code), (before, data, run.DONE), "the data and the code stay as they were")
        return [line.strip() for line in answer.lines if line.startswith("    ")]

    def test_what_stops_a_job_is_shown_before_what_does_not(self):
        yes, no, wait, unknown = "satisfied", "failed", "waiting", "unknown"
        for outcomes, needs, lines in (
                ((yes, yes, yes, no), None, ["job n4 · failed", "job n1 · satisfied", "job n2 · satisfied", "1 more not shown"]),
                ((yes, wait, unknown, no), None, ["job n4 · failed", "job n3 · unknown", "job n2 · waiting", "1 more not shown"]),
                ((wait, no, wait, no, no, no), None, ["job n2 · failed", "job n4 · failed", "job n5 · failed", "3 more not shown"]),
                ((yes, wait, yes), None, ["job n2 · waiting", "job n1 · satisfied", "job n3 · satisfied"]),
                ((yes,), None, ["job n1 · satisfied"]), ((), None, []),
                ((yes,) * 99 + (no,), 250, ["job n100 · failed", "job n1 · satisfied", "job n2 · satisfied",
                                            "247 more not shown, and the outcome of 150 of them is not known here"])):
            with self.subTest(outcomes=outcomes[-4:], needs=needs):
                self.assertEqual(self.said(self.row(*outcomes, needs=needs)), lines)

    def test_the_restricted_view_does_not_hint_at_prerequisites(self):
        from types import SimpleNamespace
        policy = SimpleNamespace(prepare=lambda pins: None, visible=lambda *pair: True)
        texts = set()
        for reason, state in (("blocked", "blocked"), ("waiting", "waiting"), ("dependency-held", "held"), ("dependency-blocked", "blocked"),
                              ("source-permission", "waiting"), ("drain", "queued"), ("priority-hold", "held")):
            data = dict(state="observed", observed_at=0, age_seconds=1, items=[self.row(*["satisfied"] * 3, "failed", state=state, reason=reason)],
                        attempts=[], runner={}, more=False, after=None)
            open_jobs._restrict(policy, data, {"line": "b" * 40}, None)
            lines = commands.store.answer(dict(data, restricted=True)).lines
            self.assertEqual(len(lines), 3, lines)
            self.assertNotRegex(" ".join(lines), "prerequisite|readiness|n[1-4] |more|failed|satisfied")
            texts.add(lines[2].split(" · ")[1])
        self.assertEqual(texts, {"not ready to start", REASON["drain"], REASON["priority-hold"]}, "the other reasons stay")

    def test_each_reason_that_names_a_prerequisite_has_the_neutral_text(self):
        from factory.commands.open_jobs import OF_PREREQUISITES
        named = {reason for reason, text in REASON.items() if "prerequisite" in text or "readiness" in text}
        self.assertEqual(OF_PREREQUISITES, named)


class Vocabulary(unittest.TestCase):
    def test_every_decision_has_a_safe_explanation(self):
        self.assertEqual(set(REASON), observe.REASONS)
        self.assertEqual(set(local_views.OPEN), set(local_views.STATES) - {"superseded"})


if __name__ == "__main__":
    unittest.main()
