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
            if "assignment" not in runner:
                raise ValueError("runner capacity has no corresponding worker assignment")
            row["worker"]["capacity"] = runner_capacity.checked(runner["capacity"], row["worker"]["assignment"])
    row["attemptNumber"] = (receipt.get("attempt") or {}).get("number")
    return row


def _capture(revision, promotion):
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("supply an exact factory commit")
    tree = capture.LocalTree(ROOT, revision)
    if tree.sha != revision:
        raise ValueError("expected a commit")
    inputs = {}

    def observe(job, receipt):
        inputs[job["id"]] = project(job, receipt)

    history = capture.capture(tree, observe=observe)
    data = dict(schema=HISTORY, history=history, inputs=inputs,
                promotion=published.attest(history, promotion) if promotion else None)
    return tree, data


def at(revision, promotion=None, *, include_capacity=False):
    if include_capacity:
        return capacity_at(revision, promotion)[0]
    tree, data = _capture(revision, promotion)
    data["versions"] = runner_versions(tree, data["history"], data["inputs"])
    return data


def capacity_at(revision, promotion=None, *, mapping=None, record=False):
    from . import capacity_versions, runner_map
    tree, data = _capture(revision, promotion)
    history = data["history"]
    # Both projections retain the original commit keys and v1 encoding.
    commits = sorted({f["runnerCommit"] for f in history["jobs"] if f.get("runnerCommit")})
    index = capacity_versions.inventories(tree, commits, sources=(worker_version.SCHEDULER,))
    mapped = {}
    if mapping is not None:
        mapped = runner_map.resolve(tree, commits, index, mapping)
        index.update({key: item for key, (_, item) in mapped.items()})
    data["capacityVersions"] = {k: index[k][1] if k in index else capacity_versions.project(None) for k in commits}
    data["versions"] = {k: worker_version.project(index[k][0] if k in index else None)
                        for k in _consumers(history, data["inputs"])}
    pin = digest(encode(data))
    if mapping is not None and pin != mapping["historySha256"]:
        raise ValueError("reconstructed history differs from the runner map")
    if record:
        if mapping is not None:
            raise ValueError("record only from direct runner sources")
        mapping = runner_map.build(tree, commits, index, pin)
    return data, runner_map.report(data, pin, index, mapped, mapping), mapping


def _consumers(history, inputs):
    return (f["runnerCommit"] for f in history["jobs"]
            if f.get("runnerCommit") and f.get("admittedAt") and inputs[f["id"]]["needs"])


def runner_versions(tree, history, inputs):
    return worker_version.read_many(tree, _consumers(history, inputs))
