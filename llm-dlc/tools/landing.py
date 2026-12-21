"""Bringing a workspace's commits to the default line, and trying a merge without making one.

A run whose agent works in a jj workspace of its own commits there, and its commits reach the default workspace's
line by `land` (single_run.py land NAME; the brief queue's handover):

  - moved forward when the line has not moved since the workspace was made, else by a merge whose generated trace
    files are regenerated (sync.py regenerate) and which sync.py commit records;
  - a merge that conflicts in real work is taken back and reported, and so is a move that meets another session's
    uncommitted files;
  - a review the line holds only as a submission's own record (the placeholder `prove` wrote, or the review it
    rendered at submission) is no real work of the line's: where the workspace's line publishes at that path, its
    side is taken, and the merge says so (`submission_sides`). Any other content there is a conflict as before;
  - trace output left uncommitted in the default working copy is nobody's work: it is dropped, and the next sync.py
    run writes it again;
  - a line that changes what only a person decides (the allow list, the reviewed findings) is not landed at all;
  - the session references of the landed commit are checked against its tree and the host archive;
  - when the landed line has a script under verification/ that the inventory lacks, or lacks one it lists, the
    inventory is rendered again (jobs/script_inventory.py --write) in a commit of its own, so that a run's new
    script has its row without anyone's hand.
  - what the landed reviews found (a claim registered as a remaining defect, a fix side that did not bear out its
    prediction, a question for the maintainers) reaches the one list of candidates for the register of upstream
    defects: verification/review-candidates.md is rendered again from every published review, in a commit of its
    own when that changed it (review_candidates.py).

Every attempt, a refused one too, leaves one line saying where its time went (landing_timing.py): the wait for the
writer apart, then each stage under it once (the rebase or merge, the checks, each generated-file projection by
name, the trace input check, the commits), and what no stage accounts for. `land` returns it as `timing`.

`onto_line` is the other direction: an idle workspace moved to the line's last commit, so that the next run there
starts from everything landed. `trial_merge` says which files two commits would conflict in, beside every working
copy, and leaves nothing behind.

Until 2026-11-27 this was part of the streams' controller, which is being retired (llm-dlc/retired.md). It is here
unchanged but for the words of a merge made without a message of its own.

Nothing in this file is a command. Standard library only, and project_pr.py for what a submission wrote.
"""
from __future__ import annotations

import queue_state
import dead_letter
import decisions

import contextlib
import fcntl
import hashlib
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

from queue_lock import writer
import landing_timing as timing
from session_table import INDEX_BEGIN, INDEX_END, outside_table
from run_common import Problem, Run, head_change, jj, store, working_parents, workspaces
import finding_numbers
import merge_resolution
# The conflict rules are merge_resolution's, which a hand merge uses too; these names stay readable here.
from merge_resolution import (CANDIDATES_PAGE, CONFLICT_LINE, SCRIPT_INVENTORY, TABLE_README, TRACE_FILES, generated,
                              listed_conflicts, submission_sides)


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
    which takes the lock itself and would wait for this one."""
    path = sync_lock_path(root)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
    try:
        with timing.stage(timing.WAITS, "sync-lock"):  # another session's sync.py command holds it meanwhile
            fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def check_logs(root: Path, rev: str = "@-") -> dict | None:
    """Check the integrated manifests and reachable trailers using host custody."""
    sync = root / "llm-dlc/tools/sync.py"
    if not sync.exists():
        return None
    cmd = [sys.executable, str(sync), "check", "--trace-inputs", "--json"]
    if rev != "@-":
        cmd += ["--at", rev]
    r = subprocess.run(cmd, cwd=root, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    try:
        report = json.loads(r.stdout)
        if not isinstance(report["problems"], list) or (r.returncode and not report["problems"]):
            raise ValueError("incomplete check")
        return {**report, "complete": r.returncode == 0}
    except (ValueError, KeyError, TypeError):
        raise Problem(f"the integrated trace check failed (exit {r.returncode}): "
                      f"{(r.stderr or r.stdout).strip()[-600:]}") from None


def _canonical_line_tip(root: Path) -> str | None:
    import queue_state

    try:
        return queue_state.writer_tip(root)
    except queue_state.Problem as exc:
        raise Problem(str(exc)) from exc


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
    holds uncommitted work or commits the line lacks. A workspace that does not exist yet is made by `start`."""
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


def land(run: Run, workspace: str, message: tuple[str, str] | None = None, at_work: bool = False, *, attempts=1) -> dict:
    """Bring WORKSPACE's line to the default workspace's (see the header), and the session logs it names. AT_WORK:
    its session is still working there, and what it has not committed stays there."""
    import writer_workspace
    if authority := writer_workspace.configured(run.root):
        name = getattr(run, "name", None) or run.dir.name
        with timing.attempt(run.dir, run=name, workspace=workspace) as attempt:
            with timing.stage("landing", "canonical admission and checkout"):
                result = writer_workspace.land(run, workspace, message, authority, attempts=attempts)
            timing.note_landed(result["landed"])
        result["timing"] = timing.brief(attempt.record or attempt.summary())
        return result
    sys.path.append(str(Path(__file__).resolve().parents[2] / "jobs"))
    from assembly_records import collector_lock
    common_store = store(run.root)
    shared = Path(common_store) if common_store else run.root / "verification/.state"
    # One record of where the attempt's time went, whatever its end (landing_timing.py). The queue's land step
    # opens it further out, so that what it does before and after the writer is in the same record; here it is
    # opened when nobody has (`single_run.py land` by hand).
    with timing.attempt(run.dir, run=getattr(run, "name", None) or run.dir.name, workspace=workspace) as attempt:
        attempt.asks()
        with writer(run.root), collector_lock(shared / "assembly-writer"):
            attempt.holds()
            try:
                if writer_workspace.configured(run.root):
                    raise Problem("the writer changed during landing. Retry the same workspace on the installed authority")
                if len(working_parents(run.root)) != 1:
                    raise Problem("the default working copy is a merge in progress; finish it or take it back before landing")
                commit_pending_decisions(run)
                out = integrate(run, workspace, message, at_work)
            finally:
                attempt.released()
    out["timing"] = timing.brief(attempt.record or attempt.summary())
    return out


def with_declared_writes(root, scope):
    """SCOPE with what its case declared it writes beyond its own folder, as the queue has it (the round's
    declaration, bound to the case's entries when the round was released). The marker in the worker's checkout is not
    asked for this: the session can write that file, and a scope it widened there would admit whatever it named."""
    try:
        data = queue_state.read(queue_state.watcher_root(root))
    except (OSError, ValueError, Problem):
        data = {}
    writes = sorted({w for e in dead_letter.everywhere(data) if e.get("project") == scope.get("case") and e.get("state") != "removed"
                     for w in (e.get("work") or {}).get("writes") or []})
    out = {k: v for k, v in scope.items() if k != "writes"}
    if writes:
        out["writes"] = writes
    return out


def phase_scope(root, run, folder: Path) -> dict:
    """What the phase at work in FOLDER, a Proof Workflow workspace, is held to at its landing: the identity its
    marker gives, checked against the run's own record, with the writes the queue's entry declares. The marker is a
    file in the session's own checkout. The run's record, which is not, says which case the run was started for: a
    marker that names another one would be checked against that case's rules. One definition for the landing and
    for the queue's look at whether a landing would still be refused (brief_queue.land_refusal)."""
    from assembly_records import worker
    scope = worker(folder)
    if not scope:
        raise Problem("the project workspace lacks its producer identity")
    started_for = run.read().get("scope") or {}
    if started_for and any(started_for.get(k) != scope.get(k) for k in ("case", "generation", "producer")):
        raise Problem(f"the workspace's producer identity names {scope.get('case')} ({scope.get('producer')}), and the run "
                      f"{run.name} was started for {started_for.get('case')} ({started_for.get('producer')}): nothing is landed")
    return with_declared_writes(root, scope)


def phase_files(root, folder: Path, scope: dict, incoming: str) -> None:
    """Refuses, as a Problem, a line INCOMING that changes what its phase may not (assembly_records.phase_outputs),
    read against the line as it is now."""
    from assembly_records import phase_outputs
    ours = commit_id(root, "@-")
    base = subprocess.run(["git", "merge-base", incoming, ours], cwd=root, capture_output=True, text=True, check=True).stdout.strip()
    # --no-renames: a file moved into the case's folder is a deletion where it was, and is asked as one.
    changed = subprocess.run(["git", "diff", "--no-renames", "--name-only", base, incoming], cwd=root, capture_output=True,
                             text=True, check=True).stdout.splitlines()

    def original(path, at=None):
        raw = subprocess.run(["git", "show", (at or base) + ":" + path], cwd=root, capture_output=True)
        return None if raw.returncode else raw.stdout
    try:
        phase_outputs(folder, scope, original, changed, lambda path: original(path, ours))
    except ValueError as exc:
        raise Problem(str(exc)) from None


def _preexisting_commit_errors(root: Path, before_rev: str, proc) -> list[str] | None:
    """When `sync.py commit` landed its commit and exited non-zero only on pre-existing trace-input errors
    already present on `before_rev`, return those sorted errors so the landing does not dead-letter on an
    unrelated pre-existing failure."""
    try:
        before_logs, after_logs = check_logs(root, rev=before_rev), check_logs(root, rev="@-")
    except Problem:
        return None
    error_lines = [line.split(" ", 1)[1].strip() for line in (proc.stdout + "\n" + proc.stderr).splitlines()
                   if line.startswith("ERROR ")]
    if (before_logs and after_logs and before_logs["problems"] and after_logs["problems"]
            and set(after_logs["problems"]) <= set(before_logs["problems"])
            and error_lines and set(error_lines) <= set(before_logs["problems"])):
        return sorted(set(after_logs["problems"]))
    return None


def integrate(run, workspace, message, at_work):
    root = run.root
    with timing.stage("checks", "incoming-conflicts"):
        incoming = commit_id(root, f"{workspace}@-")
        blocked = jj(root, "log", "--no-graph", "-r", f"(@-..{incoming}) & conflicts()", "-T",
                     'change_id.short(12) ++ "\\n"', snapshot=False)
        if blocked.returncode or blocked.stdout.strip():
            details = {p for rev in blocked.stdout.split() for p in conflicted(root, rev)}
            raise Problem(f"the incoming line has an unresolved conflict: {', '.join(sorted(details)) or blocked.stderr.strip()}")
    if workspace.startswith("proof-line-"):
        with timing.stage("checks", "phase-outputs"):
            folder = Path(run.read()["folder"])
            scope = phase_scope(root, run, folder)
            timing.identify(**{k: scope.get(k) for k in ("case", "generation", "producer")})
            phase_files(root, folder, scope, incoming)
    else:
        timing.skip("checks", "phase-outputs", "not a Proof Workflow phase's workspace")
    try:
        out = _land(run, workspace, message, at_work)
    except Problem as exc:
        # If the merge already landed on the canonical line (e.g. post-commit check failed after `sync.py commit`
        # recorded the merge), still bring verification/scripts.{json,md} up to date so a newly merged script does
        # not leave jobs/test_script_inventory.py broken on HEAD (Commons Text #768 / oopyyzlk).
        if getattr(exc, "landed", False):
            try:
                script_inventory(run.root, workspace)
            except Problem:
                pass
        raise
    timing.note_landed(out.get("landed") or "landed")  # the line has the work: a problem from here leaves it incomplete
    inventory_done = False
    try:
        with timing.stage("checks", "landed-tree"):
            if files := conflicted(root, "@-"):
                raise Problem(f"the integration writer found a conflicted landed tree: {', '.join(files)}")
        # The landing stands whatever this finds: a log or a binding that is missing is said in the result, with its
        # owner, and landing again asks again (it finds the line has the work, and checks its inputs again).
        with timing.stage("checks", "trace-inputs"):
            logs = check_logs(run.root)
        if logs is not None:
            out["logs"] = logs
        if workspace.startswith("proof-line-") and (run.root / "verification/test-costs/baseline.json.gz").exists():
            # This is inside the watcher's workspace writer. A retry after integration can rebuild the view alone.
            tool = run.root / "lib/tools/test_costs.py"
            with timing.stage("projections", "test-costs"):
                measured = subprocess.run([sys.executable, str(tool), "estimate"], cwd=run.root, capture_output=True, text=True)
                if measured.returncode:
                    raise Problem(f"source landed, cost projection still due: {measured.stderr[-500:]}")
                inventory = "lib/tests/costs.json"
                due = jj(run.root, "diff", "--name-only", "--", inventory).stdout.strip()
            if due:
                sync = run.root / "llm-dlc/tools/sync.py"
                with timing.stage("commits", "test-costs"):
                    wrote = subprocess.run([sys.executable, str(sync), "commit", "--only", inventory, "-m",
                                            "Project the integrated tests and their immutable timings"], cwd=run.root,
                                           capture_output=True, text=True)
                    if wrote.returncode:
                        committed = (not jj(run.root, "diff", "--name-only", "--", inventory).stdout.strip()
                                     and bool(jj(run.root, "diff", "-r", "@-", "--name-only", "--", inventory, snapshot=False).stdout.strip()))
                        if not (committed and _preexisting_commit_errors(run.root, "@--", wrote)):
                            raise Problem(f"source landed, recording the cost projection needs attention: {wrote.stderr[-500:]}")
            else:
                timing.skip("commits", "test-costs", "the cost projection changed nothing")
        else:
            timing.skip("projections", "test-costs", "not a Proof Workflow phase's workspace, or no cost baseline here")
        # After the cost projection: lib/tests/costs.json is a page that names scripts, so a render reads it too.
        inventory_done = True
        if (inventory := script_inventory(run.root, workspace)) is not None:
            out["scriptInventory"] = inventory
    except Problem:
        if not inventory_done:
            try:
                script_inventory(run.root, workspace)
            except Problem:
                pass
        raise
    # What the landed reviews found reaches the one list of candidates for the register of upstream defects here
    # (review_candidates.py): the page is rendered from every published review, and committed when that changed
    # it, as a commit of its own. The landing stands whatever this finds; a page still due is said in the result.
    import review_candidates
    with timing.stage("projections", "review-candidates"):
        listed = review_candidates.at_landing(run.root)
    if listed is not None and listed.get("changed") is not False:
        out["reviewCandidates"] = listed
    # The findings the landing brought get their numbers here, on the line and inside its writer lock
    # (finding_numbers.py): a commit of its own after the landing, as the inventory's is.
    with timing.stage("projections", "finding-numbers"):
        numbered = finding_numbers.at_landing(run.root)
    if numbered is not None and any(numbered.get(k) for k in ("numbered", "files", "clashes", "deferred", "skipped")):
        out["findingNumbers"] = numbered
    return out


# The scripts the inventory tool itself counts, from Git's index and nothing else: its own two functions, run in
# the landed checkout, so that what is a script is decided in one place. No caller is looked for.
TRACKED_SCRIPTS = ("import json, sys\nfrom pathlib import Path\nsys.path.insert(0, 'jobs')\nimport script_inventory as s\n"
                   "print(json.dumps(s.scripts(s.tracked(Path.cwd()))))")


def listed_scripts(root: Path, committed: bool = False) -> set[str]:
    """The scripts the inventory has a row for, on disk or (COMMITTED) on the line's last commit; none when there is
    no inventory yet."""
    try:
        text = jj(root, "file", "show", "-r", "@-", SCRIPT_INVENTORY[0], snapshot=False).stdout if committed \
            else (root / SCRIPT_INVENTORY[0]).read_text()
        return {row["script"] for row in json.loads(text)["scripts"]}
    except (OSError, ValueError, KeyError, TypeError):
        return set()


def script_inventory(root: Path, workspace: str) -> dict | None:
    """Bring the inventory of the scripts under verification/ up to the landed tree when a script was added or
    removed, and commit it.

    A run's own scripts reached the line with no row in verification/scripts.md and scripts.json, and
    jobs/test_script_inventory.py failed there until someone ran `jobs/script_inventory.py --write`: five times by
    hand on 2026-12-01 (VF-097 item 8). Every landing now asks, whatever the workspace, and also one that finds
    nothing to land, so that a landing whose inventory failed is mended by landing again.

    It asks cheaply first: the scripts Git tracks (the tool's own listing, about 0.1 s on this repository's 76,742
    tracked files, measured 2026-12-03) against the scripts the committed inventory lists. Only when the two sets
    differ is the inventory rendered. The full render reads every tracked file and every job for callers (about
    65 s on the real checkout, measured the same day), and the landing holds the line's locks meanwhile; a missing
    or stale row of a script is what fails the test, and that is a difference of the sets. The rows of scripts
    already listed (who calls one, which job last ran it) are brought up to date by whoever next renders it.

    The render is a commit of its own after the landing, as the cost projection is, and not part of the landing's
    commit: the inventory reads the tracked files from Git's index, which holds the landed tree only once the
    landing is committed (and a line that moved forward makes no commit to put it in). VF-097 item 8 says "in the
    same commit", which was written before anyone read how the projection is committed.

    Returns what changed, with the scripts whose rows were added or removed; None where the checkout has no
    inventory tool (an older line, a test's made-up checkout). A failure is a Problem that says the source landed."""
    tool = root / "jobs" / "script_inventory.py"
    if not tool.exists():
        timing.skip("projections", "script-inventory", "this checkout has no inventory tool")
        return None
    # The two parts are timed apart (landing_timing.py): the listing every landing pays, and the render, which on
    # 2026-12-04 was seen still running 942 seconds into the landing of jsoup #2615's domain phase.
    with timing.stage("projections", "script-inventory-listing"):
        # -B: importing the tool must leave no bytecode in the line's working copy for someone's commit to pick up.
        asked = subprocess.run([sys.executable, "-B", "-c", TRACKED_SCRIPTS], cwd=root, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        try:
            there = set(json.loads(asked.stdout)) if asked.returncode == 0 else None
        except (ValueError, TypeError):
            there = None
        if there is None:
            raise Problem(f"source landed, the script inventory is still due: its scripts could not be listed: "
                          f"{(asked.stderr or asked.stdout).strip()[-500:]}")
        before = listed_scripts(root, committed=True)
    if there == before:
        timing.skip("projections", "script-inventory", "no script was added or removed: nothing to render")
        timing.skip("commits", "script-inventory", "no script was added or removed: nothing to render")
        return {"changed": False, "added": [], "removed": []}
    with timing.stage("projections", "script-inventory"):
        made = subprocess.run([sys.executable, str(tool), "--write"], cwd=root, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if made.returncode:
            raise Problem(f"source landed, the script inventory is still due: {(made.stderr or made.stdout).strip()[-500:]}")
        after = listed_scripts(root)
        added, removed = sorted(after - before), sorted(before - after)
        changed = bool(jj(root, "diff", "--name-only", "--", *SCRIPT_INVENTORY).stdout.strip())
    if not changed:
        timing.skip("commits", "script-inventory", "the render changed nothing")
    if changed:
        what = "; ".join(f"{word} {', '.join(names)}" for word, names in (("added", added), ("removed", removed)) if names)
        with timing.stage("commits", "script-inventory"):
            wrote = subprocess.run([sys.executable, str(root / "llm-dlc" / "tools" / "sync.py"), "commit", "--only", *SCRIPT_INVENTORY,
                                    "-m", "Bring the script inventory up to the landed scripts",
                                    "-m", f"The landing of the workspace {workspace} left verification/scripts.md and scripts.json behind "
                                          f"the scripts under verification/ ({what}). landing.py rendered them again with "
                                          f"`jobs/script_inventory.py --write`, as it does when a landed line has a script the "
                                          f"inventory lacks or lacks one it lists (VF-097 item 8), so that "
                                          f"jobs/test_script_inventory.py holds on the line without anyone running it by hand."],
                                   cwd=root, capture_output=True, text=True, stdin=subprocess.DEVNULL)
            if wrote.returncode:
                committed = (not jj(root, "diff", "--name-only", "--", *SCRIPT_INVENTORY).stdout.strip()
                             and bool(jj(root, "diff", "-r", "@-", "--name-only", "--", *SCRIPT_INVENTORY, snapshot=False).stdout.strip()))
                if not (committed and _preexisting_commit_errors(root, "@--", wrote)):
                    raise Problem(f"source landed, the script inventory is still due: it is rendered, and recording it needs attention: "
                                  f"{(wrote.stderr or wrote.stdout).strip()[-500:]}")
    return {"changed": changed, "added": added, "removed": removed}


def _land(run: Run, workspace: str, message: tuple[str, str] | None, at_work: bool = False) -> dict:
    root = run.root
    # Before anything moves: a line whose allow list or reviewed findings hold a decision no person is recorded as
    # having taken is not landed. An agent's patch to either file waives nothing where it was made (sync.py leaves
    # its finding raised), and it does not come onto this line by a merge either; a person settles it first.
    tool = root / "llm-dlc" / "tools" / "sync.py"
    if tool.exists():
        with timing.stage("checks", "decisions"):
            asked = subprocess.run([sys.executable, str(tool), "decisions", "--at", f"{workspace}@-"], cwd=root,
                                   capture_output=True, text=True, stdin=subprocess.DEVNULL)
            if asked.returncode != 0:
                raise Problem(f"the workspace {workspace}'s line is not landed: it changes what only a person decides.\n"
                              f"{(asked.stdout or asked.stderr).strip()[-1500:]}")
    else:
        timing.skip("checks", "decisions", "this checkout has no sync.py to ask")
    forward_only = "the line moved forward: nothing was merged"
    with timing.stage("merge", "merge") as moving, sync_lock(root):
        dirty = jj(root, "diff", "-r", "@", "--name-only").stdout.split()  # also snapshots the working copy
        under = jj(root, "log", "--no-graph", "-r", "parents(@)", "-T", 'commit_id ++ "\n"', snapshot=False).stdout.split()
        if len(under) > 1:
            # A merge in progress is the working copy: a landing whose commit was never made, or another session's.
            # `@-` is then two commits, and every step below would read it wrong.
            raise Problem(f"the default working copy is a merge in progress (of {', '.join(c[:12] for c in under)}): commit it "
                          f"or take it back (llm-dlc/operating-notes.md, \"A landing that conflicts\") before anything lands")
        theirs, ours = commit_id(root, f"{workspace}@-"), commit_id(root, "@-")
        # The page of review candidates is rendered again from the landed records below: a copy a workspace
        # rendered and did not commit is nobody's unfinished work, and single_run.uncommitted does not name it.
        left = [f for f in jj(root, "diff", "-r", f"{workspace}@", "--name-only", snapshot=False).stdout.split()
                if f != CANDIDATES_PAGE]
        if left and not at_work:
            raise Problem(f"the workspace {workspace} has uncommitted changes ({', '.join(left[:5])}): its session commits them first")
        if is_ancestor(root, theirs, ours):
            moving.rename("what-to-land", kind="checks")  # what this stage did was ask, and the answer was nothing
            for kind, name in (("merge", "merge"), ("projections", "trace-files"), ("commits", "merge")):
                timing.skip(kind, name, "nothing to land: the line already has it")
            return {"landed": "nothing to land: the line already has it", "commit": head_change(root)}
        # Uncommitted trace output is nobody's work, and the next sync.py run writes it again from the session
        # files: it neither waits for a session's commit nor comes along onto the other line, where it would meet
        # that line's own.
        dropped = [f for f in dirty if regenerable(root, f)]
        dirty = [f for f in dirty if f not in dropped]
        forward = is_ancestor(root, ours, theirs)
        if dropped:
            jj(root, "restore", "--", *dropped)
        before = jj(root, "log", "--no-graph", "-r", "@", "-T", "change_id", snapshot=False).stdout.strip()
        if forward:
            moving.rename("move-forward")
            timing.skip("projections", "trace-files", forward_only)
            timing.skip("commits", "merge", forward_only)
            r = jj(root, "rebase", "-s", "@", "-d", theirs)  # what is uncommitted here, another session's, comes along
            if r.returncode != 0:
                raise Problem(f"could not move the line forward: {r.stderr.strip()}")
            files = conflicted(root)
            if files:
                jj(root, "rebase", "-s", "@", "-d", ours)
                raise Problem(f"another session's uncommitted files here conflict with {workspace}'s line in "
                              f"{', '.join(files[:8])}: the line is left where it was. Land again once that session has "
                              f"committed them")
            return {"landed": "moved forward: the line had not moved since the workspace was made",
                    "commit": head_change(root), **({"dropped": dropped} if dropped else {})}
        # Another session's uncommitted files may be here, and a landing is not held up for them (the user,
        # 2026-12-04: a command must not wait because someone else has work in progress). The working-copy change
        # becomes the merge itself, so that no file leaves the disk for a moment: it is rebased onto both lines,
        # whether or not it held a file at the look above (the rebase takes its own snapshot, so a file written
        # since comes along too; until the second review a clean working copy got a new change for the merge, and
        # such a file went off the disk into the change left behind). What the merge holds beyond its own is
        # returned to being uncommitted once it is committed (return-others-files), or when it is taken back.
        if jj(root, "log", "--no-graph", "-r", "@", "-T", "description", snapshot=False).stdout.strip():
            jj(root, "describe", "-r", "@", "-m", "", snapshot=False)  # a merge in progress has no words yet
        r = jj(root, "rebase", "-r", "@", "-d", ours, "-d", theirs)
        if r.returncode != 0:
            raise Problem(f"the merge could not be made: {r.stderr.strip()}")
        if jj(root, "log", "--no-graph", "-r", f"{before} & empty() & ~@", "-T", "change_id", snapshot=False).stdout.strip():
            jj(root, "abandon", before, snapshot=False)  # left empty, but described (sync.py's "Record session traces")
        merge = jj(root, "log", "--no-graph", "-r", "@", "-T", "change_id").stdout.strip()
        # Before anything is regenerated: a review the line holds only as a submission's own record gives way to the
        # review the workspace's line publishes there (submission_sides). What is left in conflict is real work.
        taken = submission_sides(root, ours, theirs, conflicted(root))
        # Not a file another session has an uncommitted change in: that is its work, whatever the line holds there.
        # It stays a conflict, and the merge is taken back with the file as it was.
        taken = {path: why for path, why in taken.items() if path not in dirty}
        if taken:
            took = jj(root, "restore", "--from", theirs, "--", *(f"root-file:{json.dumps(path)}" for path in taken))
            if took.returncode != 0:
                taken = {}  # left in conflict, and the merge is taken back below as any other
        # Two renderings of the candidates page: the line's is kept, and the page is rendered at the landing.
        merge_resolution.keep_line_candidates(root, ours, conflicted(root), jj=jj)
    sync = root / "llm-dlc" / "tools" / "sync.py"
    with timing.stage("projections", "trace-files"):
        files, failed = conflicted(root), None
        if (r := merge_resolution.regenerate(root)) is not None:  # the generated trace files, which every line's commits rewrite
            files = conflicted(root)
            if r.returncode != 0 and not files:  # it failed, and not on a conflict it left: the merge's files are not regenerated
                failed = (r.stderr or r.stdout).strip()[-600:] or f"exit {r.returncode}"
    settled = {}
    if files and not failed and (mine := [f for f in files if f not in dirty]):
        # What else needs no judgment (the frozen queue log, the findings page, the test inventory) is settled by its
        # rule, and named in the merge's words. Not a file another session has an uncommitted change in: its work.
        with timing.stage("projections", "merge-rules"):
            settled = merge_resolution.settle(root, mine)
            if settled:
                files = conflicted(root)
    if files or failed:
        with timing.stage("merge", "take-back"), sync_lock(root):
            taken_back(root, merge, line_under(root, merge, workspace) or ours, {**taken, **settled})
        if failed:
            raise Problem(f"the merge's generated trace files could not be regenerated (sync.py regenerate: {failed}): taken "
                          f"back, and the line is where it was")
        raise Problem(f"the merge conflicts in {', '.join(files[:8])}: taken back. Have the session that wrote it rebuild "
                      f"on the line as it is now, or resolve it by hand as llm-dlc/operating-notes.md shows (\"A landing "
                      f"that conflicts\": a merge of @- and {workspace}@-)")
    message = message or (f"Merge the workspace {workspace} into the line",
                          f"The work in the workspace {workspace} was committed while this line moved on, so its commits "
                          f"come in by a merge. Nothing but the generated trace files met; they were regenerated from "
                          f"the session files.")
    said = []
    if taken:
        # The one thing a landing decides between two lines, so the merge's own words carry it, file by file.
        said = ["-m", f"{len(taken)} review file(s) met that this line held only as a submission's own record, and the "
                      f"workspace {workspace}'s line publishes each: its side is taken (landing.py, submission_sides). "
                      + "; ".join(f"{path}: the line held {why}" for path, why in sorted(taken.items()))]
    if settled:
        said += ["-m", f"{len(settled)} file(s) that tools write met as well, and each was settled by its rule "
                       f"(merge_resolution.py): " + "; ".join(f"{path}: {how}" for path, how in sorted(settled.items()))]
    with timing.stage("commits", "merge"):
        r = subprocess.run([sys.executable, str(sync), "commit", "-m", message[0], "-m", message[1], *said],
                           cwd=root, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        reported = None if r.returncode == 0 else "\n".join(s for s in (r.stdout.strip(), r.stderr.strip()) if s)[-600:]
        # sync.py's commit stands when only its check failed afterwards. Then the merge is a commit, with whatever
        # another session had in the working copy inside it, and that goes back to being uncommitted all the same.
        if reported and not jj(root, "log", "--no-graph", "-r", f"{merge} & ~@", "-T", "change_id", snapshot=False).stdout.strip():
            raise Problem(f"the merge is made but its commit reported: {reported}")
    # A clean merge changes nothing itself but the files regenerated from the session files. Anything else in it was
    # written into this working copy by another session while the merge was being made (the result collector's
    # results, say): it goes back to being uncommitted, on top, the files on disk as they are, for that session's
    # own commit.
    with timing.stage("merge", "return-others-files"), sync_lock(root):
        # The merge by its own change id, never `@-`. sync.py's lock is free between the merge's commit and this
        # step, and another session's `sync.py commit` may run there, so that `@-` is that session's commit. On
        # 2026-12-04 it was: an advisor's `commit --only` of a brief ended 17 seconds before this step, which then
        # took the brief out of the advisor's commit as "another session's file" and left it uncommitted. The commit
        # kept its trace manifests alone, and the next landing waited for the file.
        foreign = [f for f in jj(root, "diff", "-r", merge, "--name-only").stdout.splitlines()
                   if not generated(f) and f not in taken and f not in settled]
        # A file that a commit made on top of the merge since has changed again is what that commit stands on: it
        # stays in the merge, and is said.
        stacked = set(jj(root, "diff", "--from", merge, "--to", "@-", "--name-only", snapshot=False).stdout.splitlines())
        kept, foreign = [f for f in foreign if f in stacked], [f for f in foreign if f not in stacked]
        if foreign:
            moved = jj(root, "squash", "--from", merge, "--into", "@", "--keep-emptied", "-u", "--", *foreign)
            if moved.returncode:
                err = Problem(f"the integration writer could not return another session's files: {moved.stderr.strip()}")
                err.landed = True
                raise err
    pre_existing = None
    if reported:
        # A pre-existing trace-input error on `ours` must not dead-letter subsequent unrelated landings whose merges
        # already committed without adding any new error (Dec 8 cascading landing failure).
        pre_existing = _preexisting_commit_errors(root, ours, r)
        if not pre_existing:
            err = Problem(f"the merge is made but its commit reported: {reported}")
            err.landed = True
            raise err
    return {"landed": "merged: the line had moved since the workspace was made", "commit": head_change(root),
            **({"submissionReviews": sorted(taken)} if taken else {}), **({"settledByRule": settled} if settled else {}),
            **({"leftUncommitted": foreign} if foreign else {}), **({"leftInMerge": kept} if kept else {}),
            **({"dropped": dropped} if dropped else {}),
            **({"preExistingCheckErrors": pre_existing} if pre_existing else {})}


def taken_back(root: Path, merge: str, line: str, taken: dict) -> None:
    """Take a merge in progress back, keeping what is not the merge's own. The merge's change is rebased onto the
    line alone, so that it is an ordinary working copy on the line again, and what the merge itself wrote there (the
    regenerated trace files, a review taken from the workspace's side) is put back as the line has it. Whatever
    another session has in the working copy stays exactly where it is, on disk and uncommitted: what it had before
    the merge, what it wrote while the merge was in progress, and a change `sync.py commit --only` reported as held.
    Until 2026-12-04 the merge was abandoned, and those files left the disk with it. Nothing is abandoned here: when a
    step fails, the merge is left as it is and the problem says where the files are."""
    moved = jj(root, "rebase", "-r", merge, "-d", line)
    if moved.returncode != 0:
        raise Problem(f"the merge could not be taken back ({moved.stderr.strip()[-300:]}): it is still the working copy "
                      f"(change {merge[:12]}), with every uncommitted file in it. Nothing was abandoned")
    own = [f for f in jj(root, "diff", "-r", merge, "--name-only", snapshot=False).stdout.splitlines() if generated(f) or f in taken]
    # Of llm-dlc/README.md only the session table is generated: a hand edit of the page is another session's work.
    own = [f for f in own if f != TABLE_README or regenerable(root, f)]
    if own:
        put = jj(root, "restore", "--from", line, "--into", merge, "--", *(f"root-file:{json.dumps(path)}" for path in own))
        if put.returncode != 0:
            raise Problem(f"the merge is taken back, and its regenerated files could not be put back as the line has them "
                          f"({put.stderr.strip()[-300:]}): they are uncommitted in the working copy ({', '.join(own[:5])})")


def line_under(root: Path, merge: str, workspace: str) -> str | None:
    """The parent a merge in progress has on the line's side, as it is now: the one that is not of the workspace's
    line. None when that is not exactly one commit."""
    r = jj(root, "log", "--no-graph", "-r", f"parents({merge}) ~ ::({workspace}@-)", "-T", 'commit_id ++ "\\n"', snapshot=False)
    found = r.stdout.split()
    return found[0] if r.returncode == 0 and len(found) == 1 else None


def trial_merge(root: Path, a: str, b: str) -> list[str]:
    """The files a merge of commits A and B conflicts in. The merge is made beside every working copy (`jj new
    --no-edit`), read and abandoned: no line and no workspace changes."""
    mark = f"landing.py trial merge {uuid.uuid4()}"
    r = jj(root, "new", "--no-edit", a, b, "-m", mark, snapshot=False)
    if r.returncode != 0:
        raise Problem(f"the trial merge could not be made: {r.stderr.strip()}")
    made = jj(root, "log", "--no-graph", "-r", f'description(substring:"{mark}")', "-T", 'commit_id ++ "\n"', snapshot=False).stdout.split()
    try:
        if len(made) != 1:
            raise Problem("the trial merge was not found again")
        listed = jj(root, "resolve", "--list", "-r", made[0], snapshot=False)
        if listed.returncode != 0 and "No conflicts" not in listed.stderr:
            raise Problem(f"jj resolve --list: {listed.stderr.strip()}")
        return listed_conflicts(listed.stdout) if listed.returncode == 0 else []
    finally:
        for commit in made:
            jj(root, "abandon", commit, snapshot=False)
