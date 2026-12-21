"""Read the dependency inputs in one reconciliation of the worker, project and assembly histories."""
import json
from pathlib import Path

from . import ROOT, admission_capture, capture, digest, encode, fork_capture, impact, supply_capture, worker_version


def _december(revision):
    """Only the December reference can use the recorded bindings to files on its own ancestry."""
    if revision != impact.REVISION:
        raise ValueError("recorded sources require the December reference revision")
    raw = Path(__file__).with_name("examples").joinpath("december-sources.json").read_bytes()
    if digest(raw) != "218f1adbe90e180b5324272ca8e761f114630c3bf3a0e2770f5454f1ebee0389":
        raise ValueError("recorded December source bindings differ")
    return json.loads(raw)


def _versions(tree, history, inputs, recorded):
    """Retain each worker's actual commit ID. Only the files supplying the digest can come from elsewhere."""
    if not recorded:
        return admission_capture.runner_versions(tree, history, inputs)
    ordinary = [fact for fact in history["jobs"] if fact.get("runnerCommit") not in recorded]
    versions = admission_capture.runner_versions(tree, {"jobs": ordinary}, inputs)
    by_ancestor = worker_version.read_many(tree, (source["ancestor"] for source in recorded.values()))
    for commit, source in recorded.items():
        version = by_ancestor[source["ancestor"]]
        if digest(encode(version)) != source["versionSha256"]:
            raise ValueError(f"recorded runner sources differ for {commit}")
        versions[commit] = version
    return versions


def at(revision, *, rounds=False, recorded=False):
    """By default every check uses its original source commit, including other lines of work."""
    sources = _december(revision) if recorded else {}
    tree = capture.LocalTree(ROOT, revision)
    if tree.sha != revision:
        raise ValueError("expected the exact dependency source commit")
    inputs = {}
    supply = supply_capture.Supply()

    def observe(job, result):
        supply.observe(job, result)
        row = admission_capture.project(job, result)
        row.pop("worker", None)
        inputs[job["id"]] = row

    history, proof = fork_capture.collect(tree, observe)
    if rounds:
        from . import round_capture
        round_capture.extend(tree, history, proof, recorded=sources.get("rounds"))
    data = dict(schema="factory-path-inputs/v1", proof=proof, supply=supply.collect(tree, history),
                gates=inputs, versions=_versions(tree, history, inputs, sources.get("workers")))
    if recorded:
        from . import paths
        expected = paths.ROUND_REFERENCE if rounds else paths.REFERENCE
        if digest(encode(history)) != impact.HISTORY or digest(encode(data)) != expected:
            raise ValueError("recorded sources do not reproduce the December history and dependencies")
    return history, data
