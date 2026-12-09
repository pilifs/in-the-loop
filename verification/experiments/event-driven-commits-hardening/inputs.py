"""Read back the ordinary archive restore or repeat the reconstructed launch incident."""

from __future__ import annotations

import argparse
import contextlib
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "verification/experiments/run-operations-recovery")]
JUNIT = "20261208-181053-pr-junit-framework-6-review-e8fa692f"
RESULT = "750b93a9578d7d368ab9fb8154ec7e088b36c024a7b8fec485875c26f46b8749"
RESULT_DIR = Path("verification/results/2026/12/08") / JUNIT


def digest(data):
    return hashlib.sha256(data).hexdigest()


def restored(result_root, outputs_root):
    raw = (result_root / RESULT_DIR / "result.json").read_bytes()
    receipt = json.loads(raw)
    if digest(raw) != RESULT or receipt["id"] != JUNIT or receipt["status"] != "passed":
        raise ValueError("the archived bytes do not identify the first passed JUnit result")
    folder = outputs_root / RESULT_DIR / "outputs"
    expected = {row["path"]: row for row in receipt["outputs"]}
    actual = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}
    if actual != set(expected) or len(actual) != 39:
        raise ValueError("the restored directory differs from the declared output inventory")
    sizes = 0
    for name in sorted(actual):
        data = (folder / name).read_bytes()
        if len(data) != expected[name]["bytes"] or digest(data) != expected[name]["sha256"]:
            raise ValueError("output digest or length mismatch for " + name)
        sizes += len(data)
    observation, = [name for name in actual if name.endswith("/observations.json")]
    rows = json.loads((folder / observation).read_bytes())["deployments"]["pins"]["observations"]
    if len(rows) != 26:
        raise ValueError("the retained receipt does not cover the 26 original caller observations")
    return {
        "schema": "itl-hardening-original-readback/v1", "job": JUNIT,
        "resultOccurrence": "20261208T235052Z-12444178b45da77f",
        "outputOccurrence": "20261208T234951Z-86741079316a5d97",
        "resultSha256": RESULT, "resultBytes": len(raw), "files": len(actual), "bytes": sizes,
        "observationRows": len(rows), "observationsSha256": expected[observation]["sha256"],
        "inventorySha256": digest(json.dumps(sorted((n, expected[n]["bytes"], expected[n]["sha256"])
                                                    for n in actual), separators=(",", ":")).encode()),
    }


def junit_checkpoint():
    """Exercise the ordinary publisher on the frozen first receipt in a disposable regression case."""
    import project_pr
    import project_review
    import review_preparation as prep
    import writer_outputs
    from commit_writer import Authority
    from project_evidence import load, write

    prior, = (ROOT / "verification/projects/junit-team/junit-framework/6261").glob("*/assessments/schedule-cover-1")
    rel = prior.relative_to(ROOT)
    plan_file = rel / "plan-revisions/1.plan.json"
    selected = {"assessment": prior.name, "revision": 1, "comparison": str(rel / "comparison.json"),
                "plan": str(plan_file), "planSha256": prep.sha(ROOT / plan_file),
                "job": JUNIT, "receiptSha256": RESULT}
    original = load(ROOT / plan_file)
    pair = {**load(prior / "comparison.json"), "assessment": "writer03-checkpoint-control",
            "entry": "writer03-checkpoint-control"}
    plan = {**original, "assessment": pair["assessment"], "entry": pair["entry"], "retainedAttempt": selected}
    view = {"jobs": [{"id": JUNIT, "state": "collected", "result": {"where": "collected"}}]}
    with tempfile.TemporaryDirectory(prefix="junit-checkpoint-control-") as tmp:
        root = Path(tmp) / "repo"
        root.mkdir()
        case = root / project_pr.folder(pair)
        case.mkdir(parents=True)
        write(case / "comparison.json", pair)
        write(case / "plan.json", plan)
        revision = "e568ed1133eb9161a39d45a2aac6267186264858"
        scenario = original["route"]["scheduleCover"]["path"]

        def original_file(name):
            target = case / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(subprocess.check_output(["git", "show", f"{revision}:{rel / name}"], cwd=ROOT))

        for name in ("routing.json", "handoff.json", scenario):
            original_file(name)
        for claim in load(case / scenario)["claims"]:
            original_file(claim["scenario"]["source"])
        files = set(prep.input_paths([pair, plan, load(case / "handoff.json")]))
        files.update([RESULT_DIR, rel / "runs" / JUNIT])
        authority = Authority(ROOT)
        writer_outputs.materialize(authority, authority.ref("HEAD"), files, root)
        # The successor causes a writer intake without a new collector event. Its immutable
        # baseline already contains the historical receipt. Exercise that normal path as well.
        from test_writer_workflows import Outage
        import writer_reviews
        test = unittest.TestCase()
        try:
            baseline = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            host = Outage(test, baseline_files=baseline, checkpoint_baseline=False)
            writer_review = project_review.publish(host.root, pair, {"jobs": []})
            command = writer_reviews.register(host.authority, pair, {"jobs": []})
            if (command["state"] != "completed" or list(command["answer"]["receipts"]) != [JUNIT]
                    or len(command["answer"]["receipts"][JUNIT]["outputs"]) != 39):
                raise ValueError("the ordinary writer did not admit the complete retained generation")
            writer_receipt = {"command": command["id"], "revision": command["answer"]["revision"],
                              "files": len(command["answer"]["files"])}
        finally:
            test.doCleanups()
        frozen = prep.freeze(root, pair, view, Path(tmp) / "input")
        review, manifest = prep.prepare(frozen, Path(tmp) / "generation")
        prep.install(root, pair, Path(tmp) / "generation", manifest)
        sides = [side for claim in review["claims"] for side in claim["sides"].values()]
        history = load(prior / "review-under-revision-1.json")
        if (review["state"] != "reported" or review["claims"] != history["claims"] or review != writer_review
                or [a["receiptSha256"] for a in review["attempts"]] != [RESULT]
                or len(manifest["receipts"][JUNIT]["outputs"]) != 39):
            raise ValueError("the publisher did not recover the historical claims and original receipt")
        again = project_review.publish(root, pair, view)
        if again != review:
            raise ValueError("the queue checkpoint changed the recovered report on redelivery")
        published = prep.sha(case / "review.json")
        controls = {}
        for label, altered, seen in (
            ("wrongReceipt", {**plan, "retainedAttempt": {**selected, "receiptSha256": "0" * 64}}, view),
            ("changedScope", {**plan, "claims": plan["claims"][:-1]}, view),
            ("staleView", plan, {"jobs": []}),
        ):
            write(case / "plan.json", altered)
            try:
                project_review.publish(root, pair, seen)
            except project_pr.Problem as exc:
                controls[label] = str(exc)
            else:
                raise ValueError(f"publisher accepted the {label} control")
            if prep.sha(case / "review.json") != published:
                raise ValueError("a refused delivery changed the visible generation")
        return {"schema": "writer03-checkpoint-regression/v1", "job": JUNIT, "receiptSha256": RESULT,
                "originalPlanSha256": selected["planSha256"], "matched": sum(s["conclusion"] == "matched" for s in sides),
                "open": sum(s["kind"] == "open" for s in sides), "outputs": len(manifest["receipts"][JUNIT]["outputs"]),
                "identicalRedelivery": True, "reviewSha256": published, "writer": writer_receipt, "refused": controls}


def preflight():
    import artifacts
    from commit_writer import Authority, LINE, WriterError
    import incidents
    import run_common
    import single_run
    import sync
    from sync_commands.writer import submit
    from test_promotion_records import paths
    from test_writer_workflows import Outage
    import writer_runs

    # The incident has an intentionally incomplete historical binding index. Its Git history,
    # local archive and workspaces are private to this replay. The case executions use a separate line.
    test = unittest.TestCase()
    try:
        Outage(test)
        with tempfile.TemporaryDirectory(prefix="writer03-preflight-") as tmp, contextlib.ExitStack() as stack:
            folder = Path(tmp)
            incident = incidents.pulsar(folder)
            repo = folder / "history"
            for name, value in paths(repo).items():
                stack.enter_context(mock.patch.object(sync, name, value))
            auth = Authority(repo)
            base = auth.call("rev-parse", incident["producer"] + "^").decode().strip()
            auth.initialize(base, "writer03-preflight", "bindings.json")
            gz = folder / "retained.gz"
            data = (repo / "payload").read_bytes()
            sha = digest(data)
            if sha != incident["digest"]:
                raise ValueError("the incident's retained payload changed")
            gz.write_bytes(gzip.compress(data, mtime=0))
            with contextlib.closing(artifacts.Archive()) as archive:
                for sid in ("peer", "affected"):
                    archive.seal_log(gz, sha, sid + "/" + sha, session=sid)
            opened = []

            def open_member(member, generation, parent):
                writer_runs.select_parent(sync.services(), auth, member, generation, parent)
                path, _ = single_run.workspace_folder(single_run.Run(repo, member), member, parent)
                actual, = run_common.working_parents(path)
                if actual != parent:
                    raise ValueError("the member opened another parent")
                opened.append({"member": member, "parent": actual})

            peer = incident["first"]["members"]["peer"]["member"]
            admitted_peer = submit(sync.services(), auth, "qualify-peer", base, peer)
            if admitted_peer["state"] != "accepted":
                raise ValueError("eligible peer was not admitted")
            rejected = incident["first"]["commit"]
            try:
                open_member("denied-member", 1, rejected)
            except WriterError as error:
                refusal = str(error)
                if "missing binding" not in refusal or sha not in refusal:
                    raise
            else:
                raise ValueError("the sibling-only parent was accepted")
            open_member("eligible-peer", 1, peer)
            selected = incident["later"]["commit"]
            owner = submit(sync.services(), auth, "admit-owning-binding", peer, selected)
            if owner["state"] != "accepted" or auth.ref(LINE) != selected:
                raise ValueError("the owning producer did not land its binding")
            open_member("qualified-member", 2, selected)
            return {
                "schema": "itl-hardening-reconstructed-preflight/v1", "base": base, "rejectedParent": rejected,
                "payloadSha256": sha, "refusal": refusal, "deniedCaseStarts": sum(
                    row["member"] == "denied-member" for row in opened),
                "workspaceOpens": opened, "producer": incident["producer"], "receipt": owner["descriptor"],
                "admitted": selected, "peerReceipt": admitted_peer["descriptor"],
                "independentTrees": incident["secondCheckoutTrees"],
            }
    finally:
        test.doCleanups()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("restore")
    check.add_argument("result_root", type=Path)
    check.add_argument("outputs_root", type=Path)
    commands.add_parser("preflight")
    commands.add_parser("junit-checkpoint")
    args = parser.parse_args()
    if args.command == "restore":
        result = restored(args.result_root, args.outputs_root)
    else:
        result = preflight() if args.command == "preflight" else junit_checkpoint()
    print(json.dumps(result, indent=2))
