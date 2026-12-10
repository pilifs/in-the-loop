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
            require(authority.receipt("review/" + cmd["id"]) is None and before == authority.ref(LINE),
                    "application already visible at interruption")
            record = {"time":now(),"command":cmd["id"],"event":event,"collectorAttempt":ref["attempt"],
                      "modelReceipt":model.stem,"head":before,"pid":os.getpid(),"reviewEffect":0}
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
        event = event_for(authority, cmd)
        delivery = dict(ledger.db.execute("SELECT state,tries FROM deliveries WHERE event=? AND consumer='review'",(event,)).fetchone())
        count = ledger.db.execute("SELECT COUNT(*) FROM events WHERE kind='ViewPublished' AND json_extract(payload,'$.aggregate')=?", (cmd["aggregate"],)).fetchone()[0]
    data = authority.call("cat-file","blob",head + ":" + str(case(name)/"review.json"))
    require(json.loads(data) == report and count == 1, f"event {event}, command {cmd['id']}: Git readback equal={json.loads(data) == report}, ViewPublished count={count}")
    return {"time":now(),"command":cmd["id"],"event":event,"collectorAttempt":ref["attempt"],
            "revision":cmd["answer"]["revision"],"head":head,"delivery":delivery,"reviewEffects":count,
            "modelReceipt":report["model"]["sha256"],"reviewSha256":digest(data),"metrics":report["metrics"]}


def verify(scope):
    refs = load(HERE / "collectors.json")
    cases = [case(CODEC),case(FLOOR)]
    blobs = {}
    # Reopen the watcher’s unmodified collector bytes on its original head.
    for name in (CODEC,FLOOR):
        ref = refs[name]
        reader = JobOutput(Path(os.environ["VERIFY_RUNNER_ROOT"]),ref["job"])
        require(digest(reader.raw) == ref["receiptSha256"] and reader.receipt["attempt"]["id"] == ref["attempt"], "wrong collector")
        blobs[reader.directory/"result.json"] = reader.raw
        for path in reader.outputs:
            blobs[Path(path)] = reader.output(path)
    work, env, published = fixture.install(scope,cases,input_blobs=blobs,extra_paths=[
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
    progress = {"schema":"lean-review-recovery-progress/v1","job":os.environ["VERIFY_JOB_ID"],
                "attempt":os.environ["VERIFY_ATTEMPT_ID"],"observations":{}}
    def record(name, value):
        progress["observations"][name] = value
        (HERE / "writer-replay.json").write_text(json.dumps(progress,indent=2) + "\n")
        return value
    before = record("before", state())
    exit_code = subprocess.run(invoke("crash",CODEC),cwd=work,env=env,capture_output=True)
    require(exit_code.returncode == 75, "writer fault boundary: " + exit_code.stderr.decode(errors="replace")[-850:])
    stop = record("interrupted",load(scope/"interruption.json"))
    peer = record("independentLanding",json.loads(command(invoke("deliver",FLOOR))))
    require(peer["head"] != stop["head"], "independent ready landing did not advance")
    # The actual interrupted consumer left a short lease. The existing ledger reclaims it on expiry.
    time.sleep(2.1)
    settled = record("resumed",json.loads(command(invoke("deliver",CODEC))))
    again = record("redelivered",json.loads(command(invoke("deliver",CODEC))))
    require(stop["command"] == settled["command"] == again["command"] and stop["event"] == settled["event"] == again["event"]
            and stop["modelReceipt"] == settled["modelReceipt"] == again["modelReceipt"]
            and settled["head"] == again["head"] and settled["reviewSha256"] == again["reviewSha256"]
            and settled["delivery"] == again["delivery"] == {"state":"done","tries":2}
            and before == state(), "redelivery changed evidence, job trees or logical publication")
    reader = scope/"reader"
    command(["git","clone","--local","--no-checkout",str(work),str(reader)])
    command(["git","sparse-checkout","set","--cone","jobs","llm-dlc/tools","examples/tools","lib/tools","lib/python",
             "lib/lean","verification/schema",*[str(c) for c in cases]],where=reader)
    command(["git","checkout","--detach",settled["head"]],where=reader)
    answers = {}
    for name in (CODEC,FLOOR):
        args = ["python3","jobs/lean.py","show",str(case(name))]
        short = command(args,where=reader)
        report = json.loads(command(args+["--json"],where=reader))
        raw = (reader / case(name) / "review.json").read_bytes()
        require(digest(raw) == (settled if name == CODEC else peer)["reviewSha256"] and
                json.loads(raw) == report, "second-workspace review changed")
        answers[name] = {"command":args,"summary":short,"reviewSha256":digest(raw),
                         "review":str(case(name)/"review.md"),"modelReceipt":report["model"]["sha256"]}
    return {"schema":"lean-review-recovery/v1","job":os.environ["VERIFY_JOB_ID"],"attempt":os.environ["VERIFY_ATTEMPT_ID"],
            "code":os.environ["VERIFY_SOURCE_COMMIT"],"stagingBaseline":stop["head"],"upstreamAtStart":published,
            "interrupted":stop,"independentLanding":peer,"resumed":settled,"redelivered":again,
            "jobAndResultTreesBeforeAndAfter":before,"newProofJobs":0,"newProofExecutions":0,"secondWorkspace":answers}


if __name__ == "__main__":
    if sys.argv[1:2] == ["--step"]:
        print(json.dumps(step(*sys.argv[2:])))
    else:
        with tempfile.TemporaryDirectory(prefix="lean-publication-") as tmp:
            result = verify(Path(tmp))
        (HERE / "writer-replay.json").write_text(json.dumps(result,indent=2) + "\n")
        print("Interrupted Codec, landed ThreeTen, resumed one logical Codec review, reopened both.")
