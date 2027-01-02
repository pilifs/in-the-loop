"""Compare only invented test-run/v1 receipts and the attempt files they reference."""
from collections import Counter
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks import run_evidence  # noqa: E402
from factory import run as cli  # noqa: E402
from factory.commands import tests  # noqa: E402


class Receipts(unittest.TestCase):
    """Two invented runs with the attempts that a test gives them."""

    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ, ITL_TEST_RUNS=str(self.home)))
        for reader in ("reports", "investigate", "save"):
            self.enterContext(patch.object(run_evidence, reader, side_effect=AssertionError(reader)))
        self.file = "tests/test_reader.py"
        self.name = "test_reader.Reader.test_first"
        self.other = "test_reader.Reader.test_second"
        self.a, self.b = "a"*32, "b"*32
        self.receipts = {}
        for run, day in ((self.a, "01"), (self.b, "02")):
            self.receipts[run] = dict(schema="test-run/v1", id=run, selected=[], attempts=[], tree="c"*40,
                                      endTree="c"*40, treeVerified=True, result="clean-pass", workload="ordinary",
                                      started=f"2026-01-{day}T00:00:00+00:00", elapsedSeconds=1)

    def attempt(self, run, outcomes, *, file=None, number=1, tier="tool", **fields):
        doc, file = self.receipts[run], file or self.file
        if file not in doc["selected"]:
            doc["selected"].append(file)
        slot = f"{len(doc['attempts']):032x}"
        ref = dict(target=file, number=number, log=slot + "/output.log")
        doc["attempts"].append(ref)
        counts = Counter(outcomes.values())
        failed = counts["failed"] + counts["error"]
        if failed:
            doc["result"] = "failed/incomplete"
        elif number == 2:
            doc["result"] = "verified-retry"
        row = dict(ref, run=run, build=False, complete=True, exit=int(bool(failed)), planned=list(outcomes),
                   cases=[dict(name=k, status=v) for k, v in outcomes.items()], profile=dict(TEST_COST=tier),
                   failed=counts["failed"], errors=counts["error"], skipped=counts["skipped"],
                   executed=len(outcomes)-counts["skipped"])
        path = self.home / run / slot / "attempt.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({**row, **fields}))
        return path

    def save(self):
        for run, doc in self.receipts.items():
            (self.home / run).mkdir(exist_ok=True)
            (self.home / run / "run.json").write_text(json.dumps(doc))


class Failures(Receipts):
    def compare(self):
        self.save()
        return tests.failures(self.a, self.b)

    def test_equal_totals_same_target_and_a_namesake_elsewhere(self):
        self.attempt(self.a, {self.name: "failed", self.other: "error"})
        self.attempt(self.b, {self.name: "passed"}, file="elsewhere/test_reader.py")
        later = self.receipts[self.b]
        for name, expected in ((self.name, ["passed", "case absent"]), (self.other, ["case absent", "passed"])):
            with self.subTest(name):
                later["attempts"] = later["attempts"][:1]
                self.attempt(self.b, {name: "passed"})
                shown = self.compare()
                self.assertEqual(shown.code, 0, shown.lines)
                self.assertEqual([f["outcome"] for f in shown.data["failures"]], expected)
                self.assertIn("1 case absent", cli.render(shown))
        later["selected"].remove(self.file)
        later["attempts"].pop()
        self.assertEqual([f["outcome"] for f in self.compare().data["failures"]], ["target left out"]*2)

        # A move changes the target and can also change the module part of the unittest id.
        old, new = "lib/tools/test_failed_again.py", "build/checks/test_failed_again.py"
        name = "test_failed_again.Failures.test_first"
        moved = "build.checks." + name
        self.attempt(self.a, {name: "failed", self.other: "error"}, file=old)
        self.attempt(self.b, {moved: "failed", "test_reader.Other.test_second": "passed"}, file=new)
        self.attempt(self.b, {moved: "passed"}, file=new, number=2)
        self.attempt(self.b, {name: "passed"}, file="other/test_failed_again.py").unlink()
        shown = self.compare()
        self.assertEqual(shown.code, 0, shown.lines)
        self.assertEqual([(r["target"], r["name"], r["outcome"]) for r in shown.data["failures"]],
                         [(old, name, "retry-only"), (old, self.other, "case absent"),
                          (self.file, self.name, "target left out"), (self.file, self.other, "target left out")])
        # Both files really ran. The exact path takes precedence over the other file's retry.
        self.attempt(self.b, {name: "passed"}, file=old)
        self.assertEqual(self.compare().data["failures"][0]["outcome"], "passed")

    # guards: esc-c3348f006621432db59cad210dc23844
    def test_both_attempts_survive_a_retry_changed_tree_and_tier(self):
        for run, tier in ((self.a, "tool"), (self.b, "unit")):
            self.attempt(run, {self.name: "error"}, tier=tier)
            self.attempt(run, {self.name: "passed"}, number=2, tier=tier)
        self.receipts[self.b].update(tree="d"*40, endTree="d"*40)
        shown = self.compare()
        row, = shown.data["failures"]
        self.assertEqual((shown.data["trees"], row["profiles"], row["outcome"]), ("different", "different", "retry-only"))
        for side in ("original", "later"):
            self.assertEqual([a["status"] for a in row[side]], ["error", "passed"])
        self.assertIn("#1 error [tool], #2 passed [tool] → #1 error [unit], #2 passed [unit]", cli.render(shown))
        self.receipts[self.b]["treeVerified"] = False
        self.assertEqual(self.compare().data["trees"], "unverified")
        self.receipts[self.b]["attempts"].pop()
        self.receipts[self.b]["suites"] = [
            dict(target=self.file, state="verified-retry", firstFailure=dict(names=[self.name]))]
        missing = self.compare()
        self.assertEqual(missing.code, 1)
        self.assertEqual(missing.data["failures"][0]["later"][1]["status"], "unavailable")
        self.receipts[self.b].pop("suites")
        self.attempt(self.b, {self.name: "failed"}, number=2)
        self.assertEqual(self.compare().data["failures"][0]["outcome"], "failed")
        self.receipts[self.b]["attempts"].pop()
        self.attempt(self.b, {self.other: "passed"}, number=2)
        wrong = self.compare()
        row, = wrong.data["failures"]
        self.assertEqual(row["later"][0]["status"], "error")
        self.assertEqual(row["outcome"], "conflicting")
        self.assertEqual(wrong.code, 1)

    # guards: esc-8d1cedb7d5f44610ad57d7e933e33ef6
    def test_lost_or_conflicting_evidence_cannot_hide_a_neighbor(self):
        other = "tests/test_sibling.py"
        for file in (self.file, other):
            self.attempt(self.a, {self.name: "failed"}, file=file)
        self.attempt(self.b, {self.name: "skipped"}, file=other)
        path = self.attempt(self.b, {self.name: "passed"})
        good = json.loads(path.read_bytes())
        for change, outcome in [(None, "unavailable"), (dict(run=self.a), "unavailable"), (dict(target=other), "unavailable"),
                                (dict(number=2), "unavailable"), (dict(planned=[]), "conflicting"),
                                (dict(executed=3), "conflicting"), (dict(complete=False), "incomplete")]:
            with self.subTest(change):
                if change is None:
                    path.unlink()
                else:
                    path.write_text(json.dumps({**good, **change}))
                shown = self.compare()
                self.assertEqual([r["outcome"] for r in shown.data["failures"]], [outcome, "skipped"])
                self.assertEqual(shown.code, 1)
        path.write_text(json.dumps(good))
        self.receipts[self.b]["attempts"].append(self.receipts[self.b]["attempts"][-1])
        self.assertEqual(self.compare().data["failures"][0]["outcome"], "conflicting")
        self.receipts[self.a]["attempts"][0]["log"] = "../other/output.log"
        shown = self.compare()
        self.assertEqual(shown.data["failures"][0]["target"], other)
        self.assertIn("unavailable", cli.render(shown))
        self.receipts[self.b]["attempts"].clear()
        self.attempt(self.b, {self.name: "passed", self.other: "failed"}, file=other)
        self.attempt(self.b, {}, file=other, number=2, case=self.other, complete=False, exit=-9)
        sibling = self.compare()
        result, = sibling.data["failures"]
        self.assertIn("attempt 2 incomplete", cli.render(sibling))
        self.assertEqual((result["outcome"], len(result["later"])), ("passed", 1))

    def test_unidentified_failures_unsupported_targets_and_quiet_control(self):
        path = self.attempt(self.a, {self.name: "passed"})
        self.attempt(self.b, {self.other: "passed"})
        quiet = self.compare()
        self.assertEqual((quiet.code, quiet.data["failures"], quiet.data["original"]["issues"]), (0, [], []))
        self.receipts[self.a]["selected"].append("cargo test")
        self.receipts[self.a]["result"] = "failed/incomplete"
        path.unlink()
        shown = self.compare()
        self.assertEqual(shown.code, 1)
        self.assertIn("non-Python", cli.render(shown))
        self.assertIn("no identifiable Python failure", cli.render(shown))
        self.receipts[self.a]["suites"] = [dict(target=self.file, state="failed/incomplete", firstFailure=dict(names=[self.name]))]
        reported, = self.compare().data["failures"]
        self.assertEqual(reported["original"][0]["status"], "conflicting")
        self.assertEqual(reported["later"][0]["status"], "case absent")
        self.receipts[self.a]["suites"] = []
        self.receipts[self.a]["attempts"].clear()
        self.attempt(self.a, {self.name: "error"}, complete=False, fixtureErrors=[{"name": "setUpClass"}])
        partial = self.compare().data["failures"][0]["original"][0]
        self.assertEqual((partial["status"], partial["observed"]), ("incomplete", ["error"]))

    # guards: esc-8f5a84d9e91c4146adbe535ce4ecb5ea
    def test_order_ids_and_the_private_read_boundary(self):
        self.attempt(self.a, {self.name: "failed"})
        path = self.attempt(self.b, {self.name: "passed"})
        self.compare()
        with self.assertRaises(tests.Refused):
            tests.failures(self.a, self.a)
        with self.assertRaises(tests.Refused):
            tests.failures("../bad", self.b)
        self.assertEqual(tests.failures(self.b, self.a).data["chronology"], "reversed")
        for when in ("", "2026-01-01T00:00:00", "2026-01-01T01:00:00+01:00"):
            self.receipts[self.b]["started"] = when
            self.assertEqual(self.compare().data["chronology"], "uncertain")
        self.receipts[self.b]["started"] = "2026-01-01T00:00:00.50Z"
        self.assertEqual(self.compare().data["chronology"], "overlapping")
        for elapsed in (None, -1, "0", False, 0):
            with self.subTest(elapsed=elapsed):
                if elapsed is None:
                    del self.receipts[self.a]["elapsedSeconds"]
                else:
                    self.receipts[self.a]["elapsedSeconds"] = elapsed
                self.assertEqual(self.compare().data["chronology"], "later" if type(elapsed) is int and elapsed == 0 else "uncertain")
        indirect = path.rename(self.home / "other")
        path.symlink_to(indirect)
        self.assertEqual(self.compare().data["failures"][0]["outcome"], "unavailable")
        self.assertEqual(tests.failures(self.a, "e"*32).data["failures"][0]["outcome"], "unavailable")
        # No log, history index or investigation file is needed. Only the two receipts and their references are read.
        reads = []
        read = Path.read_bytes
        with patch.object(Path, "read_bytes", lambda p: reads.append(p) or read(p)):
            tests.failures(self.a, self.b)
        self.assertEqual([p.name for p in reads], ["run.json", "attempt.json", "run.json"])

    def test_short_answer_counts_gaps_and_full_output_preserves_identities(self):
        names = [self.name + str(i).zfill(2) for i in range(20)]
        self.attempt(self.a, dict.fromkeys(names, "failed"))
        self.attempt(self.b, dict.fromkeys(names[:-1], "passed"))
        self.compare()
        output = []
        args = ["test", "failures", self.a, self.b]
        for flags in ([], ["--full"], ["--json"]):
            self.assertEqual(cli.run(args + flags, out=output.append), 0)
        short, full, structured = output
        self.assertIn("1 case absent", short)
        self.assertIn("--full", short)
        self.assertIn(names[-1], full)
        self.assertEqual([r["name"] for r in json.loads(structured)["failures"]], names)


class Added(Receipts):
    def added(self, code=0):
        self.save()
        self.shown = tests.added(self.a, self.b)
        self.assertEqual(self.shown.code, code, self.shown.lines)
        return {(c["target"], c["name"]): c["by"] for c in self.shown.data["cases"]}

    def side(self, side, name=None, file=None):
        case, = (c for c in self.shown.data["cases"] if (c["target"], c["name"]) == (file or self.file, name or self.name))
        return case[side]["state"], case[side]["first"], case[side]["retry"]

    def new(self, why="newly exercised"):
        """The names of the second run's failures that the first run hasn't, for this reason. There are no others."""
        self.assertLessEqual({c["failure"] for c in self.shown.data["cases"]}, {why, None})
        return [c["name"] for c in self.shown.data["cases"] if c["failure"]]

    def test_a_swap_at_equal_totals_shows_what_each_run_added(self):
        shared, first, second = "test_reader.Reader.test_shared", self.name, self.other
        self.attempt(self.a, {shared: "passed", first: "passed"})
        self.attempt(self.b, {shared: "passed", second: "passed"})
        self.assertEqual(self.added(), {(self.file, shared): "both", (self.file, first): "first", (self.file, second): "second"})
        self.assertEqual(self.shown.lines[0], "Python tests exercised  first 2 · second 2 · both 1")
        self.assertEqual((self.new(), self.side("first", second)), ([], ("absent", "case absent", [])))
        self.assertEqual(self.compare_failures(), [])

        # The new one fails, and its retry hides that from the run's totals. The sibling's retry says nothing about the others.
        self.receipts[self.b]["attempts"].clear()
        self.attempt(self.b, {shared: "passed", second: "failed"})
        self.attempt(self.b, {second: "passed"}, number=2)
        self.assertEqual(self.added()[self.file, second], "second")
        self.assertEqual((self.new(), self.side("second", second), self.side("second", shared)),
                         ([second], ("ran", "failed", ["passed"]), ("ran", "passed", [])))
        self.assertIn(f"new failure, only the second run exercised it  {self.file}::{second}  #1 case absent [tool] → #1 failed [tool], #2 passed [tool]", self.shown.lines)
        self.assertEqual(self.compare_failures(), [], "the narrow comparison follows the first run's failures only")

    def compare_failures(self):
        return tests.failures(self.a, self.b).data["failures"]

    def test_equal_selections_add_nothing_and_a_namesake_elsewhere_is_another_test(self):
        for run in (self.a, self.b):
            self.attempt(run, {self.name: "passed", self.other: "skipped"})
        self.assertEqual(self.added(), {(self.file, self.name): "both", (self.file, self.other): "neither"})
        self.assertEqual(len(self.shown.lines), 6)
        self.assertEqual(self.shown.details, (f"both  {self.file}::{self.name}  #1 passed [tool] → #1 passed [tool]",
                                              f"skipped or absent in both  {self.file}::{self.other}  #1 skipped [tool] → #1 skipped [tool]"))
        self.attempt(self.b, {self.name: "error"}, file="elsewhere/test_reader.py")
        self.assertEqual(self.added()["elsewhere/test_reader.py", self.name], "second")
        self.assertEqual(self.side("first", file="elsewhere/test_reader.py"), ("absent", "target left out", []))
        self.assertEqual((len(self.new()), self.side("second")), (1, ("ran", "passed", [])))

        old, new = "lib/tools/test_failed_again.py", "build/checks/test_failed_again.py"
        moved = "build.checks." + self.name
        self.attempt(self.a, {self.name: "failed", self.other: "passed"}, file=old)
        later = self.attempt(self.b, {moved: "failed", self.other: "failed"}, file=new)
        joined = self.added()
        self.assertEqual(len(joined), 5)
        self.assertEqual((joined[old, self.name], joined[old, self.other]), ("both", "both"))
        self.assertEqual({(c["target"], c["name"]): c["failure"] for c in self.shown.data["cases"] if c["failure"]},
                         {(old, self.other): "passed before", ("elsewhere/test_reader.py", self.name): "newly exercised"})
        reverse = tests.added(self.b, self.a).data["cases"]
        self.assertEqual([(c["name"], c["by"]) for c in reverse if c["target"] == new], [(moved, "both"), (self.other, "both")])
        # A lost attempt at the moved place cannot turn a known failure into a new one.
        self.receipts[self.b]["suites"] = [dict(target=new, state="failed/incomplete", firstFailure=dict(names=[moved, self.other]))]
        later.unlink()
        self.assertEqual(self.added(1)[old, self.name], "open")
        self.assertEqual(self.side("second", file=old), ("open", "conflicting", []))  # only the summary reports the failures
        self.assertFalse(any(c["failure"] for c in self.shown.data["cases"] if c["name"] == self.name and c["target"] == old))

    def test_a_skip_is_no_execution_and_a_changed_result_stays_visible(self):
        self.attempt(self.a, {self.name: "skipped", self.other: "passed"}, tier="unit")
        self.attempt(self.b, {self.name: "passed", self.other: "failed"})
        self.receipts[self.b].update(tree="d"*40, endTree="d"*40)
        self.assertEqual(self.added(), {(self.file, self.name): "second", (self.file, self.other): "both"})
        self.assertEqual((self.new("passed before"), self.side("first")), ([self.other], ("skipped", "skipped", [])))
        self.assertIn(f"new failure, it passed in the first run  {self.file}::{self.other}  #1 passed [unit] → #1 failed [tool]", self.shown.lines)
        self.assertIn("Run order as given · recorded trees different · changed profiles 2", self.shown.lines)
        # A failure of the first run isn't new in the second, also if only a retry repeats it.
        self.receipts[self.a]["attempts"].clear()
        self.attempt(self.a, {self.name: "failed", self.other: "failed"})
        self.attempt(self.a, {self.name: "passed", self.other: "failed"}, number=2)
        self.added()
        self.assertEqual((self.new(), self.side("first")), ([], ("ran", "failed", ["passed"])))

    def test_a_side_with_a_gap_never_leaves_a_test_to_the_other(self):
        elsewhere = "tests/test_sibling.py"
        for run in (self.a, self.b):
            self.attempt(run, {self.name: "passed"}, file=elsewhere)
        self.attempt(self.b, {self.name: "passed", self.other: "failed"})
        path = self.attempt(self.a, {self.name: "passed"})
        good = json.loads(path.read_bytes())
        for change, name, other in (
            (None, "open", "open"), (dict(run=self.b), "open", "open"), (dict(executed=3), "open", "open"),
            # What ended before an interruption did run. What was only planned may have started.
            (dict(complete=False, exit=-9), "both", "open"), (dict(complete=False, planned=[self.name, self.other], unexecuted=[self.other]), "both", "open"),
        ):
            with self.subTest(change):
                path.unlink() if change is None else path.write_text(json.dumps({**good, **change}))
                self.assertEqual(self.added(1), {(self.file, self.name): name, (self.file, self.other): other, (elsewhere, self.name): "both"})
                self.assertEqual(self.new("unclear"), [self.other])
                self.assertIn("New failures 0 · maybe new 1", self.shown.lines[2])
                self.assertTrue(any(line.startswith("gap  first · " + self.file) for line in self.shown.lines))
        path.write_text(json.dumps(good))
        self.receipts[self.a].pop("selected")
        self.assertEqual(self.added(1)[self.file, self.other], "open")
        self.assertIn("gap  first · unknown selection", self.shown.lines)
        third = "tests/test_third.py"
        self.attempt(self.b, {self.name: "passed"}, file=third)
        self.assertEqual(self.added(1)[third, self.name], "open")
        self.assertIn(f"gap  first · {third} · attempt 1 unavailable", self.shown.lines)
        self.receipts[self.b]["attempts"].pop()
        self.receipts[self.b]["selected"].remove(third)
        self.receipts[self.a]["selected"] = [elsewhere, self.file]
        # An unfinished run, or one that lost its list, can lack anything. What it did record still counts.
        path.write_text(json.dumps(good))
        self.assertEqual(self.added()[self.file, self.other], "second")
        for change in (dict(result="incomplete"), dict(suites=[None]), dict(suites=[dict(target=self.file, state="failed/incomplete")])):
            with self.subTest(change), patch.dict(self.receipts[self.a], change):
                self.assertEqual(self.added(1), {(self.file, self.name): "both", (self.file, self.other): "open", (elsewhere, self.name): "both"})
        with patch.dict(self.receipts[self.a], result="incomplete", selected=[elsewhere], attempts=self.receipts[self.a]["attempts"][:1]):
            self.assertEqual(self.added(1), {(self.file, self.name): "open", (self.file, self.other): "open", (elsewhere, self.name): "both"})
        with patch.dict(self.receipts[self.a], attempts=None):
            self.assertEqual(set(self.added(1).values()), {"open"})
        # A sibling's lost retry can't hide a test, since only failures are repeated.
        with patch.dict(self.receipts[self.a], attempts=[*self.receipts[self.a]["attempts"]], result="failed/incomplete"):
            sibling = "test_reader.Reader.test_sibling"
            path.write_text(json.dumps({**good, "cases": [*good["cases"], dict(name=sibling, status="failed")], "planned": [self.name, sibling],
                                        "exit": 1, "failed": 1, "executed": 2}))
            self.attempt(self.a, {}, number=2, case=sibling, complete=False, exit=-9)
            self.assertEqual(self.added(1)[self.file, self.other], "second")
        # A planned test without a result is known by name even if the other run doesn't have it.
        gone = "test_reader.Reader.test_gone"
        path.write_text(json.dumps({**good, "complete": False, "planned": [self.name, gone], "unexecuted": [gone]}))
        self.assertEqual(self.added(1)[self.file, gone], "open")
        self.assertEqual(self.side("first", gone), ("open", "incomplete", []))

    def test_a_failure_that_only_the_summary_names_is_still_new(self):
        self.attempt(self.a, {self.name: "passed"})
        path = self.attempt(self.b, {self.name: "failed"})
        self.attempt(self.b, {self.name: "passed"}, number=2)
        self.receipts[self.b]["suites"] = [dict(target=self.file, state="verified-retry", firstFailure=dict(names=[self.name]))]
        self.assertEqual((self.added(), self.new("passed before")), ({(self.file, self.name): "both"}, [self.name]))
        path.unlink()
        self.assertEqual((self.added(1), self.new("passed before")), ({(self.file, self.name): "both"}, [self.name]))
        self.assertEqual(self.side("second"), ("ran", "conflicting", ["passed"]))
        # Only a retry of the first run is left. It had failed there too, or nothing would have been repeated.
        self.receipts[self.b]["suites"], self.receipts[self.b]["attempts"] = [], []
        self.attempt(self.b, {self.name: "failed"})
        self.attempt(self.a, {self.name: "passed"}, number=2)
        self.receipts[self.a]["attempts"].pop(0)
        self.assertEqual((self.added(1), self.new("unclear")), ({(self.file, self.name): "both"}, [self.name]))

    def test_a_summary_against_its_own_attempt_makes_no_failure_certain_and_hides_none(self):
        summary = [dict(target=self.file, state="failed/incomplete", firstFailure=dict(names=[self.name]))]
        for seen in ("passed", "skipped"):
            for liar, honest in ((self.b, self.a), (self.a, self.b)):
                with self.subTest(seen=seen, liar=liar):
                    for run in (self.a, self.b):
                        self.receipts[run]["attempts"].clear()
                        self.receipts[run].pop("suites", None)
                    self.attempt(liar, {self.name: seen})
                    self.attempt(honest, {self.name: "passed" if honest == self.a else "failed"})
                    self.receipts[liar]["suites"] = summary
                    self.assertEqual((self.added(1)[self.file, self.name], self.new("unclear")), ("open", [self.name]))
                    self.assertTrue(any("first failure summary disagrees with attempts" in line for line in self.shown.lines))

    def test_order_missing_runs_and_the_read_boundary(self):
        self.attempt(self.a, {self.name: "passed"})
        self.attempt(self.b, {self.name: "passed"}, file="elsewhere/test_reader.py")
        self.receipts[self.a]["selected"].append("cargo test")
        self.added()
        self.assertIn("Outside Python comparison  non-Python targets", self.shown.lines)
        self.assertEqual(tests.added(self.b, self.a).code, 1)
        self.assertIn("gap  check run order", tests.added(self.b, self.a).lines)
        self.assertEqual({c["by"] for c in tests.added(self.a, "e"*32).data["cases"]}, {"open"})
        for pair in ((self.a, self.a), ("../bad", self.b)):
            with self.assertRaises(tests.Refused):
                tests.added(*pair)
        opened, real = [], Path.open
        (self.home / ("c"*32)).mkdir()
        with patch.object(Path, "open", lambda path, *args, **options: opened.append(path) or real(path, *args, **options)):
            tests.added(self.a, self.b)
        self.assertEqual({p for p in opened if self.home in p.parents},
                         {self.home / run / "run.json" for run in (self.a, self.b)} | set(self.home.glob("*/*/attempt.json")))
        self.assertEqual(sum(p.name == "attempt.json" for p in opened), 2)

    def test_new_failures_and_gaps_come_before_a_long_list(self):
        names = [self.name + str(i).zfill(2) for i in range(30)]
        self.attempt(self.a, {self.name: "passed"})
        self.attempt(self.b, {**dict.fromkeys(names[:20], "passed"), **dict.fromkeys(names[20:], "failed")})
        for i in range(5):
            self.attempt(self.a, {self.name: "passed"}, file=f"tests/test_{i}.py", complete=False)
        self.save()
        output = []
        for flags in ([], ["--full"], ["--json"]):
            self.assertEqual(cli.run(["test", "added", self.a, self.b, *flags], out=output.append), 1)
        short, full, structured = output
        self.assertIn("New failures 10 · maybe new 0 · evidence gaps 5", short)
        self.assertEqual([short.count("\n" + label) for label in ("new failure", "gap  ")], [6, 3])
        self.assertEqual([full.count("\n" + label) for label in ("new failure", "gap  ", "only second  ", "only first  ")], [10, 5, 20, 6])
        self.assertEqual(len(json.loads(structured)["cases"]), 36)

        # A certain one isn't lost behind many that are only maybe new.
        for run in (self.a, self.b):
            self.receipts[run].update(attempts=[], selected=[])
        self.attempt(self.b, dict.fromkeys(names, "failed"))
        self.receipts[self.a]["selected"].append(self.file)
        self.attempt(self.a, {self.other: "passed"}, file="tests/test_z.py")
        self.attempt(self.b, {self.other: "failed"}, file="tests/test_z.py")
        self.added(1)
        self.assertEqual(self.shown.lines[2], "New failures 1 · maybe new 30 · evidence gaps 1")
        self.assertIn("new failure, it passed in the first run  tests/test_z.py", cli.render(self.shown))


if __name__ == "__main__":
    unittest.main()
