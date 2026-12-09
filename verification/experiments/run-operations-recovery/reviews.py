"""Retry the actual historic publisher inputs in private copies without submitting work."""
import argparse
from collections import Counter
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import project_review
import review_preparation as prep
from project_evidence import JobOutput, load
from project_pr import Problem

CASES = {"junit": ("junit-team/junit-framework/6261", "20261208-181053-pr-junit-framework-6-review-e8fa692f"),
         "resilience": ("resilience4j/resilience4j/2506", "20261208-181125-pr-resilience4j-2506-review-b556d961")}
# Trace commits can be rewritten on landing. These reachable commits contain the exact case tree
# and batch blob of the recorded execution, so a new checkout does not need this machine's reflog.
LANDED_INPUTS = {
    "20261208-181053-pr-junit-framework-6-review-e8fa692f": ("e568ed1133eb9161a39d45a2aac6267186264858", "3a98d7ac5f73e49b47fad13b832cc5c3d4cf57d3", "f9ed30cbe16cfa9ca639aa9661b71905ff64fd0d"),
    "20261208-181125-pr-resilience4j-2506-review-b556d961": ("3fdf0fd1850924682fd752f31ff44572eac2678e", "91e7b3ad69ac861ae3d15288ecfebaf40601f3ea", "98c9f68d79ba83fbbfbf16d3a71b38e1d9bed8e7"),
    "20261208-181125-pr-resilience4j-2506-review-a206aacc": ("1971bdff5f0e8bb2c378f2a8535b5169441d7758", "eddb8f24c947bb1166e6f45835b11ce444e9244f", "000061209111e4ffdf847e91156dbf3ebfec10e8"),
}


def original(name, target, override=None):
    family, job = CASES[name]
    directory, = (ROOT / "verification/projects" / family).glob("*/assessments/schedule-cover-1")
    rel = directory.relative_to(ROOT)
    job = override or job
    raw = JobOutput(ROOT, job)
    revision, tree_id, batch_id = LANDED_INPUTS[job]
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT)
    assert git("rev-parse", revision + ":" + str(rel)).decode().strip() == tree_id
    target.mkdir()
    prep.localize(ROOT, target, rel)
    archive = git("archive", revision, "--", str(rel))
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(target, filter="data")
    case = target / rel
    pair = load(case / "comparison.json")
    batch = Path("verification/batches") / (pair["entry"] + "-proof.json")
    assert git("rev-parse", revision + ":" + str(batch)).decode().strip() == batch_id
    prep.localize(ROOT, target, batch).write_bytes(git("show", revision + ":" + str(batch)))
    docs = [pair, load(case / "plan.json"), load(case / "handoff.json")]
    for path in set(prep.input_paths(docs)):
        if not path.is_relative_to(rel) and (ROOT / path).is_file():
            prep.localize(ROOT, target, path)
    for name in raw.outputs:
        if name.startswith((rel / "runs" / job).as_posix() + "/"):
            member = prep.localize(ROOT, target, raw.directory / "outputs" / name)
            member.write_bytes(raw.output(name))
    view = {"jobs": [{"id": job, "state": "collected", "result": {"where": "collected"}}]}
    return pair, case, job, raw, view


def junit(root):
    origin = root / "repo"
    pair, case, job, raw, view = original("junit", origin)
    prior_work = load(case / "plan.json")["priorWork"]
    assert isinstance(prior_work, dict)
    directory = origin / raw.directory
    staged = root / "staged-receipt"
    directory.rename(staged)
    directory.mkdir()
    try:
        JobOutput(origin, job)
    except Problem as exc:
        assert "collect the receipt" in str(exc)
    else:
        raise AssertionError("the pending fixture already held a collected receipt")
    pending = {"jobs": [{"id": job, "state": "queued", "why": None, "result": None}]}
    first = project_review.publish(origin, pair, pending)
    assert first["state"] == "waiting for jobs"
    assert first["attempts"][0]["blocker"] == "awaiting a collected job receipt"
    assert "awaiting a collected job receipt" in (case / "review.md").read_text()
    before = prep.files(case)
    directory.rmdir()
    staged.rename(directory)
    assert hashlib.sha256(JobOutput(origin, job).raw).digest() == hashlib.sha256(raw.raw).digest()
    frozen = prep.freeze(origin, pair, view, root / "evidence")
    directory.rename(staged)
    directory.mkdir()
    fail_after_json = False
    def stop(*_):
        nonlocal fail_after_json
        candidate = root / "retry" / case.relative_to(origin) / "review.json"
        fail_after_json = candidate.is_file() and load(candidate)["state"] == "reported"
        raise RuntimeError("fixture presentation failure")
    with mock.patch.object(project_review, "render", side_effect=stop):
        try:
            prep.prepare(frozen, root / "retry")
        except RuntimeError as exc:
            assert str(exc) == "fixture presentation failure"
        else:
            raise AssertionError("the forced render failure was ignored")
    assert fail_after_json and not (root / "retry").exists() and before == prep.files(case)
    assert project_review.record_publication_stop(origin, pair, "fixture presentation failure") is False
    assert before == prep.files(case)
    review, manifest = prep.prepare(frozen, root / "retry")
    plan = case / "plan.json"
    old_plan = plan.read_bytes()
    plan.write_bytes(old_plan + b"\n")
    try:
        prep.install(origin, pair, root / "retry", manifest)
    except Problem as exc:
        assert "another assessment or plan" in str(exc)
    else:
        raise AssertionError("changed plan accepted a previously prepared conclusion")
    finally:
        plan.write_bytes(old_plan)
    directory.rmdir()
    staged.rename(directory)
    prep.install(origin, pair, root / "retry", manifest)
    assert len(review["attempts"]) == 1 and review["attempts"][0]["receiptSha256"] == hashlib.sha256(raw.raw).hexdigest()
    assert load(case / "review.json") == review and (case / "review.md").is_file()
    assert review["priorWork"] == prior_work
    assert all(prior_work[key] in (case / "review.md").read_text() for key in ("assessment", "planSha256"))
    complete = prep.files(case)
    with mock.patch.object(project_review, "render", side_effect=RuntimeError("again")):
        try:
            project_review.publish(origin, pair, view)
        except RuntimeError as exc:
            assert str(exc) == "again"
        else:
            raise AssertionError("the completed review control did not fail")
    assert complete == prep.files(case)
    try:
        project_review.publish(origin, pair, pending)
    except Problem as exc:
        assert "predates a published receipt" in str(exc)
    else:
        raise AssertionError("stale collector view replaced the completed review")
    capture = frozen / "tree" / raw.directory / "outputs" / case.relative_to(origin) / "runs" / job / "execution.json"
    capture.unlink()   # the private fixture's registered raw output
    try:
        prep.prepare(frozen, root / "missing")
    except Problem as exc:
        assert "frozen job output changed" in str(exc)
    else:
        raise AssertionError("missing evidence was accepted by the retry")
    assert complete == prep.files(case)
    return {"job": job, "source": raw.receipt["sourceCommit"], "receiptSha256": hashlib.sha256(raw.raw).hexdigest(),
            "planSha256": manifest["planSha256"], "pendingAttempts": len(first["attempts"]),
            "openWhilePending": all(s["kind"] == "open" for c in first["claims"] for s in c["sides"].values()),
            "failedAfterJson": fail_after_json, "pendingFilesPreserved": len(before),
            "completedFilesPreserved": len(complete), "staleRefused": True, "missingOutputRefused": True,
            "originReceiptHiddenDuringRetry": True, "changedPlanRefused": True, "structuredPriorWorkRendered": True,
            "inputSha256": manifest["inputSha256"], "planRevision": manifest["planRevision"], "preparedFiles": manifest["files"]}


def resilience(root):
    origin = root / "repo"
    pair, case, job, raw, view = original("resilience", origin)
    try:
        project_review.publish(origin, pair, view)
    except Problem as exc:
        assert "successful attempts disagree on ('X4.7', 'fix')" in str(exc), str(exc)
    else:
        raise AssertionError("both contradictory rows reached publication")
    # Replay the current adapter's actual assembly of the mixed public observation. Every input is
    # a digest-checked output of the first attempt. The diagnostic measurement itself stays whole.
    rel = case.relative_to(origin)
    adapter = ROOT / rel / "public/adapter/review_one_permit_schedules.py"
    spec = importlib.util.spec_from_file_location("retained_resilience_adapter", adapter)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    def output(name):
        return raw.output((rel / "runs" / job / name).as_posix())
    originals = {name: output(name) for name in ("execution.json", "observations.json", "lost-return-finite.json")}
    original_rows = json.loads(originals["execution.json"])["rows"]
    mixed = json.loads(originals["lost-return-finite.json"])["rows"]
    target = lambda row: (row["claim"], row["side"]) == ("X4.7", "fix")
    assert mixed == [row for row in original_rows if target(row) and row["kind"] == "finite"]
    out = root / "derived"
    out.mkdir()
    execution = {"rows": list(mixed)}
    module.assemble_public_rows(execution, out, job)
    assert (out / "lost-return-finite.json").read_bytes() == originals["lost-return-finite.json"]
    assert execution["rows"] == [row for row in original_rows if target(row) and row["kind"] == "open"]
    # The historically corrected end-to-end assembly is the positive publisher control.
    # It contributes no bytes to the first attempt's derivation above.
    corrected = "20261208-181125-pr-resilience4j-2506-review-a206aacc"
    later = root / "positive"
    identity, _, _, control, view = original("resilience", later, corrected)
    review = project_review.publish(later, identity, view)
    answer, = [c["sides"]["fix"] for c in review["claims"] if c["id"] == "X4.7"]
    assert answer["kind"] == "open" and review["state"] == "reported"
    return {"job": job, "receiptSha256": hashlib.sha256(raw.raw).hexdigest(), "source": raw.receipt["sourceCommit"],
            "contradictionRefused": True, "planSha256": prep.sha(case / "plan.json"),
            "derivation": {"adapter": str(adapter.relative_to(ROOT)), "adapterSha256": prep.sha(adapter),
                           "inputs": {key: hashlib.sha256(data).hexdigest() for key, data in originals.items()},
                           "reason": "The same line combines the original and two recompilations. Preserve it as diagnostic evidence and leave the original-only claim open.",
                           "claim": "X4.7", "side": "fix", "originalKinds": ["finite", "open"], "derivedKind": "open"},
            "historicalPositiveControl": {"job": corrected, "receiptSha256": hashlib.sha256(control.raw).hexdigest(),
                                          "publisherKind": answer["kind"]}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=CASES)
    name = parser.parse_args().case
    processes = Counter()
    def observe(event, args):
        if event == "subprocess.Popen":
            command = args[1] if isinstance(args[1], (list, tuple)) else [str(args[1])]
            names = [Path(str(x)).name for x in command]
            if "pipeline.py" in names:
                processes["submissions"] += int("submit" in names or "resubmit" in names)
                processes["executions"] += int("run" in names)
            processes["executions"] += int(any(n in ("jbmc", "java", "jpf", "tlc") for n in names[:1]))
    sys.addaudithook(observe)
    with tempfile.TemporaryDirectory(prefix="review-retry-") as scratch:
        result = {"junit": junit, "resilience": resilience}[name](Path(scratch))
        assert not any(processes.values())
        print(json.dumps({**result, "proofSubmissions": processes["submissions"], "proofExecutions": processes["executions"]}, indent=2))
