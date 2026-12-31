"""Two lines' manifests of one session, joined where their lines merge. Nothing that either side published may be lost,
and what the writer's line has bound to a log may not change."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import git_objects
import trace_publication

ROOT = Path(__file__).parents[2]
WATCH = [trace_publication]
MANIFESTS = ":(glob)llm-dlc/traces/*/manifest.json"
# A landing that was refused leaves no merge behind: the line and the series it refused.
REFUSED = [("7b4c7b4eccd9ae8c08e882c779a6c5880c195634", "9c91b9469f30b578d6810cab8ff29b061414ca42")]


def git(*args, data=None):
    result = git_objects.git(ROOT, *args, data=data)
    result.check_returncode()
    return result.stdout


def objects(names):
    """An absent path or a refused series that never reached this clone has no local object."""
    if not names:
        return {}
    rows = git("cat-file", "--batch-check=%(objectname) %(objecttype)", data="".join(n + "\n" for n in names).encode())
    return {name: line.split()[0].decode() for name, line in zip(names, rows.splitlines(), strict=True)
            if not line.endswith(b" missing")}


def manifests(joins):
    """Resolve paths once, then read the triples in order, keeping just one at a time."""
    groups = [tuple(f"{revision}:{path}" for revision in (a, b, merge) if revision) for merge, a, b, path in joins]
    found = objects(dict.fromkeys(name for group in groups for name in group))
    complete = [(join, group) for join, group in zip(joins, groups) if all(name in found for name in group)]
    if not complete:
        return
    blobs = git_objects.blobs(ROOT, [(found[name], None) for _, group in complete for name in group])
    for join, group in complete:
        raw = [next(blobs)[2] for _ in group]
        try:
            parsed = [json.loads(data) for data in raw]
        except ValueError:
            continue  # left in conflict
        yield join, parsed
    next(blobs, None)  # check the exit status of the batch


def both_wrote(merges):
    """Compare each side with its merge base. The same side may occur with several bases."""
    def merge_base(pair):
        return git("merge-base", *pair[1:]).decode().strip()

    with ThreadPoolExecutor(16) as pool:
        bases = list(pool.map(merge_base, merges))
    changed = {(side, base): set() for (_, a, b), base in zip(merges, bases) for side in (a, b)}
    # diff-tree --stdin reads a commit followed by the parent to compare against. Empty diffs emit no header.
    query = "".join(f"{side} {base}\n" for side, base in changed).encode()
    diffs = git("diff-tree", "--stdin", "-r", "--name-only", "--format=%H %P", "--", MANIFESTS, data=query)
    for line in diffs.decode().splitlines():
        if line.startswith("llm-dlc/"):
            paths.add(line)  # noqa: F821  Set by an earlier pass of the loop.
        elif line:
            paths = changed[tuple(line.split())]  # noqa: F841  The next lines read it.
    for (merge, a, b), base in zip(merges, bases):
        for path in sorted(changed[a, base] & changed[b, base]):
            yield merge, a, b, path


def history():
    merges = [row.split() for row in git("log", "--merges", "--format=%H %P", "HEAD").decode().splitlines()]
    tip = git("for-each-ref", "--format=%(objectname)", "refs/itl/writer/v1/line").decode().split()
    line = set(git("rev-list", "--first-parent", *tip).decode().split()) if tip else set()
    present = objects([rev for pair in REFUSED for rev in pair])
    pairs = [m for m in merges if len(m) == 3] + [(None, a, b) for a, b in REFUSED if a in present and b in present]
    found = list(both_wrote(pairs))
    for (merge, a, b, path), data in manifests(found):
        key = f"{(merge or b)[:12]} {path.split('/')[2]}"
        on_the_line = "left" if not merge or a in line else "right" if b in line else None
        left, right = data[:2]
        merged = data[2] if merge else None
        if merged is None or merged["log"]["sha256"] in (left["log"]["sha256"], right["log"]["sha256"]):  # else its session wrote on meanwhile
            given = {"left": left, "right": right, "line": on_the_line}
            yield key, given, compared(given, merged)


def answer(given):
    bound = given[given["line"]].get("logs") if given["line"] else None  # as the writer passes it
    return compared(given, trace_publication.union(given["left"], given["right"], retain_bindings=True, bound=bound))


def compared(given, merged):
    left, right = given["left"], given["right"]
    if merged is None:
        return None  # the sides disagree, for a person to settle

    def of(manifest):
        logs, commits = manifest.get("logs") or {}, manifest.get("commits") or []
        return {k for k, v in logs.items() if v.get("url")} | {c["change_id"] for c in commits}
    bound = given[given["line"]].get("logs") or {} if given["line"] else {}
    return {"current": "left" if merged["log"]["sha256"] == left["log"]["sha256"] else "right",
            "lost": sorted((of(left) | of(right)) - of(merged)),
            "rebound": sorted(k for k, v in bound.items() if v.get("cutId") and v["cutId"] != (merged.get("logs") or {}).get(k, {}).get("cutId"))}
