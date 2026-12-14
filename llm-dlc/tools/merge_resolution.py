#!/usr/bin/env python3
"""Resolving the conflicts of a merge that need no judgment, wherever the merge was made.

A landing (landing.py) and a hand merge of two lines (the watcher's, in a side workspace) meet the same conflicts in
the files that tools write, and until 2026-12-07 only a landing resolved any of them: a hand merge was resolved by
hand, and on that day a session's trace manifest resolved by taking one side lost a sealed log (fixed after by
vzrysuls). Each conflicted file is resolved here by what it is:

  generated trace files   sync.py regenerate: a session's manifest becomes the union of both sides (its logs and its
                          commits, as sync.py commit seals them), and the index, the traces README, the rollups,
                          llm-dlc/README.md's session table and the decision views are rendered from the merged inputs
  lib/tests/costs.json    rendered again from the merged sources and measurements (lib/tools/test_costs.py
                          estimate), never a side picked
  the frozen queue log    llm-dlc/loops/queue.jsonl, written by nobody since its lines became files of their own
                          (queue_state.JOURNAL_DIR, which never conflicts): when two lines that each appended to it
                          meet, both sides' new lines follow what they share, in time order, a line both added once
  verification/findings.md  both sides' entries: each heading's section taken from the side that changed it, a section
                          changed on both sides left for a person; numbering stays finding_numbers' at the landing
  the script inventory    verification/scripts.json and scripts.md, rendered again (jobs/script_inventory.py --write)
  the review candidates   verification/review-candidates.md, rendered again (review_candidates.py render)

Anything else is real work: it stays in conflict, untouched, and is listed with the commit of each side that last
changed it.

  python3 llm-dlc/tools/merge_resolution.py resolve [--dry-run] [--workspace PATH] [--json]

`--dry-run` says what each conflicted file is and what would be done, and changes nothing. A landing takes its steps
from here too: submission_sides, the candidates page, the regeneration, and since 2026-12-07 the frozen queue log,
the findings page and the test inventory (settle, LANDING_KINDS), which until then took a landing's merge back for a
person to resolve by hand. The script inventory and the review candidates a landing renders after its commit.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import project_pr
import queue_state
import run_common
import trace_publication
from run_common import Problem

HERE = Path(__file__).resolve()

# A line of `jj resolve --list`: the path, then what the conflict is. jj pads the path to a column only up to 35
# characters, so a longer path (every trace file's) is followed by one space. Until 2026-12-03 a path was read as
# what stands before two or more spaces: a long path was passed over when a short one was listed beside it, and a
# landing where only one session's trace files met (the same session committed on both lines) ended as an
# "unrecognized jj conflict listing" before anything was regenerated.
CONFLICT_LINE = re.compile(r"^(.+?)\s+\d+-sided conflict\b.*$", re.M)


def listed_conflicts(listing: str) -> list[str]:
    """The paths a `jj resolve --list` names."""
    return [m[1] for m in CONFLICT_LINE.finditer(listing)]


def conflicted(where: Path, revision=None, *, jj=run_common.jj) -> list[str]:
    """The files of the working copy (or of REVISION) that are in conflict."""
    r = jj(where, "resolve", "--list", *(["-r", revision] if revision else []), snapshot=True)
    if r.returncode != 0:
        if "No conflicts" in r.stderr:
            return []
        raise Problem(f"jj resolve --list: {r.stderr.strip()}")
    paths = listed_conflicts(r.stdout)
    if len(paths) != len(r.stdout.strip().splitlines()):
        raise Problem(f"unrecognized jj conflict listing: {r.stdout.strip()}")
    return paths


# What sync.py regenerate writes from the per-session files, as sync.py commit does each time: the trace files, the
# index, llm-dlc/README.md's session table and the decision records' views. Left uncommitted in the default working
# copy (a sync.py run of any session there writes them), they are nobody's work: the next sync.py run writes them again.
TRACE_FILES = ("llm-dlc/traces/", "llm-dlc/index.json")
TABLE_README = "llm-dlc/README.md"
# The list of what the reviews found (review_candidates.py), which every landing renders again from the published
# reviews and the decisions on file. Nobody's work either: an uncommitted copy is dropped, and a merge whose two
# lines both rendered it keeps the line's until the landing has rendered it from the merged records.
CANDIDATES_PAGE = "verification/review-candidates.md"
COSTS = "lib/tests/costs.json"
FINDINGS = "verification/findings.md"
# What jobs/script_inventory.py --write writes: the document first, then its page.
SCRIPT_INVENTORY = ("verification/scripts.json", "verification/scripts.md")


def generated(path: str) -> bool:
    """Whether a tool writes this path again from other files: what sync.py regenerate writes, and the list of
    review candidates."""
    return (path.startswith(TRACE_FILES) or path == TABLE_README or path == CANDIDATES_PAGE
            or (path.startswith("llm-dlc/decisions/") and path.endswith(".md")))


def kind(path: str) -> str:
    """What a conflicted file is, for its resolution: one of RESOLUTIONS' keys, or "work"."""
    if path == CANDIDATES_PAGE:
        return "candidates"
    if path in SCRIPT_INVENTORY:
        return "scripts"
    if path == COSTS:
        return "costs"
    if path == queue_state.JOURNAL:
        return "journal"
    if path == FINDINGS:
        return "findings"
    if generated(path):
        return "trace"
    return "work"


RESOLUTIONS = {
    "trace": "regenerated from the merged session files (sync.py regenerate; a manifest is the union of both sides)",
    "costs": "rendered again from the merged sources and measurements (lib/tools/test_costs.py estimate)",
    "journal": "both sides' lines after what they share, in time order, a line both added once",
    "findings": "both sides' entries, each section from the side that changed it; numbering is the landing's",
    "scripts": "rendered again (jobs/script_inventory.py --write)",
    "candidates": "rendered again (review_candidates.py render)",
    "work": "real work: left in conflict, untouched",
}


# ---------------------------------------------------------------------------------------------- the landing's steps

def submission_sides(root: Path, ours: str, theirs: str, files: list[str]) -> dict[str, str]:
    """Of the conflicted FILES of a merge of the line (OURS) and a workspace's line (THEIRS): those where the line's
    side is exactly what a submission wrote there and the workspace's line has a file of its own, each with the
    reason. The landing takes the workspace's side for these.

    A `prove` from inside a run records the submission on the watcher's line while the run works in its own
    workspace, and the run then publishes its review at the path the submission wrote a first text at. Neither line
    has the other's commit, so the two meet as a conflict, though only one of them is anybody's work: had the run
    begun after the submission, its review would have been a plain change to that text. Three of three campaign
    landings on 2026-12-03 were taken back for this and resolved by hand, each time by taking the run's side.

    The rule is exact, and project_pr.submission_wrote owns it: a review file in a comparison's folder whose bytes
    on the line are the placeholder rendered again from the comparison beside it, or have the digest the queue's log
    recorded when `prove` wrote them. One byte else, another file, or a line that deleted the file: a conflict."""
    def at(revision):
        def read(path):
            shown = subprocess.run(["jj", "--ignore-working-copy", "file", "show", "-r", revision, "--", "root-file:" + json.dumps(path)],
                                   cwd=root, capture_output=True)
            return shown.stdout if shown.returncode == 0 else None
        return read

    line, cache, journal = at(ours), {}, {}

    def cached(path):
        if path not in cache:
            cache[path] = line(path)
        return cache[path]

    def logged():
        if "log" not in journal:
            journal["log"] = queue_state.journal_bytes_at(root, ours)
        return journal["log"]

    theirs_has = at(theirs)
    found = {}
    for path in files:
        why = project_pr.submission_wrote(cached, path, logged)
        if why and theirs_has(path) is not None:
            found[path] = why
    return found


def keep_line_candidates(root: Path, ours: str, files: list[str], *, jj=run_common.jj) -> None:
    """A run that classified a candidate committed the page it rendered, and the line has rendered its own since:
    two renderings of one generated page meet. The line's is kept; the page is rendered from the merged reviews and
    decisions once the landing is committed (review_candidates.at_landing, in `land`)."""
    if CANDIDATES_PAGE in files:
        jj(root, "restore", "--from", ours, "--", f"root-file:{json.dumps(CANDIDATES_PAGE)}")


# What a landing settles by rule after the regeneration, rather than taking the merge back (since 2026-12-07).
LANDING_KINDS = ("journal", "findings", "costs")


def settle(root: Path, files: list[str], kinds=LANDING_KINDS) -> dict[str, str]:
    """Of FILES still in conflict after the regeneration, settle those of KINDS by their rule. Returns each one now
    settled with how; a file whose rule does not apply stays in conflict, untouched, for the caller."""
    tried = {}
    for path in files:
        how = kind(path)
        if how in kinds and how in MERGES:
            if _by_tool(root, path, how)[0]:
                tried[path] = RESOLUTIONS[how]
        elif how in kinds and how == "costs":
            if _rendered_costs(root)[0]:
                tried[path] = RESOLUTIONS[how]
    left = set(conflicted(root)) if tried else set()
    return {path: how for path, how in tried.items() if path not in left}


def _merge_command(args, **options):
    """Give jj's merge tool and each renderer the same disk scratch policy as the writer."""
    from writer_workspace import scratch

    with scratch("merge-tool-") as directory:
        return subprocess.run(args, env={**os.environ, "TMPDIR": directory}, **options)


def regenerate(root: Path) -> subprocess.CompletedProcess | None:
    """`sync.py regenerate` in ROOT's own checkout, as sync.py commit would write the generated trace files of the
    merged tree; None where the checkout has no sync.py."""
    sync = root / "llm-dlc" / "tools" / "sync.py"
    if not sync.exists():
        return None
    return _merge_command([sys.executable, str(sync), "regenerate"], cwd=root, capture_output=True, text=True,
                          stdin=subprocess.DEVNULL)


# ------------------------------------------------------------------------------------------------ the merge rules

def _time(line: str):
    try:
        said = json.loads(line).get("time")
        return datetime.fromisoformat(said.replace("Z", "+00:00")).astimezone(timezone.utc) if isinstance(said, str) else None
    except (ValueError, AttributeError, TypeError):
        return None


def merged_journal(base: str, left: str, right: str) -> str | None:
    """Two sides of an append-only log of JSON lines: what both start with (the base, whole), then each side's new
    lines in time order (a side's own order where times tie or a line has none), a line both sides added once. None
    when either side changed or removed a line it had from the base: that is not an append, and a person decides."""
    b, l, r = (text.splitlines() for text in (base, left, right))
    if l[:len(b)] != b or r[:len(b)] != b:
        return None
    ours, theirs = l[len(b):], r[len(b):]
    added = ours + [line for line in theirs if line not in ours]
    first = datetime.min.replace(tzinfo=timezone.utc)
    keyed, last = [], first
    for n, line in enumerate(added):
        at = _time(line)
        last = at if at is not None else last  # a line without a time stays after the line before it
        keyed.append((last, n < len(ours), n, line))
    # Sort by time; on a tie the left side's line first, then each side's own order.
    keyed.sort(key=lambda k: (k[0], not k[1], k[2]))
    return "\n".join(b + [line for *_, line in keyed]) + "\n"


HEADING = re.compile(r"^(#{1,4})[ \t]+(.*)$")
ENTRY_ID = re.compile(r"(VF-(?:\d+[a-z]?|NEW-[a-z0-9]+(?:-[a-z0-9]+)*))(?=[:\s]|$)")


def sections(text: str) -> list[tuple[str, str]] | None:
    """A page cut at its headings (outside code fences): (key, text) in order, the text before the first heading under
    the key "". An entry's key is its id (`VF-127`, `VF-NEW-slug`), any other heading's its own line. None when two
    sections have one key: the page cannot then be merged section by section."""
    out, key, lines, fenced = [], "", [], False
    for line in text.splitlines(keepends=True):
        if line.startswith("```"):
            fenced = not fenced
        m = None if fenced else HEADING.match(line.rstrip("\n"))
        if m:
            out.append((key, "".join(lines)))
            found = ENTRY_ID.match(m[2])
            key, lines = (found[1] if found else line.rstrip("\n")), []
        lines.append(line)
    out.append((key, "".join(lines)))
    keys = [k for k, _ in out]
    return out if len(keys) == len(set(keys)) else None


def _order(base: list[str], mine: list[str], theirs: list[str]) -> list[str] | None:
    """The keys of the merged page in order: the side that reordered what all three share gives the order (both
    reordering it is a conflict), and each key only the other side has goes after its nearest predecessor there."""
    common = [k for k in base if k in mine and k in theirs]
    moved_mine = [k for k in mine if k in common] != common
    moved_theirs = [k for k in theirs if k in common] != common
    if moved_mine and moved_theirs:
        return None
    skeleton, other = (theirs, mine) if moved_theirs else (mine, theirs)
    order = list(skeleton)
    for n, key in enumerate(other):
        if key in order:
            continue
        before = next((k for k in reversed(other[:n]) if k in order), None)
        order.insert(order.index(before) + 1 if before is not None else 0, key)
    return order


def merged_sections(base: str, left: str, right: str) -> str | None:
    """A page of entries (verification/findings.md) merged section by section: a section one side changed, added or
    removed is taken from that side, one both sides changed alike once. None when a section was changed differently
    on both sides, when both sides reordered the page, or when a page has one key twice: a person decides."""
    cut = [sections(text) for text in (base, left, right)]
    if None in cut:
        return None
    b, l, r = (dict(c) for c in cut)
    order = _order(*[[k for k, _ in c] for c in cut])
    if order is None:
        return None
    out = []
    for key in order:
        was, mine, theirs = b.get(key), l.get(key), r.get(key)
        if mine == theirs:
            text = mine
        elif mine == was:
            text = theirs
        elif theirs == was:
            text = mine
        else:
            return None
        if text is not None:
            out.append(text)
    for n, text in enumerate(out[:-1]):  # a section moved off the end of its page keeps a blank line before the next
        if text and not text.endswith("\n\n"):
            out[n] = text + ("\n" if text.endswith("\n") else "\n\n")
    return "".join(out)


MANIFEST = trace_publication.MANIFEST


def merged_manifest(base: str, left: str, right: str) -> str | None:
    """One session's manifest as both sides wrote it, as one (trace_publication.union: both sides' commits and the
    logs they name, the later snapshot's log). This is for a conflict `sync.py regenerate` does not see as two lines'
    (it reads the sides from the working copy's two parents): one a rebase made, between a merge's own commit and
    the line it was moved onto. None when the sides disagree."""
    try:
        merged = trace_publication.union(json.loads(left), json.loads(right), retain_bindings=True)
    except ValueError:
        return None
    return None if merged is None else json.dumps(merged, indent=2, ensure_ascii=False) + "\n"


MERGES = {"journal": merged_journal, "findings": merged_sections, "manifest": merged_manifest}


def merge_file(how: str, base: Path, left: Path, right: Path, output: Path) -> int:
    """jj's merge tool for one file (`jj resolve --tool`): 0 with OUTPUT written, 1 when the rule does not apply."""
    texts = [p.read_text() if p.exists() else "" for p in (base, left, right)]
    merged = MERGES[how](*texts)
    if merged is None:
        print(f"{how}: the sides cannot be merged by rule", file=sys.stderr)
        return 1
    output.write_text(merged)
    return 0


# ------------------------------------------------------------------------------------------------- the resolution

def _by_tool(root: Path, path: str, how: str) -> tuple[bool, str]:
    """Resolve PATH through jj, which hands this module its two sides and their base."""
    name = "itl-merge-resolution"
    args = [str(HERE), "merge-file", how, "$base", "$left", "$right", "$output"]
    r = _merge_command(["jj", "--config", f"merge-tools.{name}.program={json.dumps(sys.executable)}",
                        "--config", f"merge-tools.{name}.merge-args={json.dumps(args)}",
                        "resolve", "--tool", name, "--", "root-file:" + json.dumps(path)],
                       cwd=root, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return r.returncode == 0, (r.stderr or r.stdout).strip()[-400:]


def _rendered_costs(root: Path) -> tuple[bool, str]:
    tool = root / "lib" / "tools" / "test_costs.py"
    if not tool.exists() or not (root / "verification" / "test-costs" / "baseline.json.gz").is_file():
        return False, "this checkout has no cost baseline to render the inventory from"
    from writer_workspace import scratch
    with scratch("merge-costs-") as folder:
        out = Path(folder) / "costs.json"
        # Written apart first: the inventory in conflict is no previous inventory to read, and the file in the
        # working copy changes only when the render is whole.
        r = _merge_command([sys.executable, str(tool), "estimate", "--path", str(out)], cwd=root, capture_output=True,
                           text=True, stdin=subprocess.DEVNULL)
        if r.returncode or not out.is_file():
            return False, (r.stderr or r.stdout).strip()[-400:]
        (root / COSTS).write_bytes(out.read_bytes())
    return True, ""


def _rendered(root: Path, how: str) -> tuple[bool, str]:
    if how == "costs":
        return _rendered_costs(root)
    command = {"scripts": ["jobs/script_inventory.py", "--write"],
               "candidates": ["llm-dlc/tools/review_candidates.py", "render"]}[how]
    if not (root / command[0]).exists():
        return False, f"this checkout has no {command[0]}"
    r = _merge_command([sys.executable, "-B", *command], cwd=root, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return r.returncode == 0, (r.stderr or r.stdout).strip()[-400:]


def sides(root: Path, path: str) -> list[str]:
    """For a file left in conflict: each parent of the working copy, with the commit on its side since the two parted
    that last changed the file. A working copy with one parent carries the conflict in its own tree: its parent."""
    jj = run_common.jj
    # In the order jj recorded them (`parents(@)` as a revset is in the log's order instead).
    parents = jj(root, "log", "--no-graph", "-r", "@", "-T", 'parents.map(|p| p.commit_id()).join("\\n")', snapshot=False).stdout.split()
    template = 'change_id.short(12) ++ " " ++ commit_id.short(12) ++ " " ++ description.first_line() ++ "\\n"'
    if len(parents) < 2:
        return [jj(root, "log", "--no-graph", "-r", p, "-T", template, snapshot=False).stdout.strip() for p in parents]
    out = []
    fork = f"fork_point({' | '.join(parents)})"
    for p in parents:
        last = jj(root, "log", "--no-graph", "-r", f"latest(({fork}..{p}) & files(root-file:{json.dumps(path)}))",
                  "-T", template, snapshot=False).stdout.strip()
        out.append(last or jj(root, "log", "--no-graph", "-r", p, "-T", template, snapshot=False).stdout.strip())
    return out


def resolve(root: Path, dry_run: bool = False) -> dict:
    """Resolve what needs no judgment among the working copy's conflicts. Returns each file with what it is and what
    was done ("resolved", "planned", or "left" with the reason and, for real work, the sides)."""
    files = conflicted(root)
    report = {"workspace": str(root), "files": {}, "left": []}
    for path in files:
        report["files"][path] = {"kind": kind(path), "how": RESOLUTIONS[kind(path)], "outcome": "planned"}
    if dry_run or not files:
        for path, row in report["files"].items():
            if row["kind"] == "work":
                row.update(outcome="left", sides=sides(root, path))
                report["left"].append(path)
        return report
    kinds = {row["kind"] for row in report["files"].values()}
    if "trace" in kinds:
        made = regenerate(root)
        report["regenerate"] = None if made is None else {"exit": made.returncode, "said": (made.stdout + made.stderr).strip()[-1200:]}
        # A manifest the regeneration did not take as two lines' (a rebase's conflict) is the union of its sides,
        # and then everything generated from it is rendered again.
        if manifests := [p for p in conflicted(root) if MANIFEST.fullmatch(p)]:
            merged = [p for p in manifests if _by_tool(root, p, "manifest")[0]]
            if merged:
                again = regenerate(root)
                report["manifestsJoined"] = merged
                report["regenerateAgain"] = None if again is None else {"exit": again.returncode, "said": (again.stdout + again.stderr).strip()[-1200:]}
    for path, row in report["files"].items():
        if row["kind"] in MERGES and path in conflicted(root):
            ok, said = _by_tool(root, path, row["kind"])
            if not ok:
                row["reason"] = said
    for how in ("costs", "scripts", "candidates"):
        mine = [path for path, row in report["files"].items() if row["kind"] == how]
        if mine:
            ok, said = _rendered(root, how)
            if not ok:
                for path in mine:
                    report["files"][path]["reason"] = said
    left = set(conflicted(root))
    for path, row in report["files"].items():
        if path in left:
            row["outcome"] = "left"
            row.setdefault("reason", "the rule does not apply" if row["kind"] != "work" else RESOLUTIONS["work"])
            row["sides"] = sides(root, path)
            report["left"].append(path)
        else:
            row["outcome"] = "resolved"
    report["left"] += sorted(left - set(report["files"]))  # a conflict a step itself left (none is known)
    return report


def said(report: dict) -> str:
    lines = []
    for path, row in report["files"].items():
        lines.append(f"{path}: {row['outcome']}: {row['how']}")
        if row.get("reason") and row["outcome"] == "left":
            lines.append(f"  why: {row['reason']}")
        for side in row.get("sides") or []:
            lines.append(f"  side: {side}")
    if not report["files"]:
        lines.append("no conflict")
    elif all(row["outcome"] == "planned" for row in report["files"].values()):
        lines.append(f"a dry run: nothing was changed; {len(report['left'])} file(s) would be left as real work")
    elif report["left"]:
        lines.append(f"{len(report['left'])} file(s) still in conflict: real work, for whoever made the merge")
    else:
        lines.append("no conflict left")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["merge-file"]:
        how, *paths = argv[1:]
        return merge_file(how, *map(Path, paths))
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    r = sub.add_parser("resolve", help="resolve the working copy's conflicts that need no judgment")
    r.add_argument("--dry-run", action="store_true", help="say what each conflict is and what would be done; change nothing")
    r.add_argument("--workspace", type=Path, help="the workspace's folder (default: the one this command runs in)")
    r.add_argument("--json", action="store_true", help="the report as data")
    a = ap.parse_args(argv)
    where = a.workspace or Path.cwd()
    found = run_common.jj(where, "workspace", "root", snapshot=False)
    if found.returncode:
        print(f"not a jj workspace: {where}", file=sys.stderr)
        return 2
    try:
        report = resolve(Path(found.stdout.strip()), a.dry_run)
    except Problem as e:
        print(e, file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2) if a.json else said(report))
    return 1 if report["left"] and not a.dry_run else 0


if __name__ == "__main__":
    raise SystemExit(main())
