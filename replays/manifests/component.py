"""Two lines' manifests of one session, joined where their lines merge. Nothing that either side published may be lost,
and what the writer's line has bound to a log may not change."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess

import trace_publication

WATCH = [trace_publication]
MANIFESTS = ":(glob)llm-dlc/traces/*/manifest.json"
# A landing that was refused leaves no merge behind: the line and the series it refused.
REFUSED = [("7b4c7b4eccd9ae8c08e882c779a6c5880c195634", "9c91b9469f30b578d6810cab8ff29b061414ca42")]


def git(*args):
    return subprocess.run(["git", "-C", Path(__file__).parents[2], *args], capture_output=True, check=True).stdout


def both_wrote(merge):
    """The manifests that both sides of a merge had changed."""
    merged, left, right = merge
    base = git("merge-base", left, right).decode().strip()
    ours, theirs = (set(git("diff-tree", "-r", "--name-only", base, side, "--", MANIFESTS).decode().split()) for side in (left, right))
    return [(merged, left, right, path) for path in sorted(ours & theirs)]


def history():
    merges = [row.split() for row in git("log", "--merges", "--format=%H %P", "HEAD").decode().splitlines()]
    tip = git("for-each-ref", "--format=%(objectname)", "refs/itl/writer/v1/line").decode().split()
    line = set(git("rev-list", "--first-parent", *tip).decode().split()) if tip else set()
    with ThreadPoolExecutor(16) as pool:
        found = [join for joins in pool.map(both_wrote, [m for m in merges if len(m) == 3] + [(None, *pair) for pair in REFUSED]) for join in joins]
    for merge, left, right, path in found:
        key, on_the_line = f"{(merge or right)[:12]} {path.split('/')[2]}", "left" if left in line else "right" if right in line else None
        try:
            left, right, merged = (revision and json.loads(git("show", f"{revision}:{path}")) for revision in (left, right, merge))
        except (ValueError, subprocess.CalledProcessError):
            continue  # left in conflict, or gone
        if not merged or merged["log"]["sha256"] in (left["log"]["sha256"], right["log"]["sha256"]):  # else its session wrote on meanwhile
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
