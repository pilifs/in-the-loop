#!/usr/bin/env python3
"""Tests for `sync.py checkpoint` (checkpoint.py), each on a real jj repository with a bare git remote in a temporary
directory. Values that look like credentials are split in the source, so this file raises no finding itself.
Run: python3 llm-dlc/tools/test_checkpoint.py"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import weakref
from functools import cache
from pathlib import Path
from unittest import mock

import checkpoint
from factory.older import sync

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

TOKEN = "gh" + "p_" + "Zx9" * 12          # the shape of a GitHub token, made up
SESSION = "11111111-2222-4333-8444-555555555555"
LOG = "ab" * 32


def _without_git() -> dict[str, str]:
    """This environment without GIT_DIR and its like, which would lead Git and jj to another repository."""
    return {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}


def _sandbox_env(base: Path) -> dict[str, str]:
    (base / "jj-config.toml").write_text("")
    return {"JJ_USER": "Made Up", "JJ_EMAIL": "made-up@example.com",
            "JJ_CONFIG": str(base / "jj-config.toml"), "GIT_CONFIG_GLOBAL": str(base / "gitconfig"),
            "ITL_ORIGINALS_HOME": str(base / "originals"), "ITL_ORIGINALS_OFF": "1"}


class _SandboxDirectory:
    """A fork must leave both its parent's template and any active test directory alone."""

    def __init__(self, owner: int):
        self.name = tempfile.mkdtemp(prefix="checkpoint-")
        # TemporaryDirectory's inherited finalizer would also remove this folder on child exit.
        self.cleanup = weakref.finalize(self, self._discard, self.name, owner)

    @staticmethod
    def _discard(folder: str, owner: int) -> None:
        if os.getpid() == owner:
            with contextlib.suppress(FileNotFoundError):
                shutil.rmtree(folder)


@cache
def _prepared_sandbox(owner: int) -> _SandboxDirectory:
    """Build the same base once per process. All tests in a process start at the same commit."""
    folder = _SandboxDirectory(owner)
    base = Path(folder.name)
    root, remote = base / "root", base / "remote.git"
    root.mkdir()
    env = {**os.environ, **_sandbox_env(base)}

    def run(*args):
        r = subprocess.run(args, cwd=root, env=env, capture_output=True, text=True)
        if r.returncode:
            raise AssertionError(f"{' '.join(args)}: {r.stderr}")

    run("git", "init", "-q", "--bare", str(remote))
    run("jj", "--quiet", "git", "init", "--colocate")
    run("git", "remote", "add", "origin", str(remote))
    (root / "lib").mkdir()
    (root / "lib/a.txt").write_bytes(b"one\n")
    run("jj", "--quiet", "commit", "-m", "base")
    run("jj", "--quiet", "bookmark", "set", "main", "-r", "@-")
    run("jj", "--quiet", "git", "push", "--bookmark", "main", "--remote", "origin")
    if any(path.is_symlink() for path in base.rglob("*")):
        raise AssertionError("unexpected symlink in checkpoint fixture")
    return folder


def _copy_sandbox(base: Path) -> tuple[Path, Path]:
    template = Path(_prepared_sandbox(os.getpid()).name)
    root, remote = base / "root", base / "remote.git"
    for folder in (root, remote):
        shutil.copytree(template / folder.name, folder, symlinks=True)
    # Leave pushurl unset so later changes to origin also redirect pushes.
    subprocess.run(["git", "-C", root, "remote", "set-url", "origin", remote], check=True)
    return root, remote


def write_files(root, files):
    """Each file from its text or bytes, or as a copy of another file with its mode."""
    for rel, given in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        if isinstance(given, Path):
            shutil.copy(given, root / rel)
        else:
            (root / rel).write_bytes(given if isinstance(given, bytes) else given.encode())


class Sandbox(unittest.TestCase):
    """A jj repository with a bare remote that has `main`, and sync.py pointed at it."""

    def setUp(self):
        self.tmp = _SandboxDirectory(os.getpid())
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.enterContext(mock.patch.dict(os.environ, {**_without_git(), **_sandbox_env(base)}, clear=True))
        self.root, self.remote = _copy_sandbox(base)
        changes = self.root / "llm-dlc"
        for name, value in {
            "REPO": self.root, "STATE": base / "state", "CHANGES": changes, "TRACES": changes / "traces",
            "INDEX": changes / "index.json", "CHANGES_README": changes / "README.md", "ALLOWLIST": changes / "allowlist.json",
            "REVIEWED": changes / "reviewed-findings.json",
            "jj": lambda *args: subprocess.run([sync.JJ, "--quiet", *args], cwd=self.root, capture_output=True, text=True),
            # No checkpoint may run a test, sync a session or upload a log: each would raise here.
            "tests_gate": mock.Mock(side_effect=AssertionError("a checkpoint ran the test gate")),
            "cmd_upload": mock.Mock(side_effect=AssertionError("a checkpoint uploaded logs")),
            "cmd_sync": mock.Mock(side_effect=AssertionError("a checkpoint synced sessions")),
        }.items():
            self.enterContext(mock.patch.object(sync, name, value))

    def jj(self, *args):
        r = subprocess.run(["jj", "--quiet", *args], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def commit(self, message, files=None, delete=()):
        write_files(self.root, files or {})
        for rel in delete:
            (self.root / rel).unlink()
        self.jj("commit", "-m", message)
        return self.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id").strip()

    def run_checkpoint(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = sync.run("checkpoint", list(args))
        return status, out.getvalue(), err.getvalue()

    def run_review(self, *args, person=False):
        """`sync.py review ...`, by a person at their terminal who types the confirmation when `person`."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                mock.patch.object(sync, "person_at_terminal", return_value=person), \
                mock.patch("builtins.input", return_value=sync.CONFIRMATION):
            status = sync.cmd_review(list(args))
        return status, out.getvalue(), err.getvalue()

    def remote_ref(self, name="develop"):
        r = subprocess.run(["git", "-C", str(self.remote), "rev-parse", "-q", "--verify", f"refs/heads/{name}"], capture_output=True, text=True)
        return r.stdout.strip() or None

    def bootstrapped(self):
        self.assertEqual(self.run_checkpoint("--bootstrap")[0], 0)
        return self.remote_ref()

    def elsewhere(self, branch, name="elsewhere.txt"):
        """Another machine moves the remote's branch forward by one commit this repository does not have."""
        other = Path(tempfile.mkdtemp(dir=self.tmp.name))
        git = lambda *args: subprocess.run(["git", "-c", "user.name=o", "-c", "user.email=o@example.com", *args], cwd=other, check=True, capture_output=True)
        subprocess.run(["git", "clone", "-q", "--branch", branch, str(self.remote), str(other)], check=True)
        (other / name).write_text("someone else\n")
        git("add", "-A")
        git("commit", "-q", "-m", "elsewhere")
        git("push", "-q", "origin", branch)
        return self.remote_ref(branch)


class SandboxCleanup(unittest.TestCase):
    def test_only_the_owner_cleans_up_and_a_missing_directory_is_harmless(self):
        folder = _SandboxDirectory(os.getpid())
        self.addCleanup(folder.cleanup)
        folder._discard(folder.name, os.getpid() + 1)
        Path(folder.name).rmdir()
        folder.cleanup()


class InheritedGit(unittest.TestCase):
    """Git started inside a hook or an alias gets GIT_DIR, and so does everything that it starts."""

    # guards: esc-ca3cbeee5eda43288693f79bab32452d esc-ba2b8db1564247ab8c66ed61be6e8b57
    @cost("tool")
    def test_a_repository_named_by_git_dir_stays_untouched(self):
        decoy = Path(self.enterContext(tempfile.TemporaryDirectory())) / "decoy"
        subprocess.run(["git", "init", "-q", str(decoy)], env=_without_git(), check=True)
        before = {path: path.read_bytes() for path in decoy.rglob("*") if path.is_file()}
        self.assertIn(decoy / ".git/config", before)
        _prepared_sandbox.cache_clear()    # so that the template is built here as well
        case = Sandbox()
        with mock.patch.dict(os.environ, GIT_DIR=str(decoy / ".git")):
            try:
                case.setUp()
                head = case.commit("Work", {"lib/b.txt": "two\n"})
                self.assertEqual(case.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id"), head)
            finally:
                case.doCleanups()
                self.assertEqual({path: path.read_bytes() for path in decoy.rglob("*") if path.is_file()}, before)
            self.assertEqual(os.environ["GIT_DIR"], str(decoy / ".git"))


class Checkpoint(Sandbox):
    @cost("tool")
    def test_copied_workspace_and_remote_are_independent(self):
        template = Path(_prepared_sandbox(os.getpid()).name)
        other = Path(self.tmp.name) / "other"
        root, remote = _copy_sandbox(other)

        def git(repo, *args):
            return subprocess.check_output(["git", "-C", repo, *args], text=True, stderr=subprocess.PIPE).strip()

        main = self.remote_ref("main")
        self.assertTrue(main)
        for checkout, bare in ((self.root, self.remote), (root, remote)):
            self.assertEqual(Path(subprocess.check_output(["jj", "root"], cwd=checkout, text=True).strip()), checkout)
            for flag in ((), ("--push",)):
                self.assertEqual(git(checkout, "remote", "get-url", "--all", *flag, "origin"), str(bare))
            for repo in (checkout, bare):
                git(repo, "fsck", "--full")
                self.assertEqual(git(repo, "rev-parse", "refs/heads/main"), main)
                for path in repo.rglob("*"):
                    self.assertFalse(path.is_symlink(), path)
                    if path.is_file():
                        self.assertEqual(path.stat().st_nlink, 1, path)
            for name in ("root/.jj/.gitignore", "root/.git/info/exclude", "remote.git/info/exclude"):
                self.assertEqual((checkout.parent / name).read_bytes(), (template / name).read_bytes())

        head = self.commit("Only in this copy", {"lib/a.txt": "two\n", ".gitignore": "local\n"})
        self.jj("bookmark", "set", "side", "-r", "@-")
        self.jj("git", "push", "--bookmark", "side", "--remote", "origin")
        self.assertEqual(self.remote_ref("side"), head)
        git(root, "fetch", "origin")
        for base in (other, template):
            self.assertEqual((base / "root/lib/a.txt").read_bytes(), b"one\n")
            self.assertFalse((base / "root/.gitignore").exists())
            self.assertEqual(git(base / "root", "for-each-ref", "refs/remotes/origin/side"), "")
            self.assertEqual(git(base / "remote.git", "for-each-ref", "refs/heads/side"), "")

        # A new origin has no push override. Changing its URL must move both directions.
        git(root, "remote", "set-url", "origin", str(self.remote))
        for flag in ((), ("--push",)):
            self.assertEqual(git(root, "remote", "get-url", "--all", *flag, "origin"), str(self.remote))

    @cost("tool")
    def test_home_paths_in_commit_and_repository_prose_pass_while_trace_files_require_redaction(self):
        self.bootstrapped()
        home = "/ho" + "me/fixture-reader"
        dashed = "-home-fixture-reader"
        policy = sync.redactor.Redactor(([(home, "~", 0, "home"), (dashed, "-home-user", 0, "home")], "fixture-reader"), {})
        with mock.patch.object(sync, "Redactor", return_value=policy):
            text = f"Look in {home}/work or {dashed}-work."
            self.commit(text, {"llm-dlc/loops/example.md": text, "verification/setups/sample/setup-record.md": text,
                               "verification/results/sample/notes.md": text, f"llm-dlc/traces/{SESSION}/notes.md": policy.string(text)})
            status, _, err = self.run_checkpoint("--rev", "@-", "--dry-run")
            self.assertEqual(status, 0, err)
            longer = home + "stone"
            self.commit("Longer configured-home prefix", {f"llm-dlc/traces/{SESSION}/notes.md": longer})
            status, _, err = self.run_checkpoint("--rev", "@-", "--dry-run")
            self.assertEqual(status, 0, err)
            self.commit("Trace copy with a raw home", {f"llm-dlc/traces/{SESSION}/notes.md": text})
            status, out, err = self.run_checkpoint("--rev", "@-", "--dry-run")
            self.assertEqual(status, 1)
            self.assertIn("home", out)
            self.assertIn("notes.md", out)

    @cost("tool")
    def test_bootstrap_creates_develop_where_main_is_once(self):
        main = self.remote_ref("main")
        status, out, _ = self.run_checkpoint("--bootstrap")
        self.assertEqual((status, self.remote_ref()), (0, main))
        self.assertIn("bootstrapped", out)
        self.assertIn("nothing to bootstrap", self.run_checkpoint("--bootstrap")[1])
        self.assertEqual(self.run_checkpoint("--rev", "@-")[0], 0)  # main's commit is develop's: already there

    @cost("tool")
    def test_without_develop_a_checkpoint_says_to_bootstrap(self):
        self.commit("work", {"lib/b.txt": "two\n"})
        status, _, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref()), (1, None))
        self.assertIn("--bootstrap", err)

    @cost("tool")
    def test_a_dirty_workspace_is_checkpointed_at_its_last_commit_and_left_exactly_as_it_was(self):
        self.bootstrapped()
        manifest = {"logs": {LOG: {"bytes": 10, "url": None}}}
        self.commit(f"First slice\n\nLLM-Trace: {SESSION} sha256:{LOG}",
                    {"lib/b.txt": "two\n", f"llm-dlc/traces/{SESSION}/manifest.json": json.dumps(manifest)})
        head = self.commit("Second slice", {"lib/c.txt": "three\n"})
        # Another session's work in the same working copy: a changed file and a new one, never snapshotted.
        (self.root / "lib/a.txt").write_text("someone is half way through this\n")
        (self.root / "foreign.txt").write_text("not committed\n")
        before = {p: hashlib.sha256((self.root / p).read_bytes()).hexdigest() for p in ("lib/a.txt", "foreign.txt")}
        at = sync.jj("--ignore-working-copy", "log", "--no-graph", "-r", "@", "-T", "commit_id").stdout
        status, out, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual(status, 0, err)
        self.assertEqual(self.remote_ref(), head)
        self.assertEqual({p: hashlib.sha256((self.root / p).read_bytes()).hexdigest() for p in before}, before)
        self.assertEqual(sync.jj("--ignore-working-copy", "log", "--no-graph", "-r", "@", "-T", "commit_id").stdout, at)
        # A fresh client reads the intended code at the remote develop, and none of the uncommitted work.
        clone = Path(self.tmp.name) / "clone"
        subprocess.run(["git", "clone", "-q", "--branch", "develop", str(self.remote), str(clone)], check=True)
        self.assertEqual(((clone / "lib/a.txt").read_text(), (clone / "lib/c.txt").read_text()), ("one\n", "three\n"))
        self.assertFalse((clone / "foreign.txt").exists())
        receipt = json.loads(checkpoint.receipt_path(sync.services(), head).read_text())
        self.assertEqual((receipt["after"], receipt["bookmark"], receipt["scan"]["commits"]), (head, "develop", 2))
        self.assertEqual(receipt["evidence"]["trace_logs"], {"public": 0, "pending": 1, "withdrawn": 0,
                                                             "pending_ids": [f"{SESSION}/{LOG[:12]}"]})
        self.assertIn("1 pending", out)
        self.assertIn("no test", receipt["tests"])
        # What is on develop is published: jj no longer lets a later commit rewrite it.
        self.assertEqual(sync.jj("--ignore-working-copy", "log", "--no-graph", "-r", f"mutable() & ::{head}", "-T", '"x"').stdout, "")
        self.assertIn("nothing to push", self.run_checkpoint("--rev", "@-")[1])

    @cost("tool")
    def test_a_credential_in_a_parent_commit_is_refused_though_the_tip_deleted_it(self):
        develop = self.bootstrapped()
        self.commit("Add a fixture", {"lib/fixture.txt": f"token = {TOKEN}\n"})
        self.commit("Remove the fixture", delete=["lib/fixture.txt"])
        status, out, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref()), (1, develop))
        self.assertIn("lib/fixture.txt: holds github-token ×1", out)
        self.assertNotIn(TOKEN, out + err)
        self.assertIn("nothing left this machine", err)

    @cost("tool")
    def test_a_fixture_the_remote_already_holds_is_not_exposed_again_by_an_edit_and_a_new_value_is(self):
        self.commit("A redaction test with a made-up token", {"lib/test_fixture.py": f"TOKEN = '{TOKEN}'\n"})
        self.jj("bookmark", "set", "main", "-r", "@-")
        self.jj("git", "push", "--bookmark", "main", "--remote", "origin")  # as main came to hold such tests
        self.bootstrapped()
        head = self.commit("Edit the test elsewhere", {"lib/test_fixture.py": f"TOKEN = '{TOKEN}'\n\ndef test():\n    pass\n"})
        status, out, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref()), (0, head), out + err)
        self.assertEqual(json.loads(checkpoint.receipt_path(sync.services(), head).read_text())["scan"]["carried"], 1)
        other = "gh" + "p_" + "Qw7" * 12
        self.commit("Add a second token", {"lib/test_fixture.py": f"TOKEN = '{TOKEN}'\nOTHER = '{other}'\n"})
        status, out, _ = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref()), (1, head))
        self.assertIn("lib/test_fixture.py: holds github-token ×2", out)
        self.assertNotIn(other, out)

    @cost("tool")
    def test_an_unsafe_message_a_raw_payload_an_oversized_blob_and_a_bad_name_are_refused(self):
        develop = self.bootstrapped()
        self.commit(f"Use {TOKEN} in the deploy step", {"lib/b.txt": "two\n"})
        self.assertIn("its message holds github-token", self.run_checkpoint("--rev", "@-")[1])
        self.jj("abandon", "@-")
        self.commit("A run record", {"llm-dlc/loop-summaries/run/first.md": "private\n", ".env": "A=b\n", ".env.example": "A=\n"})
        out = self.run_checkpoint("--rev", "@-")[1]
        self.assertIn("llm-dlc/loop-summaries/run/first.md: is a loop's private run record", out)
        self.assertIn(".env: is an environment file", out)
        self.assertNotIn(".env.example", out)
        self.jj("abandon", "@-")
        self.commit("A big file and an odd name", {"lib/big.bin": b"x" * 5000, "lib/trailing. ": "x\n"})
        with mock.patch.object(checkpoint, "MAX_BLOB", 4096):
            out = self.run_checkpoint("--rev", "@-")[1]
        self.assertIn("lib/big.bin: is 5,000 bytes, over the 4,096", out)
        self.assertIn("lib/trailing. : has a component ending in a space or a dot", out)
        self.assertEqual(self.remote_ref(), develop)

    @cost("tool")
    def test_a_credential_inside_a_compressed_file_is_refused_as_one_in_a_text_file_is(self):
        import gzip
        import io
        import tarfile
        develop = self.bootstrapped()

        def pack(files):  # as examples/tools/targets/case_pack.py writes a folder of per-case records
            buffer = io.BytesIO()
            with gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0) as zipped, tarfile.open(fileobj=zipped, mode="w") as tar:
                for name, data in files.items():
                    info = tarfile.TarInfo(name)
                    info.size = len(data)
                    tar.addfile(info, io.BytesIO(data))
            return buffer.getvalue()
        clean = pack({f"p{i}/native.json": b'[{"made-up": true}]\n' for i in range(40)})
        head = self.commit("Records, packed", {"examples/901-made-up/records/calls/abc/cases.tar.gz": clean})
        self.assertEqual((self.run_checkpoint("--rev", "@-")[0], self.remote_ref()), (0, head))
        leaking = pack({"p0/native.json": b"[]\n", "p1/stderr": f"export GH_TOKEN={TOKEN}\n".encode() + b"padding\n" * 4000})
        self.assertNotIn(TOKEN.encode(), leaking)  # the compressed bytes do not show it
        self.commit("More records", {"examples/901-made-up/records/calls/def/cases.tar.gz": leaking,
                                     "examples/901-made-up/records/calls/def/after.gz": gzip.compress(b"nothing\n") + TOKEN.encode()})
        status, out, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref()), (1, head))
        self.assertIn("examples/901-made-up/records/calls/def/cases.tar.gz: holds github-token ×1", out)
        self.assertIn("examples/901-made-up/records/calls/def/after.gz: holds github-token ×1", out)  # after the stream's end
        self.assertNotIn(TOKEN, out + err)
        self.jj("abandon", "@-")
        self.commit("A file that opens to more than is read", {"lib/large.gz": gzip.compress(b"0" * 100_000)})
        with mock.patch.object(checkpoint, "OPENED_MAX", 50_000):
            status, out, _ = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref()), (1, head))
        self.assertIn("lib/large.gz: holds compressed-beyond-scan ×1", out)
        self.assertNotEqual(develop, head)

    @cost("tool")
    def test_what_the_redactor_would_change_is_refused_in_a_trace_file_and_not_in_code(self):
        self.bootstrapped()
        context = "DB_PASS" + "WORD=" + "hunter2hunter2"   # the redactor's env-secret: KEY=value, shaped by its context
        self.commit("A test fixture", {"lib/fixture.properties": context + "\n"})
        self.assertEqual(self.run_checkpoint("--rev", "@-")[0], 0)
        self.commit("A summary", {f"llm-dlc/traces/{SESSION}/summary.md": "# Summary\n" + context + "\n"})
        status, out, _ = self.run_checkpoint("--rev", "@-")
        self.assertEqual(status, 1)
        self.assertIn(f"llm-dlc/traces/{SESSION}/summary.md: holds env-secret", out)

    @cost("tool")
    def test_bytes_the_remote_already_holds_are_judged_again_where_a_commit_places_them(self):
        self.bootstrapped()
        context = "DB_PASS" + "WORD=" + "hunter2hunter2"   # passes in code, where its context shapes it; not in a trace file
        head = self.commit("A test fixture", {"lib/fixture.properties": context + "\n", "lib/note.md": "private\n"})
        self.assertEqual((self.run_checkpoint("--rev", "@-")[0], self.remote_ref()), (0, head))
        # The same bytes, which the remote now holds, placed among the trace files and at a raw payload's path: git
        # names neither blob as new, and both paths are judged all the same.
        self.commit("A summary and a run record", {f"llm-dlc/traces/{SESSION}/summary.md": context + "\n",
                                                   "llm-dlc/loop-summaries/run/first.md": "private\n"})
        self.commit("And something clean on top", {"lib/c.txt": "three\n"})
        status, out, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref()), (1, head), err)
        self.assertIn(f"llm-dlc/traces/{SESSION}/summary.md: holds env-secret", out)
        self.assertIn("llm-dlc/loop-summaries/run/first.md: is a loop's private run record", out)
        self.assertNotIn("lib/c.txt", out)
        # When git cannot say what such a file holds, it is not judged by its path alone and pushed: no answer stops the
        # checkpoint (an independent review, 2026-12-02: with that one call killed, the push went out).
        self.jj("abandon", "@--")
        self.commit("A summary alone", {f"llm-dlc/traces/{SESSION}/summary.md": context + "\n"})
        real = checkpoint.git

        def killed(s, *args, **kwargs):
            if args[:2] == ("cat-file", "--batch-check=%(objectname) %(objectsize)"):
                return subprocess.CompletedProcess(args, -9, b"", b"")
            return real(s, *args, **kwargs)
        with mock.patch.object(checkpoint, "git", killed):
            status, out, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref()), (1, head), err)
        self.assertIn("git could not say what 1 file(s) placed among the trace files hold", err)

    @cost("tool")
    def test_every_outgoing_commit_message_is_read_however_many_there_are(self):
        self.bootstrapped()
        self.commit(f"Use {TOKEN} in the deploy step\n\nLLM-Trace: {SESSION} sha256:{LOG}", {"lib/b.txt": "two\n"})
        for n in range(5):
            self.commit(f"Step {n}\n\nLLM-Trace: {SESSION} sha256:{hashlib.sha256(str(n).encode()).hexdigest()}", {f"lib/s{n}.txt": f"{n}\n"})
        head = self.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id").strip()
        with mock.patch.object(checkpoint, "PAGE", 2):  # three pages: the oldest commit is on the last
            commits, _ = checkpoint.outgoing(sync.services(), head, [self.remote_ref()])
            self.assertEqual([sha for sha, _ in checkpoint.messages(sync.services(), commits)], commits)
            self.assertEqual(checkpoint.evidence(sync.services(), commits, head)["trace_logs"]["pending"], 6)
            status, out, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual(status, 1, err)
        self.assertIn("its message holds github-token", out)
        self.assertNotIn(TOKEN, out + err)

    @cost("tool")
    def test_killed_between_the_remotes_answer_and_the_receipt_the_next_command_writes_it_and_pushes_nothing(self):
        develop = self.bootstrapped()
        head = self.commit("first", {"lib/b.txt": "two\n"})
        with mock.patch.object(checkpoint, "save_receipt", side_effect=KeyboardInterrupt("killed after the push")):
            with self.assertRaises(KeyboardInterrupt):
                self.run_checkpoint("--rev", "@-")
        self.assertEqual(self.remote_ref(), head)                       # the remote took it
        self.assertFalse(checkpoint.receipt_path(sync.services(), head).exists())  # and nothing here says so
        with mock.patch.object(checkpoint, "push", side_effect=AssertionError("pushed a second time")):
            status, out, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual(status, 0, err)
        receipt = json.loads(checkpoint.receipt_path(sync.services(), head).read_text())
        self.assertEqual((receipt["before"], receipt["after"], receipt["scan"]["commits"]), (develop, head, 1))
        self.assertIn("ended before its receipt was written", receipt["pushed"])
        self.assertFalse(checkpoint.intent_path(sync.services(), head).exists())
        self.assertIn("nothing to push", self.run_checkpoint("--rev", "@-")[1])  # once: the third command has nothing to finish
        # A push the remote refused leaves no intent behind to be taken for one that went out.
        self.elsewhere("develop")
        self.commit("second", {"lib/c.txt": "three\n"})
        later = self.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id").strip()
        with mock.patch.object(checkpoint, "remote_ref", side_effect=[head, self.remote_ref("main"), self.remote_ref()]):
            self.assertEqual(self.run_checkpoint("--rev", "@-")[0], 1)
        self.assertFalse(checkpoint.intent_path(sync.services(), later).exists())

    @cost("tool")
    def test_a_conflict_in_an_outgoing_commit_is_refused(self):
        self.bootstrapped()
        base = self.jj("log", "--no-graph", "-r", "@-", "-T", "change_id").strip()
        self.commit("one side", {"lib/a.txt": "left\n"})
        left = self.jj("log", "--no-graph", "-r", "@-", "-T", "change_id").strip()
        self.jj("rebase", "-r", "@", "-d", base)
        (self.root / "lib/a.txt").write_text("right\n")
        self.jj("describe", "-m", "other side")
        right = self.jj("log", "--no-graph", "-r", "@", "-T", "change_id").strip()
        self.jj("rebase", "-s", left, "-d", right)
        status, out, _ = self.run_checkpoint("--rev", left)
        self.assertEqual(status, 1)
        self.assertIn("holds an unresolved conflict", out)

    @cost("tool")
    def test_only_one_committed_revision_forward_to_develop_and_nothing_else(self):
        develop = self.bootstrapped()
        self.commit("work", {"lib/b.txt": "two\n"})
        for args in (["--all"], ["--rev", "@-", "--bookmark", "main"], ["--rev", "@-", "--force"], ["--rev", "@-", "--remote", "elsewhere"],
                     ["--rev", "@-", "HEAD:refs/heads/main"], ["--rev", "glob:*"], ["--rev", "@-", "--allow-backwards"]):
            status, _, err = self.run_checkpoint(*args)
            self.assertEqual(status, 2, args)
            self.assertIn("is not for this command", err)
        self.assertIn("exactly one revision", self.run_checkpoint("--rev", "::@-")[2])
        self.assertIn("uncommitted work, which stays local", self.run_checkpoint("--rev", "@")[2])
        self.assertEqual(self.remote_ref(), develop)
        moved = self.elsewhere("develop")  # develop moved on the remote to a commit this line does not hold
        status, _, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref()), (1, moved))
        self.assertIn("someone else pushed", err)
        self.jj("git", "fetch", "--remote", "origin")
        status, _, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref()), (1, moved))
        self.assertIn("forward only", err)

    @cost("tool")
    def test_a_blob_is_scanned_once_and_a_lost_answer_is_one_push(self):
        self.bootstrapped()
        self.commit("first", {"lib/b.txt": "two\n", "lib/c.txt": "three\n"})
        status, out, _ = self.run_checkpoint("--rev", "@-", "--dry-run")
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(out[:out.rindex("}") + 1])["scan"]["scanned_blobs"], 2)
        head = self.commit("second", {"lib/d.txt": "four\n"})
        real = checkpoint.git

        def lossy(s, *args, **kwargs):
            r = real(s, *args, **kwargs)
            if args[0] == "push":  # the remote took it; the answer never came back
                return subprocess.CompletedProcess(r.args, 128, b"", b"fatal: the remote end hung up unexpectedly")
            return r
        with mock.patch.object(checkpoint, "git", lossy):
            status, out, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref()), (0, head), err)
        receipt = json.loads(checkpoint.receipt_path(sync.services(), head).read_text())
        self.assertEqual((receipt["scan"]["blobs"], receipt["scan"]["scanned_blobs"], receipt["scan"]["kept_verdicts"]), (3, 1, 2))
        self.assertIn("answer was lost", receipt["pushed"])
        self.assertIn("nothing to push", self.run_checkpoint("--rev", "@-")[1])

    @cost("tool")
    def test_only_a_fixture_new_to_the_remote_is_offered_and_accepting_it_clears_the_checkpoint_until_it_changes(self):
        self.commit("A redaction test with a made-up token", {"lib/test_fixture.py": f"TOKEN = '{TOKEN}'\n"})
        self.jj("bookmark", "set", "main", "-r", "@-")
        self.jj("git", "push", "--bookmark", "main", "--remote", "origin")
        develop = self.bootstrapped()
        new = "gh" + "p_" + "Qw7" * 12
        self.commit("A second made-up token in the same test", {"lib/test_fixture.py": f"TOKEN = '{TOKEN}'\nOTHER = '{new}'\n"})
        self.assertEqual(self.run_checkpoint("--rev", "@-", "--dry-run")[0], 1)
        carried_id, new_id = sync.finding_id("github-token", TOKEN), sync.finding_id("github-token", new)
        status, out, err = self.run_review("--checkpoint", "@-")
        self.assertEqual(status, 0, err)
        self.assertIn(f"{new_id[:8]}  github-token  ×1  {sync._mask(new)}  in lib/test_fixture.py (blob ", out)
        self.assertNotIn(carried_id[:8], out)  # the remote's own copy already holds it: nothing to decide
        self.assertNotIn(new, out + err)
        self.assertIn("1 value(s) new to the remote", out)
        # Only a person accepts, and nothing is written when an agent asks.
        status, _, err = self.run_review("accept", new_id[:8], "--checkpoint", "@-", "--reason", "made up for this test")
        self.assertEqual(status, 1)
        self.assertIn("a person must accept", err)
        self.assertFalse(sync.REVIEWED.exists())
        # A value the remote holds is not offered, so it cannot be accepted this way.
        self.assertEqual(self.run_review("accept", carried_id[:8], "--checkpoint", "@-", "--reason", "x", person=True)[0], 1)
        sync.REVIEWED.parent.mkdir(parents=True, exist_ok=True)  # as in a checkout
        status, out, err = self.run_review("accept", new_id[:8], "--checkpoint", "@-", "--reason", "made up for this test", person=True)
        self.assertEqual(status, 0, err)
        self.assertEqual(set(sync.load_reviewed()), {new_id})
        # The decisions in force are the pushed commit's (2026-12-03): the acceptance is in this checkout's files and
        # not in the commit yet, so a checkpoint of that commit is refused as before, and says which it would take.
        status, out, err = self.run_checkpoint("--rev", "@-", "--dry-run")
        self.assertEqual(status, 1, out + err)
        self.assertIn("1 redaction decision(s) in this checkout's files are not in", err)
        self.assertIn(new_id[:8], self.run_review("--checkpoint", "@-")[1])  # still what a checkpoint of it is refused for
        self.commit("Record the acceptance")
        status, out, err = self.run_checkpoint("--rev", "@-", "--dry-run")
        self.assertEqual(status, 0, out + err)
        self.assertIn("dry run", out)
        self.assertNotIn(new_id[:8], self.run_review("--checkpoint", "@-")[1])
        # The acceptance is for that value alone: a changed value is refused again, and offered as a new finding.
        changed = "gh" + "p_" + "Rt5" * 12
        self.commit("The token changes", {"lib/test_fixture.py": f"TOKEN = '{TOKEN}'\nOTHER = '{changed}'\n"})
        status, out, _ = self.run_checkpoint("--rev", "@-", "--dry-run")
        self.assertEqual(status, 1)
        self.assertIn("lib/test_fixture.py: holds github-token ×2", out)
        out = self.run_review("--checkpoint", "@-")[1]
        self.assertIn(sync.finding_id("github-token", changed)[:8], out)
        self.assertNotIn(new_id[:8], out)
        self.assertEqual(self.remote_ref(), develop)

    @cost("tool")
    def test_a_decision_changes_the_answer_for_the_blob_that_holds_the_finding_and_no_blob_is_read_again(self):
        develop = self.bootstrapped()
        token = "gh" + "p_" + "Zk4" * 12
        self.commit("A made-up token among other files", {"lib/test_fixture.py": f"OTHER = '{token}'\n", "lib/x1.txt": "eleven\n", "lib/x2.txt": "twelve\n"})
        head = self.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id").strip()

        def scan():
            commits, blobs = checkpoint.outgoing(sync.services(), head, [develop])
            problems, stats = checkpoint.scan(sync.services(), sync.Redactor(), commits, blobs, head, [develop])
            return problems, (stats["blobs"], stats["scanned_blobs"], stats["kept_verdicts"])
        problems, counts = scan()
        self.assertEqual((counts, len(problems)), ((3, 3, 0), 1))
        self.assertIn("lib/test_fixture.py: holds github-token ×1", problems[0])
        # A person accepts the value: the answer changes for the blob that holds it, from what was found before.
        fid = sync.finding_id("github-token", token)
        sync.REVIEWED.parent.mkdir(parents=True, exist_ok=True)
        self.assertEqual(self.run_review("accept", fid[:8], "--checkpoint", "@-", "--reason", "made up for this test", person=True)[0], 0)
        self.assertEqual(scan(), ([], (3, 0, 3)))
        # The acceptance is taken back: the finding stands again, and still nothing is read again. What was kept
        # is what the rules found, and never said that anything was allowed.
        sync.REVIEWED.unlink()
        problems, counts = scan()
        self.assertEqual((counts, len(problems)), ((3, 0, 3), 1))
        # The rules change: nothing found under the earlier ones answers for these, and every blob is read.
        with mock.patch.object(sync.redactor, "CACHE_VERSION", sync.redactor.CACHE_VERSION + 1):
            self.assertEqual(scan()[1], (3, 3, 0))
        self.assertEqual(self.remote_ref(), develop)

    @cost("tool")
    def test_a_structural_refusal_and_a_kind_never_waived_are_not_offered_for_acceptance(self):
        develop = self.bootstrapped()
        self.commit("A run record and a token", {"llm-dlc/loop-summaries/run/first.md": "private\n",
                                                 "lib/fixture.txt": f"token = {TOKEN}\n"})
        with mock.patch.object(sync, "NEVER_REVIEWED", frozenset({"github-token"})):
            status, out, err = self.run_review("--checkpoint", "@-")
            self.assertEqual(status, 0, err)
            self.assertIn("0 value(s) new to the remote", out)
            self.assertIn("2 refusal(s) no acceptance clears", out)
            self.assertIn("llm-dlc/loop-summaries/run/first.md: is a loop's private run record", out)
            self.assertIn("lib/fixture.txt: holds github-token ×1", out)
            fid = sync.finding_id("github-token", TOKEN)
            status, _, err = self.run_review("accept", fid[:8], "--checkpoint", "@-", "--reason", "x", person=True)
        self.assertEqual(status, 1)
        self.assertIn(f"cannot accept {fid[:8]}", err)
        self.assertFalse(sync.REVIEWED.exists())
        self.assertEqual(self.remote_ref(), develop)

    @cost("tool")
    def test_a_decision_nobody_is_recorded_as_having_taken_is_refused(self):
        self.bootstrapped()
        entry = {"kind": "long-token", "status": "approved", "value": "made-up-value", "reason": "forged"}
        self.commit("A patched allow list", {"llm-dlc/allowlist.json": json.dumps({"schema": sync.ALLOWLIST_SCHEMA, "entries": {"abcd1234": entry}})})
        status, out, _ = self.run_checkpoint("--rev", "@-")
        self.assertEqual(status, 1)
        self.assertIn("no person is recorded as having", out)


class Containers(Sandbox):
    """What a checkpoint opens to read, and what it refuses because nothing could (VF-101 item 8)."""

    def packed(self):
        import bz2
        import gzip
        import lzma
        import zipfile
        from compression import zstd
        secret = f"export GH_TOKEN={TOKEN}\n".encode() + b"padding\n" * 400   # built at run time, never a literal
        z = io.BytesIO()
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("config/notes.txt", b"nothing here\n")
            archive.writestr("config/env.sh", secret)
        jar_in_gz = gzip.compress(z.getvalue())
        return {"lib/bundle.zip": z.getvalue(), "lib/log.xz": lzma.compress(secret), "lib/log.bz2": bz2.compress(secret),
                "lib/log.zst": zstd.compress(secret), "lib/nested.zip.gz": jar_in_gz,
                "lib/wide.txt": secret.decode().encode("utf-16"), "lib/wide-le.txt": secret.decode().encode("utf-16-le")}

    @cost("tool")
    def test_a_credential_in_a_zip_an_xz_a_zstd_a_bzip2_or_utf16_text_is_refused_as_one_in_plain_text_is(self):
        develop = self.bootstrapped()
        files = self.packed()
        for data in files.values():
            self.assertNotIn(TOKEN.encode(), data)  # none shows it in the form it is stored in
        self.commit("Packed files", files)
        status, out, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref()), (1, develop), out + err)
        for path in files:
            self.assertIn(f"{path}: holds github-token ×1", out)
        self.assertNotIn(TOKEN, out + err)
        # The same containers with nothing in them to refuse are opened and pushed.
        import lzma
        import zipfile
        z = io.BytesIO()
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("a/b.txt", b"nothing here\n" * 50)
        self.jj("abandon", "@-")
        head = self.commit("Clean packed files", {"lib/bundle.zip": z.getvalue(), "lib/log.xz": lzma.compress(b"nothing\n" * 50),
                                                  "lib/wide.txt": "nothing here\n".encode("utf-16")})
        self.assertEqual((self.run_checkpoint("--rev", "@-")[0], self.remote_ref()), (0, head))

    @cost("tool")
    def test_a_summary_over_its_size_is_refused_at_every_path_its_bytes_are_committed_under(self):
        """VF-101 item 8: the limit was applied at the one path `git rev-list` names a blob by, so a summary over
        it passed when the same bytes were also committed under a name listed first."""
        develop = self.bootstrapped()
        big = "".join(f"made-up line {n}\n" for n in range(6000)).encode()
        self.assertGreater(len(big), checkpoint.SUMMARY_MAX)
        self.commit("A summary and its copy", {"a/copy.txt": big, checkpoint.SUMMARIES + "run/summary.txt": big,
                                               checkpoint.SUMMARIES + "run/second.txt": big})
        status, out, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref()), (1, develop), out + err)
        for name in ("summary.txt", "second.txt"):
            self.assertIn(f"{checkpoint.SUMMARIES}run/{name}: is {len(big):,} bytes, over what a publication summary may be", out)
        self.assertNotIn("a/copy.txt: is", out)

    @cost("tool")
    def test_a_container_that_cannot_be_opened_is_refused_and_no_acceptance_clears_it(self):
        import lzma
        import zipfile
        develop = self.bootstrapped()
        z = io.BytesIO()
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("a.txt", b"nothing here\n" * 50)
        encrypted = bytearray(z.getvalue())
        at = bytes(encrypted).rindex(b"PK\x01\x02")
        encrypted[at + 8] |= 1  # the member's flag in the central directory: encrypted, which nothing here reads
        deep = b"nothing\n"
        for _ in range(checkpoint.OPENED_DEPTH + 1):
            deep = lzma.compress(deep)
        files = {"lib/locked.zip": bytes(encrypted), "lib/cut.xz": lzma.compress(b"nothing\n" * 500)[:-12],
                 "lib/deep.xz": deep, "lib/other.7z": b"7z\xbc\xaf\x27\x1c" + b"\0" * 40}
        self.commit("Containers nothing here can read", files)
        status, out, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref()), (1, develop), out + err)
        for path in files:
            self.assertIn(f"{path}: holds container-not-opened ×1", out)
        self.assertIn("could not be opened to be read", out)
        status, out, err = self.run_review("--checkpoint", "@-")
        self.assertEqual(status, 0, err)
        self.assertIn("0 value(s) new to the remote", out)  # a blob nothing read is fixed, not accepted
        self.assertIn("4 refusal(s) no acceptance clears", out)
        # More than is read, in a zip that claims less: what it opens to is what counts.
        self.jj("abandon", "@-")
        z = io.BytesIO()
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("zeros", b"0" * 100_000)
        self.commit("A zip that opens to more than is read", {"lib/large.zip": z.getvalue()})
        with mock.patch.object(checkpoint, "OPENED_MAX", 50_000):
            status, out, _ = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref()), (1, develop))
        self.assertIn("lib/large.zip: holds compressed-beyond-scan ×1", out)

    @cost("tool")
    def test_a_replace_ref_or_a_graft_stops_a_checkpoint_before_anything_is_read(self):
        develop = self.bootstrapped()
        clean = self.commit("A clean file", {"lib/b.txt": "two\n"})
        leaking = self.commit("A token", {"lib/b.txt": f"token = {TOKEN}\n"})
        self.jj("abandon", "@-")
        git = lambda *args: subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True)
        # The scan would read the clean commit in the leaking one's place, and the push send the leaking one.
        self.assertEqual(git("replace", leaking, clean).returncode, 0)
        for rev in (clean, "@-"):
            status, out, err = self.run_checkpoint("--rev", clean)
            self.assertEqual((status, self.remote_ref()), (1, develop), out + err)
            self.assertIn("1 replace ref(s) are in effect", err)
            self.assertIn("nothing left this machine", err)
        self.assertEqual(self.run_review("--checkpoint", clean)[0], 1)
        self.assertEqual(git("replace", "-d", leaking).returncode, 0)
        grafts = self.root / ".git" / "info" / "grafts"
        grafts.parent.mkdir(parents=True, exist_ok=True)
        grafts.write_text(f"{clean}\n")  # the commit shown with no parent: its range is not the one a push sends
        status, out, err = self.run_checkpoint("--rev", clean, "--dry-run")
        self.assertEqual(status, 1, out + err)
        self.assertIn("a graft file is in effect", err)
        grafts.unlink()
        self.assertEqual((self.run_checkpoint("--rev", clean)[0], self.remote_ref()), (0, clean))


class Reviewed(Sandbox):
    """What an independent review of the checkpoint found (2026-12-02), most of it older than the run that asked."""

    @cost("tool")
    def test_a_conflict_is_refused_though_jj_cannot_say_which_commits_hold_one(self):
        self.bootstrapped()
        base = self.jj("log", "--no-graph", "-r", "@-", "-T", "change_id").strip()
        self.commit("one side", {"lib/a.txt": "left\n"})
        left = self.jj("log", "--no-graph", "-r", "@-", "-T", "change_id").strip()
        self.jj("rebase", "-r", "@", "-d", base)
        (self.root / "lib/a.txt").write_text("right\n")
        self.jj("describe", "-m", "other side")
        right = self.jj("log", "--no-graph", "-r", "@", "-T", "change_id").strip()
        self.jj("rebase", "-s", left, "-d", right)
        self.jj("new", left, "-m", "on top of the conflict")
        (self.root / "lib/z.txt").write_text("later\n")
        self.jj("new")
        real = sync.jj

        def no_answer(*args):  # as for a commit git holds and jj was never told of: exit 1, and nothing on stdout
            if any("conflicts()" in a for a in args):
                return subprocess.CompletedProcess(args, 1, "", "Error: Revision `0123` doesn't exist")
            return real(*args)
        with mock.patch.object(sync, "jj", no_answer):
            status, out, _ = self.run_checkpoint("--rev", "@-")  # the revision asked for is not itself the conflicted one
        self.assertEqual((status, self.remote_ref()), (1, self.remote_ref("main")))
        self.assertIn("jj could not say which outgoing commits hold a conflict", out)
        self.assertIn("is part of an unresolved conflict, as jj writes one into a git commit", out)  # read from the paths

    @cost("tool")
    def test_a_commits_header_and_what_follows_a_nul_in_its_message_are_read(self):
        develop = self.bootstrapped()
        with mock.patch.dict(os.environ, {"JJ_USER": f"Made Up {TOKEN}"}):
            self.commit("An ordinary message", {"lib/b.txt": "two\n"})
        status, out, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref()), (1, develop))
        self.assertIn("its header (author, committer or another field) holds github-token", out)
        self.assertNotIn(TOKEN, out + err)
        self.jj("abandon", "@-")
        self.commit("To be given a message with a NUL", {"lib/c.txt": "three\n"})
        r = subprocess.run(["jj", "--quiet", "describe", "-r", "@-", "--stdin"], cwd=self.root, capture_output=True,
                           input=f"Deploy\n\nwith\0 {TOKEN}\n".encode())
        self.assertEqual(r.returncode, 0, r.stderr)
        head = self.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id").strip()
        raw = subprocess.run(["git", "-C", str(self.root), "cat-file", "commit", head], capture_output=True).stdout
        self.assertIn(b"\0 " + TOKEN.encode(), raw)  # the object a push would publish holds both
        status, out, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref()), (1, develop))
        self.assertIn("its message holds github-token", out)
        self.assertIn("has a control character in its message", out)
        self.assertNotIn(TOKEN, out + err)

    @cost("tool")
    def test_a_blob_git_gave_less_of_than_it_holds_is_not_judged_and_no_verdict_of_it_is_kept(self):
        develop = self.bootstrapped()
        self.commit("A file with a credential in its second half", {"lib/long.txt": "padding\n" * 4000 + f"export GH_TOKEN={TOKEN}\n"})
        real = subprocess.Popen

        class Cut:
            """git's own answer, cut half way through the blob, from a git that then died."""

            def __init__(self, proc):
                self.proc, self.stdin, self.out = proc, proc.stdin, None

            @property
            def stdout(self):
                if self.out is None:
                    whole = self.proc.stdout.read()
                    self.out = io.BytesIO(whole[:len(whole) // 2])
                return self.out

            def wait(self):
                self.proc.wait()
                return 137

        def dying(cmd, **kw):
            proc = real(cmd, **kw)
            return Cut(proc) if "--batch" in cmd and kw.get("stderr") is None else proc
        with mock.patch.object(subprocess, "Popen", dying):
            status, out, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref()), (1, develop))
        self.assertIn("was read whole", err)
        # Until 2026-12-02 the half that was read was found clean, pushed, and kept as the blob's verdict for good.
        status, out, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref()), (1, develop))
        self.assertIn("lib/long.txt: holds github-token ×1", out)

    @cost("tool")
    def test_a_checkpoint_whose_outcome_is_not_known_is_finished_by_the_next_whichever_commit_it_names(self):
        develop, main = self.bootstrapped(), self.remote_ref("main")
        first = self.commit("first", {"lib/b.txt": "two\n"})
        # The remote takes the push, the answer is lost, and it cannot be read either: one outage.
        with mock.patch.object(checkpoint, "remote_ref", side_effect=[develop, main, RuntimeError("cannot read origin: made up")]):
            status, _, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref()), (1, first))
        self.assertIn("not known whether origin took the push", err)
        intent = checkpoint.intent_path(sync.services(), first)
        self.assertTrue(intent.exists())  # until 2026-12-02 it was removed here, and the push that landed had no receipt
        # A dry run finishes nothing, and says what waits.
        status, out, _ = self.run_checkpoint("--rev", "@-", "--dry-run")
        self.assertEqual((status, intent.exists(), checkpoint.receipt_path(sync.services(), first).exists()), (0, True, False))
        self.assertIn("ended before its receipt was written", out)
        # The remote's `main` was at a commit this repository never fetched when the checkpoint ran: it is finished all the same.
        doc = json.loads(intent.read_text())
        intent.write_text(json.dumps({**doc, "main": "0" * 40}))
        # The next checkpoint is of a later commit, as a watcher's is: it writes the first one's receipt, and its own.
        second = self.commit("second", {"lib/c.txt": "three\n"})
        status, out, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref()), (0, second), err)
        receipt = json.loads(checkpoint.receipt_path(sync.services(), first).read_text())
        self.assertEqual((receipt["after"], receipt["before"], intent.exists()), (first, develop, False))
        self.assertIn("nothing was pushed again", receipt["pushed"])
        self.assertEqual(json.loads(checkpoint.receipt_path(sync.services(), second).read_text())["before"], first)

    @cost("tool")
    def test_a_full_audit_reads_every_blob_again_at_a_checkpoint_too(self):
        self.bootstrapped()
        self.commit("first", {"lib/b.txt": "two\n", "lib/c.txt": "three\n"})
        scan = lambda: json.loads((out := self.run_checkpoint("--rev", "@-", "--dry-run")[1])[:out.rindex("}") + 1])["scan"]
        first, again = scan(), scan()
        self.assertEqual((first["scanned_blobs"], again["scanned_blobs"], again["kept_verdicts"]), (first["blobs"], 0, first["blobs"]))
        with mock.patch.dict(os.environ, {"LLM_TRACES_FULL": "1"}):  # the switch `check` and `upload` honour was passed over here
            audited = scan()
        self.assertEqual((audited["scanned_blobs"], audited["kept_verdicts"]), (first["blobs"], 0))

    @cost("tool")
    def test_content_that_was_not_read_is_carried_only_by_the_very_same_content(self):
        import gzip
        self.bootstrapped()
        with mock.patch.object(checkpoint, "OPENED_MAX", 50_000):
            held = self.commit("A file that opens to more than is read", {"lib/large.gz": gzip.compress(b"0" * 100_000)})
            subprocess.run(["git", "-C", str(self.root), "push", "-q", "origin", f"{held}:refs/heads/develop"], check=True, capture_output=True)
            self.commit("Another, in its place", {"lib/large.gz": gzip.compress(b"1" * 100_000 + TOKEN.encode())})
            status, out, _ = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref()), (1, held))
        self.assertIn("lib/large.gz: holds compressed-beyond-scan ×1", out)


class ReviewedAgain(Sandbox):
    """What a second independent review found in the fixes to the first (2026-12-02)."""

    @cost("tool")
    def test_a_commit_the_remote_took_with_no_answer_is_one_jj_no_longer_rewrites(self):
        self.bootstrapped()
        head = self.commit("first", {"lib/b.txt": "two\n"})
        real = checkpoint.git
        seen = lambda: subprocess.run(["git", "-C", str(self.root), "rev-parse", "refs/remotes/origin/develop"], capture_output=True, text=True).stdout.strip()
        before = seen()

        def lossy(s, *args, **kwargs):
            r = real(s, *args, **kwargs)
            if args[0] == "push":  # the remote took it and the answer never came: git does not move its view of the remote then
                real(s, "update-ref", "refs/remotes/origin/develop", before)
                return subprocess.CompletedProcess(r.args, 128, b"", b"fatal: the remote end hung up unexpectedly")
            return r
        with mock.patch.object(checkpoint, "git", lossy):
            status, _, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual((status, self.remote_ref(), seen()), (0, head, head), err)
        self.assertEqual(self.jj("log", "--no-graph", "-r", head, "-T", "immutable").strip(), "true")

    @cost("tool")
    def test_what_a_push_that_never_left_meant_to_record_is_dropped_when_a_later_push_publishes_the_commit(self):
        self.bootstrapped()
        first = self.commit("first", {"lib/b.txt": "two\n"})
        # The network is down: the push did not go out, and the remote could not be read either. Nothing is known.
        with mock.patch.object(checkpoint, "push", lambda s, sha, branch, expected: (None, "made up: no route to the remote")):
            status, _, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual(status, 1)
        self.assertIn("not known whether origin took the push", err)
        self.assertTrue(checkpoint.intent_path(sync.services(), first).exists())
        second = self.commit("second", {"lib/c.txt": "three\n"})
        self.assertEqual((self.run_checkpoint("--rev", "@-")[0], self.remote_ref()), (0, second))
        # The second push published both commits, and its receipt covers both: nothing waits to be written of the first.
        self.assertFalse(checkpoint.intent_path(sync.services(), first).exists())
        third = self.commit("third", {"lib/d.txt": "four\n"})
        self.assertEqual((self.run_checkpoint("--rev", "@-")[0], self.remote_ref()), (0, third))
        self.assertFalse(checkpoint.receipt_path(sync.services(), first).exists())  # no receipt of a push that never happened
        self.assertEqual(json.loads(checkpoint.receipt_path(sync.services(), second).read_text())["scan"]["commits"], 2)
        # A push given up on as unanswered may still land: it is not said to have failed, and what it would record stays.
        real = checkpoint.git

        def slow(s, *args, **kwargs):
            if args[0] == "push":
                raise subprocess.TimeoutExpired(args, 600)
            return real(s, *args, **kwargs)
        with mock.patch.object(checkpoint, "git", slow):
            done, how = checkpoint.push(sync.services(), third, "develop", third)
        self.assertEqual(done, True)  # the remote holds it: settled by reading
        fourth = self.commit("fourth", {"lib/e.txt": "five\n"})
        with mock.patch.object(checkpoint, "git", slow):
            done, how = checkpoint.push(sync.services(), fourth, "develop", third)
        self.assertEqual((done, "did not answer in time" in how), (None, True))

    @cost("tool")
    def test_a_checkpoint_says_that_it_waits_for_another_and_gives_up_on_one_that_never_ends(self):
        import fcntl
        self.bootstrapped()
        self.commit("first", {"lib/b.txt": "two\n"})
        folder = sync.STATE / "checkpoints"
        folder.mkdir(parents=True, exist_ok=True)
        with open(folder / "lock", "w") as held, mock.patch.object(checkpoint, "LOCK_WAIT", 0.5):
            fcntl.flock(held, fcntl.LOCK_EX)
            status, _, err = self.run_checkpoint("--rev", "@-")
        self.assertEqual(status, 1)
        self.assertIn("another checkpoint is at work on this machine: waiting for it", err)
        self.assertIn("not checkpointed: another checkpoint has held this machine's lock", err)
        self.assertEqual(self.run_checkpoint("--rev", "@-")[0], 0)  # and with the lock free it goes


class Opened(unittest.TestCase):
    def test_text_in_utf16_or_utf32_is_read_as_its_text_and_ordinary_bytes_are_left_as_they_are(self):
        text = "a line of text\nand another one\n"
        for codec in ("utf-16", "utf-16-le", "utf-16-be", "utf-32", "utf-32-le", "utf-32-be"):
            self.assertIn(text.replace("\n", "").encode()[:14], checkpoint.opened(text.encode(codec)).replace(b"\n", b""), codec)
        binary = b"\x7fELF\x02\x01" + bytes(range(256)) + "a made-up wide string".encode("utf-16-le") + bytes(range(255, 0, -1))
        self.assertIn(b"a made-up wide string", checkpoint.opened(binary))  # a wide string inside a binary
        for plain in (text.encode(), b"\x00\x01\x02\x03" * 64, b"", bytes(range(256)) * 4):
            self.assertEqual(checkpoint.opened(plain), plain)

    def test_every_stream_of_a_file_and_what_follows_the_last_is_read(self):
        import bz2
        import lzma
        two = lzma.compress(b"first\n") + lzma.compress(b"second\n") + b"after the streams\n"
        self.assertEqual(checkpoint.opened(two), b"first\n\nsecond\n\nafter the streams\n")
        self.assertEqual(checkpoint.POLICY, 6)  # the verdicts kept while these were read in their stored form are answers no more
        self.assertEqual(checkpoint.opened(bz2.compress(b"one\n") + bz2.compress(b"two\n")), b"one\n\ntwo\n")
        self.assertEqual(checkpoint.opened_or_why(lzma.compress(b"x" * 9000)[:-20]), (None, checkpoint.CLOSED))
        with mock.patch.object(checkpoint, "OPENED_MAX", 1000):
            self.assertEqual(checkpoint.opened_or_why(lzma.compress(b"x" * 9000)), (None, checkpoint.UNREAD))
            self.assertEqual(checkpoint.opened_or_why(lzma.compress(lzma.compress(b"x" * 9000))), (None, checkpoint.UNREAD))

    def test_a_member_after_zero_padding_is_opened_as_the_repositorys_own_reader_opens_it(self):
        import gzip
        padded = gzip.compress(b"first\n") + b"\0" * 16 + gzip.compress(b"export GH_TOKEN=" + TOKEN.encode() + b"\n")
        self.assertIn(TOKEN.encode(), gzip.decompress(padded))  # Python's reader, which the tools read a pack with
        self.assertIn(TOKEN.encode(), checkpoint.opened(padded))  # until 2026-12-02: scanned in its compressed form alone
        self.assertEqual(checkpoint.opened(gzip.compress(b"first\n") + b"\0" * 16 + b"tail"), b"first\n\n" + b"\0" * 16 + b"tail")
        self.assertGreaterEqual(checkpoint.POLICY, 5)  # and the verdicts kept from the earlier reading are answers no more

    def test_a_gzip_that_breaks_off_gives_what_it_held_up_to_the_byte_that_is_wrong(self):
        import gzip
        text = os.urandom(150_000).hex().encode() + b"\nexport GH_TOKEN=" + TOKEN.encode() + b"\n"
        whole = gzip.compress(text)
        self.assertGreater(len(whole), 2 * checkpoint.OPENED_STEP)  # opened in several steps
        self.assertEqual(checkpoint.opened(whole), text + b"\n")
        self.assertEqual(checkpoint.opened(whole + gzip.compress(b"second") + b"tail"), text + b"\nsecond\ntail")
        wrong = bytearray(whole)
        wrong[-6] ^= 0xFF  # its check sum: `zcat` prints every byte and then complains
        got = checkpoint.opened(bytes(wrong))
        self.assertTrue(got.startswith(text))  # until 2026-12-02: the compressed bytes alone, with nothing of the text
        self.assertTrue(got.endswith(bytes(wrong)))
        damaged = bytearray(whole)
        damaged[len(whole) // 2] ^= 0xFF  # a block in the middle
        got = checkpoint.opened(bytes(damaged))
        self.assertEqual(got[:len(text) // 4], text[:len(text) // 4])
        self.assertEqual(checkpoint.opened(whole[:len(whole) // 2])[:1000], text[:1000])  # cut short: what there is of it
        with mock.patch.object(checkpoint, "OPENED_MAX", len(text) - 1):
            self.assertIsNone(checkpoint.opened(whole))
            self.assertIsNone(checkpoint.opened(bytes(wrong)))
        self.assertEqual(checkpoint.opened(b"not gzip"), b"not gzip")


class Names(unittest.TestCase):
    def test_unsafe_names(self):
        for path in ("a/../b", "a//b", ".git/config", "a/.GIT/x", "a\\b", "a\x07b", "a/b ", "x" * 300):
            self.assertIsNotNone(checkpoint.unsafe_name(path), path)
        for path in ("lib/src/main.rs", "examples/359-eclipse-boolean-list-insertion/README.md", ".gitignore", "a b/c.d"):
            self.assertIsNone(checkpoint.unsafe_name(path), path)

    def test_raw_payload_paths(self):
        for path in ("llm-dlc/traces/abc/logs/x.jsonl.gz", "verification/.state/runs/j/logs/1.log", "sub/.env.local",
                     "home/originals/spool/ordinary/ab/x.gz", "conf/r2-originals-writer", "x/.claude/projects/p/s.jsonl"):
            self.assertTrue(checkpoint.path_problems(path), path)
        for path in ("llm-dlc/traces/abc/manifest.json", "verification/results/j/logs/1.log", "docs/.env.example", "llm-dlc/tools/artifacts.py"):
            self.assertEqual(checkpoint.path_problems(path), [], path)


if __name__ == "__main__":
    unittest.main()
