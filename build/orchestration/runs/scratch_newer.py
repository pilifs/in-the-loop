"""Work that a run has only in its scratch: changed copies of repository files, newer than its last commit.

An agent can work for hours in a copy of the repository. Its checkout is clean then, its last commit is old, and nothing else
says where the work is. So each copy of the scratch (scratch_copy.py) is compared with the last commit. What is found is told
to whoever judges the run or hands it over. It blocks nothing.

A scratch folder counts as a copy if at least three files in it show where they come from: by their whole path in the
repository, or by their name and content. Equal names alone show nothing, because results have them too. A file in a copy is
new work if it was changed after the last commit and the history of that commit has never held its content. That the content
is somewhere in the repository's store would prove nothing: jj keeps every uncommitted state there, of all workspaces.

It misses a copy under another folder name in which fewer than three files are still as they were, such as a small package
that was rewritten. The copy of the scratch holds that all the same.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import os
from pathlib import Path
import re
import subprocess
import time

SAME, PLACES = 3, 5  # files that make a folder a copy. A file that lies in more places than PLACES says nothing about where
ROWS, NAMED = 20, 3  # folders that are kept with the copy, and that a sentence names
LISTED = "--format=%(objectname)%x09%(path)"  # of `ls-tree` and `ls-files`


# -- which files, from {path: content's digest} of the scratch and of the last commit

def origins(scratch: dict[str, str], tracked: dict[str, str]) -> dict[str, str]:
    """The scratch folders that are copies, and of which repository folder."""
    where, votes = defaultdict(list), defaultdict(Counter)
    for path, content in tracked.items():
        where[path.rpartition("/")[2], content].append(path)
    for path, content in scratch.items():
        parts = path.split("/")
        whole = next((i for i in range(len(parts) - 1) if "/".join(parts[i:]) in tracked), None)
        spots = ["/".join(parts[whole:])] if whole is not None else where.get((parts[-1], content), ())
        cut = [apart(path, spot) for spot in spots] if len(spots) <= PLACES else []
        for mine, theirs in cut:
            if len(mine) == min(len(m) for m, _ in cut):  # the longest common end
                votes[mine][theirs] += 1
    best = {mine: count.most_common(1)[0] for mine, count in votes.items()}
    return {mine: theirs for mine, (theirs, n) in best.items() if n >= SAME}


def apart(one: str, other: str) -> tuple[str, str]:
    """What is left of two paths without the folders and the name that both end in."""
    a, b = one.split("/"), other.split("/")
    while a and b and a[-1] == b[-1]:
        a.pop(), b.pop()
    return "/".join(a), "/".join(b)


def changed(scratch: dict[str, str], tracked: dict[str, str]) -> list[tuple[str, str, str]]:
    """The files of the copies that differ from the repository: the copy's folder, the file, and its place there. A new file
    in a copy counts too, but not in the scratch folder itself, where everything else lies."""
    origin, rows = origins(scratch, tracked), []
    for path, content in scratch.items() if origin else ():
        parts, spots = path.split("/"), []  # the copies that it lies in, the outermost first, and its place by each
        for i in range(len(parts)):
            if (mine := "/".join(parts[:i])) in origin:
                spots.append((mine, "/".join(filter(None, (origin[mine], *parts[i:])))))
        found = next((row for row in spots if row[1] in tracked), None) or next((row for row in spots if row[0]), None)
        if found and tracked.get(found[1]) != content:
            rows.append((found[0], path, found[1]))
    return rows


# -- what Git and the folder say about them

def last_commit(folder: Path | None = None) -> dict | None:
    """The commit at @- and its time. Without a snapshot: the working copy is the session at work."""
    try:
        r = subprocess.run(["jj", "log", "--ignore-working-copy", "--no-graph", "-r", "@-", "-T",
                            'change_id ++ " " ++ commit_id ++ " " ++ committer.timestamp().utc().format("%s")'],
                           capture_output=True, text=True, timeout=20, cwd=folder)
        change, commit, at = r.stdout.split()
        return {"change": change, "commit": commit, "at": int(at)}
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def repository_of(checkout: Path) -> str:
    return subprocess.run(["jj", "git", "root", "--ignore-working-copy"], cwd=checkout, capture_output=True, text=True, check=True).stdout.strip()


def compare(store, folder: Path, checkout: Path) -> dict:
    """What the copy that STORE has just made of FOLDER holds beyond the last commit of the run's CHECKOUT."""
    if not (commit := last_commit(checkout)):
        return {}
    repository = repository_of(checkout)

    def ours(*args, feed: str | None = None) -> bytes:
        return subprocess.run(["git", f"--git-dir={repository}", *args], input=feed and os.fsencode(feed), capture_output=True, check=True).stdout
    tracked = listed(ours("ls-tree", "-r", "-z", LISTED, commit["commit"]))
    scratch = listed(store.git("ls-files", "-z", LISTED))
    files = [(mine, path, spot, at) for mine, path, spot in changed(scratch, tracked) if (at := written(folder / path)) > commit["at"]]
    held = {*tracked.values(), *versions(ours, commit["commit"], {spot for _, _, spot, _ in files})}
    files = [row for row in files if scratch[row[1]] not in held]

    # Two small trees with the same names, before and after, so that Git counts the lines of all files at once.
    def flat(contents) -> str:
        return store.git("mktree", feed="".join(f"100644 blob {c}\t{i}\n" for i, c in contents).encode(), borrow=repository).decode().strip()
    before = flat((i, tracked[spot]) for i, (_, _, spot, _) in enumerate(files) if spot in tracked)
    after = flat((i, scratch[path]) for i, (_, path, _, _) in enumerate(files))
    lines = {int(i): max(int(a), int(b)) for a, b, i in
             (row.split("\t") for row in store.git("diff-tree", "--numstat", before, after, borrow=repository).decode().splitlines()) if a != "-"}
    found: dict[str, dict] = {}
    for i, (mine, _, _, at) in enumerate(files):
        row = found.setdefault(mine, {"folder": "".join(c if c.isprintable() else "?" for c in mine)[:80] or ".", "lines": 0, "files": 0, "changed": ""})
        when = time.strftime("%FT%TZ", time.gmtime(at))
        row.update(lines=row["lines"] + lines.get(i, 0), files=row["files"] + 1, changed=max(row["changed"], when))
    rows = sorted(found.values(), key=lambda row: (-row["lines"], row["folder"]))
    return {"since": commit["commit"], "newer": rows[:ROWS], "newerFolders": len(rows)}


def versions(ours, commit: str, places: set[str]) -> list[str]:
    """What the history of COMMIT has held at these PLACES. Git goes through it in well under a second, limited to them."""
    if not places:
        return []  # without a limit it would list everything
    out = ours("--literal-pathspecs", "log", "--stdin", "--full-history", "--raw", "-z", "--no-abbrev", "--no-renames", "--format=",
               feed="\n".join([commit, "--", *sorted(places)]) + "\n")
    return [content.decode() for pair in re.findall(rb":[0-7]{6} [0-7]{6} ([0-9a-f]{40,}) ([0-9a-f]{40,}) ", out) for content in pair]


def listed(rows: bytes) -> dict[str, str]:
    return {os.fsdecode(path): content.decode() for content, path in (row.split(b"\t", 1) for row in rows.split(b"\0") if row)}


def written(path: Path) -> float:
    try:
        return path.lstat().st_mtime
    except FileNotFoundError:
        return 0


def words(rows: list[dict], now: float) -> str:
    """ROWS for a person, with how long ago each folder was last changed."""
    import run_common
    named = ", ".join(f"{row['folder']} ({row['lines']:,} lines, changed {run_common.span(now - run_common.stamp(row['changed']))} ago)" for row in rows[:NAMED])
    return (f"Its scratch holds changed copies of repository files, newer than its last commit: {named}"
            + (f" and {len(rows) - NAMED} more" if len(rows) > NAMED else "") + ".")
