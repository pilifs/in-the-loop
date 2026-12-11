#!/usr/bin/env python3
"""An exhausted unwinding is the first stop of a strict attempt, and its covering bound is what a retry takes.

For Commons Codec #455 the strict checker ran at the worker's `--unwind 32` and named a JDK call
(`Character.toUpperCase`) as where it stopped. The cause was earlier: a static initializer's loop of 65 iterations
ran out at the bound, the checker went on from an invariant of the loop, and only there reached the call. At unwind
96 the proof closed. The checker now names the loop first, with its trip count and the bound that covers it
(`lib/tests/loops.rs`), and these tests show what the worker, the retry's qualification and the review do with it.

Everything is in process: the checker and the compiler are stood in for by what they print.

Run: python3 -m unittest llm-dlc/tools/test_exhausted_unwinding.py
"""
import json
import sys
import tempfile
import types
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for folder in ("examples/tools", "jobs", "llm-dlc/tools"):
    sys.path.insert(0, str(ROOT / folder))
import project_caller_qualification  # noqa: E402
import project_evidence  # noqa: E402
import project_pr  # noqa: E402
import project_review  # noqa: E402
import project_worker  # noqa: E402

LOOP = {"class": "org.apache.commons.codec.net.QuotedPrintableCodec", "method": "<clinit>", "pc": 38, "line": 74,
        "unwind": 32, "trips": 65, "covering_unwind": 65}
REASON = ("the unwinding of 1 loop was exhausted at --unwind 32, and that is the first stop: "
          "org.apache.commons.codec.net.QuotedPrintableCodec.<clinit> (line 74, pc 38), which goes round 65 times: "
          "--unwind 65 covers it. Past the bound the checker goes on from an invariant of the further iterations, under "
          "which what the loop writes is any value, and only on such a path the tool's own checker met 1 gap, a construct "
          "it does not implement as the JVM does, and refused it (--gaps strict): "
          "jdk-static-method:java.lang.Character.toUpperCase(C)C@jdk-21.0.13 (java.lang.Character.toUpperCase(char) at "
          "org.apache.commons.codec.net.Utils.hexChar:62). It has no approximation under --gaps assume, since its value "
          "could only be made up: only a contract closes it (--gaps advised). Run it again with --unwind 65 before closing "
          "anything else: with every iteration unwound, what follows may not be reached")


def verdict(*loops, problem=REASON):
    """A verdict as `jvmcontract prove --json` writes one for a run with no verdict (lib/src/bmc/mod.rs, Stats)."""
    native = {"paths": 1115, "loops": [f"{loop['class']}.{loop['method']} at pc {loop['pc']}" for loop in loops]}
    if loops:
        native["exhausted_unwinding"] = list(loops)
    return {"wire_version": 1, "verdict": "unverifiable", "problem": problem, "search": {"engine": "native", "unwind": 32, "native": native}}


class TheCheckersNumbers(unittest.TestCase):
    def test_the_bound_that_covers_every_exhausted_loop_is_offered(self):
        self.assertEqual(project_evidence.exhausted_unwinding(verdict(LOOP)), ([LOOP], 65))
        longer = {**LOOP, "method": "fill", "trips": 129, "covering_unwind": 128}
        self.assertEqual(project_evidence.exhausted_unwinding(verdict(LOOP, longer))[1], 128, "the larger of two")

    def test_a_loop_with_no_constant_trip_count_leaves_nothing_to_offer(self):
        open_ = {k: v for k, v in LOOP.items() if k not in ("trips", "covering_unwind")}
        self.assertEqual(project_evidence.exhausted_unwinding(verdict(LOOP, open_)), ([LOOP, open_], None))

    def test_a_receipt_from_before_the_checker_named_them_offers_nothing(self):
        earlier = {"verdict": "unverifiable", "search": {"native": {"loops": ["p.C.<clinit> at pc 38"]}}}
        for said in (earlier, {}, None, {"search": None}, {"search": {"native": {"exhausted_unwinding": "not rows"}}}):
            with self.subTest(said=said):
                self.assertEqual(project_evidence.exhausted_unwinding(said)[1], None)


class TheWorkersRow(unittest.TestCase):
    def attempt(self, said, compiled=None):
        """run_native_attempt on one side with the compiler and the checker stood in for: the row it records."""
        with tempfile.TemporaryDirectory() as tmp:
            work, out, asset = (Path(tmp) / name for name in ("work", "out", "asset"))
            for folder in (work, out, asset / "caller"):
                folder.mkdir(parents=True)
            asked = []

            def ran(argv, **_):
                asked.append([str(a) for a in argv])
                if "-d" in argv:
                    for member, contents in (compiled or {}).items():
                        path = Path(argv[argv.index("-d") + 1]) / member
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(contents)
                printed = json.dumps([said]).encode() if "prove" in asked[-1] else b""
                return types.SimpleNamespace(returncode=1, stdout=printed, stderr=b"")

            result = {"job": "made-up-job", "rows": []}
            spec = {"claim": "formal", "entry": "PublicCaller#conforms(int)", "assume": "index >= 0", "assert": "result"}
            pins = {side: [{"file": f"{side}/made-up.jar", "sha256": "0" * 64}] for side in ("parent", "fix")}
            with unittest.mock.patch.object(project_worker.subprocess, "run", ran), \
                    unittest.mock.patch.dict(project_worker.os.environ, {"JVMCONTRACT": "made-up-checker"}):
                project_worker.run_native_attempt(spec, asset, Path(tmp) / "jdk", Path(tmp) / "cache", pins, work, out, result)
            row = next(r for r in result["rows"] if r["side"] == "fix")
            return row, next(a for a in asked if "prove" in a), json.loads((out / "native-fix.json").read_text())

    def test_native_receipt_preserves_the_jar_member_name_of_each_compiled_class(self):
        compiled = {"PublicCaller.class": b"entry", "one/Reader.class": b"first", "two/Reader.class": b"second"}
        _, _, receipt = self.attempt(verdict(LOOP), compiled)
        self.assertEqual(receipt["callerClassSha256"],
                         {name: project_evidence.digest(data) for name, data in compiled.items()})

    def test_the_row_names_the_exhausted_unwinding_first_and_the_bounds_a_retry_can_take(self):
        row, argv, receipt = self.attempt(verdict(LOOP))
        self.assertEqual(argv[argv.index("--unwind") + 1], "32", "the first attempt's bound is as it was")
        self.assertEqual(argv[argv.index("--max-array-length") + 1], "96")
        self.assertTrue(row["blocker"].startswith("the unwinding of 1 loop was exhausted at --unwind 32, and that is the first stop: "
                                                 "org.apache.commons.codec.net.QuotedPrintableCodec.<clinit> (line 74, pc 38), which "
                                                 "goes round 65 times: --unwind 65 covers it."), row["blocker"])
        self.assertTrue(row["blocker"].endswith("Run it again with --unwind 65 before closing anything else: with every iteration "
                                               "unwound, what follows may not be reached"), "the reason is kept whole")
        self.assertLess(row["blocker"].index("QuotedPrintableCodec.<clinit>"), row["blocker"].index("Character.toUpperCase"))
        self.assertEqual(row["exhaustedUnwinding"], [LOOP])
        self.assertEqual(row["offeredBounds"], {"unwind": 65, "maxArrayLength": 96})
        self.assertEqual(receipt["verdicts"][0]["search"]["native"]["exhausted_unwinding"], [LOOP], "the receipt holds what the row was read from")

    def test_a_run_that_stopped_at_a_gap_alone_offers_nothing(self):
        gap = "the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict)"
        row, _, _ = self.attempt(verdict(problem=gap))
        self.assertEqual(row["blocker"], gap)
        self.assertNotIn("offeredBounds", row)
        self.assertNotIn("exhaustedUnwinding", row)

    def test_a_loop_with_no_constant_trip_count_is_named_and_no_bounds_are_offered(self):
        open_ = {k: v for k, v in LOOP.items() if k not in ("trips", "covering_unwind")}
        row, _, _ = self.attempt(verdict(open_))
        self.assertEqual(row["exhaustedUnwinding"], [open_])
        self.assertNotIn("offeredBounds", row)


class TheRetry(unittest.TestCase):
    FIRST = {"unwind": 32, "maxArrayLength": 96}

    def registration(self, unwind):
        return {"schema": "project-caller-target/v2", "previousBounds": self.FIRST, "bounds": {**self.FIRST, "unwind": unwind},
                "reason": "The earlier receipt names the initializer's loop of 65 iterations."}

    def test_a_registered_retry_takes_at_least_the_offered_bound(self):
        earlier = {"verdicts": [verdict(LOOP)]}
        for unwind in (65, 96):
            with self.subTest(unwind=unwind):
                self.assertEqual(project_caller_qualification.covers_offer(self.registration(unwind), earlier), 65)
        with self.assertRaisesRegex(project_pr.Problem, "names an exhausted unwinding that --unwind 65 covers: register at least that bound"):
            project_caller_qualification.covers_offer(self.registration(48), earlier)

    def test_an_earlier_receipt_that_offers_nothing_asks_nothing(self):
        for earlier in ({"verdicts": [verdict()]}, {"verdicts": []}, {}):
            with self.subTest(earlier=earlier):
                self.assertIsNone(project_caller_qualification.covers_offer(self.registration(48), earlier))
        first = {"schema": "project-caller-target/v1", "bounds": self.FIRST}
        self.assertEqual(project_caller_qualification.covers_offer(first, {"verdicts": [verdict(LOOP)]}), 65, "a first registration is not a retry")


class TheReview(unittest.TestCase):
    def test_the_review_says_which_bound_covers_the_first_stop(self):
        side = {"kind": "finite original JVM", "conclusion": "matched on every replayed input", "observations": [{"args": ["0"], "value": True}],
                "witnesses": [], "checkerBlocker": REASON, "offeredBounds": {"unwind": 65, "maxArrayLength": 96}, "receipt": "runs/made-up/native-fix.json"}
        claim = {"role": "Formal obligation", "id": "formal", "statement": "made up", "domain": "made up", "basis": "made up", "sides": {"fix": side}}
        review = {"summary": "Made up.", "kind": "public", "compare": "https://example.invalid/compare", "url": "https://example.invalid/pull/1",
                  "claims": [claim], "state": "reported", "attempts": [], "metrics": {"maintainerQuestions": 0, "timeToFirstUsefulSeconds": None},
                  "preservation": {"controls": [], "unexpectedDifferences": [], "changedMethodDenominator": None}}
        page = project_review.render(review)
        said = next(line for line in page.splitlines() if line.startswith("- **fix**"))
        self.assertIn("The strict checker remains open at `the unwinding of 1 loop was exhausted at --unwind 32, and that is the first stop: ", said)
        self.assertIn("Its first stop is an exhausted unwinding that unwind 65 covers: a `project-caller-target/v2` registration can take that bound.", said)


if __name__ == "__main__":
    unittest.main()
