"""Project inventory tests using miniature published assessments and setup records."""
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

import backlog_projects as inventory

BASE = "verification/projects/demo/library/7"
SUBJECT = dict(url="https://github.com/demo/library/pull/7", revisions={"parent": "a"*40, "fix": "b"*40})


def claim(key="q1", role="Intent", domain="All bytes"):
    sides = {s: dict(kind="finite original JVM", conclusion="matched") for s in ("parent", "fix")}
    return dict(id=key, role=role, statement="Return the original value.", domain=domain, sides=sides)


class Projects(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.issues = []

    def put(self, path, data):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        raw = json.dumps(data).encode()
        target.write_bytes(raw)
        return sha256(raw).hexdigest()

    def review(self, claims, key="first", at="2026-01-01", **fields):
        record = dict(SUBJECT, kind="landed", state="reported", assessment=key, claims=claims) | fields
        pins = record["revisions"]
        folder = Path(BASE) / f"{pins['parent']}-{pins['fix']}" / "assessments" / key
        self.put(folder / "comparison.json", dict(url=record["url"], kind=record["kind"], assessment=key,
                                                 before=pins["parent"], after=pins["fix"], submittedAt=at))
        self.put(folder / "review.json", record)
        return folder

    def test_open_fields_and_receipts_survive_matched_observations(self):
        a, b, c = claim(), claim("q2"), claim("q3")
        a["sides"]["parent"].update(formalConclusion="open", checkerBlocker="unsupported operation", targetQualification=None)
        b["paired"] = {"status": "open", "receipt": "results/attempt.json"}
        c["paired"] = None
        folder = self.review([a, b, c], qualifiedQuestions=[dict(id="q3", verdict="open", formal=None)])
        self.put(folder / "results/attempt.json", {})
        pending, published = [], []
        self.review([], key="empty")
        skipped = self.review([a], key="waiting", state="awaiting verification job")
        rows = inventory.collect(self.root, self.issues, pending, published)
        self.assertEqual([], self.issues)
        self.assertEqual([str(skipped / "review.json")], pending)
        self.assertEqual(2, len(published))
        self.assertEqual([["parent.formalConclusion"], ["paired.status"], ["qualified.verdict"]],
                         [r["openFields"] for r in rows])
        self.assertEqual("unsupported operation", rows[0]["blocker"])
        self.assertIn(str(folder / "results/attempt.json"), rows[1]["evidence"])
        self.assertTrue(all(r["open"] for r in rows))
        self.review([], key="orphan", qualifiedQuestions=[dict(id="unknown", verdict="open")])
        self.assertEqual(len(inventory.collect(self.root, self.issues)), 3)
        self.assertIn("qualification unknown has no registered claim", self.issues[0])

    def test_successors_require_both_pins_and_domain_and_never_upgrade(self):
        original = claim()
        original["sides"]["fix"] = dict(kind="open")
        self.review([original], "first", "2026-02-01T10:00:00Z")
        self.review([claim()], "later", "2026-02-01T10:00:00.500000+00:00")
        self.review([claim(domain="zero")], "subset", "2026-02-02")
        self.review([claim()], "other", "2026-02-03", revisions={"parent": "c"*40, "fix": "b"*40})
        rows = inventory.collect(self.root, self.issues)
        self.assertEqual([], self.issues)
        by_key = {r["assessment"]: r for r in rows}
        self.assertEqual([by_key["later"]["id"]], by_key["first"]["successors"])
        self.assertEqual([], by_key["later"]["successors"])
        self.assertEqual("reconcile", by_key["first"]["disposition"])
        self.assertTrue(by_key["first"]["open"])
        self.review([claim()], "undated", "invalid")
        rows = inventory.collect(self.root, self.issues)
        self.assertIn("invalid submittedAt", self.issues[0])
        self.assertFalse(any("undated" in successor for row in rows for successor in row["successors"]))

    def test_no_evidence_credit_for_wrong_comparison_missing_or_escaping_receipts(self):
        broken = self.review([claim()])
        self.put(broken / "comparison.json", dict(url=SUBJECT["url"], kind="landed", before="c"*40, after="b"*40))
        bad = claim()
        bad["sides"]["fix"]["receipt"] = "missing.json"
        self.review([bad], "missing")
        bad["sides"]["fix"]["receipt"] = str(self.root.parent / "elsewhere.json")
        self.review([bad], "escape")
        inside = self.root / "inside.json"
        inside.write_text("{}")
        bad["sides"]["fix"]["receipt"] = str(inside)
        self.review([bad], "abs-inside")
        self.assertEqual([], inventory.collect(self.root, self.issues))
        self.assertEqual(4, len(self.issues))

    def test_shortlist_binds_input_lock_readiness_and_job(self):
        general = claim("general", "Formal obligation")
        general["sides"] = {k: dict(kind="open", blocker="The finite histories do not exhaust the public domain.")
                            for k in ("parent", "fix")}
        setup = dict(lock="verification/setups/lock.json", jdk={"id": "jdk-21"})
        general["control"] = "q3"
        intent = dict(claim(), control="q3")
        folder = self.review([general, intent, claim("q3", "Control")], setup=setup)
        digest = self.put(setup["lock"], {})
        job = "example"
        key = "c"*64
        result = Path(inventory.layout.result_rel(job, "shards")) / "result.json"
        ready = f"verification/readiness/receipts/{key}.json"
        self.put(folder / "plan.json", {})
        self.put(folder / "public/runtime.json", {})
        self.put(folder / "public/caller/Test.java", {})
        self.put(folder / "original-deployment.json", dict(SUBJECT, jdk=setup["jdk"], readiness=key,
                                                         inputLockSha256=digest, setupJob=job))
        for level in ("builds", "tests-run"):
            self.put(ready, dict(key=key, state="ready", level=level))
            task = dict(job=job, jobStatus="passed", testsExecuted=int(level == "tests-run"), level=level,
                        receipt=ready, receiptKey=key, jobReceiptSha256=self.put(result, dict(id=job, status="passed")))
            self.put(folder / "handoff.json", dict(SUBJECT, **setup, lockSha256=digest, tasks=[task]))
            row = inventory.collect(self.root, self.issues)[0]
            self.assertEqual([], self.issues)
            self.assertEqual(level, row["candidate"])
            self.assertTrue(row["open"])
        wrong = claim("q3", "Control")
        wrong["sides"]["parent"]["conclusion"] = "unexpected difference"
        self.review([general, intent, wrong, claim("q6", "Control")], setup=setup)
        row = inventory.collect(self.root, self.issues)[0]
        self.assertTrue(row["matchedIntentControl"])
        self.assertFalse(row["namedControlMatched"])
        self.assertIsNone(row["candidate"])
        self.assertEqual("clarify", row["disposition"])
        self.review([general, intent, claim("q3", "Control")], setup=setup)
        self.put(result, dict(id=job, status="passed", changed=True))
        row = inventory.collect(self.root, self.issues)[0]
        self.assertIsNone(row["candidate"])
        self.assertEqual("setup", row["disposition"])
        self.assertIn("setup job result differs", self.issues[0])
        self.issues.clear()
        bad_task = dict(task, testsExecuted=True)
        self.put(folder / "handoff.json", dict(SUBJECT, **setup, lockSha256=digest, tasks=[bad_task]))
        row = inventory.collect(self.root, self.issues)[0]
        self.assertEqual("setup", row["disposition"])
        self.assertIn("readiness or test evidence differs", self.issues[0])
        self.issues.clear()
        dot_task = dict(task, job="..", testsExecuted=1)
        self.put(folder / "original-deployment.json", dict(SUBJECT, jdk=setup["jdk"], readiness=key,
                                                           inputLockSha256=digest, setupJob=".."))
        self.put(folder / "handoff.json", dict(SUBJECT, **setup, lockSha256=digest, tasks=[dot_task]))
        row = inventory.collect(self.root, self.issues)[0]
        self.assertEqual("setup", row["disposition"])
        self.assertIn("missing setup job result", self.issues[0])


if __name__ == "__main__":
    unittest.main()
