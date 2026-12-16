"""Admission replay contracts for the checkout and the portable reader."""
from datetime import datetime, timedelta, timezone
import unittest
from unittest import mock

from loop_review import admission, admissions, encode, files, gates, native


POLICY = dict(admissions.BASE, collectBefore="all", allow=["test"])


def scenario(size):
    data = dict(schema=admission.HISTORY, inputs={}, promotion=None,
                history=dict(schema=files.HISTORY, revision="a" * 40, sourceGaps=0, jobs=[]),
                versions={"b" * 40: dict(scheduler=files.source_digest(admission.scheduling), digests=["c" * 64])})

    def stamp(tick):
        return (datetime(2026, 12, 1, tzinfo=timezone.utc) + timedelta(microseconds=tick)).isoformat()

    for i in range(size):
        key = f"job{i:03}"
        fact = dict(id=key, status="passed", purpose="test" if i % 3 else "verify",
                    runnerCommit="b" * 40, runnerDigest="c" * 64, admittedAt=stamp(i * 4),
                    startedAt=stamp(i * 4), finishedAt=stamp(i * 4 + 1), collectedAt=stamp(i * 4 + 5))
        data["history"]["jobs"].append(fact)
        data["inputs"][key] = dict(needs=[f"job{i - 1:03}"] if i else [], supersedes=None, attemptNumber=1)
    return data


class AdmissionReview(unittest.TestCase):
    def check_readers(self, data):
        context, rows = gates.context(data, "pin")
        oracle, original = admission.context(data, "pin")
        self.assertEqual(encode(context), encode(oracle))
        self.assertEqual(rows, original)
        for policy in (admissions.BASE, POLICY, dict(POLICY, collectBefore="verify")):
            self.assertEqual(encode(gates.compare(context, rows, policy)),
                             encode(admission.compare(oracle, original, policy)))
        return context, rows

    def test_replacement_ties_own_pass_and_incomplete_attempts(self):
        data = scenario(5)
        jobs, inputs = data["history"]["jobs"], data["inputs"]
        jobs[0]["status"] = "failed"
        inputs["job001"].update(needs=[], supersedes="job000")
        inputs["job002"].update(needs=["job000", "job000"], supersedes="job000")
        inputs["job004"].update(needs=[], supersedes="job001")
        _, rows = self.check_readers(data)
        self.assertEqual([e["by"] for e in rows[0]["needs"]], ["job001", "job001"])
        self.assertEqual(rows[0]["needs"][0]["seconds"], 0.000001)
        for status, finish in (("passed", None), ("passed", jobs[2]["admittedAt"]), (None, jobs[4]["finishedAt"])):
            jobs[4].update(status=status, finishedAt=finish)
            _, rows = self.check_readers(data)
            self.assertEqual(rows[0]["gap"], "Missing or ambiguous earlier pass")

    def test_restore_hidden_providers_and_reject_reuse_of_a_changed_request(self):
        context, rows = self.check_readers(scenario(5))
        facts = context["evidence"]
        facts["job004"]["time"] = dict(outcome="intended", open=False)
        report = gates.compare(context, rows, POLICY)
        self.assertEqual(report["summary"]["dependent"], 3)
        self.assertEqual(report["summary"]["lost"], 1)
        policy = gates.protect(report)
        self.assertEqual(policy["keep"], [r["id"] for r in rows])
        self.assertEqual(gates.compare(context, rows, policy)["summary"]["lost"], 0)
        facts["job001"]["time"] = dict(outcome="intended", open=True)
        repeated = gates.compare(context, rows, policy)
        self.assertEqual(repeated["summary"]["dependent"], 3)
        self.assertEqual(encode(repeated), encode(admission.compare(context, rows, policy)))
        self.assertEqual(gates.protect(repeated), admission.protect(repeated))

    def test_equal_instants_share_one_cut_and_the_undated_tail_stays_unknown(self):
        data = scenario(137)
        jobs = data["history"]["jobs"]
        tie = admission.clock(jobs[5]["admittedAt"]).astimezone(timezone(timedelta(hours=-4)))
        jobs[6]["admittedAt"] = tie.isoformat()
        jobs[-1]["admittedAt"] = None
        jobs[69]["collectedAt"] = jobs[70]["admittedAt"]
        context, rows = self.check_readers(data)
        context["evidence"]["job101"]["time"] = dict(outcome="unexpected", open=False)
        policy = dict(POLICY, keep=["job064", "job065"])
        answers = gates.cutovers(context, rows, policy, audit=True)
        self.assertEqual(len(answers), 134)
        self.assertEqual(answers[4]["at"], "job005")
        self.assertEqual(answers[5]["at"], "job007")
        self.assertTrue(all(row["unknown"] >= 2 for row in answers))
        with mock.patch.object(native, "library", return_value=None):
            self.assertEqual(encode(answers), encode(gates.cutovers(context, rows, policy)))
        with self.assertRaises(ValueError):
            gates.cutovers(context, rows, dict(POLICY, at="job001"))
        with self.assertRaises(ValueError):
            gates.compare(context, rows, dict(POLICY, keep=["job136"]))

    def test_unordered_support_does_not_hide_missing_or_impossible_clocks(self):
        data = scenario(2)
        data["inputs"]["job000"]["needs"] = ["job001"]
        for job in data["history"]["jobs"]:
            job.update(admittedAt="2026-12-02T00:00:00Z", startedAt=None, collectedAt="2026-12-03T00:00:00Z")
        context, rows = self.check_readers(data)
        context["evidence"]["job000"]["time"] = dict(outcome="intended")
        report = gates.compare(context, rows, POLICY)
        self.assertEqual(report["summary"]["unknown"], 2)
        self.assertEqual(gates.protect(report), admission.protect(report))
        data["history"]["jobs"][0]["startedAt"] = "2026-12-02T00:00:00Z"
        context, rows = self.check_readers(data)
        self.assertEqual(gates.compare(context, rows, POLICY)["summary"]["violations"], 1)

    def test_bad_evidence_never_establishes_a_gate(self):
        for edit in (dict(attemptNumber=True), dict(attemptNumber=1.0), dict(needs=["absent"]),
                     dict(supersedes="job001")):
            data = scenario(3)
            data["inputs"]["job001"].update(edit)
            with self.assertRaises(ValueError):
                gates.context(data, "pin")
            with mock.patch.object(native, "library", return_value=None), self.assertRaises(ValueError):
                gates.context(data, "pin")
        data = scenario(3)
        data["history"]["sourceGaps"] = False
        with self.assertRaises(ValueError):
            gates.context(data, "pin")
        data["history"]["sourceGaps"] = 0
        data["history"]["jobs"][0].update(status="failed", finishedAt="2026-12-16")
        with self.assertRaisesRegex(ValueError, "time zone"):
            gates.context(data, "pin")
