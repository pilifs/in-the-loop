"""Both loops through the catalog and through their own launcher. The records are the public ones of this checkout."""
from contextlib import redirect_stderr, redirect_stdout
import importlib
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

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
        with TemporaryDirectory() as folder:
            path = Path(folder, "saved.json")
            path.write_text(saved)
            self.assertIn("2 of 3 entries", self.through("--replay", str(path), "list")[0])
            self.assertEqual(self.through("--replay", str(path), "--selection")[0], saved)
            self.assertIn("no other choice", self.through("--replay", str(path), "--project", "java", "list")[1])
            for bad in ({}, {"page_size": {"value": "2"}}, {"page_size": {"value": True}}, {"page_size": {"value": 0}}):
                path.write_text(json.dumps(dict(report, settings=bad)))
                _, message, code = self.through("--replay", str(path), "list")
                self.assertEqual(code, 2)
                self.assertIn("invalid page_size", message)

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
