"""Read Git objects in pages or streams. Callers own policy, verdicts and when to fall back to jj."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
import re
import subprocess
import threading
import time
from pathlib import Path

from .measure import perf


def jj_git_directory(repo: Path) -> Path | None:
    """The shared object store of a jj workspace without a colocated Git working tree."""
    pointer = Path(repo) / ".jj/repo"
    try:
        store = (pointer if pointer.is_dir() else pointer.parent / pointer.read_text().strip()) / "store"
        git_dir = (store / (store / "git_target").read_text().strip()).resolve()
        return git_dir if (git_dir / "objects").is_dir() else None
    except (OSError, ValueError):
        return None


_OFFLINE = ContextVar("git_objects_offline", default=False)


@contextmanager
def offline():
    """Keep a local comparison local, including object reads in a partial clone."""
    token = _OFFLINE.set(True)
    try:
        yield
    finally:
        _OFFLINE.reset(token)


def git_command(repo: Path):
    root = Path(repo)
    cmd = ["git", "-C", str(root)]
    if _OFFLINE.get():
        cmd.extend(["--no-lazy-fetch", "--no-replace-objects", "--no-optional-locks",
                    "-c", "protocol.allow=never", "-c", "log.showSignature=false"])
    if not (root / ".git").exists() and (target := jj_git_directory(root)):
        cmd += ["--git-dir=" + str(target), "--work-tree=" + str(root.resolve())]
    return cmd


def git(repo: Path, *args: str, data: bytes | None = None, timeout: float = 120, meter=perf, pass_fds=()) -> subprocess.CompletedProcess:
    started = time.perf_counter()
    try:
        return subprocess.run([*git_command(repo), *args], input=data, capture_output=True, timeout=timeout, pass_fds=pass_fds)
    finally:
        meter.count(f"subprocess git {args[0]}")
        meter.count(f"subprocess git {args[0]} seconds", time.perf_counter() - started)


def read(git, kind: str, name: str):
    return git("cat-file", kind, name)


def has_commit(git, name: str) -> bool:
    return git("cat-file", "-e", f"{name}^{{commit}}").returncode == 0


def batch_check(git, fields: str, names: bytes):
    return git("cat-file", "--batch-check=" + fields, data=names, timeout=600)


def git_blob_id(data: bytes, length: int) -> str:
    """The id git gives a file with this content: SHA-1, or SHA-256 in a repository whose object
    ids have 64 digits."""
    return hashlib.new("sha1" if length == 40 else "sha256", b"blob %d\0" % len(data) + data).hexdigest()


def commit_objects(git, commits: list[str], page_size: int):
    """(commit, header, message) of every commit named, from the objects themselves, a page at a time: the lines
    before the first empty one (tree, parents, author, committer, whatever else was written there) and all that
    follows it. What a push publishes is the object. `git log --format=%B`, which this read until 2026-12-02, gives
    a message up to its first NUL and nothing of the header, so text after a NUL, and a credential in an author's
    name, went out unread. The 5,000 commits a single call was once cut to left a longer range's messages unread."""
    for at in range(0, len(commits), page_size):
        page = commits[at:at + page_size]
        r = git("cat-file", "--batch", data="".join(c + "\n" for c in page).encode(), timeout=600)
        if r.returncode:
            raise RuntimeError(f"git cat-file: {r.stderr.decode(errors='replace').strip()[:300]}")
        out, pos = r.stdout, 0
        for sha in page:
            end = out.find(b"\n", pos)
            head = out[pos:end].split() if end >= 0 else []
            if len(head) != 3 or head[1] != b"commit" or head[0].decode() != sha:
                raise RuntimeError(f"git gave no commit for {sha[:12]}: the commits a push would expose were not read whole")
            size = int(head[2])
            body = out[end + 1:end + 1 + size]
            if len(body) != size:
                raise RuntimeError(f"git gave {len(body):,} of the {size:,} bytes of commit {sha[:12]}")
            pos = end + 1 + size + 1
            header, _, message = body.partition(b"\n\n")
            yield sha, header.decode(errors="replace"), message.decode(errors="replace")


def batch_process(repo: Path, names, *, stderr=None):
    """Feed object names concurrently so a full pipe on either side cannot stop the reader."""
    proc = subprocess.Popen([*git_command(repo), "cat-file", "--batch"], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL if _OFFLINE.get() else stderr)

    def feed():
        try:
            with proc.stdin:
                for name in names:
                    proc.stdin.write(name.encode() + b"\n")
        except OSError:
            pass  # The reader decides what a missing or truncated response means.

    threading.Thread(target=feed, daemon=True).start()
    return proc


def tree_files(repo: Path, jj, wanted: list[tuple[str, str]], reduce=None) -> dict[tuple[str, str], bytes | None]:
    """The content of each (commit SHA, path) in the repository, None where the commit has no such
    file: what `jj file show -r COMMIT PATH` prints, read for all of them by one `git cat-file
    --batch` from the colocated git store. A commit git does not have (or no git at all) is read
    with jj instead.

    The answers are read from git one at a time, and with `reduce` each file's content is replaced by
    `reduce(content)` as it is read, so a caller that needs one fact of each file holds one file at a time.
    Until 2026-12-03 the whole answer was held at once, and again in the slices taken from it: `check` asks for
    the manifest in the tree of every traced commit, a session's manifest grows with each of its commits, and the
    first check after a change to the tools, which read them all again, took over 14 GB on this repository and was
    killed in a run's 20 GB (it had been the 211 s of each such commit before that)."""
    wanted = list(dict.fromkeys(wanted))
    commits = list(dict.fromkeys(c for c, _ in wanted))
    out: dict[tuple[str, str], bytes | None] = {}
    names = [f"{c}^{{commit}}" for c in commits] + [f"{c}:{path}" for c, path in wanted]
    replies: list[tuple[str | None, object]] = []
    try:
        started = time.perf_counter()
        proc = batch_process(repo, names, stderr=subprocess.DEVNULL)
        try:
            for i in range(len(names)):  # "<oid> <type> <size>\n<content>\n", or "<name> missing\n" and the like
                header = proc.stdout.readline()
                if not header.endswith(b"\n"):
                    break
                parts = header.rstrip(b"\n").split(b" ")
                if len(parts) == 3 and re.fullmatch(rb"[0-9a-f]{40,64}", parts[0]) and parts[2].isdigit():
                    size = int(parts[2])
                    data = proc.stdout.read(size)
                    if len(data) != size or proc.stdout.read(1) != b"\n":
                        break
                    kind = parts[1].decode()
                    replies.append((kind, (reduce(data) if reduce is not None else data) if kind == "blob" and i >= len(commits) else None))
                    del data
                else:
                    replies.append((None, None))
        finally:
            proc.stdout.close()
            if proc.wait() != 0:
                replies = []
        perf.count("subprocess git cat-file")
        perf.count("subprocess git cat-file seconds", time.perf_counter() - started)
    except (OSError, ValueError, subprocess.SubprocessError):
        replies = []
    if len(replies) == len(names):
        present = {c for c, (kind, _) in zip(commits, replies) if kind == "commit"}
        for (c, path), (kind, data) in zip(wanted, replies[len(commits):]):
            if c in present:
                out[c, path] = data if kind == "blob" else None
    for c, path in wanted:
        if (c, path) not in out:
            r = jj("file", "show", "-r", c, path)
            out[c, path] = (r.stdout.encode() if reduce is None else reduce(r.stdout.encode())) if r.returncode == 0 else None
    return out


def blobs(repo: Path, todo):
    """Yield whole blobs in order. A truncated read or nonzero exit invalidates the batch."""
    proc = batch_process(repo, (oid for oid, _ in todo))
    cut = None
    try:
        for oid, size in todo:
            header = proc.stdout.readline().split()
            whole = len(header) == 3 and header[0].decode() == oid and header[1] == b"blob"
            data = proc.stdout.read(int(header[2])) if whole else b""
            if not whole or len(data) != int(header[2]) or proc.stdout.read(1) != b"\n":
                cut = oid
                break
            yield oid, size, data
    finally:
        proc.stdout.close()
        ended = proc.wait()
    if cut or ended:
        # git died, or gave less than the blob: what was read of it is not the blob, and "nothing found" in a
        # part of it used to be kept as the blob's verdict for every later checkpoint.
        raise RuntimeError(f"git ended (exit {ended}) before {'blob ' + cut[:12] if cut else 'the last blob'} was read whole: "
                           "nothing of this reading is kept")
