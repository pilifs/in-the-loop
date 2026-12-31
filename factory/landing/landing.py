"""Land a run through the canonical writer and prepare idle workspaces for the next run.

The writer admits the exact producer revision, checks ownership and prepares any merge in isolation.
Its receipt can already exist when the local checkout still needs refreshing. Keep the receipt and
workspace view together. The writer tracks follow-up work separately from the admission.

The queue may already have opened a timing record for this run. A manual landing opens its own.
Workspace preparation also works in a checkout whose line is still the default workspace's parent.
"""
from __future__ import annotations

import decisions

import contextlib
import fcntl
import hashlib
import os
import subprocess
import sys
from pathlib import Path

from factory.base import repository_lock
from factory.landing import landing_timing as timing
from session_table import INDEX_BEGIN, INDEX_END, outside_table  # noqa: F401  Others read it through this module.
from run_common import Problem, Run, jj, loops_in, working_parents, workspaces
from factory.landing import merge_resolution
# The conflict rules are merge_resolution's, which a hand merge uses too; these names stay readable here.
from factory.landing.merge_resolution import TABLE_README, generated, listed_conflicts  # noqa: F401  Others read it through this module.


def conflicted(where: Path, revision=None) -> list[str]:
    """The files of the working copy that are in conflict (merge_resolution.conflicted, through this module's jj)."""
    return merge_resolution.conflicted(where, revision, jj=jj)


def commit_id(where: Path, rev: str) -> str:
    if rev == "@-":
        return working_parents(where)[0]
    result = jj(where, "log", "--no-graph", "-r", rev, "-T", 'commit_id ++ "\n"', snapshot=False)
    ids = result.stdout.split()
    if result.returncode or not ids:
        raise Problem(f"no revision {rev}: {result.stderr.strip()}")
    if len(ids) != 1:
        raise Problem(f"{rev} names {len(ids)} commits; one committed revision is required")
    return ids[0]


def is_ancestor(where: Path, a: str, b: str) -> bool:
    return bool(jj(where, "log", "--no-graph", "-r", f"{a} & ::{b}", "-T", "commit_id", snapshot=False).stdout.strip())


def regenerable(root: Path, path: str) -> bool:
    """Whether an uncommitted change to PATH in the working copy is only what sync.py writes: a generated file, and
    of llm-dlc/README.md, which people edit too, only its session table."""
    if not generated(path):
        return False
    if path != TABLE_README:
        return True
    before = jj(root, "file", "show", "-r", "@-", path, snapshot=False)
    try:
        now = (root / path).read_text()
    except OSError:
        return False
    return before.returncode == 0 and outside_table(before.stdout) == outside_table(now)


def sync_lock_path(root: Path) -> Path:
    """The lock sync.py takes on this repository for every command that writes (its Operation): keyed by the
    repository's path, under the local state."""
    state = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "llm-traces"
    return state / "locks" / (hashlib.sha256(str(root.resolve()).encode()).hexdigest()[:16] + ".lock")


@contextlib.contextmanager
def sync_lock(root: Path):
    """Hold sync.py's lock on the repository across jj steps that rewrite the default working copy, so that no
    sync.py commit (the watcher's own session's, a loop's) runs between them. Never across a call of sync.py,
    which takes the lock itself and would wait for this one. Asked for twice by the same thread, it is an error."""
    def take(fd):
        with timing.stage(timing.WAITS, "sync-lock"):  # another session's sync.py command holds it meanwhile
            fcntl.flock(fd, fcntl.LOCK_EX)
    with repository_lock.held(sync_lock_path(root), take):
        yield


def _canonical_line_tip(root: Path) -> str | None:
    from factory.briefs import queue_state

    return queue_state.writer_tip(root)


def merged_in(root: Path, workspace: str) -> bool:
    tip = _canonical_line_tip(root) or commit_id(root, "@-")
    return is_ancestor(root, commit_id(root, f"{workspace}@-"), tip)


def unlanded_workspace(workspace: str) -> str:
    return f"the workspace {workspace} has commits the line lacks: land its run first"


def start_obstruction_cleared(root: Path, step: str, workspace: str, problem: str) -> bool:
    """Recheck just the old ancestry refusal. The start still runs every onto_line check."""
    if not workspace or problem != f"{step}: {unlanded_workspace(workspace)}":
        return False
    try:
        return merged_in(root, workspace)
    except (Problem, OSError):
        return False


def onto_line(root: Path, workspace: str) -> str:
    """The workspace, moved to the line's last commit so that a run starts from everything landed: refused while it
    holds uncommitted work or commits the line lacks, or a loop is at work in it. A workspace that does not exist yet is
    made by `start`."""
    known = workspaces(root)
    if workspace not in known:
        return "made by the run's start"
    folder = known[workspace]
    if folder is None or not folder.is_dir():
        raise Problem(f"jj knows the workspace {workspace} but not its folder")
    if canonical := _canonical_line_tip(root):
        heads = [canonical]
    else:
        heads = jj(root, "log", "--no-graph", "-r", "@-", "-T", 'commit_id ++ "\n"').stdout.split()
    if len(heads) != 1:
        raise Problem("the default workspace is in the middle of a merge: commit it first")
    incoming = commit_id(root, f"{workspace}@-")
    if incoming == heads[0]:
        return "on the line already"
    if at_work := loops_in(folder):
        raise Problem(f"a loop is at work in the workspace {workspace} (pid {at_work[0]}): it stays where it is")
    dirty = [f for f in jj(folder, "diff", "-r", "@", "--name-only").stdout.splitlines() if f.strip()]
    left = [f for f in dirty if not regenerable(folder, f)]
    if left:
        raise Problem(f"the workspace {workspace} has uncommitted files ({', '.join(left[:5])}): land or finish them first")
    if not is_ancestor(root, incoming, heads[0]):
        raise Problem(unlanded_workspace(workspace))
    if dirty:
        jj(folder, "restore", "--", *dirty)  # generated trace output only: sync.py writes it again
    r = jj(folder, "new", heads[0])
    if r.returncode != 0:
        raise Problem(f"could not move the workspace {workspace} onto the line: {r.stderr.strip()}")
    return f"moved onto {heads[0][:12]}"


def pending_decision_paths(run: Run) -> list[str]:
    """Validate this run’s appended conductor decisions and prepare its generated page."""
    root = run.root
    directory = root / "llm-dlc/decisions"
    if not directory.is_dir():
        return []
    name = "single-" + (getattr(run, "name", None) or run.dir.name.removeprefix("single-"))
    record = directory / (name + ".jsonl")
    page = record.with_suffix(".md")
    paths = [str(p.relative_to(root)) for p in (record, page)]
    diff = jj(root, "diff", "--name-only", "--", *paths)
    if diff.returncode:
        raise Problem("could not check the watcher's pending decision record: " + diff.stderr.strip())
    if paths[0] not in diff.stdout.splitlines():
        return []  # a generated-page-only change follows the ordinary landing projection
    parents = working_parents(root)
    if len(parents) != 1:
        raise Problem("the default working copy is a merge in progress; finish it before committing decisions")
    listed = jj(root, "file", "list", "-r", parents[0], "--", paths[0], snapshot=False)
    if listed.returncode or not record.is_file():
        raise Problem(f"could not read the watcher's decision record {paths[0]}")
    old = ""
    if listed.stdout.strip():
        base = jj(root, "file", "show", "-r", parents[0], paths[0], snapshot=False)
        if base.returncode:
            raise Problem(f"could not read the committed decision record {paths[0]}")
        old = base.stdout
    new = record.read_text()
    if not new.startswith(old):
        raise Problem(f"{paths[0]} changes previously recorded decisions; review it before landing")
    try:
        previous = decisions.parse(old, paths[0])
        rows = decisions.parse(new, paths[0])
    except decisions.RecordError as exc:
        raise Problem(str(exc)) from exc
    errors = decisions.record_problems(name, rows, paths[0])
    if errors:
        raise Problem(errors[0])
    appended = rows[len(previous):]
    if not appended or any(r["kind"] != "decision" or (r.get("decision") or {}).get("by") not in (None, "conductor")
                           for r in appended):
        raise Problem(f"{paths[0]} needs its author's commit before landing")
    expected = decisions.render(name, rows)
    if page.exists() and page.read_text() not in (expected, decisions.render(name, previous)):
        raise Problem(f"{paths[1]} contains edits beyond this run's generated decision page")
    if not page.exists() or page.read_text() != expected:
        page.write_text(expected)
    return paths


def commit_pending_decisions(run: Run) -> None:
    paths = pending_decision_paths(run)
    if not paths:
        return
    root = run.root
    sync = root / "llm-dlc/tools/sync.py"
    result = subprocess.run([sys.executable, str(sync), "commit", "--only", *paths,
                             "-m", f"Record the watcher's decisions on {run.name}", "-m",
                             "Keep the pending decision entries and their generated view before landing the run."],
                            cwd=root, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if result.returncode:
        raise Problem("committing the watcher's decisions: " + (result.stderr or result.stdout)[-600:])


def land(run: Run, workspace: str, message: tuple[str, str] | None = None, *, attempts=1) -> dict:
    """Ask the installed writer to admit WORKSPACE. Only the writer may change the line."""
    from factory.landing import writer_workspace

    authority = writer_workspace.configured(run.root)
    if authority is None:
        raise Problem("landing requires the canonical writer. Check the integration checkout with "
                      "python3 llm-dlc/tools/sync.py writer status")
    name = getattr(run, "name", None) or run.dir.name
    with timing.attempt(run.dir, run=name, workspace=workspace) as attempt:
        with timing.stage("landing", "canonical admission and checkout"):
            result = writer_workspace.land(run, workspace, message, authority, attempts=attempts)
        timing.note_landed(result["landed"])
    result["timing"] = timing.brief(attempt.record or attempt.summary())
    return result


def movement(*, already: bool, forward: bool) -> str:
    """Choose from the two ancestry facts. Equal heads count as already on the line."""
    if already:
        return "already"
    return "forward" if forward else "merge"
