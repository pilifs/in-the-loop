"""Retain a private review inventory against the export pinned by this attempt."""
from pathlib import Path
import os

import immutable


def handoff(router, attempt, job, capture, repo):
    # Capture and review agree about which regular files the source commit already holds.
    exclude = capture.beyond_commit(repo, attempt.work_dir, attempt.record["source"])
    scope = attempt.record["storage"]["access"]
    members = []
    for directory, folders, files in os.walk(attempt.work_dir):
        for name in sorted([*files, *(n for n in folders if (Path(directory) / n).is_symlink())]):
            path = Path(directory) / name
            rel = str(path.relative_to(attempt.work_dir))
            if not exclude(rel, False):
                members.append({"path": rel, "bytes": path.lstat().st_size,
                                "type": "link" if path.is_symlink() else "file"})
    if not members:
        return {"members": 0, "state": "unchanged export"}
    allocation = router.allocate("scratch", job["id"], "review files created or changed by the attempt",
                                 attempt.id, access=scope)
    info = {"schema": "attempt-scratch-review/v1", "attempt": attempt.id, "source": attempt.record["source"],
            "members": sorted(members, key=lambda r: r["path"])}
    immutable.publish(Path(allocation["path"]) / "review.json", immutable.encoded(info))
    with router.writer() as db:
        db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", ("review/" + attempt.id, allocation["id"]))
        router.event(db, "scratch review", attempt.id, allocation["id"])
    return {"members": len(members), "bytes": sum(m["bytes"] for m in members),
            "allocation": allocation["id"], "state": "pending review"}
