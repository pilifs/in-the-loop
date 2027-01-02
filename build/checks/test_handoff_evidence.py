"""Compare the private handoff with the readers on the same disposable receipts."""
import json
from pathlib import Path
import shlex
import sys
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
    test_guard_evidence as fixture,
)
from factory import run as cli  # noqa: E402
from factory.commands import changes, tests  # noqa: E402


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

    # guards: esc-11123b5c6f0949819372de81bc69b5ad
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

    def test_omissions_stay_with_one_selection_and_never_establish_a_pass(self):
        g = self.g
        self.second()
        groups = {kind: [] for kind in quick_tests.OMISSION_GROUPS}
        groups["unmatched"] = [[g.path, "Parent.test_old"]]
        path = g.folder/"quick-filter.json"
        g.write(path, groups)
        counts = {k:len(v) for k,v in groups.items()}
        q = g.doc["quickSelection"] = dict(version=1, scope=g.doc["scope"], tree=g.tree, run=g.run, files={},
                                          limit=0.2, tries=3, drawCount=0, draw=[], omissionCounts=counts,
                                          filterDigest=run_evidence.filter_digest(groups))
        current, old = self.read(self.other).data["runs"]
        self.assertEqual(current["quickOmissions"]["unmatched"], [g.path+"::Parent.test_old"])
        self.assertIsNone(old["quickOmissions"])
        self.assertIsNone(old["selectedForRemeasurement"])
        for change in (dict(run=self.other), dict(omissionCounts={}), dict(filterDigest="a"*64),
                       dict(omissionCounts={**counts, "unmatched":2})):
            g.doc["quickSelection"] = {**q, **change}
            self.assertIsNone(self.read().data["runs"][0]["quickOmissions"])
        for bad in ({**groups, "unmatched":[["/outside/private", "Parent.test_old"]]},
                    {**groups, "duplicate":groups["unmatched"]}):
            g.write(path, bad)
            g.doc["quickSelection"] = dict(q, filterDigest=run_evidence.filter_digest(bad),
                                           omissionCounts={k:len(v) for k,v in bad.items()})
            result = self.read()
            self.assertIsNone(result.data["runs"][0]["quickOmissions"])
            self.assertNotIn("/outside/private", cli.render(result, as_json=True))
        path.unlink()
        self.assertIsNone(self.read().data["runs"][0]["quickOmissions"])

    def test_both_readers_distinguish_quick_policies_without_inferring_a_guard_from_a_pass(self):
        g = self.g
        q = g.doc["quickSelection"] = dict(version=1, scope=g.doc["scope"], tree=g.tree, run=g.run,
                                          files={}, limit=0.2, tries=3, drawCount=0)
        request = dict(policy="quick-only", bases=[], only=None, rustTestFilter=False,
                       timingSha256="a"*64, drawSource="unused")
        def check(expected, label):
            report = self.read(selectors=[g.selector])
            direct = tests.named(g.selector, run=g.run, rev=g.rev)
            row, = report.data["runs"]
            self.assertEqual(direct.data["invocation"], row["invocation"])
            self.assertEqual(row["invocation"]["quickRequest"], expected)
            for reply in (direct, report):
                self.assertIn(label, cli.render(reply))
                self.assertIn("first pass", cli.render(reply))
                self.assertNotIn("/private", cli.render(reply, as_json=True))
        check(None, "quick policy unknown")
        for mode, label in (("ordinary", "ordinary quick run"), ("quick-only", "--quick-only"),
                            ("no-slow-exceptions", "--quick-only --no-slow-exceptions")):
            q["request"] = dict(request, policy=mode)
            check(q["request"], label)
            q["request"] = dict(request, policy=mode, scopeSha256="b"*64)
            check(q["request"], label)
        for bad in (dict(policy="/private"), dict(bases=["a"*40]), dict(only="rust"), dict(rustTestFilter=1),
                    dict(scopeSha256="/private"), dict(scopeSha256=None), dict(scopeSha256="b"*63),
                    dict(timingSha256="/private"), dict(drawSource="absent"), dict(extra="/private")):
            q["request"] = dict(request, **bad)
            check(None, "quick policy unknown")
        q.update(request=request, drawCount=1)
        check(None, "quick policy unknown")
        q.update(drawCount=0, run=self.other)
        check(None, "quick policy unknown")

    def test_only_the_receipt_can_identify_the_python_worker_limit(self):
        g = self.g
        for workers in ({"python": 4}, {}, None, "private", {"python": True}, {"python": -1}, {"python": "private"}):
            g.doc["workers"] = workers
            report = self.read(selectors=[g.selector])
            direct = tests.named(g.selector, run=g.run, rev=g.rev)
            info = report.data["runs"][0]["invocation"]
            self.assertEqual(direct.data["invocation"], info)
            self.assertEqual(info["pythonJobs"], 4 if workers == {"python": 4} else None)
            for answer in (direct, report):
                self.assertEqual("Python worker limit 4" in cli.render(answer), info["pythonJobs"] == 4)
                self.assertIn("first pass", cli.render(answer))
                self.assertNotIn("private", cli.render(answer, as_json=True))

    def test_receipt_counts_survive_a_lost_filter_without_naming_unverified_methods(self):
        g = self.g
        self.second()
        pairs = {kind: [] for kind in quick_tests.OMISSION_GROUPS}
        pairs["default tier"] = [[g.path, "Other.test_slow"]]
        pairs["unmatched"] = [[g.path, "Other.test_old"]]
        counts = {key: len(rows) for key, rows in pairs.items()}
        q = g.doc["quickSelection"] = dict(version=1, scope=g.doc["scope"], tree=g.tree, run=g.run, files={},
                                          limit=0.2, tries=3, drawCount=0, draw=[], omissionCounts=counts,
                                          filterDigest=run_evidence.filter_digest(pairs))
        path = g.folder/"quick-filter.json"

        def gap(expected, recorded):
            answer = self.read(self.other, selectors=[g.selector])
            row, legacy = answer.data["runs"]
            self.assertEqual(row["recordedOmissionCounts"], recorded)
            self.assertEqual(row["filterGap"], expected)
            self.assertIsNone(row["quickOmissions"])
            self.assertIsNone(legacy["recordedOmissionCounts"])
            self.assertEqual(row["tests"][0]["evidence"], "first pass")
            self.assertEqual(row["selectedForRemeasurement"], [])
            self.assertIn(expected, cli.render(answer))
            self.assertEqual("recorded counts only" in cli.render(answer), recorded is not None)
            for text in (cli.render(answer, full=True), cli.render(answer, as_json=True)):
                self.assertNotIn("Other.test", text)
                self.assertNotIn("Private", text)

        gap("quick-filter.json missing or unreadable", counts)
        g.write(path, {**pairs, "unmatched": [[g.path, "Other.test_different"]]})
        gap("quick-filter.json digest mismatch", counts)
        g.write(path, pairs)
        q["omissionCounts"] = {**counts, "default tier": 0, "unmatched": 2}
        gap("filter groups disagree with recorded counts", q["omissionCounts"])
        for bad in [True, -1, "Private"]:
            q["omissionCounts"] = {**counts, "unmatched": bad}
            gap("invalid omission counts", None)
        q["omissionCounts"] = counts
        restored, = self.read().data["runs"]
        self.assertIsNone(restored["filterGap"])
        self.assertEqual(restored["recordedOmissionCounts"], counts)
        self.assertEqual(restored["quickOmissions"]["unmatched"], [g.path+"::Other.test_old"])

    def test_a_matching_digest_cannot_reconcile_a_filter_with_different_choices_or_attempts(self):
        g = self.g
        g.shared_guards()
        inventory = json.loads((g.root / "lib/tests/costs.json").read_bytes())
        _, roster, names = next(quick_tests.roster(inventory["python"], {g.path}))
        slow = "Example.test_first"
        choices = [["filtered", 3, .4] if name == slow else ["timing", 3, .1] for name in names]
        q = g.doc["quickSelection"] = dict(version=1, scope=g.doc["scope"], tree=g.tree, run=g.run,
                                          files={roster: choices}, limit=.2, tries=3, drawCount=0, draw=[])

        def check(gap, method=slow, kind="default tier", file=g.path):
            groups = {k: [] for k in quick_tests.OMISSION_GROUPS}
            if method:
                groups[kind] = [[file, method]]
                g.write(g.folder / "quick-filter.json", groups)
                q["filterDigest"] = run_evidence.filter_digest(groups)
            else:
                q.pop("filterDigest", None)
            q["omissionCounts"] = {k: len(v) for k, v in groups.items()}
            for selectors in ((), (g.selector,)):
                reply = self.read(selectors=selectors)
                row, = reply.data["runs"]
                self.assertEqual(row["filterGap"], gap)
                self.assertEqual(row["recordedOmissionCounts"], q["omissionCounts"])
                self.assertEqual(row["selectedForRemeasurement"], [])
                if gap:
                    self.assertIsNone(row["quickOmissions"])
                    self.assertIn(gap, cli.render(reply))
                    self.assertNotIn(" filtered · ", cli.render(reply, full=True))
                else:
                    self.assertEqual(row["quickOmissions"][kind], [file + "::" + method])
                if selectors:
                    self.assertEqual(row["tests"][0]["evidence"], "first pass")

        check(None)
        check("filter conflicts with observed attempt", g.name)
        check("filter conflicts with method choices", "Example.test_second")
        check("filter conflicts with method choices", None)
        check("filter conflicts with recorded tiers or membership", kind="other tier")
        # Today's changed registration cannot identify the anonymous slots.
        # Actual observations still count and a namesake in another file stays independent.
        inventory["python"][-1]["tier"] = "timing"
        g.write("lib/tests/costs.json", inventory)
        check(None, "Example.test_second", "unmatched")
        check(None, g.name, "unmatched", "another.py")
        check("filter conflicts with observed attempt", g.name, "unmatched")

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
            report = self.read(ids=[g.key])
            row, = report.data["runs"]
            checked = tests.compare(g.key, run=g.run, rev=g.rev).data["records"][0]
        self.assertEqual(row["recordedGuards"][0]["status"], "matched")
        self.assertEqual([s["execution"] for s in row["records"][0]["guards"]], [s["execution"] for s in checked["guards"]])
        self.assertEqual(row["records"][0]["guards"][0]["execution"], "unavailable")
        text = cli.render(report, full=True)
        self.assertIn("register needs · fix", text)
        self.assertLess(text.index(g.selector+" · unavailable"), text.index("recorded guard #0"))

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
        with patch.object(guard_evidence.guard_links, "_registered", side_effect=ValueError(sentinel)):
            refused = self.read(selectors=[g.selector])
        self.assertIn("named evidence unavailable", cli.render(refused))
        self.assertNotIn(sentinel, cli.render(refused, as_json=True))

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

    # guards: esc-9eba725e36714482a2ac8c53eddd9db3
    def test_a_missing_register_keeps_the_other_evidence_and_withholds_credit(self):
        g = self.g
        clean = self.read(selectors=[g.selector]).data["runs"][0]
        self.assertEqual(clean["tests"][0]["evidence"], "first pass")
        register = g.root / "lib/tests/costs.json"
        register.unlink()
        for damage in ("missing", "unreadable"):
            if damage == "unreadable":
                register.write_text("bad register")
            with self.subTest(damage=damage):
                reply = self.read(selectors=[g.selector])
                run, = json.loads(cli.render(reply, as_json=True))["runs"]
                self.assertEqual(run["python"], clean["python"])
                self.assertEqual(run["replays"], clean["replays"])
                claim, = run["tests"]
                self.assertEqual((claim["selector"], claim["tier"], claim["evidence"]), (g.selector, None, "unknown"))
                self.assertEqual(claim["attempts"], [])
                named = tests.named(g.selector, run=g.run, rev=g.rev)
                self.assertNotEqual(named.code, 0)
                self.assertEqual(named.data["invocation"], run["invocation"])
                self.assertEqual(named.data["tests"][0]["problem"], claim["problem"])
                self.assertIn("registration can't be read", cli.render(reply))
                self.assertNotIn(str(g.root), cli.render(reply, as_json=True))
        with patch.object(tests.load("named_tests"), "read", side_effect=ValueError("private detail")):
            unavailable = self.read(selectors=[g.selector])
            self.assertIn("unknown tier · unknown", cli.render(unavailable))
            self.assertIn("lookup unavailable", cli.render(unavailable))
            self.assertNotIn("private detail", cli.render(unavailable, as_json=True))

    def test_named_claims_stay_in_view_across_large_filters_and_unrelated_skips(self):
        g = self.g
        groups = {kind: [] for kind in quick_tests.OMISSION_GROUPS}
        groups["unmatched"] = [[g.path, f"Old.test_{i}"] for i in range(200)]
        g.write(g.folder / "quick-filter.json", groups)
        g.doc["quickSelection"] = dict(version=1, scope=g.doc["scope"], tree=g.tree, run=g.run, files={},
                                       limit=0.2, tries=3, drawCount=0, draw=[], filterDigest=run_evidence.filter_digest(groups),
                                       omissionCounts={k:len(v) for k,v in groups.items()})
        for count in (0, 25):
            cases = [dict(name=g.exact, status="passed")]
            cases.extend(dict(name=f"mod.T.test_{i}", status="skipped") for i in range(count))
            g.attempt(cases=cases, planned=[c["name"] for c in cases], skipped=count)
            reply = self.read(selectors=[g.selector], ids=[g.key])
            short = cli.render(reply)
            self.assertIn(g.selector + " · unit · first pass", short)
            self.assertIn("checked " + g.key, short)
            self.assertIn("200 unmatched", short)
            self.assertIn("--full", short)
            self.assertNotIn("Old.test_", short)
            full = cli.render(reply, full=True)
            self.assertEqual(full.count("Old.test_"), 200)
            self.assertEqual(full.count("mod.T.test_"), count)
            row, = json.loads(cli.render(reply, as_json=True))["runs"]
            self.assertEqual(len(row["quickOmissions"]["unmatched"]), 200)

    def test_run_id_survives_both_successful_wrappers_without_related_records(self):
        g = self.g
        summary = json.dumps(dict(run=g.run, selectedForRemeasurement=[]))
        done = tests.Said(0, f"ITL test run {g.run}\nITL test evidence {summary}\ndefault tier: 1 passed", Path("/unused"))
        with (patch.object(changes, "tool", return_value=done), patch.object(tests, "tool", return_value=done),
              patch("factory.base.deprecation.local", return_value=dict(ok=True, findings=[], gaps=[])),
              patch.object(tests.load("test_costs"), "changed_paths", return_value=["one.py"]),
              patch.object(tests.load("escapes"), "lookup", return_value=[])):
            checked = changes.check()
            ran = tests.run_tests()
        self.assertEqual(checked.data["tests"]["run"], g.run)
        for answer in (checked, ran):
            self.assertEqual(answer.code, 0)
            self.assertIn(g.run, cli.render(answer))
            self.assertIn("Selected for remeasurement", cli.render(answer))

    # guards: esc-6c992f6543d94c908f768a7d3f6e5a52
    def test_a_pass_without_credit_keeps_the_named_readers_reason(self):
        g = self.g
        sibling = dict(name="test_example.Example.test_sibling", status="failed")
        g.attempt(cases=[dict(name=g.exact, status="passed"), sibling], planned=[g.exact, sibling["name"]],
                  executed=2, failed=1, exit=1)
        g.doc["result"] = "failed/incomplete"
        missing = g.path + "::Example.test_missing"
        named = self.read(selectors=[g.selector, missing])
        expected = tests.named(g.selector, missing, run=g.run, rev=g.rev).data["tests"]
        actual = named.data["runs"][0]["tests"]
        self.assertEqual(actual[0]["evidence"], "unknown")
        self.assertEqual(actual[0]["attempts"][0]["status"], "passed")
        for observed, original in zip(actual, expected, strict=True):
            self.assertEqual(observed.get("problem"), original["problem"])
            self.assertIn(original["problem"], cli.render(named, full=True))
        g.doc["result"] = "clean-pass"
        g.attempt()
        self.assertNotIn("problem", self.read(selectors=[g.selector]).data["runs"][0]["tests"][0])

    # guards: esc-96ea1839323c4720995a74d121f3880c
    def test_same_missing_attempt_in_two_files_counts_twice(self):
        g = self.g
        files = ["test_first.py", "test_next.py"]
        g.doc["selected"].extend(files)
        result = self.read()
        py = result.data["runs"][0]["python"]
        self.assertEqual(py["issues"], sorted(failed_again._read(g.run)[0]["issues"]))
        self.assertEqual(len(py["issues"]), 2)
        self.assertIn("Python evidence gaps 2", cli.render(result))
        for file in files:
            self.assertIn(file+" · attempt 1 unavailable", py["issues"])
        g.doc["selected"].append("/private/file.py")
        issues = self.read().data["runs"][0]["python"]["issues"]
        self.assertIn("? · attempt 1 unavailable", issues)
        self.assertEqual(len(issues), 3)

    def test_coverage_order_and_unknown_draw_in_the_short_answer(self):
        g = self.g
        self.second(tree="d"*40, endTree="d"*40)
        skipped = dict(name="a.T.test_skip", status="skipped")
        g.attempt(cases=[skipped, dict(name=g.exact, status="failed")], planned=[skipped["name"], g.exact],
                  exit=1, failed=1, skipped=1)
        g.doc.update(result="failed/incomplete",
                     guardSelection=[dict(escape=g.key, selector=g.selector, status="mismatch")])
        with patch.object(guard_evidence.default_run, "_out", return_value="changed.py"):
            text = cli.render(self.read(self.other, selectors=[g.selector]))
        summary, = [line for line in text.splitlines() if self.other in line and line.startswith("[2]")]
        self.assertNotIn("tree covered", summary)
        self.assertIn("no credit", summary)
        self.assertIn("selection not recorded", summary)
        self.assertNotIn("0 drawn", summary)
        self.assertIn("run only, no credit · #1 passed", text)
        self.assertLess(text.index("initial failure ·"), text.index("a.T.test_skip"))
        self.assertLess(text.index("recorded guard #0"), text.index("clean first attempts"))
        self.assertIn(g.selector + " · mismatch", text)

    def test_unverified_profile_incomplete_cases_and_damaged_counts(self):
        g = self.g
        g.attempt(profile={})
        shown = self.read(selectors=[g.selector])
        self.assertEqual(shown.data["runs"][0]["python"]["passedInCleanAttempts"], 0)
        self.assertIn("unknown profile", cli.render(shown))
        self.assertIn("its attempt doesn't say for which tier it ran", cli.render(shown))
        g.attempt(complete=False, unexecuted=["a.T.test_another"])
        shown = self.read()
        self.assertEqual({r["name"] for r in shown.data["runs"][0]["python"]["exceptions"]}, {g.exact, "a.T.test_another"})
        self.assertIn("observed passed", cli.render(shown))
        with patch.object(failed_again, "_read", side_effect=ValueError("/private/message")):
            answer = self.read()
        self.assertIn("Python evidence unavailable", cli.render(answer))
        self.assertNotIn("/private", cli.render(answer, as_json=True))

    def test_replay_incompleteness_and_damaged_statuses_are_explicit(self):
        g = self.g
        saved = g.doc["replayEvidence"]
        g.doc["replaySummary"] = dict(complete=True, counts={"matched":2}, history="complete")
        saved.update(history="complete")
        self.assertIn("saved replays incomplete", cli.render(self.read()))
        del g.doc["replaySummary"]
        for bad in (g.result, dict(g.result, id="different", status="free status")):
            saved["cases"] = [g.result, bad]
            shown = self.read()
            row = shown.data["runs"][0]["replays"]
            self.assertFalse(row["complete"])
            self.assertEqual(row["counts"], {"matched":1, "unknown":1})
            self.assertNotIn("free status", cli.render(shown, as_json=True))
        g.doc["replayEvidence"] = {"cases": "damaged"}
        self.assertIn("saved replays incomplete", cli.render(self.read()))

    def test_guard_gaps_survive_a_missing_record_and_contradicting_notices(self):
        g = self.g
        other = "esc-"+"e"*32
        path = f"llm-dlc/regressions/{g.key}.json"
        record = json.loads((g.root / path).read_text())
        selected = dict(escape=g.key, selector=g.selector, status="matched")
        g.doc["guardSelection"] = [selected, dict(selected, status="time filter"),
                                    dict(selected, escape=other, status="free status")]
        for guards, why in (([], "no guards"), ([dict(selector=g.path+"::T.test_absent")], "guard metadata incomplete")):
            g.write(path, dict(record, guards=guards))
            shown = self.read(ids=[g.key, other])
            run = shown.data["runs"][0]
            self.assertEqual([r["problem"] for r in run["records"]], [why, "missing record"])
            self.assertEqual([r["status"] for r in run["recordedGuards"]], ["ambiguous", "ambiguous", "unknown"])
            self.assertIn("requested records with gaps 2/2", cli.render(shown))
            self.assertNotIn("free status", cli.render(shown, as_json=True))

    def test_foreign_receipt_and_unchecked_identities_give_no_evidence(self):
        g = self.g
        self.second(id=g.run)
        g.attempt(cases=[dict(name="/private/case", status="failed")], planned=["/private/case"], failed=1, exit=1)
        result = self.read(self.other)
        self.assertIsNone(result.data["runs"][1]["invocation"])
        self.assertNotIn("/private", cli.render(result, as_json=True))
        self.assertIn("receipt missing, unreadable or mismatched", cli.render(result))
        for run in (self.other, "/private/bad", "bad\nword"):
            self.assertIsNone(tests.saved_run("ITL test run "+g.run, {"run":run}))
        self.assertIsNone(tests.saved_run("", {"run":"-bad"}))

    def test_validation_limits_before_opening_a_receipt(self):
        g = self.g
        with patch.object(guard_evidence, "_receipt", side_effect=AssertionError("read a receipt")):
            with self.assertRaises(tests.Refused):
                self.read(*(f"{i:032x}" for i in range(6)))
            with self.assertRaises(tests.Refused):
                self.read(selectors=[g.path+f"::T.test_{i}" for i in range(32)], ids=[g.key])
            for rev in (g.rev[:11], "x"*40, "a"*40+"\n"):
                with self.assertRaises(tests.Refused):
                    tests.test_handoff(g.run, rev=rev)
