"""Two lines' manifests of one session, joined where their lines merge. Nothing that either side published may be lost."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess

import trace_publication

WATCH = [trace_publication]
MANIFESTS = ":(glob)llm-dlc/traces/*/manifest.json"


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
    with ThreadPoolExecutor(16) as pool:
        found = [join for joins in pool.map(both_wrote, (m for m in merges if len(m) == 3)) for join in joins]
    for merge, left, right, path in found:
        try:
            left, right, merged = (json.loads(git("show", f"{revision}:{path}")) for revision in (left, right, merge))
        except (ValueError, subprocess.CalledProcessError):
            continue  # left in conflict, or gone
        if merged["log"]["sha256"] in (left["log"]["sha256"], right["log"]["sha256"]):  # else its session wrote on meanwhile
            yield f"{merge[:12]} {path.split('/')[2]}", {"left": left, "right": right}, compared(left, right, merged)


def answer(sides):
    return compared(**sides, merged=trace_publication.union(**sides, retain_bindings=True))


def compared(left, right, merged):
    if merged is None:
        return None  # the sides disagree, for a person to settle

    def of(manifest):
        logs, commits = manifest.get("logs") or {}, manifest.get("commits") or []
        return {k for k, v in logs.items() if v.get("url")} | {c["change_id"] for c in commits}
    return {"current": "left" if merged["log"]["sha256"] == left["log"]["sha256"] else "right",
            "lost": sorted((of(left) | of(right)) - of(merged))}
