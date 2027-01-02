"""Evidence for a verification keeper operation, under the default workspace lock.

The private record is a write-ahead marker and a mailbox. A marker is never
evidence of admission. Only the writer receipt and the exact immutable tree
(or a committed parent in a legacy checkout) can establish that.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time

from factory.landing.commit_writer import Authority, LINE, WriterError, key, path_scope
from git_objects import git_blob_id
import held_results
from factory.briefs import queue_state
import run_common
from factory.landing import writer_workspace

STATE = "llm-dlc/loop-summaries/verification-keeper.json"
SCHEMA = "verification-keeper/v1"


def read(root):
    try:
        state = json.loads((root / STATE).read_bytes())
    except FileNotFoundError:
        return {"schema": SCHEMA, "pending": {}, "issues": {}, "mail": {}}
    if state.get("schema") != SCHEMA or any(not isinstance(state.get(k), dict) for k in ("pending", "issues", "mail")):
        raise WriterError("unknown verification keeper state")
    return state


def save(root, state):
    path = root / STATE
    path.parent.mkdir(parents=True, exist_ok=True)
    from factory.landing import writer_maintenance
    writer_maintenance.write(path, state)


def inventory(root, paths, length):
    """Bind regular files only, with literal names and Git's actual file modes."""
    entries = {}
    for path in path_scope(paths):
        file = root / path
        if file.resolve() != file.absolute() or not file.is_file():
            raise WriterError("missing or indirect keeper output " + path)
        mode = "100755" if file.stat().st_mode & 0o100 else "100644"
        data = file.read_bytes()
        if isinstance(paths, dict) and hashlib.sha256(data).hexdigest() != paths[path]:
            raise WriterError("keeper output changed before admission")
        entries[path] = [mode, git_blob_id(data, length)]
    if not entries:
        raise WriterError("empty keeper inventory")
    return entries


def verify_tree(authority, revision, names, expected):
    """Called both on the immutable jj snapshot before preparation and on readback."""
    entries = {}
    paths = path_scope(names)
    for start in range(0, len(paths), 150):
        raw = authority.call("--literal-pathspecs", "ls-tree", "-z", revision, "--", *paths[start:start + 150])
        for item in filter(None, raw.split(b"\0")):
            head, name = item.decode().split("\t", 1)
            mode, kind, blob = head.split()
            if kind != "blob" or mode not in ("100644", "100755"):
                raise WriterError("keeper inventory contains a non-file")
            entries[name] = [mode, blob]
    if not entries or sorted(entries) != paths or key(entries) != expected:
        raise WriterError("keeper file inventory changed before admission")


def admitted_files(root, files, *, accepted_at=None):
    """Recheck these exact receipt bytes on the current line and, for cleanup, at admission."""
    authority = writer_workspace.configured(root)
    if not authority:
        return False
    tip = authority.ref(LINE)
    expected = key(inventory(root, files, len(tip)))
    verify_tree(authority, tip, files, expected)
    if accepted_at and accepted_at != tip:
        verify_tree(authority, accepted_at, files, expected)
    return True


def accepted(root, pending):
    """An absent receipt is inconclusive even when sync returned success."""
    if not pending.get("submission"):
        return None
    if pending["canonical"]:
        authority = writer_workspace.configured(root)
        receipt = authority and authority.receipt(pending["submission"])
        if not receipt or receipt["state"] not in ("accepted", "satisfied"):
            return None
        tip = receipt["after"]
        if not authority.ancestor(tip, authority.ref(LINE)):
            raise WriterError("accepted keeper submission is outside the canonical line")
    else:
        authority = Authority(root)
        tip = run_common.working_parents(root)[0]
        if tip == pending["before"]:
            return None
    verify_tree(authority, tip, pending["paths"], pending["submission"].split("/")[-1])
    return tip


def over(root, pending, *, failure=""):
    """Whether no attempt of this submission has landed, and it can be made anew: the line had moved on each time, or the writer turned
    it away for a held result. With no attempt, only an explicit stale-parent refusal from this command is conclusive."""
    if not pending or not pending.get("submission") or not pending.get("canonical"):
        return False
    try:
        authority = writer_workspace.configured(root)
        if not authority or authority.receipt(pending["submission"]):
            return False
        attempts = authority.pending_receipt(pending["submission"])["attempts"]
        moved = authority.ref(LINE) != pending["before"]
    except (WriterError, OSError):    # an outcome that can't be read is no proof
        return False
    if not attempts:
        return moved and f"stale integration parent {pending['before']}. Current canonical tip is " in failure
    return all(
        one["state"] == "stale" or one["state"] == "blocked" and held_results.turned_away(one.get("reason")) for one in attempts)


def left_here(root, pending):
    """Whether the checkout still has exactly the files of this submission."""
    try:
        return key(inventory(root, pending["paths"], len(pending["before"]))) == pending["submission"].split("/")[-1]
    except (WriterError, OSError):
        return False


def on_the_line(root, pending):
    """Whether the line's tip has exactly these files, though the submission has no receipt: another commit brought them. Then nothing
    is left to ask for, whatever became of its attempts."""
    if not pending or not pending.get("submission") or not pending.get("canonical"):
        return False
    try:
        authority = writer_workspace.configured(root)
        if not authority or authority.receipt(pending["submission"]):
            return False
        verify_tree(authority, authority.ref(LINE), pending["paths"], pending["submission"].split("/")[-1])
        return True
    except (WriterError, OSError):
        return False


def follow(root):
    """Move the checkout to the line's tip, if somebody has landed since. Its uncommitted files stay. If the line has changed one of
    them too, nothing is moved and this is an error."""
    authority = writer_workspace.configured(root)
    if authority and run_common.working_parents(root)[0] != authority.ref(LINE):
        from factory.landing import landing

        with landing.sync_lock(root):
            writer_workspace.refresh(authority)


class Overtaken(WriterError):
    """Enough tries for one look."""


class Operation:
    """Serialize only public identifiers, allowed reason codes and receipt identities."""

    def __init__(self, root, state, proposal, owner, guard):
        self.root, self.state, self.proposal, self.owner, self.guard = root, state, proposal, owner, guard
        self.action = proposal["action"]
        self.pending = state["pending"].get(self.action)

    def begin(self, **facts):
        self.guard()
        self.pending = {**self.proposal, "owner": self.owner, "observedAt": time.time(), **facts}
        self.state["pending"][self.action] = self.pending
        save(self.root, self.state)

    def update(self, **facts):
        self.pending.update(facts)
        save(self.root, self.state)

    def admit(self, paths, title, body, ids):
        """Somebody else can land while this commit is made, and the writer then calls it stale. The same files are asked for again on
        the new tip, as `sync.py commit` does by itself. If the line has changed one of them, `follow` refuses: these bytes would undo
        the other commit."""
        root = self.root
        authority = writer_workspace.configured(root)
        if authority and queue_state.watcher_root(root) != root.resolve():
            raise WriterError("keeper admission requires the default workspace")
        first = None
        for _ in range(3):
            follow(root)
            before = authority.ref(LINE) if authority else run_common.working_parents(root)[0]
            entries = inventory(root, paths, len(before))
            submission = "keeper/" + self.action + "/" + key(entries)
            if submission != (first := first or submission):
                raise WriterError("keeper output changed before admission")
            self.update(submission=submission, before=before, paths=sorted(entries), effects=ids, canonical=bool(authority))
            try:
                return self.submit(title, body)
            except WriterError as error:
                if not (authority and authority.ref(LINE) != before and over(root, self.pending, failure=str(error))):
                    raise
        raise Overtaken("somebody else landed during each of three tries. Nothing of this has landed, and the next look asks again")

    def submit(self, title, body):
        """The same logical key can only pay for this frozen set of blobs."""
        pending, root = self.pending, self.root
        if tip := accepted(root, pending):
            return tip, None
        args = ["--submission", pending["submission"], "--expected", pending["before"]] if pending["canonical"] else []
        self.guard()
        result = subprocess.run([sys.executable, str(root / "llm-dlc/tools/sync.py"), "commit", *args,
                                 "--only", *pending["paths"], "-m", title, "-m", body],
                                cwd=root, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        failure = None
        if result.returncode:
            failure = (result.stderr or result.stdout or "").strip()[-600:] or f"commit exited {result.returncode}"
        if not (tip := accepted(root, pending)):
            raise WriterError(failure or "commit returned without the matching admitted files")
        self.update(admitted=tip)
        return tip, failure


def observe(root, state, action, rows, *, audience):
    """Only a successful observation can clear the previous occurrence of a condition."""
    from factory.briefs import writer_attention

    prior = state["issues"]
    active = {k: r for k, r in prior.items() if r["action"] != action}
    for row in rows:
        for job in row.get("jobs") or ["verification"]:
            occurrence = key([action, job, row["reason"], row.get("detailDigest")])
            token = json.dumps([job, row["reason"], None, occurrence])
            active[token] = prior.get(token) or {
                "job": job, "jobs": [job], "action": action, "state": row["state"],
                "key": row["key"], "source": "keeper", "level": "action", "reason": row["reason"],
                "occurrence": occurrence, "observedAt": time.time(), "reported": False,
            }
    if prior != active:
        if authority := writer_workspace.configured(root):
            writer_attention.observe(authority, {"jobActions": prior}, active, {})
        state["issues"] = active
        # A service may observe the repair before the watcher returns. Keep
        # that transition available independently of the active issue set.
        if not audience:
            for token, row in active.items():
                if token not in prior:
                    state.setdefault("notices", {})[token] = row
        save(root, state)
    fresh = []
    if audience:
        for row in active.values():
            if row["action"] == action and not row["reported"]:
                fresh.append(row)
                row["reported"] = True
        if fresh:
            save(root, state)
    return fresh
