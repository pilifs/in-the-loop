"""The lifecycle report is the one decision for observers, callers and the runner."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory import ROOT
from factory.base import layout
from factory.operational import database, observe, revision
import job_report
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


A, B = "a" * 40, "b" * 40
ONE, TWO, THREE = (f"20261224-120000-{name}" for name in ("one", "two", "three"))
AT = 1735689600  # 2025-01-01T00:00:00Z
THEN = "2024-12-31T23:59:50+00:00"
ABSENT_PID = 2**31 - 1  # Valid process number for the owner check, above Linux's PID range.


def spec(job, **fields):
    return dict(id=job, schema="itl-job/v2", title="Example", description="A fixture for the observer",
                resources={"memory": "128M"}, purpose="test", steps=[{"run": "true"}], **fields)


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


class Observer(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.state = self.root / "verification/.state"
        self.enterContext(patch.dict(os.environ, VERIFY_MACHINE_CONFIG=str(self.root / "absent"),
                                      VERIFY_REPO_STORE=str(self.root / "absent"), VERIFY_CONFIG="",
                                      VERIFY_READINESS_DIR=str(self.root / "readiness")))
        self.reader = observe.pipeline(self.root)
        self.enterContext(patch.object(observe, "pipeline", return_value=self.reader))
        self.enterContext(patch.object(self.reader, "fetch_grants", return_value=[]))
        self.enterContext(patch.object(self.reader, "fetch_replacements", return_value=[]))

    def queue(self, *jobs):
        self.committed = list(jobs)

        def read(head, waiting, diagnostics, held, **kwargs):
            return [(job, self.reader.layout.job_rel(job["id"]), source)
                    for rev, job, source in self.committed if rev == head and job["id"] not in held]

        self.enterContext(patch.object(job_report, "Reads"))
        self.enterContext(patch.object(self.reader, "committed_jobs", side_effect=read))
        self.enterContext(patch.object(self.reader, "load_priorities", return_value={}))
        self.enterContext(patch.object(self.reader, "validate", side_effect=lambda job, _: self.reader.job_problems(job)))
        self.enterContext(patch.object(self.reader, "code_digest", return_value="current"))

    def view(self, at=AT):
        return observe.read(self.root, (A, B), sides={}, at=at)

    def test_brief_release_unblocks_a_dependency_on_the_original_queue_head(self):
        first = spec(ONE, links={"afterBriefs": ["setup"]})
        self.queue((A, first, None), (B, first, A), (B, spec(TWO, needs=[{"job": ONE}]), A))
        before, dependent = self.view()["jobs"]
        self.assertEqual((before["origin"], before["reason_code"], before["after_briefs"]), (A, "brief-wait", True))
        self.assertEqual((dependent["origin"], dependent["source"], dependent["state"]), (B, A, "waiting"))
        self.committed[0] = A, first, B
        released = self.view()["jobs"][0]
        self.assertEqual((released["state"], released["after_briefs"], released["source"]), ("queued", True, B))

    def test_only_a_pass_clears_a_failure_and_supersedes_the_original(self):
        self.queue((A, spec(ONE), A), (B, spec(TWO, supersedes=ONE), None), (B, spec(THREE, needs=[{"job": ONE}]), B))
        receipt = self.state / "results" / TWO / "result.json"
        put(receipt, dict(status="failed"))
        self.assertEqual(self.view()["jobs"][0]["state"], "queued")
        put(receipt, dict(status="passed"))
        closed, dependent, passed = self.view()["jobs"]
        self.assertEqual((closed["state"], closed["closedBy"]), ("superseded", TWO))
        self.assertEqual((dependent["state"], dependent["needs"][0]["by"]), ("queued", TWO))
        put(receipt, dict(status="cancelled"))
        self.assertEqual(self.view()["jobs"][2]["cancelled"]["status"], "cancelled")

    def test_claim_runner_notice_and_drain_are_distinct_from_a_revoked_permit(self):
        tagged = {"early-setup": ["a" * 32], "proof-producer": ["run"]}
        self.queue((A, spec(ONE, labels=tagged), A))
        row = self.view()["jobs"][0]
        self.assertEqual((row["lane"], row["reason_code"]), ("held", "setup-permit"))
        put(self.state / "drain.json", {"reason": "private"})
        self.assertEqual(self.view()["jobs"][0]["reason_code"], "drain")
        put(self.state / "runner.json", {"pid": 7, "code": {"digest": "previous", "formatLevel": 99}})
        put(self.state / "scheduling.json", {"pid": 7, "jobs": {ONE: {"state": "deferred", "why": "private"}}})
        with patch.object(self.reader, "runner_pid", return_value=7):
            view = self.view()
            self.assertTrue(view["runner"]["stale"])
            self.assertEqual(view["jobs"][0]["reason_code"], "runner-notice")
        claim = self.state / "claims" / ONE
        put(claim, {"pid": ABSENT_PID, "host": socket.gethostname()})
        self.assertEqual(self.view()["jobs"][0]["reason_code"], "claim-lost")
        put(claim, {"pid": os.getpid(), "host": socket.gethostname()})
        (self.state / "attempts" / ONE).mkdir(parents=True)
        with patch.object(self.reader.attempts, "of", side_effect=AssertionError):
            self.assertEqual(self.view()["jobs"][0]["state"], "running")

    def test_local_and_remote_collection_windows_share_a_frozen_clock(self):
        self.queue((A, spec(ONE), None), (A, spec(TWO), A))
        put(self.state / "results" / ONE / "result.json", dict(status="passed", finishedAt=THEN))
        away = dict(pid=None, root="another", finished={TWO: dict(status="passed", finishedAt=THEN)})
        with patch.object(self.reader, "workspace_elsewhere", return_value=away):
            window = self.reader.batch.COLLECTION_WINDOW
            self.assertEqual([row["window_ends_by"] for row in self.view()["jobs"]], [AT + window - 10] * 2)
            self.assertEqual([row["window_ends_by"] for row in self.view(AT + window)["jobs"]], [None, None])
            (self.state / "results" / ONE / self.reader.AWAITING_ADMISSION).touch()
            self.assertEqual([row["window_ends_by"] for row in self.view()["jobs"]], [None, AT + window - 10])

    def test_readiness_cache_miss_does_not_publish_a_stamp(self):
        cfg = self.reader.load_config()
        store = self.reader.readiness.Store(cfg["runner"]["readiness_dir"])
        key = A + B[:24]
        put(store.receipt_path(key), dict(schema=self.reader.readiness.RECEIPT, key=key, state="ready", bundle={}))
        known = self.reader.scheduling.Known({}, {})
        with patch.object(type(store), "verify", return_value=[]):
            self.assertEqual(self.reader.readiness_answer(cfg, known, readonly=True)(key)["state"], "satisfied")
        self.assertFalse((store.root / "verified").exists())
        self.assertFalse(store.readonly_checks)
        with (patch.object(self.reader.storage.Router, "from_runner", return_value=Mock(wait_reason=lambda: None)),
              patch.object(type(store), "receipt", return_value=None),
              patch.object(type(store), "published_receipt", return_value={"storageRef": {"archiveReceipt": "fixture"}}),
              patch.object(self.reader.storage, "checked_archive") as archive):
            with self.assertRaisesRegex(RuntimeError, "live archive check required"):
                self.reader.readiness_answer(cfg, known, readonly=True)(key)
            archive.assert_not_called()
            self.assertEqual(self.reader.readiness_answer(cfg, known)(key)["state"], "satisfied")
            archive.assert_called_once()

    def test_source_failure_is_not_an_empty_queue(self):
        with patch.object(self.reader, "recorded_on_heads", side_effect=RuntimeError("private")):
            self.queue()
            with self.assertRaisesRegex(database.Error, "^local-unavailable$"):
                self.view()

    # guards: esc-4e3f52b3a9a74edbba19be82deb6ffb7
    def test_briefing_has_live_times_and_all_stock_attempt_fields_without_observer_annotations(self):
        self.queue((A, spec(ONE), A))
        # The briefing reads real files. Their durability across a crash is outside this check.
        with patch.object(os, "fsync"):
            attempt = self.reader.attempts.begin(self.state, ONE, A, "local")
            attempt.finished("passed").save(capture=dict(state="sealed", at=THEN, occurrences={"step": "test-occurrence"}))
            self.reader.attempts.begin(self.state, ONE, A, "local").save(pid=ABSENT_PID)
            self.reader.attempts.begin(self.state, ONE, A, "local").save(pid=0)
        times = {ONE: [{"event": "written", "at": THEN}]}
        with (patch.object(self.reader.job_times, "by_job", return_value=times),
              patch.object(self.reader, "now", return_value=datetime.fromtimestamp(AT, timezone.utc)),
              patch.object(self.reader, "result_heads", return_value={})):
            cold = observe.briefing(self.root, (A,), at=AT + 0.9)
            warm = observe.briefing(self.root, (A,), at=AT + 0.9, sides={})
            ordinary = self.reader.lifecycle_view(self.reader.load_config(), [A], for_now=True)
            self.assertEqual(ordinary, cold)
            self.assertEqual(warm, cold)
            row, = warm["jobs"]
            self.assertEqual(row["attempts"][0]["occurrences"], {"step": "test-occurrence"})
            # Zero leaves ownership unknown. Only the absent process shows an interruption.
            self.assertEqual([a["state"] for a in row["attempts"]], ["finished", "interrupted", "running"])
            self.assertEqual(row["times"]["waitingSeconds"], 10.0)
            later = observe.briefing(self.root, (A,), at=AT + 5, sides={})
            self.assertEqual(later["jobs"][0]["times"]["waitingSeconds"], 15.0)
            self.assertEqual(self.view()["jobs"][0]["attempts"], [])

    def test_briefing_refuses_unavailable_or_redirected_attempt_metadata(self):
        self.queue((A, spec(ONE), A))
        record = self.reader.attempts.begin(self.state, ONE, A, "local").folder / "attempt.json"
        record.rename(self.root / "elsewhere")
        for redirect in (False, True):
            if redirect:
                record.symlink_to(self.root / "elsewhere")
            with self.assertRaisesRegex(database.Error, "^local-unavailable$"):
                observe.briefing(self.root, (A,), at=AT, sides={})

    @cost("tool")
    def test_use_the_pinned_result_head_and_leave_the_state_untouched(self):
        def git(*args):
            return subprocess.check_output(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
                                           cwd=self.root, text=True).strip()

        def commit():
            git("add", "verification")
            return git("commit-tree", git("write-tree"), "-m", "fixture")

        git("init", "-q")
        self.state.mkdir(parents=True)
        put(self.root / self.reader.layout.job_rel(ONE), spec(ONE))
        put(self.root / self.reader.layout.job_rel(TWO), spec(TWO))
        head = commit()
        receipt = self.root / self.reader.layout.result_rel(ONE) / "result.json"
        put(receipt, dict(status="passed"))
        side = commit()
        receipt.unlink()
        last = {}
        with patch.object(self.reader, "_load_recorded_cache") as cache:
            observed = observe.read(self.root, (head,), at=AT, sides={side: "change"}, last=last)
            cache.assert_not_called()
        one, two = observed["jobs"]
        self.assertEqual((one["origin"], one["result"]["commit"], one["reason_code"]), (head, side, "recorded-elsewhere"))
        self.assertEqual(two["reason_code"], "queued")
        self.assertEqual(list(self.state.iterdir()), [])
        with patch.object(self.reader, "recorded_on_heads", return_value={ONE: side}):
            reference = self.reader.lifecycle_view(self.reader.load_config(), [head], for_now=True)
        for row in observed["jobs"]:
            for name in ("reason_code", "origin", "lane", "after_briefs"):
                del row[name]
        self.assertEqual(observed["jobs"], reference["jobs"])

        last[A] = {}  # Obsolete heads can be discarded internally but the supplied map stays untouched.
        with (patch.object(self.reader, "git", wraps=self.reader.git) as calls,
              patch.object(self.reader, "_save_recorded_cache", side_effect=AssertionError),
              patch.object(self.reader, "_load_recorded_cache", return_value={}) as cache,
              patch.object(self.reader, "result_heads", return_value={side: "change"}) as heads):
            candidate = observe.briefing(self.root, (head,), at=AT, sides={side: "change"}, last=last)
            self.assertIn(A, last)
            self.assertFalse(any(call.args[0] == "log" for call in calls.call_args_list))
            heads.assert_not_called()
            cache.assert_not_called()
            self.reader._RECORDED.clear()  # The fixture shares a module, actual calls load a fresh one.
            cold = observe.briefing(self.root, (head,), at=AT, last=last)
            self.assertTrue(any(call.args[0] == "log" for call in calls.call_args_list))
            heads.assert_called_once_with(strict=True)
            cache.assert_called_once()
            self.assertEqual(candidate, cold)
            self.assertEqual(candidate, reference)


class Kept(unittest.TestCase):
    """Each reading loads the pipeline anew. What the pipeline imports still comes from the running process."""

    def reading(self, root, reader):
        # Hold the globals alive so that a freshly loaded module cannot reuse their address.
        called = {}
        prefix = str(ROOT) + os.sep

        def record(frame, event, arg):
            if event == "call" and frame.f_code.co_name != "<module>":
                name = frame.f_code.co_filename
                if name.startswith(prefix) and not Path(name).name.startswith("test_"):
                    called[name[len(prefix):], id(frame.f_globals)] = frame.f_globals

        def reasons():
            rows = observe.read(root, (A,), sides={}, at=AT)["jobs"]
            return {row["id"]: row["reason_code"] for row in rows}

        with patch.object(observe, "pipeline", return_value=reader):
            previous = sys.getprofile()
            sys.setprofile(record)
            try:
                ordinary = reasons()
                # A root outside the configured mount exercises the refusal before any host lookup.
                config = reader.load_config()
                config["runner"].update(data_root=str(root / "volume"), storage_journal=str(root / "journal"),
                                        storage_mount=str(root / "elsewhere"), storage_uuid="fixture")
                with patch.object(reader, "load_config", return_value=config):
                    waiting = reasons()
            finally:
                sys.setprofile(previous)
        self.assertEqual(ordinary, {ONE: "last-refusal", TWO: "queued", THREE: "invalid", self.setup: "setup-permit"})
        self.assertEqual(waiting, {**ordinary, TWO: "storage", self.setup: "storage"})
        return called

    def decisions(self, root):
        # A registration and an exited runner in another checkout. Only the first
        # refusal matches. The second job needs a delivered brief and a prior
        # result. The third has changed its command. The setup batch needs a permit.
        import result_inputs
        owner, shared = root / "other", root / "shared"
        shared.mkdir()
        (owner / "verification/.state/results").mkdir(parents=True)
        (shared / "verification-runner.lock").write_text(f"pid {ABSENT_PID}, {owner}\n")
        put(owner / "jobs/schema/job-format.json", {"level": 13})
        reader = observe.pipeline(root)

        def contents(paths):
            plan = b'{"route":{"kind":"public-comparison","asset":"example"}}'
            return {p: plan if str(p) == "example/plan.json" else b"{}" for p in paths}

        inputs = reader.project_inputs.inputs("example", contents, lambda *_: [])
        key = reader.project_inputs.work_key(inputs)
        work = dict(directory="example", key=key, inputs=dict(inputs))
        jobs = [spec(name, format=6, projectWork=work) for name in (ONE, TWO, THREE)]
        for job in jobs[:2]:
            job["steps"] = [dict(run=f"python3 llm-dlc/tools/project_worker.py example {key}")]
        receipt = b'{"id":"prior"}'
        pin = dict(job="prior", canonicalCommit=A, receiptSha256=hashlib.sha256(receipt).hexdigest())
        jobs[1].update(format=13, resultInputs=[pin], links={"afterBriefs": ["demo"]})
        self.setup = "20261224-120000-setup"
        setup = spec(self.setup, format=9, labels={"early-setup": ["a"*32], "proof-producer": ["run-1"]})
        setup["batch"] = dict(id="batch", row="fixture", work=reader.batch.work_identity(setup))
        jobs.append(setup)
        digest = reader.code_digest(owner)
        refused = {job["id"]: reader.admission_history.decision(
            job, source, digest, "invalid", "missing registered project input: example")
            for job, source in zip(jobs, (A, B))}
        put(owner / "verification/.state/last-admission.json", dict(runner=digest, jobs=refused))

        bodies = {reader.layout.job_rel(job["id"]): json.dumps(job).encode() for job in jobs}
        delivery = dict(schema="durable-brief-delivery/v1", briefId="demo",
                        results=dict(status="completed", resultRevision=A),
                        runs=[dict(phase="domain", status="established", landedRevision=A)])
        page = "<!-- durable-brief:delivery:start -->\n```json\n" + json.dumps(delivery) + (
            "\n```\n<!-- durable-brief:delivery:end -->")

        def git(command, *args, **kwargs):
            output = {"show": page, "log": A, "merge-base": "", "--literal-pathspecs": b"", "ls-tree": "planning/accepted/demo.md"}
            return SimpleNamespace(returncode=0, stdout=output[command])

        def read(p):
            # Supply Git and machine inputs in process. Let committed_jobs resolve the brief.
            p.load_priorities = lambda *_a, **_kw: {}
            p.starting_checkout = lambda: owner
            p.validate = lambda job, _: p.job_problems(job)
            p.show_many = lambda rev, paths, listing=None: bodies if listing is not None else contents(paths)
            p.git = git
            p.fetch_grants = p.fetch_replacements = lambda: []
            return self.reading(root, p)

        with (patch.dict(os.environ, VERIFY_MACHINE_CONFIG="", VERIFY_CONFIG="", VERIFY_REPO_STORE=str(shared),
                         VERIFY_READINESS_DIR=str(root / "readiness")), patch.object(job_report, "Reads") as report,
              patch.object(result_inputs, "Authority") as authority,
              patch.object(result_inputs, "receipt", return_value=("prior", receipt))):
            report.return_value.listing.return_value = dict.fromkeys(bodies, A)
            report.return_value.last_commits.return_value = dict.fromkeys(bodies, (A, "fixture"))
            report.return_value.resolve.return_value = A
            authority.return_value.ref.return_value = A
            authority.return_value.replacements.return_value = {}
            authority.return_value.ancestor.return_value = True
            first = read(reader)
            second = read(observe.pipeline(root))
        return {name for name, _ in first.keys() & second.keys()}

    # guards: esc-acc2a19b75c7409fa28ee403fd4ba9c6 esc-911713ea0451432e88ce514730ddc756 esc-b5d19de31ee5427e90bbad8915b488ca esc-feaa0815dbad42fead3f9d34d14bba13
    def test_the_follower_restarts_for_the_recovery_helpers_that_its_process_keeps(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        retained = self.decisions(root)
        for local, briefing in ((True, False), (False, True)):
            paths = revision._paths(local=local, briefing=briefing, pairs=False)
            self.assertEqual({p for p in retained if p not in paths and str(Path(p).parent) not in paths}, set())

        # Preserve the two original recovery controls. Other readers share neither decision.
        for path in ("jobs/claim_owner.py", "jobs/staged_workspaces.py"):
            kept = retained.intersection(layout.places(path))    # the process has the module, which may have moved, and not its old name
            self.assertTrue(kept, path)
            for pairs in (False, True):
                self.assertEqual(kept.intersection(revision._paths(local=False, briefing=False, pairs=pairs)), set())


if __name__ == "__main__":
    unittest.main()
