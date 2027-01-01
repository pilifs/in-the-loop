"""Verification operations shared by both watcher paths and delegated maintenance.

proposals() observes one pipeline snapshot. keep() reads again under the
default workspace lock, checks authority at each effect and reconciles
interrupted work. Only tend() and tend_watch() communicate with watchers.
Dispatch, transfer prompts and continuation belong exclusively to the watcher.
"""
from __future__ import annotations

import hashlib
import json
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[3] / "jobs"))
import batch as job_batch
import claim_owner
import held_back

from factory.briefs import conductor
from factory.briefs import keeper_receipts
import managed_recording
from factory.briefs import queue_state
from factory.base import decided
from factory.landing.commit_writer import key
from factory.landing.writer_workspace import OverlappingEdits
import held_results
from queue_lock import writer
from run_common import OUTSTANDING, Problem, Run, alive, detached, in_state, nudge, pipeline_path
import run_common


QUEUE_LOOK = 30  # seconds between two looks of `wait` at the verification queue
# The batch owns its settling window; observers that schedule its deadline
# (writer_maintenance, upcoming_work) read it here, beside batch_settling.
COLLECTION_WINDOW = job_batch.COLLECTION_WINDOW
WATCH_RUNNER_STATE = "verification/.state/watch-runner.json"
WATCH_RUNNER_LOG = "verification/.state/runner.log"


def _verification_layout():
    """verification/layout.py: where a job and its result are kept, by id (flat, or under the day it was submitted)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("verification_layout", Path(__file__).resolve().parents[3] / "verification" / "layout.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


layout = _verification_layout()


def pipeline(root: Path, *args: str) -> subprocess.CompletedProcess:
    env = managed_recording.keeper_env(root) if args and args[0] in ("resolve", "collect") else None
    return subprocess.run([sys.executable, str(pipeline_path(root)), *args], cwd=root, env=env,
                          capture_output=True, text=True, stdin=subprocess.DEVNULL)


def queue(root: Path) -> dict | None:
    """The pipeline's view of every job, or None when the queue could not be read (run_common.view). Finished jobs that a held result
    keeps back are marked."""
    view = run_common.view(root)
    return view and held_back.mark(root, view)


def left(view: dict | None, *, batch: dict | None = None) -> int | None:
    """Count a setup's own batch when known. An unread queue stays unknown."""
    if batch:
        return batch["left"]
    return None if view is None else len(in_state({"jobs": [row for row in view["jobs"] if not row.get("heldBack")]}, *OUTSTANDING))


def current_marker(marker, leg, generation):
    return (isinstance(marker, dict) and marker.get("leg") == leg
            and str(marker.get("generation", 0)) == str(generation)
            and isinstance(marker.get("batch"), str) and bool(marker["batch"])
            and isinstance(marker.get("rows"), dict) and bool(marker["rows"])
            and all(isinstance(job, str) and job for job in marker["rows"].values()))


def setup_marker(run: Run, data: dict) -> dict | None:
    """Read the wait independently of the queue. Only this setup's current leg and membership own it."""
    if not (data.get("setup") or (data.get("queue") or {}).get("phase") == "setup"):
        return None
    folder = Path(data.get("folder") or run.root)
    path = folder / "verification/.state/setup-waits" / f"single-{run.name}.json"
    if not path.is_file():
        return None
    try:
        marker = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return None
    if current_marker(marker, len(data.get("legs") or []), data.get("memberGeneration") or 0):
        return marker
    return None


def setup_batch(run: Run, status: dict | None) -> dict | None:
    """Use the batch the setup agent waited on in this leg, following resubmissions across checkouts."""
    data = run.read()
    if not status or not (marker := setup_marker(run, data)):
        return None
    return marked_batch(marker, status, len(data.get("legs") or []), data.get("memberGeneration") or 0)


def marked_batch(marker, status, leg, generation):
    """The current leg's batch from one observation of the wait marker and queue."""
    if not status or not current_marker(marker, leg, generation):
        return None
    document = {"batch": marker["batch"], "title": marker["batch"], "rows": {
        row: {"current": job, "history": []} for row, job in marker["rows"].items()}}
    jobs = {j["id"]: j for j in status["jobs"]}
    view = job_batch.view(document, jobs, "admission is drained" if status.get("drain") else None)
    rows = view["rows"]
    # A local completed job can still be between collection and admission.
    pending = set(status.get("collectedNotCommitted") or [])
    for row in rows:
        if row["state"] == "finished" and not jobs[row["job"]].get("heldBack") or row["job"] in pending:
            row["awaitsCollect"] = True
    return {"held": view["allHeld"], "batch": marker["batch"], "leg": marker["leg"],
            "generation": generation,
            "left": sum(row["state"] not in job_batch.SETTLED or "awaitsCollect" in row for row in rows),
            "jobs": [{"job": row["job"], "state": row["state"], "status": row["status"], "why": row.get("held") or row["why"],
                      **({"awaitsCollect": True} if "awaitsCollect" in row else {})} for row in rows]}


def setup_wait(run: Run, status: dict | None) -> tuple[dict | None, str | None]:
    """The batch a stopped setup agent waits on in this leg, and who moves it on: `jobs` while a job of it can still
    settle by itself, `watcher` while every one left waits on someone (held, drained, waiting for an answer the user
    owes, or a job the queue cannot find at all, which nothing will settle), None when nothing is left. A gate that
    waited on `left` alone would wait for ever on a row of the last kinds, and the setup agent would never be
    continued to record that case as withheld (its stuck-case budget)."""
    batch = setup_batch(run, status)
    return batch, setup_mover(batch, status)


def setup_mover(batch, status):
    if not batch or not batch.get("left"):
        return None
    unanswered = {job for request in (status or {}).get("readiness") or [] if request.get("unanswered") for job in request.get("wantedBy") or []}
    drained = bool((status or {}).get("drain"))
    moving = [j for j in batch["jobs"] if (j["state"] not in job_batch.SETTLED or j.get("awaitsCollect")) and j["state"] not in ("held", "missing")
              and j["job"] not in unanswered and not (drained and j["state"] in ("queued", "deferred", "waiting"))]
    return "jobs" if moving else "watcher"


def observe_setup_wait(root, marker, generation):
    """An unreadable reply cannot establish a missing job, a human wait or a settled batch."""
    def ids(values):
        return isinstance(values, list) and all(isinstance(v, str) and v for v in values)

    try:
        status = queue(root)
        if (not isinstance(status, dict) or not isinstance(status.get("jobs"), list)
                or not isinstance(status.get("idle", False), bool)
                or not isinstance(status.get("readiness", []), list)
                or not ids(status.get("collectedNotCommitted", []))
                or status.get("drain") is not None and not isinstance(status["drain"], dict)):
            return None, None
        seen = set()
        for row in status["jobs"]:
            name = row["id"]
            if (not isinstance(name, str) or not name or name in seen
                    or not isinstance(row["state"], str) or not row["state"]
                    or not ids(row.get("supersededBy", []))
                    or not isinstance(row.get("heldBack", False), bool)):
                return None, None
            seen.add(name)
        for request in status.get("readiness", []):
            if not isinstance(request.get("unanswered", False), bool) or not ids(request.get("wantedBy", [])):
                return None, None
        batch = marked_batch(marker, status, marker["leg"], generation)
        return batch, setup_mover(batch, status)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return None, None


def release_staged(root, jobs):
    result = pipeline(root, "collect", "--json", "--release-staged", *jobs)
    if result.returncode:
        raise Problem("staged result release needs attention: " + (result.stderr or result.stdout).strip()[-600:])


_local_finish = job_batch.local_finish


def batch_settling(status, *, now=None):
    return job_batch.collection_window_end(status, now=now) is not None


def closing_phase(root, jobs):
    """A stopped phase can land or resume as soon as its last staged jobs are collected."""
    from factory.briefs import run_record

    finished, active = {}, set()
    for row in jobs:
        if row.get("supersededBy") or row["state"] not in OUTSTANDING:
            continue
        owner, _ = _identity(row)
        if not owner or not run_record.NAME.fullmatch(owner):
            continue
        if _local_finish(row):
            finished.setdefault(owner, set()).add(row["id"])
        elif row["state"] != "finished":
            active.add(owner)
    for name, results in finished.items():
        run = run_record.Run(root, name)
        record = run.read()
        if not (record.get("loop") or {}).get("ended"):
            continue
        if name not in active:
            return True
        if record.get("setup"):
            # A second batch of the same stopped setup can still be running.
            # Only the live marker and its resubmission chain select this wait.
            batch = setup_batch(run, {"jobs": jobs})
            if batch and any(j["job"] in results for j in batch["jobs"]) and all(
                    j["job"] in results or j["state"] in ("held", "missing", "collected", "recorded-elsewhere")
                    for j in batch["jobs"]):
                return True
    return False


def collection_due(root, status, *, automatic=True, looked=None):
    """LOOKED takes when this was asked, and whether a phase that has ended waits for the results."""
    if not status:
        return False
    if status.get("collectedNotCommitted") or status.get("stagedForRelease"):
        return True
    finished = any(_local_finish(row) for row in status["jobs"])
    if not finished or not automatic:
        return finished
    now = datetime.now(timezone.utc)
    if looked is not None:
        looked["at"] = now
    if not batch_settling(status, now=now):
        return True
    stopped = closing_phase(root, status["jobs"])
    if looked is not None:
        looked["stopped"] = stopped
    return stopped


def _inventory(root, report, ids):
    inventory = report.get("inventory")
    if not inventory:
        # A legacy collector cannot authorize a whole directory. Only its
        # individually named plain receipts can be taken without an inventory.
        if any(row.get("applied") for row in report["collected"] + (report.get("uncommitted") or [])):
            raise Problem("collection lacks its applied output inventory")
        folders = [layout.find_result(root, i) for i in ids]
        if None in folders:
            raise Problem("collector did not supply the exact named result files")
        return [str((folder / "result.json").relative_to(root)) for folder in folders]
    return _checked_files(root, inventory)


def _checked_files(root, inventory):
    for name, digest in inventory.items():
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest:
            raise Problem("keeper output changed after its operation")
    return inventory


def commit_collection(root, attribution, *, operation):
    """Collection owns its explicit inventory until canonical admission and release.

    A result can be held at any time, often only once this collect has shown it to an agent. Each round leaves out what is held by
    then, and the rest is a new inventory with a submission of its own. The writer asks once more, and refuses what came after that."""
    operation.guard()
    selected = operation.proposal["jobs"]
    if not selected:
        raise Problem("no named attempt to collect")
    for more in (2, 1, 0):
        try:
            keeper_receipts.follow(root)
        except OverlappingEdits:
            # The line has changed a file that a result here changes too, often a shared index. The results come out, and the collect
            # below writes them anew on the new tip.
            if (r := pipeline(root, "collect", "--json", "--take-out")).returncode:
                raise Problem(f"pipeline.py collect failed: {(r.stderr or r.stdout).strip()[-600:]}")
            keeper_receipts.follow(root)
        r = pipeline(root, "collect", "--json", "--keep-staged", "--keeper", *selected)
        try:
            said = json.loads(r.stdout) if r.returncode == 0 else None
        except ValueError:
            said = None
        if not isinstance(said, dict):
            raise Problem(f"pipeline.py collect failed: {(r.stderr or r.stdout).strip()[-600:]}")
        ids = [row["id"] for row in said["collected"]] + [row["id"] for row in said.get("uncommitted") or []]
        if not (set(ids) | set(said.get("stagedKept", []))) <= set(selected):
            raise Problem("collection reported a job outside its frozen selection")
        failure = None
        if not ids:
            break
        paths = _inventory(root, said, ids)
        if why := held_results.before_landing(root, list(paths)):
            if not more:
                raise Problem(why[0])
            continue
        title, body = (run_common.portable(said["commit"][part], root) for part in ("summary", "body"))
        operation.update(release=said.get("stagedKept", []))
        try:
            tip, failure = operation.admit(paths, title, f"{body} {attribution}", ids)
        except ERRORS as error:
            if not more or isinstance(error, keeper_receipts.Overtaken) or not keeper_receipts.over(root, operation.pending):
                raise
            operation.update(submission=None)
            continue
        said["admitted"] = tip
        break
    if kept := said.get("stagedKept"):
        operation.guard()
        # collect --release-staged reopens the immutable attempt and canonical
        # receipts, including for a commit that subsequently failed its check.
        release_staged(root, kept)
    return said, ids, failure


def collect(run: Run, *, automatic=False) -> dict | None:
    """An explicit collect flushes the batch."""
    root = run.root
    done = keep(root, run=run, automatic=automatic, actions=("collect",))
    if error := done.get("collectionError") or done.get("queueError"):
        raise Problem(error)
    ids = done.get("collected", [])
    hooks = done.get("hooks", [])
    attention = list(done.get("keeperIssues", []))
    results = []
    for job in ids:
        try:
            result = json.loads(((layout.find_result(root, job) or root / layout.result_rel(job)) / "result.json").read_text())
        except (OSError, ValueError):
            result = {}
        spec = result.get("job", {}).get("spec", {})
        owner, _ = _identity(spec)
        if (owner or spec.get("labels", {}).get("proof-producer")) and owner != run.name:
            continue
        row = {"id": job, "status": result.get("status", "?"), "summary": result.get("summary")}
        flags = list(result.get("attention") or []) + [f"output not applied: {f}" for f in
                                                       (result.get("collected") or {}).get("conflicts") or []]
        if row["status"] != "passed" or flags:
            attention.append({**row, "attention": flags})
        results.append(row)
    for hook in hooks:
        attention.append({"id": None, "status": "hook failed", "summary": f"after collect: {hook['command']}: exit {hook['exitCode']}",
                          "attention": [hook.get("output") or ""]})
    if not results and not attention and not done.get("commitReported"):
        return None
    out = {"collected": results, "attention": attention, "commit": done.get("commit")}
    if failure := done.get("commitReported"):
        out["commitReported"] = failure
        out["attention"].append({"id": None, "status": "commit check failed", "attention": [failure]})
    return out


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


def runnable_jobs(status: dict, looked=None) -> list[str]:
    """A runner can finish between the queue snapshot and the check for a live
    runner. Recheck just the proposed jobs in the spool that supplied this view.
    Cancelled attempts can run again. A waiting consumer needs its resolver.
    LOOKED takes the jobs that had finished in between.
    """
    unanswered = {job for request in status.get("readiness") or [] if request.get("unanswered")
                  for job in request.get("wantedBy") or []}
    spool = (status.get("snapshot") or {}).get("stateDir")
    waiting = []
    for job in status.get("jobs") or []:
        if (job.get("state") not in ("queued", "deferred") or job.get("result")
                or job_batch.setup_permits.held(status.get("setupPermits"), job)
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
                if looked is not None:
                    looked.setdefault("meanwhile", []).append(ident)
                continue
        waiting.append(ident)
    return waiting


def _saved_runner_alive(saved):
    """A saved watcher PID alone cannot vouch for a later process with that number."""
    pid = saved.get("pid")
    if not claim_owner.valid_pid(pid) or not alive(pid):
        return False
    return claim_owner.check(pid, saved.get("host", socket.gethostname()), saved.get("started"),
                             saved.get("processIdentity", ...)).alive is not False


def ensure_runner(root: Path, status: dict, *, run=None, operation=None) -> dict | None:
    """A shared start and nudge record covers both watchers and maintenance."""
    if not status or status.get("drain"):
        return None
    saved = _read_watch_runner(root)
    data = run.read() if run else {}
    waiting = runnable_jobs(status)
    if operation:
        selected = set(operation.proposal["jobs"])
        waiting = [i for i in waiting if i in selected]
    if not waiting:
        if saved.get("nudged"):
            _write_watch_runner(root, {**saved, "nudged": []})
        if run and data.get("nudged"):
            run.update(nudged=[])
        return None
    runner = status.get("runner") or {}
    saved_alive = _saved_runner_alive(saved)
    at_work = (saved_alive or _saved_runner_alive(data.get("runner") or {})
               or runner.get("atWork") or (runner.get("elsewhere") or {}).get("pid"))
    if at_work:
        if set(waiting).difference(saved.get("nudged", [])):
            if (saved.get("restricted") and saved_alive
                    and set(waiting).difference(saved.get("jobs", []))):
                if operation:
                    operation.update(scopedRunner=True)
                return None
            if operation:
                operation.guard()
            reply = nudge(root)
            if isinstance(reply, str) and reply.startswith("the pipeline took no nudge"):
                raise Problem(reply)
            _write_watch_runner(root, {**saved, "nudged": waiting})
        if run and data.get("nudged") != waiting:
            run.update(nudged=waiting)
        return None
    # One watcher can start the shared runner on behalf of several runs.
    from factory.briefs import run_record
    selected_jobs = set(waiting)
    owners = {row["id"]: owner for row in status["jobs"] if row["id"] in selected_jobs
              and (owner := _identity(row)[0]) and run_record.NAME.fullmatch(owner)}
    log_path = run.dir / "runner.log" if run else root / WATCH_RUNNER_LOG
    log_path.parent.mkdir(parents=True, exist_ok=True)
    if operation:
        operation.guard()
        # A process can die after spawn and before recording the PID. Only
        # positive runner or completion evidence can resolve this marker.
        operation.update(spawning=True)
    selected = waiting if operation and operation.owner == "the maintenance service" else []
    pid = detached([sys.executable, str(pipeline_path(root)), "run", *selected], root, log_path,
                   env=managed_recording.keeper_env(root))
    started = {"pid": pid, "started": conductor.now(), "jobs": waiting, "restricted": bool(selected)}
    if owners:
        started["owners"] = owners
    _write_watch_runner(root, {**started, "nudged": waiting, "host": socket.gethostname(),
                               "processIdentity": claim_owner.identity(pid)})
    if run:
        run.update(runner=started, nudged=waiting)
    return {"kind": "verification", "pid": pid, "jobs": waiting, **({"owners": owners} if owners else {}),
            "note": f"{len(waiting)} job(s) waited and no runner was at work: started the runner (pipeline.py run, output in {log_path})."}


def _identity(row):
    submitted = (row.get("submitted") or {}).get("run")
    producers = (row.get("labels") or {}).get("proof-producer") or []
    if not isinstance(producers, list) or len(producers) > 1 or any(not isinstance(p, str) for p in producers):
        return None, None
    owner = producers[0] if len(producers) == 1 else None
    if not owner and isinstance(submitted, str):
        owner = submitted.removeprefix("single-")
    batch = row.get("batch") or {}
    return owner, batch.get("id") if isinstance(batch, dict) else batch


def _proposal(action, rows, jobs, keys=()):
    ids = sorted(set(jobs))
    owners = sorted({name for i in ids if (name := _identity(rows.get(i, {}))[0])})
    inputs = []
    for i in ids:
        row = rows.get(i, {})
        result = row.get("result") or {}
        inputs.append([i, row.get("source"), row.get("labels"), row.get("state"), result.get("attempt"),
                       result.get("finishedAt"), _identity(row)])
    return {"action": action, "key": key([action, inputs, sorted(keys)]), "jobs": ids, "owners": owners,
            **({"keys": sorted(keys)} if keys else {})}


def proposals(root, status, *, automatic=True, looked=None):
    """Mechanical candidates only. Never reserve work, acknowledge delivery or consult a display cache. LOOKED takes what was read for
    them beside STATUS."""
    if not status:
        return []
    rows = {r["id"]: r for r in status["jobs"]}
    plans = []
    if collection_due(root, status, automatic=automatic, looked=looked):
        jobs = [i for i, row in rows.items() if _local_finish(row)]
        jobs.extend(status.get("stagedForRelease") or [])
        jobs.extend(status.get("collectedNotCommitted") or [])
        plans.append(_proposal("collect", rows, jobs))
    if not status.get("drain"):
        waiting = runnable_jobs(status, looked)
        if waiting:
            plans.append(_proposal("runner", rows, waiting))
        asks = {}
        for request in status.get("readiness") or []:
            if not request.get("unanswered"):
                continue
            wanted = sorted(request.get("wantedBy") or [])
            if wanted and all(i in rows and (rows[i].get("supersededBy")
                              or rows[i].get("priorityHeld")
                              or (rows[i].get("heldFor") or {}).get("kind") == "priority-hold"
                              or job_batch.setup_permits.held(status.get("setupPermits"), rows[i])) for i in wanted):
                continue
            asks[request["key"]] = wanted
        if asks:
            plan = _proposal("resolve", rows, [i for names in asks.values() for i in names], asks)
            plan["requests"] = hashlib.sha256(json.dumps(asks, sort_keys=True).encode()).hexdigest()
            plans.append(plan)
    return plans


def _look(status, automatic, looked):
    """What the proposals of this moment rest on that nobody can look up later. The jobs themselves are in these commits."""
    rows = {row["id"]: row for row in status["jobs"]}
    results = {job: row.get("result") or {} for job, row in rows.items()}
    ended = lambda jobs: {job: results.get(job, {}).get("status") for job in jobs or ()}
    finished = {job: results[job] for job, row in rows.items() if _local_finish(row)}
    runner = status.get("runner") or {}
    reads = runner.get("reads") or {}
    raw_notices = runner.get("notices")
    if isinstance(raw_notices, dict):
        local_notice, away_notice = raw_notices.get("local"), raw_notices.get("away")
    elif runner.get("atWork") or runner.get("pid") or runner.get("elsewhere"):
        local_notice = {"status": "unavailable"}
        away_notice = {"status": "unavailable"}
    else:
        local_notice = {"status": "no-runner"}
        away_notice = {"status": "no-runner"}
    notices = {
        "local": local_notice,
        "away": away_notice,
        "code": (reads.get("code") or {}).get("digest"),
        "level": reads.get("level"),
        "landedLevel": reads.get("landedLevel"),
        "handsOver": bool(reads.get("handsOver")),
    }
    at = looked["at"].isoformat() if "at" in looked else status.get("generatedAt")
    # The receipt search also sees heads that supply no jobs to this queue.
    # Keep the exact location from the view, without taking a second snapshot.
    other = {job: result["commit"] for job, result in results.items() if result.get("where") == "other-head"}
    return {"stopped": False, "meanwhile": [], **looked, "at": at, "automatic": automatic,
            "revs": (status.get("snapshot") or {}).get("queueHeads"), "permits": status.get("setupPermits"), "drain": status.get("drain"),
            **({"otherResults": other} if other else {}),
            "storage": status.get("storageWait"), "level": reads.get("landedLevel" if reads.get("handsOver") else "level"),
            "running": [job for job, row in rows.items() if row["state"] == "running"],
            **({"stagingHolds": sorted(held)} if (held := [i for i, row in rows.items() if row.get("stagingWorkspace")]) else {}),
            "finished": {job: [r.get("status"), r.get("finishedAt"), bool(r.get("attention") or r.get("pipelineError"))] for job, r in finished.items()},
            "away": ended(job for job, row in rows.items() if row["state"] == "finished" and job not in finished and not row.get("heldBack")),
            "uncommitted": ended(status.get("collectedNotCommitted")), "toRelease": ended(status.get("stagedForRelease")),
            "asked": status.get("collectionRequestedAt"), "refused": [job for job, row in rows.items() if row.get("lastAdmission")],
            "cannotRun": {job: why for job, row in rows.items() if (why := (row.get("plan") or {}).get("cannotRun"))},
            "builds": {job: row["builds"] for job, row in rows.items() if row.get("builds")},
            "notices": notices,
            # Finished, and left where they are. The dark run must not take them for work.
            **({"resting": resting} if (resting := ended(job for job, row in rows.items() if row.get("heldBack"))) else {})}


def require_clear_keeper(root):
    """Read-only before a new brief. Reconciliation remains a watcher's operation."""
    try:
        state = keeper_receipts.read(root)
        for action, pending in state["pending"].items():
            if pending.get("submission") or pending.get("spawning"):
                jobs = ", ".join(pending["jobs"][:3]) or "verification"
                raise Problem(f"verification keeper has an unresolved {action} for {jobs}. "
                              "Inspect sync.py writer upcoming --attention and let the watcher reconcile it before starting")
        # This advisory note can outlive a successful admission. Ask the pipeline
        # which exact files are still owed. Never remove the marker on a read.
        if (root / "verification/.state/collected-not-committed.json").is_file():
            status = queue(root)
            if not status:
                raise Problem("cannot check the previous collection before starting the brief")
            if owed := status.get("collectedNotCommitted"):
                raise Problem("verification collection still needs admission for " + ", ".join(owed[:3]) +
                              ". Let the watcher reconcile it before starting")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise Problem("cannot read the verification keeper record before starting the brief") from exc


def keeper_issues(root):
    return list(keeper_receipts.read(root)["issues"].values())


def keeper_pending(root):
    return [{k: r[k] for k in ("action", "key", "jobs", "owner", "observedAt")}
            | {"state": "uncertain", "reason": "keeper-in-flight"} for r in keeper_receipts.read(root)["pending"].values()]


def _resolve(operation, done, *, service):
    proposal = operation.proposal
    root = operation.root
    who = operation.owner
    phase = [] if service else ["--run-phase", "watcher"]
    operation.guard()
    keeper_receipts.follow(root)    # before anything is written
    result = pipeline(root, "resolve", "--json", "--by", who, *phase, "--keeper", proposal["requests"], *proposal["keys"])
    if result.returncode:
        raise Problem(f"pipeline.py resolve failed: {(result.stderr or result.stdout).strip()[-600:]}")
    report = json.loads(result.stdout)
    written, skipped = report["written"], report["skipped"]
    if skipped:
        asked = sorted({url for row in skipped for url in row.get("sources") or []})
        done["skipped"] = skipped
        done["decision"] = {
            "kind": "attention", "what": "a readiness request is unanswered: " + "; ".join(row["why"] for row in skipped),
            "note": (f"a waiting job asks for a source this machine may not fetch from ({', '.join(asked)}): tell the user which source "
                     "and which job. Allowing one is theirs alone (`python3 jobs/pipeline.py sources allow URL`, from their own "
                     "terminal). Never proceed without a decision and never add one to the settings yourself.") if asked else
                    "Inspect the request with jobs/pipeline.py status. The asking job stays waiting."}
    if not written:
        return
    paths, jobs, hashes = [], [], {}
    for row in written:
        job, request = row["job"], row["key"]
        path = layout.find_job(root, job)
        if (request not in proposal["keys"] or not path or row.get("path", str(path.relative_to(root))) != str(path.relative_to(root))
                or row["operation"] != f"verification/readiness/{request}.json" or job in jobs):
            raise Problem("resolution does not match the requested key and job")
        scope = [str(path.relative_to(root)), row["operation"]]
        if "inventory" in row:
            if sorted(_checked_files(root, row["inventory"])) != sorted(scope):
                raise Problem("resolution file inventory mismatch")
            hashes.update(row["inventory"])
        paths.extend(scope)
        jobs.append(job)
    if hashes and set(hashes) != set(paths):
        raise Problem("partial resolution inventory")
    operation.update(written=[{name: row[name] for name in ("job", "key", "wantedBy")} for row in written])
    done.update(admitted=jobs, commit=_admit_resolution(operation, written, hashes or paths, done))


def _admit_resolution(operation, rows, paths, done):
    jobs = [row["job"] for row in rows]
    title = f"Queue the resolution of {len(jobs)} readiness request(s) (verification pending)"
    asked = "; ".join(f"{row['key'][:12]} for {', '.join(row['wantedBy'])}" for row in rows if "key" in row)
    body = "Jobs: " + ", ".join(jobs) + ". Each resolves a waiting request. " + (asked + ". " if asked else "") + f"Admitted by {operation.owner}."
    tip, failure = operation.admit(paths, title, body, jobs)
    if failure:
        done["commitReported"] = failure
    return tip


def _outcome(plan, state, reason, **extra):
    return {**plan, "state": state, "reason": reason, **extra}


def _runner_active(root, status):
    runner = status.get("runner") or {}
    return bool(_saved_runner_alive(_read_watch_runner(root)) or runner.get("atWork") or (runner.get("elsewhere") or {}).get("pid"))


def _reconcile(operation, status, done):
    """Resolve lost acknowledgments only from positive external evidence."""
    pending, root = operation.pending, operation.root
    if not pending:
        return False
    if pending.get("submission"):
        tip = keeper_receipts.accepted(root, pending)
        if not tip and operation.action == "resolve" and keeper_receipts.over(root, pending) and keeper_receipts.left_here(root, pending):
            tip = _admit_resolution(operation, pending.get("written") or [{"job": job} for job in pending["effects"]], pending["paths"], done)
        if tip:
            if operation.action == "collect":
                staged = set(status.get("stagedForRelease") or [])
                if ids := sorted(staged.intersection(pending.get("release", []))):
                    operation.guard()
                    release_staged(root, ids)
                done["collected"] = pending["effects"]
            else:
                done["admitted"] = pending["effects"]
            done["commit"] = tip
            return True
        raise Problem("admission uncertain. Inspect the exact files and submission before retrying")
    if pending.get("spawning"):
        final = {row["id"] for row in status["jobs"] if row["state"] in job_batch.SETTLED or row["state"] == "running"}
        if _runner_active(root, status) or set(pending["jobs"]) <= final:
            return True
        raise Problem("runner start uncertain. Inspect the runner lock and attempts before any replacement")
    return False


def _owner_allowed(root, plan, run, service, rows):
    return _owner_refusal(root, plan, run, service, rows) is None


def _owner_refusal(root, plan, run, service, rows, seen=None):
    """Why this keeper may not act on the plan's jobs, or None. SEEN takes what this read of their owners."""
    from factory.briefs import run_record

    seen = {} if seen is None else seen
    if run and (run.read().get("verification") or "on") != "on":
        return f"{run.name} doesn't keep its own jobs"
    if service:
        if not plan["jobs"] or any(not _identity(rows.get(i, {}))[0] for i in plan["jobs"]):
            return "a job names no owner"
        records = {}
        for name in plan["owners"]:
            if not run_record.NAME.fullmatch(name):
                return f"{name} is no run"
            record = run_record.Run(root, name).read()
            seen[name] = {k: record.get(k) for k in ("name", "verification", "landed", "stopAsked", "abandoned", "memberGeneration", "queue")}
            if (record.get("verification") != "on" or record.get("landed") or record.get("stopAsked")
                    or record.get("abandoned") or record.get("name", name) != name):
                return f"{name} has ended or doesn't keep its jobs"
            owner = record.get("queue") or {}
            if entry_name := owner.get("entry"):
                entries = queue_state.read(root)["entries"]
                entry = next((e for e in entries if e["name"] == entry_name), None)
                seen[name]["entry"] = entry and {k: entry.get(k) for k in ("name", "state", "generation", "runs", "preparation")}
                if (not entry or (entry.get("generation") or 0) != record.get("memberGeneration")
                        or (name not in (entry.get("runs") or {}).values()
                            and (entry.get("preparation") or {}).get("run") != name)):
                    return f"{name} no longer belongs to {entry_name}"
                if ticket := owner.get("earlySetup"):
                    from factory.briefs import early_setup

                    # Invalidation preserves the old run name for draining.
                    # Only a matching preparation can still own delegated work.
                    prep = entry.get("preparation") or {}
                    adopted = prep.get("state") == "consumed" and (entry.get("runs") or {}).get("setup") == name
                    if (ticket.get("run") != name or not early_setup.owns(ticket, prep)
                            or (prep.get("state") not in early_setup.OPEN and not adopted)):
                        return f"the early setup of {name} is over"
            elif owner.get("earlySetup"):
                return f"the early setup of {name} names no brief"
            records[name] = record
        for job in plan["jobs"]:
            row = rows.get(job)
            record = row and records.get(_identity(row)[0])
            if not record:
                return f"{job} is no job of these runs"
            ticket = (record.get("queue") or {}).get("earlySetup")
            if ticket or job_batch.setup_permits.tagged(row):
                from factory.briefs import early_setup
                if not early_setup.owns(ticket, job_batch.setup_permits.owner(row)):
                    return f"{job} belongs to another early setup"
    return None


def delegated(root, plan, rows, status, looked=None):
    """Split independent jobs. Every consumer of one resolution key must qualify. LOOKED takes the owners read and each refusal."""
    action, looked = plan["action"], {"owners": {}, "refused": {}} if looked is None else looked
    allowed = set()
    for i in plan["jobs"]:
        if why := _owner_refusal(root, _proposal(action, rows, [i]), None, True, rows, looked["owners"]):
            looked["refused"][i] = why
        else:
            allowed.add(i)
    if not allowed or len(allowed) == len(plan["jobs"]):
        return plan if allowed else None
    if action == "resolve":
        asks = {r["key"]: sorted(r["wantedBy"]) for r in status["readiness"]
                if r["key"] in plan["keys"] and r["wantedBy"] and set(r["wantedBy"]) <= allowed}
        if not asks:
            return None
        scoped = _proposal(action, rows, [job for group in asks.values() for job in group], asks)
        scoped["requests"] = hashlib.sha256(json.dumps(asks, sort_keys=True).encode()).hexdigest()
        return scoped
    if action == "collect":
        # An out-of-scope urgent finish cannot pull ordinary successes forward,
        # while waiting dependents and active sibling jobs stay visible.
        selected = {**status, "jobs": [row for row in rows.values() if not _local_finish(row) or row["id"] in allowed]}
        for field in ("stagedForRelease", "collectedNotCommitted"):
            selected[field] = sorted(allowed.intersection(status.get(field) or []))
        if batch_settling(selected) and not closing_phase(root, selected["jobs"]):
            return None
    return _proposal(action, rows, allowed)


def _perform(operation, status, *, run, service):
    action = operation.action
    done = {}
    if _reconcile(operation, status, done):
        reason = "receipt-recovered"
    else:
        operation.begin()
        if action == "collect":
            collector = operation.owner if service else "the shared verification keeper"
            said, ids, failure = commit_collection(operation.root, f"Collected by {collector}.", operation=operation)
            if ids:
                done["collected"] = ids
            if said.get("admitted"):
                done["commit"] = said["admitted"]
            if failure:
                done["commitReported"] = failure
            if failed := [h for h in said.get("hooks", []) if h.get("exitCode")]:
                done["hooks"] = failed
            reason = "collected" if ids else "release-checked"
        elif action == "resolve":
            _resolve(operation, done, service=service)
            reason = "admitted" if done.get("admitted") else "no-resolution"
        else:
            if started := ensure_runner(operation.root, status, run=run, operation=operation):
                done["runner"] = started
            reason = ("runner-scope" if operation.pending.get("scopedRunner") else
                      "runner-started" if done else "runner-present")
    return done, reason


ERROR_FIELDS = {"collect": "collectionError", "resolve": "resolutionError", "runner": "runnerError", "view": "queueError"}
ERRORS = (OSError, Problem, ValueError, KeyError, TypeError, subprocess.SubprocessError, queue_state.Problem)


def _handle(root, operation, status, service, run):
    plan, action = operation.proposal, operation.action
    issues = []
    try:
        done, reason = _perform(operation, status, run=run, service=service)
        if done.get("skipped"):
            for row in done["skipped"]:
                issues.append(_outcome(plan, "blocked", "source-required" if row.get("sources") else "resolution-skipped",
                                       detailDigest=key(row)))
        for name, code in (("hooks", "hook-failed"), ("commitReported", "committed-check-failed")):
            if done.get(name):
                issues.append(_outcome(plan, "failed", code, detailDigest=key(done[name])))
        state = {"no-resolution": "attempted", "runner-scope": "deferred"}.get(reason, "confirmed")
        outcome = _outcome(plan, state, reason)
        if done.get("collected"):
            _mail(operation.state, status, done["collected"], run)
            if done.get("commit") and not issues:
                try:
                    _retire_marker(operation, status, done["commit"])
                except ERRORS:
                    # Advisory only. A later collect can recheck the marker.
                    pass
        operation.state["pending"].pop(action, None)
    except ERRORS as exc:
        done = {ERROR_FIELDS[action]: str(exc)}
        uncertain = operation.pending and (operation.pending.get("submission") or operation.pending.get("spawning"))
        if not uncertain:
            operation.state["pending"].pop(action, None)
        outcome = _outcome(plan, "uncertain" if uncertain else "failed", action + "-failed", detailDigest=key(str(exc)))
        issues.append(outcome)
    if not service:
        from factory.landing import writer_maintenance
        writer_maintenance.observed(root, plan, outcome)
    fresh = keeper_receipts.observe(root, operation.state, action, issues, audience=not service)
    if issues and not fresh and not service:
        for field in (ERROR_FIELDS[action], "skipped", "decision", "hooks", "commitReported"):
            # tend() suppresses repeated alerts itself. Losing the condition
            # here would clear collectFailed and drain undelivered service mail.
            if not (run and field == "collectionError"):
                done.pop(field, None)
    return done, [outcome, *[i for i in issues if i is not outcome]]


def _mail(state, status, jobs, run):
    rows = {row["id"]: row for row in status["jobs"]}
    for ident in jobs:
        owner, batch = _identity(rows.get(ident, {}))
        if owner and (not run or owner != run.name):
            address = state["mail"].setdefault(owner, {})
            address[ident] = batch


def _retire_marker(operation, status, tip):
    """After accepted inventory and release, remove only a wholly acknowledged note."""
    root, pending = operation.root, operation.pending
    spool = root / "verification/.state"
    path = spool / "collected-not-committed.json"
    if (not pending or not pending.get("canonical") or not path.is_file() or path.resolve() != path
            or (status.get("snapshot") or {}).get("stateDir") != str(spool)):
        return
    # Direct collectors use this lock too. Another pass might have replaced
    # the note or staged a different attempt while the keeper was committing.
    with job_batch.immutable.publication_lock(spool):
        jobs = json.loads(path.read_bytes())
        if (not isinstance(jobs, list) or not jobs or not all(job_batch.immutable.safe(j) for j in jobs)
                or not set(jobs) <= set(pending["effects"])):
            return
        files = {}
        for job in jobs:
            folder = layout.find_result(root, job)
            if not folder or (spool / "results" / job / "result.json").exists():
                return
            receipt = folder / "result.json"
            name = receipt.relative_to(root).as_posix()
            if name not in pending["paths"] or receipt.resolve() != receipt:
                return
            raw = receipt.read_bytes()
            if json.loads(raw)["id"] != job:
                return
            files[name] = hashlib.sha256(raw).hexdigest()
        if keeper_receipts.admitted_files(root, files, accepted_at=tip):
            operation.guard()
            path.unlink()


def _setup_mail_candidates(root, state, status):
    """Identify setup mail that matches an accepted handoff without taking locks or reading receipts."""
    from factory.briefs import early_setup

    if (state["pending"] or state["issues"] or state.get("notices") or status.get("collectedNotCommitted")
            or status.get("stagedForRelease")):
        return []
    candidates = []
    for entry in queue_state.read(root)["entries"]:
        prep = entry.get("preparation") or {}
        owner = prep.get("run")
        mail = state["mail"].get(owner)
        if (not mail or prep.get("state") not in ("ready", "consumed") or prep.get("attention")
                or prep.get("draining") or prep.get("jobs") or not prep.get("readyAt")):
            continue
        # Reconstruct the same attempt roster as HostBudget.jobs at acceptance.
        rows = {r["id"]: r for r in status["jobs"] if (r.get("labels") or {}).get("proof-producer") == [owner]
                and r.get("attempts") and not r.get("supersededBy")}
        attempts = {job: r["attempts"] for job, r in rows.items()}
        if (prep.get("receipt") or {}).get("attempts") != queue_state.digest(attempts):
            continue
        permit = early_setup.permit(prep)
        for job, batch in mail.items():
            row = rows.get(job)
            summary = row.get("result") if row else None
            if (not row or not batch or row["state"] != "collected" or job_batch.setup_permits.owner(row) != permit
                    or not isinstance(summary, dict) or summary.get("status") != "passed" or summary.get("attention")
                    or _identity(row) != (owner, batch) or not job_batch.immutable.safe(job)):
                continue
            candidates.append((owner, batch, permit, job, row))
    return candidates


def _accepted_setup_mail(root, state, status):
    """Only a watcher's accepted handoff covers unreported successful setup attempts."""
    matched, files = {}, {}
    for owner, batch, permit, job, row in _setup_mail_candidates(root, state, status):
        folder = layout.find_result(root, job)
        if not folder:
            continue
        receipt = folder / "result.json"
        if receipt.resolve() != receipt:
            continue
        try:
            raw = receipt.read_bytes()
            result = json.loads(raw)
            spec = result["job"]["spec"]
            recorded, collected = result["attempt"], result["collected"]
            attempt = row["attempts"][-1]
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            continue  # Retain this notice without delaying independent receipts.
        if (not all(isinstance(v, dict) for v in (spec, recorded, collected, attempt))
                or result.get("id") != job or spec.get("id") != job
                or not isinstance(spec.get("submitted") or {}, dict)
                or job_batch.setup_permits.owner(spec) != permit or _identity(spec) != (owner, batch)
                or attempt.get("state") != "finished" or attempt.get("status") != "passed"
                or result.get("status") != "passed" or result.get("attention") or collected.get("conflicts")
                or not isinstance(recorded.get("id"), str) or not recorded["id"]
                or type(recorded.get("number")) is not int or recorded["number"] < 1
                or type(attempt.get("number")) is not int
                or recorded["id"] != attempt.get("id") or recorded["number"] != attempt["number"]):
            continue
        files[receipt.relative_to(root).as_posix()] = hashlib.sha256(raw).hexdigest()
        matched.setdefault(owner, []).append(job)
    return matched if files and keeper_receipts.admitted_files(root, files) else {}


def keep(root, *, run=None, automatic=True, service=False, authorize=None, actions=None, status=None):
    """One mechanical pass under the default workspace lock. Only watchers consume notices."""
    actions = set(("collect", "resolve", "runner") if actions is None else actions)
    report = {"outcomes": []}
    if service and authorize is None:
        raise Problem("service execution requires a current verification grant")
    if (root / ".jj").exists() and queue_state.watcher_root(root) != root.resolve():
        raise Problem("verification keeper operations require the default workspace")
    status = status or queue(root)
    plans = proposals(root, status, automatic=automatic)
    active = {p["action"] for p in plans}.intersection(actions)
    state = keeper_receipts.read(root)
    watcher_collects = not service and "collect" in actions
    retirable_mail = False
    if status and not active and watcher_collects and state["mail"]:
        try:
            retirable_mail = bool(_setup_mail_candidates(root, state, status))
        except ERRORS:
            retirable_mail = False
    if status and not active and not (state["issues"] or state["pending"] or state.get("notices") or
                                       (watcher_collects and run and state["mail"].get(run.name)) or retirable_mail):
        return report
    waiting = time.monotonic()
    with writer(root):
        locked = time.monotonic()
        state = keeper_receipts.read(root)
        if not status or active or state["pending"]:
            status = queue(root)
        if not status:
            plan = _proposal("view", {}, [])
            issue = _outcome(plan, "failed", "pipeline-unavailable")
            report["outcomes"].append(issue)
            if keeper_receipts.observe(root, state, "view", [issue], audience=not service) or run:
                report["queueError"] = "Verification queue unavailable. Inspect jobs/pipeline.py status."
            return report
        keeper_receipts.observe(root, state, "view", [], audience=False)
        notices = state.get("notices") if not service and (not run or "collect" in actions) else None
        if notices:
            # Suppress a duplicate alert during this pass. Keep the original
            # notice durable until the watcher can receive the whole report.
            for token in notices.keys() & state["issues"].keys():
                state["issues"][token]["reported"] = True
        rows = {row["id"]: row for row in status["jobs"]}
        beside = {}
        plans = {p["action"]: p for p in proposals(root, status, automatic=automatic, looked=beside)}
        refresh = False
        for action in (("collect", "resolve", "runner") if service else ("collect", "runner", "resolve")):
            if action not in actions:
                continue
            if refresh and (action in plans or action in state["pending"] or
                            action == "runner" and report.get("admitted")):
                # A long collection or a resolution commit may have changed
                # drain, attempt, requester or the live runner.
                status = queue(root)
                if not status:
                    issue = _outcome(_proposal("view", {}, []), "failed", "pipeline-unavailable")
                    report["outcomes"].append(issue)
                    if keeper_receipts.observe(root, state, "view", [issue], audience=not service) or run:
                        report["queueError"] = "Verification queue unavailable. Inspect jobs/pipeline.py status."
                    break
                rows = {row["id"]: row for row in status["jobs"]}
                beside = {}
                plans = {p["action"]: p for p in proposals(root, status, automatic=automatic, looked=beside)}
                refresh = False
            plan = plans.get(action)
            pending = state["pending"].get(action)
            if keeper_receipts.on_the_line(root, pending) or action == "collect" and keeper_receipts.over(root, pending):
                # Another commit has brought its files, or nothing of it has landed and its jobs are chosen anew. A resolution that
                # hasn't landed stays, because the pipeline writes no second one beside it: _reconcile asks for the same files again.
                del state["pending"][action]
                pending = None
                keeper_receipts.save(root, state)
                keeper_receipts.observe(root, state, action, [], audience=False)
            reconciling = bool(pending and (pending.get("submission") or pending.get("spawning")))
            if reconciling:
                # Reconcile before taking a new selection. Never authorize a
                # new effect using an abandoned owner's plan.
                plan = {k: pending[k] for k in ("action", "key", "jobs", "owners", "keys", "requests") if k in pending}
            elif pending and not plan:
                state["pending"].pop(action, None)
                keeper_receipts.save(root, state)
            if not plan:
                if action == "resolve" and not status.get("drain"):
                    keeper_receipts.observe(root, state, action, [], audience=False)
                continue

            looked = {"proposal": plan, "service": service, "again": reconciling, "owners": {}, "refused": {}}

            def kept(jobs):
                folder, about = decided.folder(root), f"{action} for {run.name if run else 'the queue'}"
                with decided.recording(folder, "keeper/act", about):
                    looked["look"] = _look(status, automatic, beside)
                    others = {p["action"]: p.get("keys") or p["jobs"] for p in plans.values() if p["action"] != action}
                    decided.save(folder, "keeper/act", about, looked, {"act": sorted(jobs), "others": others})

            if service and not reconciling:
                scoped = delegated(root, plan, rows, status, looked)
                if scoped != plan:
                    excluded = set(plan["jobs"]) - set(scoped["jobs"] if scoped else ())
                    report["outcomes"].append(_outcome(_proposal(action, rows, excluded), "deferred", "outside-grant"))
                    if not scoped:
                        kept([])
                        continue
                    plan = scoped

            def guard():
                if not _owner_allowed(root, plan, run, service, rows) or (service and not authorize(plan)):
                    raise Problem("keeper authority changed")

            why = _owner_refusal(root, plan, run, service, rows, looked["owners"]) or ("outside the grant" if service and not authorize(plan) else None)
            looked["refused"].update({"all": why} if why else {})
            kept([] if why else plan["jobs"])
            if why:
                report["outcomes"].append(_outcome(plan, "deferred", "outside-grant"))
                continue
            owner = ("the maintenance service" if service else f"the watcher of the {run.name} run" if run
                     else "the queue watcher (`brief_queue.py watch`)")
            operation = keeper_receipts.Operation(root, state, plan, owner, guard)
            refresh = True
            began = time.monotonic()
            done, outcomes = _handle(root, operation, status, service, run)
            outcomes[0]["seconds"] = {"lockWait": locked - waiting, "decision": began - locked,
                                      "effect": time.monotonic() - began}
            keeper_receipts.save(root, state)
            report["outcomes"].extend(outcomes)
            report.update(done)
        # collect(run) raises on these errors, whereas queue watch returns its
        # report including any notices. Acknowledge only what will be returned.
        if run and "collect" in actions and state["pending"].get("collect", {}).get("submission"):
            report.setdefault("collectionError", "collection admission is still unconfirmed, awaiting keeper reconciliation")
        if run and (report.get("collectionError") or report.get("queueError")):
            return report
        mail = state["mail"].pop(run.name, {}) if run and "collect" in actions else {}
        retired = {}
        if watcher_collects and state["mail"] and not (report.get("queueError") or report.get("collectionError")):
            try:
                retired = _accepted_setup_mail(root, state, status)
            except ERRORS:
                pass  # Without complete handoff evidence the owner's mail stays.
            for owner, jobs in retired.items():
                for job in jobs:
                    del state["mail"][owner][job]
                if not state["mail"][owner]:
                    del state["mail"][owner]
        if notices or mail or retired:
            if notices:
                report["keeperIssues"] = list(state.pop("notices").values())
            if mail:
                report["collected"] = sorted(set(report.get("collected", [])) | set(mail))
            keeper_receipts.save(root, state)
    return report


def tend_watch(root: Path) -> dict | None:
    """Only watcher-facing transitions escape the mechanical pass."""
    if not pipeline_path(root).is_file():
        return None
    done = keep(root)
    done.pop("outcomes")
    done.pop("commit", None)
    return done or None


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
                        "--only $(python3 jobs/pipeline.py commit-paths)`"
                        if got["attention"] else "say what came back in a line: every job passed"}
    batch, mover = setup_wait(run, first)
    if batch and mover != "jobs" and run.read().get("setupBatchSaid") != batch:
        from factory.briefs import single_run

        run.update(setupBatchSaid=batch)
        if mover == "watcher":
            return {"kind": "attention", "setupBatch": batch, "what": "Setup has held or missing jobs.",
                    "note": "Inspect jobs/pipeline.py status before continuing the setup."}
        return {"kind": "setup-jobs-settled", **batch, "note": single_run.jobs_next(run, batch, [], [])}
    if (cases := transfer_cases(run)) is not None:
        return {**cases, **({"started": early} if early else {})}
    return None


def tend(run: Run, *, drain=False) -> dict | None:
    """Run the mechanical pass and the watcher's separate dispatch and delivery duties."""
    try:
        got = collect(run, automatic=not drain)
    except Problem as e:
        if run.read().get("collectFailed") == str(e):
            return None  # said once; the next look tries again
        run.update(collectFailed=str(e))
        return {"kind": "attention", "what": f"the results that are back could not be collected: {e}",
                "note": "read why and put it right if it is small (the run-verification skill's step 3); else tell the user"}
    run.update(collectFailed=None)
    # Runner and admission share the same recovery and permission checks as queue watch.
    first = queue(run.root)
    work = keep(run.root, run=run, actions=("runner", "resolve"), status=first) if first else {}
    early = work.get("runner")
    if got and work:
        got.update({k: v for k, v in work.items() if k not in ("outcomes", "runner", "commit")})
    if not got and (problem := work.get("resolutionError") or work.get("runnerError") or work.get("queueError")):
        return {"kind": "attention", "what": problem, "note": "Inspect jobs/pipeline.py status before retrying."}
    if not got and work.get("decision"):
        decision = work["decision"]
        if early:
            decision.update(started=early, note=decision["note"] + ". Meanwhile: " + early["note"])
        if work.get("admitted"):
            decision.update(admitted=work["admitted"])
        return decision
    if not got and work.get("admitted"):
        return {"kind": "resolution", "jobs": work["admitted"], "commit": work["commit"],
                **({"started": early} if early else {}),
                **({"commitReported": work["commitReported"]} if work.get("commitReported") else {}),
                "note": "Readiness jobs admitted. Waiting jobs resume once a receipt is available."}
    if completed := completed_work(run, got, early, first):
        return completed
    if early or not first:
        return early
    # Ordinary foreground runs still need an independent look at opted-in
    # setup owners. A setup poll cannot finish the foreground agent.
    from factory.briefs import early_setup
    if (run.root / queue_state.QUEUE).is_file() and early_setup.relevant(queue_state.read(run.root)):
        from factory.briefs import brief_queue
        from factory.briefs import early_dispatch
        if events := early_dispatch.poll(brief_queue, run.root):
            return {"kind": "preparation", "preparations": events}
    return None
