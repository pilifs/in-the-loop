"""Both loops through the catalog and through their own launcher. The records are the public ones of this checkout."""
from contextlib import redirect_stderr, redirect_stdout
import importlib
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import plugin_review as host
import run_review
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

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

    def saved_list(self):
        # A standalone list imports only the two declared files and its host. Exclude unrelated test modules.
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name, "saved.json")
        files = ["projects/run_review.py", "projects/pelican-swarm-benchmark/runs/pelican_runs.py"]
        with patch.object(host.itl_plugins, "loaded", return_value=files):
            text, _, code = self.through("--project", "pelican", "--set", "page_size=2", "--record", "list")
        self.assertEqual(code, 0)
        path.write_text(text)
        return path, json.loads(text)

    def test_the_catalog_pins_the_reader_instead_of_its_forwarder(self):
        _, call = self.saved_list()
        report = json.loads(self.through("--project", "pelican", "--set", "page_size=2", "--selection")[0])
        self.assertEqual(call["selection"], report)
        self.assertEqual(call["code"], [])
        self.assertEqual(report["settings"]["page_size"]["source"], "invocation")
        self.assertEqual(report["manifest"]["path"], "projects/pelican-swarm-benchmark/runs/component.toml")
        self.assertEqual([row["path"] for row in report["code"]],
                         ["projects/run_review.py", "projects/pelican-swarm-benchmark/runs/pelican_runs.py"])
        java = json.loads(self.through("--project", "java", "--selection")[0])
        # A call saved before the move names these contracts in loops/.
        contracts = [java["contract"], *(row["contract"] for row in java["dependencies"])]
        self.assertEqual([row["path"] for row in contracts],
                         [host.MOVED[f"loops/{name}.toml"] for name in ("loop-review", "review-types", "queue-history")])
        self.assertEqual([Path(row["path"]).name for row in java["code"]], ["run_review.py", "java_runs.py", "sweeps.py", "queue_reader.py"])

    # guards: esc-5d6b0e548f094f768a0948c019df1dcd
    def test_old_and_current_pins_use_the_saved_settings(self):
        path, call = self.saved_list()
        report = call["selection"]
        for folder, shared in (("projects", "projects"), ("projects", "loops"), ("loops", "loops")):
            report["manifest"]["path"] = f"{folder}/pelican-swarm-benchmark/runs/component.toml"
            report["code"][1]["path"] = f"{folder}/pelican-swarm-benchmark/runs/pelican_runs.py"
            report["code"][0]["path"] = f"{shared}/run_review.py"
            report["contract"]["path"] = f"{shared}/loop-review.toml"
            report["dependencies"][0]["contract"]["path"] = f"{shared}/review-types.toml"
            path.write_text(json.dumps(call))
            found, _, code = self.through("--inspect", str(path))
            self.assertEqual((code, json.loads(found)["gaps"]), (0, []))
            text, _, code = self.through("--replay", str(path))
            self.assertEqual(code, 0)
            self.assertIn("2 of 3 entries", text)
            again, notes, code = self.through("--set", "page_size=2", "--compare", str(path))
            self.assertEqual((again, code), (text, 0))
            self.assertEqual(notes, "Answer · the same as the recorded one\n")

    @cost("tool")
    def test_both_start_commands_give_the_same_answer_from_any_folder(self):
        with TemporaryDirectory() as elsewhere:
            said = [subprocess.run([sys.executable, "-ISB", str(ROOT / top / "pelican-swarm-benchmark/runs/review.py"), "compare",
                                    "cover-only", "cover-and-title", "--json"], cwd=elsewhere, capture_output=True,
                                   stdin=subprocess.DEVNULL, timeout=10) for top in ("loops", "projects")]
        self.assertEqual([one.returncode for one in said], [0, 0], said[0].stderr + said[1].stderr)
        self.assertEqual(said[0].stdout, said[1].stdout)
        self.assertTrue(json.loads(said[0].stdout)["comparison"]["complete"])

    def check_names(self, *start):
        # The first import decides which file is loaded, so each start needs a process of its own.
        code = """
import importlib, sys
from pathlib import Path
root, folder, *order = sys.argv[1:]
sys.path[:0] = [str(Path(root, folder)), root]
for name in ("run_review", "run_html", "review_cases", "plugin_review"):
    first, *rest = [importlib.import_module(prefix + name) for prefix in order]
    assert all(module is first for module in rest) and Path(first.__file__) == Path(root, "projects", name + ".py"), name
from plugin_review import ADAPTERS, OWN, itl_plugins, run_review
for adapter in ADAPTERS.values():
    adapter.load()
    assert sys.modules[adapter.module].Card is run_review.Card, adapter.module
# A saved call never counts the application itself as code of the answer.
assert not {"projects/__init__.py", "projects/plugin_review.py"} & (set(itl_plugins.loaded(Path(root))) - OWN)
"""
        child = subprocess.run([sys.executable, "-ISB", "-c", code, str(ROOT), *start], capture_output=True, text=True,
                               stdin=subprocess.DEVNULL, timeout=5)
        self.assertEqual((child.returncode, child.stderr), (0, ""), start)

    @cost("tool")
    def test_old_and_current_names_are_one_module(self):
        self.check_names("loops", "", "loops.", "projects.")

    @cost("tool")
    def test_project_flat_imports_keep_the_shared_types(self):
        self.check_names("projects", "", "projects.", "loops.")

    @cost("tool")
    def test_package_imports_keep_the_shared_types(self):
        self.check_names(".", "projects.", "loops.", "")

    @cost("tool")
    def test_the_old_command_answers_like_the_current_one(self):
        args = ("--project", "pelican", "--selection")
        old = subprocess.run([sys.executable, "-ISB", str(ROOT / "loops/plugin_review.py"), *args],
                             capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=5)
        self.assertEqual((old.stdout, old.stderr, old.returncode), self.through(*args))
        self.assertEqual(json.loads(old.stdout)["id"], "pelican.run-review")

    def test_mapping_an_old_location_never_waives_its_digest(self):
        path, call = self.saved_list()
        report = call["selection"]
        for pin in (report["manifest"], *report["code"], report["contract"], report["dependencies"][0]["contract"]):
            original = pin.copy()
            pin.update(path=pin["path"].replace("projects/", "loops/"), sha256="0" * 64)
            path.write_text(json.dumps(call))
            with patch.object(host.Adapter, "load", side_effect=AssertionError("loaded")):
                found, _, code = self.through("--inspect", str(path))
                self.assertEqual((code, json.loads(found)["gaps"][0]["name"]), (1, pin["path"]))
                self.assertEqual(self.through("--replay", str(path))[::2], ("", 2))
            pin.update(original)

    def test_only_comparison_accepts_an_override(self):
        path, _ = self.saved_list()
        self.assertIn("no other choice", self.through("--project", "java", "--replay", str(path))[1])
        self.assertIn("brings its own request", self.through("--replay", str(path), "list")[1])
        again, notes, _ = self.through("--set", "page_size=1", "--compare", str(path))
        self.assertIn("1 of 3 entries", again)
        self.assertEqual(notes, "Changed · setting page_size · 2 → 1\nAnswer · different from the recorded one\n")
        self.assertIn("Answer · the same as", self.through("--set", "page_size=2", "--compare", str(path))[1])

    def test_replay_requires_a_call_and_its_matching_answer(self):
        path, call = self.saved_list()
        for saved, reason in ((call["selection"], "only the choice was saved"), (dict(call, result="0"), "gave another answer")):
            path.write_text(json.dumps(saved))
            text, message, code = self.through("--replay", str(path))
            self.assertEqual((text, code), ("", 2))
            self.assertIn(reason, message)

    def test_saved_requests_cannot_write_or_replace_the_command(self):
        path, call = self.saved_list()
        for request in (["browse", str(path.with_name("page.html"))], [], "list", [1]):
            path.write_text(json.dumps(dict(call, request=request)))
            for how in ("--inspect", "--replay", "--compare"):
                text, message, code = self.through(how, str(path))
                self.assertEqual((text, code), ("", 2))
                self.assertIn("is not list, show or compare", message)
        self.assertEqual(list(path.parent.iterdir()), [path])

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
