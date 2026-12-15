"""Small recorded comparisons, without a build, a JVM or a prover."""
import gzip
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import backlog_observations as inventory


class Inventory(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.folder = self.root / "examples/541-copy"
        self.folder.mkdir(parents=True)
        self.issues = []

    @staticmethod
    def write(path, data):
        raw = json.dumps(data).encode()
        path.write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    def public(self):
        self.write(self.folder / "example.json", dict(id="541", source={"url": "u"},
                                                     publicComparison="comparison.json"))
        pins = dict(parent="a", fix="b")
        question = dict(id="copy", role="Intent", prediction="same array", history="copy into spare capacity", omit=None)
        comparison = self.write(self.folder / "comparison.json",
                                dict(schema="public-comparison/v1", source="u", revisions=pins, questions=[question]))
        runtime = self.write(self.folder / "runtime.json", dict(deployments={"one": {}, "two": {}}))
        observed = [dict(id="copy", side=side, prediction=grade, outcome={"return": "a"})
                    for side, grade in zip(pins, ("observed only", "matched"))]
        return dict(schema="public-observations/v1", comparisonSha256=comparison, runtimeSha256=runtime,
                    inputs={}, deployments={k: {"observations": observed} for k in ("one", "two")})

    def test_one_question_across_deployments(self):
        data = self.public()
        self.write(self.folder / "observations.json", data)
        row, = inventory.collect(self.root, self.issues)
        self.assertFalse(self.issues)
        self.assertEqual(row["disposition"], "strengthen")
        self.assertEqual(row["deployments"]["one"]["parent"], "observed only")
        self.assertEqual(row["deployments"]["two"]["fix"], "matched")

    def test_duplicates_and_stale_inputs_withhold_grades(self):
        for change in ("duplicate", "stale"):
            data = self.public()
            if change == "stale":
                self.write(self.folder / "runtime.json", {})
            else:
                rows = data["deployments"]["one"]["observations"]
                rows.append(rows[0])
            self.write(self.folder / "observations.json", data)
            self.assertFalse(inventory.collect(self.root, self.issues))
        self.assertEqual(len(self.issues), 2)

    def test_archived_registration_and_receipt(self):
        base = self.root / "verification/merged-pr-links/t01-t10"
        (base / "measurements").mkdir(parents=True)
        receipt = base / "measurements/T01.json"
        claim = dict(id="copy", role="Challenge", prediction="copy", history="write")
        registration = dict(example=self.folder.name, claims=[claim])
        self.write(base / "claims.json", {"T01": registration})
        sha = hashlib.sha256(json.dumps(registration, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        grades = dict(parent={"status": "matched"}, fix={"status": "open", "reason": "withheld"})
        digest = self.write(receipt, dict(case="T01", registrationSha256=sha, pins=dict(parent="a", fix="b"),
                                          assessment=[dict(id="copy", role="Challenge", outcomes=grades)]))
        self.write(self.folder / "example.json", dict(id="541", source={"url": "u"}, recordedComparison="r.json"))
        self.write(self.folder / "r.json", dict(schema="recorded-public-comparison/v1", questions=["copy"],
                                               evidence={str(receipt.relative_to(self.root)): digest}))
        row, = inventory.collect(self.root, self.issues)
        self.assertTrue(row["open"])
        self.assertEqual(row["reason"], "withheld")
        self.write(receipt, {})
        self.assertFalse(inventory.collect(self.root, self.issues))
        self.assertIn("SHA-256 mismatch", self.issues[0])

    def test_same_method_on_two_measurements(self):
        base = self.root / "verification/beyond-jbmc"
        (base / "casebook").mkdir(parents=True)
        receipt = self.write(base / "result.json", {})
        props = [dict(method="call", expected="verified", receipt="result.json", receiptSha256=receipt,
                      measurement=label, native={"disposition": "gap"}, integrated={"disposition": status},
                      stock={"disposition": "incorrect proof"})
                 for label, status in [("old", "proved"), ("new", "open")]]
        task = dict(id="H05", scope="calls", unit="release", properties=props, additionalEvidence=[],
                    qualified=dict(native=0, integrated=1, stock=0))
        (base / "casebook/matrix.json.gz").write_bytes(gzip.compress(json.dumps(dict(tasks=[task])).encode()))
        old, new = inventory.casebook(self.root, self.issues)
        self.assertFalse(self.issues)
        self.assertNotEqual(old["id"], new["id"])
        self.assertFalse(old["open"])
        self.assertTrue(new["open"])


if __name__ == "__main__":
    unittest.main()
