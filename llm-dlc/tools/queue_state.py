"""Read, lock, merge and durably save the watcher queue. Readers may also resolve its committed line."""
from __future__ import annotations

import contextlib
import copy
import json
import os
from pathlib import Path
import sys

import queue_lock as locks
import queue_merge
from queue_settings import Problem, load_kinds
import run_common
import run_record

QUEUE = "llm-dlc/loop-summaries/queue.json"
LOCK_WAIT = float(os.environ.get("BRIEF_QUEUE_LOCK_WAIT") or 60)


def who(terminal=run_record.person_at_terminal) -> str:
    """Who changed the queue, for its log: a person at a terminal, or the session whose shell ran the command, named
    by the id its client gives it (sessions are published under those ids with their logs)."""
    if terminal():
        return "a person, at their terminal"
    if os.environ.get("CLAUDE_CODE_SESSION_ID"):
        return f"Claude Code session {os.environ['CLAUDE_CODE_SESSION_ID']}"
    if os.environ.get("CODEX_THREAD_ID"):
        return f"Codex thread {os.environ['CODEX_THREAD_ID']}"
    return "a session"


def watcher_root(root):
    if not (root / ".jj").exists():
        return root
    default = run_common.jj(root, "workspace", "root", "--name", "default", snapshot=False)
    if default.returncode or not default.stdout.strip():
        raise Problem("cannot locate the default workspace that owns the watcher's project queue")
    return Path(default.stdout.strip()).resolve()


def read(root: Path) -> dict:
    try:
        data = json.loads((root / QUEUE).read_text())
    except FileNotFoundError:
        data = {}
    except (OSError, ValueError) as exc:
        raise Problem(f"cannot read the existing queue at {root / QUEUE}: {exc}") from None
    if not isinstance(data, dict) or not isinstance(data.get("entries", []), list):
        raise Problem(f"invalid existing queue at {root / QUEUE}")
    data.setdefault("defaults", {})
    data.setdefault("entries", [])
    # The kinds' settings as their file has them now (KINDS): read with the queue each time, so `effective` needs
    # no path. The copy this leaves in the queue's own file is only what was last read, and is never read back.
    data.pop("kinds", None)
    if (kinds := load_kinds(root)) is not None:
        data["kinds"] = kinds
    return data


class Landed:
    """What is committed on the watcher's line: the one parent of the working-copy commit of the checkout the queue
    is kept in, read without a snapshot (--ignore-working-copy). So looking changes nothing, and a file that is only
    in a working copy (the watcher's own, or a run's workspace before it lands) is not there. `commit` is None,
    with `why`, when the line has no such commit."""

    def __init__(self, root: Path):
        self.root, self.commit, self.why = root, None, None
        if not (root / ".jj").exists():
            self.why = "this checkout is no jj repository: nothing is landed in it"
            return
        r = run_common.jj(root, "log", "--no-graph", "-r", "@-", "-T", 'commit_id ++ "\n"', snapshot=False)
        heads = r.stdout.split()
        if r.returncode != 0 or not heads:
            self.why = f"the line's last commit could not be read: {r.stderr.strip()[-300:] or 'jj named none'}"
        elif len(heads) > 1:
            self.why = "the working copy is a merge nobody has committed: the landed line is not one commit"
        else:
            self.commit = heads[0]

    @staticmethod
    def named(path: str) -> str:
        return "root-file:" + json.dumps(path, ensure_ascii=False)  # the path itself, never a pattern

    def files(self, paths: list[str]) -> set[str]:
        """Which of these files the landed commit holds, in one call."""
        paths = list(dict.fromkeys(paths))
        if not self.commit or not paths:
            return set()
        r = run_common.jj(self.root, "file", "list", "-r", self.commit, "--", *map(self.named, paths), snapshot=False)
        if r.returncode != 0:
            raise Problem(f"could not list the landed line's files: {r.stderr.strip()[-350:]}")
        return set(r.stdout.splitlines()) & set(paths)

    def json(self, path: str) -> dict | None:
        """A JSON file as the landed commit holds it: None when it is not there, or is no JSON object."""
        if not self.commit:
            return None
        r = run_common.jj(self.root, "file", "show", "-r", self.commit, "--", self.named(path), snapshot=False)
        if r.returncode != 0:
            return None
        try:
            value = json.loads(r.stdout)
        except ValueError:
            return None
        return value if isinstance(value, dict) else None


def _said(text: str) -> None:
    print(f"brief_queue.py: {text}", file=sys.stderr, flush=True)


@contextlib.contextmanager
def queue_lock(root: Path, what: str | None = None, wait: float | None = None, *, actor=None, say=_said):
    """The queue's own lock, and nothing else: who has it is beside it, and a wait for it ends."""
    path = root / QUEUE
    try:
        with locks.held(path.with_suffix(".lock"), name="the brief queue's lock", by=actor or who(),
                                      what=what or "a change to the queue",
                                      wait=LOCK_WAIT if wait is None else wait, say=say) as mine:
            yield mine
    except locks.Busy as busy:
        raise Problem(f"{busy}. Nothing was changed: run the command again") from None


def write(root: Path, data: dict):
    import attempts
    attempts.write_durably(root / QUEUE, data)


@contextlib.contextmanager
def locked(root: Path, what: str | None = None, *, lock=queue_lock, reader=read):
    """The queue, read and written under its lock: two sessions changing it at once would lose a change. For the
    queue's own read, change and write alone: nothing that lands, publishes or starts a run belongs in here. One
    command still commits inside it, `prove` (submit_project), so that an entry is in the queue only once its inputs
    are committed: a command behind it waits LOCK_WAIT at most and says who holds the lock."""
    with lock(root, what):
        data = reader(root)
        yield data
        write(root, data)


class Working:
    """The queue as a `next` works on it: read under the lock, changed outside it, and saved by bringing its changes
    together with what other commands changed meanwhile (queue_merge.merged). `data` is the one dictionary the
    handover's steps change; `save` leaves it holding the queue as saved, others' changes included."""

    def __init__(self, root: Path, *, lock=queue_lock, reader=read):
        self.lock, self.read = lock, reader
        self.root = root
        with self.lock(root, "reading the queue"):
            self.base = self.read(root)
        self.data = copy.deepcopy(self.base)

    def save(self, data: dict | None = None) -> dict:
        data = self.data if data is None else data
        # The one caller with work that is in no file yet (a landing made, a run started): it waits for the lock
        # until it has it, saying whom it waits for, where every other command gives up after LOCK_WAIT.
        with self.lock(self.root, "saving the queue", wait=float("inf")):
            theirs = self.read(self.root)
            merged = queue_merge.merged(self.base, data, theirs)
            if merged != theirs:
                write(self.root, merged)
        self.base = merged
        fresh = copy.deepcopy(merged)
        data.clear()
        data.update(fresh)
        return data



def everywhere(data: dict) -> list[dict]:
    """Every entry the queue knows, in the queue or set aside: a name or a source is taken when either list has it."""
    return [*(data.get("entries") or []), *(data.get("deadLetter") or [])]
