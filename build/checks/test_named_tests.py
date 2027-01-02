"""Ask for tests by name in made-up runs. The real runner writes their receipts, only its test processes are made up."""
from collections import Counter
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks import (  # noqa: E402
    failed_again,
    guard_evidence,
    quick_tests,
    run_evidence,
    test_costs,
    unittest_evidence,
)
from factory import run as cli  # noqa: E402
from factory.commands import tests  # noqa: E402
import git_objects  # noqa: E402

FLOW, SAME = "verification/test_flow.py", "other/test_flow.py"
READS, BASELINE, ALIKE = FLOW + "::Flow.test_reads", FLOW + "::Flow.test_baseline", SAME + "::Flow.test_baseline"
KEY = "esc-" + "a" * 32


class Named(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ, ITL_TEST_RUNS=str(self.root / "runs")))
        self.enterContext(patch.object(tests, "ROOT", self.root))
        self.enterContext(patch.object(run_evidence, "tree_rss", return_value=0))
        self.enterContext(patch.object(run_evidence, "reports", side_effect=AssertionError("read other runs")))
        self.rev, self.tree = "0" * 40, "b" * 40
        body = "import unittest\nclass Flow(unittest.TestCase):\n{}    def test_reads(self): pass\n    def test_baseline(self): pass\n"
        # One test is a guard of a made-up record, so both views can be asked about it. The others have no record.
        self.write(FLOW, body.format(f"    # guards: {KEY}\n"))
        self.write(SAME, body.format(""))
        self.write("lib/tests/costs.json", json.dumps(dict(rust=[], python=[
            dict(file=file, name="Flow.test_" + name, tier=tier) for file in (FLOW, SAME) for name, tier in (("reads", "unit"), ("baseline", "tool"))])))
        self.write(f"llm-dlc/regressions/{KEY}.json", json.dumps(dict(
            id=KEY, stage="review", symptom="omission", paths=["flow.py"], evidence="flow.md", next="look", guards=[dict(selector=READS)])))
        self.commit()
        self.enterContext(patch.multiple(git_objects, git=self.git, tree_files=lambda root, jj, wanted: {(rev, path): self.saved.get(path) for rev, path in wanted}))

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def commit(self):
        self.saved = {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob("*") if p.is_file() and "runs" not in p.parts}

    def git(self, root, *args):
        self.assertIn(args, [("rev-parse", "--verify", self.rev + end) for end in ("^{commit}", "^{tree}")])
        return SimpleNamespace(stdout=(self.rev if args[-1].endswith("commit}") else self.tree).encode())

    def ran(self, *files, tier="tool", timings=None):
        """The ID of a run of FILES: for each its path and how its tests end, one word per attempt. A test without a word isn't started."""
        modules = {file: test_costs._module_for(self.root / file) for file, _ in files}
        ends = {file: {f"{modules[file][2]}.Flow.test_{name}": words.split() for name, words in cases.items()} for file, cases in files}

        def start(argv, *, env, cwd, stdout, **_):
            top = Path(cwd) / env["PYTHONPATH"].split(os.pathsep)[0] if timings is not None or tier in ("proof", "timing") else Path(cwd)
            cases = ends[(top / (argv[3].replace(".", "/") + ".py")).relative_to(self.root).as_posix()]
            only = set(filter(None, env.get("ITL_TESTS_ONLY", "").split("\n")))
            omitted = set(env.get("ITL_TESTS_LEFT_OUT", "").splitlines())
            cases = [dict(name=name, status=words.pop(0)) for name, words in cases.items()
                     if words and unittest_evidence.name(name) not in omitted and (not only or unittest_evidence.name(name) in only)]
            to = Path(argv[2])
            to.with_name("plan.json").write_text(json.dumps([c["name"] for c in cases]))
            to.write_text(json.dumps(dict(cases=cases, fixtureErrors=[], setup={})))
            return SimpleNamespace(returncode=int(any(c["status"] in ("failed", "error") for c in cases)))

        runs = [(file, [sys.executable, "-m", "unittest", module], dict(TEST_COST=tier, JVMCONTRACT_TEST_TIER=tier), top)
                for file, (top, _, module) in modules.items()]
        if tier in ("proof", "timing"):
            inventory = json.loads((self.root / "lib/tests/costs.json").read_bytes())
            runs = test_costs.tier_runs(tier, inventory, root=self.root, only="python")
        with contextlib.redirect_stdout(io.StringIO()), patch.object(run_evidence.subprocess, "run", start):
            if timings is not None:
                return self.quick(modules, timings)
            journal = run_evidence.Run(self.root, "fixture", [file for file, _ in files], self.tree, {})
            failed, flaky, suites = test_costs.python_results(runs, journal, True, 1, self.root, {})
            journal.doc.update(treeVerified=True, endTree=self.tree)
            journal.finish(suites, failed, flaky)
        return journal.id

    def quick(self, files, timings):
        evidence = {}
        own = self.root / "scratch"
        own.mkdir(exist_ok=True)
        with (patch.dict(os.environ, ITL_TEST_GUARD_ROOT=str(own), ITL_TEST_USES="0"),
              patch.object(guard_evidence.default_run, "tree_of", return_value=(self.tree, self.rev)),
              patch.object(test_costs, "changed_selection", return_value=(None, dict.fromkeys(files, "fixture"))),
              patch.object(quick_tests, "times", return_value=timings) as read,
              patch.object(quick_tests, "save")):
            test_costs.run_tier("default", self.root/"lib/tests/costs.json", self.root, only="python",
                                tests=["fixture"], changed=["part.py"], parents=["base"], evidence=evidence)
            read.assert_called_once()
        return evidence["id"]

    def ask(self, run, *selectors, rev=None):
        """The evidence for each of SELECTORS. The linked one has to have the verdict that `test guards` gives it."""
        shown = tests.named(*selectors, run=run, rev=rev or self.rev)
        rows = shown.data["tests"]
        self.assertEqual([r["selector"] for r in rows], list(selectors))
        self.assertEqual(shown.code, 0 if all(r["evidence"] == "first pass" for r in rows) else 1)
        for row in rows:
            if row["selector"] == READS:
                guard = tests.guards(run=run, rev=rev or self.rev, escape=KEY)
                self.assertEqual(row["execution"], guard.data["guards"][0]["execution"] if guard.data["guards"] else "unavailable")
        self.shown = shown
        return [r["evidence"] for r in rows]

    def seen(self, row=0):
        return [a["status"] for a in self.shown.data["tests"][row]["attempts"]]

    def change(self, run, target, number=1, **fields):
        """Edit the attempt NUMBER at TARGET afterwards, and give its path."""
        for path in (self.root / "runs" / run).glob("*/attempt.json"):
            row = json.loads(path.read_bytes())
            if (row["target"], row["number"]) == (target, number):
                path.write_text(json.dumps({**row, **fields}))
                return path
        self.fail("no such attempt")

    def test_equal_counts_never_tell_which_method_ran(self):
        first = self.ran((FLOW, dict(reads="passed")), (SAME, dict(reads="passed", baseline="passed")))
        second = self.ran((FLOW, dict(baseline="passed")), (SAME, dict(reads="passed", baseline="passed")))
        counts = [Counter(json.loads((self.root / "runs" / run / "run.json").read_bytes())["suites"][n]["executed"] for n in (0, 1)) for run in (first, second)]
        self.assertEqual(counts[0], counts[1])
        self.assertEqual(self.ask(first, READS, BASELINE, ALIKE), ["first pass", "case absent", "first pass"])
        self.assertEqual(self.ask(second, READS, BASELINE, ALIKE), ["case absent", "first pass", "first pass"])
        # A namesake in another file proves nothing, and only a run without the file says that the file is absent.
        third = self.ran((SAME, dict(baseline="passed")))
        self.assertEqual(self.ask(third, READS, BASELINE, ALIKE), ["file absent", "file absent", "first pass"])
        self.assertEqual(self.ask(third, ALIKE), ["first pass"])

    def test_a_retry_a_failure_and_a_sibling_stay_apart(self):
        for reads, baseline, expected, seen in (
            ("failed passed", "passed", ["passed on retry", "unknown"], ["failed", "passed"]),
            ("error failed", "passed", ["failure", "unknown"], ["error", "failed"]),
            ("skipped", "passed", ["skip", "first pass"], ["skipped"]),
            # The file ended with an error, so its passed test has no clean attempt. The answer still shows that it passed.
            ("passed", "failed passed", ["unknown", "passed on retry"], ["passed"]),
            ("failed passed", "failed failed", ["passed on retry", "failure"], ["failed", "passed"]),
        ):
            with self.subTest(reads=reads, baseline=baseline):
                self.assertEqual(self.ask(self.ran((FLOW, dict(reads=reads, baseline=baseline))), READS, BASELINE), expected)
                self.assertEqual(self.seen(), seen)
                self.assertEqual([r.get("problem") for r in self.shown.data["tests"]],
                                 ["it passed, and another test of its file failed in that attempt" if e == "unknown" else None for e in expected])

    # guards: esc-590ebfaf4cff4d2eb908a9bb67d65daa
    def test_the_runner_and_readers_agree_on_each_shared_retry(self):
        selectors = [READS, BASELINE, FLOW + "::Flow.test_peer"]
        self.write(FLOW, "import unittest\nclass Flow(unittest.TestCase):\n" + "".join(
            f"    # guards: {KEY}\n    def test_{name}(self): pass\n" for name in ("reads", "baseline", "peer")))
        self.write("lib/tests/costs.json", json.dumps(dict(rust=[], python=[
            dict(file=FLOW, name=s.split("::")[1], tier="tool") for s in selectors])))
        self.write(f"llm-dlc/regressions/{KEY}.json", json.dumps(dict(
            id=KEY, stage="review", symptom="retry", paths=["part.py"], evidence="flow.md", next="check",
            guards=[dict(selector=s) for s in selectors])))
        self.commit()
        for a, b in (("passed", "failed"), ("failed", "passed"), ("passed", "passed"), ("failed", "failed")):
            with self.subTest(a=a, b=b):
                run = self.ran((FLOW, dict(reads="failed " + a, baseline="failed " + b, peer="passed")),
                               timings={FLOW: {"Flow.test_reads": [0.01]}})
                receipt = json.loads((self.root / "runs" / run / "run.json").read_bytes())
                suite, = receipt["suites"]
                recovered = [s == "passed" for s in (a, b)]
                state = "verified-retry" if all(recovered) else "failed/incomplete"
                self.assertEqual((receipt["result"], suite["state"]), (state, state))
                if not all(recovered):
                    self.assertEqual(suite.get("recoveredCases", []),
                                     ["test_flow.Flow.test_" + n for n, ok in zip(("reads", "baseline"), recovered) if ok])
                expected = ["retry-only" if ok else "mismatch" for ok in recovered] + ["incomplete"]
                self.assertEqual([g["status"] for g in receipt["guardSelection"]], expected)
                guards = tests.guards(run=run, rev=self.rev, escape=KEY)
                compare = tests.compare(KEY, run=run, rev=self.rev)
                self.assertEqual((guards.code, compare.code), (1, 1))
                for rows in (guards.data["guards"], compare.data["records"][0]["guards"]):
                    self.assertEqual([g["execution"] for g in rows], expected)
                self.assertEqual(self.ask(run, *selectors),
                                 ["passed on retry" if ok else "failure" for ok in recovered] + ["unknown"])

    # guards: esc-f5ca6b8ab53649f1b588597fde02a596
    def test_shared_retries_use_the_tiers_own_method_filters(self):
        for tier in ("proof", "timing"):
            with self.subTest(tier=tier):
                self.write("lib/tests/costs.json", json.dumps(dict(rust=[], python=[
                    dict(file=FLOW, name=s.split("::")[1], tier=tier) for s in (READS, BASELINE)])))
                self.commit()
                run = self.ran((FLOW, dict(reads="failed passed", baseline="failed failed")), tier=tier)
                self.assertEqual(self.ask(run, READS, BASELINE), ["passed on retry", "failure"])
                paths = [self.change(run, FLOW, number) for number in (1, 2)]
                rows = [json.loads(p.read_bytes()) for p in paths]
                filters = ["-k", "Flow.test_reads", "-k", "Flow.test_baseline"]
                self.assertEqual([row["command"][4:] for row in rows], [filters, filters])
                for arguments in ((filters, filters[::-1]), (filters, filters[:2]), ([], []),
                                  (filters[:-1], filters[:-1]), (filters[:2], filters[:2]), (["-q", "x"], ["-q", "x"])):
                    for path, row, args in zip(paths, rows, arguments):
                        path.write_text(json.dumps(dict(row, command=row["command"][:4] + args)))
                    self.assertEqual(self.ask(run, READS), ["unknown"], arguments)

    # guards: esc-590ebfaf4cff4d2eb908a9bb67d65daa esc-b16b8ace910743f09163e7fefdb7127d
    def test_conflicting_shared_retries_never_show_a_recovery(self):
        run = self.ran((FLOW, dict(reads="error passed", baseline="failed error", peer="passed")))
        folder = self.root / "runs" / run
        doc = json.loads((folder / "run.json").read_bytes())
        link = dict(kind="python", target=FLOW, name="test_flow.Flow.test_reads", tier="unit", pending=False)
        first, retry = doc["attempts"]
        paths = [(folder / ref["log"]).with_name("attempt.json") for ref in (first, retry)]
        one, two = [json.loads(path.read_bytes()) for path in paths]

        def check(receipt=doc):
            return guard_evidence.assess(folder, receipt, link, self.tree, self.root)

        self.assertEqual(check(), "retry-only")
        self.assertEqual(check(dict(doc, recovered={})), "incomplete")
        self.assertNotIn(check(dict(doc, selected=[FLOW, FLOW])), ("retry-only", "matched"))
        self.assertNotIn(check(dict(doc, suites=[dict(doc["suites"][0], recoveredCases=[])])), ("retry-only", "matched"))
        for refs in ([first], [retry], [first, retry, retry], [first, first, retry], []):
            self.assertNotIn(check(dict(doc, attempts=refs)), ("retry-only", "matched"))
        for path, original in zip(paths, (one, two)):
            for change in (dict(executed=42), dict(failed=0.0), dict(exit=9, termination={"exit": 9}),
                           dict(termination={"signal": 9}), dict(complete=False), dict(fixtureErrors=[{}]),
                           dict(unexecuted=[link["name"]]), dict(profile={"TEST_COST": "tool"}),
                           dict(planned=original["planned"][:-1]), dict(case=link["name"]),
                           dict(command=original["command"][:-1] + ["wrong_module"]), dict(cwd="/wrong")):
                path.write_text(json.dumps(dict(original, **change)))
                self.assertNotIn(check(), ("retry-only", "matched"), change)
            path.write_text(json.dumps(original))
        paths[1].write_text(json.dumps(dict(two, termination={"signal": 9})))
        self.assertEqual(self.ask(run, READS), ["unknown"])
        self.assertIn("does not establish a valid retry", self.shown.data["tests"][0]["problem"])
        # Even a consistent plan and total cannot substitute a different sibling or explain an exit with no failure.
        passed, failed = two["cases"]
        for cases in ([passed, dict(failed, status="passed")], [passed, dict(failed, name=one["planned"][2])],
                      [passed, failed, failed], [passed], [passed, dict(failed, status="skipped")]):
            names = [c["name"] for c in cases]
            paths[1].write_text(json.dumps(dict(two, planned=names, order=names, cases=cases, **run_evidence.counts(cases))))
            self.assertNotIn(check(), ("retry-only", "matched"))

    def test_an_attempt_that_contradicts_itself_is_unknown_whatever_the_verdict(self):
        for reads, verdict, fields in (("failed passed", "retry-only", dict(executed=5)), ("failed failed", "mismatch", dict(executed=5)),
                                       ("skipped", "skipped", dict(executed=5)), ("passed", "matched", dict(case="test_flow.Flow.test_baseline"))):
            with self.subTest(verdict):
                run = self.ran((FLOW, dict(reads=reads)))
                self.change(run, FLOW, **fields)
                self.assertEqual(self.ask(run, READS), ["unknown"])
                row, = self.shown.data["tests"]
                self.assertEqual((row["execution"], row["problem"]), (verdict, "attempt 1 is conflicting"))
                self.assertIn(f"#1 conflicting (observed {reads.split()[0]}) [tool]", cli.render(self.shown))
        # It failed at first. Whether it did again is open.
        for fields, state in ((dict(executed=5), "conflicting"), (dict(complete=False), "incomplete")):
            run = self.ran((FLOW, dict(reads="failed failed")))
            self.change(run, FLOW, 2, **fields)
            self.assertEqual((self.ask(run, READS), self.seen()), (["unknown"], ["failed", state]))
            self.assertEqual(self.shown.data["tests"][0]["problem"], f"attempt 2 is {state}")
        # Nothing failed in a retry of a test that had been skipped, so no other test is blamed.
        run, name = self.ran((FLOW, dict(reads="skipped", baseline="failed passed"))), "test_flow.Flow.test_reads"
        self.change(run, FLOW, 2, case=None, planned=[name], cases=[dict(name=name, status="passed")])
        self.assertEqual((self.ask(run, READS), self.seen()), (["unknown"], ["skipped", "passed"]))
        self.assertEqual(self.shown.data["tests"][0]["problem"], "the run's evidence for it is incomplete")
        # What the record doesn't show stays open: neither that the test ran nor which tier the run was for.
        run = self.ran((FLOW, dict(baseline="passed")))
        self.change(run, FLOW, executed=0)
        self.assertEqual((self.ask(run, READS), self.shown.data["tests"][0]["problem"]), (["unknown"], "attempt 1 is conflicting"))
        self.assertNotIn("observed", self.shown.data["tests"][0]["attempts"][0])
        run = self.ran((FLOW, dict(reads="passed")))
        self.change(run, FLOW, profile={})
        self.assertEqual((self.ask(run, READS), self.shown.data["tests"][0]["problem"]), (["unknown"], "its attempt doesn't say for which tier it ran"))

    def test_a_test_of_a_slower_tier_needs_a_run_of_that_tier(self):
        run = self.ran((FLOW, dict(reads="passed", baseline="skipped")), tier="unit")
        self.assertEqual(self.ask(run, READS, BASELINE), ["first pass", "skip"])
        run = self.ran((FLOW, dict(reads="passed", baseline="passed")), tier="unit")
        self.assertEqual(self.ask(run, READS, BASELINE), ["first pass", "unknown"])
        self.assertIn("#1 passed [unit] · it passed under TEST_COST=unit, which isn't for its tier", cli.render(self.shown))
        run = self.ran((FLOW, dict(baseline="failed passed")))
        self.change(run, FLOW, 2, profile=dict(TEST_COST="unit"))
        self.assertEqual((self.ask(run, BASELINE), self.seen()), (["unknown"], ["failed", "passed"]))
        self.assertIn("TEST_COST=unit", self.shown.data["tests"][0]["problem"])

    # guards: esc-798abc5fbd0147ffb6cadf7311c55484
    def test_a_limit_of_one_test_leaves_the_others_their_results(self):
        both = dict(reads="passed", baseline="passed")
        run = self.ran((FLOW, both), (SAME, both))
        wrong = {FLOW + "::Flow.test_gone": "inventory", "other/flow.py::Flow.test_reads": "inventory", "lib/tests/read.rs::reads": "not a Python test",
                 "replays/demo/case.json": "not a Python test", FLOW: "inventory"}
        self.assertEqual(self.ask(run, READS, *wrong, ALIKE), ["first pass", *["unknown"] * len(wrong), "first pass"])
        for row, why in zip(self.shown.data["tests"][1:], wrong.values()):
            self.assertIn(why, row["problem"])
        self.assertEqual(self.ask(run, READS), ["first pass"])

        # The test file here isn't the one of the commit, or the register had another tier there.
        (self.root / SAME).write_text((self.root / SAME).read_text() + "\n")
        self.assertEqual(self.ask(run, READS, BASELINE, ALIKE), ["first pass", "first pass", "unknown"])
        self.assertIn("differs from that revision", self.shown.data["tests"][2]["problem"])
        self.commit()
        self.saved["lib/tests/costs.json"] = self.saved["lib/tests/costs.json"].replace(b'"tier": "tool"', b'"tier": "unit"', 1)
        self.assertEqual(self.ask(run, READS, BASELINE, ALIKE), ["first pass", "unknown", "first pass"])
        self.assertIn("tier differs", self.shown.data["tests"][1]["problem"])
        self.commit()

        # A test's full name depends on the packages around it. An empty __init__.py is one.
        self.write("verification/__init__.py", "")
        self.assertEqual(self.ask(run, READS, ALIKE), ["unknown", "first pass"])
        self.assertIn("packages", tests.guards(run=run, rev=self.rev, escape=KEY).data["problem"])
        (self.root / "verification/__init__.py").unlink()
        self.write("other/__init__.py", "")
        self.assertEqual(self.ask(run, READS, ALIKE), ["first pass", "unknown"])
        self.assertIn("packages", self.shown.data["tests"][1]["problem"])
        self.commit()
        packed = self.ran((SAME, both))
        self.assertEqual(self.ask(packed, ALIKE), ["first pass"])
        self.assertEqual(self.shown.data["tests"][0]["name"], "other.test_flow.Flow.test_baseline")
        (self.root / "other/__init__.py").unlink()
        self.assertEqual(self.ask(packed, ALIKE), ["unknown"])
        self.commit()

        for damage in ("{", json.dumps(dict(run="another"))):
            path = self.change(run, SAME)
            whole = path.read_text()
            path.write_text(damage)
            self.assertEqual(self.ask(run, READS, ALIKE), ["first pass", "unknown"])
            self.assertEqual(self.seen(1), ["unavailable"])
            path.write_text(whole)
        self.change(run, SAME, complete=False)
        self.assertEqual(self.ask(run, READS, ALIKE), ["first pass", "unknown"])

    def test_a_run_that_does_not_cover_the_commit_shows_nothing(self):
        run = self.ran((FLOW, dict(reads="passed", baseline="passed")))
        file = self.root / "runs" / run / "run.json"
        whole = json.loads(file.read_bytes())
        with patch.object(guard_evidence.default_run, "_out", return_value="flow.py"):
            for change, why in ((dict(tree="d" * 40), "does not cover"), (dict(endTree="d" * 40), "does not cover"), (dict(treeVerified=False), "tree unverified"),
                                (dict(result="incomplete"), "result incomplete"), (dict(id="c" * 32), "wrong schema or run ID")):
                with self.subTest(change):
                    file.write_text(json.dumps({**whole, **change}))
                    self.assertEqual(self.ask(run, READS, BASELINE), ["unknown"] * 2)
                    self.assertIn(why, cli.render(self.shown))
                    self.assertEqual(self.seen(), [])
        file.write_text(json.dumps(whole))
        for other, rev, why in (("f" * 32, self.rev, "unavailable"), ("../" + run, self.rev, "32 hex digits"), (run, "main", "12 hex digits")):
            self.assertEqual(self.ask(other, READS, rev=rev), ["unknown"])
            self.assertIn(why, self.shown.data["problem"])
        with self.assertRaises(tests.Refused):
            tests.named(run=run, rev=self.rev)

    def test_it_opens_only_the_receipt_and_the_attempts_of_the_named_files(self):
        both = dict(reads="failed passed", baseline="passed")
        run, _ = self.ran((FLOW, dict(both)), (SAME, dict(both))), self.ran((FLOW, dict(both)))
        opened, real = [], Path.open

        def watch(path, *args, **options):
            opened.append(path)
            return real(path, *args, **options)

        with patch.object(Path, "open", watch):
            shown = tests.named(READS, run=run, rev=self.rev)
        self.assertEqual(shown.data["tests"][0]["evidence"], "passed on retry")
        folder = self.root / "runs" / run
        mine = {p for p in folder.glob("*/attempt.json") if json.loads(p.read_bytes())["target"] == FLOW}
        self.assertEqual({p for p in opened if self.root / "runs" in p.parents}, {folder / "run.json", *mine})
        self.assertEqual(len(mine), 2)

    def test_the_command_takes_names_and_gives_the_same_as_data(self):
        run, said = self.ran((FLOW, dict(reads="passed", baseline="failed passed"))), []
        words = ["test", "named", BASELINE, "--run", run, "--rev", self.rev]
        self.assertEqual(cli.run(words, out=said.append), 1)
        self.assertIn(f"  passed on retry · tool · {BASELINE} · #1 failed [tool], #2 passed [tool]", said[0].splitlines())
        self.assertEqual(cli.run([*words, "--json"], out=said.append), 1)
        row, = json.loads(said[1])["tests"]
        self.assertEqual((row["evidence"], row["execution"], row["name"]), ("passed on retry", "retry-only", "test_flow.Flow.test_baseline"))

    # guards: esc-977eddc307fc4ca4b2ba3c175f9c5894
    def test_the_filter_cannot_include_a_method_reserved_for_another_tier(self):
        path = self.root / "lib/tests/costs.json"
        inventory = json.loads(path.read_bytes())
        entry = next(r for r in inventory["python"] if r["file"] == FLOW and r["name"] == "Flow.test_baseline")
        for tier, pending in (("timing", False), ("proof", False), ("proof", True), ("tool", False)):
            with self.subTest(tier=tier, pending=pending):
                entry.update(tier=tier, retier="pending" if pending else None)
                path.write_text(json.dumps(inventory))
                self.commit()
                included = pending or tier == "tool"
                run = self.ran((FLOW, dict(reads="passed", baseline="passed" if included else "skipped")),
                               timings={FLOW: {"Flow.test_reads": [0.1], "Flow.test_baseline": [0.1]*3}})
                self.assertEqual(self.ask(run, BASELINE), ["first pass" if included else "skip"])
                expected = "included" if included else "other tier"
                self.assertEqual(self.shown.data["tests"][0]["selection"]["state"], expected)
                self.assertIn("Selection " + expected, cli.render(self.shown))

    # guards: esc-0cee3c29961447d497b095b835ba5653
    def test_an_unrelated_registration_without_a_file_cannot_hide_a_named_attempt(self):
        run = self.ran((FLOW, dict(baseline="passed")), timings={FLOW: {"Flow.test_baseline": [0.05]}})
        path = self.root / "lib/tests/costs.json"
        inventory = json.loads(path.read_bytes())
        inventory["python"].append(dict(name="Other.test_unrelated", tier="unit"))
        path.write_text(json.dumps(inventory))
        self.assertEqual(self.ask(run, BASELINE), ["first pass"])
        self.assertEqual(self.shown.data["tests"][0]["selection"]["state"], "included")

    def test_quick_choices_preserve_the_invocation_and_both_kinds_of_absence(self):
        slow = [0.4, 0.51, 0.48]
        times = {FLOW: {"Flow.test_reads": slow, "Flow.test_baseline": [0.3, 0.2, 0.32], "Flow.test_gone": slow},
                 SAME: {"Flow.test_reads": slow, "Flow.test_baseline": slow}}
        run = self.ran((FLOW, dict(reads="passed", baseline="passed")), (SAME, dict(reads="passed")), timings=times)
        with patch.object(quick_tests, "times", side_effect=AssertionError("read current timings")):
            self.assertEqual(self.ask(run, READS, BASELINE, ALIKE), ["case absent", "first pass", "file absent"])
        info = self.shown.data["invocation"]
        self.assertEqual((info["scope"], info["drawCount"], info["testedTree"], info["endTree"]),
                         ("changed-quick", 0, self.tree, self.tree))
        self.assertTrue(info["covered"] and info["treeVerified"])
        a, b, c = (r["selection"] for r in self.shown.data["tests"])
        self.assertEqual([a["state"], b["state"], c["state"]], ["filtered", "included", "filtered"])
        self.assertTrue(a["overLimit"])
        self.assertEqual((b["minimumSeconds"], b["overLimit"]), (0.2, False))
        self.assertNotEqual(b["roster"], c["roster"])
        self.assertNotIn("test_gone", (self.root/"runs"/run/"run.json").read_text())

    def test_uncovered_pass_and_missing_slot_survive_without_credit(self):
        run = self.ran((FLOW, dict(reads="passed")), (SAME, dict(baseline="passed")))
        receipt = self.root/"runs"/run/"run.json"
        doc = json.loads(receipt.read_bytes())
        other = "c" * 40
        receipt.write_text(json.dumps(dict(doc, tree=other, endTree=other)))
        with patch.object(guard_evidence.default_run, "_out", return_value="flow.py"):
            self.assertEqual(self.ask(run, READS), ["unknown"])
        self.assertEqual(self.seen(), [])
        self.assertEqual(self.shown.data["invocation"]["testedTree"], other)
        self.assertFalse(self.shown.data["invocation"]["covered"])
        first, = self.shown.data["tests"][0]["uncreditedAttempts"]
        self.assertEqual(first["status"], "passed")
        self.assertIn("no credit", cli.render(self.shown))
        receipt.write_text(json.dumps(doc))
        path = self.change(run, FLOW)
        path.unlink()
        self.assertEqual(self.ask(run, READS, ALIKE), ["unknown", "first pass"])
        missing, = self.shown.data["tests"][0]["attempts"]
        self.assertEqual((missing["slot"], missing["status"]), (path.parent.name, "unavailable"))
        self.assertIn(missing["slot"], cli.render(self.shown))
        self.assertNotIn(str(self.root), json.dumps(self.shown.data))
        self.assertNotIn("output.log", json.dumps(self.shown.data))

    def test_empty_quick_run_can_show_a_filter_but_cannot_credit_a_pass(self):
        high = [0.2004, 0.35, 0.4]
        run = self.ran((FLOW, dict(reads="passed", baseline="passed")),
                       timings={FLOW: {"Flow.test_reads": high, "Flow.test_baseline": high}})
        self.assertEqual(self.ask(run, READS, BASELINE), ["unknown", "unknown"])
        info = self.shown.data["invocation"]
        self.assertFalse(info["covered"])
        self.assertIsNone(info["treeVerified"])
        self.assertEqual(info["drawCount"], 0)
        row = self.shown.data["tests"][0]
        self.assertEqual(row["attempts"], [])
        self.assertEqual(row["selection"]["state"], "filtered")
        self.assertTrue(row["selection"]["overLimit"])
        self.assertIn("minimum 0.2004 s", cli.render(self.shown))

    def test_registration_and_attempt_references_stay_local_to_their_own_file(self):
        samples = {"Flow.test_reads": [0.07], "Flow.test_baseline": [0.08]}
        run = self.ran((FLOW, dict(reads="passed")), (SAME, dict(baseline="passed")),
                       timings={FLOW: samples, SAME: samples})
        receipt = self.root / "runs" / run / "run.json"
        doc = json.loads(receipt.read_bytes())
        # The active registration no longer has the same slots in FLOW. The method itself is unchanged.
        path = self.root / "lib/tests/costs.json"
        inventory = json.loads(path.read_bytes())
        inventory["python"] = list(reversed(inventory["python"]))
        path.write_text(json.dumps(inventory))
        self.assertEqual(self.ask(run, READS, ALIKE), ["first pass"]*2)
        self.assertEqual([r["selection"]["state"] for r in self.shown.data["tests"]], ["included"]*2)
        inventory["python"].append(dict(file=FLOW, name="Flow.test_insert", tier="unit"))
        path.write_text(json.dumps(inventory))
        self.assertEqual(self.ask(run, READS, ALIKE), ["first pass"]*2)
        self.assertEqual([r["selection"]["state"] for r in self.shown.data["tests"]], ["unknown", "included"])
        next(ref for ref in doc["attempts"] if ref["target"] == FLOW)["log"] = "../outside/output.log"
        receipt.write_text(json.dumps(doc))
        self.assertEqual(self.ask(run, READS, ALIKE), ["unknown", "first pass"])
        self.assertNotIn("slot", self.shown.data["tests"][0]["attempts"][0])
        self.assertNotIn("outside", cli.render(self.shown, as_json=True))

    def test_missing_short_and_invalid_selection_keep_separate_attempt_facts(self):
        run = self.ran((FLOW, dict(reads="passed", baseline="passed")),
                       timings={FLOW: {"Flow.test_reads": [0.5, 0.4]}})
        receipt = self.root/"runs"/run/"run.json"
        doc = json.loads(receipt.read_bytes())
        q = doc["quickSelection"]
        self.assertEqual(self.ask(run, READS, BASELINE), ["first pass"]*2)
        a, b = (r["selection"] for r in self.shown.data["tests"])
        self.assertEqual((a["samples"], b["samples"]), (2, 0))
        self.assertEqual((a["reason"], b["reason"]), ("short history", "no usable samples"))
        self.assertIsNone(a["overLimit"])
        self.assertIsNone(b["overLimit"])
        for change in (dict(run="d"*32), dict(tree="f"*40), dict(scope="files-quick"), dict(version=True),
                       dict(drawCount=False), dict(files={}), dict(files=None)):
            receipt.write_text(json.dumps(dict(doc, quickSelection=dict(q, **change))))
            with self.subTest(change=change):
                self.assertEqual(self.ask(run, READS), ["first pass"])
                self.assertEqual(self.shown.data["tests"][0]["selection"]["state"], "unknown")
        del doc["quickSelection"]
        receipt.write_text(json.dumps(doc))
        self.assertEqual(self.ask(run, READS), ["first pass"])
        self.assertNotIn("drawCount", self.shown.data["invocation"])
        self.assertEqual(self.shown.data["tests"][0]["selection"]["reason"], "selection not recorded")
        self.assertNotIn("0 drawn", cli.render(self.shown))
        for scope, reason in (("changed", "not a quick selection"), ("elsewhere/private", "selection not recorded")):
            receipt.write_text(json.dumps(dict(doc, scope=scope)))
            self.ask(run, READS)
            self.assertNotIn("drawCount", self.shown.data["invocation"])
            self.assertEqual(self.shown.data["invocation"]["selectionGap"], reason)
            self.assertNotIn("elsewhere", cli.render(self.shown, as_json=True))

    def test_inconsistent_selections_never_supply_a_method_decision(self):
        run = self.ran((FLOW, dict(reads="passed")), timings={FLOW: {"Flow.test_reads": [0.05]*3}})
        receipt = self.root / "runs" / run / "run.json"
        doc = json.loads(receipt.read_bytes())
        q = doc["quickSelection"]
        key, = q["files"]
        baseline = q["files"][key][0]
        for record, extra in ((["filtered", 3, 0.2], {}), (["timing", 3, 0.6], {}),
                              (["drawn", 3, 0.6], {}), (["timing", 3, 0.2], {"selected":[]}),
                              (["edited", 3, 0.6], {"scope":"files-quick"}),
                              (["drawn", 3, 0.6], {"scope":"files-quick", "drawCount":1}),
                              (["timing", True, 0.1], {}), (["timing", 1, -1], {}), (None, {})):
            with self.subTest(record=record, extra=extra):
                scope = extra.get("scope", doc["scope"])
                choices = [baseline, record] if record else [baseline]
                saved = dict(q, scope=scope, drawCount=extra.get("drawCount", 0), files={key:choices})
                receipt.write_text(json.dumps(dict(doc, scope=scope, selected=extra.get("selected", doc["selected"]),
                                                   quickSelection=saved)))
                self.ask(run, READS)
                self.assertEqual(self.shown.data["tests"][0]["selection"]["state"], "unknown")
        # Same names with new tiers cannot reuse the old slots.
        inventory = json.loads((self.root/"lib/tests/costs.json").read_bytes())["python"]
        for item in inventory:
            if item["file"] == FLOW:
                item["tier"] = "timing"
        self.assertNotEqual(key, next(quick_tests.roster(inventory, {FLOW}))[1])

    def test_positive_attempt_evidence_survives_a_conflicting_selection(self):
        run = self.ran((FLOW, dict(reads="passed")), timings={FLOW: {"Flow.test_reads": [0.05]*3}})
        receipt = self.root / "runs" / run / "run.json"
        doc = json.loads(receipt.read_bytes())
        q = doc["quickSelection"]
        q["drawCount"] = 1
        key, = q["files"]
        q["files"][key] = [["drawn", 3, 0.38], ["filtered", 3, 0.25]]
        receipt.write_text(json.dumps(doc))
        self.assertEqual(self.ask(run, READS, BASELINE), ["first pass", "case absent"])
        passed, absent = (r["selection"] for r in self.shown.data["tests"])
        self.assertEqual((passed["state"], passed["recordedState"]), ("unknown", "filtered"))
        self.assertEqual(absent["state"], "drawn")
        self.assertIn("absent", absent["warning"])
        self.assertIn(absent["warning"], cli.render(self.shown))

    def test_swapping_a_drawn_name_at_equal_counts_leaves_only_the_conflicting_choices_open(self):
        timings = {FLOW: {"Flow.test_reads": [0.35]*3, "Flow.test_baseline": [0.1]*3},
                   SAME: {"Flow.test_baseline": [0.1]*3}}
        with (patch.object(test_costs, "ROOT", self.root), patch.object(test_costs, "linked_guards", return_value=None),
              patch.object(quick_tests, "quick_once", return_value={FLOW: {"Flow.test_reads"}}),
              patch.object(quick_tests.random, "random", return_value=0)):
            run = self.ran((FLOW, dict(reads="passed", baseline="passed")), (SAME, dict(baseline="passed")), timings=timings)
        receipt = self.root/"runs"/run/"run.json"
        doc = json.loads(receipt.read_bytes())
        q = doc["quickSelection"]
        self.assertEqual((q["drawCount"], q["draw"]), (1, [READS]))

        def handoff(*names):
            return tests.test_handoff(run, rev=self.rev, test=names).data["runs"][0]

        names = (READS, BASELINE, ALIKE)
        self.assertEqual(self.ask(run, *names), ["first pass"]*3)
        self.assertEqual(handoff()["selectedForRemeasurement"], [READS])
        q["draw"] = [ALIKE]
        receipt.write_text(json.dumps(doc))
        self.assertEqual(self.ask(run, *names), ["first pass"]*3)
        choices = [row["selection"] for row in self.shown.data["tests"]]
        self.assertEqual([choice["state"] for choice in choices], ["unknown", "included", "unknown"])
        self.assertEqual(choices[0]["reason"], choices[2]["reason"])
        self.assertIn("draw conflicts", cli.render(self.shown))
        for answer in (handoff(), handoff(*names)):
            self.assertIsNone(answer["selectedForRemeasurement"])
            self.assertIn("draw conflicts", answer["invocation"]["drawGap"])
            self.assertIsNone(answer["filterGap"])
        self.assertEqual([row["selection"] for row in answer["tests"]], choices)
        self.assertEqual([row["evidence"] for row in answer["tests"]], ["first pass"]*3)
        self.ask(run, READS)
        self.assertNotIn(ALIKE, cli.render(self.shown, as_json=True))
        q.update(drawCount=0, draw=[])
        receipt.write_text(json.dumps(doc))
        self.assertIn("draw conflicts", handoff()["invocation"]["drawGap"])
        self.assertIsNone(handoff()["selectedForRemeasurement"])
        q.update(drawCount=1, draw=["/private/unknown.py::Flow.test_reads"])
        receipt.write_text(json.dumps(doc))
        invalid = handoff(READS)
        self.assertEqual(invalid["invocation"]["drawGap"], "draw order unavailable")
        self.assertNotIn("/private", json.dumps(invalid))
        self.assertEqual(invalid["tests"][0]["evidence"], "first pass")
        # A legacy receipt with no ordered list can still establish the per-method decision.
        del q["draw"]
        receipt.write_text(json.dumps(doc))
        self.assertEqual(self.ask(run, READS), ["first pass"])
        self.assertEqual(self.shown.data["tests"][0]["selection"]["state"], "drawn")
        self.assertIsNone(handoff()["selectedForRemeasurement"])

    def place(self, file, packages=()):
        """The checkout and its commit with the one guarded file at FILE. It gives the two selectors."""
        body = (self.root / FLOW).read_text()
        for path in (FLOW, SAME):
            (self.root / path).unlink()
        self.write(file, body)
        for folder in packages:
            self.write(folder + "/__init__.py", "")
        self.write("lib/tests/costs.json", json.dumps(dict(rust=[], python=[
            dict(file=file, name="Flow.test_" + name, tier=tier) for name, tier in (("reads", "unit"), ("baseline", "tool"))])))
        names = [f"{file}::Flow.test_{name}" for name in ("reads", "baseline")]
        record = json.loads((self.root / f"llm-dlc/regressions/{KEY}.json").read_bytes())
        self.write(f"llm-dlc/regressions/{KEY}.json", json.dumps({**record, "guards": [dict(selector=names[0])]}))
        self.commit()
        return names

    def move(self, old, new, packages=()):
        """Only the checkout moves. The commit stays as it was."""
        (self.root / new).parent.mkdir(parents=True, exist_ok=True)
        (self.root / old).rename(self.root / new)
        for folder in packages:
            self.write(folder + "/__init__.py", "")
        inventory = self.root / "lib/tests/costs.json"
        inventory.write_text(inventory.read_text().replace(old, new))

    def answer(self, run, names):
        """What every reader of RUN says, without the spelling that was asked for."""
        rows = [{k: v for k, v in row.items() if k not in ("selector", "file", "identity")}
                for row in tests.named(*names, run=run, rev=self.rev).data["tests"]]
        guard = tests.guards(run=run, rev=self.rev, escape=KEY)
        compared, = tests.compare(KEY, run=run, rev=self.rev).data["records"]
        handoff, = tests.test_handoff(run, rev=self.rev, test=names, escape=[KEY]).data["runs"]
        return dict(rows=rows, guards=[g["execution"] for g in guard.data["guards"]], code=guard.code, compared=[g["execution"] for g in compared["guards"]],
                    handoff=[(t["evidence"], t["selection"], t["attempts"]) for t in handoff["tests"]],
                    rest={k: handoff[k] for k in ("selectedForRemeasurement", "quickOmissions", "filterGap")}, gap=handoff["invocation"].get("drawGap"))

    def stays_the_same(self, old, new, before, after, module):
        names = self.place(old, before)
        runs = {words: self.ran((old, dict(zip(("reads", "baseline"), words)))) for words in (
            ("passed", "passed"), ("failed passed", "passed"), ("error failed", "passed"), ("skipped", "passed"), ("", "passed"))}
        both, high = dict(reads="passed", baseline="passed"), {old: {"Flow.test_reads": [0.35] * 3, "Flow.test_baseline": [0.1] * 3}}
        runs["filtered"] = self.ran((old, both), timings=high)
        with (patch.object(test_costs, "ROOT", self.root), patch.object(test_costs, "linked_guards", return_value=None),
              patch.object(quick_tests, "quick_once", return_value={old: {"Flow.test_reads"}}), patch.object(quick_tests.random, "random", return_value=0)):
            runs["drawn"], runs["conflict"] = (self.ran((old, both), timings=high) for _ in range(2))
        path = self.root / "runs" / runs["conflict"] / "run.json"
        doc = json.loads(path.read_bytes())
        doc["quickSelection"]["draw"] = names[1:]
        path.write_text(json.dumps(doc))
        was = {word: self.answer(run, names) for word, run in runs.items()}
        self.assertEqual(was["passed", "passed"]["rows"][0]["name"], module + ".Flow.test_reads")
        self.assertEqual([was[word]["guards"] for word in runs], [[x] for x in (
            "matched", "retry-only", "mismatch", "skipped", "left out", "left out", "matched", "matched")])
        self.assertEqual([was[word]["rows"][0]["selection"]["state"] for word in ("filtered", "drawn", "conflict")], ["filtered", "drawn", "unknown"])
        self.move(old, new, after)
        for word, run in runs.items():
            self.assertEqual(self.answer(run, names), was[word], word)
        new_names = [name.replace(old, new) for name in names]
        for word in ("drawn", "conflict"):
            self.assertEqual(self.answer(runs[word], new_names), was[word], word)

    def test_a_run_from_before_a_move_keeps_its_answers(self):
        self.stays_the_same("lib/tools/test_flow.py", "build/checks/test_flow.py", (), ("build",), "test_flow")

    def test_a_run_from_before_a_package_moved_keeps_its_answers(self):
        self.stays_the_same("factory/landing/test_flow.py", "build/landing/test_flow.py", ("factory", "factory/landing"), ("build", "build/landing"),
                            "factory.landing.test_flow")

    def test_a_moved_test_is_refused_for_everything_that_refuses_one_that_stayed(self):
        old, new = "factory/landing/part/test_flow.py", "build/landing/part/test_flow.py"
        names = self.place(old, ("factory", "factory/landing", "factory/landing/part"))
        run = self.ran((old, dict(reads="passed", baseline="passed")))
        self.move(old, new, ("build", "build/landing", "build/landing/part"))
        kept, now, body = dict(self.saved), new.replace("test_flow", "{}"), self.saved[old]

        def ask(**saved):
            """The evidence and the reasons, with the commit changed by SAVED."""
            self.saved = {path: data for path, data in {**kept, **saved.get("files", {})}.items() if data is not None}
            shown = tests.named(*names, run=run, rev=self.rev).data["tests"]
            code = tests.guards(run=run, rev=self.rev, escape=KEY).code
            self.assertEqual(code, 0 if shown[0]["evidence"] == "first pass" else 1)
            return [row["evidence"] for row in shown], " ".join(row["problem"] for row in shown if "problem" in row)

        self.assertEqual(ask(), (["first pass"] * 2, ""))
        inventory = kept["lib/tests/costs.json"]
        rows = json.loads(inventory)["python"]
        both = json.dumps(dict(rust=[], python=rows + [dict(row, file=new) for row in rows])).encode()
        for files, why in (
            ({old: body + b"\n"}, "definition differs"), ({old: None}, "definition differs"),
            # Today's place wins if the commit has it, also over an earlier one that would fit.
            ({new: body + b"\n"}, "definition differs"),
            ({"factory/landing/part/__init__.py": None}, "packages"), ({"factory/landing/__init__.py": None}, "packages"),
            ({"lib/tests/costs.json": inventory.replace(b'"unit"', b'"proof"').replace(b'"tool"', b'"proof"')}, "tier differs"),
            ({"lib/tests/costs.json": inventory.replace(old.encode(), new.encode())}, "tier differs"),
            ({"lib/tests/costs.json": both}, "tier differs"),
        ):
            with self.subTest(files=files):
                evidence, problem = ask(files=files)
                self.assertNotIn("first pass", evidence)
                self.assertIn(why, problem)
        # The packages above the folder that moved give the test another name than the one in the run.
        self.assertEqual(ask(files={"factory/__init__.py": None})[0], ["case absent"] * 2)
        for marker in (now.format("__init__"), "build/landing/__init__.py"):
            (self.root / marker).unlink()
            self.assertEqual(ask()[0], ["unknown"] * 2)
            self.write(marker, "")
            self.assertEqual(ask()[0], ["first pass"] * 2)
        # A checkout from before the move doesn't look ahead.
        self.move(new, old)
        evidence, problem = ask(files={old: None, new: body, "lib/tests/costs.json": inventory.replace(old.encode(), new.encode())})
        self.assertEqual(evidence, ["unknown"] * 2)
        self.assertIn("definition differs", problem)

    def test_one_batch_holds_moved_and_unmoved_tests(self):
        old, new = "lib/tools/test_flow.py", "build/checks/test_flow.py"
        other = (self.root / SAME).read_text()
        moved = self.place(old)
        self.write(SAME, other)
        inventory = json.loads((self.root / "lib/tests/costs.json").read_bytes())
        inventory["python"].append(dict(file=SAME, name="Flow.test_baseline", tier="tool"))
        self.write("lib/tests/costs.json", json.dumps(inventory))
        self.commit()
        run = self.ran((old, dict(reads="passed", baseline="failed passed")), (SAME, dict(baseline="passed")))
        self.move(old, new)
        self.assertEqual(self.ask(run, *moved, ALIKE), ["unknown", "passed on retry", "first pass"])
        # lib/tools is no package, so build/checks can't be one either.
        self.write("build/checks/__init__.py", "")
        self.assertEqual(self.ask(run, *moved, ALIKE), ["unknown", "unknown", "first pass"])
        self.assertIn("packages", self.shown.data["tests"][0]["problem"])
        (self.root / "build/checks/__init__.py").unlink()
        self.write(SAME, other + "\n")
        self.assertEqual(self.ask(run, *moved, ALIKE), ["unknown", "passed on retry", "unknown"])
        self.assertIn("definition differs", self.shown.data["tests"][2]["problem"])
        self.assertEqual(self.seen(1), ["failed", "passed"])

    def test_another_test_registered_at_the_old_place_leaves_only_the_selection_open(self):
        old, new = "lib/tools/test_flow.py", "build/checks/test_flow.py"
        names = self.place(old)
        run = self.ran((old, dict(reads="passed", baseline="passed")), timings={old: {"Flow.test_reads": [0.05] * 3}})
        self.move(old, new)
        inventory = json.loads((self.root / "lib/tests/costs.json").read_bytes())
        inventory["python"].append(dict(file=old, name="Other.test_late", tier="unit"))
        self.write("lib/tests/costs.json", json.dumps(inventory))
        self.assertEqual(self.ask(run, *names), ["first pass"] * 2)
        self.assertEqual({row["selection"]["state"] for row in self.shown.data["tests"]}, {"unknown"})

    def test_a_moved_rust_test_keeps_its_target_of_that_time(self):
        old, new, name = "engine/cli/tests/read.rs", "core/engine/cli/tests/read.rs", "reads"
        self.write(new, "#[test]\nfn reads() {}\n")
        row = dict(name=name, tier="unit")
        self.saved.update({old: (self.root / new).read_bytes(), "lib/tests/costs.json": json.dumps(dict(python=[], rust=[dict(row, file=old)])).encode()})
        link = dict(kind="rust", file=new, target=new, selector=f"{new}::{name}", pending=False, **row)
        now = dict(link)
        self.assertEqual(guard_evidence.revision(self.root, self.rev, [now]), (self.rev, self.tree))
        self.assertEqual(now, dict(link, target=old))
        self.saved[old] += b"// edited"
        now = dict(link)
        with self.assertRaisesRegex(ValueError, "definition differs"):
            guard_evidence.revision(self.root, self.rev, [now])
        self.assertEqual(now, link)    # a refusal leaves the link alone

    def test_private_slots_stay_out_of_the_two_comparison_answers(self):
        first = self.ran((FLOW, dict(reads="failed passed")))
        second = self.ran((FLOW, dict(reads="passed")))
        self.ask(first, READS)
        parts = self.shown.data["tests"][0]["attempts"]
        self.assertEqual(len({part["slot"] for part in parts}), 2)
        for compare in (failed_again.added, failed_again.compare):
            text = json.dumps(compare(first, second))
            self.assertNotIn('"slot"', text)
            for part in parts:
                self.assertNotIn(part["slot"], text)


if __name__ == "__main__":
    unittest.main()
