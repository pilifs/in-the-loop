"""A quick-only check gates the worker's own plan. All workers and launch boundaries are simulated."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks import (  # noqa: E402
    quick_tests as quick,
    run_evidence,
    script_targets,
    test_costs as runner,
    test_quick_draw,
    test_quick_history,
)
from factory import run as cli  # noqa: E402
from factory.commands import changes, tests  # noqa: E402


class QuickOnly(unittest.TestCase):
    def setUp(self):
        f = self.f = test_quick_draw.QuickDraw()
        self.addCleanup(f.doCleanups)
        f.setUp()
        self.source = ("import unittest\nfrom cost_tier import cost\nclass Twin(unittest.TestCase):\n"
                       "    def test_once(self): pass\n")
        self.tagged = self.source.replace("    def", '    @cost("timing", "fixture")\n    def')
        (f.root/f.a).write_text(self.source)
        (f.root/f.b).write_text(self.tagged)
        self.a = dict(file=f.a, name=f.name, tier="unit")
        self.b = dict(file=f.b, name=f.name, tier="timing")
        f.outcomes[f.b] = "skipped"

    def ask(self, rolls, *, rows=None, **options):
        with patch.object(quick, "times", wraps=quick.times) as read:
            result = self.f.invoke(rolls, rows=[self.a, self.b] if rows is None else rows, **options)
            read.assert_called_once()
        return result

    # guards: esc-11123b5c6f0949819372de81bc69b5ad
    def test_same_number_drawn_can_change_a_clear_preview_into_a_refusal(self):
        f = self.f
        preview = self.ask([1, 0], preview=True, quick_only=True)
        self.assertEqual(preview.code, 0)
        self.assertIn(f.b+"::"+f.name+" · high", preview.text)
        self.assertIn("other tier skip", preview.text)
        with (patch.object(run_evidence, "Run", side_effect=AssertionError("receipt")),
              patch.object(quick, "save", side_effect=AssertionError("timings"))):
            actual = self.ask([0, 1], quick_only=True)
        self.assertEqual(actual.code, 1)
        self.assertIn("Quick tests stopped before launch", actual.text)
        self.assertIn("drawn", actual.text)
        self.assertIn(f.a+"::"+f.name, actual.text)
        self.assertNotIn(f.b+"::"+f.name, actual.text)
        self.assertNotIn("ITL test", actual.text)
        self.assertEqual(f.workers, [])
        self.assertFalse(run_evidence.home().exists())

    def test_the_opposite_swap_and_unchanged_worker_selection(self):
        f = self.f
        refused = self.ask([0, 1], quick_only=True, preview=True)
        self.assertEqual(refused.code, 1)
        self.assertIn("Quick Python preview", refused.text)
        before = self.ask([1, 0])
        after = self.ask([1, 0], quick_only=True)
        self.assertEqual((before.code, after.code), (0, 0))
        self.assertEqual(f.workers, [[f.b], [f.b]])
        summaries = [tests.account(r.text) for r in (before, after)]
        selection = []
        for summary in summaries:
            run = summary.pop("run")
            doc = json.loads((run_evidence.home()/run/"run.json").read_bytes())
            selection.append(doc["quickSelection"]["files"])
        self.assertEqual(selection[0], selection[1])
        self.assertEqual(summaries[0], summaries[1])
        self.assertEqual([s for s in before.text.splitlines() if "Quick filter" in s],
                         [s for s in after.text.splitlines() if "Quick filter" in s])
        self.assertEqual(summaries[0][f.field], [f.b+"::"+f.name])
        self.assertEqual(summaries[0]["clean"]["skipped"], 1)
        self.assertEqual(self.ask([0, 1]).code, 0)  # The old command still draws and runs it.
        self.assertEqual(f.workers[-1], [f.a])

    def test_a_refusal_keeps_the_whole_draw_separate_from_the_conflicts(self):
        f = self.f
        f.times[f.a]["Twin.test_earlier"] = [0.7]*3
        f.times[f.a]["Twin.test_other"] = [0.5]*3
        rows = [self.a, self.b, dict(self.a, name="Twin.test_other")]
        # Keep a tier skip in the draw, ahead of the one actual conflict.
        f.shuffle.side_effect = lambda cases: cases.reverse()
        preview = self.ask([1, 0], preview=True, quick_only=True, rows=rows)
        self.assertEqual(preview.code, 0)
        actual = self.ask([0, 0], quick_only=True, rows=rows)
        self.assertEqual(actual.code, 1)
        self.assertEqual(f.workers, [])
        self.assertFalse(run_evidence.home().exists())
        names = [file+"::"+f.name for file in (f.b, f.a)]
        ok = tests.Said(0, "", f.root/"other")
        with (patch.object(tests, "tool", return_value=actual),
              patch.object(changes, "tool", side_effect=lambda p,*a: actual if p == tests.RUNNER and a[0] == "run" else ok),
              patch.object(tests, "handoff", return_value=([], {}))):
            direct, combined = tests.run_tests(quick_only=True), changes.check(quick_only=True)
        for answer in (direct, combined):
            data = answer.data if answer is direct else answer.data["tests"]
            self.assertEqual(answer.code, 1)
            self.assertTrue({"run", "selectedForRemeasurement", "quickOmissions"}.isdisjoint(data))
            self.assertIn(names[1], data["quickStop"][0])
            self.assertNotIn(names[0], "\n".join(data["quickStop"]))
            selection = data["refusedSelection"]
            self.assertEqual(selection["draw"], names)
            self.assertEqual(selection["request"]["policy"], "quick-only")
            line, = [s for s in preview.text.splitlines() if s.startswith("  Quick request · ")]
            self.assertEqual(selection["request"], json.loads(line.split(" · ")[1]))
            self.assertEqual(selection["omissionCounts"], {"default tier":1, "other tier":0, "duplicate":0,
                                                            "ambiguous":0, "discovered only":0, "unmatched":1})
            short = cli.render(answer)
            self.assertIn("2 drawn", short)
            self.assertIn("2 filtered timing names", short)
            self.assertIn(str(actual.log), short)
            self.assertNotIn(names[0], short)
            self.assertIn(names[0], cli.render(answer, full=True))
            self.assertNotIn("Twin.test_earlier", cli.render(answer, as_json=True))
        self.assertEqual(tests.account(actual.text), {})
        header, marker, raw = actual.text.rpartition(quick.REFUSED)
        self.assertTrue(marker)
        for damaged in (header, header+marker+"{", "ITL test run "+("a"*32)+"\n"+actual.text):
            report = {}
            tests.keep_refusal(tests.Said(1, damaged, actual.log), report)
            self.assertNotIn("refusedSelection", report)
        unsafe = dict(json.loads(raw), draw=[names[0], "/private/unknown.py::Twin.test_old"])
        report = {}
        tests.keep_refusal(tests.Said(1, header+marker+json.dumps(unsafe), actual.log), report)
        self.assertIsNone(report["refusedSelection"]["draw"])
        self.assertNotIn("/private", json.dumps(report))

    def test_only_automatic_inclusion_of_the_three_named_suites_is_exempt(self):
        f = self.f
        rows = []
        fixed = ("factory/test_borders.py", "llm-dlc/tools/test_architecture.py", "verification/test_workflow_replay.py")
        for file in (*fixed, "test_later.py"):
            (f.root/file).parent.mkdir(parents=True, exist_ok=True)
            (f.root/file).write_text(self.source)
            f.times[file] = {f.name:[0.45]*3}
            rows.append(dict(self.a, file=file))
        f.chosen = dict.fromkeys(fixed, "whole")
        self.assertEqual(self.ask([], rows=rows, quick_only=True).code, 0)
        for file in fixed:
            named = self.ask([], rows=rows, quick_only=True, files=[file])
            self.assertEqual(named.code, 1)
            self.assertIn(file+"::"+f.name, named.text)
            self.assertIn("named whole suite", named.text)
        with patch.object(quick, "EVERYWHERE", (*fixed, "test_later.py")):
            f.chosen["test_later.py"] = "added"
            result = self.ask([], rows=rows, quick_only=True)
            self.assertEqual(result.code, 1)
            self.assertIn("test_later.py", result.text)
        f.chosen[f.a] = "helper"
        self.assertEqual(self.ask([0], rows=[*rows,self.a], quick_only=True).code, 1)
        self.assertEqual(len(f.workers), 1)

    def test_edit_pending_and_multiple_retained_conflicts(self):
        f = self.f
        with patch.object(quick, "rewritten", return_value={f.name}):
            result = self.ask([1], changed=[f.a], quick_only=True)
            self.assertEqual(result.code, 1)
            self.assertIn(f.a+"::"+f.name, result.text)
            self.assertIn("edited", result.text)
        (f.root/f.b).write_text(self.source)
        pending = dict(self.b, tier="proof", retier="pending")
        both = self.ask([0, 0], rows=[self.a, pending], quick_only=True)
        self.assertEqual(both.code, 1)
        for file in (f.a, f.b):
            self.assertIn(file+"::"+f.name, both.text)
        self.assertEqual(f.workers, [])

    def test_short_boundary_unused_and_stale_histories_and_an_empty_run(self):
        f = self.f
        files = [f.a]
        for samples in ([0.4], [0.3,0.5], [0.3,0.2,0.6]):
            f.times[f.a] = {f.name:samples, "Twin.test_old":[1]*3}
            self.assertEqual(self.ask([], quick_only=True, files=files).code, 0)
        (f.root/f.a).write_text(self.source+"    def test_new(self): pass\n")
        self.assertEqual(self.ask([], quick_only=True, files=files).code, 0)
        f.times[f.a][f.name] = [0.201]*3
        before = len(f.workers)
        empty = self.ask([1,1], quick_only=True)
        self.assertEqual(empty.code, 0)
        self.assertEqual(len(f.workers), before)
        self.assertEqual(tests.account(empty.text)[f.field], [])
        self.assertIn("Quick filter · ", empty.text)

    def test_uncertain_evidence_cannot_authorize_a_retained_high_method(self):
        f = self.f
        for source, rows, why in (
            ("class T(:", [self.a], "discovery"),
            (self.source+"def load_tests(*args): pass\n", [self.a], "discovery"),
            (self.source, [self.a, self.a], "duplicate registration"),
            (self.source, [dict(self.a, tier="other")], "unknown registration"),
            (self.source, [dict(self.a, tier="proof")], "disagree"),
            (self.tagged.replace("from cost_tier", "from elsewhere"), [dict(self.a, tier="timing")], "disagree"),
            (self.source.replace("once", "some"), [self.a], "membership"),
        ):
            with self.subTest(why=why):
                (f.root/f.a).write_text(source)
                result = self.ask([0], rows=rows, quick_only=True)
                self.assertEqual(result.code, 1)
                self.assertIn("uncertain", result.text)
                self.assertIn(why, result.text)
        self.assertEqual(f.workers, [])

    def test_a_stale_timing_and_a_real_tier_skip_in_a_named_whole_file(self):
        f = self.f
        file = quick.EVERYWHERE[0]
        path = f.root/file
        path.parent.mkdir(parents=True)
        path.write_text(self.tagged.replace("timing", "proof")+"    def test_fast(self): pass\n")
        f.times[file] = {f.name:[0.6]*3, "Twin.test_fast":[0.1], "Twin.test_removed":[0.7]*3}
        rows = [dict(file=file, name=f.name, tier="proof"), dict(file=file, name="Twin.test_fast", tier="unit")]
        self.assertEqual(self.ask([], files=[file], rows=rows, quick_only=True).code, 0)
        f.times[file]["Twin.test_fast"] = [0.21]*3
        refused = self.ask([], files=[file], rows=rows, quick_only=True)
        self.assertEqual(refused.code, 1)
        self.assertIn("Twin.test_fast", refused.text)
        self.assertNotIn("test_removed", refused.text)
        self.assertNotIn("more", refused.text)

    def test_uncertain_method_text_stays_out_of_the_refusal(self):
        f = self.f
        file = quick.EVERYWHERE[1]
        path = f.root/file
        path.parent.mkdir(parents=True)
        path.write_text(self.source)
        invalid = "/private/other"+chr(27)+"[0m"
        f.times[file] = {f.name:[0.1], invalid:[0.8]*3}
        rows = [dict(self.a, file=file), dict(self.a, file=file, name=invalid)]
        result = self.ask([], files=[file], rows=rows, quick_only=True)
        self.assertEqual(result.code, 1)
        self.assertIn("uncertain membership", result.text)
        self.assertNotIn("/private/", result.text)
        self.assertNotIn(chr(27), result.text)

    def test_a_new_definition_with_a_retained_high_time_needs_registration(self):
        f = self.f
        (f.root/f.a).write_text(self.source + "    def test_new(self): pass\n")
        f.times[f.a] = {f.name:[0.1], "Twin.test_new":[0.45]*3}
        with patch.object(quick, "rewritten", return_value={"Twin.test_new"}):
            result = self.ask([], changed=[f.a], rows=[self.a], quick_only=True)
        self.assertEqual(result.code, 1)
        self.assertIn("unregistered", result.text)
        self.assertIn("Twin.test_new", result.text)
        self.assertEqual(f.workers, [])

    def test_a_filtered_sibling_in_a_retained_file_does_not_block_launch(self):
        f = self.f
        (f.root/f.a).write_text(self.source+"    def test_new(self): pass\n")
        f.times[f.a]["Twin.test_new"] = [0.01]
        extra = dict(self.a, name="Twin.test_new")
        result = self.ask([1], rows=[self.a, extra], quick_only=True)
        self.assertEqual(result.code, 0)
        self.assertEqual(f.workers, [[f.a]])
        self.assertIn("Quick filter", result.text)
        self.assertEqual(self.ask([0], rows=[self.a, extra], quick_only=True).code, 1)
        self.assertEqual(f.workers, [[f.a]])

    def test_a_whole_class_can_be_reserved_for_another_tier(self):
        f = self.f
        (f.root/f.b).write_text(self.source.replace("class Twin", '@cost("timing", "fixture")\nclass Twin'))
        self.assertEqual(self.ask([0], rows=[self.b], quick_only=True).code, 0)
        self.assertEqual(f.workers, [[f.b]])
        (f.root/f.b).write_text(self.source)
        self.assertEqual(self.ask([0], rows=[self.b], quick_only=True).code, 1)
        self.assertEqual(f.workers, [[f.b]])

    def test_nonlocal_sources_cannot_supply_a_tier_skip(self):
        f = self.f
        root = f.root/"project"
        root.mkdir()
        (root/f.b).symlink_to(f.root/f.b)
        for file in (str(f.root/f.b), "../"+f.b, f.b):
            with self.subTest(file=file), patch.object(Path, "read_text", side_effect=AssertionError("read other source")):
                stop = quick.quick_only_stop(root, [(file, [], {}, root)], [dict(self.b, file=file)],
                                             {file:f.times[f.b]}, [file+"::"+f.name], set())
                self.assertIn("uncertain discovery", stop)
                self.assertNotIn(str(f.root), stop)
                self.assertNotIn("../", stop)


class Refusal(test_quick_history.QuickFixture):
    """Any test worker, Cargo, replay or receipt in this fixture fails the test."""

    def setUp(self):
        super().setUp()
        self.changed = ["lib/test_touched.py"]
        self.enterContext(patch.multiple(runner, changed_paths=lambda *_: self.changed, parents_of=lambda *_: ["base"]))
        self.enterContext(patch.object(quick, "quick_once", return_value={self.file:{self.slow}}))
        self.enterContext(patch.object(quick.random, "random", return_value=0.0))
        self.samples[self.file][self.slow] = [0.21]*3
        self.path.write_text(json.dumps(self.samples))

    def test_mixed_request_stops_before_every_launch_and_write(self):
        original = self.path.read_bytes()
        for options in (["--changed"], ["--from", "base"]):
            stopped = self.invoke(*options, "--quick-only")
            self.assertEqual(stopped.code, 1)
            self.assertIn(self.file+"::"+self.slow, stopped.text)
            self.assertIn("minimum 0.21 s in 3", stopped.text)
            self.assertNotIn("ITL test", stopped.text)
            self.assertEqual(self.path.read_bytes(), original)
        self.changed = [self.file]
        with patch.object(quick, "rewritten", side_effect=quick.ComparisonError("unavailable parent")):
            stopped = self.invoke("--changed", "--quick-only")
        self.assertEqual(stopped.code, 1)
        self.assertIn("unavailable parent", stopped.text)
        self.path.unlink()
        for request in (["--changed"], [self.file], [quick.EVERYWHERE[0]]):
            if request[0] in quick.EVERYWHERE:
                self.rows = [dict(file=request[0], name=self.slow, tier="unit")]
                path = self.root/request[0]
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(self.source)
            stopped = self.invoke(*request, "--quick-only")
            self.assertEqual(stopped.code, 1)
            self.assertIn("missing timing history", stopped.text)
            self.assertNotIn(quick.REFUSED, stopped.text)

    def test_both_factory_wrappers_report_the_stop_and_other_checks(self):
        fixed = quick.EVERYWHERE[0]
        path = self.root/fixed
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.source)
        self.rows.append(dict(file=fixed, name=self.slow, tier="unit"))
        self.path.write_text(json.dumps({**self.samples, fixed:self.samples[self.file]}))
        commands = []
        def tool(path, *args, **kw):
            if path == tests.RUNNER and args[0] == "run":
                commands.append(args)
                return self.invoke(*args[1:])
            return tests.Said(int(path==script_targets.GUIDES), "independent guide result", self.root/"other")
        with patch.object(tests, "tool", tool), patch.object(changes, "tool", tool), patch.object(tests, "handoff", return_value=([], {})):
            for words, target in ((["test","run",fixed], fixed), (["test","run","--from","base"], self.file),
                                  (["change","check","--from","base"], self.file)):
                shown = []
                self.assertEqual(cli.run([*words, "--quick-only"], out=shown.append), 1)
                self.assertEqual(cli.run([*words, "--quick-only", "--json"], out=shown.append), 1)
                answer = json.loads(shown[1])
                if words[0] == "change":
                    self.assertEqual(answer["guides"]["exit"], 1)
                    self.assertEqual(answer["retired names"]["exit"], 0)
                    self.assertEqual(answer["test register"]["exit"], 0)
                    self.assertIn("independent guide result", shown[0])
                    answer = answer["tests"]
                self.assertEqual(answer["exit"], 1)
                self.assertIn(target+"::"+self.slow, answer["quickStop"][0])
                self.assertIn(answer["quickStop"][0], shown[0])
                self.assertNotIn("run", answer)
                self.assertNotIn("change commit", shown[0])
        self.assertEqual(commands[::2], [("run",fixed,"--quick-only"),
                                         ("run","--changed","--from","base","--quick-only"),
                                         ("run","--changed","--from","base","--quick-only")])

    def test_a_stricter_assignment_checks_the_automatic_suites_through_both_wrappers(self):
        fixed = quick.EVERYWHERE[0]
        path = self.root/fixed
        path.parent.mkdir(parents=True)
        path.write_text(self.source)
        self.rows = [dict(file=fixed, name=self.slow, tier="unit")]
        self.path.write_text(json.dumps({fixed:self.samples[self.file]}))
        strict = ["--quick-only", "--no-slow-exceptions"]
        self.assertIn("automatic whole suite", self.preview("--changed", "--quick-only"))
        self.assertEqual(self.invoke("--changed", *strict, "--dry-run").code, 1)
        def tool(path, *args, **kw):
            if path == tests.RUNNER and args[0] == "run":
                self.assertEqual(list(args[1:]), ["--changed", *strict])
                return self.invoke(*args[1:])
            return tests.Said(0, "", self.root/"other")
        with patch.object(tests, "tool", tool), patch.object(changes, "tool", tool), patch.object(tests, "handoff", return_value=([], {})):
            for words in (["test", "run"], ["change", "check"]):
                shown = []
                self.assertEqual(cli.run([*words, *strict], out=shown.append), 1)
                self.assertIn("automatic suite under --no-slow-exceptions", shown[0])
                self.assertIn(fixed+"::"+self.slow, shown[0])
                self.assertEqual(cli.run([*words, strict[-1]], err=lambda _: None), 2)

    def test_factory_forwards_the_previewed_worker_limit_and_marks_python_only_coverage(self):
        flags = ["--quick-only", "--no-slow-exceptions", "--python-jobs", "4", "--only", "python"]
        preview = self.invoke("--changed", *flags, "--dry-run")
        self.assertEqual(preview.code, 1)
        self.assertIn("Python worker limit · 4", preview.text)
        commands = []
        ok = tests.Said(0, "ITL test evidence {\"suites\":[]}\ndefault tier: 2 of 2 passed", self.root/"log")

        def tool(path, *args, **options):
            if path == tests.RUNNER and args[0] == "run":
                commands.append(args)
                return self.invoke(*args[1:]) if refuse else ok
            if path == "factory":  # Lint names its own language, whatever the test runner was asked.
                self.assertEqual(args, ("lint", "--changed", "--only", "python"))
            else:
                self.assertTrue({"--only", "--python-jobs"}.isdisjoint(args))
            return tests.Said(0, "", self.root/"other")

        with (patch.object(tests, "tool", tool), patch.object(changes, "tool", tool),
              patch.object(tests, "handoff", return_value=([], {}))):
            for refuse in (True, False):
                for words in (["test", "run"], ["change", "check"]):
                    answer = cli._answer(cli.TABLE[" ".join(words)], flags)
                    self.assertEqual(answer.code, int(refuse))
                    self.assertEqual(commands[-1], ("run", "--changed", *flags))
                    self.assertIn("Python only · check Rust separately", cli.render(answer))
                    self.assertNotIn("change commit", cli.render(answer))
                    data = answer.data if words[0] == "test" else answer.data["tests"]
                    self.assertEqual((data["requestedPythonJobs"], data["requestedOnly"]), (4, "python"))
                    if refuse:
                        self.assertIn(self.file+"::"+self.slow, data["quickStop"][0])
                        self.assertNotIn("run", data)
            named = tests.run_tests(self.file, python_jobs="1", quick_only=True)
            self.assertEqual(commands[-1], ("run", self.file, "--quick-only", "--python-jobs", "1"))
            self.assertNotIn("requestedOnly", named.data)
            self.assertEqual(len(commands), 5)

    def test_invalid_worker_or_language_choices_cannot_launch_another_scope(self):
        with (patch.object(tests, "tool", side_effect=AssertionError("launched")),
              patch.object(changes, "tool", side_effect=AssertionError("launched"))):
            for words in (["test", "run"], ["change", "check"]):
                for args in (["--only", "rust"], ["--only", ""], ["--python-jobs", "0"],
                             ["--python-jobs", "-1"], ["--python-jobs", "two"]):
                    with self.subTest(words=words, args=args):
                        self.assertEqual(cli.run([*words, "--quick-only", *args], err=lambda _: None), 2)
            self.assertEqual(cli.run(["test", "run", self.file, "--only", "python"], err=lambda _: None), 2)

    def test_reject_incompatible_requests_before_any_run(self):
        for args in ([], ["--whole"], ["--changed","--slow"], ["--changed","--tier","unit"],
                     ["--changed","--only","rust"], ["--test","one"]):
            with self.subTest(args=args), self.assertRaises(SystemExit) as stop:
                self.invoke(*args, "--quick-only")
            self.assertEqual(stop.exception.code, 2)
        with patch.object(tests, "tool", side_effect=AssertionError("launched")):
            self.assertEqual(cli.run(["test","run","--quick-only","--slow"], err=lambda _: None), 2)

    def test_the_command_line_checks_its_own_preview(self):
        guarded = self.invoke("--changed", "--dry-run", "--quick-only")
        self.assertEqual(guarded.code, 1)
        self.assertIn("Quick Python preview", guarded.text)
        self.assertIn("Quick tests stopped before launch", guarded.text)
        self.assertIn(self.file+"::"+self.slow, guarded.text)
        self.assertIn("unittest", self.preview("--changed"))
        self.assertNotIn("ITL test run", guarded.text)

    # guards: esc-418b29ef2c8949f7b201ba6c98688245
    def test_the_same_refusal_keeps_every_identity_beyond_the_short_answer(self):
        names = [f"T.test_{i:02}" for i in range(20)]
        self.changed = [self.file]
        self.rows = [dict(file=self.file, name=name, tier="unit") for name in names]
        self.path.write_text(json.dumps({self.file:{name:[0.4]*3 for name in names}}))
        (self.root/self.file).write_text("import unittest\nclass T(unittest.TestCase):\n" +
                                         "".join(f"    def {name[2:]}(self): pass\n" for name in names))
        with patch.object(quick, "rewritten", return_value=set(names)):
            stopped = self.invoke("--changed", "--quick-only")
        self.assertEqual(stopped.code, 1)
        ids = [self.file+"::"+name for name in names]
        ok = tests.Said(0, "", self.root/"other")
        with (patch.object(tests, "tool", return_value=stopped),
              patch.object(changes, "tool", side_effect=lambda p,*a: stopped if p == tests.RUNNER and a[0] == "run" else ok),
              patch.object(tests, "handoff", return_value=([], {}))):
            direct = tests.run_tests(quick_only=True)
            combined = changes.check(quick_only=True)
        for answer in (direct, combined):
            data = json.loads(cli.render(answer, as_json=True))
            if answer is combined:
                self.assertIn("retired names", cli.render(answer))
                data = data["tests"]
            self.assertEqual(answer.code, 1)
            for text in ("\n".join(data["quickStop"]), cli.render(answer, full=True)):
                self.assertEqual([name for name in ids if name in text], ids)
            short = cli.render(answer)
            self.assertEqual([name for name in ids if name in short], ids[:3])
            self.assertIn("17 more", short)
            self.assertIn(str(stopped.log), short)
            self.assertEqual(data["refusedSelection"]["draw"], [])
            self.assertNotIn("run", data)
