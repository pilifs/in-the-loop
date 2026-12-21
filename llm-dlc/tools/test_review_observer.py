"""Disposable accepted publications. No workflow, provider or delivery execution."""
import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import project_pr
import review_observer as observer
import writer_events
from commit_writer import key
from factory_events import Group, digest, job_activity, job_events
from test_factory_events import History
from writer_ledger import fact_document


class Reviews(unittest.TestCase):
    def setUp(self):
        self.repo, self.revision = "fixture", "a" * 40
        self.authority = Mock()
        self.authority.baseline.return_value = dict(repository=self.repo)
        self.history = History(Path("unused"))
        self.history.read = lambda *, sources: [r for r in self.history.rows.values() if r["source"] == sources]
        self.files = {}
        pair = dict(url="https://github.com/fixture/project/pull/7", kind="landed", entry="trial",
                    before="1"*40, after="2"*40)
        revs = dict(parent=pair["before"], fix=pair["after"])
        self.case = str(project_pr.folder(pair))

        def put(name, value):
            raw = json.dumps(value).encode()
            self.files[self.case + "/" + name] = raw
            return digest(raw)

        self.registration = put("comparison.json", pair)
        self.plan = dict(schema="project-review-plan/v1", url=pair["url"], revisions=revs,
                         route={"kind": "public-comparison"}, claims=[dict(id="q", statement="sample",
                         domain="one item", role="control", basis="fixture")])
        self.pin = put("plan.json", self.plan)
        handoff = put("handoff.json", dict(url=pair["url"], revisions=revs))
        self.job = "count"
        run = "runs/count/"
        self.files[self.case + "/review.md"] = b"Report"
        runtime = put(run+"runtime.json", {})
        observed = dict(id="q", side="parent", outcome=True)
        put(run+"observations.json", dict(runtimeSha256=runtime, deployments={"pins": {"observations": [observed]}}))
        put(run+"execution.json", dict(schema="project-execution/v1", url=pair["url"], planSha256=self.pin,
                                       job=self.job, handoffSha256=handoff, revisions=revs, observations="observations.json",
                                       classpath={"pins": {}}, rows=[dict(kind="finite", claim="q", side="parent", outcome=True)]))
        spec = dict(id=self.job)
        self.result = "verification/results/count/result.json"
        outputs = [dict(path=k, bytes=len(v), sha256=digest(v)) for k,v in self.files.items() if "/runs/" in k]
        receipt = dict(id=self.job, status="passed", sourceCommit="3"*40, outputs=outputs, startedAt="a",
                       finishedAt="b", fulfillment={"state":"fulfilled"},
                       job=dict(spec=spec, sha256=job_events.spec_digest(spec)))
        raw = self.files[self.result] = json.dumps(receipt).encode()
        self.receipts = {self.job: dict(receipt=digest(raw), source=receipt["sourceCommit"],
                                       outputs={k["path"]: k["sha256"] for k in outputs})}
        observed_answer = dict(claim="q", side="parent", kind="finite original JVM", conclusion="observed only",
                               observation=True, receipt=run+"observations.json")
        self.review = dict(schema="project-pr-review/v1", state="reported", url=pair["url"], revisions=revs,
                           claims=[dict(id="q", sides=dict(parent=observed_answer))],
                           attempts=[dict(job=self.job, receiptSha256=digest(raw), sourceCommit=receipt["sourceCommit"])])
        self.put = put
        self.materialize_mock = self.enterContext(patch.object(observer.writer_outputs, "materialize",
                                                               side_effect=self.materialize))

    def materialize(self, authority, revision, paths, destination):
        self.assertIs(authority, self.authority)
        self.assertEqual(revision, self.revision)
        for name in paths:
            if str(name) in self.files:
                path = destination / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(self.files[str(name)])

    def records(self, batch=False):
        self.put("review.json", self.review)
        owned = {path[len(self.case)+1:]: digest(raw) for path, raw in self.files.items()
                 if path.startswith(self.case+"/") and Path(path).name not in ("comparison.json","plan.json","handoff.json")}
        cause = "b" * 64
        aggregate = "review/" + self.case
        selected = dict(registration=self.registration, digest="c"*64, handler="fixture", plan=self.pin,
                        receipts=list(self.receipts))
        command = dict(kind="PrepareReview", repository=self.repo, id=key([self.repo,"PrepareReview",cause]),
                       command=cause, generation=1, aggregate=aggregate, payload=selected)
        manifest = dict(schema="prepared-project-review/v1", inputSha256=selected["digest"], planRevision=0,
                        assessment=None, registration=self.registration, planSha256=self.pin, case=self.case,
                        files=owned, receipts=self.receipts, handler=selected["handler"])
        member = "review/" + cause
        if batch:
            reviews = {member:key(manifest),"review/"+"d"*64:"f"*64}
            submission = "review-batch/" + key(sorted(reviews))
            evidence = dict(preparedReviews=reviews)
        else:
            submission = member
            evidence = dict(preparedManifest=key(manifest))
        landing = dict(kind="CommitLanded", id="landed", repository=self.repo, submission=submission, evidence=evidence,
                       attempt="try", before="c"*40, after=self.revision, candidate=self.revision, tree="e"*40)
        publication = fact_document(self.repo, "ViewPublished", aggregate, cause, dict(
            revision=self.revision, registration=self.registration, input=selected["digest"], handler=selected["handler"],
            receipts=self.receipts, submission=submission, files=owned, generation=1))
        return [dict(seq=i, id=p["id"], kind=p["kind"], payload=p)
                for i,p in enumerate([command, landing, publication],1)]

    def test_exact_case_in_review_batch_is_enriched_once(self):
        records = self.records(batch=True)
        group = Group(self.history)
        writer_events.observe_records(group,records)
        group.flush()
        answer = observer.observe(self.authority, records, self.history)
        self.assertEqual(answer["gaps"], [])
        self.assertEqual((answer["checked"],answer["java"]), (1,1))
        marker, = self.history.read(sources="writer-review/" + self.repo)
        self.assertEqual(marker["data"]["judgmentCount"], 1)
        rows = list(self.history.rows.values())
        _, jobs = job_activity(rows)
        result, = jobs[0]["results"]
        self.assertEqual(result["acceptedReviews"][0]["judgments"], marker["inputs"][1:])
        self.materialize_mock.reset_mock()
        self.assertEqual(observer.observe(self.authority, records, self.history)["added"], 0)
        self.materialize_mock.assert_not_called()

    def test_wrong_source_command_approval_or_receipt_is_a_gap_without_partial_writes(self):
        for section, field in ((0,"generation"),(1,"after"),(2,"input"),(2,"registration"),(2,"revision")):
            records = self.records()
            records[section]["payload"][field] = "stale"
            report = observer.observe(self.authority, records, self.history)
            self.assertEqual((len(report["gaps"]),report["added"]), (1,0))
        records = self.records()
        self.files[self.result] += b" "
        self.assertEqual(observer.observe(self.authority, records,self.history)["checked"], 0)
        self.files[self.result] = self.files[self.result][:-1]
        self.receipts[self.job]["source"] = "a"*40
        report = observer.observe(self.authority, self.records(), self.history)
        self.assertEqual(report["checked"], 0)
        self.assertFalse(self.history.rows)

    def test_damaged_member_or_invalid_judgment_never_appends(self):
        records = self.records()
        self.files[self.case + "/review.json"] += b" "
        self.assertEqual(observer.observe(self.authority,records,self.history)["checked"], 0)
        self.review["claims"][0]["sides"]["parent"]["conclusion"] = "established"
        self.assertEqual(observer.observe(self.authority,self.records(),self.history)["checked"], 0)
        self.assertFalse(self.history.rows)

    def test_unsupported_route_records_only_checked_pins(self):
        self.plan["route"] = {"kind":"numbered-target"}
        self.pin = self.put("plan.json", self.plan)
        report = observer.observe(self.authority, self.records(), self.history)
        self.assertEqual((report["checked"],report["skipped"],report["java"]), (1,1,0))
        marker, = self.history.rows.values()
        self.assertEqual(marker["data"]["projection"], "pins-only")
        self.assertEqual(report["skips"][0]["reason"], "unsupported-route")
        self.assertEqual(len(marker["inputs"]), 1)

    def test_unsafe_or_competing_inputs_and_missing_approval_never_fall_back(self):
        records = self.records()
        for missing in (0, 1):
            report = observer.observe(self.authority, records[:missing] + records[missing+1:], self.history)
            self.assertEqual(report["gaps"][0]["stage"], "writer-pins")
        records[2]["payload"]["files"]["../sibling"] = "c" * 64
        self.assertEqual(observer.observe(self.authority, records, self.history)["checked"], 0)
        self.materialize_mock.assert_not_called()
        alias = "verification/results/undated/count/result.json"
        self.files[alias] = b"damaged"
        self.assertEqual(observer.observe(self.authority, self.records(), self.history)["checked"], 0)
        del self.files[alias]
        self.receipts[self.job]["outputs"][self.case + "/runs/count/runtime.json"] = "f" * 64
        self.assertEqual(observer.observe(self.authority, self.records(), self.history)["checked"], 0)
        self.assertFalse(self.history.rows)
