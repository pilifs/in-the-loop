"""Import prerequisite declarations alongside the exact cohort used for time reviews."""
import re

from . import ROOT, capture, digest, encode, published, worker_version
from .admission import HISTORY
import worker_slots
import runner_capacity


def project(job, receipt):
    needs = job.get("needs") or []
    row = dict(needs=[n["job"] for n in needs if "job" in n], supersedes=job.get("supersedes"),
               readiness=sum("readiness" in n for n in needs))
    if len(needs) != len(row["needs"]) + row["readiness"] or any(len(n) != 1 for n in needs):
        raise ValueError("unknown prerequisite type")
    if not receipt:
        return row
    runner, limits = receipt["runner"], receipt["limits"]
    # Never embed a hostname, process ID, command, environment or scheduling diagnostic.
    if runner.get("backend") == "local" and runner.get("host") and runner.get("pid"):
        row["worker"] = dict(group=digest(encode(["local/v1", runner["host"], runner["pid"]])),
                             workers=runner.get("workers"), cpus=runner.get("cpus"),
                             memoryBudgetBytes=runner.get("memoryBudgetBytes"),
                             isolation=runner.get("isolation"), jobCpus=limits.get("cpus"),
                             jobMemoryBytes=limits.get("memoryLimitBytes"))
        if "assignment" in runner:
            row["worker"]["assignment"] = worker_slots.checked(runner["assignment"])
        if "capacity" in runner:
            row["worker"]["capacity"] = runner_capacity.checked(runner["capacity"], row["worker"]["assignment"])
    row["attemptNumber"] = (receipt.get("attempt") or {}).get("number")
    return row


def at(revision, promotion=None):
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("supply an exact factory commit")
    tree = capture.LocalTree(ROOT, revision)
    if tree.sha != revision:
        raise ValueError("expected a commit")
    inputs = {}

    def observe(job, receipt):
        inputs[job["id"]] = project(job, receipt)

    history = capture.capture(tree, observe=observe)
    return dict(schema=HISTORY, history=history, inputs=inputs, versions=runner_versions(tree, history, inputs),
                promotion=published.attest(history, promotion) if promotion else None)


def runner_versions(tree, history, inputs):
    # Bind each timed admission to the scheduler at the commit the worker named.
    versions = {}
    for fact in history["jobs"]:
        commit = fact.get("runnerCommit")
        if commit and fact.get("admittedAt") and inputs[fact["id"]]["needs"] and commit not in versions:
            versions[commit] = worker_version.read(tree, commit)
    return versions
