"""Disposable Git objects for the watcher tests. No existing repository or remote can be selected."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile

from factory.base.refs import path_scope
from factory.services import watcher_gate_git as objects
from factory.services.watcher_gate_fixture import example, pin


class Lab:
    def __init__(self):
        self._temporary = tempfile.TemporaryDirectory(prefix="ordinary-gate-")
        self.root = Path(self._temporary.name).resolve()
        self.env = dict(PATH="/usr/bin:/bin", HOME=str(self.root), TMPDIR=str(self.root),
                        XDG_CONFIG_HOME=str(self.root/"config"), XDG_STATE_HOME=str(self.root/"state"),
                        XDG_CACHE_HOME=str(self.root/"cache"), ITL_ORIGINALS_CACHE=str(self.root/"archive"),
                        GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_ALLOW_PROTOCOL="file",
                        GIT_AUTHOR_NAME="Trial", GIT_COMMITTER_NAME="Trial",
                        GIT_AUTHOR_EMAIL="trial@example.invalid", GIT_COMMITTER_EMAIL="trial@example.invalid")
        self.call("init", "--bare", "--quiet", "--object-format=sha1", "--template=")

    def __enter__(self):
        return self

    def __exit__(self, *error):
        self._temporary.cleanup()

    def call(self, *args, data=None):
        return subprocess.run(["git", "--no-replace-objects", *args], input=data, cwd=self.root,
                              env=self.env, capture_output=True, check=True, timeout=4).stdout

    def commit(self, files, *parents):
        """FILES is a complete tree of path -> text or (mode, text)."""
        self.call("read-tree", "--empty")
        for path in path_scope(files):
            value = files[path]
            mode, text = ("100644", value) if type(value) is str else value
            blob = self.call("hash-object", "-w", "--stdin", data=text.encode()).decode().strip()
            self.call("update-index", "--add", "--cacheinfo", mode, blob, path)
        tree = self.call("write-tree").decode().strip()
        args = [arg for parent in parents for arg in ("-p", parent)]
        return self.call("commit-tree", tree, *args, "-m", "Invented contribution").decode().strip()

    def example(self, line, revision, *, base=None, candidate=None):
        x = example()
        tip = candidate or revision
        tree = self.call("show", "-s", "--format=%T", tip, "--").decode().strip()
        x.proposal.update(base=base or line, expectedLine=line, revision=revision, tree=tree, candidate=tip)
        from factory.rules.watcher_gates import scope
        x.proposal["scope"] = scope(x.proposal)
        x.objects = lambda: objects.inspect(self.call, x.proposal)
        pin(x, x.objects())
        return x
