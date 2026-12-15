"""Compare a capture with the tree named by a local annotated promotion tag.

This is a Git read during import or explicit source verification. It neither
checks today's remote refs nor authenticates the tagger, runner or publisher.
"""
import re
import subprocess

import promotion
from viewer_snapshot.job_history import INDEX
import layout

from . import ROOT, capture, encode


def _tag(git, pin):
    commit = git.sha
    git._git_bytes("merge-base", "--is-ancestor", commit, pin)
    name = promotion.tag_name(commit)
    # Resolve the ref once. Pin the actual tag object, even if the ref moves.
    tag = git._git_text("show-ref", "--verify", "--hash", "refs/tags/" + name).strip()
    message = git._git_text("cat-file", "tag", tag)
    tree = git._git_text("rev-parse", "--verify", commit + "^{tree}").strip()
    receipt = promotion.read_receipt(message)
    if (not message.startswith(f"object {commit}\ntype commit\ntag {name}\n")
            or not receipt or receipt.get("commit") != commit
            or receipt.get("tag") != name or receipt.get("tree") != tree
            or not promotion.ID_RE.fullmatch(str(receipt.get("id")))
            or not receipt["id"].endswith(commit[:12])
            or not re.fullmatch("[0-9a-f]{40}", str(receipt.get("base")))
            or receipt["base"] == commit):
        raise ValueError("local promotion tag and receipt disagree")
    git._git_bytes("merge-base", "--is-ancestor", receipt["base"], commit)
    test = receipt.get("test") or {}
    status = "unknown"
    if test.get("passed") is True and test.get("covering_run") and not test.get("skipped"):
        status = "passed"
    elif test.get("passed") is False and test.get("skipped") and not test.get("covering_run"):
        status = "skipped"
    return dict(commit=commit, tagObject=tag, tree=tree,
                decidedAt=capture.date((receipt.get("decided") or {}).get("at")), defaultRun=status)


def _complete(row):
    """Require a standalone job, its result and a reconciled index entry."""
    paths = [ref["path"] for ref in row["sources"]]
    key = row["id"]
    return (not row.get("gap") and any(layout.job_id_of(p) == key for p in paths)
            and any(layout.result_id_of(p) == (key, "result.json") for p in paths)
            and any(INDEX.fullmatch(p) for p in paths))


def attest(history, revision):
    """Return exact promoted matches, with launch evidence checked separately.

    Re-import from Git in the same bounded batches as capture. No locator in
    the caller's history is used as a path. Equality includes raw file hashes,
    so a later edit to a day index can conservatively exclude a whole day.
    """
    pin = history["revision"]
    if not all(isinstance(x, str) and re.fullmatch("[0-9a-f]{40}", x) for x in (revision, pin)):
        raise ValueError("expected exact promotion and history commit IDs")
    try:
        git = capture.LocalTree(ROOT, revision)
        if git.sha != revision or capture.LocalTree(ROOT, pin).sha != pin:
            raise ValueError("expected commits, not tag object IDs")
        result = _tag(git, pin)
        promoted = capture.capture(git)
    except subprocess.CalledProcessError as exc:
        raise ValueError("need a local annotated promotion tag and its commit in the history's ancestry") from exc

    jobs = {row["id"]: row for row in promoted["jobs"] if _complete(row)}
    matches, queue = [], []
    for row in history["jobs"]:
        other = jobs.get(row["id"])
        if other and encode(dict(row, lineage=None)) == encode(dict(other, lineage=None)):
            matches.append(row["id"])
            if other["lineage"] and encode(row.get("lineage")) == encode(other["lineage"]):
                queue.append(row["id"])
    return dict(result, matches=sorted(matches), queueMatches=sorted(queue))
