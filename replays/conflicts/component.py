"""Route the paths that actually conflicted in two-parent merges since the 25 November merge survey began.

Git records the parents, not why a file was settled. Reconstruct Git's conflict list and compare today's
classification with the reviewed file roles below. A role says which rule can try, never that it succeeded.
"""
import os
from pathlib import Path
import subprocess

from factory.base.places import scratch
from factory.landing import merge_resolution
import git_objects

ROOT = Path(__file__).resolve().parents[2]
WATCH = [merge_resolution]

# The generated files and special pages seen in the survey, with a neutral session name. A newly encountered
# path needs judgment until we know otherwise. Keep this inventory independent of the resolver's constants.
ROLES = {
    "llm-dlc/traces/session/manifest.json": "trace",
    "llm-dlc/traces/README.md": "trace",
    "llm-dlc/traces/metrics.json": "trace",
    "llm-dlc/traces/loops.json": "trace",
    "llm-dlc/traces/loops.md": "trace",
    "llm-dlc/traces/session/metrics.json": "trace",
    "llm-dlc/traces/session/summary.md": "trace",
    "llm-dlc/index.json": "trace",
    "llm-dlc/README.md": "trace",
    "llm-dlc/loops/queue.jsonl": "journal",
    "lib/tests/costs.json": "costs",
    "verification/findings.md": "findings",
    "verification/scripts.json": "scripts",
    "verification/scripts.md": "scripts",
}


def public(paths):
    def label(path):
        match path.split("/", 3):
            case ["llm-dlc", "traces", _, name]:
                return f"llm-dlc/traces/session/{name}"
        return path
    return [label(path) for path in paths]


def history():
    cmd = git_objects.git_command(ROOT)
    rows = subprocess.check_output([*cmd, "log", "--merges", "--max-parents=2", "--since-as-filter=2026-11-25T00:00:00Z",
                                    "--format=%H %P", "HEAD"])
    pairs = [line.split(b" ", 1) for line in rows.splitlines()]
    if not pairs:
        return
    # One process for the whole batch. Even a read-only survey must give merge-tree a place to write its trees.
    objects = subprocess.check_output([*cmd, "rev-parse", "--path-format=absolute", "--git-path", "objects"]).decode().strip()
    with scratch("merge-replay-") as folder:
        env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_OBJECT_DIRECTORY": folder, "GIT_ALTERNATE_OBJECT_DIRECTORIES": objects}
        output = subprocess.check_output([*cmd, "merge-tree", "--write-tree", "--stdin", "--name-only", "--no-messages"],
                                         input=b"".join(parents + b"\n" for _, parents in pairs), env=env)

    # --stdin gives a NUL-delimited status, tree id and paths, then an extra NUL, even for a clean merge.
    *records, tail = output.split(b"\0\0")
    if tail:
        raise ValueError("incomplete merge-tree batch")
    for (merge, _), record in zip(pairs, records, strict=True):
        status, tree, *paths = record.decode().split("\0")
        if not tree or status != ("0" if paths else "1"):
            raise ValueError(f"unexpected merge-tree record for {merge.decode()}")
        if paths:
            yield merge.decode(), paths, [[path, ROLES.get(path, "work")] for path in public(paths)]


def answer(paths):
    return [[label, merge_resolution.kind(path)] for label, path in zip(public(paths), paths)]
