#!/usr/bin/env python3
"""Tests of the family gate (jobs/family_gate.py): a queued job that names a parked family does not start behind
the brief queue's back, a job that names no family is never held, and a gate that cannot be read holds exactly the
jobs that name one.

  python3 jobs/test_family_gate.py

The gate's own rules are tested in process. What a runner does about them is tested in a throwaway repository with
trivial jobs, as the drain's tests are.
"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ["VERIFY_MACHINE_CONFIG"] = ""        # this machine's runner settings are not a test's
os.environ.setdefault("ITL_ORIGINALS_OFF", "1")
import assembly_records  # noqa: E402
import family_gate  # noqa: E402
import test_formats  # noqa: E402
from test_formats import Repo  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

del test_formats   # its tests are its own: only the helper is used here

CASE = "verification/projects/apache/kafka/24108/" + "a" * 40 + "-" + "b" * 40


class TheGatesOwnRules(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "store" / family_gate.SHARED

    def job(self, family=None):
        return {"id": "j", "labels": {"kind": ["build"], **({family_gate.LABEL: [family]} if family else {})}}

    def test_a_job_of_a_parked_family_waits_and_one_of_the_active_family_or_of_none_does_not(self):
        self.assertIsNone(family_gate.read(self.path), "no gate: nothing is parked")
        self.assertIsNone(family_gate.held(None, self.job("kafka-affinity")))
        family_gate.write(self.path, active="bau", parked=["kafka-affinity", "bau"], epoch=7, by="the queue", at="t1")
        gate = family_gate.read(self.path)
        self.assertEqual((gate["active"], gate["parked"], gate["epoch"]), ("bau", ["kafka-affinity"], 7), "the active family is never parked")
        why = family_gate.held(gate, self.job("kafka-affinity"))
        self.assertIn("its family kafka-affinity is parked: the active family is bau (turn 7)", why)
        self.assertIsNone(family_gate.held(gate, self.job("bau")))
        self.assertIsNone(family_gate.held(gate, self.job()), "a job a person or the watcher submits names no family")
        self.assertIsNone(family_gate.held(gate, self.job("a-family-the-queue-never-named")))

    def test_a_gate_that_cannot_be_read_holds_the_jobs_that_name_a_family_and_no_other(self):
        self.path.parent.mkdir(parents=True)
        for damaged in ("{not json", json.dumps([1, 2]), json.dumps({"schema": family_gate.SCHEMA, "parked": "kafka"}),
                        json.dumps({"schema": "another/v1", "parked": []})):
            self.path.write_text(damaged)
            gate = family_gate.read(self.path)
            self.assertIn("unreadable", gate, damaged)
            self.assertIn("the family gate cannot be read", family_gate.held(gate, self.job("bau")))
            self.assertIsNone(family_gate.held(gate, self.job()), "a job with no family is never held by the gate")
        # A label that is not one name: it names a family all the same, and waits only behind a gate nobody can read.
        odd = {"id": "j", "labels": {family_gate.LABEL: ["a", "b"]}}
        self.assertIsNotNone(family_gate.held(gate, odd))
        family_gate.write(self.path, active="bau", parked=["kafka-affinity"], epoch=1)
        self.assertIsNone(family_gate.held(family_gate.read(self.path), odd))

    def test_a_workers_scope_gives_its_jobs_the_family_and_a_job_of_another_family_is_refused(self):
        scope = {"case": CASE, "generation": "0" * 64, "producer": "pr-kafka-24108-abc", "family": "kafka-affinity"}
        job = {"id": "j"}
        assembly_records.attach(job, scope)
        self.assertEqual(job["labels"][family_gate.LABEL], ["kafka-affinity"])
        self.assertEqual(assembly_records.identity(job)["family"], "kafka-affinity", "a resolution job takes it from the job that asked")
        with self.assertRaises(ValueError):
            assembly_records.attach({"labels": {family_gate.LABEL: ["bau"]}}, scope)
        earlier = {"id": "j"}
        assembly_records.attach(earlier, {k: v for k, v in scope.items() if k != "family"})
        self.assertNotIn(family_gate.LABEL, earlier["labels"], "a scope from before families names none")
        self.assertNotIn("family", assembly_records.identity(earlier))
        with self.assertRaises(ValueError):
            assembly_records.identity({"labels": {**job["labels"], family_gate.LABEL: ["../x"]}})


class ARunnerAtWork(unittest.TestCase):
    def test_a_runner_that_goes_on_sees_each_change_of_the_gate(self):
        """A runner that watches reads the gate at every admission, from the file when it changed: a family parked
        after the runner began is held, and one that became active is not held any more."""
        import pipeline
        from types import SimpleNamespace
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"VERIFY_REPO_STORE": ""}), \
                mock.patch.object(pipeline, "repo_store", lambda root=None: None):
            runner = SimpleNamespace(state=Path(tmp), gate_seen=(None, None))
            gate = lambda: pipeline.Runner.family_gate(runner)
            job = {"id": "j", "labels": {family_gate.LABEL: ["kafka-affinity"]}}
            self.assertIsNone(gate())
            path = pipeline.family_gate_file(runner.state)
            family_gate.write(path, active="bau", parked=["kafka-affinity"], epoch=3)
            self.assertIn("is parked", family_gate.held(gate(), job))
            family_gate.write(path, active="kafka-affinity", parked=["bau"], epoch=4)
            self.assertIsNone(family_gate.held(gate(), job), "the same runner, a moment later")
            path.unlink()
            self.assertIsNone(gate())


@cost("tool", "three trivial jobs through a runner in a throwaway repository, ~4 s")
class WhatARunnerDoesAboutIt(unittest.TestCase):
    def test_a_parked_familys_job_is_left_waiting_with_the_reason_and_starts_when_the_family_is_active(self):
        repo = Repo(poll_seconds=1)
        self.addCleanup(repo.close)
        parked = repo.submit2("A job of the parked family", "build", "--run", "true", "--memory", "64M", "--label", f"{family_gate.LABEL}:kafka-affinity")
        active = repo.submit2("A job of the active family", "build", "--run", "true", "--memory", "64M", "--label", f"{family_gate.LABEL}:bau")
        nobody = repo.submit2("A job a person submitted", "build", "--run", "true", "--memory", "64M")
        repo.commit("three jobs")
        gate = repo.dir / "verification/.state" / family_gate.LOCAL
        family_gate.write(gate, active="bau", parked=["kafka-affinity"], epoch=3, by="the queue", at="t")
        out = repo.pipeline("run", "--rev", "HEAD").stdout
        self.assertIn(f"{active}: passed", out)
        self.assertIn(f"{nobody}: passed", out)
        self.assertNotIn(f"{parked}: started", out)
        self.assertIn(f"{parked}: left waiting: its family kafka-affinity is parked: the active family is bau (turn 3)", out)
        view = json.loads(repo.pipeline("view", "--rev", "HEAD").stdout)
        row = next(job for job in view["jobs"] if job["id"] == parked)
        self.assertEqual(row["state"], "queued")
        self.assertIn("its family kafka-affinity is parked", row["why"], "with no runner at work the view still says why it does not start")
        self.assertEqual(view["families"]["parked"], ["kafka-affinity"])
        # A gate nobody can read holds it too; the family active again starts it.
        gate.write_text("{")
        self.assertIn("the family gate cannot be read", repo.pipeline("run", "--rev", "HEAD").stdout)
        family_gate.write(gate, active="kafka-affinity", parked=["bau"], epoch=4)
        self.assertIn(f"{parked}: passed", repo.pipeline("run", "--rev", "HEAD").stdout)


if __name__ == "__main__":
    unittest.main()
