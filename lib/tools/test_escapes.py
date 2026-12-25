"""Learn from a change using only the records another workspace receives."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock
from uuid import uuid4

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[2])]
import escapes
import replay
from factory.commands import changes, tests
from factory.landing import finding_numbers
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


def capture(root, **facts):
    record = {"id": "esc-" + uuid4().hex, "paths": ["jobs/read.py"], "stage": "review",
              "symptom": "Refused the first entry", "evidence": "example.md#first", "next": "Check the reader", **facts}
    path = root / escapes.FOLDER / (record["id"] + ".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record))
    return record


class Escapes(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(tests, "ROOT", self.root))

    def test_a_minimal_capture_is_visible_before_attribution_or_a_guard(self):
        first = capture(self.root)
        self.assertEqual(tests.escapes(first["id"]).data["records"], [first])
        self.assertEqual(tests.escapes(search="first ENTRY").data["records"], [first])
        self.assertEqual(tests.escapes("jobs/read.py.bak").data["records"], [])
        with mock.patch("test_costs.changed_paths", return_value=["jobs/read.py"]) as diff:
            shown = tests.escapes(changed=True, from_="base")
            diff.assert_called_once_with(self.root, "base")
        self.assertEqual(shown.data["guardHealth"], "no linked guards")
        self.assertIn("No guard recorded", " ".join(shown.lines))
        self.assertIn(first["next"], " ".join(shown.lines))
        for kind in ("suspected flake", "pre-existing", "new requirement"):
            capture(self.root, classification=kind)
        overview = tests.escapes(patterns=True).data
        self.assertEqual(overview["counts"], {"unknown": 1, "suspected flake": 1, "pre-existing": 1, "new requirement": 1})
        self.assertFalse(overview["patterns"]["cause"])

    def test_an_additional_sighting_and_a_repeat_after_a_fix_count_differently(self):
        selector = "jobs/test_read.py::Reader.test_first"
        facts = dict(vf="VF-102", classification="escape", invariant="Readable entries", component="reader",
                     cause="vocabulary", miss="weak assertion", lesson="Read the first entry.",
                     guards=[{"selector": selector}, {"selector": "replays/reads/pin.json"}])
        first = capture(self.root, **facts, originalRun="first-run", head="a" * 40, fix="b" * 40)
        more = {"run": "later", "stage": "integration", "evidence": "later.md#failure"}
        updated = capture(self.root, **first, sightings=[more])
        self.assertEqual(tests.escapes(patterns=True).data["families"], [])
        repeat = capture(self.root, **facts, head="c" * 40, recurrenceOf=first["id"], stage="automated checks")
        for query in ("VF-102", selector, "jobs/test_read.py", "replays/reads/component.py", "replays/reads/pin.json", "jobs"):
            self.assertCountEqual(tests.escapes(query).data["records"], [updated, repeat])
        self.assertEqual(tests.escapes(selector[:-1]).data["records"], [])
        self.assertEqual(tests.escapes(first["id"]).data["records"], [updated])
        data = tests.escapes(patterns=True).data
        self.assertEqual((data["counts"], data["sightings"]), ({"escape": 2}, 1))
        family, = data["families"]
        self.assertCountEqual(family["ids"], [first["id"], repeat["id"]])
        self.assertEqual(family["sightings"], 1)
        for changed in ({"miss": "missing integration"}, {"classification": "unknown"}, {"invariant": "Different"}):
            self.assertFalse(escapes.patterns([updated, {**repeat, **changed}])[1]["families"])
        for key in escapes.GROUPS:
            group = data["patterns"][key][facts[key]]
            self.assertCountEqual(group["ids"], [first["id"], repeat["id"]])
            self.assertEqual((group["defects"], group["sightings"]), (2, 1))

    def test_a_directory_covers_children_but_not_neighboring_names_or_other_selectors(self):
        row = capture(self.root, paths=["jobs"], component="pins", symbols=["jobs/setup.py::_obtain"])
        self.assertEqual(escapes.lookup(self.root, files=["jobs/other.py"]), [row])
        self.assertEqual(escapes.lookup(self.root, "jobs/other.py"), [row])
        self.assertEqual(escapes.lookup(self.root, "jobs/setup.py::different"), [])
        self.assertEqual(escapes.lookup(self.root, files=["jobs2/other.py"]), [])
        self.assertEqual(escapes.lookup(self.root, "jobs2"), [])
        for word in ("pins", "_obtain"):
            self.assertEqual(tests.escapes(search=word).data["records"], [row])
        for args in ({"search": " "}, {"query": "./"}):
            with self.assertRaises(tests.Refused):
                tests.escapes(**args)

    def test_a_bad_id_or_non_repository_path_cannot_disappear_from_the_count(self):
        first = capture(self.root)
        path = self.root / escapes.FOLDER / (first["id"] + ".json")
        invalid = ("/outside", "./jobs/setup.py", "jobs/setup.py/", "jobs//setup.py", "jobs/../setup.py")
        for contents in ("{", json.dumps(dict(first, id="other")), *(json.dumps(dict(first, paths=[p])) for p in invalid)):
            path.write_text(contents)
            with self.assertRaises(tests.Refused):
                tests.escapes(patterns=True)
        path.unlink()
        path.parent.rmdir()
        path.parent.write_text("misplaced file")
        with self.assertRaises(tests.Refused):
            tests.escapes(patterns=True)

    def test_handoff_uses_the_existing_diff_and_keeps_the_check_verdict(self):
        record = capture(self.root, owner="reader", next="Ask about the first real delivery")
        file = f"{escapes.FOLDER}/{record['id']}.json"
        result = tests.Said(0, 'ITL test evidence {"run":"r1","suites":[]}\ndefault tier: 1 passed', Path("log"))
        with (mock.patch("test_costs.changed_paths", return_value=[file]) as changed,
              mock.patch.object(changes, "tool", return_value=result)):
            check = changes.check(from_="base")
            changed.assert_called_once()
            self.assertEqual(check.code, 0)
            self.assertEqual(check.data["tests"]["run"], "r1")
            self.assertEqual(check.data["tests"]["related"], [record["id"]])
            self.assertIn(record["next"], "\n".join(check.lines))
            self.assertIn("guard health no linked guards", "\n".join(check.lines))
            (self.root / file).write_text("{")
            check = changes.check()
            self.assertEqual(check.code, 0)
            self.assertIn("lessons unavailable", "\n".join(check.lines))
            with mock.patch.object(changes, "tool", return_value=tests.Said(1, "failed", Path("log"))):
                self.assertEqual(changes.check().code, 1)

    @cost("tool")
    def test_two_independent_captures_survive_merge_numbering_and_replay_maintenance(self):
        # Two work trees and indexes on the same Git parent. No real run, shared record or counter.
        root = self.root / "line"
        root.mkdir()
        env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}

        def git(*args, tree=root):
            local = dict(env, GIT_DIR=str(root / ".git"), GIT_INDEX_FILE=str(self.root / (tree.name + ".index")))
            return subprocess.check_output(["git", "-C", str(root), "--work-tree=" + str(tree), "-c", "user.name=t",
                                            "-c", "user.email=t@example.invalid", *args], env=local, text=True).strip()

        git("init", "-q")
        vf = finding_numbers.PREFIX + "reader-example"
        page = root / finding_numbers.PAGE
        page.parent.mkdir()
        page.write_text(f"### {vf}: reader\n")
        git("add", ".")
        base = git("commit-tree", git("write-tree"), "-m", "fixture")
        heads, discoveries = [], []
        for name in ("a", "b"):
            tree = self.root / name
            tree.mkdir()
            git("read-tree", "--reset", "-u", base, tree=tree)
            row = capture(tree, vf=vf, paths=[f"{name}.py"], symptom=f"broken {name}", classification="escape")
            discoveries.append(row)
            git("add", ".", tree=tree)
            heads.append(git("commit-tree", git("write-tree", tree=tree), "-p", base, "-m", name))
        git("read-tree", "--reset", "-u", git("merge-tree", "--write-tree", *heads))
        with mock.patch.dict(os.environ, GIT_INDEX_FILE=str(self.root / "line.index")):
            number = finding_numbers.number(root, others=set())["numbered"][vf]
        expected = [dict(r, vf=number) for r in discoveries]
        folder = root / "replays/reads"
        folder.mkdir(parents=True)
        reader = SimpleNamespace(name="reads", folder=folder, answer=lambda x: "now",
                                 history=lambda: iter([("one", {}, "now")]))
        with mock.patch.object(replay, "ROOT", root):
            replay.save_made_up(reader, "first", "old answer", {}, "before")
            replay.accept(reader, "corrected")
        self.assertEqual(replay.right(next(iter(replay.cases(reader).values()))), "now")
        self.assertCountEqual(escapes.lookup(root, vf), expected)
        self.assertCountEqual(escapes.lookup(root, number), expected)


if __name__ == "__main__":
    unittest.main()
