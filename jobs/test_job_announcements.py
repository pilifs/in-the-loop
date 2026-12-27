"""Announcement only. The Git trees contain invented files and no runnable job."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "jobs"), str(ROOT / "lib/tools")]
from cost_tier import cost  # noqa: E402
from factory.briefs import queue_keeping  # noqa: E402
from factory.landing import writer_commit, writer_workspace  # noqa: E402
from factory.older import sync  # noqa: E402
from factory.older.sync_commands import commit  # noqa: E402
import pipeline  # noqa: E402


class Announcements(unittest.TestCase):
    def setUp(self):
        self.top = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.root = self.top / "repo"
        self.root.mkdir()
        self.enterContext(patch.object(pipeline, "ROOT", self.root))
        self.enterContext(patch.object(sync, "REPO", self.root))

    def run_in_repo(self, *args, data=None):
        return subprocess.run(args, cwd=self.root, input=data, capture_output=True, check=True, text=True).stdout.strip()

    def history(self):
        """The line already has old and common. The other parent also has common, and adds flat and dated."""
        self.run_in_repo("git", "init", "-q")
        records = []

        def tree(name, parents, paths):
            mark = len(records) + 1
            entry = f"commit refs/heads/{name}\nmark :{mark}\ncommitter Test <test@example.invalid> 1 +0000\ndata {len(name)}\n{name}\n"
            if parents:
                entry += f"from :{parents[0]}\n" + "".join(f"merge :{p}\n" for p in parents[1:])
            for path, text in paths.items():
                entry += f"M 100644 inline {path}\ndata {len(text)}\n{text}\n"
            records.append(entry + "\n")
            return mark

        path = pipeline.layout.job_rel
        base = tree("base", [], {"readme": "base", path("initial"): "{}"})
        line = tree("line", [base], {path("old"): "{}", path("common"): "{}"})
        docs = tree("docs", [base], {"guide": "text"})
        incoming = {path("flat"): "{}", path("20261227-dated", "shards"): "{}"}
        side = tree("side", [base], {**incoming, path("common"): "{}"})
        tree("land", [line, side], incoming)
        tree("octopus", [line, docs, side], {**incoming, "guide": "text"})
        tree("no-jobs", [line, docs], {"guide": "text"})
        duplicates = {path("common", "shards"): "{}", path("flat", "shards"): "{}"}
        copies = tree("copies", [side], duplicates)
        tree("duplicates", [line, copies], {**incoming, **duplicates})
        tree("latest", [line], {path("old"): '{"changed":true}'})
        self.run_in_repo("git", "fast-import", "--quiet", data="".join(records) + "done\n")
        self.run_in_repo("git", "symbolic-ref", "HEAD", "refs/heads/latest")
        self.run_in_repo("git", "read-tree", "--reset", "-u", "HEAD")

    # guards: esc-a9e41d9598d247f9a7e3d9f5d01d3159
    @cost("tool")
    def test_compare_merges_only_to_the_line_and_count_each_new_id_once(self):
        self.history()
        self.assertEqual(pipeline.announced_jobs("side"), ["20261227-dated", "common", "flat"])
        self.assertEqual(pipeline.announced_jobs(), ["old"])  # ordinary modification
        self.assertEqual(pipeline.announced_jobs("no-jobs"), [])
        for name in ("land", "octopus", "duplicates"):
            with self.subTest(name):
                self.assertEqual(pipeline.announced_jobs(name), ["20261227-dated", "flat"])

    # guards: esc-4b1af724bf2c4d84861168bd93d84250
    @cost("tool")
    def test_a_range_cannot_announce_part_of_a_comparison(self):
        self.history()
        self.assertEqual(pipeline.announced_jobs("base..side"), [])
        self.assertEqual(pipeline.announced_jobs("side"), ["20261227-dated", "common", "flat"])

    # guards: esc-5c25b7daf0f04e03901f41b19d60fac3
    @cost("tool")
    def test_an_initial_job_is_new_to_the_empty_line(self):
        self.history()
        self.assertEqual(pipeline.announced_jobs("base"), ["initial"])
        self.assertEqual(pipeline.announced_jobs("docs"), [])

    def direct(self, branch):
        """Capture the helper's CLI and run it against a private state folder without any runner lookup."""
        rev = self.run_in_repo("git", "rev-parse", branch)
        change = self.run_in_repo("jj", "log", "--ignore-working-copy", "--no-graph", "-r", rev, "-T", "change_id")
        calls, run = [], subprocess.run

        def intercept(argv, **options):
            if argv[:2] == [sys.executable, str(self.root / "jobs/pipeline.py")]:
                calls.append(argv[2:])
                return subprocess.CompletedProcess(argv, 0, "recorded", "")
            return run(argv, **options)

        with patch.object(sync.subprocess, "run", intercept), redirect_stdout(io.StringIO()):
            sync.nudge_queue(change)
        return calls

    # guards: esc-a9e41d9598d247f9a7e3d9f5d01d3159 esc-926768f0bb184940b8b1e2370eb49389
    @cost("tool")
    def test_direct_nudge_follows_the_named_change_even_after_the_checkout_moves(self):
        self.history()
        self.run_in_repo("jj", "git", "init", "--colocate")
        (self.root / "jobs").mkdir()
        (self.root / "jobs/pipeline.py").touch()
        self.assertEqual(self.direct("no-jobs"), [])
        for branch, expected in (("side", ["20261227-dated", "common", "flat"]), ("land", ["20261227-dated", "flat"])):
            with self.subTest(branch):
                calls = self.direct(branch)
                self.assertEqual(len(calls), 1)
                state = self.top / branch
                with patch.object(pipeline, "runner_pid", return_value=None), patch.object(pipeline, "runner_elsewhere", return_value=None), \
                        patch.object(pipeline, "machine_config", return_value=None), redirect_stdout(io.StringIO()):
                    self.assertEqual(pipeline.main([*calls[0], "--state-dir", str(state)]), 0)
                rows = pipeline.job_times.by_job(state / pipeline.job_times.LOCAL)
                self.assertEqual(sorted(rows), expected)
                for events in rows.values():
                    self.assertEqual([e["event"] for e in events], ["announced"])

    # guards: esc-62b5e82c00ec4a54b047d4e7f217c508
    def test_the_guide_distinguishes_writer_return_from_keeper_nudge(self):
        services = SimpleNamespace(repo=SimpleNamespace(REPO=self.root, only_paths=lambda args: (None, args),
                                                       commit_message=lambda args: "Queue invented work"),
                                   operations=SimpleNamespace(nudge_queue=Mock()))
        authority = SimpleNamespace(directory=self.root / ".git/writer")
        with patch.object(writer_workspace, "configured", return_value=authority), patch.object(writer_commit, "commit", return_value=0) as writer:
            self.assertEqual(commit.run(services, ["-m", "Queue invented work"]), 0)
        writer.assert_called_once()
        services.operations.nudge_queue.assert_not_called()
        with patch.object(queue_keeping, "nudge", return_value="fixture") as nudge, patch.object(queue_keeping, "_write_watch_runner"):
            queue_keeping.ensure_runner(self.root, dict(runner=dict(atWork=True), jobs=[dict(id="flat", state="queued")]))
        nudge.assert_called_once_with(self.root)
        section = (ROOT / "verification/README.md").read_text().split("**Who learns of a new job, and when.**")[1].split("\n## ")[0]
        self.assertIn("writer_commit.py", section)
        self.assertIn("queue_keeping.py", section)
        schema = json.loads((ROOT / "jobs/schema/result.schema.json").read_text())
        timing = schema["properties"]["timing"]["properties"]["queue"]["properties"]
        self.assertIn("keeper", timing["announcedAt"]["description"])


if __name__ == "__main__":
    unittest.main()
