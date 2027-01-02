"""Fixture declarations, selection and the real unittest worker on a disposable file."""
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/tools"))
import claim_strategy  # noqa: E402
from cost_tier import cost  # noqa: E402
import guard_evidence  # noqa: E402
import guard_links  # noqa: E402
import quick_tests  # noqa: E402
import run_evidence  # noqa: E402
import test_costs  # noqa: E402
from build.checks import fixture_selection  # noqa: E402
from build.commands import tests  # noqa: E402

FILE = "test_read.py"
FAST = "Reader.test_offline"
REAL = "Generator.test_collect"
OTHER = "Generator.test_other"
CASE = "read/dates"
SOURCE = """import unittest
from pathlib import Path

class Reader(unittest.TestCase):
    def test_offline(self):
        self.assertEqual('2031-12-02'[:4], '2031')

class Generator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        Path('started').touch()

    def test_collect(self):
        self.assertEqual(Path('collector').read_text()[:4], '2031')

    def test_other(self):
        raise AssertionError('unpaired guard')
"""


class Fixtures(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ, XDG_CACHE_HOME=str(self.root / "cache"),
                                     ITL_TEST_RUNS=str(self.root / "runs")))
        self.source = self.root / FILE
        self.source.write_text(SOURCE)
        self.path = self.root / "lib/tests/costs.json"
        self.path.parent.mkdir(parents=True)
        self.inventory = dict(python=[dict(file=FILE, name=n, tier="unit") for n in (FAST, REAL, OTHER)], rust=[])
        self.path.write_text(json.dumps(self.inventory))
        self.folder = self.root / claim_strategy.FOLDER
        self.folder.mkdir(parents=True)
        self.claim = dict(strategy="deterministic test", fixture=dict(id="dates", boundary="collection"),
                          tests=[FILE + "::" + FAST], alternative=FILE + "::" + REAL,
                          claim="Use the actual year", reason="The real command needs its output")
        self.write(self.claim)
        self.times = {FILE: {FAST: [0.01] * 3, REAL: [0.4] * 3, OTHER: [1] * 3}}
        quick_tests.timing_path().parent.mkdir(parents=True)
        quick_tests.timing_path().write_text(json.dumps(self.times))

    def write(self, *claims):
        group = dict(id="read", paths=["data/sample.json"], behavior="Read", claims=claims, blocker="Need actual I/O")
        (self.folder / "read.json").write_text(json.dumps(group))

    def test_explicit_pairs_are_bidirectional_and_separate_from_other_guards(self):
        fast, real, other = [FILE + "::" + name for name in (FAST, REAL, OTHER)]
        record = dict(guards=[dict(selector=s) for s in (real, other)])
        self.source.write_text("raise AssertionError('do not import')\n" + SOURCE)
        groups = claim_strategy.catalog(self.root, [record])
        cases, selectors = claim_strategy.fixture_index(groups)
        self.assertEqual(list(cases), [CASE])
        self.assertEqual(selectors, {fast: (CASE, "fixture"), real: (CASE, "real")})
        self.assertEqual(groups["read"]["unpairedGuards"], [other])
        self.assertTrue(claim_strategy.matches(groups["read"], real))
        self.write({k: v for k, v in self.claim.items() if k != "fixture"})
        self.assertEqual(claim_strategy.fixture_index(claim_strategy.catalog(self.root, [])), ({}, {}))

    def test_related_guards_are_visible_without_selecting_another_case(self):
        second = dict(self.claim, fixture=dict(id="review", boundary="approval"),
                      tests=[FILE + "::Reader.test_sibling"], alternative=FILE + "::Generator.test_review")
        self.source.write_text(SOURCE.replace("class Reader(unittest.TestCase):",
                                             "class Reader(unittest.TestCase):\n    def test_sibling(self): pass")
                               .replace("class Generator(unittest.TestCase):",
                                        "class Generator(unittest.TestCase):\n    def test_review(self): pass"))
        for name in ("Reader.test_sibling", "Generator.test_review"):
            self.inventory["python"].append(dict(file=FILE, name=name, tier="unit"))
        self.write(self.claim, second)
        guards = [dict(selector=s) for s in (self.claim["alternative"], second["alternative"], FILE+"::"+OTHER)]
        with patch.object(fixture_selection.escapes, "records", return_value=[dict(guards=guards)]):
            one, all_cases = [fixture_selection.plan(self.root, self.inventory, focus, self.times, quick_tests.TimingProblems())
                              for focus in ((CASE, None, "real"), (None, "read", "both"))]
        self.assertEqual([m["identity"] for m in fixture_selection.selected(one)], [self.claim["alternative"]])
        self.assertEqual(one["otherCaseGuards"], [dict(case="read/review", selector=second["alternative"])])
        self.assertEqual(all_cases["otherCaseGuards"], [])
        all_cases["cases"][1]["members"][1]["status"] = "failed"
        self.assertIn("read/review", list(fixture_selection.describe(all_cases))[1])
        for plan in (one, all_cases):
            self.assertEqual(plan["unpairedGuards"], [FILE+"::"+OTHER])
            self.assertEqual(sum(second["alternative"] in line for line in fixture_selection.describe(plan)), 1)

    def test_bad_declarations_and_changed_names_fail_before_import(self):
        for fields in (dict(fixture={}), dict(fixture=dict(id="bad/id", boundary="jobs")),
                       dict(fixture=dict(id="x", boundary=" ")), dict(tests=[FILE+"::"+FAST, FILE+"::"+OTHER]),
                       dict(alternative=FILE+"::"+FAST), dict(alternative="missing.py::Gone.test_missing")):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.write({**self.claim, **fields})
                claim_strategy.catalog(self.root, [])
        for other in (self.claim, dict(self.claim, fixture=dict(id="two", boundary="export"),
                                       tests=[FILE+"::"+REAL], alternative=FILE+"::"+OTHER)):
            self.write(self.claim, other)
            self.assertTrue(guard_links.validate(self.root, [claim_strategy.FOLDER + "/read.json"], []))
        self.write(self.claim)
        doc = deepcopy(self.inventory)
        doc["python"].append(doc["python"][1])
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            claim_strategy.catalog(self.root, [], doc)
        doc["python"].pop()
        doc["python"][1]["tier"] = "proof"
        with self.assertRaisesRegex(ValueError, "unit or tool"):
            claim_strategy.catalog(self.root, [], doc)
        self.source.write_text(SOURCE.replace("    def test_collect", "    @cost('proof')\n    def test_collect"))
        with self.assertRaisesRegex(ValueError, "tiers differ"):
            claim_strategy.catalog(self.root, [])
        self.source.write_text(SOURCE.replace("test_collect", "test_renamed"))
        self.assertTrue(guard_links.validate(self.root, [FILE], []))

    def test_strategy_data_and_imported_helpers_reach_the_tests(self):
        self.source.write_text("import support\n" + SOURCE)
        (self.root / "support.py").write_text("def inputs(): return 1\n")
        other = "test_elsewhere.py"
        (self.root / other).write_text(SOURCE)
        self.inventory["python"].extend({**r, "file": other} for r in list(self.inventory["python"]))
        self.write(self.claim, dict(self.claim, fixture=dict(id="other", boundary="unrelated"),
                                    tests=[other+"::"+FAST], alternative=other+"::"+REAL))
        file = self.folder / "read.json"
        doc = json.loads(file.read_text())
        doc["paths"].extend(["support.py", "folders/inputs"])
        file.write_text(json.dumps(doc))

        def choose(*changed):
            return test_costs.changed_selection(self.root, self.inventory, list(changed))[1]

        self.assertEqual(choose("support.py"), {FILE: "it imports support.py"})
        for change in (claim_strategy.FOLDER+"/read.json", "data/sample.json", "folders/inputs/more/data.txt"):
            selected = choose(change)
            self.assertEqual(set(selected), {FILE, other})
            self.assertIn(change, selected[FILE])
            self.assertEqual(choose(change, "support.py")[FILE], "it imports support.py")
        self.assertFalse(choose("folders/inputs-old/data.txt"))

    # guards: esc-dccfc870aa644350aef26f5ccf1d3bf0
    def test_quick_only_checks_exact_members_and_conflicting_scopes_never_start(self):
        with (patch.object(run_evidence, "Run", side_effect=AssertionError("started")),
              redirect_stdout(io.StringIO()) as preview, redirect_stderr(io.StringIO()) as stop):
            for mode, expected in (("fixture", 0), ("real", 1), ("both", 1)):
                self.assertEqual(test_costs.run_tier("default", self.path, self.root, focus=(CASE, None, mode),
                                                     dry_run=True, quick_only=True, no_slow_exceptions=True), expected)
            self.assertIn("focused selection", stop.getvalue())
            self.assertNotIn("edited", stop.getvalue())
            self.assertNotIn("its own draw", stop.getvalue())
            said = tests.Said(1, preview.getvalue() + stop.getvalue(), self.root / "preview.log")
            with patch.object(tests, "tool", return_value=said):
                answer = tests.run_tests(case=CASE, mode="both", quick_only=True, dry_run=True)
            self.assertIn(REAL, answer.lines[0])
            self.assertNotIn("selectedForRemeasurement", answer.data)
            self.assertEqual([m["status"] for m in answer.data["fixtureSelection"]["cases"][0]["members"]],
                             ["deferred", "filtered"])
            for args in (["--case", CASE], ["--mode", "real"], ["--strategy", "read", "--mode", "both", "--whole"],
                         ["--case", CASE, "--mode", "real", "--changed"], ["--case", CASE, "--mode", "both", FILE]):
                with self.subTest(args=args), self.assertRaises(SystemExit):
                    test_costs.main(["run", *args, "--dry-run"])
            with self.assertRaises(tests.Refused):
                tests.run_tests(case=CASE, mode="both", slow=True)
        problems = quick_tests.TimingProblems()
        self.times[FILE][OTHER] = ["corrupt"]
        quick_tests.timing_path().write_text(json.dumps(self.times))
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as gap:
            # Damaged timing on an unselected sibling must not block a valid fixture check.
            self.assertEqual(test_costs.run_tier("default", self.path, self.root, focus=(CASE, None, "fixture"),
                                                 dry_run=True, quick_only=True), 0)
            self.times[FILE][FAST] = ["corrupt"]
            quick_tests.timing_path().write_text(json.dumps(self.times))
            self.assertEqual(test_costs.run_tier("default", self.path, self.root, focus=(CASE, None, "fixture"),
                                                 dry_run=True, quick_only=True), 1)
            self.assertIn(FAST, gap.getvalue())
            self.assertNotIn(OTHER, gap.getvalue())
        self.times[FILE][OTHER] = [1] * 3
        # A new fixture may run, but its real counterpart needs affirmative quick evidence.
        for count in range(4):
            known = {FILE: {OTHER: [0.01] * 3}}
            if count:
                known[FILE][REAL] = [0.01] * count
            for quick_only in (False, True):
                with self.subTest(samples=count, quick_only=quick_only):
                    plan = fixture_selection.plan(self.root, self.inventory, (CASE, None, "both"), known, problems)
                    stop = fixture_selection.limits(self.root, [], [], plan, known, problems,
                                                    agent=True, preview=False, quick_only=quick_only)
                    self.assertEqual(bool(stop), quick_only and count < 3)
                    self.assertEqual(plan.get("singleAttempt", False), not quick_only and count < 3)
                    if stop:
                        self.assertEqual([m["status"] for m in plan["cases"][0]["members"]], ["deferred", "filtered"])
        self.times[FILE][FAST] = [0.201] * 3
        plan = fixture_selection.plan(self.root, self.inventory, (None, "read", "both"), self.times, problems)
        self.assertTrue(plan["cases"][0]["members"][0]["repair"])
        self.assertIsNone(fixture_selection.limits(self.root, [], [], plan, self.times, problems,
                                                  agent=True, preview=True, quick_only=False))
        self.assertIn("launch would be refused", list(fixture_selection.describe(plan))[1])
        self.assertEqual(len(fixture_selection.selected(plan)), 2)
        self.assertEqual(fixture_selection.limits(self.root, [], [], plan, self.times, problems,
                                                  agent=True, preview=False, quick_only=False), plan["launchBlocker"])
        missing = quick_tests.TimingProblems(reason="missing")
        unavailable = fixture_selection.plan(self.root, self.inventory, (None, "read", "both"), {}, missing)
        self.assertIn("Timing history is unavailable",
                      fixture_selection.limits(self.root, [], [], unavailable, {}, missing,
                                               agent=True, preview=False, quick_only=False) or "")
        single = fixture_selection.plan(self.root, self.inventory, (CASE, None, "real"), {}, missing)
        self.assertIsNone(fixture_selection.limits(self.root, [], [], single, {}, missing,
                                                   agent=True, preview=False, quick_only=False))
        self.assertTrue(single["singleAttempt"])
        # A single allowed launch cannot turn a corrupt cache into a healthy-looking
        # one-member history, removing the limit for the very next invocation.
        path = quick_tests.timing_path()
        path.write_text("corrupt")
        quick_tests.save([dict(command=["--exact"], target=FILE, leftOut=True, setup={},
                               cases=[dict(name="test_read." + FAST, seconds=0.1, status="passed")])])
        self.assertEqual(path.read_text(), "corrupt")

    def test_duplicate_hits_never_supply_a_body_time(self):
        plan = fixture_selection.plan(self.root, self.inventory, (CASE, None, "fixture"), self.times,
                                      quick_tests.TimingProblems())
        member, = fixture_selection.selected(plan)
        hit = dict(name=member["name"], status="passed", seconds=1)
        row = dict(target=FILE, planned=[member["name"]], cases=[hit, hit], number=1, seconds=2)
        run_evidence.fixture_outcomes(plan, [row])
        self.assertEqual(member["status"], "missing")
        self.assertIsNone(member["attempts"][0]["bodySeconds"])

    def invoke(self, mode, code=0, *, agent=False):
        # Keep the inner runner, its clock samples and all attempts in this disposable repository.
        program = """from pathlib import Path
from unittest.mock import patch
import default_run, test_costs
root = Path.cwd()
with patch.object(default_run, 'tree_of', return_value=('b'*40, 'a'*40)):
    raise SystemExit(test_costs.run_tier('default', root/'lib/tests/costs.json', root,
                                        python_jobs=2, focus=('read/dates', None, MODE)))
"""
        root = Path(__file__).resolve().parents[2]
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(root / "lib/tools"), str(root)]))
        # The synthetic runner's retry policy must not depend on who launched this file.
        for mark, _ in test_costs.person.MARKS:
            env.pop(mark, None)
        if agent:
            env.update(ANTIGRAVITY_AGENT="1", ANTIGRAVITY_CONVERSATION_ID="fixture")
        done = subprocess.run([sys.executable, "-c", program.replace("MODE", repr(mode))], env=env, cwd=self.root,
                              capture_output=True, text=True, timeout=10)
        self.assertEqual(done.returncode, code, (done.stdout, done.stderr))
        account = tests.account(done.stdout)
        folder = run_evidence.home() / account["run"]
        doc = json.loads((folder / "run.json").read_bytes())
        self.assertEqual(doc["scope"], "fixture-selection")
        self.assertNotIn("replaySummary", doc)
        self.assertEqual(doc["fixtureSelection"], account["fixtureSelection"])
        members = doc["fixtureSelection"]["cases"][0]["members"]
        return folder, doc, members

    # guards: esc-b4f9bac494ba41e8a11f8197d5fc0226
    @cost("tool")
    def test_fixture_does_not_enter_real_setup_or_close_a_real_guard(self):
        # The outer client marker must not alter a nested worker's scheduling rules.
        self.source.write_text("""import os
if any(key in os.environ for key in ("ANTIGRAVITY_AGENT", "ANTIGRAVITY_CONVERSATION_ID")):
    raise AssertionError("inherited outer client")
""" + SOURCE)
        folder, doc, members = self.invoke("fixture", agent=True)
        self.assertFalse((self.root / "started").exists())
        self.assertEqual([m["status"] for m in members], ["passed", "deferred"])
        full = guard_evidence.read_attempt(folder, doc, doc["attempts"][0])
        self.assertIn(FAST, quick_tests.seconds(full))
        self.assertEqual([guard_evidence.assess(folder, doc, m, doc["tree"], self.root) for m in members],
                         ["matched", "left out"])
        (self.root / "collector").write_text("2031-12-02")
        folder, doc, members = self.invoke("real")
        self.assertTrue((self.root / "started").exists())
        self.assertEqual([m["status"] for m in members], ["deferred", "passed"])
        real = guard_evidence.read_attempt(folder, doc, doc["attempts"][0])
        self.assertTrue(members[1]["attempts"][0]["partialClass"])
        self.assertIsNotNone(members[1]["attempts"][0]["setupShare"])
        # Three costly single-case observations must not reclassify a cheap class member.
        real["setup"]["test_read.Generator"] = 0.31
        self.times[FILE][REAL] = [0.15] * 3
        quick_tests.timing_path().write_text(json.dumps(self.times))
        quick_tests.save([real] * 3)
        self.assertEqual(quick_tests.times(), self.times)
        self.assertEqual(guard_evidence.assess(folder, doc, members[1], doc["tree"], self.root), "matched")
        doc["treeVerified"] = False
        self.assertEqual(guard_evidence.assess(folder, doc, members[1], doc["tree"], self.root), "incomplete")

        # Reader is complete, but it pays for module setup when Generator is omitted.
        self.source.write_text(SOURCE.partition("    def test_other")[0] +
                               "\ndef setUpModule():\n    Path('module-setup').touch()\n")
        folder, doc, _ = self.invoke("fixture")
        self.assertTrue((self.root / "module-setup").exists())
        subset = guard_evidence.read_attempt(folder, doc, doc["attempts"][0])
        subset["setup"]["test_read.Reader"] = 0.31
        quick_tests.save([subset] * 3)
        self.assertEqual(quick_tests.times(), self.times)
        folder, doc, _ = self.invoke("both")
        whole = guard_evidence.read_attempt(folder, doc, doc["attempts"][0])
        self.assertEqual(set(quick_tests.seconds(whole)), {FAST, REAL})

    @cost("tool")
    def test_split_and_retry_keep_exact_cases_when_collection_breaks(self):
        # Force two parts. The other, failing method of the Generator class must never run.
        self.times[FILE].update({FAST: [13.0], REAL: [13.0]})
        quick_tests.timing_path().write_text(json.dumps(self.times))
        with patch.dict(os.environ, {mark: "fixture" for mark, _ in test_costs.person.MARKS}):
            folder, doc, (fast, real) = self.invoke("both", 1)
        self.assertEqual([a["status"] for a in fast["attempts"]], ["passed"])
        self.assertEqual([a["status"] for a in real["attempts"]], ["error", "error"])
        first, retry = [guard_evidence.read_attempt(folder, doc, ref) for ref in doc["attempts"]]
        self.assertTrue((folder / first["log"]).with_name("part-2").is_dir())
        self.assertEqual(set(first["planned"]), {m["name"] for m in (fast, real)})
        self.assertEqual(retry["planned"], [real["name"]])
        self.assertEqual(first["cases"][1]["exception"], "FileNotFoundError")
        self.assertEqual(doc["result"], "failed/incomplete")
        # A focused mixed retry must still credit a recovered member without hiding the persistent failure.
        flaky = """    def test_offline(self):
        p = Path('flaky-once')
        if not p.exists():
            p.touch()
            raise AssertionError('transient')
"""
        self.source.write_text(SOURCE.replace("    def test_offline(self):\n        self.assertEqual('2031-12-02'[:4], '2031')\n", flaky))
        folder, doc, (fast, real) = self.invoke("both", 1)
        self.assertEqual([a["status"] for a in fast["attempts"]], ["failed", "passed"])
        self.assertEqual([a["status"] for a in real["attempts"]], ["error", "error"])
        self.assertEqual(guard_evidence.assess(folder, doc, fast, doc["tree"], self.root), "retry-only")
        self.assertEqual(guard_evidence.assess(folder, doc, real, doc["tree"], self.root), "mismatch")
        self.assertEqual(guard_evidence.assess(folder, dict(doc, scope="files-quick"), fast,
                                               doc["tree"], self.root), "incomplete")
        summary = json.dumps({"run": doc["id"], "outcome": doc["result"], "fixtureSelection": doc["fixtureSelection"]})
        raw = "\n".join(["FAIL test_read.py: failed", *("traceback line" for _ in range(20)),
                         *fixture_selection.describe(doc["fixtureSelection"]),
                         "default tier: 0 of 1 passed; failed: test_read.py",
                         run_evidence.PREFIX + summary])
        with patch.object(tests, "tool", return_value=tests.Said(1, raw, self.root / "fail.log")):
            answer = tests.run_tests(case=CASE, mode="both")
        self.assertIn(doc["id"], answer.lines[0])
        self.assertTrue(any(CASE in line for line in answer.lines[:6]))
        self.assertTrue(any("traceback line" in line for line in answer.details))

    @cost("tool")
    def test_skips_empty_discovery_and_duplicate_methods_cannot_pass(self):
        self.source.write_text(SOURCE.replace("    def test_collect", "    @unittest.skip('missing')\n    def test_collect"))
        _, _, (_, real) = self.invoke("real", 1)
        self.assertEqual(real["status"], "skipped")
        # A class failure after a passing body must not turn into a reported pass.
        (self.root / "collector").write_text("2031")
        self.source.write_text(SOURCE.replace("    def test_other", """    @classmethod
    def tearDownClass(cls):
        raise RuntimeError("cleanup failed")

    def test_other"""))
        folder, doc, (_, real) = self.invoke("real", 1)
        self.assertEqual(real["status"], "incomplete")
        self.assertEqual(real["attempts"][0]["bodyStatus"], "passed")
        self.assertEqual(guard_evidence.assess(folder, doc, real, doc["tree"], self.root), "incomplete")
        # unittest still runs class setup before noticing an individual method skip.
        (self.root / "started").unlink(missing_ok=True)
        for count in (0, 2):
            self.source.write_text(SOURCE + f"""
def load_tests(loader, tests, pattern):
    return unittest.TestSuite(Generator('test_collect') for _ in range({count}))
""")
            _, _, (_, real) = self.invoke("real", 1)
            self.assertEqual(real["status"], "missing")
            self.assertFalse((self.root / "started").exists())
