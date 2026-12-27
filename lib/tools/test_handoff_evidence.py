"""Compare the private handoff with the readers on the same disposable receipts."""
import json
from pathlib import Path
import shlex
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory import run as cli
from factory.commands import changes, tests
import failed_again
import guard_evidence
import test_guard_evidence as fixture


class Handoff(unittest.TestCase):
    def setUp(self):
        g = self.g = fixture.Guards()
        self.addCleanup(g.doCleanups)
        g.setUp()
        g.doc.update(scope="files-quick", started="2026-01-01T00:00:00+00:00", elapsedSeconds=1)
        self.other = "c" * 32

    def read(self, *more, selectors=(), ids=()):
        g = self.g
        g.write(g.folder / "run.json", g.doc)
        return tests.test_handoff(g.run, *more, rev=g.rev, test=selectors, escape=ids)

    def second(self, **changes):
        g = self.g
        for ref in g.doc["attempts"]:
            relative = Path(ref["log"]).with_name("attempt.json")
            row = json.loads((g.folder / relative).read_bytes())
            g.write(g.folder.parent / self.other / relative, dict(row, run=self.other))
        doc = dict(g.doc, id=self.other, started="2026-01-01T00:01:00+00:00")
        doc.update(changes)
        g.write(g.folder.parent / self.other / "run.json", doc)

    def test_same_command_and_json_for_repeated_runs_and_legacy_selection(self):
        g = self.g
        self.second()
        one = self.read(self.other, selectors=[g.selector], ids=[g.key])
        repeated = self.read(g.run, self.other, self.other, selectors=[g.selector]*2, ids=[g.key]*2)
        self.assertEqual(one.data, repeated.data)
        self.assertEqual(cli.render(one), cli.render(repeated))
        args = shlex.split(one.data["command"])[2:]
        text = []
        self.assertEqual(cli.run(args, out=text.append), 0)
        self.assertEqual(text[0], cli.render(one))
        self.assertEqual(cli.run([*args, "--json"], out=text.append), 0)
        self.assertEqual(text[1], cli.render(one, as_json=True))
        for r in one.data["runs"]:
            self.assertEqual(r["invocation"]["selectionGap"], "selection not recorded")
            self.assertEqual(r["tests"][0]["evidence"], "first pass")
            self.assertEqual(r["tests"][0]["attempts"][0]["slot"], "1"*32)
            self.assertEqual([x["execution"] for x in r["records"][0]["guards"]], ["matched", "matched"])

    def test_an_earlier_retry_and_skip_survive_a_later_clean_run(self):
        g = self.g
        self.second()
        cases = [dict(name=g.exact, status="failed"), dict(name="mod.T.test_skip", status="skipped"),
                 dict(name="mod.T.test_other", status="passed")]
        g.attempt(cases=cases, planned=[r["name"] for r in cases], exit=1, executed=2, skipped=1, failed=1)
        g.attempt(2)
        g.doc["result"] = "verified-retry"
        report = self.read(self.other, selectors=[g.selector])
        a, b = report.data["runs"]
        before, = failed_again.compare(g.run, self.other)["failures"]
        self.assertEqual(before["outcome"], "passed")
        self.assertEqual([x["status"] for x in a["tests"][0]["attempts"]], [x["status"] for x in before["original"]])
        self.assertEqual(a["tests"][0]["evidence"], "passed on retry")
        self.assertEqual(b["tests"][0]["evidence"], "first pass")
        self.assertEqual([a["python"][k] for k in ("firstFailures", "retried", "skipped", "passedInCleanAttempts")], [1, 1, 1, 0])
        self.assertEqual(b["python"]["passedInCleanAttempts"], 1)
        self.assertEqual(next(c for c in failed_again.added(g.run, self.other)["cases"] if c["name"]==g.exact)["by"], "both")
        full = cli.render(report, full=True)
        self.assertLess(full.index("#1 failed"), full.index("clean first attempts"))
        self.assertIn("#2 passed", full)

    def test_wrong_tree_and_missing_receipt_cannot_receive_credit(self):
        g = self.g
        self.second(tree="d"*40, endTree="d"*40)
        with patch.object(guard_evidence.default_run, "_out", return_value="changed.py"):
            a, b, c = self.read(self.other, "e"*32, selectors=[g.selector]).data["runs"]
            named = tests.named(g.selector, run=self.other, rev=g.rev).data
        self.assertTrue(a["invocation"]["covered"])
        self.assertEqual(b["invocation"], named["invocation"])
        self.assertFalse(b["invocation"]["covered"])
        self.assertEqual(b["tests"][0]["evidence"], "unknown")
        self.assertEqual(b["tests"][0]["uncreditedAttempts"], named["tests"][0]["uncreditedAttempts"])
        self.assertIsNone(c["invocation"])
        self.assertIn("receipt missing", c["problem"])

    def test_lost_attempt_beside_a_valid_method_and_incomplete_replay(self):
        g = self.g
        other = "test_other.py"
        g.doc["selected"].extend([other, "cargo test"])
        g.doc["attempts"].append(dict(log="9"*32+"/output.log", target=other, number=1))
        g.doc["replayEvidence"]["complete"] = False
        g.doc["guardSelection"] = [dict(escape=g.key, selector=g.selector, status="time filter")]
        report = self.read(selectors=[g.selector], ids=[g.key])
        run, = report.data["runs"]
        self.assertEqual(run["tests"][0]["evidence"], "first pass")
        self.assertEqual(run["python"]["gaps"], [dict(target=other, number=1, problem="unavailable", slot="9"*32)])
        self.assertIn("non-Python targets", run["python"]["unsupported"])
        self.assertFalse(run["replays"]["complete"])
        self.assertEqual(run["records"][0]["guards"][1]["execution"], "incomplete")
        self.assertEqual(run["recordedGuards"][0]["status"], "time filter")
        self.assertIn("9"*32, cli.render(report))

    def test_changed_guard_does_not_inherit_a_recorded_match(self):
        g = self.g
        g.doc["guardSelection"] = [dict(escape=g.key, selector=g.selector, status="matched")]
        def changed(root, rev, links):
            if any("escape" in link and link["kind"] == "python" for link in links):
                raise ValueError("changed definition")
            return g.rev, g.tree
        with patch.object(guard_evidence, "revision", side_effect=changed):
            row, = self.read(ids=[g.key]).data["runs"]
            checked = tests.compare(g.key, run=g.run, rev=g.rev).data["records"][0]
        self.assertEqual(row["recordedGuards"][0]["status"], "matched")
        self.assertEqual([s["execution"] for s in row["records"][0]["guards"]], [s["execution"] for s in checked["guards"]])
        self.assertEqual(row["records"][0]["guards"][0]["execution"], "unavailable")

    def test_reject_bad_words_and_never_copy_diagnostics_or_log_paths(self):
        g = self.g
        for bad in ("-word", "body\nline", "/absolute", "../private", "two words", "x'quoted", "x;word"):
            with self.subTest(bad=bad), self.assertRaises(tests.Refused):
                self.read(selectors=[bad+".py::X.test_a"])
        for bad in ("a"*31, "a"*32+" ", "../"+g.run):
            with self.assertRaises(tests.Refused):
                self.read(bad)
        sentinel = "/outside/private"
        g.doc.update(scope=sentinel, root=sentinel, suites=[{"target":sentinel+".py"}])
        g.doc["replayEvidence"]["cases"] = [dict(g.result, component=sentinel, status=sentinel)]
        g.doc["guardSelection"] = [dict(escape=g.key, selector=sentinel, status=sentinel)]
        g.attempt(order=[sentinel], command=[sentinel], profile={"TEST_COST":sentinel})
        real = Path.open
        def watch(path, *args, **options):
            if g.folder.parent in path.parents:
                self.assertIn(g.folder, path.parents)
                self.assertIn(path.name, ("attempt.json", "run.json"))
            return real(path, *args, **options)
        with patch.object(Path, "open", watch):
            result = self.read(selectors=[g.selector])
        for text in (cli.render(result, full=True), cli.render(result, as_json=True)):
            self.assertNotIn(sentinel, text)
            self.assertNotIn("output.log", text)
            self.assertNotIn("Escapes none", text)

    def test_long_report_expands_without_changing_evidence(self):
        g = self.g
        cases = [dict(name=f"mod.T.test_{i:02}", status="failed") for i in range(35)]
        g.attempt(cases=cases, planned=[c["name"] for c in cases], exit=1, executed=35, failed=35)
        g.doc["result"] = "failed/incomplete"
        answer = self.read()
        self.assertIn("35 initial failures", cli.render(answer))
        self.assertIn("more lines with --full", cli.render(answer))
        self.assertIn("mod.T.test_34", cli.render(answer, full=True))
        self.assertEqual(len(answer.data["runs"][0]["python"]["exceptions"]), 35)

    def test_run_id_survives_both_successful_wrappers_without_related_records(self):
        g = self.g
        summary = json.dumps(dict(run=g.run, selectedForRemeasurement=[]))
        done = tests.Said(0, f"ITL test run {g.run}\nITL test evidence {summary}\ndefault tier: 1 passed", Path("/unused"))
        with (patch.object(changes, "tool", return_value=done), patch.object(tests, "tool", return_value=done),
              patch.object(tests.load("test_costs"), "changed_paths", return_value=["one.py"]),
              patch.object(tests.load("escapes"), "lookup", return_value=[])):
            checked = changes.check()
            ran = tests.run_tests()
        self.assertEqual(checked.data["tests"]["run"], g.run)
        for answer in (checked, ran):
            self.assertEqual(answer.code, 0)
            self.assertIn(g.run, cli.render(answer))
            self.assertIn("Selected for remeasurement", cli.render(answer))
