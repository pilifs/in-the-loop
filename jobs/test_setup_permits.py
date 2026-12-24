#!/usr/bin/env python3
"""Tests of the setup permits (jobs/setup_permits.py): a job of an early setup starts only while the brief queue
permits that run and generation, uses only what the other jobs leave free, and a job without the label is never held.

  python3 jobs/test_setup_permits.py

The rules are tested in process. What a runner does about them is tested in a throwaway repository with trivial jobs,
as the drain's tests are.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ["VERIFY_MACHINE_CONFIG"] = ""        # this machine's runner settings are not a test's
os.environ.setdefault("ITL_ORIGINALS_OFF", "1")
import assembly_capacity  # noqa: E402
import setup_permits  # noqa: E402
import test_formats  # noqa: E402
from test_formats import Repo  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

del test_formats   # its tests are its own: only the helper is used here


class AnEarlySetup(unittest.TestCase):
    def setUp(self):
        import pipeline
        self.p = pipeline
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(pipeline, "ROOT", self.root))
        self.path = self.root / "store" / setup_permits.SHARED
        self.owner = {"run": "later-setup", "generation": "a" * 32}
        self.permits = setup_permits.write(self.path, early=[self.owner], by="the queue", at="t1")

    def job(self, ident):
        job = {"id": ident, "schema": self.p.JOB_SCHEMA_V2}
        setup_permits.attach(job, self.owner)
        return job

    def test_only_a_current_permit_can_run_or_promote_an_early_job(self):
        job, other = self.job("work"), {"id": "ordinary", "labels": {"kind": ["build"]}}
        self.assertEqual(setup_permits.lane(setup_permits.read(self.path), job), "early")
        self.assertIsNone(setup_permits.held(self.permits, job))
        for permits in (None, {"unreadable": "bad"}, dict(self.permits, early=[]),
                        dict(self.permits, early=[dict(self.owner, run="other")])):
            self.assertIsNotNone(setup_permits.held(permits, job))
            self.assertIsNone(setup_permits.held(permits, other), "a job without the label is never held here")
        promoted = setup_permits.write(self.path, foreground=[self.owner])
        self.assertEqual(setup_permits.lane(promoted, job), "normal")
        self.assertIsNotNone(setup_permits.held(dict(promoted, early=[self.owner]), job), "it cannot be both")
        job["labels"]["early-setup"] = ["b" * 32]
        self.assertIsNotNone(setup_permits.held(promoted, job))
        job["labels"]["early-setup"] = ["not-a-generation"]
        self.assertIsNotNone(setup_permits.held(promoted, job))

    def test_a_file_that_cannot_be_read_permits_nothing(self):
        self.path.unlink()
        self.assertIsNone(setup_permits.read(self.path))
        for damaged in ("{not json", json.dumps([1, 2]), json.dumps({"schema": setup_permits.SCHEMA, "early": []}),
                        json.dumps({"schema": "another/v1", "early": [], "foreground": []})):
            self.path.write_text(damaged)
            permits = setup_permits.read(self.path)
            self.assertIn("unreadable", permits, damaged)
            self.assertIsNotNone(setup_permits.held(permits, self.job("work")))
        with self.assertRaisesRegex(ValueError, "invalid early setup permit"):
            setup_permits.write(self.path, early=[dict(self.owner, family="later")])

    def test_a_run_started_before_the_families_went_still_names_its_setup(self):
        with mock.patch.dict(os.environ, ITL_EARLY_SETUP=json.dumps({**self.owner, "family": "later"})):
            self.assertEqual(setup_permits.current(), self.owner)
        # A job it submitted keeps the registered identity, which included the family.
        job = dict(self.job("work"), title="t")
        old = {**job, "labels": {**job["labels"], "proof-family": ["later"]}}
        self.assertEqual(setup_permits.owner(old), self.owner)
        self.assertNotEqual(self.p.batch.work_identity(old), self.p.batch.work_identity(job))
        for family in (["later", "other"], [], "later", ["bad name"], [None], True):
            with self.subTest(family=family):
                old["labels"]["proof-family"] = family
                self.assertIsNone(setup_permits.owner(old))
                self.assertEqual(setup_permits.lane(self.permits, old), "held")
                with self.assertRaises(self.p.batch.Problem):
                    self.p.batch.work_identity(old)

    def test_a_test_started_by_a_setup_agent_has_no_permit(self):
        """The runner hands the variable on empty: four suites failed in the setup of boot-v01-v10 on its permit."""
        with mock.patch.dict(os.environ, ITL_EARLY_SETUP=""):
            self.assertIsNone(setup_permits.current())

    def test_pin_tasks_overrides_and_replay_retain_generation(self):
        import setup
        req = dict(batch="early", created="2026-12-01T12:00:00Z", cases=[], sources=[])
        plain = setup.pin_manifest(req, "request.json")
        with mock.patch.dict(os.environ, ITL_EARLY_SETUP=json.dumps(self.owner)):
            pin = setup.pin_manifest(req, "request.json")
            tasks = setup.tasks_manifest(req, "request.json", [])
            self.assertEqual(setup_permits.owner(tasks["template"]), self.owner)
            with self.assertRaises(ValueError):
                setup_permits.bind_manifest({**pin, "rows": [{"override": {"labels": {"proof-producer": ["other"]}}}]})
            override = setup_permits.bind_manifest({**pin, "rows": [{"override": {"labels": {"setup": ["test"]}}}]})
            self.assertEqual(setup_permits.owner(override["rows"][0]["override"]), self.owner)
            declared = dict(turn={"leg": 1, "cycle": 2}, run="single-later-setup")
            same = setup_permits.bind_manifest(dict(pin, submitted=declared))
            self.assertEqual(same["submitted"]["turn"], declared["turn"])
            old = setup_permits.bind_manifest(dict(pin, submitted=dict(declared, run="another-run")))
            self.assertNotIn("turn", old["submitted"])
        plain_job, = self.p.batch.expand(plain, self.p)
        job, = self.p.batch.expand(pin, self.p)
        self.assertEqual(job["submitted"]["phase"], "setup")
        self.assertEqual(setup_permits.owner(job), self.owner)
        self.assertEqual(job["format"], 9)
        self.assertNotEqual(plain_job["id"], job["id"])
        self.assertEqual(self.p.batch.expand(pin, self.p), [job])

    def resolutions(self, consumers, permits=None):
        """The resolution jobs that `resolve` writes for one operation that CONSUMERS ask for."""
        op = {"task": {"name": "offline"}}
        key = self.p.readiness.key(op)
        request = dict(key=key, unanswered=True, state="waiting", resolvers=[], wantedBy=[c["id"] for c in consumers])
        view = dict(readiness=[request], jobs=consumers, setupPermits=permits or self.permits, snapshot={"queueHeads": []})
        writes = []
        with mock.patch.object(self.p, "view_of", return_value=view), \
                mock.patch.object(self.p, "load_config", return_value={"runner": {"state_dir": self.root}}), \
                mock.patch.object(self.p, "request_operation", return_value=op), \
                mock.patch.object(self.p, "sources_not_allowed", return_value=[]), \
                mock.patch.object(self.p, "submitted_by", return_value={"at": "2026-12-15T01:00:00Z"}), \
                mock.patch.object(self.p, "job_moment"), mock.patch("builtins.print"), \
                mock.patch.object(self.p, "write_json", side_effect=lambda _, doc: writes.append(doc)):
            self.p.cmd_resolve(SimpleNamespace(keys=[], dry_run=False, json=True))
        return [doc for doc in writes if doc.get("workload") == "resolution"]

    def test_a_resolution_is_early_only_while_no_other_job_needs_it(self):
        need = [{"readiness": self.p.readiness.key({"task": {"name": "offline"}})}]
        build = dict(self.job("build"), needs=need, state="waiting")
        proof = {"id": "proof", "labels": {"kind": ["proof"]}, "state": "waiting"}
        resolver, = self.resolutions([build])
        self.assertEqual(setup_permits.owner(resolver), self.owner)
        self.assertEqual(resolver["format"], 9)
        resolver["id"] = "resolver"
        queue = [(j, "path", "source") for j in (resolver, build, proof)]
        order = lambda: [job["id"] for job, *_ in setup_permits.order(self.permits, queue, self.p.storage_service_step)[0]]
        self.assertEqual(order(), ["proof", "resolver", "build"])
        proof["needs"] = need
        for consumers in ([build, proof], [proof, build]):
            made, = self.resolutions(consumers)
            self.assertFalse(setup_permits.tagged(made))
        self.assertEqual(order(), ["resolver", "proof", "build"])
        paused = dict(self.permits, early=[])
        self.assertEqual(setup_permits.order(paused, queue, self.p.storage_service_step)[2], {"resolver"})
        self.assertIsNotNone(setup_permits.held(paused, build))
        self.assertEqual(setup_permits.order(None, queue, self.p.storage_service_step)[2], set())
        # Admission rejects retired assembly jobs. Such a consumer cannot wake a paused setup's resolver.
        proof["labels"] = {"proof-line": ["old-case"]}
        self.assertIn(self.p.RETIRED_LINE, self.p.project_problems(proof, "source"))
        self.assertEqual(setup_permits.order(paused, queue, self.p.storage_service_step)[2], set())
        proof["labels"] = True
        self.assertEqual(setup_permits.order(paused, queue, self.p.storage_service_step)[2], set())

    def test_a_malformed_early_job_never_becomes_an_ordinary_one(self):
        need = [{"readiness": self.p.readiness.key({"task": {"name": "offline"}})}]
        bad = {"id": "bad", "labels": {"early-setup": ["not-a-hex-gen"]}, "needs": need, "state": "waiting"}
        self.assertEqual(self.resolutions([bad]), [])
        # A resolution with an empty readiness label does not stop the ordering either.
        empty = dict(self.job("empty"), workload="resolution", environment={"network": "fetch"},
                     steps=[{"name": "resolve", "run": "python3 jobs/readiness.py resolve x"}])
        empty["labels"]["readiness"] = []
        self.assertEqual(setup_permits.foreground_resolutions(self.permits, [empty, {"id": "plain", "needs": need}], self.p.storage_service_step), set())

    def test_resource_headroom_and_delay_summary_without_a_job_limit(self):
        runner = self.p.Runner.__new__(self.p.Runner)
        runner.state = self.root
        runner.runner = dict(workers=4, cpus=8, memory=8 << 30, memory_floor=0, fetch_slots=2)
        runner.running = {}
        cap = self.p.assembly_capacity
        policy = dict(cpus=8, memoryGiB=8, memoryFloorGiB=0, downloads=2, spoolGiB=8, sessionSpoolGiB=1,
                      proofReserveCPUs=2, proofReserveGiB=2)
        data = dict(policy=policy, controllers={})
        req = cap.demand(1, 1)
        # A refusal made before a machine probe does not depend on that probe being available.
        with mock.patch.object(cap.shutil, "disk_usage", side_effect=OSError("no disk reading")):
            seen = {}
            self.assertIn("above the local limit", cap.reason(self.root, data, cap.demand(9, 1), seen=seen))
            self.assertEqual(cap.judge(seen, cap.demand(9, 1)), cap.reason(self.root, data, cap.demand(9, 1)))
            self.assertNotIn("spoolFree", seen)
            single = dict(data, policy=dict(policy, downloads=1))
            seen = {}
            self.assertIn("last download", cap.early_reason(self.root, single, req, fetch=True, seen=seen))
            self.assertIn("last download", cap.judge_early(seen, req, True))
        with mock.patch.object(cap.shutil, "disk_usage", return_value=mock.Mock(free=0)), \
                mock.patch.object(Path, "read_text", side_effect=OSError("no memory reading")):
            seen = {}
            self.assertEqual(cap.reason(self.root, data, cap.demand(1, 1, spool=1), seen=seen), "waiting for free spool space")
            self.assertNotIn("availableBytes", seen)
            self.assertEqual(cap.judge(seen, cap.demand(1, 1, spool=1)), "waiting for free spool space")
        self.enterContext(mock.patch.object(self.p, "mem_available", return_value=16 << 30))
        self.enterContext(mock.patch.object(cap.shutil, "disk_usage", return_value=mock.Mock(free=16 << 30)))
        for n in range(3):
            self.assertIsNone(runner.early_fits(data, req, False))
            runner.running[str(n)] = dict(cpus=1, memory=1, job=self.job(str(n)), earlySetup=True)
        self.assertIn("last worker", runner.early_fits(data, req, False))
        runner.specs = {"later": self.job("later")}
        observed = runner.early_observations({"later": dict(state="deferred", earlyReason="foreground"),
                                              "head": dict(state="deferred", resourceWait=True)})
        self.assertEqual(observed["later-setup"],
                         dict(running=3, deferred=1, reasonCounts={"foreground": 1}, foregroundWaiting=1))
        runner.running.clear()
        self.assertIn("capacity", runner.early_fits(data, cap.demand(7, 1), False))
        self.assertIn("capacity", runner.early_fits(data, cap.demand(1, 7 << 30), False))
        data["controllers"]["other"] = cap.demand(1, 1, download=1)
        self.assertIn("downloads", runner.early_fits(data, cap.demand(1, 1, download=1), True))
        self.assertFalse(cap._download_available(self.root, data, reserve=1))
        self.assertTrue(cap._download_available(self.root, data))

    def test_all_resolution_jobs_defer_download_admission_and_downloads_5_leaves_foreground_headroom(self):
        # Resolution jobs take 0 download slots at start whether routed/labeled or not; non-resolution fetch jobs still take 1.
        base = {"schema": "itl-job/v2", "environment": {"network": "fetch"}, "steps": [{"name": "s", "run": "true"}]}
        unlabeled_res = {**base, "id": "r1", "purpose": "resolve", "workload": "resolution"}
        labeled_res = {**unlabeled_res, "id": "r2", "labels": {"download-admission": ["on-miss"]}}
        other_fetch = {**base, "id": "f1", "purpose": "build", "workload": "generic"}
        self.assertTrue(self.p.fetches(unlabeled_res) and self.p.fetches(other_fetch))
        self.assertEqual(self.p.download_at_start(unlabeled_res), 0)
        self.assertEqual(self.p.download_at_start(labeled_res), 0)
        self.assertEqual(self.p.download_at_start(other_fetch), 1)
        # With downloads=5, early setup can take up to 4 concurrent download slots while reserving 1 for foreground.
        cap = self.p.assembly_capacity
        policy = dict(cpus=16, memoryGiB=16, memoryFloorGiB=0, downloads=5, spoolGiB=16, sessionSpoolGiB=1,
                      proofReserveCPUs=2, proofReserveGiB=2)
        data = dict(policy=policy, controllers={})
        claims = self.root / "claims"
        claims.mkdir(exist_ok=True)
        for i in range(4):
            self.assertTrue(cap._download_available(self.root, data, reserve=1), f"slot {i + 1} should fit early setup")
            (claims / f"early-{i}").write_text(json.dumps({"resources": cap.demand(1, 1, download=1)}))
        self.assertFalse(cap._download_available(self.root, data, reserve=1), "5th slot stays reserved for foreground")
        self.assertTrue(cap._download_available(self.root, data, reserve=0), "foreground takes the 5th slot")

    def test_speculative_disk_forecast_does_not_latch_foreground(self):
        runner = self.p.Runner.__new__(self.p.Runner)
        runner.running, runner.disk_held = {}, None
        runner.runner = dict(disk_mode="report", disk_floor=40, disk_recover=80)
        with mock.patch.object(self.p, "disk_free", return_value=60):
            self.assertTrue(runner.disk_look("early", 15, spare=10)["held"])
            self.assertIsNone(runner.disk_held)
            self.assertFalse(runner.disk_look("proof", 15)["held"])

        # Both roles share one device. Count both inode reservations, without setting
        # the normal recovery latch when only the forecast crosses its floor.
        import contextlib
        import sqlite3
        db = self.enterContext(contextlib.closing(sqlite3.connect(":memory:")))
        db.execute("CREATE TABLE settings(key, value)")
        router = SimpleNamespace(root=self.root, writer=lambda: contextlib.nullcontext(db))
        settings = dict(disk_mode="report", disk_floor=5, disk_recover=15, disk_inode_floor=2, disk_inode_recover=5,
                        disk_job_inodes=3, disk_os_floor=1, disk_os_recover=10, disk_os_inode_floor=1,
                        disk_os_inode_recover=3, disk_os_job_bytes=2, disk_os_job_inodes=1)
        fs = SimpleNamespace(f_bavail=100, f_frsize=1, f_favail=9)
        volume = self.p.storage_capacity
        with mock.patch.object(volume.os, "statvfs", return_value=fs):
            args = router, settings, 5, {}, self.root, self.root.stat().st_dev
            self.assertIn("inode floor", volume.admission(*args, spare=5)["why"])
            self.assertFalse(db.execute("SELECT key FROM settings").fetchall())
            self.assertFalse(volume.admission(*args)["held"])


class ARunnerAtWork(unittest.TestCase):
    @cost("tool", "interrupt local claim creation and download reservation in four child processes")
    def test_interrupted_claim_publication_leaves_only_complete_charges(self):
        import pipeline
        cap = pipeline.assembly_capacity
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        runner = pipeline.Runner({"runner": {"state_dir": root}}, "none")
        request = cap.demand(1, 1)
        path = root / "claims" / "work"
        child = """
import os, sys, pipeline
from pathlib import Path
state, operation, when = Path(sys.argv[1]), *sys.argv[2:]
runner = pipeline.Runner({"runner": {"state_dir": state}}, "none")
cap = pipeline.assembly_capacity
publish = getattr(os, operation)
def interrupt(src, dst):
    if when == 'after':
        publish(src, dst)
    os._exit(19)
setattr(os, operation, interrupt)
with cap.locked(state):
    runner.claim("work", cap.demand(1, 1))
claim = pipeline.json.loads((state / "claims" / "work").read_bytes())
with cap.on_miss(state, "work", claim["generation"]):
    pass
"""
        for operation in ("link", "replace"):
            for point in ("before", "after"):
                # The child imports the pipeline before reaching the selected interruption point.
                run = subprocess.run([sys.executable, "-c", child, root, operation, point], cwd=HERE, timeout=30)
                self.assertEqual(run.returncode, 19)
                visible = pipeline.live_claims(path.parent)
                if operation == "link" and point == "before":
                    self.assertEqual(visible, {})
                else:
                    claim = visible["work"]
                    charged = int(operation == "replace" and point == "after")
                    self.assertEqual(claim["resources"], dict(request, downloads=charged))
                    self.assertFalse(runner.claim("work", request))
                    self.assertEqual(pipeline.live_claims(path.parent), {"work": claim})
                runner.clear_stale_claims()
                self.assertEqual(list(path.parent.iterdir()), [])
                self.assertEqual(list((root / "claim-staging").iterdir()), [])
                self.assertTrue(runner.claim("work", request))
                runner.clear_stale_claims()
                self.assertTrue(path.exists())
                runner.release("work")

    def test_a_runner_that_goes_on_sees_each_change_of_the_permits(self):
        """A runner that watches reads the permits at every admission, from the file when it changed."""
        import pipeline
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"VERIFY_REPO_STORE": ""}), \
                mock.patch.object(pipeline, "repo_store", lambda root=None: None):
            runner = pipeline.Runner.__new__(pipeline.Runner)
            runner.state, runner.permits_seen = Path(tmp), (None, None)
            owner, job = {"run": "later-setup", "generation": "a" * 32}, {"id": "j"}
            setup_permits.attach(job, owner)
            self.assertIsNone(runner.permits())
            path = pipeline.permits_file(runner.state)
            setup_permits.write(path)
            self.assertIsNotNone(setup_permits.held(runner.permits(), job))
            setup_permits.write(path, early=[owner])
            scan = runner.permits()
            self.assertIsNone(setup_permits.held(scan, job), "the same runner, a moment later")
            with runner.permit_claim(job, scan) as current:
                self.assertTrue(current)
            setup_permits.write(path)
            with runner.permit_claim(job, scan) as current:
                self.assertFalse(current, "a setup withdrawn during validation does not start")
            with runner.permit_claim({"id": "unscoped"}, scan) as current:
                self.assertTrue(current)
            path.unlink()
            self.assertIsNone(runner.permits())


@cost("tool", "two trivial jobs through a runner in a throwaway repository, ~3 s")
class WhatARunnerDoesAboutIt(unittest.TestCase):
    def test_a_job_of_a_withdrawn_setup_waits_with_the_reason_and_starts_once_it_is_permitted(self):
        repo = Repo(poll_seconds=1, disk_floor="1M", disk_recover="1M")    # whatever is free on this machine
        self.addCleanup(repo.close)
        owner = {"run": "later-setup", "generation": "a" * 32}
        submit = lambda title, *labels: repo.submit2(title, "build", "--run", "true", "--memory", "64M", *labels)
        later = submit("A job of an early setup", "--label", "proof-producer:later-setup", "--label", "early-setup:" + "a" * 32)
        ordinary = submit("A job a person submitted")
        repo.commit("two jobs")
        path = repo.dir / "verification/.state" / setup_permits.LOCAL
        setup_permits.write(path, by="the queue", at="t")
        out = repo.pipeline("run", "--rev", "HEAD").stdout
        self.assertIn(f"{ordinary}: passed", out)
        self.assertNotIn(f"{later}: started", out)
        self.assertIn(f"{later}: left waiting: early setup requires a current permit", out)
        view = json.loads(repo.pipeline("view", "--rev", "HEAD").stdout)
        row = next(job for job in view["jobs"] if job["id"] == later)
        self.assertEqual(row["state"], "queued")
        self.assertIn("requires a current permit", row["why"], "with no runner at work the view still says why it does not start")
        self.assertEqual(view["setupPermits"]["early"], [])
        setup_permits.write(path, early=[owner])
        self.assertIn("awaits the shared machine budget", repo.pipeline("run", "--rev", "HEAD").stdout)
        assembly_capacity.configure(path.parent, dict(cpus=4, memoryGiB=2, memoryFloorGiB=0, downloads=2, spoolGiB=8,
                                                      sessionSpoolGiB=1, proofReserveCPUs=1, proofReserveGiB=1))
        self.assertIn(f"{later}: passed", repo.pipeline("run", "--rev", "HEAD").stdout)


if __name__ == "__main__":
    unittest.main()
