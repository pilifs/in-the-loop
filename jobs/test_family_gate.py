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
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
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


class AdvanceSetup(unittest.TestCase):
    def setUp(self):
        import pipeline
        self.p = pipeline
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(pipeline, "ROOT", self.root))
        self.path = self.root / family_gate.SHARED
        self.owner = {"run": "later-setup", "family": "later", "generation": "a" * 32}
        self.gate = family_gate.write(self.path, active="head", parked=["later"], epoch=3, early=[self.owner])

    def job(self, ident):
        job = {"id": ident, "schema": self.p.JOB_SCHEMA_V2}
        family_gate.attach(job, self.owner)
        return job

    def test_only_current_permit_can_run_or_promote_an_early_job(self):
        job = self.job("work")
        other = {"labels": {family_gate.LABEL: ["later"]}}
        self.assertIsNotNone(family_gate.held(self.gate, other))
        self.assertIsNone(family_gate.held(self.gate, job))
        self.assertEqual(family_gate.lane(family_gate.read(self.path), job), "early")
        self.assertIsNotNone(family_gate.held(None, job))
        self.assertIsNotNone(family_gate.held({"unreadable": "bad"}, job))
        self.assertIsNotNone(family_gate.held(dict(self.gate, early=[]), job))
        self.assertIsNotNone(family_gate.held(dict(self.gate, early=[dict(self.owner, run="other")]), job))
        promoted = family_gate.write(self.path, active="later", parked=["head"], epoch=4, foreground=[self.owner])
        self.assertEqual(family_gate.lane(promoted, job), "normal")
        self.assertIsNone(family_gate.held(promoted, job))
        self.assertIsNotNone(family_gate.held(dict(promoted, foreground=[]), job))
        job["labels"]["early-setup"] = ["b" * 32]
        self.assertIsNotNone(family_gate.held(promoted, job))
        self.assertIsNone(family_gate.held(promoted, other))

    def test_pin_tasks_overrides_and_replay_retain_generation(self):
        import setup
        req = dict(batch="early", created="2026-12-01T12:00:00Z", cases=[], sources=[])
        plain = setup.pin_manifest(req, "request.json")
        with mock.patch.dict(os.environ, ITL_EARLY_SETUP=json.dumps(self.owner)):
            pin = setup.pin_manifest(req, "request.json")
            tasks = setup.tasks_manifest(req, "request.json", [])
            self.assertEqual(family_gate.owner(tasks["template"]), self.owner)
            with self.assertRaises(ValueError):
                family_gate.bind_manifest({**pin, "rows": [{"override": {"labels": {"proof-producer": ["other"]}}}]})
            override = family_gate.bind_manifest({**pin, "rows": [{"override": {"labels": {"setup": ["test"]}}}]})
            self.assertEqual(family_gate.owner(override["rows"][0]["override"]), self.owner)
            declared = dict(turn={"leg": 1, "cycle": 2}, run="single-later-setup")
            same = family_gate.bind_manifest(dict(pin, submitted=declared))
            self.assertEqual(same["submitted"]["turn"], declared["turn"])
            old = family_gate.bind_manifest(dict(pin, submitted=dict(declared, run="another-run")))
            self.assertNotIn("turn", old["submitted"])
        plain_job, = self.p.batch.expand(plain, self.p)
        job, = self.p.batch.expand(pin, self.p)
        self.assertEqual(job["submitted"]["phase"], "setup")
        self.assertEqual(family_gate.owner(job), self.owner)
        self.assertEqual(job["format"], 9)
        self.assertNotEqual(plain_job["id"], job["id"])
        self.assertEqual(self.p.batch.expand(pin, self.p), [job])

    def test_priority_recomputed_when_active_proof_also_needs_resolution(self):
        from types import SimpleNamespace
        op = {"task": {"name": "offline"}}
        key = self.p.readiness.key(op)
        build = dict(self.job("build"), needs=[{"readiness": key}], state="waiting")
        proof = {"id": "proof", "labels": {"proof-family": ["head"]}, "state": "waiting"}

        def resolve(consumers):
            request = dict(key=key, unanswered=True, state="waiting", resolvers=[],
                           wantedBy=[c["id"] for c in consumers])
            view = dict(readiness=[request], jobs=consumers, families=self.gate, snapshot={"queueHeads": []})
            writes = []
            with mock.patch.object(self.p, "view_of", return_value=view), \
                    mock.patch.object(self.p, "load_config", return_value={"runner": {"state_dir": self.root}}), \
                    mock.patch.object(self.p, "request_operation", return_value=op), \
                    mock.patch.object(self.p, "sources_not_allowed", return_value=[]), \
                    mock.patch.object(self.p, "submitted_by", return_value={"at": "2026-12-15T01:00:00Z"}), \
                    mock.patch.object(self.p, "job_moment"), mock.patch("builtins.print"), \
                    mock.patch.object(self.p, "write_json", side_effect=lambda _, doc: writes.append(doc)):
                self.p.cmd_resolve(SimpleNamespace(keys=[], dry_run=False, json=True))
            return [doc for doc in writes if doc.get("workload") == "resolution"][-1]

        resolver = resolve([build])
        self.assertEqual(family_gate.owner(resolver), self.owner)
        self.assertEqual(resolver["format"], 9)
        resolver["id"] = "resolver"
        queue = [(j, "path", "source") for j in (resolver, build, proof)]
        def order():
            ordered, _, _ = self.p.setup_order(self.gate, queue)
            return [job["id"] for job, *_ in ordered]
        self.assertEqual(order(), ["proof", "resolver", "build"])
        proof["needs"] = [{"readiness": key}]
        for consumers in ([build, proof], [proof, build]):
            self.assertFalse(family_gate.tagged(resolve(consumers)))
        self.assertEqual(order(), ["resolver", "proof", "build"])
        paused = dict(self.gate, early=[])
        self.assertEqual(self.p.setup_order(paused, queue)[2], {"resolver"})
        self.assertIsNotNone(family_gate.held(paused, build))
        self.assertEqual(self.p.setup_order(None, queue)[2], set())
        assembly_records.attach(proof, dict(case=CASE, generation="c" * 64, producer="other", family="head"))
        self.assertEqual(order(), ["proof", "resolver", "build"], "different storage access boundary")

    def test_resolve_handles_malformed_early_and_preserves_normal_scope(self):
        from types import SimpleNamespace
        op = {"task": {"name": "offline"}}
        key = self.p.readiness.key(op)
        bad_early = {"id": "bad", "labels": {"early-setup": ["not-a-hex-gen"]}, "state": "waiting"}
        plain_normal = {"id": "plain", "labels": {"proof-family": ["head"]}, "needs": [{"readiness": key}], "state": "waiting"}
        scoped_normal = {"id": "scoped", "labels": {"proof-family": ["head"]}, "needs": [{"readiness": key}], "state": "waiting"}
        scope = dict(case=CASE, generation="d" * 64, producer="scoped-brief", family="head")
        assembly_records.attach(scoped_normal, scope)
        good_early = dict(self.job("early"), needs=[{"readiness": key}], state="waiting")

        def run_resolve(consumers):
            request = dict(key=key, unanswered=True, state="waiting", resolvers=[],
                           wantedBy=[c["id"] for c in consumers])
            view = dict(readiness=[request], jobs=consumers, families=self.gate, snapshot={"queueHeads": []})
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

        # Malformed early consumer alone is skipped, never downgraded into an untagged job.
        self.assertEqual(run_resolve([bad_early]), [])
        # Mixed normal consumers still attach the scoped normal consumer's assembly identity.
        written = run_resolve([good_early, scoped_normal, plain_normal])
        self.assertEqual(len(written), 1)
        self.assertFalse(family_gate.tagged(written[0]))
        self.assertEqual(assembly_records.identity(written[0]), scope)
        # A parked scoped request must not capture a plain foreground request's resolver.
        parked = dict(id="parked", state="waiting", needs=plain_normal["needs"])
        assembly_records.attach(parked, {**scope, "family": "later"})
        for rows in ([good_early, parked, plain_normal], [plain_normal, parked, good_early]):
            resolution, = run_resolve(rows)
            self.assertIsNone(assembly_records.identity(resolution))
            self.assertIsNone(family_gate.held(self.gate, resolution))
        # Malformed resolution with empty readiness label list does not crash foreground_resolutions.
        bad_res = dict(self.job("badres"), workload="resolution", environment={"network": "fetch"},
                       steps=[{"name": "resolve", "run": "python3 jobs/readiness.py resolve x"}],
                       labels={**self.job("badres")["labels"], "readiness": []})
        self.assertEqual(self.p.foreground_resolutions(self.gate, [bad_res, plain_normal]), set())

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
        from types import SimpleNamespace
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
                run = subprocess.run([sys.executable, "-c", child, root, operation, point], cwd=HERE, timeout=5)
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

    def test_a_runner_that_goes_on_sees_each_change_of_the_gate(self):
        """A runner that watches reads the gate at every admission, from the file when it changed: a family parked
        after the runner began is held, and one that became active is not held any more."""
        import pipeline
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"VERIFY_REPO_STORE": ""}), \
                mock.patch.object(pipeline, "repo_store", lambda root=None: None):
            runner = pipeline.Runner.__new__(pipeline.Runner)
            runner.state, runner.gate_seen = Path(tmp), (None, None)
            gate = runner.family_gate
            job = {"id": "j", "labels": {family_gate.LABEL: ["kafka-affinity"]}}
            self.assertIsNone(gate())
            path = pipeline.family_gate_file(runner.state)
            family_gate.write(path, active="bau", parked=["kafka-affinity"], epoch=3)
            self.assertIn("is parked", family_gate.held(gate(), job))
            family_gate.write(path, active="kafka-affinity", parked=["bau"], epoch=4)
            scan = gate()
            self.assertIsNone(family_gate.held(scan, job), "the same runner, a moment later")
            with runner.family_claim(job, scan) as current:
                self.assertTrue(current)
            family_gate.write(path, active="bau", parked=["kafka-affinity"], epoch=5)
            with runner.family_claim(job, scan) as current:
                self.assertFalse(current, "a park during validation wins before an ordinary job starts")
            with runner.family_claim({"id": "unscoped"}, scan) as current:
                self.assertTrue(current)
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
