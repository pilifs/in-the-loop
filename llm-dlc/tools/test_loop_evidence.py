"""A worker receipt and a retention declaration must refer to the same occurrence."""
import unittest

from loop_review import claim_origins, claims, digest, encode, engine, files, recheck


class ClaimOrigins(unittest.TestCase):
    def test_retention_applies_only_to_the_named_receipt(self):
        source = "project/assessments/first"
        case = "project/assessments/recovery"
        path = source + "/plan-revisions/1.plan.json"
        origin = dict(assessment="first", revision=1, planSha256="a" * 64)
        attempt = dict(job="old", receiptSha256="b" * 64)
        fresh = dict(job="fresh", receiptSha256="c" * 64)
        retained = dict(attempt, retainedFrom=origin)
        plan = dict(retainedAttempt=dict(attempt, **origin, plan=path))
        publication = dict(firstReceiptPublication=dict(attempt, originalRegistration=path, planRevision=1,
                                                       planSha256=origin["planSha256"]))
        # The original first-receipt format records the link only on the review.
        for review, registration, linked in (({}, plan, retained), (publication, {}, attempt)):
            def trace(row):
                return claim_origins.registration(case, review, registration, row["job"], row)

            self.assertIsNone(trace(fresh))
            self.assertEqual(trace(linked), dict(origin, path=path, case=source))
            with self.assertRaisesRegex(ValueError, "unrelated retained registration"):
                trace(dict(linked, receiptSha256=fresh["receiptSha256"]))
            with self.assertRaisesRegex(ValueError, "unrelated retained registration"):
                trace(dict(fresh, retainedFrom=origin))
            with self.assertRaisesRegex(ValueError, "retained attempt differs"):
                trace(dict(linked, retainedFrom=dict(origin, revision=True)))
        with self.assertRaisesRegex(ValueError, "retained attempt differs"):
            claim_origins.registration(case, {}, plan, "old", attempt)


class ClaimBinding(unittest.TestCase):
    def setUp(self):
        self.history = dict(revision="a" * 40, jobs=[dict(id="known", purpose="test", gap="missing receipt")],
                            sourceGaps=1)
        pin = digest(encode(self.history))
        self.report = files.review(self.history, pin, dict(engine.DEFAULT))
        row = dict(case="project", id="Q1", reviewSha256=pin, gap="missing evidence")
        self.evidence = dict(schema=claims.EVIDENCE, revision=self.history["revision"], historySha256=pin,
                             inventory=[dict(case="project", sha256=pin, ids=["Q1"])], rows=[row])

    def test_unknown_citation_is_distinct_from_a_known_job_with_missing_evidence(self):
        row, = self.evidence["rows"]
        pin = row["reviewSha256"]
        sides = dict(parent=dict(outcome="matched"), fix=dict(outcome="matched"))
        row.update(job="absent", gap=None, evidenceClass="finite original JVM", tasks=[dict(job="known")],
                   revisions=dict(parent="a", fix="b"), expected=dict(parent={}, fix={}), sides=sides,
                   planSha256=pin, handoffSha256=pin, observationsSha256=pin, executionSha256=pin,
                   verdict="established", receiptSha256=pin)
        with self.assertRaisesRegex(ValueError, "Q1 cites an unknown job.*absent"):
            claims.consequences(self.report, self.evidence)
        row["job"] = "known"
        with self.assertRaisesRegex(ValueError, "missing matching collected pass"):
            claims.consequences(self.report, self.evidence)

    def test_cannot_promote_a_stale_job_exception_to_its_purpose(self):
        self.report["policy"]["keepJobs"] = ["stale"]
        with self.assertRaisesRegex(ValueError, "cannot keep an unknown job.*stale"):
            claims.compare(self.history, self.report, self.evidence, "purposes")

    def test_only_bound_lineage_changes_are_reference_updates(self):
        old = dict(contextSha256="a" * 64, warning=True, run="sample")
        new = dict(old, lineage={"brief": "later"})
        self.assertEqual(recheck._change(old, new), "references")
        self.assertEqual(recheck._change(old, dict(new, warning=1)), "revised")
        self.assertEqual(recheck._change(old, dict(new, run="other")), "revised")
        self.assertEqual(recheck._change(old, dict(new, contextSha256="b" * 64)), "replaced")
        self.assertEqual(recheck._change({}, dict(lineage={"brief": "later"})), "revised")
