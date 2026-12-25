"""Aggregate reader fixtures. All watcher and queue state lives in a temporary directory."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory.base.refs import key
from factory.briefs import brief_queue, queue_state, single_run
from factory.operational import activity, database

SCOPE = "fixture:" + "a" * 64


def write(path, doc):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc) + "\n")
    return path


def queue(root, name="private-ticket"):
    return write(root / brief_queue.QUEUE, {"entries": [
        dict(name=name, state="domain", source="private-source", settings={"setup": "none"},
             runs={"domain": "private-run"}, done=["domain-start"]),
        dict(name="later", state="queued", source="private-text", runs={}, done=[])]})


class Activity(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.root, self.watcher = self.base / "side", self.base / "watcher"
        self.root.mkdir()
        self.watcher.mkdir()
        self.enterContext(patch.object(queue_state, "watcher_root", return_value=self.watcher))
        self.alive = self.enterContext(patch("run_common.alive", return_value=True))
        self.queue = queue(self.watcher)
        self.workspace = self.base / "private-workspace"
        self.workspace.mkdir()
        self.run = self.queue.parent / "single-private-run"
        self.watch = write(self.run / "watch.json", dict(session="private-session", workspace="private-alias",
                            loop=dict(pid=101, started="2026-12-25T00:00:00Z")))
        self.stopped = write(self.queue.parent / "single-needs" / "watch.json", dict(
            folder=str(self.workspace), loop=dict(ended="2026-12-25T00:01:00Z",
                                                  needs=dict(say="private-question", reason="private-reason"))))
        self.costs = write(self.run / "turns.jsonl", dict(schema=single_run.session_costs.SCHEMA, turnUsd=1.2))

    def test_projected_rows_supply_the_same_answer_without_retaining_free_text(self):
        original = {p: p.stat().st_mtime_ns for p in self.base.rglob("*")}
        briefs, runs = activity.read(self.root)
        self.assertEqual(briefs, brief_queue.describe(self.watcher))
        self.assertEqual(runs, single_run.known_runs(self.watcher))
        rows = activity.project(SCOPE, self.root, briefs, runs)
        self.assertNotIn("private-", json.dumps(rows))
        self.assertNotIn(str(self.base), json.dumps(rows))
        brief = json.loads(rows["briefs"][SCOPE + ":" + key("private-ticket")])
        self.assertEqual(brief["phases"]["domain"], dict(run=key("private-run"), state="running"))
        self.assertEqual(brief["costs"]["domain"], dict(usd=1.2, turns=1))
        self.assertTrue(json.loads(rows["runs"][SCOPE + ":" + key("private-run")])["running"])
        # New text stays live. The shape, including order inside the costs, is unchanged.
        briefs["queue"][0].update(source="changed", agent="changed", problem="changed")
        runs[0]["needs"] = "different"
        runs[-1]["session"] = "different"
        before = json.dumps([briefs, runs])
        answer = activity.overlay(SCOPE, self.root, briefs, runs, rows)
        self.assertEqual(json.dumps(answer), before)
        self.assertEqual(json.dumps([briefs, runs]), before)
        self.assertEqual({p: p.stat().st_mtime_ns for p in self.base.rglob("*")}, original)

    def test_local_queue_takes_precedence_but_runs_remain_at_the_watcher(self):
        before = activity.stamp(self.root)
        original = activity.read(self.root)
        rows = activity.project(SCOPE, self.root, *original)
        local = queue(self.root, "local")
        self.assertNotEqual(before, activity.stamp(self.root))
        briefs, runs = activity.read(self.root)
        self.assertEqual(briefs, brief_queue.describe(self.root))
        self.assertEqual(runs, original[1])
        self.assertEqual(briefs["queue"][0]["runs"]["domain"], "private-run (none)")
        self.assertIn(local, activity.paths(self.root))
        self.assertIn(self.watch, activity.paths(self.root))
        with self.assertRaisesRegex(database.Error, "^activity-changed$"):
            activity.overlay(SCOPE, self.root, *original, rows)
        self.assertEqual(activity.overlay(SCOPE, self.root, briefs, runs,
                                          activity.project(SCOPE, self.root, briefs, runs)), (briefs, runs))

    def test_run_death_folder_disappearance_and_record_replacements_invalidate(self):
        watch = activity.paths(self.root)
        self.assertTrue({self.watch, self.costs, self.queue, self.stopped, self.queue.parent} <= set(watch))
        self.assertTrue(all(p.parent.is_dir() for p in watch))
        old = activity.stamp(self.root)
        (self.run / "unrelated").touch()
        self.assertEqual(old, activity.stamp(self.root))
        self.alive.return_value = False
        stopped = activity.stamp(self.root)
        self.assertNotEqual(old, stopped)
        self.workspace.rmdir()
        absent = activity.stamp(self.root)
        self.assertNotEqual(absent, stopped)
        other = self.run / "replace"
        other.write_bytes(self.costs.read_bytes())
        other.replace(self.costs)
        self.assertNotEqual(absent, activity.stamp(self.root))
        self.assertFalse(activity.read(self.root)[0]["needsAPerson"])

    def test_stale_or_untrusted_projection_cannot_override_live_data(self):
        briefs, runs = activity.read(self.root)
        briefs["deadLetter"] = [dict(name="private-aside", state="domain", nextStep="private-advice",
                                      runs={"domain": "private-other"})]
        rows = activity.project(SCOPE, self.root, briefs, runs)
        self.assertNotIn("private-", json.dumps(rows))
        self.assertEqual(json.dumps(activity.overlay(SCOPE, self.root, briefs, runs, rows)), json.dumps([briefs, runs]))
        changed = copy.deepcopy(rows)
        changed["runs"][SCOPE + ":" + key("private-run")] = '{"private":"changed"}'
        for wrong in (changed, dict(rows, runs={}), {}):
            with self.assertRaisesRegex(database.Error, "^activity-changed$"):
                activity.overlay(SCOPE, self.root, briefs, runs, wrong)
        briefs["queue"].reverse()
        with self.assertRaisesRegex(database.Error, "^activity-changed$"):
            activity.overlay(SCOPE, self.root, briefs, runs, rows)
        briefs["queue"][0]["state"] = "private unexpected text"
        with self.assertRaisesRegex(database.Error, "^activity-changed$"):
            activity.project(SCOPE, self.root, briefs, runs)

    def test_redirected_or_special_inputs_are_refused_before_reading(self):
        self.watch.unlink()
        self.watch.symlink_to(self.stopped)
        with patch.object(single_run, "known_runs") as aggregate:
            with self.assertRaisesRegex(database.Error, "^activity-unavailable$"):
                activity.stamp(self.root)
            self.watch.unlink()
            os.mkfifo(self.watch)
            with self.assertRaisesRegex(database.Error, "^activity-unavailable$"):
                activity.read(self.root)
            aggregate.assert_not_called()

    def test_missing_or_disappearing_queue_cannot_become_an_empty_observation(self):
        saved = brief_queue.describe

        def disappear(root):
            self.queue.unlink()
            return saved(root)

        with patch.object(brief_queue, "describe", side_effect=disappear):
            with self.assertRaisesRegex(database.Error, "^activity-unavailable$"):
                activity.read(self.root)
        self.assertIn(self.queue, activity.paths(self.root))
        for fn in (activity.read, activity.stamp):
            with self.assertRaisesRegex(database.Error, "^activity-unavailable$"):
                fn(self.root)
        write(self.queue, {"entries": []})
        self.assertEqual(activity.read(self.root)[0]["queue"], [])


if __name__ == "__main__":
    unittest.main()
