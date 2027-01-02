"""The random comparison of the checker with a JVM: what it asks, and which answers it calls wrong."""
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks import random_arithmetic as arithmetic  # noqa: E402
from build.checks.cost_tier import cost  # noqa: E402

# A checker that proves every claim it is asked for.
PROVES_ALL = """#!/bin/sh
echo '[{"verdict": "verified", "search": {"native": {"quotients": 2}}}]'
"""


class Methods(unittest.TestCase):
    def test_a_seed_gives_the_same_methods_every_time(self):
        for profile in arithmetic.PROFILES:
            one, same, other = ([(m.source(), m.guard()) for m in arithmetic.methods(profile, seed, 5)] for seed in (1, 1, 2))
            self.assertEqual(one, same, profile)
            self.assertNotEqual(one, other, profile)

    def test_every_pair_of_values_can_be_tried(self):
        for profile in set(arithmetic.PROFILES) - {"whole"}:
            for method in arithmetic.methods(profile, 3, 200):
                (a0, a1), (b0, b1) = method.ranges
                self.assertLess((a1 - a0 + 1) * (b1 - b0 + 1), 10_000_000, profile)
                for kind, (low, high) in zip(method.kinds, method.ranges):
                    self.assertTrue(-arithmetic.END[kind] <= low <= high < arithmetic.END[kind], (profile, kind, low, high))

    def test_whole_leaves_out_no_value_and_runs_at_a_few(self):
        for method in arithmetic.methods("whole", 1, 60):
            for name, kind, (low, high) in zip("ab", method.kinds, method.ranges):
                self.assertEqual((low, high), (-arithmetic.END[kind], arithmetic.END[kind] - 1))
                self.assertIn(f"{name} >= {arithmetic.literal(low, kind)} && {name} <= {arithmetic.literal(high, kind)}", method.guard())
            self.assertEqual(len(method.inputs), 3)
            self.assertTrue(all(low <= n <= high for pair in method.inputs for n, (low, high) in zip(pair, method.ranges)), method.inputs)
            self.assertIn(f"at({method.number}, (a, b) -> Arithmetic.f{method.number}(", method.trial())

    def test_the_guard_of_an_array_admits_as_many_as_the_jvm_tries(self):
        for method in arithmetic.methods("inputs", 1, 50):
            of, low, width, longest = method.given
            size = "v.length()" if of == "String" else "v.length"
            self.assertTrue(method.guard().startswith(f"{size} <= {longest} && "), method.guard())
            self.assertEqual(method.guard().count(f"({size} <= "), 0 if of == "boolean" else longest)
            self.assertEqual(method.ranges[0], (0, sum(width ** n for n in range(longest + 1)) - 1))
            self.assertIn(f"f{method.number}({'String v' if of == 'String' else of + '[] v'}, ", method.source())

    def test_a_second_version_has_one_edit_and_leaves_the_first_alone(self):
        for profile in arithmetic.PROFILES:
            for method in arithmetic.methods(profile, 1, 40):
                before = method.source()
                one, same = (method.edited(random.Random(7)).source() for _ in range(2))
                self.assertEqual(one, same)
                self.assertEqual(method.source(), before)
                self.assertNotEqual(one, before)
                # Only a new line at the start, two lines in the other order or one line of its own is another.
                self.assertLessEqual(len(set(one.splitlines()) - set(before.splitlines())), 2, one)

    def test_no_line_is_moved_before_one_that_declares_what_it_reads(self):
        # These two profiles have lines that declare several numbers.
        for method in arithmetic.methods("years", 1, 30) + arithmetic.methods("zeros", 1, 30):
            for n in range(20):
                lines = method.edited(random.Random(n)).lines
                for i, line in enumerate(lines):
                    for name in re.findall(r"\b(\w+) = ", line) if re.match(r"(int|long) ", line) else []:
                        self.assertNotRegex("\n".join(lines[:i]), rf"\b{name}\b")

    def test_a_constant_too_large_for_its_type_wraps(self):
        self.assertEqual([arithmetic.literal(n, "int") for n in (7, -7, 2**31)], ["7", "(-7)", "(-2147483648)"])
        self.assertEqual(arithmetic.literal(2**31, "long"), "2147483648L")


class Claims(unittest.TestCase):
    def claims(self, said, kind="int"):
        method = arithmetic.methods("plain", 1, 1)[0]
        method.kind = kind
        return [(claim, true) for _, claim, true in arithmetic.claims(method, said)]

    def test_two_claims_are_true_and_two_are_false(self):
        self.assertEqual(self.claims("5 1 7 -3 9"), [
            ("result != 5", False), ("result >= (-3) && result <= 9", True), ("result != 7", True), ("result < 9", False)])

    def test_a_method_of_one_value_or_with_no_room_for_another_has_fewer(self):
        self.assertEqual(self.claims("4 60 5 4 4", "long"), [("result != 4L", False), ("result >= 4L && result <= 4L", True), ("result != 5L", True)])
        self.assertEqual(self.claims("2147483647 1 2147483648 0 2147483647")[2:], [("result < 2147483647", False)])

    def test_a_loop_is_asked_for_each_end_and_the_last_bits_as_well(self):
        method = arithmetic.methods("loops", 1, 1)[0]
        method.kind = "int"
        asked = [(claim, true) for _, claim, true in arithmetic.claims(method, "5 1 7 -3 9 0 3 0 1 0 2 0 0")]
        self.assertEqual(asked[4:], [("result >= (-3)", True), ("result <= 9", True), ("(result & 7) != 3", False), ("(result & 7) != 0", True)])

    def test_a_claim_about_the_whole_range_names_the_input_that_decides_it(self):
        method = arithmetic.methods("whole", 1, 1)[0]
        method.kind, method.kinds, method.inputs = "int", ["long", "int"], [(-1, 7), (-2**63, 0)]
        self.assertEqual([(claim, true) for _, claim, true in arithmetic.claims(method, "12 -3")], [
            ("a != (-1L) || b != 7 || result != 12", False), ("a != (-1L) || b != 7 || result == 12", True),
            ("a != (-9223372036854775808L) || b != 0 || result != (-3)", False), ("a != (-9223372036854775808L) || b != 0 || result == (-3)", True)])

    def test_only_a_decided_answer_can_be_wrong(self):
        for verdict, true, wrong in [("verified", True, False), ("verified", False, True), ("violation", True, True), ("violation", False, False),
                                     ("unverifiable", True, False), ("unverifiable", False, False)]:
            self.assertEqual(arithmetic.contradicts(verdict, true), wrong, (verdict, true))

    def test_a_counterexample_that_does_not_repeat_is_a_defect_unless_a_loop_was_closed(self):
        said = "The tool's own checker's counterexample f0() does not reproduce: the method returns 3 in the interpreter"
        for problem, defect in [(said, True), (said + ". The path to it goes past a loop the tool's own checker covers", False), ("no answer in time", False), (None, False)]:
            self.assertEqual(arithmetic.unconfirmed(problem), defect, problem)


class Comparison(unittest.TestCase):
    def compared(self, *options, profile="ends"):
        with tempfile.TemporaryDirectory() as folder:
            checker, out = Path(folder) / "checker", Path(folder) / "out"
            checker.write_text(PROVES_ALL)
            checker.chmod(0o755)
            run = subprocess.run([sys.executable, arithmetic.__file__, "--checker", checker, "--profile", profile, *options, "--out", out],
                                 capture_output=True, text=True)
            self.assertEqual(run.returncode, 1, run.stderr)
            return json.loads((out / "summary.json").read_text()), run.stdout

    def test_whole_is_refused_a_second_version(self):
        with mock.patch("sys.stderr"), self.assertRaises(SystemExit) as stopped:
            arithmetic.main(["--checker", "checker", "--java-home", "jdk", "--profile", "whole", "--pairs"])
        self.assertEqual(stopped.exception.code, 2)

    @cost("tool")
    def test_two_versions_that_differ_are_told_from_two_that_agree(self):
        with mock.patch.dict(os.environ, {"JVMCONTRACT_CHECK_STEPS": "1"}):
            summary, _ = self.compared("--pairs", "--methods", "12")
        self.assertEqual(summary["settings"]["JVMCONTRACT_CHECK_STEPS"], "1")
        [row], wrong = summary["rows"], summary["wrong"]
        self.assertEqual((row["profile"], row["questions"]), ("ends pairs", 12))
        # The JVM names how many inputs tell the versions apart, and the first of them.
        self.assertEqual(row["answers"], {"different: verified": len(wrong), "the same: verified": 12 - len(wrong)})
        self.assertTrue(0 < len(wrong) < 12 and all(not one["true"] and int(one["jvm"].split()[0]) > 0 and one["second"] != one["method"] for one in wrong))

    @cost("tool")
    def test_a_checker_that_proves_everything_is_found_out(self):
        summary, said = self.compared("--methods", "4")
        row = summary["rows"][0]
        self.assertEqual(row["rules"], {"quotients": row["questions"]})
        # Every false claim about a method was proved, and each is reported with the method's source.
        self.assertGreaterEqual(len(summary["wrong"]), 4)
        self.assertTrue(all(not one["true"] and one["method"].startswith("    static ") for one in summary["wrong"]))
        self.assertIn("WRONG: verified for a false claim", said)

    @cost("tool")
    def test_a_checker_that_proves_everything_is_wrong_at_every_input_the_jvm_ran(self):
        summary, _ = self.compared("--methods", "4", profile="whole")
        self.assertEqual(summary["rows"][0]["answers"], {"another result there: verified": 12, "its result there: verified": 12})
        self.assertTrue(len(summary["wrong"]) == 12 and all(not one["true"] and " || result != " in one["claim"] for one in summary["wrong"]))


if __name__ == "__main__":
    unittest.main()
