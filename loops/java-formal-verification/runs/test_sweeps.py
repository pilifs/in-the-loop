"""Check provenance on a tiny local sample without requiring the original case files."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sweeps


class Sweeps(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch.dict(sweeps.PINS))
        self.older = dict(campaign=sweeps.EARLIER, totals=dict(assignments=14),
                          roster=[dict(id=str(i)) for i in range(13)] + [dict(sweeps.ASSIGNMENT, disposition="held: wait")])
        claims = [dict(id=i, parent=dict(observed="old", prediction="matched"),
                       fix=dict(observed="new", prediction="matched")) for i in ("main", "control", "repeat")]
        row = dict(**sweeps.ASSIGNMENT, **sweeps.IDENTITY, plan=dict(sha256="plan"), claims=claims,
                   review=dict(state="prepared, not published", path=f"{sweeps.CASE}/review.md",
                               privatePreparation=dict(state="reported")))
        finite = dict(questions=3, measuredSides=6, matchedSides=6, strictProofs=0)
        self.newer = dict(campaign=sweeps.FOLLOWUP, predecessor=sweeps.EARLIER, roster=[row],
                          totals=dict(assignments=1, claims=dict(finiteJvm=finite)))
        questions = [dict(id=c["id"], sides={s: {"observed": {"return": c[s]["observed"]}}
                                              for s in ("parent", "fix")}) for c in reversed(claims)]
        self.review = dict(sweeps.IDENTITY, schema="project-pr-review/v1", state="reported", primaryOutcome="covered",
                           planSha256="plan", qualifiedQuestions=questions)
        self.pin("Sweep 2", self.older)
        self.pin("Sweep 3", self.newer)
        self.pin("Later review", self.review)

    def pin(self, role, doc):
        raw = json.dumps(doc).encode()
        path = role + ".json"
        (self.root / path).write_bytes(raw)
        sweeps.PINS[role] = path, sha256(raw).hexdigest()

    def result(self):
        return sweeps.compare(self.root, sweeps.EARLIER, sweeps.FOLLOWUP)

    def test_history_preserves_the_hold_and_its_successor_scope(self):
        comparison = self.result()
        self.assertTrue(comparison.complete)
        self.assertEqual(comparison, sweeps.compare(self.root, sweeps.FOLLOWUP, sweeps.EARLIER))
        text = " ".join(comparison.details)
        for phrase in ("Held", "no revision pair", "13 others", "6 finite", "0 strict", "pending", "Reported as covered"):
            self.assertIn(phrase, text)
        with self.assertRaises(ValueError):
            sweeps.compare(self.root, sweeps.EARLIER, sweeps.EARLIER)

    def test_loss_or_drift_withdraws_only_the_dependent_statement(self):
        for role, phrase in (("Later review", "Reported"), ("Sweep 2", "Held"), ("Sweep 3", "pending")):
            path, pin = sweeps.PINS[role]
            source = self.root / path
            raw = source.read_bytes()
            source.unlink()
            comparison = self.result()
            self.assertFalse(comparison.complete)
            self.assertEqual({s.role for s in comparison.sources}, sweeps.PINS.keys() - {role})
            for hidden in (phrase, path, pin):
                self.assertNotIn(hidden, repr(comparison))
            source.write_bytes(raw + b" ")
            self.assertEqual(self.result(), comparison)
            source.write_bytes(raw)

    def test_even_a_new_pin_requires_the_same_assignment_pair_and_assessment(self):
        for key in sweeps.IDENTITY:
            self.pin("Later review", dict(self.review, **{key: "other"}))
            self.assertFalse(self.result().complete)
            self.assertNotIn("Reported", repr(self.result()))
        self.pin("Later review", self.review)
        self.newer["predecessor"] = "other"
        self.pin("Sweep 3", self.newer)
        self.assertNotIn("13 others", repr(self.result()))

    def test_a_different_observation_breaks_the_claim_of_agreement(self):
        self.review["qualifiedQuestions"][0]["sides"]["fix"]["observed"]["return"] = "other"
        self.pin("Later review", self.review)
        comparison = self.result()
        self.assertFalse(comparison.complete)
        self.assertIn("does not match", comparison.details[-1])


if __name__ == "__main__":
    unittest.main()
