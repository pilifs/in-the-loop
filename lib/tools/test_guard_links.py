"""Link checks use temporary source, inventory and replay data only."""
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import guard_links as links
import replay


class Links(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.key = "esc-" + "a" * 32
        self.folder = self.root / "replays/example"
        self.folder.mkdir(parents=True)
        (self.folder / "component.py").touch()
        self.path = self.folder / "pin.json"
        self.case = {"id": "first", "input": {"valid": True}, "answer": True}
        self.path.write_text(json.dumps(self.case))
        self.guard = {"selector": "replays/example/pin.json", "caseId": "first", "digest": replay.case_digest(self.case)}
        self.row = {"id": self.key, "guards": [self.guard]}

    def errors(self, **kwargs):
        return links.inspect(self.root, [self.row], **kwargs)[1]

    def test_a_weaker_input_an_accepted_answer_and_duplicate_ids_need_review(self):
        self.assertFalse(self.errors())
        for change in ({"input": {}}, {"now": {"answer": False, "why": "accept"}}, {"id": "renamed"}):
            self.path.write_text(json.dumps({**self.case, **change}))
            self.assertTrue(self.errors())
        self.path.write_text(json.dumps(self.case))
        (self.folder / "second.json").write_text(self.path.read_text())
        self.assertTrue(self.errors())
        self.path.rename(self.folder / "known.json")
        self.guard["selector"] = "replays/example/known.json"
        self.assertTrue(self.errors())

    def test_replacement_and_reopened_gap_are_explicit_and_a_new_digest_needs_new_evidence(self):
        self.assertTrue(links.changes(self.row, {}))
        self.assertFalse(links.changes(self.row, dict(gap="lost", owner="reviewer", next="rebuild", settledBy="fail then pass")))
        replacement = {"selector": "test_reader.py::Test.test_pin", "replaces": self.guard["selector"]}
        self.assertFalse(links.changes(self.row, {"guards": [replacement]}))
        new = dict(self.guard, digest="c" * 64, reason="smaller record")
        self.assertTrue(links.changes(self.row, {"guards": [new]}))
        new["demonstration"] = dict(kind="reconstruction", evidence="new.md", digest=new["digest"])
        self.assertFalse(links.changes(self.row, {"guards": [new]}))
        self.guard["demonstration"] = dict(new["demonstration"])
        self.assertTrue(links.changes(self.row, {"guards": [new]}))

    def test_test_names_must_agree_in_source_inventory_and_both_directions(self):
        for lang, file, name, text in (
            ("python", "test_read.py", "Test.test_pin",
             f"class Test(unittest.TestCase):\n    # guards: {self.key}\n    def test_pin(self): pass\n"),
            ("rust", "lib/tests/reader.rs", "pin::test_pin",
             f"mod pin {{\n// guards: {self.key}\n#[test]\nfn test_pin() {{}}\n}}\n"),
        ):
            path = self.root / file
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(text)
            inv = {lang: [dict(file=file, name=name, tier="unit")]}
            self.row["guards"] = [{"selector": file + "::" + name}]
            self.assertFalse(self.errors(inventory=inv))
            self.assertTrue(links.inspect(self.root, [], [file], inv)[1])
            for bad in (text.replace("test_pin", "test_renamed"), text.replace(self.key, "esc-" + "f" * 32)):
                path.write_text(bad)
                self.assertTrue(self.errors(inventory=inv))
            path.write_text(text)
            inv[lang].clear()
            self.assertTrue(self.errors(inventory=inv))

    def test_again_keeps_a_link_after_accept_removes_now(self):
        record = self.root / links.escapes.FOLDER / (self.key + ".json")
        record.parent.mkdir(parents=True)
        record.write_text(json.dumps(self.row))
        self.path.write_text(json.dumps(dict(self.case, now={"answer": False, "why": "earlier"})))
        component = SimpleNamespace(name="example", folder=self.folder, WATCH=[], answer=lambda _: True,
                                    history=lambda: iter([("first", {}, True)]))
        with (patch.object(replay, "ROOT", self.root), patch.object(replay, "changes", return_value=[])):
            replay.accept(component, "back to recorded")
            self.assertEqual(json.loads(self.path.read_text()), self.case)
            replay.save(component, again=True)
        self.assertEqual(json.loads(self.path.read_text()), self.case)


if __name__ == "__main__":
    unittest.main()
