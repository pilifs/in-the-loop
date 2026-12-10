"""Read the two original collectors through the waiting review and the canonical writer."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))

import case_helpers
from commit_writer import Authority, LINE, key
from project_evidence import JobOutput
import project_review
import review_preparation

fixture = case_helpers.load(HERE.parent / "pr-first-attempt-evidence/writer_replay.py")
OUTPUT = HERE / "publication-check.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def cases():
    rows = read(HERE / "project-view.json")["repositories"]["core"]["rows"]
    selected = {}
    for row in rows:
        if row["number"] not in (1775, 1847):
            continue
        member = next(h for h in row["waveHistory"] if h["round"] == "1")
        report = member["publication"]
        attempt, = report["attempts"]
        selected[row["number"]] = (Path(report["path"]).parent, attempt, report["sha256"], member["slot"])
    require(set(selected) == {1775, 1847}, "both sealed first-wave cases are required")
    return selected


def report_facts(review):
    return {"revisions": review["revisions"], "planSha256": review["planSha256"],
            "claims": {c["id"]: {side: {k: s[k] for k in ("kind", "conclusion", "observation") if k in s}
                                  for side, s in c["sides"].items()} for c in review["claims"]}}


def inside(progress):
    selected = cases()
    authority = Authority(ROOT)
    record = read(progress)
    def save(label, value):
        record["observations"][label] = {"at": datetime.now(timezone.utc).isoformat(), **value}
        progress.write_text(json.dumps(record, indent=2) + "\n")
        return value

    def tree(which):
        return authority.call("rev-parse", authority.ref(LINE) + ":" + which).decode().strip()

    def deliver(number):
        case, attempt, original_sha, slot = selected[number]
        pair = read(ROOT / case / "comparison.json")
        view = {"jobs": [{"id": attempt["job"], "state": "collected", "case": pair["entry"],
                           "result": {"where": "collected", "receiptSha256": attempt["receiptSha256"]}}]}
        review = project_review.publish(ROOT, pair, view)
        head = authority.ref(LINE)
        raw = authority.call("cat-file", "blob", f"{head}:{case}/review.json")
        original = authority.call("cat-file", "blob", f"{record['source']}:{case}/review.json")
        require(review == json.loads(raw) and sha(original) == original_sha, "Git readback differs from the selected review")
        require(report_facts(review) == report_facts(json.loads(original)), "original deployment conclusions changed")
        require([a["receiptSha256"] for a in review["attempts"]] == [attempt["receiptSha256"]], "a different proof was consumed")
        aggregate = "review/" + str(case)
        with authority.ledger() as ledger:
            selected_review = ledger.selected(aggregate)
            cmd = ledger.command(selected_review["command"])
            effects = [r["id"] for r in ledger.db.execute(
                "SELECT id FROM events WHERE kind='ViewPublished' AND json_extract(payload,'$.aggregate')=? ORDER BY seq",
                (aggregate,))]
        require(len(effects) == 1, "the selected comparison has more or fewer than one published effect")
        admitted = authority.receipt(cmd["answer"]["submission"])
        return {"roundMember": slot, "case": str(case), "collector": attempt["job"], "collectorSha256": attempt["receiptSha256"],
                "command": cmd["id"], "event": key([authority.baseline()["repository"], "PrepareReview", cmd["id"]]),
                "generation": selected_review["generation"], "effect": effects[0], "writerAttempt": admitted["attempt"],
                "writerRevision": cmd["answer"]["revision"], "head": head, "reviewSha256": sha(raw),
                "originalReviewSha256": original_sha, "originalConclusionsReproduced": True, "questions": len(review["claims"])}

    before = save("before", {"jobTree": tree("verification/jobs"), "resultTree": tree("verification/results")})
    for case, _, _, _ in selected.values():
        require(not authority.call("ls-tree", authority.ref(LINE), "--", str(case / "review.json")),
                "this staging line already contains a published case")
    case, attempt, _, _ = selected[1847]
    pair = read(ROOT / case / "comparison.json")
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        queued = {"jobs": [{"id": attempt["job"], "case": pair["entry"], "state": "queued"}]}
        frozen = review_preparation.freeze(ROOT, pair, queued, work / "frozen")
        waiting, manifest = review_preparation.prepare(frozen, work / "prepared", repository=ROOT)
        rendered = work / "prepared" / case / "review.md"
        require(waiting["state"] == "waiting for jobs" and waiting["revisions"] == {"parent": pair["before"], "fix": pair["after"]},
                "the ordinary preparer did not render a waiting review for the registered case")
        require([a["job"] for a in waiting["attempts"]] == [attempt["job"]] and not manifest["receipts"],
                "waiting review already consumed an original proof")
        save("waiting", {"case": str(case), "state": waiting["state"], "job": attempt["job"], "planSha256": waiting["planSha256"],
                         "inputSha256": manifest["inputSha256"], "renderedSha256": sha(rendered.read_bytes())})
    save("generator", deliver(1775))
    after = save("backport", deliver(1847))
    repeat = save("duplicate", deliver(1847))
    require(after == repeat and after["case"] == str(case), "duplicate delivery changed the case, writer receipt or revision")
    final = save("after", {"jobTree": tree("verification/jobs"), "resultTree": tree("verification/results")})
    require(before == final, "publication changed the registered proof jobs or collector results")


def run(scope):
    selected = cases()
    host = Path(os.environ["VERIFY_RUNNER_ROOT"])
    source = os.environ["VERIFY_SOURCE_COMMIT"]
    blobs = {}
    paths = [HERE.relative_to(ROOT)]
    def census():
        result = {}
        for case, attempt, _, _ in selected.values():
            job = attempt["job"]
            rows = (host / "verification/.state/attempts" / job).glob("*/attempt.json")
            result[job] = sorted(read(p)["id"] for p in rows)
        return result
    before = census()
    for case, attempt, _, _ in selected.values():
        job = attempt["job"]
        collector = JobOutput(host, job)
        require(sha(collector.raw) == attempt["receiptSha256"] and collector.receipt["attempt"]["id"] in before[job],
                "the host does not hold the expected original collector and attempt")
        blobs[collector.directory / "result.json"] = collector.raw
        for name in collector.outputs:
            blobs[Path(name)] = collector.output(name)
        pair = read(ROOT / case / "comparison.json")
        paths.extend([Path(pair["setup"]["record"]).parent, Path("verification/batches") / (pair["entry"] + "-proof.json")])
    work, env, origin = fixture.install(scope, [c for c, _, _, _ in selected.values()], input_blobs=blobs, extra_paths=paths)
    progress = scope / "progress.json"
    record = {"schema": "merge-intake-publication-check/v1", "scope": "offline private canonical staging",
              "job": os.environ["VERIFY_JOB_ID"], "attempt": os.environ["VERIFY_ATTEMPT_ID"], "source": source,
              "upstream": origin, "originalAttemptsBefore": before, "observations": {}}
    progress.write_text(json.dumps(record) + "\n")
    env.update(VERIFY_RUNNER_ROOT=str(work), VERIFY_REPO_STORE=str(work / ".jj/repo"))
    try:
        fixture.command(work, env, [sys.executable, str(Path(__file__).relative_to(ROOT)), "--staged", str(progress)])
        record = read(progress)
        record["originalAttemptsAfter"] = census()
        require(before == record["originalAttemptsAfter"], "the host started another original proof")
        record["newProofStarts"] = 0
    except Exception as exc:
        record = read(progress)
        record["firstBlocker"] = str(exc)
        raise
    finally:
        OUTPUT.write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--staged"]:
        inside(Path(sys.argv[2]))
    else:
        try:
            with tempfile.TemporaryDirectory(prefix="merge-intake-writer-") as temp:
                run(Path(temp))
        except Exception as exc:
            if not OUTPUT.is_file() or read(OUTPUT).get("attempt") != os.environ["VERIFY_ATTEMPT_ID"]:
                OUTPUT.write_text(json.dumps({"schema": "merge-intake-publication-check/v1",
                                              "job": os.environ["VERIFY_JOB_ID"], "attempt": os.environ["VERIFY_ATTEMPT_ID"],
                                              "source": os.environ["VERIFY_SOURCE_COMMIT"], "firstBlocker": str(exc)}, indent=2) + "\n")
            raise
