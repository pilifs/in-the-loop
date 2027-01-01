"""Rehearse draft parsing, pin selection, competing edits and the readers of accepted briefs without a queue."""
import json
from types import SimpleNamespace

import brief_source
import source_lint
import viewer_invalidations
from factory.base import brief_paths, brief_record
from factory.briefs import brief_authoring
from factory.rules.watcher_gates import Refusal
from factory.services import watcher_gate_git
from viewer_export import readers

WATCH = [brief_paths, brief_authoring, brief_source]


def history():
    return iter(())


def _page(name, landed):
    runs = [] if landed is None else [{"phase": "domain", "status": "established", "landedRevision": f"{landed:040x}"}]
    doc = {"schema": brief_record.DELIVERY_SCHEMA, "briefId": name, "runs": runs,
           "results": {"status": "completed", "resultRevision": runs[0]["landedRevision"]} if runs else {}}
    return f"{brief_record.DEL_START}\n```json\n{json.dumps(doc)}\n```\n{brief_record.DEL_END}\n"


def source(trees):
    """The commit a job after the brief `sample` gets. Each tree maps a copy to the commit its landing names, or to null.
    `fails` in a tree is the Git command that can't read this commit."""
    def git(command, *args, check=True):
        out, code = "", 0
        if command in ("ls-tree", "show") and trees[int(args[command == "ls-tree"][:40], 16)].get("fails") == command:
            if check:
                raise RuntimeError("cannot read this commit")
            return SimpleNamespace(stdout="", returncode=128)
        if command == "ls-tree":
            commit, paths = args[1], args[3:]
            out = "\n".join(p for p in paths if p in trees[int(commit, 16)])
        elif command == "show":
            commit, _, path = args[0].partition(":")
            out = _page("sample", trees[int(commit, 16)][path])
        elif command == "log":
            paths = args[args.index("--") + 1:]
            out = "\n".join(f"{n:040x}" for n, tree in enumerate(trees)
                            if not n or any(tree.get(p, "") != trees[n - 1].get(p, "") for p in paths))
        elif command == "merge-base":
            code = int(int(args[1], 16) > int(args[2], 16))
        return SimpleNamespace(stdout=out, returncode=code)

    found = brief_source.first_source(git, f"{len(trees) - 1:040x}", "0" * 40, ("sample",), ())
    return None if found is None else int(found, 16)


def seen(path):
    """Which readers take one changed path for an accepted brief, and whether lint leaves it alone as a record."""
    try:
        watcher_gate_git.helpers({"shared": [path]})
        judged = False
    except Refusal:
        judged = True
    return {"viewerShows": readers.public_brief_path(path) == path, "judged": judged, "record": path.startswith(source_lint.RECORDS),
            "viewerRefreshes": "brief" in viewer_invalidations.classify_changed_paths([path])}


def answer(given):
    if "trees" in given:
        return {"sources": {why: source(trees) for why, trees in given["trees"].items()},
                "paths": {path: seen(path) for path in given["paths"]}}
    selected = []
    for present, pinned in given["lookups"]:
        try:
            selected.append(brief_paths.select("sample", present, pinned=pinned))
        except ValueError as exc:
            selected.append(str(exc))
    return {"authored": list(brief_authoring.parse(given["draft"])),
            "selected": selected,
            "conflicts": brief_paths.conflicts(given["left"], given["right"])}
