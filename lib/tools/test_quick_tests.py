"""Which tests a commit runs: what counts as quick, and what runs whatever it took."""
import json
from pathlib import Path
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import quick_tests
import run_evidence
from cost_tier import cost

PARENT = """
class T:
    def test_same(self):
        check(1)
    def test_edited(self):
        check(1)
"""


class QuickTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def only(self, known, changed=(), shown=PARENT):
        files = sorted({*known, "tools/test_new.py", "llm-dlc/tools/test_architecture.py"})
        inventory = {"python": [{"file": file, "name": name} for file in files for name in known.get(file, ["T.test"])]}
        with mock.patch.object(quick_tests.subprocess, "run", return_value=mock.Mock(returncode=0, stdout=shown)):
            kept, left = quick_tests.only([("cargo test", [], {}, None), *((file, [], {}, None) for file in files)], inventory, changed, ["parent"], self.root, known)
        return {label: env.get("ITL_TESTS_LEFT_OUT", "").split() for label, _, env, _ in kept}, left

    def test_slow_tests_wait_and_a_file_that_has_no_others_is_not_started(self):
        kept, left = self.only({"tools/test_some.py": {"T.test_a": [0.1], "T.test_b": [3.0, 0.9]}, "tools/test_slow.py": {"T.test_c": [2.0]},
                                "tools/test_busy.py": {"T.test_d": [0.05, 4.0]}, "llm-dlc/tools/test_architecture.py": {"T.test_e": [1.7]},
                                "factory/test_borders.py": {"T.test_f": [0.3]}})
        self.assertEqual(kept, {"cargo test": [], "tools/test_some.py": ["T.test_b"], "tools/test_busy.py": [],  # it was quick once: the computer was busy
                                "tools/test_new.py": [], "llm-dlc/tools/test_architecture.py": [], "factory/test_borders.py": []})
        self.assertEqual(left, 2)
        cache = self.root / "times.json"
        cache.write_text(json.dumps({"bad": None, "tools/test_some.py": {
            "T.test_valid": [0.4], "T.test_mixed": [0.7, "bad"], "T.test_empty": [],
            "T.test_negative": [-7], "T.test_infinite": [float("inf")], "T.test_bool": [True]}}))
        self.assertEqual(quick_tests.times(cache), {"tools/test_some.py": {"T.test_valid": [0.4]}})

    def test_a_test_whose_own_text_changed_runs_however_slow_and_comments_do_not_count(self):
        (self.root / "tools").mkdir()
        (self.root / "tools/test_it.py").write_text(PARENT.replace("test_edited(self):\n        check(1)", "test_edited(self):\n        check(2)")
                                                    .replace("test_same(self):", "test_same(self):  # a comment"))
        slow = {"tools/test_it.py": {"T.test_same": [5.0], "T.test_edited": [5.0]}}
        self.assertEqual(self.only(slow, ["tools/test_it.py"])[0]["tools/test_it.py"], ["T.test_same"])
        (self.root / "tools/test_it.py").write_text("class T:\n    def test_same(self:")
        self.assertEqual(self.only(slow, ["tools/test_it.py"])[0]["tools/test_it.py"], [])  # it fails, and says so

    def test_the_last_three_times_are_kept_with_a_share_of_the_set_up_and_a_whole_run_forgets_what_is_gone(self):
        (self.root / "test_made_up.py").write_text(textwrap.dedent("""
            import __main__, unittest
            class Clock:
                now = 0.0
                @classmethod
                def monotonic(cls): return cls.now
            __main__.time = Clock  # Only this disposable evidence runner uses the test clock.

            class T(unittest.TestCase):
                @classmethod
                def setUpClass(cls):
                    Clock.now += 0.09
                def test_a(self): pass
                def test_b(self): pass
                def test_c(self): self.fail()
        """))
        times = self.root / "times.json"
        with mock.patch.dict("os.environ", {"ITL_TEST_RUNS": str(self.root / "runs")}):
            run = run_evidence.Run(self.root, "made-up", ["test_made_up.py"], None, {})
            self.addCleanup(run.sampler.join)
            self.addCleanup(run.stopped.set)
            command = [sys.executable, "-m", "unittest", "test_made_up"]
            for env, exits in (({}, 1), ({"ITL_TESTS_LEFT_OUT": "T.test_b\nT.test_c"}, 0)):
                # A parent quick run cannot omit an assertion from a whole run or from an unrelated suite.
                with mock.patch.dict("os.environ", {"ITL_TESTS_LEFT_OUT": "T.test_c"}):
                    row, _ = run.attempt("test_made_up.py", command, env, self.root, python=True)
                self.assertEqual((row["exit"], row["executed"], row["leftOut"]), (exits, 3 if exits else 1, bool(env)))
                quick_tests.save([row], times)
            (self.root / "test_empty.py").write_text("import unittest\n")
            empty, _ = run.attempt("test_empty.py", [*command[:-1], "test_empty"], {"ITL_TESTS_LEFT_OUT": "Old.test"}, self.root, python=True)
            self.assertEqual(empty["exit"], 5)
        known = quick_tests.times(times)["test_made_up.py"]
        self.assertEqual({test: len(took) for test, took in known.items()}, {"T.test_a": 2, "T.test_b": 1})  # a failure says nothing of its time
        self.assertEqual(known, {"T.test_a": [0.03, 0.03], "T.test_b": [0.03]})  # a third of 0.09, also when alone
        for number in range(4):
            quick_tests.save([{"target": "test_made_up.py", "leftOut": False, "setup": {}, "cases": [{"name": "m.T.test_a", "status": "passed", "seconds": number}]}], times)
        self.assertEqual(quick_tests.times(times)["test_made_up.py"], {"T.test_a": [1, 2, 3]})


if __name__ == "__main__":
    unittest.main()
