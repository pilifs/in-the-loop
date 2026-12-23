"""Exercise the delegated verification keeper against a disposable canonical writer.

Run with python3 -B llm-dlc/tools/rehearse_keeper.py. Only the pipeline and
runner are stand-ins. Other maintenance consumers and display refresh are
disabled so the exercise cannot deliver a notification or transfer an archive.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

PIPELINE = r'''
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

root = Path.cwd()
spool = root / "verification/.state"
key = hashlib.sha256(b"fixture operation").hexdigest()
job = "20261215-000000-resolve-fixture"
spec = "verification/jobs/" + job + ".json"
operation = "verification/readiness/" + key + ".json"
receipt = "verification/results/" + job + "/result.json"
owner = {"proof-producer": ["prep"]}
line = "refs/itl/writer/v1/line"

def record(action):
    with (spool / "calls").open("a") as f:
        print(action, file=f)

def write(path, data):
    file = Path(path)
    file.parent.mkdir(exist_ok=True, parents=True)
    file.write_text(json.dumps(data, sort_keys=True) + "\n")
    return {path: hashlib.sha256(file.read_bytes()).hexdigest()}

def admitted(path):
    return subprocess.check_output(["git", "cat-file", "blob", line + ":" + path]) == Path(path).read_bytes()

command, *options = sys.argv[1:]
if command == "view":
    jobs = [{"id": "consumer", "state": "waiting", "labels": owner}, {"id": "another", "state": "running"}]
    wants = []
    if not Path(spec).exists():
        wants.append({"key": key, "wantedBy": ["consumer"], "unanswered": True})
    elif (spool / "released").exists():
        jobs.append({"id": job, "state": "collected", "labels": owner, "result": {"status": "passed"}})
    elif (spool / "finished").exists():
        jobs.append({"id": job, "state": "finished", "labels": owner, "purpose": "resolve",
                     "result": {"status": "passed", "attempt": {"id": "attempt-1"}}})
    elif admitted(spec):
        jobs.append({"id": job, "state": "queued", "labels": owner})
    print(json.dumps({"schema": "itl-job-lifecycle/v1", "idle": False, "jobs": jobs, "runner": {"atWork": False},
                      "readiness": wants}))
elif command == "resolve":
    assert options[-1] == key and "--keeper" in options and "--again" not in options
    assert options[options.index("--by") + 1] == "the maintenance service"
    record("resolve")
    files = write(operation, {"operation": "prepared fixture"})
    files.update(write(spec, {"id": job, "labels": owner, "purpose": "resolve", "requested": key}))
    print(json.dumps({"written": [{"key": key, "wantedBy": ["consumer"], "job": job, "path": spec,
                                  "operation": operation, "inventory": files}], "skipped": []}))
elif command == "run":
    assert options == [job] and admitted(spec) and admitted(operation)
    record("run")
    (spool / "finish.tmp").write_text(str(time.monotonic()))
    (spool / "finish.tmp").replace(spool / "finished")
elif command == "collect" and "--keep-staged" in options:
    assert options[-1] == job and (spool / "finished").is_file()
    record("collect")
    files = write(receipt, {"id": job, "status": "passed", "attempt": {"id": "attempt-1"},
                            "job": {"spec": json.loads(Path(spec).read_bytes())}})
    print(json.dumps({"collected": [{"id": job, "status": "passed"}], "stagedKept": [job], "inventory": files,
                      "commit": {"summary": "Collect the fixture resolution", "body": "Independent readback follows."}}))
elif command == "collect" and "--release-staged" in options:
    assert options[-1] == job and admitted(receipt)
    record("release")
    (spool / "released").touch()
    print(json.dumps({"released": [{"id": job, "released": True}]}))
else:
    raise ValueError(command)
'''


def check(value, message):
    if not value:
        raise ValueError(message)


def exercise():
    from factory.landing.commit_writer import Authority, LINE, PREFIX
    from factory.briefs import keeper_receipts
    from factory.briefs import queue_keeping
    from factory.briefs import run_record
    from factory.landing import writer_effects
    from factory.landing import writer_maintenance as control
    from factory.services import writer_service as service
    from factory.briefs import writer_upcoming

    root = Path.cwd()
    check(not list(root.iterdir()) and root.parent == Path.home().parent, "need an empty disposable checkout")
    source = Path(__file__).resolve().parents[2]
    subprocess.run(["jj", "git", "init", "--colocate"], check=True, capture_output=True)
    for name in service.FOLDERS:
        base = source / name
        for path in (base.rglob("*") if base.is_dir() else [base]):
            relative = path.relative_to(source)
            if service.source(str(relative)) and path.is_file():
                (root / relative).parent.mkdir(exist_ok=True, parents=True)
                shutil.copy(path, root / relative)
    (root / "jobs/pipeline.py").write_text(PIPELINE)
    (root / ".gitignore").write_text("llm-dlc/loop-summaries/\nverification/.state/\n__pycache__/\n")
    subprocess.run(["jj", "commit", "-m", "Install isolated verification handlers"], check=True, capture_output=True)
    authority = Authority(root)
    check(authority.directory.parent == root / ".git", "disposable writer did not own the Git directory")
    base = authority.call("rev-parse", "HEAD").decode().strip()
    authority.initialize(base, "fixture")
    with authority.ledger() as ledger:
        authority.reconcile(ledger)
    prep = run_record.Run(root, "prep")
    prep.update(verification="on", memberGeneration=2, setup=True, legs=[{}], loop={"ended": True})
    spool = root / "verification/.state"
    spool.mkdir(parents=True)
    worker = service.Service(authority, 15)
    started = time.monotonic()
    timing = {"views": 0}
    pipeline = queue_keeping.pipeline
    admit = keeper_receipts.Operation.admit

    def measure_pipeline(directory, command, *args):
        initial = time.monotonic()
        result = pipeline(directory, command, *args)
        if command == "collect":
            kind = "release" if "--release-staged" in args else "collection"
            timing[kind] = time.monotonic() - initial
            if kind == "collection":
                timing["visibleToCollect"] = initial - float((spool / "finished").read_text()) - timing["finishToVisible"]
        return result

    def measure_view(directory):
        initial = time.monotonic()
        result = original_view(directory)
        timing["views"] += 1
        if result and any(row["state"] == "finished" for row in result["jobs"]):
            timing.setdefault("finishToVisible", time.monotonic() - float((spool / "finished").read_text()))
        timing["viewSeconds"] = timing.get("viewSeconds", 0) + time.monotonic() - initial
        return result

    def measure_admission(operation, *args):
        initial = time.monotonic()
        result = admit(operation, *args)
        timing[operation.action + "AdmissionAndReadback"] = time.monotonic() - initial
        return result

    original_view = queue_keeping.queue
    def step():
        with (patch.object(writer_effects, "maintenance", return_value=[]), patch.object(writer_upcoming, "refresh"),
              patch.object(queue_keeping, "pipeline", measure_pipeline), patch.object(queue_keeping, "queue", measure_view),
              patch.object(keeper_receipts.Operation, "admit", measure_admission)):
            result = worker.run(None, [], once=True, log=lambda msg: check(False, msg))
        health = result["health"]["keeper"]
        check(health["state"] in ("shadow", "checked", "watcher"), f"service failed {health}")
        return health

    shadow = control.configure(authority, "shadow", [])
    check(step()["proposed"] == 1 and not (spool / "calls").exists(), "shadow changed a job")
    grant = control.configure(authority, "execute", ["collect", "resolve", "runner"])
    check(grant["generation"] > shadow["generation"], "verification grant generation did not advance")
    first = step()
    deadline = time.monotonic() + 3
    while not (spool / "finished").exists():
        check(time.monotonic() < deadline, "runner did not complete")
        time.sleep(.02)
    second = step()
    check((spool / "released").exists(), "resolution did not reach release")
    tip = authority.ref(LINE)
    step()
    check(authority.ref(LINE) == tip and not queue_keeping.keeper_pending(root), "duplicate or uncertain operation")
    revoke = control.configure(authority, "watcher", [])
    check(revoke["generation"] > grant["generation"] and step()["state"] == "watcher", "rollback failed")
    check(control.tend(authority, grant, lambda: True)["state"] == "stale-owner", "grant was reusable")
    check(len(queue_keeping.collect(prep)["collected"]) == 1 and queue_keeping.collect(prep) is None,
          "owner mailbox did not deliver exactly once")
    calls = (spool / "calls").read_text().splitlines()
    check(calls == ["resolve", "run", "collect", "release"], "unexpected or duplicate effect")
    commits = authority.call("rev-list", "--reverse", base + ".." + tip).decode().splitlines()
    check(len(commits) == 2, "expected one resolution and one collection")
    refs = authority.call("for-each-ref", "--format=%(objectname)", PREFIX + "accepted/").decode().splitlines()
    check(len(refs) == 2, "unexpected canonical receipt count")
    receipts = {doc["after"]: doc for doc in (authority.read(oid)[0] for oid in refs)}
    for sha, operation in zip(commits, ["resolve", "collect"]):
        receipt = receipts[sha]
        name = receipt["submission"]
        check(name.startswith("keeper/" + operation + "/") and receipt["state"] == "accepted", "wrong operation")
        check(receipt["evidence"]["integrity"]["status"] == "passed", "missing integrity check")
        check(receipt["producer"] is None, "invented model provenance")
        check(authority.receipt(name)["after"] == sha, "admission readback mismatch")
        keeper_receipts.verify_tree(authority, sha, receipt["paths"], name.split("/")[-1])
    with authority.ledger() as ledger:
        authority.reconcile(ledger)
        check(not ledger.db.execute("PRAGMA foreign_key_check").fetchall(), "writer reference mismatch")
        check(ledger.db.execute("SELECT count(*) FROM events WHERE kind='CommitLanded'").fetchone()[0] == 2,
              "commits did not reconcile exactly once")
        check(authority.reconcile(ledger)["indexed"] == 0, "repeated reconciliation added events")
    check(0 <= timing["visibleToCollect"] <= worker.interval, "missed the first healthy interval")
    return {"timing": timing, "effects": calls, "accepted": len(receipts), "integrityPassed": 2, "ownerNotifications": 1,
            "generations": [g["generation"] for g in (shadow, grant, revoke)],
            "elapsedSeconds": round(time.monotonic() - started, 3), "passes": [first, second]}


def rehearse():
    with tempfile.TemporaryDirectory(prefix="keeper-writer-", dir=os.environ.get("TMPDIR") or
                                     Path.home() / ".cache/in-the-loop/writer-tmp") as folder:
        base = Path(folder).resolve()
        for name in ("home", "root", "tmp"):
            (base / name).mkdir()
        env = {"HOME": str(base / "home"), "TMPDIR": str(base / "tmp"), "PATH": os.environ["PATH"],
               "JJ_USER": "Fixture", "JJ_EMAIL": "fixture@example.invalid", "PYTHONDONTWRITEBYTECODE": "1",
               "GIT_CONFIG_NOSYSTEM": "1", "ITL_ORIGINALS_HOME": str(base / "archive"), "ITL_ORIGINALS_OFF": "1"}
        subprocess.run([sys.executable, "-B", str(Path(__file__).resolve().parents[2] / "llm-dlc/tools/rehearse_keeper.py"), "--fixture"], cwd=base / "root",
                       env=env, check=True, timeout=50)


def main() -> None:
    if sys.argv[1:] == ["--fixture"]:
        print(json.dumps(exercise(), sort_keys=True))
    elif not sys.argv[1:]:
        rehearse()
    else:
        raise SystemExit(__doc__)
