"""Disposable accepted publications. No workflow, provider or delivery execution."""
import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import project_pr
import review_observer as observer
import writer_events
from factory.landing.commit_writer import key
from factory_events import Group, digest, job_activity, job_events
from test_factory_events import History
from factory.landing.writer_ledger import fact_document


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

    def test_selector_qualification_requires_the_checked_answer_and_exact_worker(self):
        import claim_events
        from types import SimpleNamespace
        case = SimpleNamespace(source="java/" + self.case, review_pin="7"*64, force={"planSha256": self.pin})
        group = Group(self.history)
        data = dict(claim="q", side="fix", receipt="runs/count/formal-fix.json")
        worker = group.add(case.source, "1"*64, "WorkerOutput",
                           dict(**data, kind="qualified-formal", job="count", planSha256=self.pin))
        batch = dict(selectorCount=1, census=[True])
        checked = dict(**data, selectorQualification=batch, formalConclusion="established")
        attach = lambda answer: claim_events.selector_qualification(group, case, "q", "fix", answer, [(worker, checked)])
        for forged in (dict(checked, selectorQualification=dict(batch, census=[1])),
                       dict(checked, formalConclusion="refuted"), dict(checked, targetQualification={})):
            with self.assertRaises(ValueError):
                attach(forged)
        selector = attach(checked)
        detail = dict(**data, reviewSha256=case.review_pin, planSha256=self.pin, formalConclusion="established",
                      conclusion="established", selectorQualificationSha256=claim_events.key(batch))
        ref = group.add(case.source, "2"*64, "ClaimReviewed", detail, "3"*64, worker, selector)
        group.flush()
        rows = self.history.rows
        self.assertEqual(claim_events.reviewed(rows[ref], rows)["selectorQualification"]["event"], selector)
        self.assertNotIn("census", rows[selector]["data"])
        rows[worker]["data"]["job"] = "other"
        with self.assertRaises(ValueError):
            claim_events.reviewed(rows[ref], rows)

    def test_old_open_worker_fallback_keeps_publication_distinct_from_recheck(self):
        import claim_events
        from factory_events import Java
        case = Java.__new__(Java)
        case.source, case.force, case.review_pin = "java/" + self.case, {"planSha256": self.pin}, "b"*64
        case.finite, case.jobs, case.plan, case.claims = {}, {}, self.plan, {(self.pin, "q"): "3"*32}
        item = dict(claim="q", side="fix", receipt="runs/count/formal-fix.json")
        published = dict(item, kind="qualified-formal", conclusion="open")
        checked = dict(item, kind="formal proof", conclusion="established", formalConclusion="established",
                       selectorQualification={"selectorCount": 1})
        case.report = dict(attempts=[dict(job=self.job, receiptSha256="a"*64)],
                           claims=[dict(id="q", sides={"fix": published})])
        case.read_review = Mock()
        case.execution = Mock(return_value=({("q", "fix", item["receipt"]): [("4"*32, checked)]}, None))
        group = Group(self.history)
        ref, = case.collect(group)
        group.flush()
        rows = self.history.rows
        side = claim_events.reviewed(rows[ref], rows)
        self.assertEqual((side["conclusion"], side["recheck"]["reconstructed"]), ("open", "established"))
        self.assertNotIn("formalConclusion", side)
        self.assertNotIn("selectorQualification", side)
        published["formalConclusion"] = "established"
        with self.assertRaises(ValueError):
            case.collect(group)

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

    def test_publication_before_landing_needs_exact_later_evidence_at_this_cut(self):
        command, landing, publication = self.records()
        records = [command, dict(publication, seq=2), dict(landing, seq=3)]
        group = Group(self.history)
        writer_events.observe_records(group, records)
        group.flush()
        before = dict(self.history.rows)
        self.assertEqual(observer.observe(self.authority, records[:2], self.history)["checked"], 0)
        self.assertEqual(observer.observe(self.authority, records + [landing], self.history)["checked"], 0)
        self.assertEqual(before, self.history.rows)
        self.assertFalse(writer_events.submissions(list(before.values()))[0]["result"]["reviews"])
        self.assertEqual(observer.observe(self.authority, records, self.history)["checked"], 1)
        self.assertEqual(observer.observe(self.authority, records, self.history)["added"], 0)
        attempt, = writer_events.submissions(list(self.history.rows.values()))
        review, = attempt["result"]["reviews"]
        self.assertEqual(review["case"], self.case)
        self.assertEqual(before, {k: self.history.rows[k] for k in before})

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

    def execution_records(self):
        landing = self.records()[1]
        landing["payload"].update(state="accepted", evidence=dict(changedPaths=[self.result]))
        receipt = self.receipts[self.job]["receipt"]
        fact = fact_document(self.repo, "JobReceiptObserved", "job/" + self.job, receipt,
                             dict(job=self.job, revision=self.revision, receipt=receipt))
        records = [landing, dict(id=fact["id"], kind=fact["kind"], payload=fact, seq=3)]
        group = Group(self.history)
        writer_events.observe_records(group, records)
        group.flush()

        def materialize(authority, revision, paths, destination):
            expected = self.receipts[self.job]["source"] if self.case + "/plan.json" in paths else self.revision
            self.assertEqual(expected, revision)
            self.materialize(authority, self.revision, paths, destination)

        self.materialize_mock.side_effect = materialize
        return records

    def test_selected_execution_joins_source_to_collection_before_review(self):
        import execution_observer
        records = self.execution_records()
        report = execution_observer.observe(self.authority, records, self.history, [self.job])
        self.assertEqual((report["checked"], report["skipped"], report["gaps"]), (1, [], []))
        self.assertEqual(execution_observer.observe(self.authority, records, self.history, [self.job])["added"], 0)
        _, jobs = job_activity(list(self.history.rows.values()))
        result, = jobs[0]["results"]
        self.assertEqual(len(result["plans"]), 1)
        self.assertFalse(result.get("judgments"))
        marker, = self.history.read(sources="writer-execution/" + self.repo)
        self.assertEqual(marker["inputs"][-1], result["plans"][0]["execution"])
        self.assertEqual(marker["data"]["sourceCommit"], self.receipts[self.job]["source"])
        self.assertEqual(marker["data"]["revision"], self.revision)
        self.history.rows.clear()
        receipt = json.loads(self.files[self.result])
        receipt["outputs"] = []
        self.files[self.result] = json.dumps(receipt).encode()
        self.receipts[self.job]["receipt"] = digest(self.files[self.result])
        report = execution_observer.observe(self.authority, self.execution_records(), self.history, [self.job])
        self.assertEqual((report["receipts"], report["checked"], report["skipped"][0]["reason"]),
                         (1, 0, "no-execution"))
        kinds = {row["kind"] for row in self.history.rows.values()}
        self.assertTrue({"JobCollected", "CollectedReceiptChecked"} <= kinds)
        self.assertFalse({"PlanRecorded", "ExecutionRecorded", "CollectedExecutionChecked"} & kinds)

    def test_unsupported_execution_route_preserves_only_the_receipt(self):
        import execution_observer
        self.plan["route"] = dict(kind="numbered-target")
        self.pin = self.put("plan.json", self.plan)
        member = self.case + "/runs/count/execution.json"
        execution = json.loads(self.files[member])
        execution["planSha256"] = self.pin
        raw = self.files[member] = json.dumps(execution).encode()
        receipt = json.loads(self.files[self.result])
        output, = [item for item in receipt["outputs"] if item["path"] == member]
        output.update(bytes=len(raw), sha256=digest(raw))
        self.files[self.result] = json.dumps(receipt).encode()
        self.receipts[self.job]["receipt"] = digest(self.files[self.result])
        records = self.execution_records()
        report = execution_observer.observe(self.authority, records, self.history, [self.job])
        self.assertEqual((report["gaps"], report["receipts"], report["checked"]), ([], 1, 0))
        self.assertEqual(report["skipped"][0]["reason"], "unsupported-route")
        kinds = {row["kind"] for row in self.history.rows.values()}
        self.assertTrue({"JobCollected", "CollectedReceiptChecked"} <= kinds)
        self.assertFalse({"PlanRecorded", "ExecutionRecorded", "CollectedExecutionChecked"} & kinds)
        self.assertEqual(execution_observer.observe(self.authority, records, self.history, [self.job])["added"], 0)
        self.files[self.case + "/handoff.json"] += b" "
        changed = execution_observer.observe(self.authority, records, self.history, [self.job])
        self.assertEqual((changed["receipts"], len(changed["gaps"])), (0, 1))

    def test_missing_execution_or_changed_pin_does_not_attach_a_plan(self):
        import execution_observer
        records = self.execution_records()
        before = dict(self.history.rows)
        with self.assertRaises(ValueError):
            execution_observer.observe(self.authority, records, self.history, ["../other"])
        for bad in (self.job, b"count", [123], [{}], None):
            with self.assertRaises(ValueError):
                execution_observer.observe(self.authority, records, self.history, bad)
        for index in (0, 1):
            mismatched = records.copy()
            mismatched[index] = dict(records[index], kind="Other")
            report = execution_observer.observe(self.authority, mismatched, self.history, [self.job])
            self.assertEqual((len(report["gaps"]), report["added"]), (1, 0))
        for job, selected in (("other", records), (self.job, records[1:])):
            report = execution_observer.observe(self.authority, selected, self.history, [job])
            self.assertEqual((len(report["gaps"]), report["added"]), (1, 0))
        self.materialize_mock.assert_not_called()
        for name in (self.result, self.case + "/handoff.json", self.case + "/plan.json",
                     self.case + "/runs/count/execution.json"):
            self.files[name] += b" "
            report = execution_observer.observe(self.authority, records, self.history, [self.job])
            self.assertEqual((report["checked"], len(report["gaps"])), (0, 1))
            self.files[name] = self.files[name][:-1]
        self.assertEqual(self.history.rows, before)
