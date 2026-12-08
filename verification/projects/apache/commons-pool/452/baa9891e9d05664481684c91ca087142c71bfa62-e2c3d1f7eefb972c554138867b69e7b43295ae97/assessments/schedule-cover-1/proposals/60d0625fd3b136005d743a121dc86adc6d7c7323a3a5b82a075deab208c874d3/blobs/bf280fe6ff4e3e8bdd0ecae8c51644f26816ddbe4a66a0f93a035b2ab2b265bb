"""The review's reading of a case's schedule exploration: what it accepts, and what it refuses."""
import copy
import gzip
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "examples/tools"))

import project_schedule_cover  # noqa: E402
from project_pr import Problem  # noqa: E402
from targets.test_schedule_explorer import LOCKED, RACY, covered  # noqa: E402

ORIGINAL = "ab" * 32


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Case:
    """A case folder with one registered claim, and one collected exploration a side."""

    def __init__(self, root, programs, expected):
        self.directory = Path(root)
        self.out = self.directory / "runs/job-1"
        scenario = self.directory / "public/scenario/Counter.java"
        scenario.parent.mkdir(parents=True)
        scenario.write_text("final class Counter { }\n")
        self.source = sha(scenario.read_bytes())
        self.question = {"schema": "schedule-cover-question/v1", "claims": [{
            "claim": "C.1", "scenario": {"class": "program", "source": "public/scenario/Counter.java", "sha256": self.source},
            "actors": 2, "allowed": ["x=2"], "expected": expected}]}
        self.write_question()
        self.raw = {"job": "job-1", "classpath": {"pins": {side: [{"file": f"{side}/counter.jar", "sha256": ORIGINAL}] for side in programs}}}
        for side, program in programs.items():
            folder = self.out / "cover" / side
            folder.mkdir(parents=True)
            receipt, records = covered(program)
            self.store(side, receipt, records)
            (folder / "classpath.json").write_text(json.dumps([
                {"file": f"{side}/counter.jar", "sha256": ORIGINAL, "role": "original"},
                {"file": "scenario", "sha256": "cd" * 32, "role": "scenario", "sourceSha256": self.source}]))

    def write_question(self):
        path = self.directory / "schedule-cover.json"
        path.write_text(json.dumps(self.question))
        self.plan = {"claims": [{"id": "C.1"}], "route": {"scheduleCover": {"path": "schedule-cover.json", "sha256": sha(path.read_bytes())}}}

    def store(self, side, receipt, records):
        folder = self.out / "cover" / side
        with gzip.open(folder / "runs.jsonl.gz", "wt") as lines:
            lines.write("".join(json.dumps(record) + "\n" for record in records))
        receipt = {**receipt, "timedWaits": None, "records": {"file": "runs.jsonl.gz", "sha256": sha((folder / "runs.jsonl.gz").read_bytes())}}
        (folder / "receipt.json").write_text(json.dumps(receipt))
        return receipt

    def records(self, side):
        with gzip.open(self.out / "cover" / side / "runs.jsonl.gz", "rt") as lines:
            return [json.loads(line) for line in lines]

    def qualify(self, side):
        row = {"claim": "C.1", "side": side, "kind": "schedule-cover", "receipt": f"runs/job-1/cover/{side}/receipt.json"}
        return project_schedule_cover.qualify(self.directory, self.directory, row, self.plan, self.raw, self.out)


class Qualification(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.case = Case(self.temp.name, {"parent": RACY, "fix": LOCKED}, {"parent": "refuted", "fix": "established"})

    def test_a_cover_and_a_counterexample_are_each_read_again_and_held_to_the_prediction(self):
        fix, parent = self.case.qualify("fix"), self.case.qualify("parent")
        self.assertEqual((fix["kind"], fix["conclusion"], fix["scheduleCover"]["verdict"]), ("schedule cover", "matched", "established"))
        self.assertEqual((parent["kind"], parent["conclusion"]), ("schedule counterexample", "matched"))
        self.assertEqual(parent["scheduleCover"]["witness"]["observation"], "x=1")
        self.assertTrue(parent["scheduleCover"]["witness"]["replayed"])
        self.assertEqual(fix["scheduleCover"]["originals"], [{"file": "counter.jar", "sha256": ORIGINAL}])
        self.assertIn("Every schedule of 2 actor(s)", project_schedule_cover.sentence(fix))
        self.assertIn("ends in `x=1`", project_schedule_cover.sentence(parent))

    def test_a_result_against_its_prediction_is_an_unexpected_difference(self):
        wrong = Case(self.temp.name + "-wrong", {"parent": LOCKED, "fix": RACY}, {"parent": "refuted", "fix": "established"})
        self.addCleanup(lambda: __import__("shutil").rmtree(wrong.directory, ignore_errors=True))
        self.assertEqual((wrong.qualify("fix")["kind"], wrong.qualify("fix")["conclusion"]), ("schedule counterexample", "unexpected difference"))
        self.assertEqual((wrong.qualify("parent")["kind"], wrong.qualify("parent")["conclusion"]), ("schedule cover", "unexpected difference"))

    def test_an_exploration_that_met_a_refusal_is_an_open_row_with_its_first_stop(self):
        receipt, records = covered(LOCKED)
        explored = [r for r in records if "replayOf" not in r][:1]
        explored[0]["terminal"] = {"kind": "refused", "class": "jdk-summary", "at": "T0.run()V:3", "why": "a call with no registered effect."}
        self.case.store("fix", {**receipt, "complete": False, "runs": 1, "transitions": len(explored[0]["events"]), "terminals": [], "replays": [],
                                "refusal": {**explored[0]["terminal"], "run": 0}}, explored)
        row = self.case.qualify("fix")
        self.assertEqual((row["kind"], row["conclusion"]), ("open", "open"))
        self.assertIn("First stop, `jdk-summary`: a call with no registered effect. At `T0.run()V:3`", row["blocker"])

    def test_an_outside_observation_of_a_search_that_stopped_short_counts_when_it_was_run_again(self):
        from targets import schedule_explorer
        records = []
        short = schedule_explorer.cover(RACY.run, 2, records.append, max_runs=2)
        receipt = {"schema": schedule_explorer.SCHEMA, "scenario": "program", "actors": 2, **short}
        self.case.store("parent", receipt, records)
        row = self.case.qualify("parent")
        self.assertEqual((row["kind"], row["conclusion"], row["scheduleCover"]["witness"]["replayed"]), ("schedule counterexample", "matched", True))
        # without its second run the same observation refutes nothing: the row is open at the search's stop
        self.case.store("parent", {**receipt, "replays": []}, [r for r in records if "replayOf" not in r])
        row = self.case.qualify("parent")
        self.assertEqual((row["kind"], row["conclusion"], row["scheduleCover"]["outside"]), ("open", "open", ["x=1 | returned,returned"]))
        self.assertIn("stopped short: 2 runs made", row["blocker"])

    def refused(self, pattern, side="fix"):
        with self.assertRaisesRegex(Problem, pattern):
            self.case.qualify(side)

    def test_what_is_not_registered_or_not_the_original_is_refused(self):
        case = self.case
        plan = copy.deepcopy(case.plan)
        case.plan = {"claims": plan["claims"], "route": {}}
        self.refused("needs `route.scheduleCover`")
        case.plan = plan
        case.plan["route"]["scheduleCover"]["sha256"] = "0" * 64
        self.refused("not the file the plan registers")
        case.write_question()
        case.raw["classpath"]["pins"]["fix"][0]["sha256"] = "ef" * 32          # the job ran another archive
        self.refused("not the original archives")
        case.raw["classpath"]["pins"]["fix"][0]["sha256"] = ORIGINAL
        (case.directory / "public/scenario/Counter.java").write_text("final class Counter { int changed; }\n")
        self.refused("scenario's source is not the registered one")
        (case.directory / "public/scenario/Counter.java").write_text("final class Counter { }\n")
        case.question["claims"][0]["actors"] = 3
        case.write_question()
        self.refused("another scenario, actor count or wait rule")
        case.question["claims"][0]["actors"] = 2
        case.question["claims"][0]["expected"] = {"fix": "established"}
        case.write_question()
        self.refused("no registered schedule-cover question for the parent side", side="parent")
        case.question["claims"][0]["allowed"] = []
        case.write_question()
        self.refused("register the scenario")

    def test_records_that_do_not_hold_or_were_changed_are_refused(self):
        case = self.case
        receipt = json.loads((case.out / "cover/parent/receipt.json").read_text())
        records = case.records("parent")
        kept = [r for r in records if "replayOf" in r or r["terminal"]["observation"] != "x=1"]
        case.store("parent", {**receipt, "runs": len([r for r in kept if "replayOf" not in r]),
                              "transitions": sum(len(r["events"]) for r in kept if "replayOf" not in r),
                              "terminals": [t for t in receipt["terminals"] if t["observation"] != "x=1"]}, kept)
        self.refused("do not hold: .*no run takes", side="parent")           # the order that loses the update was taken out
        folder = case.out / "cover/fix"
        with gzip.open(folder / "runs.jsonl.gz", "at") as lines:
            lines.write("{}\n")
        self.refused("not the ones the schedule-cover receipt names")
        blind = json.loads((folder / "receipt.json").read_text())
        case.store("fix", {**blind, "blind": [0xb5]}, [r for r in case.records("fix") if r])
        self.refused("another scenario, actor count or wait rule")


if __name__ == "__main__":
    unittest.main()
