"""Merge and check immutable revisions in the CAM-03 disposable integration workspace."""
from __future__ import annotations

from pathlib import Path
import subprocess
import tempfile

from factory.base import pairing
from factory.base.refs import full_sha, key
from factory.rules.campaigns import require
from factory.rules.campaign_integration import result
from factory.services import pair_moves


def git(work, place, *args, allow_conflict=False):
    done = subprocess.run(["git", *args], cwd=place, env=work.env, capture_output=True, timeout=5)
    require(done.returncode == 0 or allow_conflict and done.returncode == 1, "cannot inspect trial history")
    return done.returncode, done.stdout


def touched(work, place, base, revision):
    _, names = git(work, place, "diff", "--no-renames", "--name-only", "-z", base, revision)
    return set(names.decode().split("\0")) - {""}


def custody(work, place, head, revision):
    # The isolated repository has no capture service. Leave every commit
    # reachable, and refuse work requiring a custody transfer or regeneration.
    _, changes = git(work, place, "log", "--format=%H", head + ".." + revision, "--",
                     "llm-dlc/traces", "llm-dlc/index.json", "llm-dlc/README.md")
    _, trailers = git(work, place, "log", "--format=%H", "--grep=^LLM-Trace:", head + ".." + revision)
    require(not changes and not trailers, "trace custody needs a separate verified writer")


def _check(work, place, revision, name):
    """Share the disposable repository's objects, but no refs, index, worktree or previous check output."""
    with tempfile.TemporaryDirectory(prefix="check-", dir=work.root.parent) as directory:
        scratch = Path(directory)
        git(work, scratch, "init", "-q")
        _, objects = git(work, place, "rev-parse", "--path-format=absolute", "--git-path", "objects")
        (scratch / ".git/objects/info/alternates").write_bytes(objects)
        return work.checks[name](scratch, revision)


def checks(work, place, revision, criteria):
    """A check reads the exact commit, never a mutable working tree. The harness fixes the implementations."""
    by_digest = {key(["check", name]): name for name in work.checks}
    results = {}
    for wanted in sorted({key(["check", "whole"]), *criteria}):
        name = by_digest.get(wanted)
        try:
            value = _check(work, place, revision, name) if name else "unavailable"
        except Exception:  # Even a broken check is an observation. Do not swallow process interruptions.
            value = "unavailable"
        results[name or wanted] = value if isinstance(value, str) and value in ("passed", "failed", "skipped") else "unavailable"
    return dict(revision=revision, named=results, result=result(results))


def merge(work, place, head, source):
    """Only an automatic, conflict-free tree. Any manual change must return through review."""
    # Unlike an ordinary sync, we may be returning to our own two-parent
    # working copy after an interruption between jj new and jj commit.
    template = ('commit_id ++ " " ++ if(description, "named", "unnamed") ++ " " ++ if(conflict, "conflict", "ok")'
                ' ++ " " ++ if(empty, "clean", "dirty") ++ " " ++ parents.map(|p| p.commit_id()).join(" ")')
    current, named, state, edits, *parents = pair_moves.jj(
        place, "log", "-r", "@", "--no-graph", "-T", template, snapshot=True).split()
    pending = parents == [head, source]
    require(named == "unnamed" and state == "ok" and (pending or len(parents) == 1 and edits == "clean"),
            "preserve integration edits or unexpected merge first")
    # Git supplies conflict paths without writing to an index or ref. jj
    # creates the actual private merge in the reserved workspace.
    status, raw = git(work, place, "merge-tree", "--write-tree", "--name-only", "-z",
                      head, source, allow_conflict=True)
    tree, *paths = raw.split(b"\0")
    if status:
        return None, [path.decode() for path in paths[:paths.index(b"")]]
    if pending:
        _, actual = git(work, place, "show", "-s", "--format=%T", full_sha(current))
        require(actual.strip() == tree, "preserve integration edits first")
    else:
        pair_moves.jj(place, "new", head, source, snapshot=True)
    if pair_moves.jj(place, "log", "-r", "@ & conflicts()", "--no-graph", "-T", "commit_id"):
        pair_moves.jj(place, "new", head, snapshot=True)
        return None, []
    pair_moves.jj(place, "commit", "-m", "Combine reviewed campaign inputs", snapshot=True)
    candidate = pair_moves.inspect(place).parent
    _, actual = git(work, place, "show", "-s", "--format=%T %P", candidate)
    require(actual.decode().split() == [full_sha(tree.decode()), head, source],
            "merge differs from the automatic tree or exact parents")
    return candidate, []


def trial(work, place, before, source, members, criteria, child=None):
    """Retain both the individual and combined answers. Never count a skipped check as a failure or a pass."""
    custody(work, place, before, source)
    own = set(child["criteria"].values()) if child else set()
    given = checks(work, place, source, own)
    if given["result"] != "passed":
        return dict(individual=given, result=given["result"], affected=[])
    candidate, paths = merge(work, place, before, source)
    if not candidate:
        affected = [task for task, r in members.items() if
                    touched(work, place, r["base"], r["revision"]).intersection(paths)]
        return dict(individual=given, result="conflict", paths=paths, affected=sorted(affected))
    suite = checks(work, place, candidate, set(criteria.values()) | own)
    failed = {key(["check", k]) for k, v in suite["named"].items() if v == "failed"}
    return dict(individual=given, candidate=candidate, checks=suite, result=suite["result"],
                affected=sorted(task for task in members if criteria[task] in failed))


def lock(branches, view):
    return pairing.lock(pairing.common_dir(branches.root), view["branch"]["workspace"])


def repair(work, place, before, line, source, criteria, child):
    """A reviewed correction on the safe head, or the reviewed resolution of its conflict with the line."""
    custody(work, place, before, source)
    custody(work, place, before, line)
    _, parents = git(work, place, "show", "-s", "--format=%P", source)
    parents = parents.decode().split()
    if parents != [before, line]:
        # A correction can take several attempts. Its history must be
        # linear all the way back to the last passing head.
        _, series = git(work, place, "rev-list", "--parents", before + ".." + source)
        rows = [row.split() for row in series.decode().splitlines()]
        require(rows and all(len(row) == 2 for row in rows) and rows[-1][1] == before,
                "review the exact repair over the passing head and moved line")
    own = set(child["criteria"].values())
    given = checks(work, place, source, own)
    if given["result"] != "passed":
        return dict(individual=given, result=given["result"], affected=[])
    candidate, paths = (source, []) if len(parents) == 2 else merge(work, place, source, line)
    if not candidate:
        return dict(individual=given, result="conflict", paths=paths, affected=[])
    suite = checks(work, place, candidate, set(criteria.values()) | own)
    return dict(individual=given, candidate=candidate, result=suite["result"], checks=suite, affected=[])
