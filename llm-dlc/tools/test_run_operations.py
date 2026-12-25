"""Small incident controls through the normal read, report and watcher notification paths."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
from types import SimpleNamespace

from factory.briefs import brief_queue
import operation_events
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

    def test_a_watch_says_each_standing_thing_once_and_again_when_it_returns(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            file = root / brief_queue.QUEUE
            file.parent.mkdir(parents=True)
            entry = {"name": "one", "state": "domain", "done": ["setup-start", "setup-land", "notes", "domain-start"], "runs": {"domain": "one"}}
            file.write_text(json.dumps({"defaults": {}, "entries": [entry, {"name": "two", "state": "queued", "done": [], "runs": {}}]}))
            run = brief_queue.single_run.Run(root, "one")
            run.dir.mkdir(parents=True)
            run.update(session="s", legs=[{}], loop={"pid": 0, "status": 0, "ended": "2026-12-09T10:00:00Z"})
            hook = lambda job, at: {"job": job, "reason": "collection-hook", "level": "action", "hook": "h", "occurrence": at}
            rows = []
            with mock.patch("factory.briefs.queue_keeping.tend_watch", return_value=None), \
                    mock.patch.object(brief_queue.machine_budget, "collector_observations", lambda root: list(rows)):
                look = lambda: brief_queue.watch_look(root)
                ended, = look()["flags"]["unlanded"]
                self.assertEqual((ended["entry"], ended["stage"], ended["run"]), ("one", "domain-land", "one"))
                self.assertGreater(ended["minutes"], 0)
                self.assertIsNone(look(), "said once")
                self.assertNotIn("stopAsked", ended)
                run.update(stopAsked={"leg": 1})
                self.assertTrue(look()["flags"]["unlanded"][0]["stopAsked"])
                rows.append(hook("a", "t1"))
                self.assertEqual([r["job"] for r in look()["flags"]["jobActions"]], ["a"], "and the run is not named again")
                self.assertIsNone(look())
                rows.append(hook("b", "t2"))
                self.assertEqual([r["job"] for r in look()["flags"]["jobActions"]], ["b"])
                del rows[0]
                self.assertIsNone(look(), "one that cleared repeats no other")
                rows.append(hook("a", "t3"))
                self.assertEqual([r["job"] for r in look()["flags"]["jobActions"]], ["a"], "it failed anew")
                data = json.loads(file.read_bytes())
                data["entries"][0]["parked"] = {"at": "then", "by": "a test"}
                file.write_text(json.dumps({"defaults": {}, "entries": data["entries"][::-1]}))
                self.assertNotIn("unlanded", look()["flags"], "a brief that was moved back waits for its turn")

    def test_next_tells_a_run_that_was_stopped_from_one_that_ended_by_itself(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = brief_queue.single_run.Run(Path(tmp), "one")
            run.dir.mkdir(parents=True)
            run.update(legs=[{}], loop={"pid": 0, "status": 0, "ended": "2026-12-09T10:00:00Z"})
            entry = {"name": "one", "runs": {"domain": "one"}}
            says = [lambda: brief_queue.land_phase(Path(tmp), {}, entry, "domain-land", False),
                    lambda: brief_queue._start_review_step(Path(tmp), {}, entry, {}, False)]
            for look in says:
                self.assertNotIn("stopAsked", look())
            run.update(stopAsked={"leg": 1})
            for look in says:
                self.assertIn("may not be finished", look()["next"])

    def test_next_never_counts_a_run_as_landed_whose_state_cannot_be_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = brief_queue.single_run.Run(Path(tmp), "one")
            run.update(session="s", workspace="made-up")
            read, looks = Path.read_text, []

            def fails(path, *args, **more):
                looks.extend([path] if path == run.path else [])
                if path == run.path and len(looks) == bad:
                    raise OSError("Input/output error")
                return read(path, *args, **more)

            def lands(name):
                looks.clear()
                return brief_queue.land_phase(Path(tmp), data, {"name": "one", "runs": {"setup": "one", "domain": "one"}}, name, True)
            data = {}
            with mock.patch("factory.landing.landing_timing.attempt", side_effect=InterruptedError("it lands")), mock.patch.object(Path, "read_text", fails):
                for bad in range(1, 9):  # whichever look at the state fails: it lands, or it says why not
                    with self.subTest(bad=bad), self.assertRaisesRegex((InterruptedError, brief_queue.Problem), "it lands|the run's state can't be read"):
                        lands("domain-land")
                run.update(loop={"pid": os.getpid()})
                for bad in range(2, 9):
                    self.assertEqual(lands("domain-land")["underWay"], "one", bad)
            run.path.write_bytes(run.path.read_bytes()[:-9])
            for name in ("setup-land", "domain-land"):
                with self.subTest(name), self.assertRaisesRegex(brief_queue.Problem, "the run's state can't be read"):
                    lands(name)
            self.assertEqual(data, {})

    def test_next_says_what_an_ended_run_has_only_in_its_scratch_and_goes_on(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        file = root / brief_queue.QUEUE
        file.parent.mkdir(parents=True)
        entry = {"name": "one", "state": "domain", "done": ["setup-start", "setup-land", "notes", "domain-start"], "runs": {"domain": "one"}}
        asked, said = [], ["one: Its scratch holds newer work"]
        for name, value in (("conflict_refusal", None), ("commit_log", None), ("log", None), ("run_state", "stopped"), ("taken_up", None)):
            self.enterContext(mock.patch.object(brief_queue, name, return_value=value))
        self.enterContext(mock.patch.object(brief_queue.scratch_copy, "handover", side_effect=lambda run: asked.append(run.name) or said[0]))
        landed = self.enterContext(mock.patch.object(brief_queue, "step", side_effect=[{"stopped": "one", "next": "x"}, {"started": "two"}]))
        for finished in (False, "one"):
            file.write_text(json.dumps({"defaults": {}, "entries": [entry]}))
            self.assertEqual(brief_queue.next_steps(root, finished)["scratch"], said)
        self.assertEqual((asked, landed.call_count), (["one", "one"], 2))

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
    unittest.main()
