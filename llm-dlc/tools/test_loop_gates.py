"""Admission replay contracts for the checkout and the portable reader."""
from datetime import datetime, timedelta, timezone
import unittest
from unittest import mock

from loop_review import admission, admissions, encode, files, gates, native, path_graph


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


def sources(k):
    return [dict(path=p, sha256="e" * 64) for p in (
        f"verification/jobs/{k}.json", f"verification/results/{k}/result.json", "verification/results/index.json")]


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
        # The v1 reader lost both contradictions when the intermediate
        # start was missing. Each recorded admission postdates its finish.
        self.assertFalse(any(r["violations"] for r in admission.context(data, "pin")[1]))
        for start in (None, "2026-12-02T00:00:00Z"):
            data["history"]["jobs"][0]["startedAt"] = start
            context, rows = self.checked(data)
            context["evidence"]["job000"]["time"] = dict(outcome="intended")
            report = gates.compare(context, rows, POLICY)
            self.assertEqual(report["summary"]["unknown"], 2)
            self.assertEqual(report["summary"]["violations"], 2)
            self.assertEqual(gates.protect(report), admission.protect(report))

    def checked(self, data, **kwargs):
        result = gates.context(data, "pin", **kwargs)
        with mock.patch.object(native, "library", return_value=None):
            self.assertEqual(result, gates.context(data, "pin", **kwargs))
        return result

    def test_impossible_provider_and_finish_after_admission_never_supply_a_dependency(self):
        data = scenario(2)
        for f in data["history"]["jobs"]:
            f["sources"] = sources(f["id"])

        def graph():
            nodes = {"job/job001": dict(needs=[], prerequisites=[], gap=None)}
            return path_graph._gates(nodes, data["history"], dict(gates=data["inputs"], versions=data["versions"]))

        first, second = data["history"]["jobs"]
        first["startedAt"] = second["finishedAt"]
        self.assertEqual(admission.context(data, "pin")[1][0]["violations"], [])
        self.assertEqual(self.checked(data)[1][0]["violations"], ["Contradictory prerequisite execution clocks"])
        with self.assertRaisesRegex(ValueError, "gate conflict"):
            graph()
        first["startedAt"] = first["admittedAt"]
        second["startedAt"] = second["finishedAt"] = "2026-12-01T00:00:00.000006Z"
        for tick in (4, 5):
            first["finishedAt"] = f"2026-12-01T00:00:00.00000{tick}Z"
            self.checked(data, declarations=True)
            self.assertEqual(graph(), {"unknown": 1})
        second["admittedAt"] = None
        self.assertEqual(graph(), {"declaration": 1})
        first["gap"] = "missing receipt"
        with self.assertRaisesRegex(ValueError, "unreconciled"):
            graph()

    @staticmethod
    def partial():
        data = scenario(7)
        for f in data["history"]["jobs"]:
            f["sources"] = sources(f["id"])
        data["inputs"]["job004"].update(needs=[], supersedes="job000")
        data["inputs"]["job005"].update(needs=[])
        data["history"]["jobs"][4]["sources"].pop()
        data["history"]["sourceGaps"] = 1
        return data

    def test_an_unindexed_replacement_prevents_unique_resolution_without_erasing_other_lines(self):
        data = self.partial()
        context, rows = self.checked(data)
        report = gates.compare(context, rows, admissions.BASE)
        self.assertEqual((report["sourceGaps"], report["incomplete"]), (1, ["job004"]))
        self.assertEqual([r["outcome"] for r in report["rows"]], ["unknown"] * 3 + ["preserved"])
        self.assertEqual(report["summary"]["matched"], 3)
        self.assertFalse(rows[0]["needs"][0]["by"])
        with self.assertRaisesRegex(ValueError, "cannot protect"):
            gates.protect(report)
        with self.assertRaisesRegex(ValueError, "complete source"):
            gates.context(data, "pin", declarations=True)
        # Losing a consumer's own result also invalidates its private gate.
        data["history"]["jobs"][6]["sources"].pop()
        data["history"]["sourceGaps"] += 1
        context, rows = self.checked(data)
        self.assertIn("Incomplete result", rows[-1]["gap"])
        self.assertEqual(gates.compare(context, rows, admissions.BASE)["summary"]["unknown"], 4)

    def test_partial_replay_requires_every_gap_to_have_a_matching_declaration(self):
        for edit in ("spec", "count", "zero", "pin", "result", "missing", "promotion"):
            data = self.partial()
            refs = data["history"]["jobs"][4]["sources"]
            if edit == "spec":
                refs.pop(0)
            elif edit == "count":
                data["history"]["sourceGaps"] = 2
            elif edit == "zero":
                data["history"]["sourceGaps"] = 0
            elif edit == "pin":
                refs[0]["sha256"] = ""
            elif edit == "result":
                refs.pop()
            elif edit == "missing":
                del data["inputs"]["job004"]
            else:
                data["promotion"] = dict(matches=["job004"])
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                gates.context(data, "pin")

    def test_clock_precision_and_runner_membership_require_typed_inputs(self):
        for edit in (dict(startedAt="2026-12-01T00:00:00.0000001Z"), dict(admittedAt=False),
                     dict(finishedAt="2026-12-01T00:00:00+00:90"), dict(runnerDigest="c")):
            data = scenario(2)
            data["history"]["jobs"][1].update(edit)
            with self.assertRaises(ValueError):
                gates.context(data, "pin")
        data = scenario(2)
        data["versions"]["b" * 40]["digests"] = "c" * 64
        with self.assertRaises(ValueError):
            gates.context(data, "pin")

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

    def test_grouped_losses_match_independent_reconciliation_through_replacements(self):
        data = scenario(69)
        inputs, jobs = data["inputs"], data["history"]["jobs"]
        # A later replacement can still conceal a qualifying earlier pass.
        inputs["job068"].update(needs=[], supersedes="job000")
        # Removing one of two independent index entries leaves a match.
        shared = dict(path="verification/results/index.json", sha256="a" * 64)
        other = dict(path="verification/results/undated/index.json", sha256="b" * 64)
        for i, f in enumerate(jobs):
            f["sources"] = sources(f["id"])[:2]
            f["sources"].append(shared if i % 2 else other)
        jobs[1]["sources"].extend([dict(shared), other])
        context, rows = self.checked(data)
        for unit in ("result", "index"):
            batch, _ = gates.losses(context, rows, POLICY, unit, audit=True)
            with mock.patch.object(native, "library", return_value=None):
                self.assertEqual(batch, gates.losses(context, rows, POLICY, unit)[0])
        self.assertEqual(sum(r["observations"] for r in batch), 68)
        for result in batch:
            broken = []
            for f in jobs:
                copied = dict(f, sources=[s for s in f["sources"] if s["path"] != result["source"]])
                broken.append(copied)
            partial = dict(data, history=dict(data["history"], jobs=broken, sourceGaps=result["observations"]))
            summary = gates.compare(*self.checked(partial), POLICY)["summary"]
            for k, value in result.items():
                if k not in ("observations", "source"):
                    self.assertEqual(value, summary[k])
        focused, details = gates.losses(context, rows, POLICY, "result", "job068")
        self.assertEqual(focused[0]["matched"], len(rows) - 1)
        self.assertEqual(focused[0]["unknown"], len(rows))
        self.assertIn("prerequisite line", details[0]["reason"])
        self.assertEqual(details[-1]["reason"], "Prerequisite admission unresolved")

    def test_visibility_tie_loses_its_baseline_and_bad_groups_are_refused(self):
        data = scenario(2)
        jobs = data["history"]["jobs"]
        jobs[0]["collectedAt"] = jobs[1]["admittedAt"]
        context, rows = self.checked(data)
        result, detail = gates.losses(context, rows, POLICY, "result", "job000")
        self.assertEqual((result[0]["matched"], result[0]["unknown"]), (0, 1))
        self.assertIn("prerequisite line", detail[0]["reason"])
        with self.assertRaises(ValueError):
            gates.losses(context, rows, POLICY, "result", "absent")
        for path in (None, "../index.json", "verification/results/index.json"):
            for key, f in context["evidence"].items():
                f["sources"] = [dict(path=path, sha256=("a" if key == "job000" else "b") * 64)]
            with self.assertRaises(ValueError):
                gates.losses(context, rows, POLICY, "index")
        with self.assertRaises(ValueError):
            gates.losses(*self.checked(self.partial()), POLICY, "result")

    def test_a_zero_count_cannot_hide_an_unpaired_receipt_or_a_divergent_source(self):
        data = scenario(2)
        with self.assertRaisesRegex(ValueError, "missing source"):
            gates.context(data, "pin", require_sources=True)
        first, second = data["history"]["jobs"]
        first["sources"] = sources(first["id"])
        second["sources"] = sources(second["id"])
        original = first["sources"]
        for refs in (original[:-1], original[::2], original[1:], [],
                     [*original[:2], dict(original[2], sha256="d" * 64)],
                     [*original, dict(original[1], sha256="d" * 64)],
                     [dict(original[0], path="verification/jobs/2026/12/01/job000.json"), *original[1:]]):
            first["sources"] = refs
            with self.assertRaises(ValueError):
                gates.context(data, "pin")
        # A reconciled receipt may be the sole source of the spec.
        first["sources"] = [*original[1:], dict(original[0], path=original[1]["path"] + "#/job/spec")]
        self.assertIsNone(self.checked(data, require_sources=True)[1][0]["gap"])
        first["sources"][-1]["path"] = second["sources"][1]["path"] + "#/job/spec"
        with self.assertRaisesRegex(ValueError, "embedded"):
            gates.context(data, "pin")
