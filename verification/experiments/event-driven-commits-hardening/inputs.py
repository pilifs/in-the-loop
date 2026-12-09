"""Read back the ordinary archive restore or repeat the reconstructed launch incident."""

from __future__ import annotations

import argparse
import contextlib
import gzip
import hashlib
import json
from pathlib import Path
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
    args = parser.parse_args()
    result = preflight() if args.command == "preflight" else restored(args.result_root, args.outputs_root)
    print(json.dumps(result, indent=2))
