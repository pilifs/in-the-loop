"""Recover the inventory from invented commits. Only the oracle materializes files, under scratch."""
from collections import Counter
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "jobs"), str(ROOT / "llm-dlc/tools"), str(ROOT / "lib/tools")]
from cost_tier import cost
import git_objects
import script_inventory as inventory
import writer_projections


class ReadOnly:
    """Only the two read operations used by the existing projection."""
    def __init__(self, root):
        self.root = root

    def command(self, *args):
        if args[0] not in ("grep", "ls-tree") and args[:2] != ("--literal-pathspecs", "ls-tree"):
            raise AssertionError("unexpected writer operation")
        return git_objects.git(self.root, *args)

    def call(self, *args):
        result = self.command(*args)
        result.check_returncode()
        return result.stdout


class CandidateNames(unittest.TestCase):
    def test_split_or_oversized_patterns_keep_the_original_arguments(self):
        for bases in (["a\nb", "z"], [str(i) + "é" * 100 for i in range(330)]):
            expected = ["-F", "-z"]
            for base in bases:
                expected.extend(("-e", base))
            self.assertEqual(writer_projections._script_patterns(bases), expected)

    def test_failed_or_interrupted_search_cannot_render_an_empty_inventory(self):
        reader = Mock()
        tree = (["verification/demo/tool.py"], {"jobs/script_inventory.py"})
        with patch.object(writer_projections, "_tree_entries", return_value=tree):
            for status in (2, -15):
                reader.command.return_value = subprocess.CompletedProcess([], status, b"partial")
                with self.assertRaisesRegex(writer_projections.WriterError, "script callers"):
                    writer_projections.script_outputs(reader, "rev", None)
            reader.command.side_effect = subprocess.TimeoutExpired("git", 1)
            with self.assertRaises(subprocess.TimeoutExpired):
                writer_projections.script_outputs(reader, "rev", None)
        self.assertEqual(reader.command.call_count, 3)

    def test_missing_inventory_no_scripts_and_no_matches_remain_distinct(self):
        reader = Mock()
        reader.command.return_value = subprocess.CompletedProcess([], 1, b"")
        marker = {"jobs/script_inventory.py"}
        with patch.object(writer_projections, "_tree_entries") as listing, \
                patch("factory.landing.writer_outputs.materialize"), tempfile.TemporaryDirectory() as tmp:
            def rows(entries):
                listing.return_value = entries, marker
                files = writer_projections.script_outputs(reader, "rev", Path(tmp))
                return json.loads(files["verification/scripts.json"])["scripts"]

            listing.return_value = [], set()
            self.assertIsNone(writer_projections.script_outputs(reader, "rev", Path(tmp)))
            self.assertEqual(rows([]), [])
            reader.command.assert_not_called()
            row, = rows(["verification/demo/tool.py"])
            self.assertEqual(row["pages"], [])
            reader.command.assert_called_once()

    def test_overlaps_and_unusual_executables_keep_the_same_matches(self):
        names = ["verification/demo/" + s for s in ("aa.py", "a.py", "a.py.py", "+x", "y", "piñata.sh")]
        matches = inventory._base_candidates(names)
        for text, expected in (("demo/aa.py", {"aa.py"}), ("aa.py.py a.py.py", {"aa.py", "y", "a.py.py"}),
                               ("x +x yy", {"+x", "y"}), ("demo/piñata.sh", {"piñata.sh"}), ("", set())):
            self.assertEqual(matches(text), expected)
            self.assertEqual(inventory._text_callers(names, [("a.md", "pages", text, matches(text))]),
                             inventory._text_callers(names, [("a.md", "pages", text, None)]))


class ResultInputs(unittest.TestCase):
    def jobs(self, path, data):
        def read(paths):
            return ((name, data) for name in paths)
        return inventory._pinned_jobs(read, [path], [])

    def test_other_index_names_are_never_read(self):
        def read(paths):
            self.assertEqual(paths, [])
            return ()

        folders = ("job", "job/outputs", "undated/job/outputs/tool", "2026/12/27/20261227-run/outputs",
                   "2026/12/27/20261226-wrong/outputs", "undated/20261227-dated/outputs",
                   "2026", "2026/12", "2026/00/27", "2026/12/32", "2026/99/99", "day")
        paths = [f"verification/results/{folder}/index.json" for folder in folders]
        self.assertEqual(inventory._pinned_jobs(read, paths, []), {})
        self.assertFalse(any(map(inventory._job_input, paths)))

    def test_real_indexes_and_jobs_stay_strict(self):
        for folder in ("", "2026/12/27/", "undated/"):
            path = f"verification/results/{folder}index.json"
            self.assertTrue(inventory._job_input(path))
            self.assertEqual(self.jobs(path, b'{"results":[]}'), {})
            with self.assertRaisesRegex(ValueError, "missing results list"):
                self.jobs(path, b'{"bundle":true}')
            for data in (b'{"partial":', b'\xff', b'{"n":NaN,"results":[]}', b'{"results":null}', b'{"results":[{}]}'):
                with self.subTest(path=path, data=data), self.assertRaises(ValueError):
                    self.jobs(path, data)
        with self.assertRaisesRegex(ValueError, "invalid job"):
            self.jobs("verification/jobs/job/outputs/index.json", b'{"bundle":true}')


class AtCommit(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.git("init", "--template=", "-q", "-b", "fixture")
        self.write("jobs/script_inventory.py", 'raise AssertionError("never execute the target")\n')
        self.write("verification/demo/tool.py", "pass\n")
        self.parents = []

    def git(self, *args):
        env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file")
        return subprocess.check_output(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                                        *args], cwd=self.root, env=env, text=True).strip()

    def write(self, path, body):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body)
        return target

    def pin(self, *, missing=False):
        if not missing:
            self.git("add", "-A")
        tree = self.git("write-tree", "--missing-ok")
        commit = self.git("commit-tree", tree, *self.parents, "-m", "invented")
        self.git("update-ref", "HEAD", commit)
        self.parents = ["-p", commit]
        return commit

    def writer(self, commit):
        with git_objects.offline(), tempfile.TemporaryDirectory() as folder:
            return writer_projections.script_outputs(ReadOnly(self.root), commit, Path(folder))

    @cost("tool")
    def test_writer_search_keeps_literal_hits_in_order_and_both_files(self):
        self.git("config", "grep.patternType", "basic")
        literals = [r"-.[x]\1($)^+*?{2}|", "--", "a b", "piñata.sh", "a.py", "a.py.py", "aa.py", "y"]
        for base in literals:
            self.write("verification/demo/" + base, "").chmod(0o755)
        self.write("verification/other/tool.py", "")
        page = self.write("é: notes.md", "")
        page.write_bytes(b"demo \xfftool.pytool.py aa.py.py toolXpy\r\n" + " ".join(literals).encode())
        for path in ("binary.md", "verification/scripts.json", "verification/jobs/job.md",
                     "verification/results/page.md"):
            self.write(path, ("\0" if path == "binary.md" else "") + "tool.py")
        (self.root / "link.md").symlink_to("tool.py")
        revision = self.pin()
        page.unlink()
        searches = []
        command = ReadOnly.command

        def capture(reader, *args):
            result = command(reader, *args)
            if args[0] == "grep":
                searches.append((args, result.returncode, result.stdout))
            return result

        old = ["-F", "-z"]
        for base in sorted([*literals, "tool.py"]):
            old.extend(("-e", base))
        with patch.object(ReadOnly, "command", capture):
            with patch.object(writer_projections, "_script_patterns", return_value=old):
                expected = self.writer(revision)
            actual = self.writer(revision)
        previous, current = searches
        self.assertIn("-E", current[0])
        self.assertEqual(current[0].count("-e"), 1)
        hits = ["tool.py", "tool.py", "aa.py", "y", "y", *literals]
        self.assertEqual(previous[1:], (0, b"".join(f"{revision}:{page.name}\0{s}\n".encode() for s in hits)))
        self.assertEqual(current[1:], previous[1:])
        self.assertEqual(actual, expected)
        rows = json.loads(actual["verification/scripts.json"])["scripts"]
        # The second line admits both shorter candidates. The classifier
        # then finds their text on the first line alongside the folder.
        self.assertEqual([r["script"] for r in rows if r["pages"] == [page.name]],
                         ["verification/demo/" + name for name in ("a.py", "a.py.py", "aa.py", "tool.py", "y")])

    @cost("tool")
    def test_exact_pair_from_one_tree_beyond_the_sample(self):
        tool = "verification/demo/tool.py"
        executable = "verification/demo/launch"
        self.write(executable, "exit 1\n").chmod(0o755)
        self.write("verification/demo/helper.py", "pass\n")
        self.write("verification/demo/runner.py", "import helper\n")
        self.write("tests/test_run.py", "sys.path.insert(0, 'demo')\nimport runner\n")
        self.write("verification/demo/old.py", "pass\n")
        self.write("verification/jobs/day/work.json", json.dumps(dict(id="work", steps=[
            dict(run="./launch", cwd="verification/demo")])))
        self.write("verification/results/2026/12/27/index.json", json.dumps(dict(results=[
            dict(id="work", sourceCommit="a"*40, status="passed")])))
        pages = [f"pages/{n}.md" for n in range(8)]
        records = [f"llm-dlc/loops/{n}.md" for n in range(7)]
        for path in pages:
            self.write(path, tool)
        for path in records:
            self.write(path, "verification/demo/old.py")
        self.write("binary.md", "\0" + tool)
        first = self.pin()
        self.write("tests/test_run.py", "pass\n")
        second = self.pin()
        self.git("sparse-checkout", "set", "--no-cone", "/pages/")
        self.write(pages[0], "staged")
        self.git("add", pages[0])
        self.write(pages[0], "dirty")
        self.write("verification/jobs/untracked.json", "malformed")
        index = (self.root / ".git/index").read_bytes()
        commands = Counter()
        batches = []
        git, blobs = git_objects.git, git_objects.blobs

        def measured(root, *args, **kw):
            commands[args[0]] += 1
            return git(root, *args, **kw)

        def stream(root, todo):
            batches.append(list(todo))
            yield from blobs(root, batches[-1])

        with patch.object(git_objects, "git", measured), patch.object(git_objects, "blobs", stream):
            answer = inventory.inventory_at(self.root, first)
        self.assertEqual(commands, {"rev-parse": 1, "cat-file": 1, "ls-tree": 1})
        self.assertEqual(len(batches), 3)
        # Identical pages and records share reads while retaining all their path identities.
        self.assertEqual(sum(map(len, batches)), 10)
        self.assertEqual(answer.outputs, self.writer(first))
        self.assertEqual(answer.commit, first)
        self.assertEqual(answer.tree, self.git("rev-parse", first+"^{tree}"))
        edition = hashlib.sha256(Path(inventory.__file__).read_bytes()).hexdigest()
        self.assertEqual((answer.classifier_sha256, answer.renderer_sha256), (edition, edition))
        for path, body in answer.outputs.items():
            self.assertEqual(answer.provenance()["outputs"][path],
                             dict(sha256=hashlib.sha256(body).hexdigest(), bytes=len(body)))
        def rows(pair):
            return {r["script"]: r for r in json.loads(pair.outputs["verification/scripts.json"])["scripts"]}
        result = rows(answer)
        self.assertEqual(result[executable]["jobs"], 1)
        self.assertEqual(result[executable]["class"], "historical-only tool")
        self.assertEqual(result[executable]["replayCheck"], dict(kind="job", by="work", at="a"*40))
        self.assertEqual(result["verification/demo/helper.py"]["class"], "supported campaign replay")
        self.assertEqual(result["verification/demo/old.py"]["records"], records[:6])
        self.assertEqual(result["verification/demo/old.py"]["recordsCount"], 7)
        self.assertEqual(result[tool]["pages"], pages[:6])
        self.assertEqual(result[tool]["pagesCount"], 8)
        self.assertEqual(inventory.callers_at(self.root, first, tool)["pages"], pages)
        changed = inventory.inventory_at(self.root, "HEAD")
        self.assertEqual(changed.outputs, self.writer(second))
        self.assertEqual(rows(changed)["verification/demo/helper.py"]["class"], "orphan candidate")
        self.assertNotEqual(changed.input_sha256, answer.input_sha256)
        self.assertEqual(inventory.inventory_at(self.root, first), answer)
        self.assertEqual(index, (self.root / ".git/index").read_bytes())
        self.assertEqual((self.root / pages[0]).read_text(), "dirty")
        self.assertFalse((self.root / tool).exists())
        self.assertFalse((self.root / "verification/scripts.json").exists())

    @cost("tool")
    def test_pair_cli_does_not_write_or_include_generated_files(self):
        initial = inventory.inventory_at(self.root, self.pin())
        for path in initial.outputs:
            self.write(path, "verification/demo/tool.py")
        revision = self.pin()
        self.git("replace", revision, initial.commit)
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            self.assertEqual(inventory.main(["--at", "HEAD", "--pair"], root=self.root), 0)
        answer = json.loads(stream.getvalue())
        self.assertEqual(answer["provenance"]["commit"], revision)
        self.assertNotEqual(answer["provenance"]["tree"], initial.tree)
        self.assertEqual(answer["provenance"]["inputSha256"], initial.input_sha256)
        self.assertEqual({k: v.encode() for k, v in answer["outputs"].items()}, initial.outputs)
        for flags, suffix in (([], "md"), (["--json"], "json")):
            display = io.StringIO()
            with contextlib.redirect_stdout(display):
                self.assertEqual(inventory.main(["--at", "HEAD", *flags], root=self.root), 0)
            self.assertEqual(display.getvalue().encode(), initial.outputs["verification/scripts." + suffix])
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            inventory.main(["--at", "HEAD", "--write"], root=self.root)
        self.assertEqual((self.root / "verification/scripts.md").read_text(), "verification/demo/tool.py")

    @cost("tool")
    def test_both_pinned_views_ignore_job_outputs_and_require_the_daily_index_list(self):
        tool = "verification/demo/tool.py"
        self.write("verification/jobs/run.json", json.dumps(dict(id="run", steps=[dict(run=tool)])))
        daily = "verification/results/2026/12/27/index.json"
        payload = "verification/results/2026/12/27/20261227-demo/outputs/tool/index.json"
        self.write(daily, '{"results":[{"id":"run","status":"passed"}]}')
        revision = self.pin()
        pair = inventory.inventory_at(self.root, revision)
        self.assertEqual(pair.outputs, self.writer(revision))
        for data in ('{"results":[{"id":"run","status":"failed"}]}', 'broken'):
            self.write(payload, data)
            changed = self.pin()
            current = inventory.inventory_at(self.root, changed)
            self.assertNotEqual(current.tree, pair.tree)
            self.assertEqual(current.input_sha256, pair.input_sha256)
            self.assertEqual(current.outputs, pair.outputs)
            self.assertEqual(inventory.callers_at(self.root, changed, tool)["lastJobStatus"], "passed")
        self.write(daily, '{"bundle":true}')
        invalid = self.pin()
        with self.assertRaisesRegex(inventory.InventoryError, "missing results list"):
            inventory.inventory_at(self.root, invalid)
        self.assertEqual(inventory.callers_at(self.root, invalid, tool)["state"], "incomplete")

    @cost("tool")
    def test_nonregular_script_is_a_writer_parity_gap(self):
        path = "verification/demo/alias.py"
        (self.root / path).symlink_to("missing")
        revision = self.pin()
        doc = json.loads(self.writer(revision)["verification/scripts.json"])
        self.assertIn(path, [r["script"] for r in doc["scripts"]])
        self.assertEqual(inventory.callers_at(self.root, revision, path)["state"], "missing")
        with self.assertRaisesRegex(inventory.InventoryError, "nonregular script"):
            inventory.inventory_at(self.root, revision)

    @cost("tool")
    def test_truncated_listing_or_failed_last_read_never_returns_a_pair(self):
        revision = self.pin()
        git, blobs = git_objects.git, git_objects.blobs

        def truncated(root, *args, **kw):
            answer = git(root, *args, **kw)
            if args[0] == "ls-tree":
                answer.stdout = answer.stdout.rstrip(b"\0").rpartition(b"\0")[0] + b"\0"
            return answer

        def interrupted(root, todo):
            yield from blobs(root, todo)
            raise RuntimeError("lost final status")

        def substituted(root, todo):
            for oid, size, data in blobs(root, todo):
                yield oid, size, data + b"changed"

        for name, replacement in (("git", truncated), ("blobs", interrupted), ("blobs", substituted)):
            with patch.object(git_objects, name, replacement), self.assertRaises(inventory.InventoryError):
                inventory.inventory_at(self.root, revision)
            self.assertEqual(inventory.inventory_at(self.root, revision).outputs, self.writer(revision))

    @cost("tool")
    def test_missing_blob_and_bad_job_refuse_both_outputs(self):
        good = self.pin()
        self.git("update-index", "--add", "--cacheinfo", "100644," + "b"*40 + ",absent.md")
        missing = self.pin(missing=True)
        self.git("read-tree", good)
        self.write("verification/jobs/bad.json", '{"id":"broken","steps":[null]}')
        bad = self.pin()
        for rev in (missing, bad, "absent"):
            output = io.StringIO()
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(inventory.main(["--at", rev, "--pair"], root=self.root), 2)
            self.assertEqual(output.getvalue(), "")
        self.assertEqual(inventory.inventory_at(self.root, good).outputs, self.writer(good))


if __name__ == "__main__":
    unittest.main()
