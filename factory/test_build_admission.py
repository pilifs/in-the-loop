"""Exercise the admitted checker on disposable revisions through the two separate moves."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import ROOT  # noqa: E402
from factory.base import deprecation, layout  # noqa: E402
from factory.landing import writer_checks  # noqa: E402
from factory.landing.commit_writer import Authority, ChecksRefused  # noqa: E402
from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401

BASE, LIBS = layout.places("factory/base")
RULES, RECORDED = layout.places("factory/deprecations")
CHECKER = Path(deprecation.__file__).parent
STRICT = "doc-links-short-name.json"
QUEUE = "llm-dlc/tools/brief_queue.py"
OLD = "llm-dlc/tools/doc_links.py"
CURRENT = "factory/older/doc_links.py"
ASK = "from build.commands.areas import load\nload('doc_links')\n"
REPAIR = ASK.replace("'doc_links'", "'factory.older.doc_links'")


BASE_RULES = ("deprecation-internals.json", "doc-links-short-name.json", "queue-operations.json")


def decisions():
    # Recreate the pre-move state of the three base-move fixture rules even when running from the later layout.
    folder, = [ROOT / name for name in (RULES, RECORDED) if (ROOT / name).is_dir()]
    rules = {name: (folder / name).read_text() for name in BASE_RULES}
    internal = "deprecation-internals.json"
    rules[internal] = rules[internal].replace("build/libs/", "factory/base/").replace("build.libs.", "factory.base.")
    return rules


class Routes(unittest.TestCase):
    def test_the_two_real_decisions_keep_their_force_across_the_move(self):
        rules = decisions()
        before = {QUEUE: "", OLD: "", CURRENT: "", deprecation.MAP: (CHECKER / "area_map.py").read_text()}
        for name in (STRICT, "queue-operations.json"):
            before[f"{RULES}/{name}"] = rules[name]
        for folder in ("factory/commands", "build/commands", "build/commands_other"):
            path = f"{folder}/nested/ask.py"
            for module in ("factory.areas", "build.commands.areas"):
                with self.subTest(folder=folder, module=module):
                    start = f"from {module} import load, tool\n"
                    uses = start + f"tool('{QUEUE}', 'hold', '--reason', 'test')\n"
                    warning = deprecation.replay(before, before | {path: uses})
                    request = before | {path: uses + "load('doc_links')\n"}
                    strict = deprecation.replay(before, request)
                    if folder.endswith("_other"):    # neither decision applies there. Only the missing owner stops it
                        for said in (warning, strict):
                            self.assertEqual([(r.get("rule"), r["message"], r["stop"]) for r in said["findings"]],
                                             [(None, f"the folder {folder}/nested has no owner", True)])
                        owned = {deprecation.MAP: before[deprecation.MAP].replace("FOLDERS = {", f'FOLDERS = {{"{folder}/nested": "tests", ', 1)}
                        self.assertEqual([r for r in deprecation.replay(before, before | {path: uses} | owned)["findings"] if r["stop"]], [])
                        self.assertIsNone(deprecation.snapshot("unclaimed", request).area(path))
                        continue
                    self.assertTrue(warning["ok"], warning)
                    self.assertEqual([(r["operation"], r["stop"]) for r in warning["findings"]], [("hold", False)])
                    self.assertFalse(strict["ok"])
                    self.assertEqual([(r["rule"], r["path"]) for r in strict["findings"] if r["stop"]],
                                     [("doc-links-short-name", path)])
                    repaired = before | {path: start + "load('factory.older.doc_links')\n"}
                    self.assertTrue(deprecation.replay(request, repaired)["ok"])


class Isolated(unittest.TestCase):
    """Use real selected commits and merge parents. All source apart from the pinned checker is inert."""
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ, JJ_USER="Fixture", JJ_EMAIL="test@example.invalid", JJ_CONFIG=os.devnull))
        self.jj("git", "init", "--colocate")
        self.authority = Authority(self.root)

    def jj(self, *args):
        return subprocess.check_output(["jj", "--quiet", *args], cwd=self.root, text=True, timeout=5).strip()

    def put(self, path, text):
        file = self.root / path
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_text(text)

    def start(self, *, stale=False):
        for name in ("factory", "build", "build/checks"):
            self.put(f"{name}/__init__.py", "raise AssertionError('parent initializer ran')\n")
        for path in CHECKER.glob("*.py"):
            self.put(f"{BASE}/{path.name}", path.read_text())
        for path in (QUEUE, OLD, CURRENT):
            self.put(path, "")
        for name, text in decisions().items():
            if not stale or name != STRICT:
                self.put(f"{RULES}/{name}", text)
        return self.head()

    def head(self, rev="@"):
        return self.jj("log", "--no-graph", "-r", rev, "-T", "commit_id")

    def move_checker(self):
        (self.root / LIBS).parent.mkdir(exist_ok=True)
        (self.root / BASE).rename(self.root / LIBS)
        self.put(f"{BASE}/deprecation.py", f'"""Moved to {LIBS}/deprecation.py."""\n')
        rule = self.root / RULES / "deprecation-internals.json"
        rule.write_text(rule.read_text().replace("factory/base/", "build/libs/").replace("factory.base.", "build.libs."))

    def layouts(self, base):
        yield "original", base
        self.jj("new", base)
        self.move_checker()
        moved = self.head()
        self.check(base, moved)
        yield "libs", moved
        self.jj("new", moved)
        (self.root / RULES).rename(self.root / RECORDED)
        later = self.head()
        self.check(moved, later)
        yield "rules", later

    def check(self, before, after, *, refused=False):
        paths = self.authority.call("diff", "--name-only", "--no-renames", before, after).decode().splitlines()
        if refused:
            with self.assertRaises(ChecksRefused) as caught:
                writer_checks._deprecations(self.authority, before, after, paths)
            answer = caught.exception.detail["deprecations"]
        else:
            answer = writer_checks._deprecations(self.authority, before, after, paths)["deprecations"]
        self.assertEqual((answer["before"], answer["candidate"], answer["ok"]), (before, after, not refused))
        return [(row["rule"], row["path"]) for row in answer["findings"] if row["stop"]]

    @cost("tool")
    def test_selected_files_use_the_admitted_checker_before_and_after_each_move(self):
        for state, base in self.layouts(self.start()):
            with self.subTest(state=state):
                self.jj("new", base)
                home = BASE if state == "original" else LIBS
                caller = "build/commands/ask.py"
                self.put(caller, ASK)
                self.put(f"{home}/deprecation.py", "raise AssertionError('candidate checker ran')\n")
                self.put("factory/commands/unselected.py", ASK)
                self.jj("commit", "-m", "Select one caller and candidate checker", caller, f"{home}/deprecation.py")
                selected = self.head("@-")
                self.put(caller, REPAIR)
                self.assertEqual(self.check(base, selected, refused=True), [("doc-links-short-name", caller)])
                self.jj("new", base)
                self.put(caller, REPAIR)
                self.check(base, self.head())
                self.put(caller, f"from {home.replace('/', '.')} import dependencies\n")
                self.assertEqual(self.check(base, self.head(), refused=True), [("deprecation-internals", caller)])

    @cost("tool")
    def test_a_stale_adapter_faces_the_current_rule_in_each_layout(self):
        base = self.start(stale=True)
        self.jj("new", base)
        path = "factory/commands/ask.py"
        self.put(path, ASK)
        incoming = self.head()
        self.check(base, incoming)
        self.jj("new", base)
        self.put(f"{RULES}/{STRICT}", decisions()[STRICT])
        self.check(base, self.head())
        for state, current in self.layouts(self.head()):
            with self.subTest(state=state):
                self.jj("new", current, incoming)
                merged = self.head()
                self.assertNotEqual(merged, incoming)
                self.assertEqual(self.check(current, merged, refused=True), [("doc-links-short-name", path)])
                self.put(path, REPAIR)
                self.check(current, self.head())
