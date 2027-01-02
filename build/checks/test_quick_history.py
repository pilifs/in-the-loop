"""Quick selection with disposable timing files and every launch point disabled."""
import contextlib
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks import default_run, guard_links, quick_tests as quick, test_costs as runner  # noqa: E402
from factory import run as cli  # noqa: E402
from factory.commands import changes, tests  # noqa: E402


class QuickFixture(unittest.TestCase):
    file = "test_first.py"
    fast, slow = "T.test_fast", "T.test_slow"
    source = "import unittest\nclass T(unittest.TestCase):\n    def test_fast(self): pass\n    def test_slow(self): pass\n"

    def setUp(self):
        top = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = top / "root"
        self.root.mkdir()
        self.path = top / "isolated/in-the-loop/python-case-seconds.json"
        self.warm = top / "home/.cache/in-the-loop/python-case-seconds.json"
        self.samples = {self.file: {self.fast: [0.01], self.slow: [5] * 3}}
        self.warm.parent.mkdir(parents=True)
        self.warm.write_text(json.dumps(self.samples))
        self.path.parent.mkdir(parents=True)
        self.inventory = self.root / "inventory.json"
        self.rows = [dict(file=self.file, name=name, tier="unit") for name in (self.fast, self.slow)]
        (self.root / self.file).write_text(self.source)
        self.enterContext(patch.dict(os.environ, HOME=str(top / "home"), XDG_CACHE_HOME=str(top / "isolated"),
                                     ITL_UNDER_TEST="1", VERIFY_JOB_ID="", ITL_TEST_CONTEXT=""))
        self.enterContext(patch.multiple(runner, ROOT=self.root, INVENTORY=self.inventory, join_kill_order=lambda: None,
                                        changed_selection=lambda *_: ([], {r["file"]: "fixture" for r in self.rows})))
        self.enterContext(patch.object(guard_links, "validate", return_value=[]))
        self.enterContext(patch.object(default_run, "lock"))
        self.enterContext(patch.object(tests, "ROOT", self.root))
        self.enterContext(patch("factory.base.deprecation.local", return_value=dict(ok=True, findings=[], gaps=[])))
        self.save_fixture = quick.save
        for module, name in ((runner, "python_results"), (runner.rust_test_run, "run"), (runner.subprocess, "Popen"),
                             (runner.run_evidence, "Run"), (quick, "save"), (default_run, "Started"), (default_run, "attempted")):
            self.enterContext(patch.object(module, name, side_effect=AssertionError(f"started {name}")))

    def invoke(self, *args):
        self.inventory.write_text(json.dumps(dict(python=self.rows, rust=[])))
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = runner.main(["run", *args])
        return tests.Said(code, out.getvalue(), self.root / "log")

    def preview(self, *args):
        result = self.invoke(*args, "--dry-run")
        self.assertEqual(result.code, 0, result.text)
        return result.text

    def commands(self, text):
        """Retained names now appear in the explanation. Check exclusions in the actual worker commands."""
        _, marker, commands = text.partition("JVMCONTRACT_TEST_TIER=")
        self.assertTrue(marker, text)
        return commands


class TimingHistory(QuickFixture):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.multiple(runner, changed_paths=lambda *_: ["helper.py"], parents_of=lambda *_: ["parent"]))

    def refused(self, reason, *args, unknown=2, files=1):
        for ending in (["--dry-run"], []):
            result = self.invoke(*args, *ending)
            self.assertEqual(result.code, 1)
            for expected in (reason, f"{files} affected Python file", f"{unknown} known methods without usable timings",
                             "in-the-loop/python-case-seconds.json", "--dry-run"):
                self.assertIn(expected, result.text)
            for unexpected in ("ITL test evidence", "nothing to run", "python3 -m unittest", "cargo test --manifest", "replay.py run"):
                self.assertNotIn(unexpected, result.text)
        return result

    def test_a_lost_snapshot_stops_named_changed_and_mixed_requests_before_launch(self):
        self.path.write_text(json.dumps(self.samples))
        read, reads = Path.read_bytes, []

        def observe(p):
            reads.append(p)
            return read(p)

        with patch.object(Path, "read_bytes", observe):
            warm = self.preview(self.file)
            self.assertIn("ITL_TESTS_LEFT_OUT=" + self.slow, warm)
            self.assertNotIn(self.fast, self.commands(warm))
            self.assertIn(self.file + "::" + self.fast + " · short", warm)
            self.assertEqual(reads.count(self.path), 1)
            self.path.unlink()
            self.assertEqual(self.invoke(self.file).code, 1)  # no failed preview in between
            self.assertEqual(reads.count(self.path), 2)
            self.refused("missing", self.file)
            self.path.with_name("python-cases-once-quick.json").write_text(json.dumps({self.file: [self.slow]}))
            for args in (["--changed"], ["--from", "base"], [self.file]):
                self.refused("missing", *args)
            self.assertFalse(self.path.exists())
            self.assertNotIn(self.warm, reads)
            with patch.dict(os.environ, XDG_CACHE_HOME=""):
                self.assertIn(self.slow, self.preview(self.file))
            self.assertEqual(reads.count(self.warm), 1)
            self.path.write_text(json.dumps(self.samples))
            self.assertEqual(self.preview(self.file), warm)

    def test_only_usable_reached_default_tier_samples_count(self):
        always = quick.EVERYWHERE[0]
        self.rows.extend([dict(file=always, name=self.fast, tier="unit"), dict(file=self.file, name="T.test_proof", tier="proof"),
                          dict(file=self.file, name="T.test_timing", tier="timing")])
        unrelated = {"test_other.py": {self.fast: [1]}, always: {self.fast: [1]},
                     self.file: {"T.test_gone": [1], "T.test_proof": [1], "T.test_timing": [1]}}
        for text, reason in [("", "empty"), ("{}", "empty"), ("{", "invalid"), ("[]", "invalid"),
                             (json.dumps(unrelated), "no usable"), (json.dumps({self.file: []}), "invalid"),
                             (json.dumps({self.file: {self.fast: [], self.slow: [False]}}), "invalid")]:
            with self.subTest(text=text):
                self.path.write_text(text)
                self.refused(reason, "--changed")
        self.path.unlink()
        self.path.mkdir()
        self.refused("unreadable", "--changed")
        self.assertTrue(self.path.is_dir())

    def test_coverage_excludes_stale_keys_and_discovery_markers(self):
        other = "test_other.py"
        self.rows.extend([dict(file=other, name=self.fast, tier="tool"),
                          dict(file=other, name=self.slow, tier="proof", retier="pending")])
        self.refused("missing", "--changed", unknown=4, files=2)
        self.path.write_text(json.dumps({**self.samples, other: {"T.test_gone": [0.1]}}))
        self.refused("no usable", "--changed")
        self.rows.append(dict(file=other, name="", tier="unit"))
        stop = self.refused("no usable", "--changed")
        self.assertIn("unresolved discovery in 1 file", stop.text)
        self.path.write_text(json.dumps({**self.samples, other: {self.fast: [0]}}))
        self.assertIn(self.slow, self.preview("--changed"))

    # guards: esc-4df5746b4a524c7195b8ed0a53f054df
    def test_the_saved_entry_of_an_opt_in_suite_survives_a_skipped_run(self):
        source = 'import os\n@unittest.skipUnless(os.environ.get("ENABLE_FIXTURE"), "optional")\nclass T'
        (self.root / self.file).write_text(self.source.replace("class T", source))
        self.save_fixture([{"target": self.file, "setup": {}, "leftOut": False, "cases": [
            {"name": "m." + name, "status": "skipped"} for name in (self.fast, self.slow)]}], self.path)
        self.assertEqual(json.loads(self.path.read_bytes()), {self.file: {}})
        with patch.dict(os.environ, ENABLE_FIXTURE=""):
            self.assertIn("unittest test_first", self.preview(self.file))
            self.path.unlink()
            self.refused("missing", self.file)
            self.path.write_text(json.dumps({self.file: {self.slow: []}}))
            self.refused("invalid", self.file)
        self.path.write_text(json.dumps({self.file: {}, "other.py": {self.fast: [0.01]}}))
        with patch.dict(os.environ, ENABLE_FIXTURE="yes"):
            self.refused("no usable", self.file)

    # guards: esc-2b8ddce4ddb44b7d96808e77552bd22b
    def test_the_first_run_after_a_commit_needs_coverage_from_an_established_suite(self):
        other = "test_other.py"
        self.rows.append(dict(file=other, name=self.fast, tier="unit"))
        (self.root / other).write_text(self.source)
        self.path.write_text(json.dumps(self.samples))
        self.assertIn("unittest test_other", self.preview("--changed"))
        self.assertIn(self.slow, self.preview(self.file, other))
        self.refused("no usable", other, unknown=1)
        self.path.write_text(json.dumps({**self.samples, other: {self.fast: [False]}}))
        self.refused("invalid", "--changed", unknown=1)
        self.path.write_text(json.dumps({**self.samples, other: []}))
        self.save_fixture([{"target": self.file, "leftOut": True, "setup": {}, "cases": []}], self.path)
        self.refused("invalid", "--changed", unknown=1)
        # Timings learned by naming a newly added suite alone cannot establish coverage for older files.
        self.path.write_text(json.dumps(self.samples))
        (self.root / ".jj").mkdir()
        with patch.object(runner, "changed_paths", return_value=[self.file]), \
                patch.object(quick.subprocess, "run", return_value=unittest.mock.Mock(returncode=0, stdout="")):
            self.refused("no usable", "--changed", unknown=1)

    def test_a_damaged_sibling_cannot_disappear_beside_a_valid_sample(self):
        for bad in (None, [], [1]*4, [False], [True], [-1], ["0.1"], [float("nan")], [float("inf")], [float("-inf")]):
            with self.subTest(bad=bad):
                text = json.dumps({self.file: {self.fast: [0.02], self.slow: bad}})
                self.path.write_text(text)
                self.refused("invalid", self.file, unknown=1)
                self.assertEqual(self.path.read_text(), text)
        self.path.write_text('{"test_first.py":{"T.test_fast":[0.1],"T.test_slow":[5,5,5],"T.test_slow":[0]}}')
        self.refused("invalid", self.file, unknown=1)
        self.save_fixture([{"target": "test_other.py", "leftOut": False, "setup": {}, "cases": []}], self.path)
        self.refused("invalid", self.file, unknown=1)
        # A failed method still exists. Its invalid sample cannot become an ordinary
        # untimed method beside a fresh passing neighbour.
        self.save_fixture([{"target": self.file, "leftOut": False, "setup": {}, "cases": [
            {"name": "m." + self.fast, "status": "passed", "seconds": 0.02},
            {"name": "m." + self.slow, "status": "failed"}]}], self.path)
        self.refused("invalid", self.file, unknown=1)
        self.path.write_text(json.dumps({self.file: {self.fast: [3, 4], "T.test_gone": [None]}, "other.py": False}))
        self.assertNotIn("ITL_TESTS_LEFT_OUT=" + self.fast, self.preview(self.file))

    def test_a_newly_registered_file_must_be_absent_from_the_base(self):
        (self.root / ".jj").mkdir()
        with patch.object(quick.subprocess, "run") as listing, patch.object(runner, "changed_paths", return_value=[self.file]):
            listing.return_value = unittest.mock.Mock(returncode=0, stdout="")
            self.assertIn("unittest test_first", self.preview(self.file))
            self.assertIn("@-", listing.call_args.args[0])
            self.assertIn("unittest test_first", self.preview("--from", "base"))
            self.assertIn("base", listing.call_args.args[0])
            listing.return_value.stdout = self.file + "\0"
            self.refused("missing", self.file)
            listing.return_value = unittest.mock.Mock(returncode=1, stdout="")
            self.refused("missing", self.file)
            self.rows.clear()
            self.refused("missing", self.file)

    def test_discovery_and_the_quick_draw_keep_their_existing_rules(self):
        new = "test_new.py"
        (self.root / new).write_text(self.source)
        self.assertIn("unittest test_new", self.preview(new))
        self.refused("missing", self.file, new)
        self.path.write_text(json.dumps({self.file: {self.fast: [5]*3, self.slow: [5]*3}}))
        self.assertIn("nothing to run", self.preview(self.file))
        (self.root / self.file).write_text(self.source + "    def test_new(self): pass\n")
        self.assertIn("unittest test_first", self.preview(self.file))
        self.assertIn(self.slow, self.preview(self.file))
        with patch.object(runner, "changed_paths", return_value=[self.file]), \
                patch.object(quick.subprocess, "run", return_value=unittest.mock.Mock(returncode=0, stdout=self.source.replace("test_fast", "test_before"))):
            rewritten = self.preview("--changed")
            self.assertIn(self.slow, rewritten)
            self.assertNotIn(self.fast, self.commands(rewritten))
            self.assertIn(self.file + "::" + self.fast + " · high", rewritten)
        (self.root / self.file).write_text(self.source)
        self.path.write_text(json.dumps({self.file: {self.fast: [0.6]*3, self.slow: [5]*3}}))
        self.path.with_name("python-cases-once-quick.json").write_text(json.dumps({self.file: [self.fast, self.slow]}))
        with patch.object(quick.random, "random", return_value=0):
            drawn = self.preview("--changed")
            self.assertIn("now measured again: " + self.file + "::" + self.fast, drawn)
            self.assertIn(self.slow, drawn)
            self.assertIn("nothing to run", self.preview(self.file))

    def test_unaffected_scopes_and_whole_run_authority(self):
        self.assertIn("cargo test", self.preview("--changed", "--only", "rust"))
        with patch.object(runner, "changed_selection", return_value=(None, {})):
            self.assertIn("nothing to run", self.preview("--changed"))
        self.rows = [dict(file=quick.EVERYWHERE[0], name=self.fast, tier="unit")]
        self.assertIn("unittest", self.preview("--changed"))
        self.rows = [dict(file=self.file, name=self.fast, tier="unit")]
        with patch.object(quick, "timing_stop", side_effect=AssertionError("filtered an unrestricted request")):
            with patch.object(runner.person, "in_agent_session", return_value=True):
                self.assertEqual(self.invoke().code, 2)
            self.assertIn("unittest", self.preview("--changed", "--slow"))
            self.assertIn("unittest", self.preview("--whole"))

    def test_both_short_factory_answers_lead_with_the_stop_and_keep_the_failure(self):
        stop = self.refused("missing", "--changed")
        good = tests.Said(0, "", self.root / "log")
        with patch.object(tests, "tool", return_value=stop), \
                patch.object(changes, "tool", side_effect=lambda path, *args: stop if path == changes.RUNNER else good):
            for args in (["test", "run", self.file], ["change", "check"]):
                shown = []
                self.assertEqual(cli.run(args, out=shown.append), 1)
                first = shown[0].splitlines()[0]
                self.assertIn("missing timing history", first)
                self.assertIn("1 affected Python file", first)
                self.assertIn("2 known methods", first)
                self.assertIn("in-the-loop/python-case-seconds.json", shown[0])
                self.assertNotIn("change commit", shown[0])

    def test_a_stop_before_the_draw_names_only_affected_methods_and_unresolved_discovery(self):
        other = "test_other.py"
        (self.root / other).write_text(self.source)
        self.rows.extend([dict(file=self.file, name=self.slow, tier="unit"),
                          dict(file=other, name=self.fast, tier="tool"),
                          dict(file=other, name=self.slow, tier="proof", retier="pending"),
                          dict(file=other, name="T.test_timed", tier="timing"),
                          dict(file=other, name="", tier="unit")])
        self.path.write_text(json.dumps({self.file: {self.fast: [0.1], self.slow: [False]},
                                         other: {"T.test_stale": [0.3], "T.test_timed": [0.01]}}))
        with patch.object(quick, "quick_once", side_effect=AssertionError("no draw")):
            preview, refused = (self.invoke("--changed", "--quick-only", *args) for args in (["--dry-run"], []))
        names = [self.file+"::"+self.slow, other+"::"+self.fast, other+"::"+self.slow]
        for result in (preview, refused):
            self.assertEqual(result.code, 1)
            self.assertIn("3 known methods", result.text)
            self.assertIn("1 file(s)", result.text)
            self.assertIn(names[0]+" · invalid", result.text)
            self.assertIn(other+" · discovery incomplete", result.text)
            for unseen in ("test_stale", "test_timed", self.file+"::"+self.fast, "Refused selection"):
                self.assertNotIn(unseen, result.text)
        good = tests.Said(0, "", self.root / "other")
        with (patch.object(tests, "tool", return_value=refused),
              patch.object(changes, "tool", side_effect=lambda p, *a: refused if p == changes.RUNNER else good),
              patch.object(tests, "handoff", return_value=([], {}))):
            for guarded in (False, True):
                direct, combined = tests.run_tests(quick_only=guarded), changes.check(quick_only=guarded)
                for answer in (direct, combined):
                    data = answer.data if answer is direct else answer.data["tests"]
                    self.assertEqual(answer.code, 1)
                    self.assertTrue({"run", "refusedSelection", "selectedForRemeasurement", "quickOmissions"}.isdisjoint(data))
                    short = cli.render(answer)
                    self.assertIn(str(refused.log), short)
                    self.assertIn("2 more timing gaps", short)
                    self.assertNotIn(names[-1], short)
                    for shown in (cli.render(answer, full=True), "\n".join(data["quickStop"])):
                        for name in names:
                            self.assertEqual(shown.count(name), 1)
                        self.assertIn(other+" · discovery incomplete", shown)

    def test_a_timing_gap_never_quotes_an_unusable_identity_or_a_sample(self):
        local = dict(file=self.file, name="T.test_unsafe\nextra line")
        outside = dict(file="../other.py", name=self.fast)
        rows = [local, outside]
        stop = quick.timing_stop([(r["file"], [], {}, "") for r in rows], rows, [],
                                 {}, quick.TimingProblems(reason="missing"), self.root, [], ())
        self.assertIn("2 known methods", stop)
        self.assertEqual(stop.count("identity unavailable"), 2)
        self.assertNotIn("extra line", stop)
        self.assertNotIn("other.py", stop)


class Preview(QuickFixture):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.multiple(runner, changed_paths=lambda *_: ["helper.py"], parents_of=lambda *_: ["parent"]))
        self.rows = []
        self.samples = {}

    def file_with(self, file, names, tag="unit"):
        path = self.root / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("import unittest\nclass T(unittest.TestCase):\n" +
                        "".join(f"    def {name.split('.')[1]}(self): pass\n" for name in names))
        self.rows.extend(dict(file=file, name=n, tier=tag) for n in names)
        self.samples[file] = {n: times for n, times in names.items() if times}
        self.path.write_text(json.dumps(self.samples))
        return path

    @staticmethod
    def details(text):
        return [line for line in text.splitlines() if line.startswith("  Preview ")]

    def test_automatic_named_and_additional_whole_files_are_distinct(self):
        original = ("factory/test_borders.py", "llm-dlc/tools/test_architecture.py", "verification/test_workflow_replay.py")
        self.assertEqual(quick._WHOLE_GROUP, original)
        for file in original:
            self.file_with(file, {self.fast:[0.02]*3, self.slow:[0.41]*3})
        shown = self.preview("--changed")
        self.assertEqual(len(self.details(shown)), 3)
        self.assertIn("3 automatic in the three whole suites · 0 other quick inclusions", shown)
        self.assertIn("A later run can redraw", shown)
        for file in original:
            self.assertIn(f"{file}::{self.slow} · high · minimum 0.41 s in 3 · automatic whole suite", shown)
        named = self.preview(original[0])
        self.assertIn("0 automatic in the three whole suites · 1 other quick", named)
        self.assertIn("named whole suite", named)
        self.assertIn("Named files have no draw", named)
        self.assertNotIn("redraw", named)
        self.file_with(self.file, {self.slow:[0.6]*3})
        with patch.object(quick, "EVERYWHERE", (*quick.EVERYWHERE, self.file)):
            more = self.preview("--changed")
        self.assertIn("3 automatic in the three whole suites · 1 other quick", more)
        self.assertIn("other whole suite", more)

    def test_a_retained_file_does_not_retain_its_filtered_sibling(self):
        self.file_with(self.file, {self.fast:[0.1], self.slow:[0.4]*3})
        with patch.object(quick.random, "random", side_effect=AssertionError("no draw candidate")):
            shown = self.preview("--changed")
        self.assertIn("ITL_TESTS_LEFT_OUT=" + self.slow, self.commands(shown))
        self.assertIn("0 filtered registrations could be drawn", shown)
        self.assertNotIn(self.file + "::" + self.slow, shown)
        self.assertEqual(len(self.details(shown)), 1)
        self.assertIn("short · minimum 0.1 s in 1 · not filtered", self.details(shown)[0])
        self.assertIn("No execution or permission is established", shown)
        self.assertNotIn("Quick Python preview", self.preview("--changed", "--only", "rust"))

    def test_a_high_but_uncertain_identity_is_separate_from_ordinary_inclusions(self):
        whole = quick.EVERYWHERE[0]
        path = self.file_with(whole, {self.slow:[0.31]*3, self.fast:[0.25]*3})
        source = path.read_text()
        good = self.rows.copy()
        for label, body, entries, reason in (
            ("stale", source.replace("    def test_slow(self): pass\n", ""), good, "membership uncertain"),
            ("duplicate", source, good + [good[0]], "membership uncertain"),
            ("tier", source, [dict(good[0], tier="other"), good[1]], "tier unknown"),
        ):
            with self.subTest(label=label):
                path.write_text(body)
                self.rows = entries
                shown = self.preview("--changed")
                self.assertIn("1 automatic in the three whole suites · 0 other quick inclusions · 0 other-tier skips · 1 uncertain", shown)
                row, = [s for s in self.details(shown) if self.slow in s]
                self.assertIn(reason, row)
                self.assertIn("Static discovery · incomplete", shown)

    def test_dynamic_and_unreadable_sources_report_discovery_gaps(self):
        path = self.file_with(self.file, {self.fast:[0.01]*3})
        source = path.read_text()
        for body, gaps in ((source + "def load_tests(loader, tests, pattern): return tests\n", 1), ("class T(:", 2)):
            with self.subTest(body=body):
                path.write_text(body)
                shown = self.preview("--changed")
                self.assertIn(f"Static discovery · incomplete ({gaps} gaps)", shown)
                self.assertIn(self.file + " · discovery incomplete", shown)

    def test_an_unconfirmed_method_name_is_escaped_in_preview_text(self):
        file = quick.EVERYWHERE[0]
        self.file_with(file, {self.fast:[0.1]*3})
        self.rows.append(dict(file=file, name="T.test_missing" + chr(27) + "[0m", tier="unit"))
        shown = self.preview("--changed")
        self.assertNotIn(chr(27), shown)
        self.assertIn(r"T.test_missing\x1b[0m", shown)
        self.assertIn("membership uncertain", shown)

    def test_history_boundary_incomplete_discovery_and_a_valid_neighbor(self):
        whole = quick.EVERYWHERE[0]
        self.file_with(whole, {"T.test_at":[0.2,0.4,0.6], "T.test_short":[0.8,0.9],
                               "T.test_unknown":[], "T.test_over":[0.2004,0.4,0.6]})
        broken = self.file_with("test_bad.py", {self.fast:[0.1]*3})
        broken.write_text("class Bad(\n")
        path = self.file_with("test_valid.py", {self.fast:[0.1]*3})
        path.write_text(path.read_text() + "    def test_new(self): pass\n")
        self.samples[whole]["T.test_gone"] = [0.8]*3
        self.path.write_text(json.dumps(self.samples))
        shown = self.preview("--changed")
        self.assertIn("1 above 0.2 s in all 3", shown)
        self.assertIn("T.test_over · high · minimum 0.2004", shown)
        self.assertIn("T.test_at · boundary", shown)
        self.assertLess(shown.index("T.test_over · high"), shown.index("T.test_at · boundary"))
        self.assertIn("T.test_short · short · minimum 0.8 s in 2", shown)
        self.assertIn("T.test_unknown · missing", shown)
        self.assertNotIn("T.test_gone", shown)
        self.assertIn("test_bad.py · discovery incomplete", shown)
        self.assertIn("test_valid.py::T.test_new · missing · no usable samples · unknown · unregistered", shown)
        self.assertIn("Static discovery · incomplete", shown)

    def test_the_same_draw_exposes_other_tier_skips_and_every_long_list_member(self):
        whole = quick.EVERYWHERE[1]
        methods = {f"T.test_slow{i}":[0.5]*3 for i in range(40)}
        self.file_with(whole, methods)
        self.file_with(self.file, {self.slow:[0.6]*3}, tag="timing")
        self.file_with("other/test_first.py", {self.slow:[0.3]*3})
        self.path.with_name("python-cases-once-quick.json").write_text(json.dumps({self.file:[self.slow]}))
        with patch.object(quick, "times", wraps=quick.times) as read, patch.object(quick.random, "random", return_value=0) as roll:
            shown = self.preview("--changed")
        read.assert_called_once()
        roll.assert_called_once()
        details = self.details(shown)
        self.assertEqual(len(details), 41)
        self.assertIn("41 numbered details", shown)
        self.assertIn("truncated", shown)
        self.assertIn("40 automatic in the three whole suites · 0 other quick inclusions · 1 other-tier skips", shown)
        self.assertIn("test_first.py::T.test_slow · high · minimum 0.6 s in 3 · drawn · other tier skip", shown)
        self.assertNotIn("other/test_first.py::", shown)
        self.assertEqual({line.split(" · ")[1] for line in details},
                         {self.file+"::"+self.slow} | {whole+"::"+name for name in methods})
        for index, line in enumerate(details, 1):
            self.assertTrue(line.startswith(f"  Preview {index}/41 "))

    # guards: esc-9fd4bd2b259641ea88789f4001b61556 esc-5fd9c59efd4741da8be0262edd75d1aa
    def test_the_documented_preview_command_keeps_every_summary_line_before_the_rows(self):
        guide = (Path(__file__).resolve().parents[2] / "lib" / "README.md").read_text()
        match = re.search(r"sed -n '/\^Quick Python preview/,\+(\d+)p'", guide)
        self.assertIsNotNone(match)
        offset = int(match[1])
        self.file_with(self.file, {self.fast: [0.1], self.slow: [0.4] * 3})
        for args in (("--changed",), (self.file,)):
            with self.subTest(args=args):
                lines = self.preview(*args).splitlines()
                start = next(i for i, line in enumerate(lines) if line.startswith("Quick Python preview · "))
                kept = lines[start:start + offset + 1]
                self.assertTrue(any(line.startswith("  Quick request · ") for line in kept))
                self.assertTrue(any(line.startswith("  Python worker limit · ") for line in kept))
                self.assertTrue(any(line.startswith("  Static discovery · ") for line in kept))
                self.assertIn("No execution or permission is established.", kept[-1])
                self.assertTrue(lines[start + offset + 1].startswith("  Preview 1/"))
                self.assertNotIn("No execution or permission is established.", "\n".join(lines[start:start + offset]))


class ParentComparison(QuickFixture):
    def setUp(self):
        super().setUp()
        (self.root / ".jj").mkdir()
        self.current = self.source.replace("test_fast(self): pass", "test_fast(self): pass  # comment")
        self.current = self.current.replace("test_slow(self): pass", "test_slow(self): return 2")
        (self.root / self.file).write_text(self.current)
        self.path.write_text(json.dumps({self.file: {self.fast: [5] * 3, self.slow: [5] * 3}}))
        self.parents = ["previous"]
        self.sources = {"previous": self.source, "base": self.source}
        self.listed = (0, self.file + "\0")
        self.reads = []
        self.enterContext(patch.object(quick.subprocess, "run", side_effect=self.jj))
        self.draw = self.enterContext(patch.object(quick.random, "random", return_value=0))

    def jj(self, argv, **kwargs):
        self.assertEqual(argv[0], "jj")
        code = 0
        if "log" in argv:
            output = "\n".join(self.parents)
        elif "diff" in argv:
            output = (self.file + "\0") * 2
        elif "list" in argv:
            code, output = self.listed
        else:
            self.assertIn("show", argv)
            parent = argv[argv.index("-r") + 1]
            self.reads.append(parent)
            output = self.sources[parent]
            if isinstance(output, BaseException):
                raise output
            if output is None:
                code, output = 1, "private output"
        return runner.subprocess.CompletedProcess(argv, code, output, "private diagnostic")

    def stopped(self, *args, parent, reason, count=2):
        for ending in (["--dry-run"], []):
            result = self.invoke(*args, *ending)
            self.assertEqual(result.code, 1, result.text)
            for part in ("Quick tests stopped before launch", self.file, parent, reason, f"{count} slow method", "--dry-run"):
                self.assertIn(part, result.text)
            for part in ("private", "ITL test evidence", "nothing to run", " -m unittest ", "cargo test --manifest", "replay.py run"):
                self.assertNotIn(part, result.text)
        return result

    def test_a_successful_diff_cannot_replace_the_parent_read(self):
        for args, parent in ((["--changed"], "previous"), (["--from", "base"], "base")):
            shown = self.preview(*args)
            self.assertIn("ITL_TESTS_LEFT_OUT=" + self.fast, shown)
            self.assertNotIn(self.slow, self.commands(shown))
            self.assertIn(self.file + "::" + self.slow + " · high", shown)
            self.assertEqual(self.reads[-1], parent)
            for failure, reason in ((None, "cannot read"), (OSError("private"), "cannot read"),
                                    (UnicodeDecodeError("utf8", b"\xff", 0, 1, "private"), "cannot decode"),
                                    ("class T(:  # private", "cannot parse")):
                with self.subTest(parent=parent, reason=reason):
                    self.sources[parent] = failure
                    self.stopped(*args, parent=parent, reason=reason)
        self.draw.assert_not_called()

    def test_each_match_survives_an_unavailable_parent_in_either_order(self):
        for self.parents in (["broken", "good"], ["good", "broken"]):
            for failure in (None, "class T(:"):
                self.sources.update(broken=failure, good=self.current)
                shown = self.preview("--changed")
                self.assertIn(self.fast + "\n" + self.slow, shown)
                self.sources["good"] = self.source  # only the comment matches
                self.stopped("--changed", parent="broken", reason="cannot parse" if failure else "cannot read", count=1)
            self.sources["broken"] = self.current.replace("pass  # comment", "return 3")
            self.assertIn(self.fast + "\n" + self.slow, self.preview("--changed"))
        self.parents = []
        self.stopped("--changed", parent="revision", reason="no comparison")
        self.parents = ["broken", "good"]
        self.sources.update(broken=None, good=self.source)
        self.path.write_text(json.dumps({self.file: {self.fast: [5] * 3, self.slow: [0.1]}}))
        self.assertIn("ITL_TESTS_LEFT_OUT=" + self.fast, self.preview("--changed"))

    def test_absence_needs_a_successful_listing_and_new_methods_stay_visible(self):
        self.sources["previous"] = None
        for self.listed in ((1, ""), (0, self.file + "\0"), (0, "private output")):  # noqa: B020  It sets an attribute.
            self.stopped("--changed", parent="previous", reason="cannot read")
        self.listed = (0, "")
        self.assertNotIn("ITL_TESTS_LEFT_OUT", self.preview("--changed"))
        self.sources["previous"] = self.source.replace("test_slow", "test_old")
        (self.root / self.file).write_text(self.current + "    def test_new(self): pass\n")
        shown = self.preview("--changed")
        self.assertIn("unittest test_first", shown)
        self.assertIn("ITL_TESTS_LEFT_OUT=" + self.fast, shown)
        self.assertNotIn(self.slow, self.commands(shown))
        self.assertNotIn("T.test_new", self.commands(shown))
        self.assertIn("test_first.py::T.test_new · missing · no usable samples · unknown · unregistered", shown)

    def test_the_current_file_and_unaffected_routes_do_not_need_parent_evidence(self):
        self.sources["previous"] = OSError("private")
        self.assertIn("nothing to run", self.preview(self.file))
        self.assertIn("unittest test_first", self.preview("--changed", "--slow"))
        self.assertIn("unittest test_first", self.preview("--whole"))
        (self.root / self.file).write_text("class T(:")
        self.assertIn("unittest test_first", self.preview("--changed"))
        (self.root / self.file).write_bytes(b"\xff")
        broken = self.invoke("--changed", "--dry-run")
        self.assertEqual(broken.code, 1)
        self.assertIn("current source", broken.text)
        (self.root / self.file).write_text(self.current)
        self.path.write_text(json.dumps({self.file: {self.fast: [0.1], self.slow: [3, 4], "T.test_gone": [5] * 3}}))
        self.assertIn("unittest test_first", self.preview("--changed"))
        self.rows[1]["tier"] = "timing"
        self.path.write_text(json.dumps({self.file: {self.fast: [0.1], self.slow: [5] * 3}}))
        self.assertIn("unittest test_first", self.preview("--changed"))
        self.assertEqual(self.reads, [])

    def test_a_match_allows_the_same_bounded_draw_even_after_a_failed_read(self):
        self.parents = ["unavailable", "previous"]
        self.sources.update(previous=self.current, unavailable=None)
        self.path.write_text(json.dumps({self.file: {self.fast: [0.6] * 3, self.slow: [0.7] * 3}}))
        self.path.with_name("python-cases-once-quick.json").write_text(json.dumps({self.file: [self.fast, self.slow]}))
        with patch.object(quick.random, "shuffle", side_effect=lambda items: None):
            shown = self.preview("--changed")
        self.assertEqual(self.draw.call_count, 2)
        self.assertIn("now measured again: " + self.file + "::" + self.fast, shown)
        self.assertIn("ITL_TESTS_LEFT_OUT=" + self.slow, shown)
        self.sources["previous"] = self.source
        self.stopped("--changed", parent="unavailable", reason="cannot read", count=1)
        self.assertEqual(self.draw.call_count, 2)

    def test_both_factory_answers_name_the_failed_comparison(self):
        self.sources["base"] = "class T(: # private source"
        stop = self.stopped("--from", "base", parent="base", reason="cannot parse")
        good = tests.Said(0, "", self.root / "log")
        with patch.object(tests, "tool", return_value=stop), \
                patch.object(changes, "tool", side_effect=lambda path, *args: stop if path == changes.RUNNER else good):
            for args in (["test", "run", "--from", "base"], ["change", "check", "--from", "base"]):
                shown = []
                self.assertEqual(cli.run(args, out=shown.append), 1)
                for part in (self.file, "base", "cannot parse"):
                    self.assertIn(part, shown[0].splitlines()[0])
                self.assertNotIn("private", shown[0])
                self.assertNotIn("change commit", shown[0])


if __name__ == "__main__":
    unittest.main()
