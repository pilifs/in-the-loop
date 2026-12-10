"""Crash a staging project writer after the real model is durable, then reopen the selected Git review."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import case_helpers
from commit_writer import Authority, LINE, key
from project_evidence import JobOutput, load, digest
import project_review
import sync
import writer_effects
import writer_outputs
import writer_reviews

fixture = case_helpers.load(HERE.parent / "pr-first-attempt-evidence/writer_replay.py")
CODEC = "lean-codec-first-use"
FLOOR = "lean-threeten-first-use"


def now():
    return datetime.now(timezone.utc).isoformat()


def case(name):
    folder, = (ROOT / "verification/projects").glob("*/*/releases/*/assessments/" + name)
    return folder.relative_to(ROOT)


def require(check, why):
    if not check:
        raise ValueError(why)


def event_for(authority, cmd):
    return key([authority.baseline()["repository"], "PrepareReview", cmd["id"]])


def observation(authority, cmd):
    event = event_for(authority, cmd)
    with authority.ledger() as ledger:
        delivery = ledger.db.execute(
            "SELECT state, tries FROM deliveries WHERE event=? AND consumer='review'", (event,)
        ).fetchone()
        effects = ledger.db.execute(
            "SELECT id FROM events WHERE kind='ViewPublished' AND json_extract(payload,'$.aggregate')=? ORDER BY seq",
            (cmd["aggregate"],),
        ).fetchall()
    return {"time": now(), "command": cmd["id"], "event": event, "generation": cmd["generation"],
            "delivery": dict(delivery), "effects": [row["id"] for row in effects]}


def step(mode, name):
    authority = Authority(ROOT)
    pair = load(ROOT / case(name) / "comparison.json")
    ref = load(HERE / "collectors.json")[name]
    view = {"jobs":[{"id":ref["job"],"case":pair["entry"],"state":"collected","result":{"where":"collected","receiptSha256":ref["receiptSha256"]}}]}
    if mode == "crash":
        cmd = writer_reviews.register(authority, pair, view)
        event = event_for(authority, cmd)
        before = authority.ref(LINE)
        def stop(*args, **kwargs):
            model, = (authority.directory / "proof-receipts/models").glob("*.json")
            require(digest(model.read_bytes()) == model.stem and len(load(model)["declarations"]) == 17,
                    "model not durable at the requested interruption")
            require(authority.receipt("review/" + cmd["id"]) is None and before == authority.ref(LINE)
                    and not authority.call("ls-tree", before, "--", str(case(name) / "review.json")),
                    "application already visible at interruption")
            record = {**observation(authority, cmd), "collectorAttempt": ref["attempt"],
                      "modelReceipt": model.stem, "head": before, "pid": os.getpid()}
            (Path(os.environ["LEAN_REPLAY_DIR"])/"interruption.json").write_text(json.dumps(record))
            os._exit(75)
        writer_outputs.publish = stop
        writer_effects.work(authority, "review", lambda e: writer_reviews.apply(sync.services(),authority,e),
                            event=event, lease_seconds=2)
        raise ValueError("the writer did not reach the armed publication boundary")
    report = project_review.publish(ROOT, pair, view)
    head = authority.ref(LINE)
    with authority.ledger() as ledger:
        selected = ledger.selected("review/" + str(case(name)))
        cmd = ledger.command(selected["command"])
    data = authority.call("cat-file","blob",head + ":" + str(case(name)/"review.json"))
    admitted = authority.receipt(cmd["answer"]["submission"])
    return {**observation(authority, cmd), "collectorAttempt": ref["attempt"],
            "revision": cmd["answer"]["revision"], "head": head, "writerAttempt": admitted["attempt"],
            "gitReadbackMatches": json.loads(data) == report,
            "modelReceipt":report["model"]["sha256"],"reviewSha256":digest(data),"metrics":report["metrics"]}


def verify(scope):
    refs = load(HERE / "collectors.json")
    cases = [case(CODEC),case(FLOOR)]
    first = load(HERE / "publication-first.json")
    blobs = {}
    # Reopen the watcher’s unmodified collector bytes on its original head.
    for name in (CODEC,FLOOR):
        ref = refs[name]
        reader = JobOutput(Path(os.environ["VERIFY_RUNNER_ROOT"]),ref["job"])
        require(digest(reader.raw) == ref["receiptSha256"] and reader.receipt["attempt"]["id"] == ref["attempt"], "wrong collector")
        blobs[reader.directory/"result.json"] = reader.raw
        for path in reader.outputs:
            blobs[Path(path)] = reader.output(path)
    # The worker outputs are the writer's inputs. The model and application receipts are its outputs.
    unpublished = [p.relative_to(ROOT) for c in cases for p in (ROOT / c / "proofs").rglob("*.json")]
    work, env, published = fixture.install(scope,cases,input_blobs=blobs,unpublished=unpublished,extra_paths=[
        HERE.relative_to(ROOT),"lib/lean", "lib/benchmark/organic-composition/threeten",
        "lib/benchmark/beyond-jbmc/extended","verification/batches"])
    env.update(LEAN_REPLAY_DIR=str(scope),VERIFY_RUNNER_ROOT=str(work),VERIFY_REPO_STORE=str(work/".jj/repo"))
    def command(args, *, where=work):
        return fixture.command(where,env,args)
    def invoke(mode,name):
        return [sys.executable,str(Path(__file__).relative_to(ROOT)),"--step",mode,name]
    def state():
        host = Path(os.environ["VERIFY_RUNNER_ROOT"]) / "verification/.state/attempts"
        attempts = {ref["job"]:sorted(load(p)["id"] for p in (host/ref["job"]).glob("*/attempt.json")) for ref in refs.values()}
        require(all(ref["attempt"] in attempts[ref["job"]] for ref in refs.values()), "host attempt census is incomplete")
        return {"trees":{p:command(["git","rev-parse",LINE+":"+p]) for p in ("verification/jobs","verification/results")},
                "attempts":attempts}
    progress = {"schema":"lean-review-recovery-progress/v2","job":os.environ["VERIFY_JOB_ID"],
                "attempt":os.environ["VERIFY_ATTEMPT_ID"], "previousAttempt": first["attempt"],
                "source": os.environ["VERIFY_SOURCE_COMMIT"], "observations":{}}
    def record(name, value):
        progress["observations"][name] = value
        (HERE / "writer-replay.json").write_text(json.dumps(progress,indent=2) + "\n")
        return value
    before = record("before", state())
    for c in cases:
        require(not command(["git", "ls-tree", "-r", LINE, "--", str(c / "proofs"), str(c / "review.json")]),
                f"staging already contains published proof receipts for {c}")
    exit_code = subprocess.run(invoke("crash",CODEC),cwd=work,env=env,capture_output=True)
    require(exit_code.returncode == 75, "writer fault boundary: " + exit_code.stderr.decode(errors="replace")[-850:])
    stop = record("interrupted",load(scope/"interruption.json"))
    require(not stop["effects"] and stop["delivery"] == {"state":"leased","tries":1},
            "the interruption did not leave one pending delivery and zero review effects")
    peer = record("independentLanding",json.loads(command(invoke("deliver",FLOOR))))
    require(peer["head"] != stop["head"] and peer["gitReadbackMatches"] and len(peer["effects"]) == 1
            and peer["delivery"] == {"state":"done","tries":1}, "independent ready landing did not advance once")
    # The actual interrupted consumer left a short lease. The existing ledger reclaims it on expiry.
    time.sleep(2.1)
    settled = record("resumed",json.loads(command(invoke("deliver",CODEC))))
    require(settled["gitReadbackMatches"] and len(settled["effects"]) == 1,
            "resumed delivery differs from its Git review or did not publish exactly one effect")
    again = record("redelivered",json.loads(command(invoke("deliver",CODEC))))
    after = record("after", state())
    require(stop["command"] == settled["command"] == again["command"] and stop["event"] == settled["event"] == again["event"]
            and stop["modelReceipt"] == settled["modelReceipt"] == again["modelReceipt"]
            and again["gitReadbackMatches"] and settled["effects"] == again["effects"]
            and settled["writerAttempt"] == again["writerAttempt"]
            and settled["head"] == again["head"] and settled["reviewSha256"] == again["reviewSha256"]
            and settled["delivery"] == again["delivery"] == {"state":"done","tries":2}
            and before == after, "redelivery changed evidence, job trees or logical publication")
    reader_record = scope / "second-workspace.json"
    command([sys.executable, str(HERE.relative_to(ROOT) / "readback.py"), settled["head"], "--record", str(reader_record)])
    reader = record("secondWorkspace", load(reader_record))
    for name, observed in ((CODEC, settled), (FLOOR, peer)):
        reopened = reader["cases"][name]
        require(reopened["reviewSha256"] == observed["reviewSha256"] and reopened["attempt"] == observed["collectorAttempt"]
                and reopened["model"]["sha256"] == observed["modelReceipt"], "second-workspace evidence changed")
    return {**progress, "schema":"lean-review-recovery/v2", "stagingBaseline":stop["head"],"upstreamAtStart":published,
            "newProofJobs":0,"newProofExecutions":0}


if __name__ == "__main__":
    if sys.argv[1:2] == ["--step"]:
        print(json.dumps(step(*sys.argv[2:])))
    else:
        with tempfile.TemporaryDirectory(prefix="lean-publication-") as tmp:
            result = verify(Path(tmp))
        (HERE / "writer-replay.json").write_text(json.dumps(result,indent=2) + "\n")
        print("Interrupted Codec, landed ThreeTen, resumed one logical Codec review, reopened both.")
