"""Private session effects use independent expected and observed sets."""
from dataclasses import replace
from pathlib import Path
import json
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.refs import key
from factory.services.session_effects import Need, Read, compare, matrix
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Effects(unittest.TestCase):
    def setUp(self):
        self.plan = [Need("run-a", "one", 1, "restricted", 1, key("a")),
                     Need("run-b", "one", 2, "restricted", 1, key("b")),
                     Need("other", "two", 1, "restricted", 1, key("c"))]
        self.seen = [Read(n.stream, n.position, n.destination, n.generation, n.digest, key(["receipt", n.label]))
                     for n in self.plan]
        self.scope = {"case":"commit", "repository":"invented", "before":"base", "journal":"cut", "stores":"local"}
        self.pin = key([self.scope, [vars(n) for n in self.plan]])

    def observe(self, rows):
        return compare(self.scope, self.plan, rows, pin=self.pin)

    def test_same_missing_callback_on_both_sides_is_a_visible_failure(self):
        self.assertTrue(self.observe(self.seen)["verified"])
        omitted = self.observe(self.seen[1:])
        self.assertEqual(omitted["states"], {"run-a":"missing", "run-b":"blocked", "other":"complete"})
        self.assertEqual(omitted["gaps"], 2)
        self.assertTrue(omitted["next"])
        self.assertFalse(matrix(omitted, omitted)["verified"])

    def test_readback_must_match_the_occurrence_store_generation_and_version(self):
        for setting in (dict(destination="other"), dict(digest=key("b")), dict(proof=None),
                        dict(generation=2), dict(position=2), dict(stream="two")):
            with self.subTest(field=next(iter(setting))):
                result = self.observe([replace(self.seen[0], **setting), *self.seen[1:]])
                self.assertFalse(result["verified"])
        self.assertEqual(self.observe(self.seen * 2)["counts"], {"duplicate":3})
        more = self.seen + [replace(self.seen[0], stream="unasked")]
        self.assertEqual(self.observe(more)["counts"]["unexpected"], 1)

    def test_observation_cannot_move_the_cut_or_reduce_its_obligations(self):
        for change in self.scope:
            with self.subTest(change=change), self.assertRaises(ValueError):
                compare(dict(self.scope, **{change:"changed"}), self.plan, self.seen, pin=self.pin)
        with self.assertRaises(ValueError):
            compare(self.scope, self.plan[1:], self.seen[1:], pin=self.pin)

    def test_equal_labels_cannot_join_different_cases_digests_or_invalid_schedules(self):
        baseline = self.observe(self.seen)
        for change in (dict(stream=""), dict(destination=""), dict(digest=None),
                       dict(generation=True), dict(generation=0), dict(position=True)):
            altered = [replace(self.plan[0], **change), *self.plan[1:]]
            pin = key([self.scope, [vars(n) for n in altered]])
            with self.assertRaises(ValueError):
                compare(self.scope, altered, self.seen, pin=pin)
        other = [replace(self.plan[0], digest=key("different")), *self.plan[1:]]
        for scope, plan in [(dict(self.scope, case="replay"), self.plan), (self.scope, other)]:
            answer = compare(scope, plan, self.seen, pin=key([scope, [vars(n) for n in plan]]))
            with self.assertRaisesRegex(ValueError, "logical cuts"):
                matrix(baseline, answer)

    def test_pending_unknown_and_lost_versions_do_not_clear_on_later_success(self):
        for state in ("pending", "unavailable", "irrecoverable"):
            record = replace(self.seen[0], state=state, digest=None, proof=None)
            result = self.observe([record, *self.seen[1:]])
            self.assertEqual(result["states"]["run-a"], state)
            self.assertEqual(result["states"]["run-b"], "blocked")
            self.assertEqual(result["states"]["other"], "complete")
            self.assertFalse(result["authorized"])

    def test_only_predeclared_differences_can_be_excluded(self):
        plan = [*self.plan[:2], replace(self.plan[2], required=False)]
        pin = key([self.scope, [vars(n) for n in plan]])
        changed = compare(self.scope, plan, self.seen[:2], pin=pin)
        self.assertEqual(changed["states"]["other"], "excluded")
        self.assertTrue(matrix(self.observe(self.seen), changed)["verified"])
        unexpected = compare(self.scope, plan, self.seen, pin=pin)
        self.assertEqual(unexpected["states"]["other"], "unexpected")


@unittest.skipUnless(shutil.which("itl") and shutil.which("jj"), "requires local fixture tools")
class Archive(unittest.TestCase):
    @cost("tool")
    def test_reopen_actual_local_archive_and_reject_damaged_readback(self):
        result = subprocess.run([sys.executable, "-B", "-m", "factory.session_effects_example", "readback"],
                                cwd=Path(__file__).resolve().parents[1], capture_output=True, timeout=8, check=True)
        self.assertEqual(json.loads(result.stdout), dict(verified=True, repeatCount=1, damagedRejected=True))
