"""One controlled draw, simulated workers, the compact evidence writer and both Factory answers."""
import contextlib
import hashlib
import io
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
from build.checks import default_run, guard_evidence, quick_tests, run_evidence, test_costs  # noqa: E402
from factory import run as cli  # noqa: E402
from factory.commands import changes, tests  # noqa: E402
from jobs import evidence  # noqa: E402


class QuickDraw(unittest.TestCase):
    a, b, other = "test_alpha.py", "test_beta.py", "test_other.py"
    name = "Twin.test_once"
    field = "selectedForRemeasurement"

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.inventory = self.root / "inventory.json"
        self.enterContext(patch.dict(os.environ, HOME=str(self.root / "home"), XDG_CACHE_HOME=str(self.root / "cache"),
                                     ITL_TEST_RUNS=str(self.root / "runs"), ITL_UNDER_TEST="1", ITL_TEST_USES="0"))
        self.enterContext(patch.object(default_run, "tree_of", return_value=None))
        self.enterContext(patch.object(run_evidence, "tree_rss", return_value=0))
        self.enterContext(patch.object(test_costs.subprocess, "Popen", side_effect=AssertionError("unexpected launch")))
        self.enterContext(patch("factory.base.deprecation.local", return_value=dict(ok=True, findings=[], gaps=[])))
        self.enterContext(patch.multiple(test_costs, ROOT=self.root, python_results=self.work, linked_guards=lambda *_: None,
                                        changed_paths=lambda *_: ["helper.py"], changed_selection=lambda *_: (None, self.chosen)))
        self.random = self.enterContext(patch.object(quick_tests.random, "random"))
        self.shuffle = self.enterContext(patch.object(quick_tests.random, "shuffle", side_effect=lambda cases: None))
        self.chosen = {f: "helper" for f in (self.a, self.b)}
        for file in self.chosen:
            (self.root / file).write_text("class Twin:\n    def test_once(self): pass\n")
        self.times = {f: {self.name: [0.4] * 3} for f in self.chosen}
        path = quick_tests.timing_path()
        path.parent.mkdir(parents=True)
        path.with_name("python-cases-once-quick.json").write_text(json.dumps({f: [self.name] for f in self.chosen}))
        self.outcomes = {}
        self.workers = []

    def work(self, runs, journal, *args, **kwargs):
        self.workers.append([r[0] for r in runs])
        suites, failed, flaky = [], [], []
        for label, *_ in runs:
            state = self.outcomes.get(label, "clean-pass")
            if state == "unstarted":
                failed.append(label)
                continue
            skipped = state == "skipped"
            row = dict(target=label, executed=int(not skipped), skipped=int(skipped), failed=0, errors=0,
                       state="clean-pass" if skipped else state)
            if state in ("failed/incomplete", "verified-retry"):
                row["firstFailure"] = dict(names=["Case.test_problem"])
                if state == "failed/incomplete":
                    failed.append(label)
                    row["failed"] = 1
                else:
                    flaky.append(label)
            suites.append(row)
        return failed, flaky, suites

    def invoke(self, rolls, *, preview=False, changed=("helper.py",), files=(), rows=None, quick_only=False,
               no_slow_exceptions=False, parents=("base",), python_jobs=1):
        self.random.reset_mock()
        self.shuffle.reset_mock()
        self.random.side_effect = rolls
        if rows is None:
            rows = [dict(file=f, name=name, tier="unit") for f, times in self.times.items() for name in times]
        self.inventory.write_text(json.dumps(dict(python=rows, rust=[])))
        quick_tests.timing_path().write_text(json.dumps(self.times))
        own = self.root / "own"
        own.mkdir(exist_ok=True)
        os.environ["ITL_TEST_GUARD_ROOT"] = str(own)
        # A Rust filter keeps the replay worker out of the changed run.
        request = dict(files=files) if files else dict(only="python", tests=["fixture"], changed=changed, parents=parents)
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(out):
            code = test_costs.run_tier("default", self.inventory, self.root, dry_run=preview, workload="fixture",
                                       quick_only=quick_only, no_slow_exceptions=no_slow_exceptions,
                                       python_jobs=python_jobs, **request)
        self.assertEqual(self.random.call_count, len(rolls))
        self.shuffle.assert_called_once()
        return tests.Said(code, out.getvalue(), self.root / "log")

    def answers(self, result, expected, *, files=()):
        good = tests.Said(0, "", self.root / "log")
        with (patch.object(tests, "tool", return_value=result) as run,
              patch.object(changes, "tool", side_effect=lambda path, *args: result if path == changes.RUNNER else good) as check,
              patch.object(tests, "handoff", return_value=([], {"expectedGuards": 1}))):
            direct, combined = tests.run_tests(*files), changes.check()
            run.assert_called_once_with(tests.RUNNER, "run", *(files or ("--changed",)), slow=True)
            self.assertEqual(sum(c.args[0] == changes.RUNNER for c in check.call_args_list), 1)
        for answer in (direct, combined):
            self.assertEqual(answer.code, int(bool(result.code)))
            data = json.loads(cli.render(answer, as_json=True))
            report = data if answer is direct else data["tests"]
            self.assertEqual(report["exit"], result.code)
            short, full = cli.render(answer), cli.render(answer, full=True)
            if expected is None:
                self.assertNotIn(self.field, report)
                self.assertNotIn("Selected for remeasurement", full)
            else:
                self.assertEqual(report[self.field], expected)
                for text in (short, full):
                    self.assertIn("Selected for remeasurement  " + (", ".join(expected) or "none"), text)
            if answer is combined:
                self.assertIn("Guard comparison missing", short.splitlines()[0])
            yield short

    def test_the_invocation_draw_survives_a_different_preview_and_a_skip(self):
        preview = self.invoke([0, 1], preview=True)
        self.assertIn(self.a + "::" + self.name, preview.text)
        self.assertNotIn(self.b + "::" + self.name, preview.text)
        self.assertNotIn(run_evidence.PREFIX, preview.text)
        self.assertEqual(self.workers, [])
        self.outcomes[self.b] = "skipped"
        result = self.invoke([1, 0])
        self.assertEqual(self.workers, [[self.b]])
        for output in (preview, result):
            self.assertIn("1 tests that take over", output.text)
        self.assertEqual(result.code, 0)
        for short in self.answers(result, [self.b + "::" + self.name]):
            self.assertNotIn(self.a, short)
            self.assertIn("by default-tier registration", short)
            self.assertIn("runtime membership unverified", short)
        counts = evidence.runner_attempts(result.text)
        self.assertEqual((counts["executed"], counts["skipped"], counts["unreadable"]), (0, 1, []))

    def test_an_empty_preview_can_be_followed_by_a_draw_from_a_filtered_file(self):
        self.times[self.b][self.name] = [1.01]*3
        with patch.object(quick_tests, "quick_once", wraps=quick_tests.quick_once) as once:
            preview = self.invoke([1, 1], preview=True)
        once.assert_called_once()
        self.assertIn("0 above 0.2 s", preview.text)
        self.assertIn("1 filtered registration", preview.text)
        self.assertIn("nothing to run", preview.text)
        self.assertNotIn("  Preview 1/", preview.text)
        self.assertFalse(run_evidence.home().exists())
        result = self.invoke([0, 0])
        self.assertEqual(tests.account(result.text)[self.field], [self.a + "::" + self.name])
        self.assertNotIn("Quick Python preview", result.text)
        self.assertEqual(self.workers, [[self.a]])

    def test_redraw_count_uses_a_fresh_budget_without_drawing_again(self):
        self.times[self.b][self.name] = [0.8]*3
        preview = self.invoke([0, 0], preview=True)
        self.assertIn("1 filtered registration", preview.text)
        self.assertIn(self.a+"::"+self.name, preview.text)
        self.assertNotIn(self.b+"::"+self.name, preview.text)
        self.assertIn("Named files have no draw", self.invoke([], preview=True, files=[self.b]).text)
        self.assertEqual(self.workers, [])

    def test_selection_survives_an_unstarted_target_but_proves_no_pass(self):
        self.outcomes[self.b] = "unstarted"
        result = self.invoke([1, 0])
        report = tests.account(result.text)
        self.assertEqual((result.code, report["outcome"], report["clean"]["executed"]), (1, "failed/incomplete", 0))
        self.assertEqual(evidence.runner_attempts(result.text)["executed"], 0)
        for short in self.answers(result, [self.b + "::" + self.name]):
            self.assertIn("0 of 1 passed", short)
        cut = result.text.partition("default tier: ")[0]
        for short in self.answers(tests.Said(1, cut, result.log), [self.b + "::" + self.name]):
            self.assertIn("did not run to their end", short.splitlines()[0])
            self.assertNotIn(run_evidence.PREFIX, short)

    def test_the_same_method_in_two_files_stays_distinct_beside_a_failure_or_retry(self):
        self.chosen[self.other] = "helper"
        self.times[self.other] = {"Case.test_problem": [0.01]}
        for state, verdict, code, warning in (("failed/incomplete", "failed/incomplete", 1, "failed: "),
                                               ("verified-retry", "verified-retry", 0, "failed once, passed again: ")):
            self.outcomes[self.other] = state
            result = self.invoke([0, 0])
            self.assertEqual(self.workers[-1], sorted(self.chosen))
            self.assertEqual((tests.account(result.text)["outcome"], result.code), (verdict, code))
            for short in self.answers(result, [f + "::" + self.name for f in (self.a, self.b)]):
                self.assertLess(short.index(warning + self.other), short.index("Selected for remeasurement"))
                self.assertIn("Case.test_problem", short)
            old = tests.account(result.text)
            old.pop(self.field)
            legacy = "\n".join(run_evidence.PREFIX + json.dumps(old) if line.startswith(run_evidence.PREFIX) else line
                               for line in result.text.splitlines())
            self.assertEqual(evidence.runner_attempts(legacy), evidence.runner_attempts(result.text))

    def test_inclusion_by_edit_an_empty_selection_and_named_files_draw_nothing(self):
        with patch.object(quick_tests, "rewritten", return_value={self.name}):
            edited = self.invoke([1], changed=[self.a])
        self.assertEqual(self.workers, [[self.a]])
        for result, files in ((edited, ()), (self.invoke([1, 1]), ()), (self.invoke([], files=[self.b]), (self.b,))):
            self.assertEqual(result.code, 0)
            self.assertEqual(tests.account(result.text)[self.field], [])
            list(self.answers(result, [], files=files))
        self.assertEqual(self.workers, [[self.a]])

    def test_the_private_selection_is_saved_before_launch_and_never_replaces_attempts(self):
        initial = []
        def stop(runs, journal, *args, **kwargs):
            journal.stopped.set()
            journal.sampler.join()
            initial.append(json.loads((journal.folder / "run.json").read_bytes()))
            raise InterruptedError
        self.invoke([0, 1], preview=True)
        self.assertFalse(run_evidence.home().exists())
        with patch.object(test_costs, "python_results", stop), self.assertRaises(InterruptedError):
            self.invoke([1, 0])
        doc, = initial
        self.assertEqual((doc["result"], doc.get("attempts")), ("incomplete", None))
        q = doc["quickSelection"]
        self.assertEqual((q["run"], q["tree"], q["scope"]), (doc["id"], doc["tree"], "changed-quick"))
        self.assertEqual(q["drawCount"], 1)
        self.assertEqual([q["files"][key][0][0] for _, key, _ in
                          quick_tests.roster(json.loads(self.inventory.read_bytes())["python"], self.chosen)],
                         ["filtered", "drawn"])

    def test_both_answers_keep_the_original_draw_but_the_receipt_also_keeps_the_basis(self):
        fixed = quick_tests.EVERYWHERE[0]
        self.chosen[fixed] = "always"
        self.times[fixed] = {self.name:[0.61, 0.32, 0.9]}
        self.outcomes[self.b] = "skipped"
        with patch.object(quick_tests, "rewritten", return_value={self.name}) as edit:
            result = self.invoke([0], changed=[self.a])
        edit.assert_called_once()
        self.assertEqual(self.workers, [sorted(self.chosen)])
        list(self.answers(result, [self.b + "::" + self.name]))
        answer = tests.account(result.text)
        self.assertNotIn("quickSelection", answer)
        doc = json.loads((run_evidence.home()/answer["run"]/"run.json").read_bytes())
        rows = json.loads(self.inventory.read_bytes())["python"]
        by_file = {file:doc["quickSelection"]["files"][key] for file, key, _ in quick_tests.roster(rows,self.chosen)}
        self.assertEqual(by_file, {self.a:[["edited",3,0.4]], self.b:[["drawn",3,0.4]],
                                   fixed:[["unconditional",3,0.32]]})

    def test_even_a_completely_filtered_run_has_its_own_empty_draw(self):
        result = self.invoke([1, 1])
        answer = tests.account(result.text)
        doc = json.loads((run_evidence.home()/answer["run"]/"run.json").read_bytes())
        self.assertEqual((self.workers, doc["selected"], doc["attempts"]), ([], [], []))
        self.assertEqual(doc["quickSelection"]["drawCount"], 0)
        self.assertEqual(list(doc["quickSelection"]["files"].values()), [[["filtered",3,0.4]]]*2)

    def test_preview_and_handoff_identify_the_inputs_of_each_quick_request(self):
        bases = ["a"*40, "b"*40]
        path = quick_tests.timing_path()
        optional = path.with_name("python-cases-once-quick.json")
        def preview(rolls, **kwargs):
            result = self.invoke(rolls, preview=True, **kwargs)
            line, = [s for s in result.text.splitlines() if s.startswith("  Quick request · ")]
            return json.loads(line.split(" · ")[1])

        def recorded(rolls, **kwargs):
            answer = self.invoke(rolls, **kwargs)
            run = tests.account(answer.text)["run"]
            with (patch.object(guard_evidence, "revision", return_value=(bases[0], bases[0])),
                  patch.object(quick_tests, "times", side_effect=AssertionError("reread"))):
                row, = tests.test_handoff(run, rev=bases[0]).data["runs"]
            return row["invocation"]["quickRequest"]

        request = dict(quick_only=True, parents=bases)
        first = preview([1, 1], **request)
        self.assertRegex(first["scopeSha256"], "^[a-f0-9]{64}$")
        self.assertEqual(first, dict(policy="quick-only", bases=bases, only="python", rustTestFilter=True,
                                     scopeSha256=first["scopeSha256"],
                                     timingSha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                     drawSource=hashlib.sha256(optional.read_bytes()).hexdigest()))
        self.assertEqual(first, recorded([1, 1], **request))
        self.assertNotEqual(first["scopeSha256"], recorded([1, 1], changed=["other.py"], **request)["scopeSha256"])
        self.times[self.a][self.name][0] = 0.45  # No change in minimum, omissions or worker count.
        later = recorded([1, 1], **request)
        self.assertNotEqual(first["timingSha256"], later["timingSha256"])
        self.assertEqual(first["scopeSha256"], later["scopeSha256"])
        optional.unlink()
        strict = recorded([], no_slow_exceptions=True, **request)
        self.assertEqual(strict, dict(later, policy="no-slow-exceptions", drawSource="absent"))
        ordinary = recorded([], parents=["private/path"])
        self.assertEqual(ordinary, dict(later, policy="ordinary", bases=None, drawSource="absent"))
        named = preview([], files=[self.a], quick_only=True)
        self.assertEqual(named, dict(later, only=None, rustTestFilter=False, bases=[], drawSource="unused",
                                     scopeSha256=named["scopeSha256"]))
        self.assertEqual(named, recorded([], files=[self.a], quick_only=True))
        other = recorded([], files=[self.b], quick_only=True)
        self.assertNotEqual(named["scopeSha256"], other["scopeSha256"])
        self.assertEqual(named, dict(other, scopeSha256=named["scopeSha256"]))
        self.assertEqual(self.workers, [])

    def test_scope_compares_pre_filter_targets_rosters_and_rust_binaries_without_a_second_draw(self):
        def digest(**updates):
            reached = [(self.a, [], {}, self.root), (self.b, [], {}, self.root)]
            fields = dict(files=[self.b, self.a], changed=None, tests=[], reached=reached, rosters=["a", "b"])
            return quick_tests.scope_digest(**{**fields, **updates})

        self.assertEqual(digest(), digest(files=[self.a, self.b, self.a], rosters=["b", "a"]))
        self.assertNotEqual(digest(), digest(rosters=["a", "c"]))
        self.assertNotEqual(digest(), digest(reached=[(self.a, [], {}, self.root), (self.other, [], {}, self.root)]))
        self.assertNotEqual(digest(tests=["oak"]), digest(tests=["pine"]))

        def rust(binary, jobs):
            argv = ["cargo", "test", "--test", binary, "--", "--test-threads", str(jobs)]
            return digest(files=[], changed=["guide.md"], reached=[("cargo test", argv, {}, self.root)])

        self.assertEqual(rust("oak", 1), rust("oak", 2))
        self.assertNotEqual(rust("oak", 1), rust("pine", 1))
        preview = self.invoke([1, 0], preview=True)
        line, = [s for s in preview.text.splitlines() if s.startswith("  Quick request · ")]
        self.assertNotIn(self.a, line)
        self.assertNotIn(self.b, line)
        result = self.invoke([0, 1])
        run = tests.account(result.text)["run"]
        doc = json.loads((run_evidence.home()/run/"run.json").read_bytes())
        self.assertEqual(json.loads(line.split(" · ")[1]), doc["quickSelection"]["request"])
        self.assertEqual(doc["selected"], [self.a])
        self.assertEqual(self.workers, [[self.a]])

    def test_the_worker_limit_is_separate_from_scope_draw_and_actual_worker_count(self):
        self.times[self.a][self.name] = [0.01]
        requests = []
        for limit in (1, 4):
            preview = self.invoke([], preview=True, files=[self.a], python_jobs=limit, quick_only=True)
            self.assertIn(f"Python worker limit · {limit}", preview.text)
            actual = self.invoke([], files=[self.a], python_jobs=limit, quick_only=True)
            run = tests.account(actual.text)["run"]
            doc = json.loads((run_evidence.home()/run/"run.json").read_bytes())
            self.assertEqual(doc["workers"]["python"], limit)
            requests.append(doc["quickSelection"]["request"])
            with patch.object(guard_evidence, "revision", return_value=("c"*40, "c"*40)):
                handoff = tests.test_handoff(run, rev="c"*40)
            self.assertEqual(handoff.data["runs"][0]["invocation"]["pythonJobs"], limit)
            self.assertIn(f"Python worker limit {limit}", cli.render(handoff))
        self.assertEqual(requests[0], requests[1])
        self.assertEqual(self.workers, [[self.a], [self.a]])

    def test_edits_are_per_method_and_discovery_does_not_assert_membership(self):
        names = ("Twin.test_first", "Twin.test_second")
        rows = [dict(file=self.a, name=name, tier="unit") for name in (*names, "", "Twin.test_new")]
        runs = [(self.a, [], {}, self.root)]
        known = {self.a: {name: [0.4]*3 for name in (*names, "Twin.test_stale")}}
        for result, reasons in (({names[1]}, ["filtered", "edited"]), (SyntaxError(), ["unknown", "unknown"])):
            record = {}
            with patch.object(quick_tests, "rewritten", side_effect=[result]):
                kept, _, _ = quick_tests.only(runs, dict(python=rows), [self.a], ["base"], self.root,
                                               known, {}, record=(3, record))
            self.assertEqual(len(kept), 1)
            _, key, expected = next(quick_tests.roster(rows[:2], {self.a}))
            self.assertEqual(expected, list(names))
            self.assertEqual([value[0] for value in record["files"][key]], reasons)

        # An edited file starts even when the selector filters every registered method.
        with patch.object(quick_tests, "rewritten", return_value=set()):
            kept, _, _ = quick_tests.only(runs, dict(python=rows[:2]), [self.a], ["base"], self.root,
                                           known, {}, record=(2, record))
        self.assertEqual(len(kept), 1)
        self.assertEqual([value[0] for value in record["files"][key]], ["filtered"]*2)

        # The first file is dropped whole. Its old names still protect a future discovery.
        # The same method in the second file was drawn and cannot count as an omission.
        row = dict(file=self.a, name=self.name, tier="unit")
        rows = [row, dict(row, file=self.b), dict(row, name="Twin.test_inherited"),
                dict(row, name="Twin.test_other", tier="timing"), dict(row, name="Twin.test_pending", tier="proof", retier="pending"),
                dict(row, name="Twin.test_duplicate"), dict(row, name="Twin.test_duplicate")]
        self.times[self.a].update(dict.fromkeys(["Twin.test_deleted", "Twin.test_old_name", "Twin.test_inherited",
                                                "Twin.test_other", "Twin.test_pending", "Twin.test_duplicate"], [0.7]*3))
        expected = ("7 timing names above 0.2 s · 3 default-tier registrations · 1 other tier · 1 ambiguous"
                    " · 0 discovered only · 2 unmatched (possibly stale)")
        for preview in (True, False):
            answer = self.invoke([1, 0], preview=preview, rows=rows)
            self.assertEqual(answer.code, 0)
            self.assertIn(expected, answer.text)
            self.assertIn("unmatched · 'test_alpha.py' · 'Twin.test_deleted', 'Twin.test_old_name'", answer.text)
            self.assertIn("ambiguous · 'test_alpha.py' · 'Twin.test_duplicate'", answer.text)
        self.assertEqual(self.workers, [[self.b]])
        for short in self.answers(answer, [self.b + "::" + self.name]):
            self.assertIn(expected, short)

        # A named file adds a discovery row for an unregistered definition. The filter stays intact.
        shown = self.invoke([], files=[self.a], rows=rows[1:], preview=True)
        self.assertIn("1 discovered only · 2 unmatched", shown.text)
        self.assertIn("discovered only · 'test_alpha.py' · 'Twin.test_once'", shown.text)

    def test_the_handoff_keeps_the_exact_filter_and_separates_guard_links_from_selectors(self):
        # Three guards, one linked twice. A fourth default-tier registration alone can return in the draw.
        names = [self.name, "Twin.test_b", "Twin.test_c", "Twin.test_other", "Twin.test_duplicate",
                 "Twin.test_old", "Twin.test_removed", "Child.test_inherited"]
        self.times[self.a] = dict.fromkeys(names, [0.7]*3)
        rows = [dict(file=self.a, name=n, tier="timing" if i == 3 else "unit") for i, n in enumerate(names[:5])]
        rows.extend([rows[-1], dict(file=self.b, name=self.name, tier="unit")])
        links = [dict(escape="esc-"+str(i)*32, selector=self.a+"::"+name, status="time filter")
                 for i, name in enumerate([names[0], *names[:3]])]
        rev = "c"*40
        with (patch.object(test_costs, "linked_guards", return_value=lambda *args: links),
              patch.object(guard_evidence, "revision", return_value=(rev, rev))):
            for rolls, drawn in (([1, 0], True), ([1, 1], False)):
                preview = self.invoke(rolls, rows=rows, preview=True)
                answer = self.invoke(rolls, rows=rows)
                count = 3 if drawn else 4
                expected = f"{count+5} timing names above 0.2 s · {count} default-tier registrations"
                draw = [self.b+"::"+self.name] if drawn else []
                for text in (preview.text, answer.text, *self.answers(answer, draw)):
                    self.assertIn(expected, text)
                    self.assertIn("3 distinct selectors · 4 links", text)
                compact = tests.account(answer.text)
                report = tests.test_handoff(compact["run"], rev=rev)
                run, = report.data["runs"]
                groups = run["quickOmissions"]
                self.assertEqual([len(items) for items in groups.values()], [count, 1, 1, 0, 0, 3])
                self.assertEqual({k:len(v) for k,v in groups.items()}, compact["quickOmissions"])
                self.assertEqual(groups["duplicate"], [self.a+"::"+names[4]])
                self.assertIn(self.a+"::Child.test_inherited", groups["unmatched"])
                self.assertEqual(run["selectedForRemeasurement"], draw)
                self.assertIn("3 distinct selectors, 4 links", cli.render(report))
                self.assertIn(self.a+"::Child.test_inherited", cli.render(report, full=True))
        self.assertEqual(self.workers, [[self.b]])

    def test_missing_and_legacy_reports_cannot_turn_console_text_into_a_draw(self):
        noise = "  usually left out, now measured again: test_decoy.py::False.test_case\n"
        noise += "  Quick filter · test_decoy\n  Filtered Python guards · test_decoy\n"
        report = dict(schema="test-evidence/v2", run="old", suites=[])
        for value in ({}, {self.field: None}, {self.field: ["not a selector"]}):
            result = tests.Said(0, noise + run_evidence.PREFIX + json.dumps({**report, **value}) + "\ndefault tier: 1 passed", self.root / "log")
            for short in self.answers(result, None):
                self.assertNotIn("test_decoy", short)
        for ending in ("stopped early", run_evidence.PREFIX + '{"suites":'):
            for short in self.answers(tests.Said(1, noise + ending, self.root / "log"), None):
                self.assertNotIn("test_decoy", short)
                self.assertNotIn(run_evidence.PREFIX, short)
        nested = "ITL test run " + "a" * 32 + "\n" + run_evidence.PREFIX + json.dumps({**report, self.field: []})
        list(self.answers(tests.Said(1, nested, self.root / "log"), None))
        result = self.invoke([0, 1])
        for short in self.answers(tests.Said(result.code, noise + result.text, result.log), [self.a + "::" + self.name]):
            self.assertNotIn("test_decoy", short)

    def test_crowded_incomplete_results_keep_the_warnings_and_the_only_draw(self):
        suites = [dict(target=f"test_{i}.py", state="verified-retry") for i in range(cli.LINES)]
        suites.append(dict(target="test_bad.py", state="failed/incomplete"))
        report = dict(run="fixture", suites=suites, selectedForRemeasurement=[self.b + "::" + self.name])
        text = run_evidence.PREFIX + json.dumps(report) + "\ndefault tier: 15 passed; incomplete: changed tree"
        for short in self.answers(tests.Said(1, text, self.root / "log"), report[self.field]):
            for warning in ("incomplete: changed tree", "failed: test_bad.py", "failed once, passed again"):
                self.assertLess(short.index(warning), short.index("Selected for remeasurement"))
            self.assertIn("more lines", short)
            self.assertNotIn("passed: " + self.b, short)


if __name__ == "__main__":
    unittest.main()
