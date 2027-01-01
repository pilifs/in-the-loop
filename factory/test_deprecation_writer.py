"""A real writer on two small, independent jj histories."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base import deprecation
from factory.base.refs import LINE
from factory.landing.writer_checks import Evidence
from cost_tier import cost
import test_commit_writer


RULE = "factory/deprecations/doc-links-short-name.json"
CALLER = "factory/commands/added.py"
CHECKER = "factory/base/deprecation.py"
POLICY = json.dumps(dict(schema="factory-deprecation/v1", id="doc-links-short-name", owner="commands",
                         targets=dict(files=["llm-dlc/tools/doc_links.py"]), callers=dict(trees=["factory/commands/"]),
                         interfaces=dict(pythonModules=["doc_links"]), replacement=dict(pythonModule="factory.older.doc_links"),
                         mode="no-new-uses", reason="Load the package directly."))


class Writer(unittest.TestCase):
    def setUp(self):
        self.f = test_commit_writer.Writer()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.sources = {"factory/base/" + p.name: p for p in Path(deprecation.__file__).parent.glob("*.py")}
        self.sources.update({"llm-dlc/tools/doc_links.py": '"""Moved to factory/older/doc_links.py."""\n',
                             "factory/older/doc_links.py": "", "factory/commands/__init__.py": ""})

    def line(self):
        return subprocess.check_output(["git", "rev-parse", "--verify", LINE], cwd=self.f.root, text=True).strip()

    @cost("tool")
    def test_preview_and_partial_submission_use_only_the_pinned_inputs(self):
        f = self.f
        base = f.commit("Install rules", {**self.sources, RULE: POLICY})
        installed = f.send("install", base)
        self.assertTrue(installed["evidence"]["deprecations"]["ok"])
        missing = f.commit("Drop the checker", delete=[CHECKER])
        self.assertIn(CHECKER, f.send("missing", missing, expected=base, status=1)["reason"])
        f.jj("new", base)
        other = f.commit("Use old name", {CALLER: "import doc_links\n", CHECKER: "raise AssertionError('candidate ran')\n"})
        # A repair and a warning-only rule left outside --only cannot clear the actual candidate.
        (f.root / CALLER).write_text("from factory.older import doc_links\n")
        (f.root / RULE).write_text(POLICY.replace("no-new-uses", "warn"))
        preview = f.cli("land-candidate", other, "--dry-run", status=1)
        refused = f.send("partial", other, expected=base, scope=[CALLER, CHECKER], status=1)
        self.assertEqual(preview["deprecations"], refused["deprecations"])
        self.assertEqual(refused["state"], "blocked")
        self.assertIn(CALLER, refused["reason"])
        self.assertEqual(self.line(), base)

    @cost("tool")
    def test_the_checker_and_its_rules_move_and_judge_the_next_submission(self):
        f = self.f
        base = f.commit("Install rules", {**self.sources, RULE: POLICY})
        f.send("install", base)
        there = {path.replace("factory/base/", "build/libs/"): data for path, data in self.sources.items() if path.startswith("factory/base/")}
        moved = f.commit("Move the checker", {**there, RULE.replace("factory/", "build/checks/"): POLICY},
                         delete=[RULE, *(path for path in self.sources if path.startswith("factory/base/"))])
        self.assertTrue(f.send("move", moved, expected=base)["evidence"]["deprecations"]["ok"])
        self.assertEqual(self.line(), moved)
        use = f.commit("Use old name", {CALLER: "import doc_links\n"})
        self.assertIn(CALLER, f.send("use", use, expected=moved, status=1)["reason"])
        f.jj("new", moved)
        second = f.commit("Bring the old one back", {CHECKER: self.sources[CHECKER]})
        self.assertIn("two deprecation checkers", f.send("second", second, expected=moved, status=1)["reason"])
        f.jj("new", moved)
        repair = f.commit("Use the package", {CALLER: "from factory.older import doc_links\n"})
        self.assertTrue(f.send("repair", repair, expected=moved)["evidence"]["deprecations"]["ok"])

    @cost("tool")
    def test_a_rule_landing_during_admission_is_rechecked_on_the_merge(self):
        f = self.f
        base = f.commit("Install checker", self.sources)
        f.send("checker", base)
        incoming = f.commit("Use old name", {CALLER: "import doc_links\n"})
        f.jj("new", base)
        policy = f.commit("Close old name", {RULE: POLICY})
        f.jj("new", base)
        evaluate, seen = Evidence.evaluate, []

        def race(checker, request, satisfied):
            if request["submission"].startswith("land-candidate/"):
                seen.append(request["before"])
                if len(seen) == 1:
                    f.send("policy", policy, expected=base)
            return evaluate(checker, request, satisfied)

        with patch.object(Evidence, "evaluate", race):
            refusal = f.cli("land-candidate", incoming, status=1)
        self.assertEqual(seen, [base, policy])
        self.assertEqual(refusal["deprecations"]["before"], policy)
        self.assertNotEqual(refusal["deprecations"]["candidate"], incoming)
        self.assertIn(CALLER, refusal["reason"])
        self.assertEqual(self.line(), policy)
