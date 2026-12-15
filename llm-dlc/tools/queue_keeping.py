"""The verification queue, as the watcher of a run keeps it.

Agents queue proofs and model checks as jobs and go on (verification/README.md). While a run is under way its
watcher keeps the queue itself, at each look of `wait` (single_run.py wait, collect and jobs):

  - `collect` collects the results that are back (jobs/pipeline.py collect) and commits them with the paths
    a commit of results holds and nothing else, so that the watcher is the one session that commits in the default
    working copy;
  - `start_runner` starts the runner (pipeline.py run, no model) when jobs this machine can run wait and none is at
    work, and announces a job that came while one was;
  - `admit` admits a resolution job for each readiness request nothing answers, by a commit; a request only the
    user can answer (a source to allow) is relayed once, and holds nothing else back;
  - `tend` does all three, and returns only what the watcher has to hear of: results that came back, with the
    ones to triage, a request it admitted or relayed, or a runner it started.

Until 2026-11-27 this was part of the controllers of two retired workflows, and a verification loop (a Sonnet
session for each run of the queue) could keep the queue in the watcher's place (llm-dlc/retired.md).

Nothing in this file is a command. Standard library only.
"""
from __future__ import annotations

import queue_dispatch
import queue_state

import json
import subprocess
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2] / "jobs"))
import batch as job_batch

import conductor
from queue_lock import writer
from run_common import CAN_START, OUTSTANDING, Problem, Run, alive, detached, head_change, in_state, nudge, pipeline_path
import run_common


COLLECTION_WINDOW = 30 * 60
QUEUE_LOOK = 30  # seconds between two looks of `wait` at the verification queue
WATCH_RUNNER_STATE = "verification/.state/watch-runner.json"
WATCH_RUNNER_LOG = "verification/.state/runner.log"


def _verification_layout():
    """verification/layout.py: where a job and its result are kept, by id (flat, or under the day it was submitted)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("verification_layout", Path(__file__).resolve().parents[2] / "verification" / "layout.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


layout = _verification_layout()


def pipeline(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(pipeline_path(root)), *args], cwd=root,
                          capture_output=True, text=True, stdin=subprocess.DEVNULL)


def queue(root: Path) -> dict | None:
    """The pipeline's view of every job, or None when the queue could not be read (run_common.view)."""
    return run_common.view(root)


def left(view: dict | None) -> int | None:
    """How many jobs the queue still has work on here: None when it could not be read, which is not zero."""
    return None if view is None else len(in_state(view, *OUTSTANDING))


def setup_batch(run: Run, status: dict | None) -> dict | None:
    """Use the batch the setup agent waited on in this leg, following resubmissions across checkouts."""
    data = run.read()
    if not status or not data.get("setup"):
        return None
    folder = Path(data.get("folder") or run.root)
    path = folder / "verification/.state/setup-waits" / f"single-{run.name}.json"
    try:
        marker = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return None
    if not isinstance(marker, dict) or marker.get("leg") != len(data.get("legs") or []) or not isinstance(marker.get("rows"), dict) or not marker["rows"] or not marker.get("batch"):
        return None
    document = {"batch": marker["batch"], "title": marker["batch"], "rows": {
        row: {"current": job, "history": []} for row, job in marker["rows"].items()}}
    jobs = {j["id"]: j for j in status["jobs"]}
    view = job_batch.view(document, jobs, "admission is drained" if status.get("drain") else None)
    rows = view["rows"]
    return {"held": view["allHeld"], "batch": marker["batch"], "leg": marker["leg"],
            "left": sum(row["state"] not in job_batch.SETTLED for row in rows),
            "jobs": [{"job": row["job"], "state": row["state"], "status": row["status"], "why": row.get("held") or row["why"]} for row in rows]}


def setup_wait(run: Run, status: dict | None) -> tuple[dict | None, str | None]:
    """The batch a stopped setup agent waits on in this leg, and who moves it on: `jobs` while a job of it can still
    settle by itself, `watcher` while every one left waits on someone (held, drained, waiting for an answer the user
    owes, or a job the queue cannot find at all, which nothing will settle), None when nothing is left. A gate that
    waited on `left` alone would wait for ever on a row of the last kinds, and the setup agent would never be
    continued to record that case as withheld (its stuck-case budget)."""
    batch = setup_batch(run, status)
    if not batch or not batch.get("left"):
        return batch, None
    unanswered = {job for request in (status or {}).get("readiness") or [] if request.get("unanswered") for job in request.get("wantedBy") or []}
    drained = bool((status or {}).get("drain"))
    moving = [j for j in batch["jobs"] if j["state"] not in job_batch.SETTLED and j["state"] not in ("held", "missing")
              and j["job"] not in unanswered and not (drained and j["state"] in ("queued", "deferred", "waiting"))]
    return batch, ("jobs" if moving else "watcher")

def release_staged(root, jobs):
    result = pipeline(root, "collect", "--json", "--release-staged", *jobs)
    if result.returncode:
        raise Problem("staged result release needs attention: " + (result.stderr or result.stdout).strip()[-600:])


def _local_finish(row):
    return row["state"] == "finished" and (row.get("result") or {}).get("where") != job_batch.STAGED_ELSEWHERE


def batch_settling(status, *, now=None):
    """A rolling deadline from the first successful finish, including across restarts."""
    from datetime import datetime, timezone

    now = now or datetime.now(timezone.utc)
    finished = [row for row in status["jobs"] if _local_finish(row)]
    if not finished or status.get("drain") or status.get("collectedNotCommitted") or status.get("stagedForRelease"):
        return False
    needed = {
        need.get("by") or need.get("job")
        for job in status["jobs"]
        if not job.get("supersededBy") and job.get("state") in ("waiting", "queued", "deferred", "held")
        for need in job.get("needs") or [] if need.get("job")
    }
    requested = status.get("collectionRequestedAt") or 0
    for row in finished:
        result = row.get("result") or {}
        if (row["id"] in needed or row.get("workload") == "resolution" or row.get("purpose") == "resolve"
                or result.get("status") != "passed" or result.get("attention") or result.get("pipelineError")):
            return False
        try:
            at = datetime.fromisoformat(result.get("finishedAt"))
            if not 0 <= (now - at).total_seconds() < COLLECTION_WINDOW:
                return False
            if at.timestamp() <= requested <= now.timestamp():
                return False
        except (TypeError, ValueError, OverflowError):
            return False
    return True


def closing_phase(root, jobs):
    """A stopped phase can land or resume as soon as its last staged jobs are collected."""
    import run_record

    finished, active = set(), set()
    for row in jobs:
        if row.get("supersededBy") or row["state"] not in OUTSTANDING:
            continue
        owner = (row.get("labels") or {}).get("proof-producer")
        if isinstance(owner, list) and len(owner) == 1 and isinstance(owner[0], str):
            # A finished result elsewhere neither belongs to this collector
            # nor prevents it from flushing its own part of the stopped run.
            if _local_finish(row):
                finished.add(owner[0])
            elif row["state"] != "finished":
                active.add(owner[0])
    for name in finished - active:
        if run_record.NAME.fullmatch(name):
            loop = run_record.Run(root, name).read().get("loop") or {}
            if loop.get("ended"):
                return True
    return False


def collection_due(root, status, *, automatic=True):
    if not status:
        return False
    staging = root / "verification/.state/assembly-staging"
    if (status.get("collectedNotCommitted") or status.get("stagedForRelease")
            or (staging.is_dir() and next(staging.glob("*/*/result.json"), None) is not None)):
        return True
    return any(_local_finish(row) for row in status["jobs"]) and (
        not automatic or not batch_settling(status) or closing_phase(root, status["jobs"]))


def commit_collection(root, attribution):
    """Both keepers hold the writer lock through collection, admission and verified release."""
    r = pipeline(root, "collect", "--json", "--keep-staged")
    try:
        said = json.loads(r.stdout) if r.returncode == 0 else None
    except ValueError:
        said = None
    if not isinstance(said, dict):
        raise Problem(f"pipeline.py collect failed: {(r.stderr or r.stdout).strip()[-600:]}")
    ids = [row["id"] for row in said["collected"]] + [row["id"] for row in said.get("uncommitted") or []]
    failure = None
    if ids:
        title, body = (run_common.portable(said["commit"][part], root) for part in ("summary", "body"))
        paths = pipeline(root, "commit-paths")
        if paths.returncode or not paths.stdout.split():
            raise Problem("pipeline.py commit-paths failed to identify the collection scope")
        c = subprocess.run([sys.executable, str(root / "llm-dlc" / "tools" / "sync.py"), "commit", "--only",
                            *paths.stdout.split(), "-m", title, "-m", f"{body} {attribution}"],
                           cwd=root, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if c.returncode:
            failure = (c.stderr or c.stdout).strip()[-600:] or f"collection commit exited {c.returncode}"
    if not failure and (kept := said.get("stagedKept")):
        release_staged(root, kept)
    return said, ids, failure


def collect(run: Run, *, automatic=False) -> dict | None:
    """An explicit collect flushes the batch. A watcher also receives earlier attempts from its inbox."""
    root = run.root
    with writer(root):
        if not collection_due(root, queue(root), automatic=automatic):
            return project_deliveries(run)
        said, ids, failure = commit_collection(
            root, f"Collected by the watcher of the {run.name} run, which keeps the queue while the run is under way.")
        if not ids:
            if said.get("integrityFailures"):
                return {"collected": [], "attention": said["integrityFailures"]}
            return None
        hooks = [h for h in said.get("hooks") or [] if h.get("exitCode")]
    results, attention = [], list(said.get("integrityFailures") or [])
    for job in ids:
        try:
            result = json.loads(((layout.find_result(root, job) or root / layout.result_rel(job)) / "result.json").read_text())
        except (OSError, ValueError):
            result = {}
        owners = result.get("job", {}).get("spec", {}).get("labels", {}).get("proof-producer") or []
        if owners and run.name not in owners:
            continue
        row = {"id": job, "status": result.get("status", "?"), "summary": result.get("summary")}
        flags = list(result.get("attention") or []) + [f"output not applied: {f}" for f in
                                                       (result.get("collected") or {}).get("conflicts") or []]
        if row["status"] != "passed" or flags:
            attention.append({**row, "attention": flags})
        results.append(row)
    for hook in hooks:  # the results are in; what regenerates from them did not run through, and that needs someone
        attention.append({"id": None, "status": "hook failed", "summary": f"after collect: {hook['command']}: exit {hook['exitCode']}",
                          "attention": [hook.get("output") or ""]})
    out = {"collected": results, "attention": attention, "commit": head_change(root)}
    project_deliveries(run)  # Own attempts returned above, with durable history available from status.
    if failure:
        out["commitReported"] = failure
    return out


def project_deliveries(run, *, history=False):
    """The origin can always reread its inbox, including after another watcher's successful collect."""
    folder = run.root / "verification/assembly/notifications" / run.name
    if not folder.is_dir():
        return None
    seen = set(run.read().get("assemblyDelivered") or [])
    reports = [json.loads(p.read_bytes()) for p in sorted(folder.glob("*.json")) if history or p.stem not in seen]
    if not reports:
        return None
    if not history:
        run.update(assemblyDelivered=sorted(seen | {r["attempt"] for r in reports}))
    rows = [{"id": r["job"], "attempt": r["attempt"], "case": r["case"], "generation": r["generation"],
             "status": r["status"], "receipt": r["receiptSha256"], "attention": r.get("attention", []),
             "integration": r.get("integration", [])} for r in reports]
    return {"collected": rows, "attention": [r for r in rows if r["status"] != "passed" or r["attention"] or r["integration"]]}


def _read_watch_runner(root: Path) -> dict:
    try:
        data = json.loads((root / WATCH_RUNNER_STATE).read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_watch_runner(root: Path, data: dict) -> None:
    path = root / WATCH_RUNNER_STATE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1) + "\n")


def runnable_jobs(status: dict) -> list[str]:
    """A runner can finish between the queue snapshot and the check for a live
    runner. Recheck just the proposed jobs in the spool that supplied this view.
    Cancelled attempts can run again. A waiting consumer needs its resolver.
    """
    unanswered = {job for request in status.get("readiness") or [] if request.get("unanswered")
                  for job in request.get("wantedBy") or []}
    spool = (status.get("snapshot") or {}).get("stateDir")
    waiting = []
    for job in status.get("jobs") or []:
        if (job.get("state") not in ("queued", "deferred") or job.get("result")
                or job.get("supersededBy") or job["id"] in unanswered):
            continue
        ident = job["id"]
        if spool and Path(ident).name == ident and ident not in (".", ".."):
            try:
                receipt = json.loads((Path(spool) / "results" / ident / "result.json").read_bytes())
            except (OSError, ValueError):
                receipt = None
            if (isinstance(receipt, dict) and receipt.get("id") == ident and receipt.get("status")
                    and receipt["status"] != "cancelled"):
                continue
        waiting.append(ident)
    return waiting


def ensure_runner(root: Path, status: dict) -> dict | None:
    """Run-independent runner starter for `brief_queue.py watch`: starts `jobs/pipeline.py run` (logging to
    `verification/.state/runner.log`) or nudges an active runner whenever queued/deferred jobs not waiting on
    unanswered readiness need execution, so setup pin/resolution jobs do not sit idle waiting for another run's
    `single_run.py wait`. Never runs inside a worker sandbox."""
    if not status or status.get("drain"):
        return None
    waiting = runnable_jobs(status)
    saved = _read_watch_runner(root)
    if not waiting:
        if saved.get("nudged"):
            _write_watch_runner(root, {**saved, "nudged": []})
        return None
    runner = status.get("runner") or {}
    at_work = alive(saved.get("pid")) or bool(runner.get("atWork")) or bool((runner.get("elsewhere") or {}).get("pid"))
    if at_work:
        if [j for j in waiting if j not in (saved.get("nudged") or [])]:
            nudge(root)
            _write_watch_runner(root, {**saved, "nudged": waiting})
        return None
    log_path = root / WATCH_RUNNER_LOG
    log_path.parent.mkdir(parents=True, exist_ok=True)
    pid = detached([sys.executable, str(pipeline_path(root)), "run"], root, log_path)
    _write_watch_runner(root, {"pid": pid, "started": conductor.now(), "jobs": waiting, "nudged": waiting})
    return {"kind": "verification", "pid": pid, "jobs": waiting,
            "note": f"{len(waiting)} job(s) waited and no runner was at work: started the runner (pipeline.py run, output in {log_path})."}


def tend_watch(root: Path) -> dict | None:
    """Host-side queue tending for `brief_queue.py watch`: collect finished jobs, admit unanswered readiness
    resolutions, and ensure a runner is active for queued pin/resolution/proof jobs. Safe no-op when `root`
    has no `jobs/pipeline.py` or the queue cannot be read."""
    if not pipeline_path(root).is_file():
        return None
    status = queue(root)
    if not status:
        return None
    done: dict = {}
    if collection_due(root, status):
        try:
            with writer(root):
                if collection_due(root, queue(root)):
                    said, ids, failure = commit_collection(root, "Collected by the queue watcher (`brief_queue.py watch`).")
                    if failure:
                        done["collectionError"] = failure
                    elif ids:
                        done["collected"] = ids
                    if said.get("integrityFailures"):
                        done["integrityFailures"] = said["integrityFailures"]
        except (Problem, OSError, ValueError) as exc:
            done["collectionError"] = str(exc)
        status = queue(root) or status
    if [r for r in status.get("readiness") or [] if r.get("unanswered")]:
        try:
            with writer(root):
                r = pipeline(root, "resolve", "--json", "--by", "the queue watcher", "--run-phase", "watcher")
                said = json.loads(r.stdout) if r.returncode == 0 else None
                if isinstance(said, dict) and said.get("written"):
                    jobs = [row["job"] for row in said["written"]]
                    operations = sorted({row["operation"] for row in said["written"] if row.get("operation")})
                    subprocess.run([sys.executable, str(root / "llm-dlc" / "tools" / "sync.py"), "commit", "--only", "verification/jobs", *operations,
                                    "-m", f"Queue the resolution of {len(jobs)} readiness request(s) (verification pending)",
                                    "-m", "Jobs: " + ", ".join(jobs) + ". Admitted by the queue watcher (`brief_queue.py watch`)."],
                                   cwd=root, capture_output=True, text=True, stdin=subprocess.DEVNULL)
                    done["admitted"] = jobs
        except (Problem, OSError, ValueError):
            pass
        status = queue(root) or status
    try:
        if started := ensure_runner(root, status):
            done["runner"] = started
    except (Problem, OSError, ValueError):
        pass
    return done or None


def start_runner(run: Run, status: dict) -> dict | None:
    """Start the runner (jobs/pipeline.py run, no model) when jobs this machine can run wait and no runner
    is at work. It takes the budget the runner's settings give (`budget --apply`), runs until the queue
    is empty and ends; the next look starts it again when more jobs come. A job committed while it runs is
    announced to it (nudge), once. None is started while admission is stopped (`pipeline.py drain`): a runner
    started then would admit nothing and end, at every look, and `admit` nudges the one at work itself."""
    root = run.root
    waiting = runnable_jobs(status)
    data = run.read()
    if status.get("drain"):
        return None
    if not waiting:
        if data.get("nudged"):
            run.update(nudged=[])
        return None
    ours = (data.get("runner") or {}).get("pid")
    # The repository has one runner, wherever it is: one at work in another workspace takes these jobs at its next look.
    at_work = alive(ours) or status["runner"]["atWork"] or bool((status["runner"].get("elsewhere") or {}).get("pid"))
    if at_work:
        if [j for j in waiting if j not in (data.get("nudged") or [])]:
            nudge(root)
            run.update(nudged=waiting)
        return None
    run.dir.mkdir(parents=True, exist_ok=True)
    pid = detached([sys.executable, str(pipeline_path(root)), "run"], root, run.dir / "runner.log")
    run.update(runner={"pid": pid, "started": conductor.now(), "jobs": waiting}, nudged=waiting)
    return {"kind": "verification", "pid": pid, "jobs": waiting,
            "note": f"{len(waiting)} job(s) waited and no runner was at work: started the runner (pipeline.py run, its "
                    f"output in {run.dir / 'runner.log'}). Say so in a line; its results are collected as they come."}


def admit(run: Run, status: dict) -> dict | None:
    """Admit a resolution job for each readiness request nothing answers (jobs/README.md): a job waits for inputs
    to be prepared, no receipt says they are or cannot be, and no job is on its way. The pipeline writes the jobs
    (`resolve --json`) and the commit here is the admission: fetching is a runner's to do, in a job, when the
    one that keeps the queue says so. None when no request is unanswered."""
    if not [r for r in status.get("readiness") or [] if r.get("unanswered")]:
        return None
    root = run.root
    with writer(root):
        r = pipeline(root, "resolve", "--json", "--by", f"the watcher of the {run.name} run", "--run-phase", "watcher")
        try:
            said = json.loads(r.stdout) if r.returncode == 0 else None
        except ValueError:
            said = None
        if said is None:
            raise Problem(f"pipeline.py resolve failed: {(r.stderr or r.stdout).strip()[-600:]}")
        if not said["written"]:
            # A request that asks for a source the machine has not allowed is the user's to answer, and is said as that.
            asked = sorted({url for row in said["skipped"] for url in row.get("sources") or []})
            return {"kind": "attention", "what": "a readiness request is unanswered and no resolution job could be written: " +
                    "; ".join(row["why"] for row in said["skipped"]),
                    "note": (f"a waiting job asks for a source this machine may not fetch from ({', '.join(asked)}): tell the user which source "
                             "and which job. Allowing one is theirs alone (`python3 jobs/pipeline.py sources allow URL`, from their own "
                             "terminal); never add one to the settings yourself. The job waits until they decide") if asked else
                            "read why; the job that asks stays waiting until this is put right"} \
                if said["skipped"] else None
        jobs = [row["job"] for row in said["written"]]
        # The operations go in the same commit as their jobs: `resolve` writes one here when the job that asks was
        # committed on another line, and a resolution job runs on the tree of its own commit. With the jobs alone (until
        # 2026-11-29) the first resolution of a request from a run's workspace ran with no operation, and failed at once.
        operations = sorted({row["operation"] for row in said["written"] if row.get("operation")})
        c = subprocess.run([sys.executable, str(root / "llm-dlc" / "tools" / "sync.py"), "commit", "--only", "verification/jobs", *operations,
                            "-m", f"Queue the resolution of {len(jobs)} readiness request(s) (verification pending)",
                            "-m", "Jobs: " + ", ".join(jobs) + ". Each makes ready, once, what the jobs that wait for it asked for: " +
                                  "; ".join(f"{row['key'][:12]} for {', '.join(row['wantedBy'])}" for row in said["written"]) +
                                  f". Admitted by the watcher of the {run.name} run, which keeps the queue while the run is under way."],
                           cwd=root, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    out = {"kind": "resolution", "jobs": jobs, "commit": head_change(root),
           "note": f"{len(jobs)} resolution job(s) admitted for readiness a waiting job asked for: say so in a line. They run like any job; "
                   f"the jobs that wait start when a receipt is there, and are blocked with a named outcome when it is withheld"}
    if c.returncode != 0:
        out["commitReported"] = (c.stderr or c.stdout).strip()[-600:]
    return out


def transfer_cases(run: Run) -> dict | None:
    """What the host's transfer scheduler cannot settle itself (llm-dlc/tools/transfers.py attention), told to the
    watcher once for each set of cases: no agent runs the scheduler, so this is how a case that needs judgment
    reaches one. The same call starts the uploader when transfers are due and none is at work (after a restart of
    the machine nothing else would until the next capture). None when there is nothing new to say."""
    tool = run.root / "llm-dlc" / "tools" / "transfers.py"
    if not tool.exists():
        return None
    try:
        r = subprocess.run([sys.executable, str(tool), "attention", "--json", "--kick"], cwd=run.root, capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, timeout=120)
        if r.returncode:
            raise ValueError(f"exit {r.returncode}: {r.stderr.strip()[-200:]}")
        cases = json.loads(r.stdout)
    except (OSError, ValueError, subprocess.SubprocessError) as e:  # no answer is not "no case": the watcher is told, once
        cases = [{"id": "attention:unasked", "kind": "unknown", "subject": "llm-dlc/tools/transfers.py attention", "since": None,
                  "detail": f"it could not be asked ({type(e).__name__}: {str(e)[:200]}): whether a transfer needs judgment is not known",
                  "settle": ["python3 llm-dlc/tools/transfers.py attention   # run by hand, it says why"]}]
    ids = sorted(c["id"] for c in cases)
    if ids == (run.read().get("transfersSaid") or []):
        return None
    run.update(transfersSaid=ids or None)
    if not ids:
        return None
    return {"kind": "attention", "what": f"{len(cases)} transfer case(s) need judgment: " + "; ".join(f"{c['kind']}: {c['subject']}" for c in cases[:5]),
            "cases": cases, "note": "each case names what would settle it (`settle`). An integrity failure, a refused credential and a "
                                    "published log served as other bytes are the user's to decide: tell them. A transfer stuck at its "
                                    "ceiling is tried again with `transfers.py retry DIGEST --reason TEXT` once its cause is gone"}


def completed_work(run: Run, got: dict | None, early: dict | None, first: dict | None) -> dict | None:
    """Report collected results, a settled setup batch, or completed transfer cases in queue order."""
    if got:
        if early:
            got["started"] = early
        return {"kind": "results", **got,
                "note": "say what came back in a line. Triage each one in `attention` as the run-verification skill's "
                        "step 4 says, and record what needs a person in verification/findings.md (its step 5): a "
                        "job out of time or memory "
                        "is resubmitted (`pipeline.py resubmit ID ...`). Commit what you changed with `sync.py commit "
                        "--only $(python3 verification/pipeline.py commit-paths)`"
                        if got["attention"] else "say what came back in a line: every job passed"}
    batch = setup_batch(run, first)
    if batch and batch["left"] == 0 and run.read().get("setupBatchSaid") != batch:
        run.update(setupBatchSaid=batch)
        return {"kind": "setup-jobs-settled", **batch, "note": "The setup can read its batch now, including withheld results."}
    if (cases := transfer_cases(run)) is not None:
        return {**cases, **({"started": early} if early else {})}
    return None


def tend(run: Run, *, drain=False) -> dict | None:
    """The watcher's part in the queue, at each look of `wait`. A verification loop running here keeps it as it
    did (it runs, collects and commits, in sessions of its own), and the watcher only announces jobs to it
    (tend_queue, below). Otherwise the watcher keeps it: it collects and commits what is back, and starts the
    runner when jobs wait. Returns what to tell the watcher, if anything."""
    try:
        got = collect(run, automatic=not drain)
    except Problem as e:
        if run.read().get("collectFailed") == str(e):
            return None  # said once; the next look tries again
        run.update(collectFailed=str(e))
        return {"kind": "attention", "what": f"the results that are back could not be collected: {e}",
                "note": "read why and put it right if it is small (the run-verification skill's step 3); else tell the user"}
    run.update(collectFailed=None)
    # Jobs that can start get their runner before anything else is done in this look. Until 2026-12-04 the runner was
    # started by the function's last line, which every earlier `return` skipped: jsoup #2615's first review job
    # waited 25 minutes with no runner at work while the looks returned other things. `start_runner` starts nothing
    # while a runner is at work or admission is drained.
    early = first = None
    try:
        if (first := queue(run.root)):
            # Not for jobs that wait on an answer only the user can give: a runner could do nothing for them.
            unanswered = {job for request in first.get("readiness") or [] if request.get("unanswered") for job in request.get("wantedBy") or []}
            if [job for job in in_state(first, *CAN_START) if job not in unanswered]:
                early = start_runner(run, first)
    except Problem:
        early = None
    dispatched = False
    if (run.read().get("workspace") or "").startswith("proof-line-"):
        data = queue_state.read(run.root)
        # The entries the dispatcher works on are the active family's (families.in_scope): until 2026-12-06 this asked
        # for the entries at the head of the queue, which a brief that waits for its round stands before, so no look
        # polled the dispatcher while a round was out and a phase that had ended waited until someone ran `next`.
        reaches = queue_dispatch.polls(data)
        if data.get("assembly") and (reaches or run.read().get("dispatchPending")):
            # A look, not a handover of its own: when another `next` is at work (a landing), this one does nothing
            # and waits for nobody; the next look asks again. With no Proof Workflow entry left for the dispatcher
            # (the last one was set aside, say) nothing is polled, and what an earlier look kept is still said.
            dispatched = reaches
            dispatch = polled = queue_dispatch.poll(run.root) if reaches else {"busy": "nothing to dispatch"}
            if dispatch.get("busy") is not None:
                dispatch = {}
            # next already polled early setups. Keep that observation even if
            # job collection or a foreground decision wins this look.
            prepared = {"preparations": dispatch["preparations"]} if dispatch.get("preparations") else {}
            # What the dispatcher did by itself, and what it leaves to the watcher: a phase that stopped in a way that
            # takes judgment, a landing that was refused (its phase awaits a decision, its entry is set aside), an
            # entry with a named blocker set aside, an entry the line unblocked. Each is said once.
            # A refusal, a set-aside and an unblock are in the report of the one `next` that made them. A look that
            # has results to hand over says them at the next look: they are kept in the run's state until said.
            state = run.read()
            pending = dict(state.get("dispatchPending") or {})
            for key in ("refusedLandings", "deadLettered", "unblocked"):
                rows = [*(pending.get(key) or []), *[r for r in dispatch.get(key) or [] if r not in (pending.get(key) or [])]]
                pending[key] = rows
            if any(pending.values()) and pending != (state.get("dispatchPending") or {}):
                run.update(dispatchPending=pending)
            calls = {"attention": dispatch.get("attention") or {}, **pending}
            said = json.dumps(calls["attention"], sort_keys=True)
            if (any(pending.values()) or (calls["attention"] and state.get("dispatchSaid") != said)) and not got:
                run.update(dispatchSaid=said, dispatchPending=None)
                return {"kind": "attention", "what": "the Proof Workflow's dispatcher needs you: "
                        + "; ".join([f"{name}: {why}" for name, why in calls["attention"].items()]
                                    + [f"the landing of {r['run']} was refused ({r['why']})" for r in calls["refusedLandings"]]
                                    + [f"{r['name']} is set aside ({r['blocker']['why']})" for r in calls["deadLettered"]]
                                    + [f"{r['name']} is back in the queue, unblocked by {str(r.get('unblockedBy'))[:12]}" for r in calls["unblocked"]]),
                        **{k: v for k, v in calls.items() if v}, **prepared,
                        "note": "a phase that stopped is continued (`single_run.py start RUN`) or landed as it is (`brief_queue.py "
                                "next --finish RUN GENERATION`); a refused landing waits for the decision it names, then "
                                "`brief_queue.py release NAME`; an entry that was set aside is in `brief_queue.py list`, and is asked "
                                "again after each landing. Everything else the dispatcher lands and admits by itself"}
            if "busy" not in polled and not calls["attention"] and run.read().get("dispatchSaid"):
                run.update(dispatchSaid=None)
            # A line with an unresolved conflict: the queue recorded nothing and dispatched nothing. Said once, as
            # a collection that fails is, and the next look asks again.
            refused = dispatch.get("refused")
            if refused and run.read().get("dispatchRefused") != refused and not got:
                run.update(dispatchRefused=refused)
                return {"kind": "attention", "what": f"the Proof Workflow dispatched nothing: {refused}",
                        "conflicted": dispatch.get("conflicted"), "note": dispatch.get("next")}
            if not refused and run.read().get("dispatchRefused"):
                run.update(dispatchRefused=None)
            # `reconciled`: entries settled without a run, their reviews being landed and reported already.
            started, settled = dispatch.get("startedRuns"), dispatch.get("reconciled")
            if got:
                got.update(prepared)
                if started:
                    got["dispatch"] = started
                if settled:
                    got["reconciled"] = settled
            elif started or settled:
                return {"kind": "assembly", **prepared, "startedRuns": started or [], **({"reconciled": settled} if settled else {}),
                        **({"started": early} if early else {})}
            elif prepared:
                return {"kind": "preparation", **prepared, **({"started": early} if early else {})}
    if completed := completed_work(run, got, early, first):
        return completed
    status = first if (first is not None and not got and not early) else queue(run.root)
    if not status:
        return early
    try:
        admitted = admit(run, status)
    except Problem as e:
        return {"kind": "attention", "what": f"a readiness request could not be admitted: {e}", "note": "read why and tell the user"}
    if admitted and admitted["kind"] == "attention":
        # A request nobody here can answer (a source the user has to allow) is said once, and is no reason to leave
        # the rest of the queue waiting: the runner is started for the other jobs all the same. Until 2026-11-28 the
        # relay came back at every look and nothing behind it started (review finding C6).
        # Not for the jobs that wait on that answer alone: a runner can do nothing for them, and would be started again at every look.
        held = {job for request in status.get("readiness") or [] if request.get("unanswered") for job in request.get("wantedBy") or []}
        started = (early or start_runner(run, status)) if [job for job in in_state(status, *CAN_START) if job not in held] else None
        if run.read().get("unansweredSaid") == admitted["what"]:
            return started
        run.update(unansweredSaid=admitted["what"])
        return {**admitted, **({"started": started, "note": f"{admitted['note']}. Meanwhile: {started['note']}"} if started else {})}
    if run.read().get("unansweredSaid"):
        run.update(unansweredSaid=None)       # answered, admitted or withdrawn: a later one that waits is said again
    activity = admitted or early or start_runner(run, status)
    if activity:
        return activity
    # Ordinary foreground runs still need an independent look at opted-in
    # setup owners. A setup poll cannot finish the foreground agent.
    import early_setup
    if not dispatched and (run.root / queue_state.QUEUE).is_file() and early_setup.relevant(queue_state.read(run.root)):
        import brief_queue
        import early_dispatch
        if events := early_dispatch.poll(brief_queue, run.root):
            return {"kind": "preparation", "preparations": events}
    return None
