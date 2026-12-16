"""Read the dependency inputs in one reconciliation of the worker, project and assembly histories."""
from . import ROOT, admission_capture, capture, fork_capture, supply_capture


def at(revision, *, rounds=False):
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
        round_capture.extend(tree, history, proof)
    return history, dict(schema="factory-path-inputs/v1", proof=proof, supply=supply.collect(tree, history),
                         gates=inputs, versions=admission_capture.runner_versions(tree, history, inputs))
