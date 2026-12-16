"""Import time observations and the reported runner versions, without loading code from the tree."""
import hashlib
import re
import subprocess

from . import capacity_versions, capture, digest, encode, proposal


def _version(tree, commit):
    # The current caller uses the expanded code_files inventory. Older inventories
    # and callers do not establish use of the reviewed interface.
    if not isinstance(commit, str) or not re.fullmatch("[0-9a-f]{40}", commit):
        return None
    try:
        runner = capture.LocalTree(tree.repo_root, commit)
        if runner.sha != commit:
            return None
        layout = capacity_versions._layout(runner, commit)
        paths = [p for p, _ in layout]
        if "jobs/runner_time.py" not in paths:
            return dict(legacy=True)
        blobs = runner.read_many(paths)
        inventory = hashlib.sha256()
        for path, (_, size) in layout:
            raw = blobs[path]
            if len(raw) != size:
                raise ValueError("incomplete runner inventory")
            inventory.update(f"{path}\0{size}\0".encode() + raw)
        return dict(digest=inventory.hexdigest(), caller=digest(blobs["jobs/pipeline.py"]),
                    code={k: digest(blobs["jobs/" + name]) for k, name in proposal.NAMES.items()})
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError):
        return None


def _fields(job, result):
    roles = result["runnerRoles"]
    code = result["runner"]["code"]
    attention = result["attention"]
    logs = [a for a in attention if a.startswith("took ") and "× the estimate" in a]
    steps = [s for s in result["steps"] if s["index"] != 0]
    skipped = [s for s in steps if s["status"] == "skipped"]
    return dict(spec=encode(job) == encode(result["job"]["spec"]),
                completed=all(roles[role]["state"] == "completed" for role in ("preparation", "interpretation")),
                roles=all(encode(roles[role].get("code")) == encode(code) for role in ("preparation", "interpretation")),
                positions=[s["index"] for s in steps] == list(range(1, len(job["steps"]) + 1)),
                skipped=len(skipped), skippedClean=all(s.get("wallSeconds") is None and "timeoutJournal" not in s
                                                       for s in skipped),
                ratioPresent="durationOfEstimate" in result["usage"],
                warnings=[digest(s.encode()) for s in logs])


def at(root, revision):
    from .audit_runner import SCHEMA

    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("expected an exact local commit for the collected jobs")
    tree = capture.LocalTree(root, revision)
    if revision != tree.sha:
        raise ValueError("expected a commit")
    details = {}

    def observe(job, result):
        if result and (result.get("runner") or {}).get("code"):
            try:
                details[job["id"]] = _fields(job, result)
            except (KeyError, TypeError, AttributeError, ValueError):
                pass  # Retain the job and identify the absent evidence.

    history = capture.capture(tree, observe=observe)
    commits = sorted({row["runnerCommit"] for row in history["jobs"] if row.get("runnerCommit")})
    versions = {sha: _version(tree, sha) for sha in commits}
    return dict(schema=SCHEMA, history=history, versions=versions, evidence=details)
