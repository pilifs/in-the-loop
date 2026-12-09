"""Small incident controls through the normal read, report and watcher notification paths."""
from contextlib import contextmanager
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
from types import SimpleNamespace

import brief_queue
import operation_events
import proof_line
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "jobs"))
import job_attention
import pipeline


class Operations(unittest.TestCase):
    def test_public_report_retains_a_passed_hook_an_informational_note_and_an_unreadable_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job = "20261209-000000-sample"
            case = root / pipeline.layout.result_rel(job)
            case.mkdir(parents=True)
            raw = {"id": job, "status": "passed", "summary": "completed", "title": "small case",
                   "attention": ["step was held back by its 4-CPU quota"], "sourceCommit": "abc", "finishedAt": "t1",
                   "job": {"spec": {}}, "steps": [], "outputs": []}
            receipt = case / "result.json"
            receipt.write_text(json.dumps(raw))
            state = {"at": "t2", "collected": [job], "hooks": [{"command": "fixture hook", "exitCode": 1}]}
            (root / "last-collect.json").write_text(json.dumps(state))
            args = SimpleNamespace(ids=[job], since=None, status=None, capability=None, format="json", tail=1)
            with mock.patch.object(pipeline, "ROOT", root), mock.patch.object(pipeline, "load_config", return_value={"runner": {"state_dir": root}}):
                def report():
                    with redirect_stdout(io.StringIO()) as out:
                        self.assertEqual(pipeline.cmd_report(args), 0)
                    return json.loads(out.getvalue())["results"][0]["operationalReasons"]
                self.assertEqual([(r["level"], r["reason"]) for r in report()], [("info", "resource-estimate"), ("action", "collection-hook")])
                receipt.write_text("{bad")
                self.assertEqual(report()[0]["reason"], "observation-unavailable")

    def test_unreadable_queue_head_keeps_its_last_observation_and_watcher_authority(self):
        from test_wave_operations import Wave
        wave = Wave(self)
        wave.case(0)
        wave.poll()
        wave.tick()
        with mock.patch.object(wave.budget, "jobs", side_effect=ValueError("fixture head unavailable")):
            report = wave.poll()
        observation, = report["jobObservations"]["c0-generate"]
        self.assertEqual((observation["reason"], observation["level"], observation["source"], observation["observedAt"]),
                         ("observation-unavailable", "action", "queue-head", "t2"))
        self.assertEqual(wave.lands, [])

    def test_action_edges_survive_reopen_and_leave_ordinary_waits_quiet(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            file = root / "queue.json"
            file.write_text(json.dumps({"assembly": {"autoLand": 1}, "entries": [{"name": "fork", "waiting": {"run": "fork"}}]}))
            def read(root):
                return json.loads(file.read_bytes())
            @contextmanager
            def locked(root):
                data = read(root)
                yield data
                file.write_text(json.dumps(data))
            mine = [{"id": "active", "state": "running", "claim": {"at": "t1"}}]
            def poll(*args, **kw):
                job_attention.annotate(mine)
                jobs = proof_line.jobs_of(mine, None)
                return {"waiting": {"fork": "active"}, "jobObservations": {"fork": jobs["observations"]}}
            with mock.patch.object(brief_queue, "read", read), mock.patch.object(brief_queue, "locked", locked), \
                    mock.patch.object(brief_queue, "polls", return_value=True), mock.patch.object(brief_queue, "cmd_next", poll), \
                    mock.patch.object(brief_queue.round_handoff, "unlanded", return_value=[{"entry": "fork", "run": "fork"}]):
                look = lambda: brief_queue.watch_look(root)
                waits = [look(), look()]
                self.assertEqual(waits, [None, None])
                mine.append({"id": "sibling", "state": "blocked", "submittedAt": "t2"})
                alert = look()
                self.assertEqual([r["job"] for r in alert["flags"]["jobActions"]], ["sibling"])
                self.assertEqual([r["reason"] for r in alert["jobObservations"]["fork"]], ["job-running", "job-blocked"])
                reopened = look()
                self.assertIsNone(reopened)
                mine.pop()
                cleared = look()
                self.assertIsNone(cleared)
                mine.append({"id": "sibling", "state": "collected", "result": {"problem": "unreadable"}})
                new = look()["flags"]["jobActions"]
                self.assertEqual(new[0]["reason"], "observation-unavailable")
                self.assertIsNone(look())
                mine.append({"id": "other", "state": "invalid", "submittedAt": "t4"})
                additional = look()["flags"]["jobActions"]
                self.assertEqual([r["job"] for r in additional], ["other"])
                del mine[1]
                self.assertIsNone(look(), "clearing one job must not repeat its sibling's standing alert")
                self.observed = {"waitingPolls": len(waits), "falseWaitAlerts": sum(v is not None for v in waits),
                                 "firstBlockerAlerts": len(alert["flags"]["jobActions"]), "alertsAfterReopen": int(bool(reopened)),
                                 "resolutionAlerts": int(bool(cleared)), "newBlockerAlerts": len(new),
                                 "runningAndStuck": alert["jobObservations"]["fork"]}

    def test_passing_hook_incident_is_independent_of_later_passes_and_quota_notes(self):
        passed = {"id": "job", "state": "collected", "result": {"status": "passed", "finishedAt": "t1",
                  "attention": ["step was held back by its 4-CPU quota"]}}
        def folded(prior, when, jobs, code):
            actions = [{"command": "private arguments", "exitCode": code}] if code is not None else []
            return {"hookIncidents": job_attention.hooks(prior, jobs, actions, when)}
        failed = folded({}, "t2", ["job"], 7)
        reopened = folded(json.loads(json.dumps(failed)), "t3", ["other"], None)
        job_attention.annotate([passed], reopened)
        self.assertEqual([(r["reason"], r["level"]) for r in passed["operationalReasons"]],
                         [("resource-estimate", "info"), ("collection-hook", "action")])
        cleared = folded(reopened, "t4", ["other"], 0)
        job_attention.annotate([passed], cleared)
        self.assertEqual(passed["operationalReasons"][-1]["level"], "cleared")
        self.assertNotIn("private arguments", json.dumps(cleared))
        again = folded(cleared, "t5", ["job"], 7)
        self.assertEqual(next(iter(again["hookIncidents"].values()))["openedAt"], "t5")

    def test_observable_interventions_deduplicate_and_absent_telemetry_stays_unknown(self):
        journal = [{"time": "t1", "run": "round6", "action": "manual-watcher-handover", "id": "queue-1",
                    "occurrence": "landing"}, {"time": "t4", "name": "family", "round": "6", "action": "settled",
                                               "byOutcome": {"reported": 1}}]
        client = {"session_id": "watcher", "run": "round6", "tools": [
            {"id": "tool1", "start": "t2", "error_kind": "denied", "error": "never export this"},
            {"id": "tool2", "start": "t3", "error_kind": "blocked", "error": "classifier gave no verdict"}],
            "observations": [{"id": "turn", "at": "t3", "kind": "user-wakeup"},
                             {"id": "tool3", "at": "t1", "kind": "manual-watcher-handover", "occurrence": "landing"}]}
        first = operation_events.report(journal, [client])
        second = operation_events.report(json.loads(json.dumps(journal + journal)), [client, client])
        self.assertEqual(first, second)
        self.assertEqual(list(first["counts"].values()), [1, 1, 1, 1])
        self.assertEqual(len(first["events"][0]["sources"]), 2)
        self.assertNotIn("never export", json.dumps(first))
        self.assertEqual(operation_events.report(journal)["clientCoverage"], "unknown")


if __name__ == "__main__":
    if sys.argv[1:] == ["--observations"]:
        test = Operations("test_action_edges_survive_reopen_and_leave_ordinary_waits_quiet")
        result = unittest.TestResult()
        test.run(result)
        if not result.wasSuccessful():
            raise AssertionError(result.errors + result.failures)
        print(json.dumps(test.observed, indent=2))
    else:
        unittest.main()
