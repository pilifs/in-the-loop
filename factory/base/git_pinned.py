"""Files and paths of one commit, read from the Git store. The working copy never matters."""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Sequence


class GitPinned:
    """Read-only reader for Git objects at one pinned 40-hex commit SHA."""

    def __init__(self, repo_root: Path, rev: str) -> None:
        self.repo_root = Path(repo_root).resolve()
        self.sha = self._git_text("rev-parse", "--verify", f"{rev}^{{commit}}").strip()
        if not re.fullmatch(r"[0-9a-f]{40}", self.sha):
            raise ValueError(f"git_sha must be 40 lowercase hex chars, got {self.sha!r}")

    def _env(self) -> dict[str, str]:
        env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE")}
        env["GIT_OPTIONAL_LOCKS"] = "0"
        return env

    def _git_bytes(self, *args: str, input_bytes: bytes | None = None) -> bytes:
        proc = subprocess.run(
            ["git", "-C", str(self.repo_root), "--no-replace-objects", *args],
            input=input_bytes,
            capture_output=True,
            check=True,
            env=self._env(),
        )
        return proc.stdout

    def _git_text(self, *args: str, input_text: str | None = None) -> str:
        raw = self._git_bytes(
            *args,
            input_bytes=input_text.encode("utf-8") if input_text is not None else None,
        )
        return raw.decode("utf-8", errors="replace")

    def list_paths(self, *prefixes: str) -> list[str]:
        args = ["ls-tree", "-r", "-z", "--name-only", self.sha]
        if prefixes:
            args.extend(["--", *prefixes])
        return [os.fsdecode(p) for p in self._git_bytes(*args).split(b"\0") if p]

    def regular_paths(self, paths: Sequence[str]) -> set[str]:
        """Check mode and exact path in this pin without materializing large evidence files."""
        files = set()
        for offset in range(0, len(paths), 128):
            raw = self._git_bytes("--literal-pathspecs", "ls-tree", "-z", self.sha,
                                  "--", *paths[offset:offset + 128])
            for row in filter(None, raw.split(b"\0")):
                meta, path = row.split(b"\t", 1)
                if meta.startswith((b"100644 blob ", b"100755 blob ")):
                    files.add(os.fsdecode(path))
        return files.intersection(paths)

    def read_many(self, paths: Sequence[str]) -> dict[str, bytes]:
        if not paths:
            return {}
        unique_paths = list(dict.fromkeys(paths))
        if any("\0" in path for path in unique_paths):
            raise ValueError("a Git path cannot contain NUL")
        # A newline in a filename would split the request and shift every reply
        # after it. Only batches with such names need Git's newer -Z protocol.
        nul = any("\n" in path for path in unique_paths)
        separator = "\0" if nul else "\n"
        spec = os.fsencode("".join(f"{self.sha}:{p}{separator}" for p in unique_paths))
        buf = self._git_bytes("cat-file", "--batch", *(["-Z"] if nul else []), input_bytes=spec)
        result: dict[str, bytes] = {}
        pos = 0
        total = len(buf)
        for path in unique_paths:
            if pos >= total:
                break
            nl = buf.index(ord(separator), pos)
            header = buf[pos:nl].decode("utf-8", errors="replace")
            pos = nl + 1
            if header.endswith(" missing"):
                continue
            parts = header.split(" ")
            size = int(parts[2])
            result[path] = buf[pos : pos + size]
            pos += size + 1
        return result

    def read_text(self, path: str) -> str | None:
        raw = self.read_many([path]).get(path)
        return raw.decode("utf-8", errors="replace") if raw is not None else None

    def read_json(self, path: str) -> Any | None:
        text = self.read_text(path)
        if text is None:
            return None
        try:
            return json.loads(text)
        except ValueError:
            return None

    def diff_paths(self, old_sha: str, new_sha: str | None = None) -> list[str]:
        target = new_sha or self.sha
        raw = self._git_bytes(
            "diff", "--no-ext-diff", "--name-only", "--no-renames", "-z", old_sha, target, "--"
        )
        return sorted(os.fsdecode(p) for p in raw.split(b"\x00") if p)
