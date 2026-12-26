"""The public publisher stages all members of a review before making them visible."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import project_pr
import project_review
import review_preparation
from project_evidence import JobOutput, write


class ReviewPreparation(unittest.TestCase):
    def test_retained_receipt_can_only_grade_its_original_registered_scope(self):
        from project_evidence import retained_registration
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pair = {"url": "https://github.com/fixture/project/pull/7", "before": "a" * 40,
                    "after": "b" * 40, "kind": "landed", "entry": "recovery", "assessment": "recovery"}
            original = {**pair, "entry": "first", "assessment": "first"}
            source = project_pr.folder(original)
            plan = {"assessment": "first", "route": {"kind": "public-comparison"},
                    "claims": [{"id": "q", "control": "preservation"}]}
            comparison = source / "comparison.json"
            registered = source / "plan-revisions/1.plan.json"
            write(root / comparison, original)
            write(root / registered, plan)
            pin = {"assessment": "first", "revision": 1, "comparison": str(comparison), "plan": str(registered),
                   "planSha256": review_preparation.sha(root / registered), "job": "20261207-000000-fixture",
                   "receiptSha256": "c" * 64}
            successor = {**plan, "assessment": "recovery", "retainedAttempt": pin}
            self.assertEqual(retained_registration(root, pair, successor), (source, "first"))
            with self.assertRaisesRegex(project_pr.Problem, "claim scope"):
                retained_registration(root, pair, {**successor, "claims": [{"id": "q", "control": "changed"}]})
            for altered in ({"assessment": "recovery"}, {"plan": str(comparison)}, {"planSha256": "d" * 64}):
                with self.subTest(altered=altered), self.assertRaises(project_pr.Problem):
                    retained_registration(root, pair, {**successor, "retainedAttempt": {**pin, **altered}})
            member = Path("runs") / pin["job"] / "observations.json"
            self.assertEqual(review_preparation.delivered_run_member(pair, successor, pin["job"], source / member),
                             project_pr.folder(pair) / member)
            self.assertIsNone(review_preparation.delivered_run_member(pair, successor, "different", source / member))

    def test_key_only_reassessment_freezes_the_original_resolver_and_reopens_legacy_inputs(self):
        import shutil
        import writer_reviews
        from factory.landing.commit_writer import WriterError

        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        root, key, job = tmp / "repo", "1" * 64, "20261207-000000-resolver"
        pair = {"url": "https://github.com/fixture/project/pull/7", "entry": "again",
                "assessment": "again", "before": "a"*40, "after": "b"*40, "setup": {"case": "sample"}}
        case = project_pr.folder(pair)
        original = case.parents[1]
        revisions = {"parent": pair["before"], "fix": pair["after"]}
        path = "verification/readiness/receipts/" + key + ".json"
        plan = {"url": pair["url"], "revisions": revisions, "registeredResolution": {"key": key},
                "route": {"runtimeReceipt": key}, "assessment": "again"}
        receipt = {"key": key, "level": "builds", "state": "ready", "bundle": {"digest": "c"*64},
                   "rounds": [{"result": "passed"}], "operation": {"describes": {"case": "sample", "revisions": revisions}},
                   "lock": "locked", "offline": {"outputs": ["library"]}, "resolvedBy": {"job": job}}
        write(root / path, receipt)
        extra = {"key": key, "job": job, "receipt": path, "sha256": review_preparation.sha(root / path)}
        resolver = root / "verification/results/2026/12/07" / job / "result.json"
        write(resolver, {"id": job, "sourceCommit": "d"*40, "status": "passed",
                         "outputs": [{"path": path, "sha256": extra["sha256"], "bytes": (root / path).stat().st_size}]})
        prior_plan = {"url": pair["url"], "revisions": revisions, "route": {"runtimeReceipt": extra}}
        write(root / original / "plan.json", prior_plan)
        projection = project_review._runtime_projection(root, pair, prior_plan, {"jobs": []})
        write(root / original / "runtime-setup.json", projection)
        write(root / case / "runtime-setup.json", projection)
        write(root / case / "comparison.json", pair)
        write(root / case / "plan.json", plan)
        write(root / case / "handoff.json", {"runtime": path})
        old = review_preparation.freeze(root, pair, {"jobs": []}, tmp / "old", legacy_runtime=True)
        snap = writer_reviews.read(old / "input.json")
        self.assertNotIn(job, snap["receipts"])

        def materialize(authority, rev, paths, dest):
            self.assertEqual(rev, "original-source")
            for rel in paths:
                src = root / rel
                if src.is_dir():
                    shutil.copytree(src, dest / rel)
                elif src.is_file():
                    (dest / rel).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(src, dest / rel)

        with mock.patch.object(writer_reviews.writer_outputs, "materialize", materialize):
            restored = writer_reviews._recover_runtime(None, "original-source", snap, plan, tmp / "restore")
            self.assertEqual(project_review._runtime_projection(restored, pair, plan, snap["view"]), projection)
            with self.assertRaisesRegex(WriterError, "not bound"):
                writer_reviews._recover_runtime(None, "original-source", dict(snap, externalInputs={}), plan, tmp / "missing")
            with self.assertRaisesRegex(WriterError, "not bound"):
                writer_reviews._recover_runtime(None, "original-source", dict(snap, files={}), plan, tmp / "unbound")
            self.assertEqual(writer_reviews.read(old / "input.json"), snap)
        fresh = review_preparation.freeze(root, pair, {"jobs": []}, tmp / "fresh")
        new = writer_reviews.read(fresh / "input.json")
        self.assertIsNone(writer_reviews._recover_runtime(None, "unused", new, plan, tmp / "unused"))
        self.assertEqual(new["plan"], snap["plan"])
        self.assertEqual(new["receipts"][job]["receipt"], projection["jobReceiptSha256"])
        self.assertEqual(new["receipts"][job]["outputs"][path], extra["sha256"])
        with self.assertRaisesRegex(project_pr.Problem, "registered resolution"):
            project_review._runtime_projection(root, pair, dict(plan, registeredResolution={"key": "0"*64}), snap["view"])
        with self.assertRaisesRegex(project_pr.Problem, "qualify"):
            project_review._runtime_projection(root, dict(pair, setup={"case": "other"}), plan, snap["view"])
        write(root / original / "runtime-setup.json", dict(projection, outputs=["different"]))
        with self.assertRaisesRegex(project_pr.Problem, "projection"):
            project_review._runtime_projection(root, pair, plan, snap["view"])
        resolver.unlink()
        (root / path).unlink()
        self.assertEqual(project_review._runtime_projection(fresh / "tree", pair, plan, new["view"]), projection)
        prior_bytes = json.dumps(dict(reversed(list(projection.items())))).encode()
        record = tmp / "existing.json"
        record.write_bytes(prior_bytes)
        project_review._write_review_record(record, projection)
        self.assertEqual(record.read_bytes(), prior_bytes)

    # guards: esc-31335f812ab343af99b14951de760b34
    def test_queued_null_then_collected_receipt_and_retried_private_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            scratch = Path(tmp)
            repo = scratch / "repo"
            pair = {"url": "https://github.com/fixture/project/pull/1", "before": "a" * 40, "after": "b" * 40,
                    "entry": "fixture-review", "kind": "submitted", "compare": "fixture comparison",
                    "submittedHead": "b" * 40, "targetTip": "a" * 40, "submittedAt": "2026-12-07T00:00:00Z"}
            rel = project_pr.folder(pair)
            case = repo / rel
            supporting = "verification/fixtures/standalone-observation.json"
            plan = {"schema": "project-review-plan/v1", "url": pair["url"], "summary": "One registered open claim",
                    "revisions": {"parent": pair["before"], "fix": pair["after"]},
                    "supportingReceipt": supporting,
                    "claims": [{"id": "Q", "statement": "Observe the original", "role": "Control",
                                "basis": "Independent fixture", "domain": "one sample"}]}
            job = "20261207-000000-fixture"
            write(case / "comparison.json", pair)
            write(case / "plan.json", plan)
            write(repo / "verification/batches/fixture-review-proof.json", {"rows": {"review": {"history": [{"job": job}]}}})
            def explained(review, text, reason):
                claim, = review["claims"]
                for side in ("parent", "fix"):
                    self.assertEqual(claim["sides"][side], {"kind": "open", "conclusion": "open", "blocker": reason})
                    self.assertIn(f"- **{side}** · open · open. {reason}", text)

            waiting = "awaiting a collected job receipt"
            view = {"jobs": [{"id": job, "state": "queued"}]}
            for fields, reason in (({}, waiting), ({"why": "waiting for a worker"}, "waiting for a worker")):
                view["jobs"][0].update(fields)
                queued = project_review.collect(repo, pair, view)
                self.assertEqual(queued["state"], "waiting for jobs")
                self.assertEqual(queued["attempts"], [{"job": job, "state": "queued", "blocker": reason}])
                explained(queued, project_review.render(queued, case), reason)
            view["jobs"][0]["why"] = None
            pending = project_review.publish(repo, pair, view)
            self.assertEqual(pending["state"], "waiting for jobs")
            self.assertEqual(pending["attempts"], [{"job": job, "state": "queued", "blocker": waiting}])
            explained(pending, (case / "review.md").read_text(), waiting)
            previous = review_preparation.files(case)
            collected = repo / "verification/results/2026/12/07" / job
            name = (rel / "runs" / job / "sample.txt").as_posix()
            member = collected / "outputs" / name
            member.parent.mkdir(parents=True)
            member.write_bytes(b"sample")
            digest = hashlib.sha256(member.read_bytes()).hexdigest()
            external = collected / "outputs" / supporting
            external.parent.mkdir(parents=True)
            external.write_bytes(b"{}")
            write(collected / "result.json", {"id": job, "status": "passed", "sourceCommit": pair["after"],
                  "finishedAt": "2026-12-07T00:01:00Z", "job": {"path": "verification/jobs/sample.json", "spec": {}},
                  "outputs": [{"path": name, "bytes": 6, "sha256": digest},
                              {"path": supporting, "bytes": 2, "sha256": review_preparation.sha(external)}]})
            view["jobs"][0].update(state="collected", result={"where": "collected"})
            frozen = review_preparation.freeze(repo, pair, view, scratch / "frozen")
            external.unlink()
            self.assertEqual(JobOutput(frozen / "tree", job).output(supporting), b"{}")
            candidate = scratch / "retry"
            def stop_after_json(*_):
                self.assertTrue((candidate / rel / "review.json").is_file())
                raise RuntimeError("presentation")
            with mock.patch.object(project_review, "render", side_effect=stop_after_json):
                with self.assertRaisesRegex(RuntimeError, "presentation"):
                    review_preparation.prepare(frozen, candidate)
            self.assertFalse(candidate.exists())
            self.assertEqual(review_preparation.files(case), previous)
            review, manifest = review_preparation.prepare(frozen, candidate)
            review_preparation.install(repo, pair, candidate, manifest)
            self.assertEqual((repo / name).read_bytes(), b"sample")
            self.assertEqual(json.loads((case / "review.json").read_bytes()), review)
            attempt, = review["attempts"]
            self.assertEqual(attempt["receiptSha256"], review_preparation.sha(collected / "result.json"))
            self.assertEqual(attempt["blocker"], "the job produced no execution record")
            self.assertEqual((review["state"], attempt["job"], attempt["state"], attempt["status"]),
                             ("reported", job, "collected", "passed"))
            text = (case / "review.md").read_text()
            self.assertNotIn(waiting, text)
            explained(review, text, "the job produced no execution record")


if __name__ == "__main__":
    unittest.main()
