"""Which tests a commit runs: what counts as quick, and what runs whatever it took."""
from collections import Counter
import contextlib
import io
import json
from pathlib import Path
import random
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks import default_run, quick_tests, run_evidence, test_costs  # noqa: E402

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

    def only(self, known, changed=(), shown=PARENT, times=None):
        files = sorted({*known, "tools/test_new.py", "llm-dlc/tools/test_architecture.py"})
        inventory = {"python": [{"file": file, "name": name} for file in files for name in known.get(file, ["T.test"]) if name != "T.test_gone"]}
        with mock.patch.object(quick_tests.subprocess, "run", return_value=mock.Mock(returncode=0, stdout=shown)):
            kept, left, self.again = quick_tests.only([("cargo test", [], {}, None), *((file, [], {}, None) for file in files)], inventory, changed, ["parent"], self.root, known,
                                                       quick_tests.quick_once(times) if times else {})
        return {label: env.get("ITL_TESTS_LEFT_OUT", "").split() for label, _, env, _ in kept}, left

    def test_slow_tests_wait_and_a_file_that_has_no_others_is_not_started(self):
        kept, left = self.only({"tools/test_some.py": {"T.test_a": [0.1], "T.test_b": [3.0, 1.9, 1.8]}, "tools/test_slow.py": {"T.test_c": [2.0] * 3},
                                "tools/test_busy.py": {"T.test_d": [0.05, 4.0, 4.0]}, "llm-dlc/tools/test_architecture.py": {"T.test_e": [1.7] * 3},
                                "tools/test_twice.py": {"T.test_g": [9.0, 9.0]}, "factory/test_borders.py": {"T.test_f": [0.3] * 3}})
        self.assertEqual(kept, {"cargo test": [], "tools/test_some.py": ["T.test_b"], "tools/test_busy.py": [],  # it was quick once: the computer was busy
                                "tools/test_twice.py": [],  # the third time decides
                                "tools/test_new.py": [], "llm-dlc/tools/test_architecture.py": [], "factory/test_borders.py": []})
        self.assertEqual(left, 2)
        cache = self.root / "times.json"
        cache.write_text(json.dumps({"bad": None, "tools/test_some.py": {
            "T.test_valid": [0.4], "T.test_mixed": [0.7, "bad"], "T.test_empty": [],
            "T.test_negative": [-7], "T.test_infinite": [float("inf")], "T.test_bool": [True]}}))
        self.assertEqual(quick_tests.times(cache), {"tools/test_some.py": {"T.test_valid": [0.4]}})

    # guards: esc-c31b58c80e764430acb5762472fd30e8
    def test_a_quick_test_left_out_on_a_busy_machine_returns_and_a_slow_one_stays_out(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(1)
        file, alone, times, runs, ran = "tools/test_some.py", "tools/test_alone.py", self.root / "times.json", 100, Counter()
        takes = {"T.test_quick": 0.03, "T.test_medium": 0.7, "T.test_other": 0.8, "T.test_slow": 5.0, "T.test_never": 0.4}  # by themselves

        def save(target, took):
            quick_tests.save([{"target": target, "leftOut": True, "setup": {}, "cases": [
                {"name": f"m.{test}", "status": "passed", "seconds": seconds} for test, seconds in took.items()]}], times)

        save(file, dict.fromkeys(["T.test_gone", *takes], 0.1) | {"T.test_never": 0.4})  # all but one were quick once
        for busy in (0.565, 0.611, 0.48):
            save(file, takes | {"T.test_quick": busy, "T.test_gone": 0.21})
            save(alone, {"T.test_never": 0.82})
        save("tools/test_later.py", {"T.test_new": 0.1})  # what is learned later replaces nothing
        for _ in range(runs):
            known = quick_tests.times(times)
            self.assertIn("T.test_slow", self.only(known, times=times)[0].get(file, known[file]))
            self.assertEqual(self.again, [])  # no change, so a run of named files: nothing is drawn
            kept, _ = self.only(known, ["tools/some.py"], times=times)
            self.assertNotIn(alone, kept)  # it was never quick
            left = kept.get(file, known[file])
            started = [test for test in takes if test not in left]
            self.assertIn("T.test_gone", left)  # the second is for tests that exist
            self.assertCountEqual(self.again, [f"{file}::{test}" for test in started if min(known[file][test]) > quick_tests.LIMIT])
            self.assertLessEqual(sum(min(known[file][test]) for test in started if min(known[file][test]) > quick_tests.LIMIT), 1)
            save(file, {test: takes[test] for test in started})
            ran.update(started)
        self.assertNotIn("T.test_quick", left)
        self.assertGreater(ran["T.test_quick"], runs / 2)  # one new time is enough
        self.assertEqual((ran["T.test_slow"], ran["T.test_never"]), (0, 0))
        for test in ("T.test_medium", "T.test_other"):  # now and then, and never both, as they share the second
            self.assertTrue(0 < ran[test] < runs / 5, ran)

    # guards: esc-c31b58c80e764430acb5762472fd30e8
    def test_a_quick_time_is_remembered_before_it_goes_and_damaged_entries_are_ignored(self):
        times, once, runs = self.root / "times.json", self.root / "python-cases-once-quick.json", self.root / "runs"
        times.write_text(json.dumps({"test_a.py": {"T.test_old": [0.024, 0.565, 0.611], "T.test_slow": [0.9, 0.8, 0.7]}}))  # from before it was remembered
        once.write_text(json.dumps({"test_a.py": ["T.test_known", 1, None], "test_b.py": None}))
        row = {"target": "test_a.py", "complete": True, "leftOut": True, "setup": {},
               "cases": [{"name": f"m.T.{test}", "status": "passed", "seconds": seconds} for test, seconds in (("test_old", 0.48), ("test_slow", 0.75))]}
        quick_tests.save([row], times)
        self.assertEqual(quick_tests.times(times)["test_a.py"]["T.test_old"], [0.565, 0.611, 0.48])
        self.assertEqual(quick_tests.quick_once(times), {"test_a.py": {"T.test_known", "T.test_old"}})
        good = {**row, "cases": [{"name": "m.T.test_new", "status": "passed", "seconds": 0.1}]}
        for number, attempt in enumerate((good, {**good, "target": None}, {**good, "setup": None}, {**good, "cases": [None]}, [])):
            (runs / "run" / str(number)).mkdir(parents=True)
            (runs / "run" / str(number) / "attempt.json").write_text(json.dumps(attempt))
        with mock.patch.dict("os.environ", {"ITL_TEST_RUNS": str(runs)}):
            self.assertEqual(quick_tests.learn(times), 3)

    def test_a_test_whose_own_text_changed_runs_however_slow_and_comments_do_not_count(self):
        (self.root / "tools").mkdir()
        (self.root / "tools/test_it.py").write_text(PARENT.replace("test_edited(self):\n        check(1)", "test_edited(self):\n        check(2)")
                                                    .replace("    def test_same", f"    # guards: esc-{'a' * 32}\n    def test_same"))
        slow = {"tools/test_it.py": {"T.test_same": [5.0] * 3, "T.test_edited": [5.0] * 3}}
        self.assertEqual(self.only(slow, ["tools/test_it.py"])[0]["tools/test_it.py"], ["T.test_same"])
        (self.root / "tools/test_it.py").write_text("class T:\n    def test_same(self:")
        self.assertEqual(self.only(slow, ["tools/test_it.py"])[0]["tools/test_it.py"], [])  # it fails, and says so

    # guards: esc-c31b58c80e764430acb5762472fd30e8 esc-c77c2d0b1b3e4f6cb4faff97544f59c1
    def test_the_last_three_times_are_kept_with_a_share_of_the_set_up_and_a_whole_run_forgets_what_is_gone(self):
        (self.root / "test_made_up.py").write_text(textwrap.dedent("""
            import __main__, unittest
            class Clock:
                now = __main__.time.monotonic() + 5.7  # this import took so long, as others do on a busy machine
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
            learned = self.root / "elsewhere/times.json"  # another machine's first look at the same records
            self.assertEqual((quick_tests.learn(learned), quick_tests.quick_once(learned)), (2, {"test_made_up.py": {"T.test_a", "T.test_b"}}))
        known = quick_tests.times(times)["test_made_up.py"]
        self.assertEqual({test: len(took) for test, took in known.items()}, {"T.test_a": 2, "T.test_b": 1})  # a failure says nothing of its time
        self.assertEqual(known, {"T.test_a": [0.03, 0.03], "T.test_b": [0.03]})  # a third of 0.09, also when alone, and nothing of the import
        # A full attempt and a failed-only retry keep the previous times, including a skip.
        row = {"target": "test_made_up.py", "leftOut": False, "setup": {}, "cases": [
            {"name": "m.T.test_a", "status": "failed"}, {"name": "m.T.test_b", "status": "skipped"}]}
        retry = dict(row, leftOut=True, cases=[{"name": "m.T.test_a", "status": "error"}])
        quick_tests.save([row, retry], times)
        self.assertEqual(quick_tests.times(times)[row["target"]], known)
        retry["cases"][0].update(status="passed", seconds=0.5)
        quick_tests.save([retry], times)
        self.assertEqual(quick_tests.times(times)[row["target"]], {**known, "T.test_a": [0.03, 0.03, 0.5]})
        for number in range(4):
            quick_tests.save([{"target": "test_made_up.py", "leftOut": False, "setup": {}, "cases": [{"name": "m.T.test_a", "status": "passed", "seconds": number}]}], times)
        self.assertEqual(quick_tests.times(times)["test_made_up.py"], {"T.test_a": [1, 2, 3]})
        self.assertEqual(quick_tests.quick_once(times), quick_tests.quick_once(learned))  # it doesn't forget with the times

    MADE_UP = """
        import os, pathlib, signal, unittest
        def asked(what): return pathlib.Path(what).exists()
        def note(what):
            with open("ran.txt", "a") as out: out.write(f"{os.getpid()} {what}\\n")
        def setUpModule():
            if asked("bad module"): raise ValueError("bad module")
        class Plain(unittest.TestCase):
            def tearDown(self): note(self.id().rpartition(".")[2])
            def test_a(self): pass
            def test_b(self):
                if asked("kill"): os.kill(os.getpid(), signal.SIGKILL)
            def test_new(self): pass
            def test_once(self): self.assertTrue(asked("again") or pathlib.Path("again").touch())
            def test_skipped(self): self.skipTest("not here")
        class Shared(unittest.TestCase):
            @classmethod
            def setUpClass(cls):
                note("set-up")
                if asked("bad class") and cls is Shared: raise ValueError("bad class")
            @classmethod
            def tearDownClass(cls):
                if asked("bad end") and cls is Shared: raise ValueError("bad end")
            def test_c(self): note("test_c")
            def test_d(self): note("test_d")
        class Inherited(Shared): pass
        """
    TIMES = {"Plain.test_a": [9.0, 8.5], "Plain.test_b": [6.0], "Plain.test_once": [5.0], "Plain.test_gone": [4.0], "Plain.test_skipped": [1.0],
             "Shared.test_c": [8.0], "Inherited.test_c": [2.0], "Inherited.test_d": [1.5]}  # Shared.test_d has no time yet

    def test_a_long_file_is_divided_evenly_and_a_class_with_a_set_up_stays_whole(self):
        (self.root / "test_long.py").write_text(textwrap.dedent(self.MADE_UP))
        run = ("test_long.py", [], {"ITL_TESTS_LEFT_OUT": "Plain.test_b"}, self.root)
        self.assertEqual(quick_tests.parts(run, {"test_long.py": self.TIMES}, 30), [(30, {})])
        (_, first), *others = found = quick_tests.parts(run, {"test_long.py": self.TIMES}, 10)
        self.assertEqual(sorted(seconds for seconds, _ in found), [9, 9.5, 11.5])
        left = set(first["ITL_TESTS_LEFT_OUT"].split("\n"))
        rest = [test for _, env in others for test in env["ITL_TESTS_ONLY"].split("\n")]
        self.assertCountEqual(left, ["Plain.test_b", *rest])
        self.assertIn("Shared.*", rest)  # includes the untimed method in the same part
        self.assertIn("Inherited.*", rest)
        # The short tests can both round to zero. A third group would have no members.
        times = {"Plain.test_a": [31], "Plain.test_once": [0], "Plain.test_new": [0]}
        _, second = quick_tests.parts(run, {"test_long.py": times}, 11)
        self.assertEqual(second, (0, {"ITL_TESTS_ONLY": "Plain.test_new\nPlain.test_once"}))
        self.assertEqual(quick_tests.share([31], 0), 31)
        self.assertEqual(quick_tests.share([1, 2], 14), quick_tests.PART)
        self.assertEqual(quick_tests.share([700] * 4, 14), 200)

    def results(self, runs, known, jobs=3):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            journal = run_evidence.Run(self.root, "made-up", [run[0] for run in runs], None, {})
            self.addCleanup(journal.sampler.join)
            self.addCleanup(journal.stopped.set)
            answer = test_costs.python_results(runs, journal, True, jobs, self.root, known)
        self.assertEqual(len(list(journal.folder.glob("*/attempt.json"))), len(journal.rows))
        return journal, said.getvalue(), *answer

    def test_a_file_in_parts_runs_each_test_once_and_keeps_one_result_and_one_log(self):
        (self.root / "test_long.py").write_text(textwrap.dedent(self.MADE_UP))
        run = ("test_long.py", [sys.executable, "-m", "unittest", "test_long"], {}, self.root)
        self.enterContext(mock.patch.dict("os.environ", {"ITL_TEST_RUNS": str(self.root / "runs"), "ITL_TESTS_ONLY": "Plain.test_a"}))
        journal, _, failed, flaky, suites = self.results([run], {"test_long.py": self.TIMES})
        # Nine tests, as test_c and test_d are in two classes, and the set-up of those two. The case-level retry
        # reruns only test_once afterwards, leaving the other passing tests unrepeated.
        all_ran = [line.split() for line in (self.root / "ran.txt").read_text().splitlines()]
        ran = all_ran[:11]
        self.assertEqual(Counter(what for _, what in ran), {**dict.fromkeys(("test_a", "test_b", "test_new", "test_once", "test_skipped"), 1),
                                                           **dict.fromkeys(("test_c", "test_d", "set-up"), 2)})
        self.assertEqual([what for _, what in all_ran[11:]], ["test_once"])
        self.assertEqual(len({pid for pid, _ in ran}), 3)
        self.assertEqual((failed, flaky, [s["state"] for s in suites]), ([], ["test_long.py"], ["verified-retry"]))
        first, retry = journal.rows[0], journal.rows[1]
        self.assertEqual([first[key] for key in ("executed", "skipped", "failed", "exit", "complete", "leftOut", "parts")], [8, 1, 1, 1, True, False, 3])
        self.assertEqual((retry["case"], retry["executed"], retry["leftOut"]), ("test_long.Plain.test_once", 1, True))
        self.assertRegex((journal.folder / first["log"]).read_text(),
                         r"(?s)part 1 of 3.*part 3 of 3.*all 3 parts, side by side\nRan 9 tests in [\d.]+s\n\nFAILED \(failures=1, skipped=1\)")
        # Two failures are repeated by one process. One that fails again fails the file, and the other is still named as cleared.
        for gone in ("ran.txt", "again"):
            (self.root / gone).unlink()
        text = (self.root / "test_long.py").read_text()
        (self.root / "test_long.py").write_text(text.replace("def test_new(self): pass", "def test_new(self): self.fail()"))
        journal, _, failed, flaky, (suite,) = self.results([run], {"test_long.py": self.TIMES})
        self.assertEqual((failed, flaky, len(journal.rows), journal.rows[1]["executed"]), (["test_long.py"], [], 2, 2))
        self.assertEqual((suite["executed"], suite["failed"], suite["recoveredCases"]), (8, 1, ["test_long.Plain.test_once"]))
        (self.root / "test_long.py").write_text(text)
        # What goes wrong in one part goes wrong for the file. It isn't repeated, as nobody knows what the other tests would have said.
        for what, kind, unexecuted, errors in (("kill", "signal", "test_long.Plain.test_b", 0), ("bad class", "test-error", "test_long.Shared.test_c", 1),
                                               ("bad end", "test-error", None, 1),
                                               ("bad module", "test-error", "test_long.Plain.test_a", 1)):
            (self.root / what).touch()
            journal, said, failed, flaky, _ = self.results([run], {"test_long.py": self.TIMES})
            (self.root / what).unlink()
            self.assertEqual((failed, flaky, len(journal.rows)), (["test_long.py"], [], 1), what)
            row = journal.rows[0]
            self.assertEqual((row["failureKind"], row["complete"], row["errors"], row["parts"]), (kind, False, errors, 3), what)
            self.assertTrue(unexecuted in row["unexecuted"] if unexecuted else not row["unexecuted"], what)
            self.assertRegex(said, r"FAIL test_long.py: Ran \d+ tests in [\d.]+s, FAILED")

    def test_named_files_run_their_quick_tests_and_count_for_no_whole_run(self):
        for name in ("t/test_a.py", "t/test_b.py", "t/test_new.py", "t/helper.py"):
            (self.root / name).parent.mkdir(exist_ok=True)
            (self.root / name).write_text("")
        inventory = self.root / "costs.json"
        inventory.write_text(json.dumps({"rust": [], "python": [
            {"file": f"t/test_{f}.py", "name": f"T.test_{n}", "tier": "unit"} for f, n in (("a", 1), ("a", 2), ("b", 1))]}))
        known = {"t/test_a.py": {"T.test_1": [0.1], "T.test_2": [3.0] * 3}, "t/test_b.py": {"T.test_1": [3.0] * 3}}
        self.enterContext(mock.patch.multiple(test_costs, ROOT=self.root, INVENTORY=inventory, join_kill_order=mock.DEFAULT))
        self.enterContext(mock.patch.object(quick_tests, "times", return_value=known))
        whole = self.enterContext(mock.patch.multiple(default_run, tree_of=mock.Mock(return_value=None), lock=mock.DEFAULT,
                                                      Started=mock.DEFAULT, attempted=mock.DEFAULT))
        self.enterContext(mock.patch.dict("os.environ", {"ITL_TEST_RUNS": str(self.root / "runs")}))
        replays = self.enterContext(mock.patch.object(test_costs.subprocess, "Popen"))
        results = self.enterContext(mock.patch.object(test_costs, "python_results", return_value=([], [], [])))
        for files, ran, says in ((["t/test_a.py"], {"t/test_a.py": "T.test_2"}, "1 tests that take over 0.2 s are left out"),
                                 (["t/test_new.py", "t/test_a.py"], {"t/test_a.py": "T.test_2", "t/test_new.py": ""}, "2 of 2 passed"),
                                 (["t/test_b.py"], None, "nothing to run in these files")):
            results.reset_mock()
            with self.subTest(files), contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(test_costs.main(["run", *files, "--path", str(inventory)]), 0)
            started = {label: env.get("ITL_TESTS_LEFT_OUT", "") for label, _, env, _ in results.call_args.args[0]} if results.called else None
            self.assertEqual(started, ran)
            self.assertIn(says, out.getvalue())
        for source in ("class T:\n    def test_1(self): pass\n    def test_new(self): pass\n", "class T(:\n"):  # not registered, or not even Python
            (self.root / "t/test_b.py").write_text(source)
            results.reset_mock()
            with self.subTest(source), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(test_costs.main(["run", "t/test_b.py", "--path", str(inventory)]), 0)
                self.assertEqual([(label, env["ITL_TESTS_LEFT_OUT"]) for label, _, env, _ in results.call_args.args[0]], [("t/test_b.py", "T.test_1")])
        replays.assert_not_called()
        whole["Started"].assert_not_called(), whole["attempted"].assert_not_called()
        (self.root / "t/test_link.py").symlink_to("helper.py")
        for words, says in ((["t/helper.py"], "no Python test file"), (["t/test_a.py", "t/test_link.py"], "test_link.py: no Python test file"), (["t/test_gone.py"], "no Python test file"), (["../test_x.py"], "no Python test file"),
                            (["t/test_a.py", "--changed"], "2"), (["t/test_a.py", "--tier", "unit"], "2")):
            with self.subTest(words), contextlib.redirect_stderr(io.StringIO()), self.assertRaisesRegex(SystemExit, says):
                test_costs.main(["run", *words])

    def test_only_a_whole_default_run_needs_the_cold_deprecation_check(self):
        inventory = self.root / "inventory.json"
        inventory.write_text('{"python": [], "rust": []}')
        self.enterContext(mock.patch.multiple(test_costs, ROOT=self.root, INVENTORY=inventory,
                                              selected_runs=mock.Mock(return_value=[]),
                                              python_results=mock.Mock(return_value=([], [], []))))
        self.enterContext(mock.patch.object(default_run, "tree_of", return_value=("tree", "revision")))
        journal = self.enterContext(mock.patch.object(run_evidence, "Run")).return_value
        journal.doc, journal.begin = {"result": "clean-pass"}, 0
        replay = self.enterContext(mock.patch.object(test_costs.subprocess, "Popen"))
        replay.return_value.communicate.return_value = ("replays ok",)
        replay.return_value.returncode = 0
        checked = self.enterContext(mock.patch("factory.base.deprecation.local"))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(contextlib.redirect_stderr(io.StringIO()))

        def run(**options):
            with mock.patch.dict("os.environ", ITL_TEST_GUARD_ROOT=str(self.root)):
                return test_costs.run_tier("default", inventory, self.root, **options)

        self.assertEqual(run(), 0)  # the rehearsal's copy of the runner
        (self.root / "factory/deprecations").mkdir(parents=True)
        self.assertEqual(run(dry_run=True), 0)
        self.assertEqual(run(only="python"), 0)
        checked.assert_not_called()
        replay.reset_mock()
        checked.return_value = dict(candidate="revision", ok=False, gaps=[dict(stop=True, reason="missing input")], findings=[])
        self.assertEqual(run(), 1)
        checked.assert_called_once_with(self.root, cold=True)
        checked.return_value = dict(candidate="elsewhere", ok=True, gaps=[], findings=[])
        self.assertEqual(run(), 1)
        replay.assert_not_called()
        checked.return_value["candidate"] = "revision"
        self.assertEqual(run(), 0)
        self.assertEqual(journal.doc["deprecations"], checked.return_value)
        replay.assert_called_once()

    def test_an_agent_says_whole_before_it_starts_every_test(self):
        self.enterContext(mock.patch.multiple(test_costs, join_kill_order=mock.DEFAULT, changed_paths=mock.Mock(return_value=[])))
        self.enterContext(mock.patch.multiple(default_run, lock=mock.DEFAULT, Started=mock.DEFAULT, attempted=mock.DEFAULT))
        start = self.enterContext(mock.patch.object(test_costs, "run_tier", return_value=0))
        agent = self.enterContext(mock.patch.object(test_costs.person, "in_agent_session", return_value=True))
        for words, env, starts in (([], {}, False), (["--only", "python"], {}, False), (["--rust-jobs", "2"], {}, False), (["--whole"], {}, True),
                                   ([], {"VERIFY_JOB_ID": "20261225-1"}, True), ([], {"ITL_TEST_CONTEXT": "promotion"}, True),
                                   (["--changed"], {}, True), (["--dry-run"], {}, True), (["--only", "rust", "--test", "tiers"], {}, True),
                                   (["--test", "tiers"], {}, False), (["--only", "python", "--test", "tiers"], {}, False)):
            for name in ("VERIFY_JOB_ID", "ITL_TEST_CONTEXT"):
                env.setdefault(name, "")
            for agent.return_value in (True, False):
                start.reset_mock()
                with self.subTest(words, env=env, agent=agent.return_value), mock.patch.dict("os.environ", env), \
                        contextlib.redirect_stderr(io.StringIO()) as err:
                    goes = starts or not agent.return_value
                    self.assertEqual((test_costs.main(["run", *words]), start.called), (0, True) if goes else (2, False))
                    self.assertEqual("add --whole" in err.getvalue(), not goes)

    def test_the_longest_pieces_start_first(self):
        (self.root / "test_long.py").write_text(textwrap.dedent(self.MADE_UP))
        started = []

        class Noted:
            def __init__(self, run, label, *_, **__): self.label = label
            def execute(self, part): started.append(self.label)

        pool = mock.MagicMock()
        pool.return_value.__enter__.return_value.map = map  # one after the other
        known = {"test_long.py": self.TIMES, "test_mid.py": {"T.test": [11.5]}, "test_short.py": {"T.test": [1.0]}}
        runs = [(label, [], {}, self.root) for label in ("test_unknown.py", "test_short.py", "test_mid.py", "test_long.py")]
        with mock.patch.object(run_evidence, "Attempt", Noted), mock.patch("concurrent.futures.ThreadPoolExecutor", pool):
            test_costs.python_results(runs, None, True, 3, self.root, known)
        self.assertEqual(started, ["test_long.py"] * 3 + ["test_mid.py", "test_short.py", "test_unknown.py"])  # 12, 12, 12, 11.5, 1 s


if __name__ == "__main__":
    unittest.main()
