"""Exercise H3/H4 canonical staging-writer overlap, post-durability recovery, duplicate redelivery, same-basename Check.lean isolation, and H5 submission-time refusal."""
from __future__ import annotations

import copy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
sys.path.insert(0, str(ROOT / "jobs"))
sys.path.insert(0, str(ROOT / "lib/python"))
import case_helpers
from commit_writer import Authority, LINE, key
from project_evidence import JobOutput, digest, load
import project_review
import sync
import writer_effects
import writer_outputs
import writer_reviews

fixture = case_helpers.load(HERE.parent / "pr-first-attempt-evidence/writer_replay.py")
H3_CASE = "h3-lucene-frame-induction"
H4_CASE = "h4-codec-seed-113-114"


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def case(name: str) -> Path:
    folder, = (ROOT / "verification/projects").glob("*/*/releases/*/assessments/" + name)
    return folder.relative_to(ROOT)


def require(cond: bool, why: str) -> None:
    if not cond:
        raise ValueError(why)


def event_for(authority: Authority, cmd: dict) -> str:
    return key([authority.baseline()["repository"], "PrepareReview", cmd["id"]])


def observation(authority: Authority, cmd: dict) -> dict:
    event = event_for(authority, cmd)
    with authority.ledger() as ledger:
        delivery = ledger.db.execute(
            "SELECT state, tries FROM deliveries WHERE event=? AND consumer='review'", (event,)
        ).fetchone()
        effects = ledger.db.execute(
            "SELECT id FROM events WHERE kind='ViewPublished' AND json_extract(payload,'$.aggregate')=? ORDER BY seq",
            (cmd["aggregate"],),
        ).fetchall()
    return {
        "time": now(),
        "command": cmd["id"],
        "event": event,
        "generation": cmd["generation"],
        "delivery": dict(delivery),
        "effects": [row["id"] for row in effects],
    }


def step(mode: str, name: str) -> dict:
    authority = Authority(ROOT)
    pair = load(ROOT / case(name) / "comparison.json")
    ref = load(HERE / "collectors.json")[name]
    view = {"jobs": [{"id": ref["job"], "case": pair["entry"], "state": "collected", "result": {"where": "collected", "receiptSha256": ref["receiptSha256"]}}]}
    if mode == "crash":
        cmd = writer_reviews.register(authority, pair, view)
        event = event_for(authority, cmd)
        before = authority.ref(LINE)

        def stop(*args, **kwargs):
            model, = (authority.directory / "proof-receipts/models").glob("*.json")
            require(digest(model.read_bytes()) == model.stem and len(load(model)["declarations"]) == 4,
                    "Seed128 validated model not durable at the requested interruption")
            require(authority.receipt("review/" + cmd["id"]) is None and before == authority.ref(LINE)
                    and not authority.call("ls-tree", before, "--", str(case(name) / "review.json")),
                    "H4 review already visible at interruption")
            record = {
                **observation(authority, cmd),
                "collectorAttempt": ref["attempt"],
                "modelReceipt": model.stem,
                "head": before,
                "pid": os.getpid(),
            }
            (Path(os.environ["LEAN_REPLAY_DIR"]) / "interruption.json").write_text(json.dumps(record))
            os._exit(75)

        writer_outputs.publish = stop
        writer_effects.work(authority, "review", lambda e: writer_reviews.apply(sync.services(), authority, e),
                            event=event, lease_seconds=2)
        raise ValueError("the H4 writer did not reach the armed publication boundary")

    report = project_review.publish(ROOT, pair, view)
    head = authority.ref(LINE)
    with authority.ledger() as ledger:
        selected = ledger.selected("review/" + str(case(name)))
        cmd = ledger.command(selected["command"])
    data = authority.call("cat-file", "blob", head + ":" + str(case(name) / "review.json"))
    admitted = authority.receipt(cmd["answer"]["submission"])
    check_blob = authority.call("cat-file", "blob", head + ":" + str(case(name) / "runs" / ref["job"] / "Check.lean"))
    return {
        **observation(authority, cmd),
        "collectorAttempt": ref["attempt"],
        "revision": cmd["answer"]["revision"],
        "head": head,
        "writerAttempt": admitted["attempt"],
        "gitReadbackMatches": json.loads(data) == report,
        "modelReceipt": report["model"]["sha256"],
        "reviewSha256": digest(data),
        "checkModuleSha256": digest(check_blob),
        "metrics": report["metrics"],
    }


def check_h5_submission_refusal() -> dict:
    import lean
    import lean_kernel as kernel
    h5_plan = ROOT / case("h5-lz4-wrong-consumer") / "plan.json"
    bad = copy.deepcopy(kernel.load(h5_plan))
    bad["route"]["lean"]["algorithm"] = "xxh32"
    real_load = kernel.load
    err = None
    try:
        with patch.object(kernel, "load", side_effect=lambda p: bad if Path(p) == h5_plan else real_load(p)):
            lean.plan_at(h5_plan)
    except ValueError as exc:
        err = str(exc)
    require(err == "inapplicable: xxh32 requires its own registered model", f"unexpected submission refusal: {err!r}")
    found = [p.name for p in lean.catalog(ROOT).values() if kernel.load(p)["algorithm"] == "xxh32"]
    require(found == [], f"unexpected xxh32 recipe in catalog: {found}")
    return {"planAtError": err, "catalogMatchesForXxh32": found}


def verify(scope: Path) -> dict:
    refs = load(HERE / "collectors.json")
    cases = [case(H4_CASE), case(H3_CASE)]
    blobs = {}
    host_git = Path(os.environ.get("VERIFY_RUNNER_ROOT") or ROOT)
    attempts_root = Path(os.environ.get("ITL_ATTEMPTS_ROOT") or (host_git / "verification/.state/attempts"))
    source_commit = os.environ.get("VERIFY_SOURCE_COMMIT") or subprocess.check_output(
        ["git", "-C", str(host_git), "rev-parse", "--verify", "HEAD^{commit}"], text=True
    ).strip()
    os.environ.setdefault("VERIFY_RUNNER_ROOT", str(host_git))
    os.environ.setdefault("VERIFY_SOURCE_COMMIT", source_commit)

    def host_blob(rel: str, commit: str) -> bytes:
        return subprocess.check_output(["git", "-C", str(host_git), "show", f"{commit}:{rel}"])

    result_dirs = []
    for name in (H4_CASE, H3_CASE):
        ref = refs[name]
        commit = ref["collectorCommit"]
        job = ref["job"]
        res_dir = Path("verification/results") / job[:4] / job[4:6] / job[6:8] / job
        result_dirs.append(str(res_dir))
        raw = host_blob(str(res_dir / "result.json"), commit)
        receipt = json.loads(raw)
        require(digest(raw) == ref["receiptSha256"] and receipt["attempt"]["id"] == ref["attempt"], f"wrong collector for {name}")
        blobs[res_dir / "result.json"] = raw
        for item in receipt["outputs"]:
            rel = item["path"]
            data = host_blob(rel, commit)
            require(digest(data) == item["sha256"], f"output digest mismatch for {name}:{rel}")
            blobs[Path(rel)] = data

    unpublished = [p.relative_to(ROOT) for c in cases for p in (ROOT / c / "proofs").rglob("*.json")]
    work, env, published = fixture.install(
        scope, cases, input_blobs=blobs, unpublished=unpublished,
        extra_paths=[
            HERE.relative_to(ROOT),
            "lib/lean",
            "lib/benchmark/beyond-jbmc",
            "verification/beyond-jbmc/assurance",
            "verification/beyond-jbmc/physical/wire",
            "verification/batches",
            *result_dirs,
        ],
    )
    env.update(LEAN_REPLAY_DIR=str(scope), VERIFY_RUNNER_ROOT=str(work), VERIFY_REPO_STORE=str(work / ".jj/repo"))

    def command(args: list[str], *, where: Path = work) -> str:
        return fixture.command(where, env, args)

    def invoke(mode: str, name: str) -> list[str]:
        return [sys.executable, str(Path(__file__).relative_to(ROOT)), "--step", mode, name]

    def state() -> dict:
        attempts = {ref["job"]: sorted(load(p)["id"] for p in (attempts_root / ref["job"]).glob("*/attempt.json")) for ref in refs.values()}
        require(all(ref["attempt"] in attempts[ref["job"]] for ref in refs.values()), "host attempt census is incomplete")
        return {
            "trees": {p: command(["git", "rev-parse", LINE + ":" + p]) for p in ("verification/jobs", "verification/results")},
            "attempts": attempts,
        }

    out_file = HERE / "records/h3-h4-writer-overlap.json"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    progress = {
        "schema": "lean-h3-h4-overlap-progress/v1",
        "job": os.environ.get("VERIFY_JOB_ID") or "host-staging-writer-overlap-replay",
        "attempt": os.environ.get("VERIFY_ATTEMPT_ID") or "host-rehearsal-1",
        "source": source_commit,
        "executionMode": "runner-job" if os.environ.get("VERIFY_JOB_ID") else "host-isolated-canonical-staging-writer",
        "pairedCases": {"interruptedAndRecovered": H4_CASE, "overlappingPeer": H3_CASE},
        "observations": {},
    }

    def record(key_name: str, value: dict) -> dict:
        progress["observations"][key_name] = value
        out_file.write_text(json.dumps(progress, indent=2, ensure_ascii=False) + "\n")
        return value

    before = record("before", state())
    for c in cases:
        require(not command(["git", "ls-tree", "-r", LINE, "--", str(c / "proofs"), str(c / "review.json")]),
                f"staging already contains published proof receipts for {c}")

    # 1. Crash H4 writer right after durable Seed128 model receipt and before LINE updates.
    exit_code = subprocess.run(invoke("crash", H4_CASE), cwd=work, env=env, capture_output=True)
    require(exit_code.returncode == 75, "H4 writer fault boundary: " + exit_code.stderr.decode(errors="replace")[-850:])
    stop = record("h4Interrupted", load(scope / "interruption.json"))
    require(not stop["effects"] and stop["delivery"] == {"state": "leased", "tries": 1},
            "H4 interruption did not leave one leased delivery and zero ViewPublished effects")

    # 2. While H4 holds its lease, deliver H3 (FrameInduction) through the legitimate writer.
    peer = record("h3IndependentLanding", json.loads(command(invoke("deliver", H3_CASE))))
    require(peer["head"] != stop["head"] and peer["gitReadbackMatches"] and len(peer["effects"]) == 1
            and peer["delivery"] == {"state": "done", "tries": 1},
            "overlapping H3 landing did not advance LINE once with matching Git readback")

    # 3. Wait for H4's short lease to expire, then resume H4 delivery.
    time.sleep(2.1)
    settled = record("h4Resumed", json.loads(command(invoke("deliver", H4_CASE))))
    require(settled["gitReadbackMatches"] and len(settled["effects"]) == 1,
            "resumed H4 delivery differs from Git review or did not publish exactly one effect")

    # 4. Redeliver unchanged H4 again and prove zero duplicate launches/publications.
    again = record("h4Redelivered", json.loads(command(invoke("deliver", H4_CASE))))
    after = record("after", state())
    require(
        stop["command"] == settled["command"] == again["command"]
        and stop["event"] == settled["event"] == again["event"]
        and stop["modelReceipt"] == settled["modelReceipt"] == again["modelReceipt"]
        and again["gitReadbackMatches"]
        and settled["effects"] == again["effects"]
        and settled["writerAttempt"] == again["writerAttempt"]
        and settled["head"] == again["head"]
        and settled["reviewSha256"] == again["reviewSha256"]
        and settled["delivery"] == again["delivery"] == {"state": "done", "tries": 2}
        and before == after,
        "H4 redelivery changed evidence, job trees, or logical publication",
    )

    # 5. Confirm real timestamp overlap AND same-basename Check.lean isolation.
    require(stop["time"] < peer["time"] < settled["time"], "timestamps do not show real overlap")
    require(peer["checkModuleSha256"] != settled["checkModuleSha256"], "H3 and H4 Check.lean digests unexpectedly collided")
    same_basename = record("sameBasenameIsolation", {
        "basename": "Check.lean",
        "h3FrameInductionSha256": peer["checkModuleSha256"],
        "h4Seed128Sha256": settled["checkModuleSha256"],
        "distinct": peer["checkModuleSha256"] != settled["checkModuleSha256"],
    })

    # 6. Confirm H5 submission-time refusal (plan_at).
    h5_sub = record("h5SubmissionRefusal", check_h5_submission_refusal())

    # 7. Reopen both H3 and H4 from settled staging head in a fresh offline second checkout.
    reader_record = scope / "second-workspace.json"
    command([sys.executable, str(HERE.relative_to(ROOT) / "readback.py"), settled["head"], "--cases", H3_CASE, H4_CASE, "--no-replay-refusal", "--record", str(reader_record)])
    reader = record("stagingSecondWorkspace", load(reader_record))
    for name, observed in ((H4_CASE, settled), (H3_CASE, peer)):
        reopened = reader["cases"][name]
        require(reopened["reviewSha256"] == observed["reviewSha256"]
                and reopened["attempt"] == observed["collectorAttempt"]
                and reopened["model"]["sha256"] == observed["modelReceipt"]
                and reopened["checkModuleSha256"] == observed["checkModuleSha256"],
                f"second-workspace evidence mismatch for {name}")

    return {
        **progress,
        "schema": "lean-h3-h4-overlap/v1",
        "stagingBaseline": stop["head"],
        "upstreamAtStart": published,
        "newProofJobs": 0,
        "newProofExecutions": 0,
        "sameBasenameDistinct": same_basename["distinct"],
        "h5SubmissionRefused": bool(h5_sub["planAtError"]),
    }


if __name__ == "__main__":
    if sys.argv[1:2] == ["--step"]:
        print(json.dumps(step(*sys.argv[2:])))
    else:
        with tempfile.TemporaryDirectory(prefix="lean-h3-h4-overlap-") as tmp:
            result = verify(Path(tmp))
        out = HERE / "records/h3-h4-writer-overlap.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
        print("Interrupted H4 (Seed128), landed H3 (FrameInduction), resumed one logical H4 review, verified Check.lean isolation and second-workspace readback.")
