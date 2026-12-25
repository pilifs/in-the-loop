"""Optional submission observations, with real publication into a disposable folder."""
from contextlib import redirect_stderr
from copy import deepcopy
from io import StringIO
import json
import os
import sys
from unittest import mock

from test_batch import Batches, batch, pipeline
from batch_observation import Invocation, Observation
import job_events
import factory_launch
from itl_events import LaunchUnavailable, identity


class Submissions(Batches):
    def setUp(self):
        super().setUp()
        self.manifest["rows"] = self.manifest["rows"][:2]
        self.enterContext(mock.patch.dict(os.environ, ITL_EVENT_CLI="/unused", ITL_EVENT_ATTEMPTS="1",
                                          ITL_EVENT_ATTEMPT_ROSTER="/unused", ITL_EVENT_REQUEST="repeat",
                                          ITL_EVENT_INVOCATION="local", ITL_EVENT_INPUT="context", ITL_EVENT_START="",
                                          VERIFY_CGROUP_FILE=os.devnull))
        self.roster = mock.Mock()
        self.enterContext(mock.patch.dict(sys.modules, attempt_roster=self.roster))
        self.history = mock.Mock()
        self.groups, self.stored, self.moments = [], {}, []
        self.history.append.side_effect = self.save
        self.history.lookup.side_effect = lambda ids: {k: self.stored[k] for k in ids if k in self.stored}
        self.enterContext(mock.patch.object(job_events, "destination", return_value=self.history))
        self.enterContext(mock.patch.object(pipeline, "load_config", return_value={"runner": {"state_dir": self.root}}))
        self.enterContext(mock.patch.object(pipeline, "job_moment"))
        self.enterContext(mock.patch.object(pipeline, "print", create=True))
        self.enterContext(mock.patch.object(pipeline, "register_storage_needs"))
        self.enterContext(mock.patch.object(pipeline, "now", return_value=pipeline.now()))
        estimate = dict(cpus=1, memoryEstimate=1024, durationEstimate=1, memoryLimit=2048, timeout=2, cannotRun=[])
        self.enterContext(mock.patch.object(pipeline, "plan", return_value=estimate))

    def save(self, rows):
        saved = [dict(r, id=identity(r["source"], r["key"])) for r in rows]
        self.stored.update((r["id"], deepcopy(r)) for r in saved)
        self.groups.append(saved)
        self.moments.append((len(self.job_files()), (self.root / "verification/.state").exists()))
        return [r["id"] for r in saved]

    def submit(self, *args):
        return pipeline.main(["submit", "--purpose", "build", "--title", "Count", "--run", "true",
                              "--description", "Unrelated description", "--session", "private-actor", *args])

    def test_direct_write_reuse_and_resubmit_follow_their_own_start(self):
        self.submit()
        self.submit()
        name = self.groups[0][0]["data"]["job"]
        pipeline.main(["resubmit", name, "--memory", "512M"])
        self.assertEqual(self.moments[0], (0, False))
        self.assertEqual([n for n, _ in self.moments], [0, 1, 1, 1, 1, 2])
        self.assertEqual(self.roster.record.call_count, 3)
        for (start,), (request, result), operation in zip(self.groups[::2], self.groups[1::2],
                                                          ["submit", "submit", "resubmit"], strict=True):
            self.assertEqual((start["source"], start["kind"]), ("job-attempts/direct", "JobSubmissionAttempted"))
            self.assertEqual(start["data"]["operation"], operation)
            self.assertEqual(start["data"]["attempt"], request["data"]["attempt"])
            self.assertEqual(start["inputs"], ["local", "context"])
            self.assertEqual(request["inputs"], [start["id"], "local", "context"])
            self.assertEqual(result["inputs"], [request["id"]])
            self.assertEqual(request["data"]["request"], "repeat")
        self.assertEqual(len({r[0]["key"] for r in self.groups[::2]}), 3)
        self.assertEqual([g[1]["data"]["file_action"] for g in self.groups[1::2]], ["write", "reuse", "resubmit"])
        self.assertNotIn("private-actor", json.dumps(self.groups))
        self.assertNotIn("Unrelated description", json.dumps(self.groups))

    def test_resolution_observes_the_stored_specification_only_for_new_work(self):
        from types import SimpleNamespace
        task = dict(task=dict(name="offline"))
        key = pipeline.readiness.key(task)
        given = [dict(job="earlier", canonicalCommit="a" * 40, receiptSha256="b" * 64)]
        view = dict(jobs=[dict(id="consumer", state="waiting", resultInputs=given)], snapshot=dict(queueHeads=[]),
                    readiness=[dict(key=key, wantedBy=["consumer"], unanswered=True, state="waiting", resolvers=[])])
        args = SimpleNamespace(keys=[], dry_run=True, json=True)
        with (mock.patch.object(pipeline, "view_of", return_value=view),
              mock.patch.object(pipeline, "request_operation", return_value=task),
              mock.patch.object(pipeline, "submitted_by", return_value=dict(at="2026-12-15T01:00:00Z")),
              mock.patch.object(pipeline, "sources_not_allowed", return_value=[])):
            self.assertEqual(pipeline.cmd_resolve(args), 0)
            preview = json.loads(pipeline.print.call_args.args[0])
            self.assertTrue(preview["dryRun"])
            self.assertEqual(preview["written"][0]["key"], key)
            args.json = False
            pipeline.print.reset_mock()
            self.assertEqual(pipeline.cmd_resolve(args), 0)
            pipeline.print.assert_called_once()
            self.assertTrue(pipeline.print.call_args.args[0].startswith("would write "))
            self.assertFalse(self.job_files())
            self.assertFalse(self.groups)
            args.dry_run = False
            args.json = True
            self.assertEqual(pipeline.cmd_resolve(args), 0)
            self.assertFalse(json.loads(pipeline.print.call_args.args[0])["dryRun"])
            name, = self.job_files()
            stored = json.loads((self.root / name).read_bytes())
            self.assertEqual(stored["resultInputs"], given, "the task may read the results its requester was given")
            view["jobs"].append(dict(id=stored["id"], state="uncommitted", path=name))
            self.assertEqual(pipeline.cmd_resolve(args), 0)
        (start,), (request, result) = self.groups
        self.assertEqual(self.roster.record.call_count, 1)
        self.assertEqual([n for n, _ in self.moments], [0, 1])
        self.assertEqual(start["data"]["requestedSpec"], job_events.spec_digest(stored))
        self.assertEqual(request["inputs"], [start["id"], "local", "context"])
        self.assertEqual(result["data"]["returned"]["job"], stored["id"])
        self.assertEqual(result["data"]["spec"], job_events.spec_digest(stored))
        self.assertEqual(result["data"]["file_action"], "write")

    def test_a_shared_resolution_uses_only_the_selected_requesters_inputs(self):
        from types import SimpleNamespace
        task = dict(task=dict(name="offline"))
        key = pipeline.readiness.key(task)
        given = [dict(job="earlier", canonicalCommit="a" * 40, receiptSha256="b" * 64)]
        jobs = [dict(id=name, source="c" * 40, state="waiting", labels={"proof-producer": [name]}) for name in ("first", "second")]
        jobs[0]["resultInputs"] = given
        wanted = [job["id"] for job in jobs]
        view = dict(jobs=jobs, snapshot=dict(queueHeads=[]), idle=True,
                    readiness=[dict(key=key, wantedBy=wanted, unanswered=True, state="waiting", resolvers=[])])
        keeper = pipeline.sha256(json.dumps({key: wanted}, sort_keys=True).encode())
        args = SimpleNamespace(keys=[key], dry_run=False, json=True, keeper=keeper, again=False)
        with (mock.patch.object(pipeline, "view_of", return_value=view),
              mock.patch.object(pipeline, "request_operation", return_value=task),
              mock.patch.object(pipeline, "show", return_value=json.dumps(task)),
              mock.patch.object(pipeline, "submitted_by", return_value=dict(at="2026-12-15T01:00:00Z")),
              mock.patch.object(pipeline, "sources_not_allowed", return_value=[])):
            self.assertEqual(pipeline.cmd_resolve(args), 0)
        name, = self.job_files()
        stored = json.loads((self.root / name).read_bytes())
        self.assertEqual(stored["labels"]["proof-producer"], ["second"])
        self.assertNotIn("resultInputs", stored)

    def test_interrupted_map_publication_keeps_only_a_start_then_retry_reuses_the_files(self):
        first = Observation(Invocation("request", "one"))
        with mock.patch.object(batch, "save_view", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            batch.submit(self.manifest, pipeline, observation=first)
        self.assertEqual(self.moments, [(0, False)])
        self.assertIsNone(first.map_action)
        self.assertEqual(len(self.job_files()), 2)
        retry = Observation(Invocation("request", "two"))
        batch.submit(self.manifest, pipeline, observation=retry)
        (lost,), (start,), (request, a, b) = self.groups
        self.assertEqual((lost["key"], start["key"], request["key"]), ("one", "two", "two"))
        self.assertEqual(start["kind"], "BatchSubmissionAttempted")
        self.assertEqual(start["data"], dict(attempt="two", batch=retry.batch, rows=2, manifest=retry.manifest))
        self.assertEqual(request["inputs"], [start["id"], "context"])
        self.assertEqual([a["data"]["file_action"], b["data"]["file_action"]], ["reuse", "reuse"])
        self.assertNotIn("fan-out tests", json.dumps(self.groups))

    def test_direct_preserves_result_pins_and_only_prior_resolution_citations(self):
        pin = dict(job="producer", canonicalCommit="a"*40, receiptSha256="b"*64)
        spec = dict(id="consumer", resultInputs=[dict(pin, review=dict(private=True))])
        attempt = job_events.prepare(self.root, job=spec)
        job_events.direct(self.root, spec, "write", "work", attempt=attempt)
        (start,), (request, result) = self.groups
        raw = json.dumps(dict(id=spec["id"], job=dict(spec=spec, sha256=job_events.spec_digest(spec)),
                              status="passed", startedAt="a", finishedAt="b", sourceCommit="c"*40)).encode()
        receipt = list(job_events.receipt_events(spec["id"], raw))
        earlier = dict(receipt[0], inputs=[result["id"]])
        collector = self.save([earlier, *receipt[1:]])[0]
        self.assertEqual(job_events.keep_request_inputs(self.history, receipt), [earlier, *receipt[1:]])
        group, = job_events.progress(self.stored.values())
        resolution, = group["requests"]
        self.assertEqual(resolution["requestedResultInputs"], [dict(pin, result=None)])
        self.assertEqual(resolution["results"], [collector])
        self.assertNotIn("private", json.dumps(self.groups))
        for ref in (start["id"], request["id"]):
            self.stored[collector]["inputs"] = [ref]
            self.assertEqual(job_events.keep_request_inputs(self.history, receipt), receipt)

    def test_lean_submission_uses_the_same_batch_observer(self):
        import lean
        with (mock.patch.object(lean, "manifest", return_value=self.manifest),
              mock.patch.object(lean, "print", create=True),
              mock.patch.object(sys, "argv", ["lean.py", "submit", str(self.root / "plan")])):
            lean.main()
        (start,), (request, *resolved) = self.groups
        self.assertEqual((start["kind"], request["kind"]), ("BatchSubmissionAttempted", "BatchSubmitted"))
        self.assertEqual(start["data"]["rows"], len(resolved))
        self.assertEqual(request["inputs"], [start["id"], "local", "context"])

    def test_manifest_preview_labels_the_count_and_keeps_the_row_actions(self):
        manifest = self.root / "manifest.json"
        manifest.write_text(json.dumps(self.manifest))
        args = ["submit", "--manifest", str(manifest), "--dry-run"]
        self.assertEqual(pipeline.main(args), 0)
        self.assertIn("would write 2 new job(s)", pipeline.print.call_args.args[0])
        self.assertEqual(pipeline.main([*args, "--json"]), 0)
        preview = json.loads(pipeline.print.call_args.args[0])
        self.assertTrue(preview["dryRun"])
        self.assertEqual([row["did"] for row in preview["rows"]], ["written", "written"])
        self.assertEqual(self.job_files(), [])
        self.assertFalse((self.root / preview["map"]).exists())
        self.assertFalse(self.groups)

    def test_dry_run_validation_failure_and_disabled_settings_do_not_record_attempts(self):
        seen = Observation(Invocation("request", "trial"))
        batch.submit(self.manifest, pipeline, dry_run=True, observation=seen)
        self.assertIsNone(seen.batch)
        self.submit("--dry-run")
        with self.assertRaises(batch.Problem):
            batch.submit(dict(self.manifest, rows=[]), pipeline)
        with mock.patch.dict(os.environ, ITL_EVENT_CLI=""):
            batch.submit(self.manifest, pipeline)
        self.assertEqual(self.groups, [])
        for setting in ("", "0", "yes"):
            with mock.patch.dict(os.environ, ITL_EVENT_ATTEMPTS=setting):
                self.submit()
        self.assertEqual([r[0]["kind"] for r in self.groups], ["JobSubmitted"] * 3)
        self.roster.record.assert_not_called()

    def test_lost_reply_checks_every_row_and_never_repeats_an_append(self):
        def uncertain(rows):
            self.save(rows)
            raise TimeoutError("private response")
        self.history.append.side_effect = uncertain
        with redirect_stderr(StringIO()) as errors:
            batch.submit(self.manifest, pipeline)
        self.assertEqual(errors.getvalue(), "")
        self.assertEqual(self.history.lookup.call_count, 2)
        self.assertEqual(self.history.append.call_count, 2)
        self.assertEqual(self.groups[1][0]["inputs"][0], self.groups[0][0]["id"])
        self.assertEqual(len(self.job_files()), 2)

    def test_wrong_readback_and_inaccessible_roster_leave_the_native_result_authoritative(self):
        def uncertain(rows):
            ids = self.save(rows)
            if rows[0]["kind"] == "JobSubmissionAttempted":
                self.stored[ids[0]]["inputs"] = []
            else:
                self.stored[ids[-1]]["data"]["file_action"] = "different"
            raise TimeoutError("private response")
        self.roster.record.side_effect = OSError("private path")
        self.history.append.side_effect = uncertain
        with redirect_stderr(StringIO()) as errors:
            self.assertEqual(self.submit(), 0)
        self.assertEqual(len(self.job_files()), 1)
        self.assertEqual(self.history.lookup.call_count, 2)
        self.assertEqual(self.history.append.call_count, 2)
        (start,), (request, _) = self.groups
        self.assertEqual(start["key"], request["key"])
        self.assertEqual(request["inputs"], ["local", "context"])
        self.assertIn("roster gap", errors.getvalue())
        self.assertEqual(start["data"]["rosterError"], "unconfirmed")
        self.assertNotIn("private", errors.getvalue())
        import job_attempt_events
        for damaged in ({"id": start["id"]}, ["bad"], {}, None):
            self.assertFalse(job_attempt_events._matches({start["id"]: damaged}, [start]))

    def test_denied_roster_does_not_block_the_job_or_its_journal(self):
        import errno
        self.roster.record.side_effect = OSError(errno.EROFS, "private path")
        with redirect_stderr(StringIO()) as errors:
            batch.submit(self.manifest, pipeline)
        (start,), (request, a, b) = self.groups
        self.assertEqual(len(self.job_files()), 2)
        self.assertEqual(start["data"]["rosterError"], "denied")
        self.assertEqual(request["inputs"][0], start["id"])
        self.assertEqual([r["data"]["file_action"] for r in (a, b)], ["write", "write"])
        self.assertNotIn("private path", errors.getvalue() + json.dumps(self.groups))

    def test_known_foreign_launch_refusal_drops_ambient_context_on_both_groups(self):
        foreign = mock.Mock()
        foreign.append.side_effect = LaunchUnavailable()
        with mock.patch.object(factory_launch, "guarded", return_value=foreign), redirect_stderr(StringIO()):
            batch.submit(self.manifest, pipeline)
        (start, start_gap), (request, a, b, request_gap) = self.groups
        self.assertEqual(start["inputs"], [])
        self.assertEqual(request["inputs"], [start["id"]])
        self.assertEqual([start_gap["kind"], request_gap["kind"]], ["LaunchUnconfirmed"] * 2)
        self.assertEqual(start_gap["inputs"], [start["id"]])
        self.assertEqual(request_gap["inputs"], [request["id"]])
