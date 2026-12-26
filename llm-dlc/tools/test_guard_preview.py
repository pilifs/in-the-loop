"""A landing preview on invented Git trees. Never open a writer or check out the input."""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory.briefs import queue_state
from factory.landing import held_line, writer_workspace as workspace
from factory.older.sync_commands import writer
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Preview(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.auth = Mock(root=self.root)
        self.auth.mode.return_value = {"mode": "active"}
        self.auth.receipt.return_value = None
        self.auth.ref.return_value = "a" * 40
        self.enterContext(patch.object(queue_state, "watcher_root", return_value=self.root))
        self.enterContext(patch.object(workspace.run_common, "workspaces", return_value={}))
        self.enterContext(patch.object(workspace, "jj", side_effect=lambda *a: "" if "working_copies()" in str(a) else a[4]))
        self.enterContext(patch.object(held_line, "refuse"))
        self.enterContext(patch.object(writer, "check_owners"))
        self.submit = self.enterContext(patch.object(writer, "submit", side_effect=AssertionError("preview submitted")))
        self.enterContext(patch.object(workspace, "_rehearse", return_value={"errors": 0}))
        self.enterContext(patch.object(workspace, "_movement", return_value="merge"))
        self.merge = self.enterContext(patch.object(workspace, "merge_candidate"))
        self.drop = self.enterContext(patch.object(workspace, "abandon_candidate"))

    def preview(self, target="b" * 40):
        reply = workspace.land_candidate(None, self.auth, target, dry_run=True)
        self.assertEqual((reply["state"], reply["integrity"]), ("planned", {"errors": 0}))
        self.submit.assert_not_called()
        self.auth.record.asking.assert_not_called()
        return reply

    def test_stale_advice_is_discarded_and_an_unavailable_check_cannot_refuse(self):
        first, second = "c" * 40, "d" * 40
        self.merge.side_effect = [first, second]
        moved = "e" * 40
        self.auth.ref.side_effect = ["a" * 40, "a" * 40, moved, moved, moved]
        with patch.object(workspace, "_guard_preview",
                          side_effect=[{"state": "issues"}, SystemExit(2)]) as read:
            answer = self.preview()
        self.assertEqual(answer["before"], moved)
        self.assertEqual(answer["guardAdvice"]["state"], "unknown")
        self.assertEqual([c.args[-1] for c in read.call_args_list], [first, second])
        self.assertEqual([c.args[-1] for c in self.drop.call_args_list], [first, second])

    # guards: esc-b767c1ac7cb84d20b450e7cd94de767c
    def test_preview_uses_disk_scratch_even_from_a_bare_shell(self):
        cache = self.root / "cache"
        fallback = cache / "in-the-loop/writer-tmp"
        for setting, expected in [(None, fallback), ("/tmp", fallback), (str(self.root), self.root)]:
            # Stand in for tempfile's cached system default without touching the real system directory.
            with (self.subTest(setting=setting), patch.dict(os.environ, XDG_CACHE_HOME=str(cache)),
                  patch.object(tempfile, "tempdir", str(self.root)), patch.object(subprocess, "run") as run):
                if setting is None:
                    os.environ.pop("TMPDIR", None)
                else:
                    os.environ["TMPDIR"] = setting
                run.side_effect = OSError("reader unavailable")
                with self.assertRaises(OSError):
                    workspace._guard_preview(self.root, "a"*40, "b"*40)
                folder = Path(run.call_args.args[0][-3])
                self.assertEqual(folder.parent, expected)
                self.assertFalse(folder.exists())

    def git_fixture(self):
        env = dict(os.environ, HOME=str(self.root), GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull,
                   GIT_AUTHOR_NAME="Fixture", GIT_COMMITTER_NAME="Fixture",
                   GIT_AUTHOR_EMAIL="test@example.invalid", GIT_COMMITTER_EMAIL="test@example.invalid")

        def git(*args, data=None):
            return subprocess.check_output(["git", *args], cwd=self.root, input=data, env=env).decode().strip()

        git("init", "-q")
        return git

    # guards: esc-5196154dd89346429300f361a72c796f
    @cost("tool")
    def test_preview_reads_a_pack_bigger_than_the_git_address_space(self):
        git = self.git_fixture()
        old = git("commit-tree", git("write-tree"), "-m", "empty")
        blob = git("hash-object", "-w", "--stdin", data=b"#" * (4 << 20))
        git("update-index", "--add", "--cacheinfo", "100644", blob, "reader.py")
        tree = git("write-tree")
        self.auth.ref.return_value = old
        self.merge.return_value = git("commit-tree", tree, "-p", old, "-m", "fixture")

        # Scale down only the Git children. All three commands (cat-file, ls-tree and diff)
        # must inherit the reader's settings and preserve the operator's earlier options.
        tools = Path(self.enterContext(tempfile.TemporaryDirectory()))
        wrapper = tools / "git"
        wrapper.write_text('#!/bin/sh\n[ "$GIT_CONFIG_KEY_0" = preview.fixture ] || exit 2\n'
                           f'exec prlimit --as={96 << 20} -- {shlex.quote(shutil.which("git"))} "$@"\n')
        wrapper.chmod(0o700)
        with patch.dict(os.environ, PATH=str(tools) + os.pathsep + os.environ["PATH"], GIT_CONFIG_COUNT="1",
                        GIT_CONFIG_KEY_0="preview.fixture", GIT_CONFIG_VALUE_0="kept", GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_CONFIG_SYSTEM=os.devnull):
            loose = self.preview()["guardAdvice"]
            self.assertEqual((loose["tree"], loose["state"]), (tree, "clean"))
            # Store uncompressed filler once in a pack. The preview itself needs just reader.py.
            filler = [git("hash-object", "-w", "--stdin", data=bytes([n]) * (4 << 20)) for n in range(25)]
            names = [self.merge.return_value, tree, blob, *filler]
            pack = git("pack-objects", "--compression=0", "--window=0", "--no-reuse-object", "--threads=1",
                       ".git/objects/pack/pack", data=("\n".join(names) + "\n").encode())
            self.assertGreater((self.root / ".git/objects/pack" / f"pack-{pack}.pack").stat().st_size, 96 << 20)
            git("prune-packed")
            self.assertEqual(self.preview()["guardAdvice"], loose)

    # guards: esc-7cceeef719564c5ea95658e00ab147fd
    @cost("tool")
    def test_combined_tree_finds_seven_missing_markers_and_checks_both_parents(self):
        git = self.git_fixture()

        def commit(files, *parents):
            git("read-tree", "--empty")
            for file, data in files.items():
                blob = git("hash-object", "-w", "--stdin", data=data.encode())
                mode = "120000" if file == "unused.py" else "100644"
                git("update-index", "--add", "--cacheinfo", mode, blob, file)
            return git("commit-tree", git("write-tree"), "-m", "fixture", *[v for p in parents for v in ("-p", p)])

        ids = [f"esc-{i:032x}" for i in range(7)]
        trap = self.root / "executed"
        poison = f"from pathlib import Path\nPath({str(trap)!r}).touch()\n"
        source = poison + "import unittest\nclass Read(unittest.TestCase):\n"
        tests = [dict(file="test_read.py", name=f"Read.test_{i}", tier="unit") for i in range(7)]
        selectors = [f"test_read.py::{row['name']}" for row in tests]
        records = {f"llm-dlc/regressions/{key}.json": json.dumps(dict(
            id=key, paths=["read.py"], stage="review", symptom="missed", evidence="case.md",
            next="Check a read", guards=[dict(selector=selector)])) for key, selector in zip(ids, selectors)}
        files = {"lib/tests/costs.json": json.dumps(dict(python=tests, rust=[])),
                 "lib/tools/guard_preview.py": poison, "lib/tools/guard_links.py": poison,
                 "replays/example/component.py": poison}

        def marked(count):
            return source + "".join((f"    # guards: {key}\n" if i < count else "") +
                                    f"    def test_{i}(self): pass\n" for i, key in enumerate(ids))

        old = commit({**files, "test_read.py": marked(0)})
        incoming = commit({**files, **records, "test_read.py": marked(7)}, old)
        self.auth.ref.return_value = old
        for n in (0, 6, 7):
            candidate = commit({**files, **records, "test_read.py": marked(n)}, old, incoming)
            self.merge.return_value = candidate
            advice = self.preview(incoming)["guardAdvice"]
            self.assertEqual(advice["tree"], git("rev-parse", candidate + "^{tree}"))
            self.assertEqual(advice["history"], "checked")
            self.assertEqual(advice["state"], "clean" if n == 7 else "issues")
            self.assertCountEqual([(i["escape"], i["selector"]) for i in advice["issues"]], list(zip(ids[n:], selectors[n:])))
        # No record changed relative to old. The second parent's obligations still apply.
        self.merge.return_value = commit({**files, "test_read.py": marked(0)}, old, incoming)
        removed = self.preview(incoming)["guardAdvice"]
        self.assertCountEqual([i["escape"] for i in removed["issues"]], ids)
        # Removing just a selector still needs replacement evidence from the other parent.
        file = next(iter(records))
        kept = {**files, **records, "test_read.py": marked(7).replace(f"    # guards: {ids[0]}\n", "")}
        row = dict(json.loads(records[file]), guards=[])
        kept[file] = json.dumps(row)
        self.merge.return_value = commit(kept, old, incoming)
        check = self.preview(incoming)["guardAdvice"]
        self.assertEqual([i["selector"] for i in check["issues"]], selectors[:1])
        kept[file] = json.dumps(dict(row, gap="No case", owner="reader", settledBy="Test passes"))
        self.merge.return_value = commit(kept, old, incoming)
        self.assertEqual(self.preview(incoming)["guardAdvice"]["state"], "clean")

        # A missing parent leaves history unknown without hiding current marker failures.
        tree = git("rev-parse", incoming + "^{tree}")
        body = (f"tree {tree}\nparent {old}\nparent {'9' * 40}\nauthor Fixture <f@example.invalid> 1 +0000\n"
                "committer Fixture <f@example.invalid> 1 +0000\n\nfixture\n")
        self.merge.return_value = git("hash-object", "-t", "commit", "-w", "--stdin", data=body.encode())
        advisory = self.preview(incoming)["guardAdvice"]
        self.assertEqual((advisory["tree"], advisory["history"], advisory["state"]), (tree, "unknown", "unknown"))

        # An unrelated source symlink cannot make every check unavailable. Never follow it.
        self.merge.return_value = commit({**files, **records, "test_read.py": marked(6), "unused.py": str(trap)}, old, incoming)
        last = self.preview(incoming)["guardAdvice"]
        self.assertEqual([i["escape"] for i in last["issues"]], ids[-1:])
        self.assertFalse(trap.exists())

        # A file hiding the records directory is unreadable, not an empty collection.
        self.merge.return_value = commit({**files, "llm-dlc/regressions": "not a directory"}, old)
        self.assertEqual(self.preview(incoming)["guardAdvice"]["state"], "unknown")
