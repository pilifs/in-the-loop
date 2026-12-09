"""Reopen JUnit's first receipt twice and interrupt the first delivery before installation.

Run from the repository root: python3 PATH/recover.py NEW_PRIVATE_DIRECTORY
The published reviews are read-only controls. All replay writes go to the new directory.
"""

import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import signal
import subprocess
import sys
from datetime import datetime, timezone


ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import review_preparation as prep


CASE = Path(__file__).resolve().parents[1].relative_to(ROOT)
HISTORY = CASE.with_name("schedule-cover-1")
JOB = "20261208-181053-pr-junit-framework-6-review-e8fa692f"
PLAN_SHA = "9a1089e1097ec660370556acae5d79ac66ce4db752ea192c27a4d304c156fe2c"
RECEIPT_SHA = "750b93a9578d7d368ab9fb8154ec7e088b36c024a7b8fec485875c26f46b8749"


def read(path):
    return json.loads(path.read_bytes())


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(record):
    return hashlib.sha256(json.dumps(record, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def check_generation(root, manifest):
    """Read the bytes, the receipt, the caller rows and the links independently of the renderer."""
    case = root / HISTORY
    for name, expected in manifest["files"].items():
        assert prep.sha(case / name) == expected, name
    assert manifest["planRevision"] == 1 and manifest["planSha256"] == prep.sha(case / "plan.json") == PLAN_SHA
    receipt_path = root / "verification/results/2026/12/08" / JOB / "result.json"
    assert prep.sha(receipt_path) == manifest["receipts"][JOB]["receipt"] == RECEIPT_SHA
    receipt = read(receipt_path)
    assert receipt["id"] == JOB and receipt["status"] == "passed"
    declared = {r["path"]: r for r in receipt["outputs"]}
    assert len(declared) == 39 and sum(r["bytes"] for r in declared.values()) == 1629931
    for name, row in declared.items():
        path = Path(name).relative_to(HISTORY)
        assert (case / path).stat().st_size == row["bytes"]
        assert manifest["files"][str(path)] == row["sha256"] == manifest["receipts"][JOB]["outputs"][name]

    review = read(case / "review.json")
    assert [(a["job"], a["receiptSha256"]) for a in review["attempts"]] == [(JOB, RECEIPT_SHA)]
    assert review["planSha256"] == PLAN_SHA and review["assessment"] == HISTORY.name
    historical = read(ROOT / HISTORY / "review-under-revision-1.json")
    assert review["claims"] == historical["claims"] and review["findings"] == historical["findings"]
    claims = {c["id"]: c for c in review["claims"]}
    plan = read(case / "plan.json")
    assert set(claims) == {c["id"] for c in plan["claims"]} and len(claims) == 15
    observed = read(case / "runs" / JOB / "observations.json")["deployments"]["pins"]["observations"]
    finite = {(r["id"], r["side"]): r["outcome"] for r in observed}
    assert len(observed) == len(finite) == 26
    for (claim, side), outcome in finite.items():
        grade = claims[claim]["sides"][side]
        assert grade["conclusion"] == "matched" and outcome == grade["observation"] == claims[claim]["expected"][side]
    open_sides = []
    for ident, claim in claims.items():
        for side, grade in claim["sides"].items():
            if (ident, side) in finite:
                continue
            assert grade["kind"] == grade["conclusion"] == "open"
            assert "MethodHandle.linkToSpecial" in grade["blocker"]
            open_sides.append([ident, side, grade["receipt"]])
    assert {(i, s) for i, s, _ in open_sides} == {(i, s) for i in ("T6.8", "T6.15") for s in ("parent", "fix")}

    links = set()
    def references(value):
        if isinstance(value, dict):
            for item in value.values():
                references(item)
        elif isinstance(value, list):
            for item in value:
                references(item)
        elif isinstance(value, str) and not any(c.isspace() for c in value) and value.endswith((".md", ".json", ".jsonl.gz", ".txt")):
            if not value.startswith(("/", "https://", "http://")):
                links.add(value)
    references(review)
    for target in re.findall(r"\]\(([^)\s]+)\)", (case / "review.md").read_text()):
        path = target.split("#", 1)[0]
        if path and not path.startswith(("https://", "http://")):
            links.add(path)
    sidecars = {name: prep.sha((root if name.startswith(("verification/", "llm-dlc/", "examples/")) else case) / name)
                for name in sorted(links)}
    return {"members": len(manifest["files"]), "receiptOutputs": len(declared),
            "finiteMatched": len(finite), "open": open_sides, "references": sidecars,
            "markdownSha256": prep.sha(case / "review.md"), "jsonSha256": prep.sha(case / "review.json")}


def consume(work, invocation):
    stage = work / invocation
    _, manifest = prep.prepare(work / "frozen", stage)
    checked = check_generation(stage, manifest)
    print(json.dumps({"at": now(), "pid": os.getpid(), "inputSha256": manifest["inputSha256"],
                      "outputManifestSha256": prep.sha(stage / "prepared.json"), "readback": checked}), flush=True)
    if sys.stdin.readline().strip() != "install":
        raise RuntimeError("installation barrier closed")
    prep.install(work / "original", read(work / "frozen/input.json")["pair"], stage, manifest)


def sample(work, label):
    original = work / "original"
    files = prep.files(original / HISTORY)
    before = read(work / "unpublished.json")
    after = label == "after retry"
    expected = before if not after else {**before, **read(work / "retry/prepared.json")["files"]}
    assert files == expected
    assert all(((original / HISTORY / name).is_file() == after) for name in ("review.md", "review.json"))
    prior = {name: prep.sha(ROOT / HISTORY / name) for name in ("review.md", "review.json")}
    assert prior == read(work / "published-predecessor.json")
    row = {"at": now(), "readerPid": os.getpid(), "sample": label, "visibleFiles": len(files),
           "visibleFilesSha256": digest(files), "state": "complete" if after else "unpublished",
           "publishedPredecessor": prior}
    if after:
        row["readback"] = check_generation(original, read(work / "retry/prepared.json"))
    print(json.dumps(row))


def recover(work):
    work.mkdir(mode=0o700)
    retained = runpy.run_path(str(ROOT / "verification/experiments/run-operations-recovery/reviews.py"))
    pair, case, job, evidence, view = retained["original"]("junit", work / "original")
    assert job == JOB and hashlib.sha256(evidence.raw).hexdigest() == RECEIPT_SHA
    assert prep.sha(case / "plan.json") == PLAN_SHA
    prep.freeze(work / "original", pair, view, work / "frozen")
    save(work / "unpublished.json", prep.files(case))
    save(work / "published-predecessor.json", {name: prep.sha(ROOT / HISTORY / name) for name in ("review.md", "review.json")})
    args = [sys.executable, str(Path(__file__).resolve()), str(work)]
    def reader(label):
        return json.loads(subprocess.check_output([*args, "read", label], text=True))
    samples, attempts = [], []
    for attempt in ("first", "retry"):
        if attempt == "retry":
            samples.append(reader("immediately before retry"))
        with subprocess.Popen([*args, "consume", attempt], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as child:
            message = child.stdout.readline()
            if not message:
                raise RuntimeError(f"{attempt} preparation stopped before verification, exit {child.wait()}")
            ready = json.loads(message)
            if attempt == "first":
                samples.append(reader("before interruption"))
                child.kill()
                assert child.wait() == -signal.SIGKILL
            else:
                assert ready["inputSha256"] == attempts[0]["inputSha256"]
                assert ready["outputManifestSha256"] == attempts[0]["outputManifestSha256"]
                child.communicate("install\n")
                assert child.returncode == 0
            attempts.append({**ready, "invocation": attempt, "end": now(), "exit": child.returncode})
        samples.append(reader("after interruption" if attempt == "first" else "after retry"))
    save(work / "interruption.json", {"consumer": "review_preparation.freeze/prepare/install",
         "barrier": "After hashing every prepared member and reading every review link, before calling install.",
         "inputFileSha256": prep.sha(work / "frozen/input.json"), "attempts": attempts, "readerSamples": samples})


if __name__ == "__main__":
    scratch = Path(sys.argv[1]).resolve()
    if len(sys.argv) == 2:
        recover(scratch)
    elif sys.argv[2] == "read":
        sample(scratch, sys.argv[3])
    elif sys.argv[2] == "consume":
        consume(scratch, sys.argv[3])
