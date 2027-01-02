"""Regression controls for what a retry can certify."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks import test_costs  # noqa: E402
from build.checks import cost_observations, default_run, run_evidence, rust_test_run  # noqa: E402
from build.checks.cost_tier import cost  # noqa: E402

sys.path.insert(0, str(ROOT / "jobs"))
import evidence  # noqa: E402


class Feedback(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = mock.patch.dict(
            os.environ, {"XDG_STATE_HOME": str(self.root / "state"), "ITL_TEST_RUNS": str(self.root / "evidence")}
        )
        self.env.start()
        self.addCleanup(self.env.stop)

    def runner(self, arguments, extra=None):
        # The missing-import control selects an established file. Supply its own scheduling hint.
        timings = self.root / "cache/in-the-loop/python-case-seconds.json"
        timings.parent.mkdir(parents=True, exist_ok=True)
        timings.write_text(json.dumps({"test_sample.py": {"Cases.test_once": [0.1]}}))
        env = {**os.environ, "XDG_CACHE_HOME": str(self.root / "cache"), **(extra or {}), "PYTHONPATH": str(ROOT)}
        main = (
            "import json,sys; from pathlib import Path; from build.checks import test_costs as tc;"
            "sys.exit(tc.run_tier('default',Path('inventory.json'),Path.cwd(),**json.loads(sys.argv[1])))"
        )
        return subprocess.run(
            [sys.executable, "-c", main, json.dumps(arguments)], env=env, cwd=self.root, capture_output=True, text=True
        )

    @cost("tool")
    def test_the_qualifying_attempt_executes_three_and_skips_seven(self):
        file = self.root / "test_sample.py"
        file.write_text(
            "import unittest\nfrom pathlib import Path\nclass Cases(unittest.TestCase):\n"
            + "".join(f"    @unittest.skip('fixture')\n    def test_skip{i}(self): pass\n" for i in range(7))
            + "    def test_one(self): pass\n    def test_two(self): pass\n"
            + "    def test_once(self):\n        p=Path('ran'); seen=p.exists(); p.touch(); self.assertTrue(seen,'first attempt')\n"
        )
        doc = self.root / "inventory.json"
        doc.write_text('{"python":[]}')
        ran = self.runner({"only": "python", "changed": [file.name]})
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        record = json.loads(next(run_evidence.home().glob("*/run.json")).read_bytes())
        self.assertEqual(record["result"], "verified-retry")
        log = self.root / "step.log"
        log.write_text(ran.stdout)
        receipt = evidence.tests({"reader": "repository-test-runner", "min": 10}, self.root, log)
        self.assertEqual((receipt["executed"], receipt["skipped"]), (3, 7))
        self.assertTrue(receipt["unmet"])
        first = receipt["attempts"][0]["first"]
        self.assertEqual(first["names"], ["test_sample.Cases.test_once"])
        self.assertEqual(
            [
                (a["number"], a["case"], a["executed"], a["skipped"], a["failed"], a["exit"])
                for a in receipt["attempts"][0]["attempts"]
            ],
            [(1, None, 3, 7, 1, 1), (2, "test_sample.Cases.test_once", 1, 0, 0, 0)],
        )
        self.assertIn("AssertionError", (run_evidence.home() / record["id"] / first["log"]).read_text())
        self.assertEqual(evidence.tests({"min": 3}, self.root, log)["unmet"], [])
        # Removing an imported module must select its old caller and surface its import error.
        file.write_text("import removed_module\n")
        doc.write_text(json.dumps({"python": [{"file": file.name, "name": "Cases.test_once", "tier": "unit"}]}))
        deleted = self.runner({"only": "python", "changed": ["removed_module.py"]})
        self.assertNotEqual(deleted.returncode, 0)
        self.assertIn("ModuleNotFoundError", deleted.stdout)

    @cost("tool")
    def test_a_subtest_failure_and_a_failed_setup_are_separate_from_timing_success(self):
        f = self.root / "test_subcases.py"
        f.write_text(
            "import unittest\nclass T(unittest.TestCase):\n    def test_value(self):\n"
            "        with self.subTest(i=1): self.fail('bad value')\n"
            "class Setup(unittest.TestCase):\n    @classmethod\n    def setUpClass(cls): raise ValueError('bad fixture')\n"
            "    def test_never(self): pass\n"
        )
        timing = self.root / "rows.jsonl"
        measured = subprocess.run(
            [sys.executable, Path(__file__).resolve().parents[2] / "lib/tools/test_costs.py", "python", f, "--out", timing], capture_output=True
        )
        self.assertEqual(measured.returncode, 1)
        rows = [json.loads(s) for s in timing.read_text().splitlines()]
        self.assertEqual(
            [(r["name"], r["status"]) for r in rows], [(None, "failed"), ("test_subcases.T.test_value", "failed")]
        )
        self.assertIn("setUpClass", rows[0]["error"])
        # Publish the raw rows under the relative source name a measurement inside the checkout uses.
        (self.root / "python.jsonl").write_text("".join(json.dumps({**r, "file": f.name}) + "\n" for r in rows))
        sources = mock.Mock()
        sources.rust_tests.return_value = []
        count = cost_observations.collect_raw(self.root, self.root, "attempt", "a" * 40, "fixture measurement", sources)
        self.assertEqual(count, 1)
        [(case, _)] = cost_observations.events(self.root)
        self.assertEqual(case["outcome"], "failed")
        [problem] = (self.root / cost_observations.FOLDER / "file-errors").glob("*/*.json")
        self.assertEqual(json.loads(problem.read_bytes())["outcome"], "failed")

    @cost("tool")
    def test_a_crash_and_a_zero_match_survive_a_green_filtered_exit(self):
        executables = []
        for name in ("named", "crash"):
            exe = self.root / name
            exe.write_text(
                "#!" + sys.executable + "\nimport sys,os\nfrom pathlib import Path\n"
                "if '--list' in sys.argv: print('same: test\\n1 test, 0 benchmarks'); sys.exit(0)\n"
                "if Path(sys.argv[0]).name=='crash': sys.exit(int(os.getenv('CRASH','7')))\n"
                "retry='--exact' in sys.argv\nmatched=not retry or 'MATCH' in os.environ\n"
                "if matched: print('test same - should panic ... '+('ok' if retry else 'FAILED'))\n"
                "counts=(int(retry and matched),int(not retry))\n"
                "print(('test result: ok.' if retry else 'test result: FAILED.')+' %d passed; %d failed; 0 ignored; 0 measured'%counts)\n"
                "sys.exit(0 if retry else 101)\n"
            )
            exe.chmod(0o755)
            executables.append(
                {
                    "reason": "compiler-artifact",
                    "profile": {"test": True},
                    "executable": str(exe),
                    "target": {"src_path": str(self.root / (name + ".rs"))},
                }
            )
        # An abnormal target deliberately returns no harness summary.
        cargo = self.root / "cargo"
        cargo.write_text("#!" + sys.executable + "\nprint(" + repr("\n".join(map(json.dumps, executables))) + ")\n")
        cargo.chmod(0o755)
        (self.root / "inventory.json").write_text('{"rust":[],"python":[]}')
        for env, expected in [({}, "failed/incomplete"), ({"MATCH": "1"}, "verified-retry")]:
            with self.subTest(env=env):
                ran = self.runner(
                    {"only": "rust", "tests": ["named", "crash"], "serial": True},
                    {**env, "PATH": str(self.root) + os.pathsep + os.environ["PATH"]},
                )
                self.assertEqual(ran.returncode, 1, ran.stdout)
                line = next(line for line in ran.stdout.splitlines() if line.startswith(run_evidence.PREFIX))
                suites = {r["target"]: r["state"] for r in json.loads(line.removeprefix(run_evidence.PREFIX))["suites"]}
                self.assertEqual(suites, {"named.rs": expected, "crash.rs": "failed/incomplete"})

    def test_changed_selection_finds_removed_imports_and_only_existing_rust_targets(self):
        tests = self.root / "lib/tests"
        tests.mkdir(parents=True)
        (tests / "new.rs").touch()
        (self.root / "test_live.py").write_text("import removed\n")
        doc = {"python": [{"file": "test_live.py", "name": "T.test_x", "tier": "unit"}]}
        rust, python = test_costs.changed_selection(
            self.root, doc, ["removed.py", "lib/tests/old.rs", "lib/tests/new.rs"]
        )
        self.assertEqual(rust, ["new"])
        (tests / "recorded_claims.rs").touch()
        inputs = ["lib/benchmark/recorded/cases.json", "lib/benchmark/recorded/v1.jar"]
        self.assertEqual(test_costs.changed_selection(self.root, doc, inputs)[0], ["recorded_claims"])
        self.assertEqual(test_costs.changed_selection(self.root, doc, inputs + ["lib/src/lib.rs"])[0], [])
        (tests / "recorded_claims.rs").unlink()
        self.assertIn("test_live.py", python)
        (self.root / "lib/src").mkdir()
        (self.root / "lib/src/lib.rs").touch()
        (self.root / "lib/src/main.rs").touch()
        self.assertEqual(
            rust_test_run.missing_targets(self.root, [("lib/tests/new.rs", [], self.root, {})], set()),
            {"lib/src/lib.rs", "lib/src/main.rs"},
        )

    def test_a_partial_timing_update_keeps_the_other_suites_in_the_schedule(self):
        path = self.root / "cache" / "times.json"
        path.parent.mkdir()
        path.write_text("[]")
        self.assertEqual(run_evidence.timings(path), {})
        run_evidence.save_timings(path, {"slow": 120, "medium": 30})
        run_evidence.save_timings(path, {"medium": 32, "new": 0.25})
        self.assertEqual(json.loads(path.read_bytes()), {"slow": 120, "medium": 32, "new": 0.25})

    def test_investigation_requires_a_clean_repeat_of_the_original_input_and_identity(self):
        original, replay = "a" * 32, "b" * 32
        home = run_evidence.home()
        (home / "investigations").mkdir(parents=True)
        (home / original).mkdir()
        second = home / replay
        (second / "attempt").mkdir(parents=True)
        issue = {"tree": "old-tree", "started": "01", "investigate": [{"target": "one", "names": ["case"]}]}
        run_evidence.save(home / "investigations" / (original + ".json"), issue)
        self.assertEqual(run_evidence.pending(lambda tree: tree == "old-tree"), [original])
        # A previous covering receipt and starting another full run must both respect an open investigation.
        with (
            mock.patch.object(default_run, "tree_of", return_value=("old-tree", "commit")),
            mock.patch.object(
                default_run, "last", return_value={"tree": "old-tree", "when": "then", "tally": "passed"}
            ),
            mock.patch.object(subprocess, "run", side_effect=AssertionError("tried to run past the hold")),
        ):
            allowed, reason = default_run.gate("@-", run=True, root=self.root)
        self.assertFalse(allowed)
        self.assertIn(original, reason)

        for tree, status, name in (
            ("wrong", "passed", "case"),
            ("old-tree", "skipped", "case"),
            ("old-tree", "passed", "unrelated"),
            ("old-tree", "passed", "case"),
        ):
            run_evidence.save(
                second / "run.json", {"tree": tree, "treeVerified": True, "started": "02", "result": "clean-pass"}
            )
            run_evidence.save(
                second / "attempt/attempt.json",
                {"target": "one", "complete": True, "exit": 0, "cases": [{"name": name, "status": status}]},
            )
            if tree == "old-tree" and name == "case" and status == "passed":
                run_record = second / "run.json"
                stable = json.loads(run_record.read_bytes())
                run_evidence.save(run_record, {**stable, "treeVerified": False})
                with self.assertRaises(ValueError):
                    run_evidence.investigate(original, replay, "source changed during replay")
                run_evidence.save(run_record, stable)
                run_evidence.investigate(original, replay, "compared the failed assertion with its original input")
            else:
                with self.assertRaises(ValueError):
                    run_evidence.investigate(original, replay, "checked")
        self.assertEqual(run_evidence.pending(lambda _: True), [])
