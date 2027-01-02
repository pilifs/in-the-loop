"""Link checks use temporary source, inventory and replay data only."""
import contextlib
import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks import guard_links as links, replay, run_evidence  # noqa: E402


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
        gap = dict(gap="lost", owner="reviewer", next="rebuild", settledBy="fail then pass")
        self.assertFalse(links.changes(self.row, gap))
        self.assertTrue(links.changes({**self.row, **gap}, gap))
        replacement = {"selector": "test_reader.py::Test.test_pin", "replaces": self.guard["selector"],
                       "reason": "check in process", "demonstration": dict(kind="historical", evidence="check.md")}
        self.assertFalse(links.changes(self.row, {"guards": [replacement]}))
        self.assertTrue(links.changes({"guards": [self.guard, replacement]}, {"guards": [replacement]}))
        renamed = dict(replacement, selector="replays/example/new.json", digest="b" * 64)
        self.assertTrue(links.changes(self.row, {"guards": [renamed]}))
        new = dict(self.guard, digest="c" * 64, reason="smaller record")
        self.assertTrue(links.changes(self.row, {"guards": [new]}))
        new["demonstration"] = dict(kind="reconstruction", evidence="new.md", digest=new["digest"])
        self.assertFalse(links.changes(self.row, {"guards": [new]}))
        self.guard["demonstration"] = dict(new["demonstration"])
        self.assertTrue(links.changes(self.row, {"guards": [new]}))

    # guards: esc-2900aca33e374ebea38717eab081288b
    def test_bad_discrimination_metadata_is_a_diagnostic(self):
        new = dict(self.guard, digest="e" * 64, reason=None, demonstration="bad")
        self.assertTrue(links.changes(self.row, {"guards": [new]}))
        self.row["guards"] = [dict(self.guard, demonstration="bad")]
        self.assertIn("invalid guard demonstration", self.errors()[0])
        self.assertFalse(links.demonstrated({"demonstration": "bad"}))
        self.row["guards"] = [self.guard]
        self.assertFalse(self.errors())

    # guards: esc-2369c343bcf84921a16a46c36e3ac221
    def test_test_names_must_agree_in_source_inventory_and_both_directions(self):
        for lang, file, name, text in (
            ("python", "test_read.py", "Test.test_pin",
             f"class Test(unittest.TestCase):\n    # guards: {self.key}\n    def test_pin(self): pass\n"),
            ("rust", "lib/tests/reader.rs", "pin::test_pin",
             f'mod pin {{\n// guards: {self.key}\n/// Check the pin\n#[test]\n#[ignore =\n "mentions #[test]"]\nfn test_pin() {{}}\n}}\n'),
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

    def test_saved_outcomes_come_from_one_call_each_and_store_no_answer_or_exception_text(self):
        def refuse(_):
            (self.root / "forbidden").write_text("private")

        def late(_):
            raise TimeoutError("private")

        for ask, status in ((lambda _: True, "matched"), (lambda _: False, "mismatch"), (refuse, "refused"), (late, "timed out")):
            seen = []
            component = SimpleNamespace(name="example", folder=self.folder, broken=None,
                                        answer=lambda x: seen.append(x) or ask(x))
            data = []
            with patch.object(replay, "components", return_value=[component]), patch.object(replay, "ROOT", self.root):
                _, loaded = replay.run(outcomes=data)
            self.assertTrue(loaded)
            self.assertEqual(seen, [self.case["input"]])
            self.assertEqual(data, [dict(component="example", file=self.path.name, id="first",
                                         digest=self.guard["digest"], status=status)])

    def test_no_selection_still_checks_links_and_only_link_or_replay_edits_need_the_saved_pass(self):
        from build.checks import test_costs as tc
        doc = self.root / "inventory.json"
        doc.write_text('{"python":[],"rust":[]}')
        with (patch.object(tc, "ROOT", self.root), patch.object(tc, "selected_runs", return_value=[]),
              patch.object(tc.quick_tests, "times", return_value={}), patch.object(tc.subprocess, "Popen") as launch):
            for file, expected in [("", False), (tc.INVENTORY_PATH, False), ("verification/findings.md", False),
                                   ("replays/example/pin.json", True), (links.escapes.FOLDER + "/one.json", True)]:
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(tc.run_tier("default", doc, self.root, changed=[file] if file else [], dry_run=True), 0)
                self.assertEqual("replay.py run" in out.getvalue(), expected)
                self.assertNotIn("--history", out.getvalue())
            launch.assert_not_called()

    def test_dry_run_checks_removed_links_against_both_merge_parents_before_selection(self):
        import git_objects
        from build.checks import test_costs as tc
        parents = ["a" * 40, "b" * 40]
        file = links.escapes.FOLDER + "/" + self.key + ".json"
        previous = {(parents[0], file): None, (parents[1], file): json.dumps(self.row).encode()}
        current = dict(self.row, guards=[], stage="review", paths=["reader.py"], evidence="case.md",
                       next="repeat", symptom="wrong")
        path = self.root / file
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(current))
        log = SimpleNamespace(returncode=0, stdout="\n".join(parents))
        with (patch.object(tc, "ROOT", self.root), patch.object(tc, "changed_paths", return_value=[file]),
              patch.object(tc, "parents_of", return_value=parents), patch.object(tc, "join_kill_order"),
              patch.object(tc, "run_tier") as start, patch.object(tc.subprocess, "run", return_value=log),
              patch.object(git_objects, "tree_files", return_value=previous) as prior):
            for removed in (False, True):
                if removed:
                    path.unlink()
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(tc.main(["run", "--changed", "--dry-run"]), 1)
                self.assertIn("Guard metadata", output.getvalue())
                self.assertCountEqual(prior.call_args.args[2], list(previous))
            start.assert_not_called()

    def test_a_missing_private_result_cannot_be_certified_from_console_text(self):
        run = object.__new__(run_evidence.Run)
        run.doc = {"replays": "replays: 1 saved cases agree"}
        evidence = self.root / "outcomes.json"
        run.saved_replays(evidence, 0)
        self.assertFalse(run.doc["replaySummary"]["complete"])
        evidence.write_text(json.dumps(dict(schema="saved-replays/v1", complete=True, history="incomplete",
                                            cases=[{"status": "mismatch"}])))
        run.saved_replays(evidence, 0)
        self.assertEqual(run.doc["replaySummary"], dict(complete=True, history="incomplete", counts={"mismatch": 1}))


if __name__ == "__main__":
    unittest.main()
