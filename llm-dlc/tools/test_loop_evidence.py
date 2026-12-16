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


class SignedRecords(unittest.TestCase):
    def test_one_encoding_covers_the_signature_and_the_whole_canonical_line(self):
        from loop_review import turns, witness
        raw = turns.example()[0][0]
        kind, pin, events = witness.open_frames(raw)
        expected = list(events)
        self.assertEqual(len(expected), 2)
        self.assertEqual(list(witness.open_frames(raw, pin, kind)[2]), expected)
        for bad in (raw[:-1], raw + b"\n", raw.replace(b'{"body":', b'{ "body":', 1),
                    raw.replace(b'"sequence":0', b'"sequence":0,"sequence":0', 1),
                    raw.replace(b'"sequence":0', b'"sequence":false', 1),
                    raw.replace(b'\n', b'\r\n'), raw + raw, raw.replace(b'"signature":', b'"other":', 1)):
            with self.assertRaises(ValueError):
                list(witness.open_frames(bad, pin, kind)[2])
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            witness.open_frames(raw, digest(b"different"))
        with self.assertRaises(ValueError):
            witness.open_frames(raw, pin, "another stream")

    def test_missing_and_oversized_completions_are_distinct(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from loop_review import exchange

        with TemporaryDirectory() as root, patch.object(exchange, "MAX_ANSWER", 4):
            path = Path(root) / "answer"
            self.assertEqual(exchange._answer(path), ("missing", 0, None))
            path.write_bytes(b"1234")
            self.assertEqual(exchange._answer(path), ("returned", 0, b"1234"))
            path.write_bytes(b"12345")
            self.assertEqual(exchange._answer(path), ("invalid", 0, None))
            link = path.with_name("link")
            link.symlink_to(path)
            self.assertEqual(exchange._answer(link), ("invalid", 0, None))
