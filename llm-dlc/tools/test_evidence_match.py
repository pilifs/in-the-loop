"""Synthetic independent call records and actual factory event projections."""
from copy import deepcopy
import json
import unittest

import evidence_match
from factory_events import Group, identity, job_events


def rows(group):
    return [dict(r, id=identity(r["source"], r["key"])) for r in group.rows]


def receipt(name, attempt="run", batch=None):
    spec = dict(id=name, batch=batch)
    pin = job_events.spec_digest(spec)
    receipt = dict(id=name, status="passed", job=dict(spec=spec, sha256=pin),
                   sourceCommit="a" * 40, attempt=dict(id=attempt), startedAt="b", finishedAt="c",
                   timing=dict(queue=dict(admittedAt="a")), collected=dict(at="d"))
    group = Group(None)
    group.rows.extend(job_events.receipt_events(name, json.dumps(receipt).encode()))
    data = group.rows[1]["data"]
    return dict(ref=attempt, job=name, spec=pin, receipt=data["receiptSha256"],
                sourceCommit=receipt["sourceCommit"], batch=batch, attempt=receipt["attempt"]), rows(group)


def direct(attempt, spec, action, *, turn=True, job="new"):
    group = Group(None)
    inputs = []
    if turn:
        inputs.append(group.add("agent-client/codex", attempt, "ContextSelected",
                                dict(session="s", invocation="i", attempt=attempt), "i"))
    source = "jobs/direct"
    request = group.add(source, attempt, "JobSubmitted",
                        dict(request="logical", attempt=attempt, job=job, work=None), *inputs)
    group.add(source, attempt + "/result", "JobResolved",
              dict(returned=dict(job=job, work=None), file_action=action, spec=spec), request)
    return rows(group)


class Reconciliation(unittest.TestCase):
    def setUp(self):
        result, self.collector = receipt("new")
        self.spec = result["spec"]
        self.write = direct("first", self.spec, "write")
        self.reuse = direct("second", self.spec, "reuse")
        self.native = dict(calls=[dict(ref=name, attempt=name, route="direct", job="new", stream="worker", due=True)
                                  for name in ("first", "second")],
                           jobs=[dict(ref="file", job="new", spec=self.spec)], results=[result], exhaustive=True)
        self.gaps = []

    def read(self, worker, **extra):
        streams = dict(worker=worker, collector=self.collector, **extra)
        before = deepcopy((streams, self.native))
        actual = evidence_match.reconcile(streams, self.native, lambda s, r: self.gaps.append((s, r["id"])))
        self.assertEqual(before, (streams, self.native))
        return actual

    def test_roster_survives_omission_of_one_or_both_attempts(self):
        for count, rows in enumerate((self.write + self.reuse, self.reuse, [])):
            report = self.read(rows)
            counts = report["counts"]
            self.assertEqual((counts["knownCalls"], counts["totalCalls"], counts["missingCalls"],
                              counts["matchedCalls"], counts["jobs"], counts["results"]),
                             (2, 2, count, 2-count, 1, 1))
            self.assertEqual(report["results"][0]["origin"], "unknown" if count else "attributed")
            self.assertFalse(self.gaps)
        self.native = dict(results=self.native["results"])
        summary = self.read([])["counts"]
        self.assertIsNone(summary["totalCalls"])
        self.assertEqual(summary["missingCalls"], 0)
        self.assertEqual(summary["resultsWithoutRequester"], 1)

    def test_independent_stream_cutoffs_and_competing_writes(self):
        report = self.read(self.write, other=self.write, also=self.collector)
        result, = report["results"]
        self.assertEqual(result["origin"], "ambiguous")
        self.assertEqual([r["stream"] for r in result["requesters"]], ["worker", "other"])
        self.assertEqual(len(result["observed"]), 2)
        self.assertEqual(report["counts"]["observedResults"], 1)
        self.native["calls"][0]["due"] = False
        self.native["calls"][1]["stream"] = "absent"
        report = self.read([], other=self.write + self.reuse)
        self.assertEqual([r["state"] for r in report["calls"]], ["unknown", "unavailable"])
        self.assertEqual(report["counts"]["missingCalls"], 0)

    def test_missing_or_invalid_resolution_keeps_submission_and_unrelated_results(self):
        self.write[-1]["data"].pop("returned")
        self.reuse[-1]["data"]["spec"] = "b" * 64
        _, other = receipt("other")
        report = self.read(self.write + self.reuse, other=other)
        self.assertEqual(self.gaps, [("worker", self.write[-1]["id"])])
        self.assertEqual(report["counts"]["unresolvedCalls"], 1)
        self.assertEqual(report["counts"]["matchedCalls"], 2)
        self.assertEqual(report["counts"]["observedResults"], 2)
        self.assertFalse(report["results"][0]["requesters"])
        self.assertIn(("resolution", "conflict"), [(f["unit"], f["reason"]) for f in report["findings"]])
        self.collector[1]["data"]["receiptSha256"] = "e" * 64
        with self.assertRaisesRegex(ValueError, "receipt pin"):
            self.read([])

    def test_admission_is_not_a_result_and_receipts_are_scoped_to_a_cut(self):
        admission, completed, stored = self.collector
        self.collector = [admission]
        result = self.native.pop("results")[0]
        early = self.read(self.write)
        self.assertEqual((early["counts"]["admissions"], early["counts"]["results"]), (1, 0))
        self.native["results"] = [dict(result, stream="collector", due=True)]
        later = self.read(self.write, recovered=[admission, completed, stored])
        self.assertEqual(later["results"][0]["state"], "missing")
        self.assertEqual(later["results"][0]["observed"][0]["stream"], "recovered")
        self.collector.extend([completed, stored])
        _, again = receipt("new", "another-attempt")
        final = self.read(self.write, retry=again)
        self.assertEqual([r["state"] for r in final["results"]], ["matched", "unverified"])
        self.assertEqual((final["counts"]["executions"], final["counts"]["verifiedResults"]), (2, 1))
        self.assertFalse(early["results"])

    def test_invalid_submission_and_disputed_return_cannot_identify_an_origin(self):
        self.reuse[1]["data"]["request"] = ""
        self.native["calls"][0]["rows"] = [dict(job="new", spec=self.spec, action="reuse")]
        report = self.read(self.write + self.reuse)
        self.assertEqual(report["counts"]["missingCalls"], 0)
        self.assertEqual([c["state"] for c in report["calls"]], ["matched", "invalid"])
        self.assertEqual(len(self.gaps), 2)
        self.assertTrue(report["observations"][0]["rows"][0]["disputed"])
        self.assertEqual(report["results"][0]["origin"], "unknown")

    def test_citing_a_rejected_start_cannot_turn_a_context_conflict_into_credit(self):
        from batch import work_identity

        for route in ("direct", "batch"):
            batch = None if route == "direct" else dict(id="b", row="one", work=work_identity({"id": "new"}))
            result, self.collector = receipt("new", batch=batch)
            group = Group(None)

            def turn(name):
                return group.add("agent-client/codex", name, "ContextSelected",
                                 dict(session="s", invocation=name, attempt=name), name)

            first, second = turn("first"), turn("second")
            subject = dict(job="new") if not batch else dict(batch="b")
            intent = dict(operation="submit", requestedSpec=result["spec"]) if not batch else dict(rows=1, manifest="a"*64)
            start = group.add("job-attempts/" + route, "a", "BatchSubmissionAttempted" if batch else "JobSubmissionAttempted",
                              dict(attempt="a", **subject, **intent), first)
            request = group.add("jobs/" + route, "a", "BatchSubmitted" if batch else "JobSubmitted",
                                dict(request="r", attempt="a", work=None, **subject, manifest=intent.get("manifest")), start, second)
            group.add("jobs/" + route, "return", "JobResolved",
                      dict(returned=dict(job="new", work=batch["work"] if batch else None), file_action="write",
                           spec=result["spec"], **(dict(batch="b", row="one") if batch else {})), request)
            self.native = dict(calls=[dict(ref="receipt", attempt="a", stream="worker", route=route,
                                           expectStart=True, due=True, **subject)], results=[result])
            events = rows(group)
            self.assertEqual(self.read(events)["results"][0]["origin"], "unknown")
            for prior in (False, True):
                self.gaps.clear()
                events[2].update(_prior=prior)
                events[2]["data"]["rosterError"] = "bad"
                report = self.read(events)
                call, = report["observations"]
                self.assertEqual(self.gaps, [("worker", start)])
                self.assertNotIn("start", call)
                self.assertEqual(call["invalidStarts"], [start])
                self.assertEqual(report["counts"]["writes"], 0)
                self.assertEqual(report["counts"]["recordedStarts"], 0)
                self.assertEqual((call["publication"], call["turns"]), ("conflict", []))
                self.assertTrue(call["rows"][0]["disputed"])
                self.assertEqual((report["results"][0]["state"], report["results"][0]["origin"]), ("matched", "unknown"))
                self.assertFalse(any(f["firstMissing"] == "durable start" for f in report["findings"]))
            # The same rule applies without the independent roster.
            self.native["calls"] = []
            self.assertEqual(self.read(events)["results"][0]["origin"], "unknown")
            # Only a cited bad start disputes the return. A legacy submission
            # can independently identify its own turn.
            events[3]["inputs"] = [second]
            self.assertEqual(self.read(events)["results"][0]["origin"], "attributed")
            self.assertEqual(self.read(events[:2] + events[3:])["results"][0]["origin"], "attributed")

    def test_manifest_publication_and_same_work_retry_have_separate_cardinalities(self):
        group = Group(None)
        source = "jobs/batch"
        calls = []
        for attempt in ("again", "last"):
            calls.append(dict(ref=attempt, attempt=attempt, stream="worker", route="batch", batch="b", due=True))
            request = group.add(source, attempt, "BatchSubmitted", dict(request="r", attempt=attempt, batch="b"))
            for row, job in (("one", "new"), ("two", "peer")):
                group.add(source, attempt + row, "JobResolved",
                          dict(batch="b", row=row, returned=dict(job=job, work=row), requested=dict(job="old"),
                               file_action="reuse", spec_sha256="raw"), request)
        self.collector = []
        history = [dict(ref="map", job=name, batch="b", row=row, work=row)
                   for row, name in (("one", "new"), ("two", "peer"))]
        self.native = dict(calls=[dict(calls[0], ref="interrupted", attempt="lost"), *calls],
                           history=history, results=[dict(self.native["results"][0], batch=dict(id="b", row="one", work="one"))])
        retry = direct("supersede", self.spec, "resubmit", turn=False)
        retry[1]["data"].update(batch="b", row="one", mapAdvanced=True)
        report = self.read(rows(group) + retry)
        counts = report["counts"]
        self.assertEqual((counts["missingCalls"], counts["resolutions"], counts["reuse"], counts["resubmissions"],
                          counts["batchHistoryRows"], counts["jobs"]), (1, 5, 4, 1, 2, 2))
        result, = report["results"]
        self.assertEqual(result["origin"], "unknown")
        self.assertEqual(len(result["requesters"]), 3)
        self.native["results"][0]["batch"]["work"] = "different"
        result, = self.read(rows(group) + retry)["results"]
        self.assertEqual([r["action"] for r in result["requesters"]], ["resubmit"])
