"""Import time observations and the reported runner versions, without loading code from the tree."""
import re

from . import capacity_versions, capture, digest, encode, proposal, runner_inventory


def runner_versions(tree, commits):
    # Only runners with the reviewed time interface use this inventory.
    names = {key: "jobs/" + name for key, name in proposal.NAMES.items()}
    sources = ("jobs/pipeline.py", *names.values())
    versions = dict.fromkeys(commits)
    inventories = capacity_versions.inventories(tree, versions, sources=sources, marker="jobs/runner_time.py")
    for key, entry in inventories.items():
        if entry is runner_inventory.NO_MARKER:
            versions[key] = dict(legacy=True)
            continue
        source, scoped = entry
        if all(path in source.files for path in sources):
            versions[key] = dict(digest=source.expanded, caller=source.files["jobs/pipeline.py"],
                                 code={k: source.files[path] for k, path in names.items()})
            if scoped.get("contractSha256") == capacity_versions.CLOCK_CONTRACT:
                versions[key]["contractSha256"] = scoped["contractSha256"]
    return versions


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
    versions = runner_versions(tree, commits)
    return dict(schema=SCHEMA, history=history, versions=versions, evidence=details)
