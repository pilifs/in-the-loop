"""Both loops through the catalog and through their own launcher. The records are the public ones of this checkout."""
from contextlib import redirect_stderr, redirect_stdout
import importlib
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import plugin_review as host
import run_review

ROOT = host.ROOT


def outcome(call, *args):
    """What a reader sees: text, message and exit code. The program's own name is left out of the message."""
    with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
        try:
            code = call(*args) or 0
        except SystemExit as exc:
            code = exc.code
    return out.getvalue(), err.getvalue().rpartition("error: ")[2], code


class PluginReview(unittest.TestCase):
    def direct(self, provider, *argv):
        adapter = host.ADAPTERS[provider]
        operations = adapter.load()
        return outcome(lambda: run_review.main(ROOT, adapter.loop, operations["catalog"], operations["compare"],
                                               adapter.featured, argv))

    def through(self, *argv):
        return outcome(host.main, argv)

    def test_both_routes_give_the_same_answer_and_the_same_refusal(self):
        for project, requests in (
                ("pelican", (["list"], ["list", "--all", "--json"], ["show", "report:bicycle", "--json"], ["show", "absent"],
                             ["compare", "cover-only", "cover-and-title", "--json"], ["compare", "cover-only", "absent", "--json"],
                             ["compare", "cover-only", "cover-only"])),
                ("java", (["compare", "proof-backlog-sweep-2", "proof-backlog-sweep-3", "--json"],
                          ["compare", "proof-backlog-sweep-2", "absent"]))):
            for argv in requests:
                with self.subTest(project=project, argv=argv):
                    old = self.direct(f"{project}.run-review", *argv)
                    self.assertEqual(self.through("--project", project, *argv), old)
                    self.assertTrue(old[0] or old[2])

    def test_a_setting_changes_only_the_length_of_a_plain_list(self):
        short, _, _ = self.through("--project", "pelican", "--set", "page_size=1", "list")
        self.assertIn("1 of 3 entries", short)
        self.assertIn("3 of 3 entries", self.through("--project", "pelican", "list")[0])
        self.assertIn("3 of 3 entries", self.through("--project", "pelican", "--set", "page_size=1", "list", "--all")[0])

    def test_a_saved_selection_is_replayed_with_its_own_settings(self):
        saved = self.through("--project", "pelican", "--set", "page_size=2", "--selection")[0]
        report = json.loads(saved)
        self.assertEqual(report["settings"]["page_size"]["source"], "invocation")
        self.assertEqual([row["path"] for row in report["code"]],
                         ["loops/run_review.py", "loops/pelican-swarm-benchmark/runs/pelican_runs.py"])
        java = json.loads(self.through("--project", "java", "--selection")[0])
        self.assertEqual([Path(row["path"]).name for row in java["code"]], ["run_review.py", "java_runs.py", "sweeps.py", "queue_reader.py"])
        call = self.through("--project", "pelican", "--set", "page_size=2", "--record", "list")[0]
        self.assertEqual(json.loads(call)["selection"], report)
        with TemporaryDirectory() as folder:
            path = Path(folder, "saved.json")
            path.write_text(call)
            self.assertIn("2 of 3 entries", self.through("--replay", str(path))[0])
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                self.assertEqual([host.main([how, str(path)]) for how in ("--inspect", "--replay", "--compare")], [0, 0, 0])
            self.assertEqual(json.loads(self.through("--inspect", str(path))[0])["gaps"], [])
            self.assertIn("no other choice", self.through("--project", "java", "--replay", str(path))[1])
            self.assertIn("brings its own request", self.through("--replay", str(path), "list")[1])
            again, notes, _ = self.through("--set", "page_size=1", "--compare", str(path))
            self.assertIn("1 of 3 entries", again)
            self.assertEqual(notes, "Changed · setting page_size · 2 → 1\nAnswer · different from the recorded one\n")
            self.assertIn("Answer · the same as", self.through("--set", "page_size=2", "--compare", str(path))[1])
            path.write_text(saved)  # the choice alone explains, and proves no answer
            text, message, code = self.through("--replay", str(path))
            self.assertEqual((text, code), ("", 2))
            self.assertIn("only the choice was saved", message)
            for request in (["browse", str(Path(folder, "page.html"))], [], "list", [1]):
                path.write_text(json.dumps(dict(json.loads(call), request=request)))
                for how in ("--inspect", "--replay", "--compare"):
                    text, message, code = self.through(how, str(path))
                    self.assertEqual((text, code), ("", 2))
                    self.assertIn("is not list, show or compare", message)
            self.assertEqual([entry.name for entry in Path(folder).iterdir()], ["saved.json"])
            path.write_text(json.dumps(dict(json.loads(call), result="0")))
            text, message, code = self.through("--replay", str(path))
            self.assertEqual((text, code), ("", 2))
            self.assertIn("gave another answer", message)

    def test_a_saved_comparison_of_java_runs_is_repeated_or_refused_before_its_adapter_loads(self):
        argv = ["compare", "proof-backlog-sweep-2", "proof-backlog-sweep-3", "--json"]
        call = json.loads(self.through("--project", "java", "--record", *argv)[0])
        self.assertEqual(len(call["inputs"]), 3)
        with TemporaryDirectory() as folder:
            path = Path(folder, "saved.json")
            path.write_text(json.dumps(call))
            self.assertEqual(self.through("--replay", str(path))[0], self.direct("java.run-review", *argv)[0])
            name = next(iter(call["inputs"]))
            path.write_text(json.dumps(dict(call, inputs=dict(call["inputs"], **{name: "0" * 64}))))
            with patch.object(host.Adapter, "load", side_effect=AssertionError("loaded")):
                found, _, code = self.through("--inspect", str(path))
                self.assertEqual((code, json.loads(found)["gaps"][0]["name"]), (1, name))
                for how in ("--replay", "--compare"):
                    text, message, code = self.through(how, str(path))
                    self.assertEqual((text, message, code), ("", f"Gap · {name} has changed since this call was recorded\n", 2))

    def test_the_reader_notes_everything_it_looked_at_and_what_was_missing(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "runs").mkdir()
            (root / "runs/a.md").write_text("one")
            with run_review.observed() as seen:
                self.assertIsNone(run_review.read(root, "runs/a.md", "report", expected="0" * 64))
                self.assertIsNone(run_review.read(root, "runs/b.md", "report"))
                self.assertEqual(run_review.files(root, "runs"), ["a.md"])
                self.assertEqual(run_review.directories(root, "runs"), [])
                self.assertTrue(run_review.regular(root, "runs/a.md"))
            self.assertEqual(list(seen), ["file:runs/a.md", "file:runs/b.md", "files:runs", "folders:runs", "regular:runs/a.md"])
            self.assertIsNone(seen["file:runs/b.md"])

            def differing():
                return [name for name in seen if run_review.identity(root, name) != seen[name]]
            self.assertEqual(differing(), [])
            (root / "runs/b.md").write_text("two")
            self.assertEqual(differing(), ["file:runs/b.md", "files:runs"])
            (root / "runs/a.md").write_text("changed")
            self.assertEqual(differing(), ["file:runs/a.md", "file:runs/b.md", "files:runs"])
            (root / "runs/a.md").unlink()
            (root / "runs/c").mkdir()
            self.assertEqual(differing(), list(seen))
            self.assertIsNone(run_review.identity(root, "other:runs"))
            with self.assertRaisesRegex(ValueError, "changed during this review"), run_review.observed():
                run_review.read(root, "runs/b.md", "report")
                (root / "runs/b.md").write_text("three")
                run_review.read(root, "runs/b.md", "report")
            self.assertEqual(run_review.read(root, "runs/b.md", "report")[1], b"three")

    def test_an_unbound_project_is_refused_before_a_reader_is_loaded(self):
        text, message, code = self.through("--project", "absent", "list")
        self.assertEqual((text, code), ("", 2))
        self.assertIn("no project absent", message)
        self.assertIn("is not bound", self.through("list")[1])

    def test_the_help_text_names_two_ids_that_exist(self):
        sweeps = importlib.import_module("sweeps") if host.ADAPTERS["java.run-review"].load() else None
        self.assertEqual(host.ADAPTERS["java.run-review"].featured, (sweeps.EARLIER, sweeps.FOLLOWUP))


if __name__ == "__main__":
    unittest.main()
