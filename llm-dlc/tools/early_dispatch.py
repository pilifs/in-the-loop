"""Advance only the private setup of ordinary briefs, one reservation per watcher look."""
from __future__ import annotations

import contextlib
import copy
import hashlib
import json
import re
import subprocess
import uuid

import brief_artifacts
import brief_records
import durable_brief
import early_setup as early
import families
import git_objects
import machine_budget
import proof_line
import queue_state as store
import run_common
import run_record
import session_record
from queue_settings import Problem, effective, resolved

ERRORS = (Problem, OSError, ValueError, run_record.Problem, run_common.Problem)


class _QueueReadFailure:
    """A failed queue read is retried on the next poll without blocking or dropping the permit."""

    def __init__(self, error):
        self.error = error


def _entry(data, name):
    return next((e for e in store.everywhere(data) if e["name"] == name), None)


def _ready_files(folder, base, head, budget):
    """Reopen readiness keys in setup records contributed by this private head."""
    if not (folder / ".jj").exists():
        return {}
    files = git_objects.git(folder, "diff", "--diff-filter=ACMR", "--name-only", "--no-renames", "-z", base, head, "--", "verification/setups")
    if files.returncode:
        raise Problem("could not inspect the private setup inputs")
    receipts = {}
    resolved_folder = folder.resolve()
    for name in files.stdout.decode().split("\0"):
        if not name.endswith("/setup-record.json"):
            continue
        path = folder / name
        if path.is_symlink() or not path.resolve().is_relative_to(resolved_folder) or not path.is_file():
            raise Problem(f"invalid setup record {name}")
        record = json.loads(path.read_bytes())
        if not isinstance(record, dict) or not isinstance(record.get("ready"), list):
            raise Problem(f"invalid setup record {name}")
        for task in record["ready"]:
            if not isinstance(task, dict):
                raise Problem(f"invalid readiness task in {name}")
            if not task.get("bundle"):
                continue  # e.g. a tool supplied directly by the pinned lock
            key = task.get("key")
            if not isinstance(key, str) or not re.fullmatch("[0-9a-f]{64}", key):
                raise Problem("invalid readiness key in setup record")
            if key not in receipts:
                store_ = budget.store
                check = store_.check(key, folder)
                receipt = store_.receipt(key) or store_.published_receipt(key, folder)
                if check["state"] != "satisfied" or not receipt:
                    raise Problem(f"setup input {key[:12]} is no longer available")
                receipts[key] = (receipt.get("bundle") or {}).get("digest")
            if receipts[key] != task["bundle"]:
                raise Problem(f"setup bundle changed for {key[:12]}")
    return receipts


def _receipt(api, root, entry, p, budget):
    """Match the ended controller, private revision, setup page and collector observations."""
    run = p["run"]
    record = api.single_run.Run(root, run)
    info = record.read()
    if ((info.get("queue") or {}).get("earlySetup") != early.permit(p)
            or info.get("workspace") != p["workspace"] or not info.get("session")):
        raise Problem("the setup controller does not own this preparation")
    end = api.run_end(root, run)
    if (api.run_state(root, run) != "stopped" or not end.get("ended") or end["status"] != 0
            or end.get("stopAsked") or end.get("signIn")):
        raise Problem("setup needs a successful, stopped leg")
    if owed := api.single_run.unfinished_setup(record):
        raise Problem(owed["owed"]["why"])
    folder = record.folder
    heads = api._review_parents(folder)
    if not heads or heads[0] == run_common.JJ_ROOT_COMMIT:
        raise Problem("the private setup workspace has no valid parent commit")
    setup = info.get("setup") or {}
    page = setup.get("record")
    if not page or page != api.single_run.setup_record(entry["copy"]):
        raise Problem("missing or mismatched setup record path")
    raw = api.landed_bytes(folder, page, heads[0])
    if not raw or raw != (folder / page).read_bytes() or run_record.record_state(raw.decode())[0] != "written":
        raise Problem("the private setup record must be complete and committed")
    try:
        jobs = budget.jobs(run, end["ended"])
    except ERRORS as exc:
        raise machine_budget.QueueReadError(str(exc)) from None
    if jobs is None:
        raise machine_budget.QueueReadError("job observations unavailable")
    if jobs.get("outstanding"):
        raise Problem("setup still has outstanding jobs or unavailable receipts")
    if p.get("withheldDecisions"):
        import preparation_withheld
        jobs = preparation_withheld.current(root, folder, heads[0], p, budget, jobs)
    if jobs.get("stuck"):
        raise Problem(f"resolve the blocked setup jobs first: {jobs['stuck'][:3]}")
    if jobs.get("returnedSince"):
        raise Problem("continue the same setup to consider the returned jobs")
    assets = (entry.get("durableBrief") or {}).get("artifacts")
    brief_artifacts.check(folder, assets)
    from preparation_upgrade import evidence_base
    ready = _ready_files(folder, evidence_base(root, p, heads[0]), heads[0], budget)
    return {**({"withheld": jobs["withheld"]} if jobs.get("withheld") else {}),
            "bundles": store.digest(ready), "head": heads[0], "legs": end["legs"], "page": hashlib.sha256(raw).hexdigest(),
            "attempts": store.digest(jobs.get("attempts", {})), "session": info["session"]}


def _unresolved(root, run):
    from writer_workspace import configured
    if authority := configured(root):
        with authority.ledger() as ledger:
            command = ledger.selected("run/" + run)["command"]
            if command:
                return ledger.command(command)["state"] in ("launching", "launch_unknown", "started")
    return False


def _observed(api, root, entry, budget, observations=None, *, data=None):
    p = entry["preparation"]
    run = p["run"]
    state = api.run_state(root, run)
    if p.get("draining"):
        if state != "running" and not _unresolved(root, run):
            budget.release(run)
            early.change(entry, p["state"], draining=False)
        return
    if p["state"] not in early.BUSY:
        return
    if state == "none":
        if _unresolved(root, run):
            early.change(entry, "reserved", attention="reconcile the ambiguous writer launch")
            return
        budget.release(run)
        if p["state"] == "reserved":
            # The early poll lock covers launch. Only an interrupted poll can
            # leave a reservation with no matching controller for the next look.
            raise Problem("interrupted reservation without a controller. Reconcile the launch before retry")
        raise Problem("setup controller is missing")
    info = api.single_run.Run(root, run).read()
    if ((info.get("queue") or {}).get("earlySetup") != early.permit(p)
            or info.get("workspace") != p["workspace"]):
        raise Problem("different setup owner at the reserved run name")
    if p["state"] == "reserved" and data is not None and info.get("session"):
        # The first leg may already have ended while the watcher was down.
        s = effective(data, entry)
        session_record.note(data, info["session"], client=s.get("setupClient", api.single_run.SETUP_CLIENT),
                            kind=s["kind"], entry=entry["name"], phase="setup", run=run,
                            at=p["started"], workspace=p["workspace"])
    if state == "running":
        early.change(entry, "running", jobs=[], attention=None, queueReadRetry=None)
        return
    end = api.run_end(root, run)
    if end.get("status") is None or not end.get("ended"):
        if _unresolved(root, run):
            early.change(entry, "reserved", attention="reconcile the ambiguous writer launch")
            return
        budget.release(run)
        raise Problem("controller stopped without a confirmed exit")
    budget.release(run)
    if end.get("signIn") or end.get("stopAsked") or end["status"]:
        raise Problem(end.get("signIn") or "setup stopped. Inspect the run before retrying")
    if observations is None:
        try:
            jobs = budget.jobs(run, end["ended"])
        except ERRORS as exc:
            jobs = _QueueReadFailure(exc)
        else:
            if jobs is None:
                jobs = _QueueReadFailure("job observations unavailable")
    else:
        key = (run, end["ended"])
        if key not in observations:
            return  # The leg ended during the look. Observe it outside the lock next time.
        jobs = observations[key]
    if isinstance(jobs, _QueueReadFailure):
        keep = p["state"] if p["state"] in ("waiting", "stopped") else "waiting"
        why = run_common.portable(str(jobs.error), root)[:300]
        early.change(entry, keep, jobs=list(p.get("jobs") or []),
                     attention=f"retrying job queue read: {why}", queueReadRetry=True)
        return
    if p.get("withheldDecisions"):
        import preparation_withheld
        folder = api.single_run.Run(root, run).folder
        head, = run_common.working_parents(folder)
        jobs = preparation_withheld.current(root, folder, head, p, budget, jobs)
    if jobs.get("stuck"):
        early.change(entry, "waiting", jobs=jobs.get("outstanding", []),
                     attention=f"inspect held or blocked jobs: {jobs['stuck'][:3]}", queueReadRetry=None)
    elif jobs.get("outstanding"):
        early.change(entry, "waiting", jobs=jobs["outstanding"], attention=None, queueReadRetry=None)
    else:
        more = jobs.get("returnedSince") or api.single_run.unfinished_setup(api.single_run.Run(root, run))
        attention = f"single_run.py start {run}" if more else f"brief_queue.py next --finished {run}"
        early.change(entry, "stopped", jobs=[], attention=attention, legs=end["legs"], queueReadRetry=None)


def _run_name(name, generation):
    stem = re.sub(r"[^a-z0-9-]+", "-", name.lower()).strip("-")[:28].rstrip("-") or "brief"
    return f"prep-{stem}-{generation[:12]}"


def _sessions(api, root, data):
    """The queue's phases with a session at work now."""
    return [{"name": e["name"], "stage": stage, "active": True, "case": e.get("project") or f"brief/{e['name']}"}
            for e in data["entries"] if e["state"] not in ("done", "removed")
            for stage, run in e.get("runs", {}).items()
            if stage in ("generate", "setup", "domain") and f"{stage}-land" not in e.get("done", [])
            and api.run_state(root, run) == "running"]


def _reserve(api, root, data, e, budget):
    """Reserve the real host and charge the existing model budget before any paid start."""
    settings = effective(data, e)
    policy = proof_line.configured(data.get("assembly") or {})
    live = _sessions(api, root, data)
    for owner in store.everywhere(data):
        if early.occupies_slot(owner) and not owner["runs"].get("setup"):
            live.append({"stage": "setup", "case": "early/" + owner["name"], "active": True})
    spare = not any(r["stage"] == "domain" for r in live)
    if policy["mode"] != "pipeline" or len(live) >= policy["sessions"] - int(spare):
        return "reserve capacity for the foreground"
    try:
        input_digest = early.inputs(root, data, e)
        revision = api.line(root)
        if (not revision or revision == run_common.JJ_ROOT_COMMIT
                or not re.fullmatch(r"[0-9a-f]{40}", revision)
                or api.landed_bytes(root, e["copy"], revision) != (root / e["copy"]).read_bytes()):
            return "wait for the committed brief"
    except (OSError, ValueError, Problem):
        return "wait for the committed brief"
    ledger = store.assembly_ledger(data)
    proof_line.settle_spend(ledger, budget, policy)
    candidate = {"case": "early/" + e["name"], "stage": "setup", "age": 0, "opens": True, "batch": e["name"]}
    chosen, why = proof_line.choose([*live, candidate], policy, ledger,
        usage=lambda row=None: proof_line.scope_usage(ledger, policy, (row or {}).get("batch"), api.epoch()),
        in_flight=len(proof_line.cases_in_flight(data)) + len(early.summary(data)["ahead"]))
    if not chosen:
        return why
    previous = e.get("preparation") or {}
    prior = list(previous.get("prior", []))
    if previous:
        prior.append({k: v for k, v in previous.items() if k != "prior"})
    grant = early.held_selection(data, e)
    if grant and grant["input"] != input_digest:
        return "held setup inputs changed"
    generation = grant["generation"] if grant else uuid.uuid4().hex
    run = _run_name(e["name"], generation)
    p = {"generation": generation, "run": run, "family": families.key_of(e),
         "workspace": early.PREFIX + generation, "state": "reserved", "started": api.now(),
         "base": revision, "input": input_digest, "attempt": len(prior)+1,
         "settings": {k: settings[k] for k in ("setup", "setupClient", "setupEffort")}, "prior": prior}
    if previous:
        preserve(root, previous["run"])
    if api.run_state(root, run) != "none":
        raise Problem("setup run name already in use")
    budget.configure(policy)
    if why := budget.reserve(run, "setup", policy, leave_for_domain=spare):
        return why
    proof_line.charge_admission(ledger, policy, run, None, "setup", batch=e["name"], at=p["started"],
                               epoch=api.epoch(), family=p["family"], turn=(data.get("families") or {}).get("epoch"))
    store.update_entry(e, preparation=p)
    return None


def _block(entry, reason):
    early.change(entry, "blocked", reason=str(reason)[:500], blockedAt=store.audit_time(),
                 attention=None, queueReadRetry=None)


def preserve(root, run):
    import recording_archive
    try:
        recording_archive.preserve_run(root, run)
    except recording_archive.ERRORS as exc:
        raise Problem(f"preserve the ITL snapshot for {run} before retiring its workspace") from exc


def _close(data, run, budget):
    """Reprice just this phase. Preserve the reservation for missing or incomplete reports."""
    ledger = store.assembly_ledger(data)
    phase = proof_line.phases_of(ledger).get(run)
    if phase and phase.get("open"):
        phase["open"] = False
        observed = {"phases": {run: phase}}
        proof_line.settle_spend(observed, budget)
        ledger["charges"][run] = observed["charges"][run]


def _publish(api, root):
    # Never overwrite an intervening park, hold or amendment with a look's old snapshot.
    with api.queue_lock(root, "publishing the current setup permits"):
        api.write_gate(root, api.read(root))


def _observe_jobs(api, root, snapshot, budget):
    """Keep the potentially expensive pipeline view outside the handover lock."""
    by_end = {}
    for entry in store.everywhere(snapshot):
        p = entry.get("preparation") or {}
        if p.get("state") not in early.BUSY or api.run_state(root, p["run"]) != "stopped":
            continue
        run = p["run"]
        if ended := api.run_end(root, run).get("ended"):
            try:
                jobs = budget.jobs(run, ended)
            except ERRORS as exc:
                by_end[run, ended] = _QueueReadFailure(exc)
            else:
                by_end[run, ended] = _QueueReadFailure("job observations unavailable") if jobs is None else jobs
    return by_end


def _look(api, root, budget, observations=None):
    work = api.Working(root)
    data = work.data
    early.reconcile(root, data)
    events = []
    for e in store.everywhere(data):
        p = e.get("preparation")
        if not p or "setup-start" in e.get("done", []):
            continue
        old = _entry(work.base, e["name"])["preparation"]
        if e is early.head(data) and p["state"] in early.OPEN and not p.get("foregroundAt"):
            early.change(e, p["state"], foregroundAt=api.now())
        if p["state"] in early.BUSY or p.get("draining"):
            try:
                _observed(api, root, e, budget, observations, data=data)
            except ERRORS as exc:
                _block(e, exc)
        p = e["preparation"]
        if p["state"] in ("blocked", "stale", "cancelled") and not p.get("draining"):
            _close(data, p["run"], budget)
        if old != e["preparation"]:
            events.append({"name": e["name"], **early.status(e)})
    if work.base != data:
        # A concurrent suspension, cancellation or input change wins over a late observation.
        work.save(copy.deepcopy(work.base), admission=data)
        if work.base != data:
            _publish(api, root)
            return [], None
    _publish(api, root)
    for e in data["entries"]:
        if early.eligible(data, e):
            continue
        proposed = copy.deepcopy(data)
        candidate = _entry(proposed, e["name"])
        why = _reserve(api, root, proposed, candidate, budget)
        if why:
            if why == "wait for the committed brief":
                continue
            return events, None
        p = candidate["preparation"]
        saved = False
        try:
            work.save(admission=proposed)
            saved = work.data == proposed
        finally:
            if not saved:
                budget.release(p["run"])
        if saved:
            _publish(api, root)
            return events, candidate
        break
    return events, None


def _launch(api, root, candidate, budget):
    p = candidate["preparation"]
    run = p["run"]
    data = api.read(root)
    entry = _entry(data, candidate["name"])
    args = early.permit(p)
    try:
        if why := early.launch_refusal(root, data, entry, run, args, p["workspace"]):
            raise Problem(why)
        s, origin = resolved(data, entry)
        ran = api.ran_with(entry, s, s, origin, "setup")
        ran["earlySetup"] = args
        out = api.launch_setup(root, entry, s, run, ["--workspace", p["workspace"], "--memory", s["memory"],
            "--cycles", s["cycles"], "--start-revision", p["base"], "--queue-record", json.dumps(ran, sort_keys=True)])
        if not out.get("session"):
            raise Problem("setup launch needs controller reconciliation")
    except ERRORS as exc:
        # A transport failure can follow a successful launch. Keep its exact
        # reservation until the next look can recover the controller or writer intent.
        ambiguous = api.run_state(root, run) == "running" or _unresolved(root, run)
        if not ambiguous:
            budget.release(run)
        with api.locked(root) as current:
            e = _entry(current, candidate["name"])
            if e and e.get("preparation", {}).get("run") == run and e["preparation"]["state"] == "reserved":
                if ambiguous:
                    early.change(e, "reserved", attention="reconcile the ambiguous writer launch")
                else:
                    _block(e, exc)
                    _close(current, run, budget)
        return {"run": run, "blocked": str(exc)}
    with api.locked(root) as current:
        e = _entry(current, candidate["name"])
        if e and e.get("preparation", {}).get("run") == run and e["preparation"]["state"] == "reserved":
            early.change(e, "running", jobs=[], attention=None)
            session_record.note(current, out["session"], client=s.get("setupClient", api.single_run.SETUP_CLIENT),
                                kind=s["kind"], entry=e["name"], phase="setup", run=run,
                                at=p["started"], workspace=p["workspace"])
    return {"started": run, "name": candidate["name"], "workspace": p["workspace"], "phase": "setup"}


def poll(api, root):
    """Nonblocking when the watcher is landing. No global handover lock during workspace creation."""
    try:
        snapshot = api.read(root)
        if not early.relevant(snapshot):
            return []
        with api.locks.held((root / store.QUEUE).with_suffix(".preparation.lock"), name="advance setup",
                            by=api.who(), what="watching setup", wait=0):
            api.person_or_watcher("preparing a future brief")
            if api.watcher_root(root) != root.resolve() or api.conflict_refusal(root, "preparation"):
                return []
            budget = proof_line.HostBudget(root)
            observations = _observe_jobs(api, root, snapshot, budget)
            with api.handover_lock(root, wait=0):
                events, candidate = _look(api, root, budget, observations)
            if candidate:
                events.append(_launch(api, root, candidate, budget))
            if events:
                api.commit(root, [api.LOG], "Record advance setup activity", "Record only the selected preparations. The ordinary queue retains its turn.")
            return events
    except api.locks.Busy:
        return []
    except ERRORS as exc:
        return [{"blocked": str(exc)[:500]}]


def accept(api, root, name):
    """An explicit watcher verdict for this run. Leave the private head unlanded."""
    data = api.read(root)
    e = next((e for e in data["entries"] if e.get("preparation", {}).get("run") == name), None)
    if not e:
        return None
    p = e["preparation"]
    if e.get("runs", {}).get("setup") == name and "setup-land" not in e.get("done", ()):
        return None
    api.person_or_watcher("accepting early setup")
    if p["state"] in ("ready", "consumed"):
        return {"alreadyFinished": name}
    if why := early.launch_refusal(root, data, e, name, early.permit(p)):
        raise Problem(why)
    try:
        budget = proof_line.HostBudget(root)
        proof = _receipt(api, root, e, p, budget)
    except ERRORS as exc:
        raise Problem(f"{name}: {exc}") from None
    with api.locked(root) as fresh:
        current = _entry(fresh, e["name"])
        if current != e or early.barrier(fresh, current):
            raise Problem("the setup owner or turn changed. Review the current record")
        early.change(current, "ready", readyAt=api.now(), receipt=proof, jobs=[], attention=None, queueReadRetry=None)
        _close(fresh, name, budget)
    budget.release(name)
    api.commit(root, [api.LOG], "Accept a private setup handoff", f"The watcher accepted {name} for its brief's ordinary turn.")
    limitations = [r["evidence"]["case"] for r in (p.get("withheldDecisions") or {}).values()]
    return {"prepared": name, "next": "the queue will land the setup on its own turn",
            **({"withheldCases": limitations} if limitations else {})}


def take(api, root, data, e):
    """Called at setup-start only. Return True to adopt, False for ordinary setup, or an explanation."""
    early.reconcile(root, data)
    p = e.get("preparation") or {}
    if not p:
        return False
    if p.get("draining") or p["state"] in early.BUSY | {"blocked"}:
        if not p.get("foregroundAt"):
            early.change(e, p["state"], foregroundAt=api.now())
        return {"waitingFor": p["run"], "next": p.get("attention") or p.get("reason") or f"single_run.py wait {p['run']}"}
    if p["state"] != "ready":
        return False
    if e is not early.head(data) or early.barrier(data, e):
        return {"waitingFor": p["run"], "next": "the prepared brief awaits its foreground turn"}
    try:
        receipt = _receipt(api, root, e, p, proof_line.HostBudget(root))
        if receipt != p["receipt"]:
            raise Problem("setup evidence changed after preparation")
    except machine_budget.QueueReadError as exc:
        return {"waitingFor": p["run"], "next": f"{exc}. Retry once the job queue is readable"}
    except ERRORS as exc:
        _block(e, exc)
        return {"waitingFor": p["run"], "next": f"{exc}. Inspect preparation before retrying or skipping it"}
    record = api.single_run.Run(root, p["run"]).read()
    # Publish ownership before the writer sees the landing. An edit, hold or
    # reorder during receipt checks wins. The next look selects afresh.
    proposed = copy.deepcopy(data)
    target = _entry(proposed, e["name"])
    store.bind_run(target, "setup", p["run"])
    store.transition(target, "phase-start", "queue", "adopt reviewed preparation at its domain turn", phase="setup")
    store.run_settings(target, "setup", record["queue"])
    early.change(target, "ready", foregroundAt=p.get("foregroundAt") or api.now())
    store.transition(target, "step-finished", "queue", "reuse the prepared controller", step="setup-start")
    if not api.save_admission(data, proposed):
        return {"waitingFor": p["run"], "next": "queue changed during handoff, run brief_queue.py next again"}
    api.WORK.refresh_entry(e)
    if e.get("durableBrief"):
        with contextlib.suppress(durable_brief.Problem, OSError):
            brief_records.record_launch_on_file(root, e, "setup", p["run"], record["queue"], record, at=p["started"])
    return True


def parser(sub):
    command = sub.add_parser("preparation", help="inspect or bound ordinary early setup")
    command.add_argument("--concurrency", type=int, help="simultaneous future briefs in setup")
    command.add_argument("--ahead", type=int, help="future briefs preparing or ready")
    action = command.add_mutually_exclusive_group()
    for flag in ("pause", "resume"):
        action.add_argument("--" + flag, action="store_true")
    action.add_argument("--allow-held", metavar="NAME",
                        help="allow only this future setup under this hold, including across holdAfter and preparation pause")
    action.add_argument("--revoke-held", action="store_true", help="withdraw the named setup exception")
    action.add_argument("--acknowledge-withheld", metavar="NAME", help="accept a documented consumer limitation for handoff only")
    action.add_argument("--revoke-withheld", metavar="NAME", help="remove selected setup dispositions")
    command.add_argument("--job", action="append", metavar="ID", help="exact withheld consumer job, repeatable")
    action.add_argument("--upgrade", metavar="NAME", help="preview or select a private continuation on the current line")
    action.add_argument("--rollback-upgrade", metavar="NAME", help="restore the exact previous head before new work")
    command.add_argument("--confirm", metavar="DIGEST", help="confirm the precise reviewed operation")
    action.add_argument("--retry", metavar="NAME")
    action.add_argument("--skip", metavar="NAME")
    command.add_argument("--reason")
    command.add_argument("--preview", action="store_true", help="show choices without applying or starting anything")


def configure(api, root, data, args):
    limits = early.policy(data)
    for key, count in (("maxEarlySetups", args.concurrency), ("maxPreparedAhead", args.ahead)):
        if count is not None:
            if count <= 0:
                raise Problem("advance setup limits must be positive")
            limits[key] = count
    if args.pause or args.resume:
        limits["paused"] = args.pause
    if args.pause or args.resume or getattr(args, "revoke_held", False):
        limits.pop("whileHeld", None)
    if selected := getattr(args, "allow_held", None):
        e = _entry(data, selected)
        if not data.get("hold") or not e or not early.enabled(e) or not early.head(data) or early.head(data) is e:
            raise Problem("select an enabled future setup while the queue is held")
        p = e.get("preparation") or {}
        if (p.get("draining") or (p and not p.get("retry") and p["state"] not in early.BUSY)
                or any(e.get(k) for k in ("project", "member", "view", "brief",
                                          "generatorRun", "awaiting", "deadLetter", "runs", "done"))):
            raise Problem("this entry cannot receive a held preparation permit")
        if (grant := limits.get("whileHeld")) and grant["name"] != selected:
            raise Problem("revoke the current held selection before choosing another")
        generation = p.get("generation") if not p.get("retry") else None
        if not generation:
            generation = (grant or {}).get("generation") or uuid.uuid4().hex
        limits["whileHeld"] = dict(name=selected, generation=generation, family=early.families.key_of(e),
                                   input=early.inputs(root, data, e), boundary=early.hold_boundary(data))
        proposed = {**data, "earlySetup": limits}
        if not early.held_selection(proposed, e) or (why := early.barrier(proposed, e)):
            raise Problem("held preparation is not eligible under the current family and input policy")
        if not p or p.get("retry"):
            if why := early.eligible(proposed, e):
                raise Problem("held preparation cannot reserve: " + why)
    if limits != early.policy(data):
        store.set_preparation_policy(data, limits)
    if name := args.skip or args.retry:
        e = _entry(data, name)
        if not e or not (p := e.get("preparation")) or e["runs"] or e["state"] != "queued":
            raise Problem("name a queued preparation before its handoff")
        if (p.get("draining") or api.run_state(root, p["run"]) == "running"
                or p["state"] == "reserved" or _unresolved(root, p["run"])):
            raise Problem(f"wait for {p['run']} to stop before changing its preparation")
        if args.skip:
            if not (args.reason or "").strip():
                raise Problem("--skip needs a reason")
            if not getattr(args, "preview", False):
                preserve(root, p["run"])
            early.invalidate(e, args.reason, cancel=True)
            early.change(e, "cancelled", draining=False, attention=None)
            if not getattr(args, "preview", False):
                _close(data, p["run"], proof_line.HostBudget(root))
        else:
            if e.get("deadLetter"):
                raise Problem("release the dead-lettered entry before retrying its preparation")
            if p["state"] not in ("blocked", "cancelled", "stale") or not early.enabled(e):
                raise Problem("retry an enabled, inactive or blocked preparation")
            owned = False
            if p["state"] == "blocked" and api.run_state(root, p["run"]) == "stopped":
                info = api.single_run.Run(root, p["run"]).read()
                owned = ((info.get("queue") or {}).get("earlySetup") == early.permit(p)
                         and info.get("workspace") == p["workspace"])
            if owned:
                phase = (data.get("assemblyLedger") or {}).get("phases", {}).get(p["run"])
                if phase:
                    phase["open"] = True
                    store.assembly_ledger(data)["charges"][p["run"]] = proof_line.charge_of(phase)
                if p.get("jobs"):
                    early.change(e, "waiting", reason=None, blockedAt=None, queueReadRetry=None, attention=None)
                else:
                    early.change(e, "stopped", reason=None, blockedAt=None, queueReadRetry=None,
                                 attention=f"single_run.py start {p['run']}")
            else:
                early.change(e, p["state"], retry=True)
    return early.plan(data)


def cli(api, root, args):
    if args.acknowledge_withheld or args.revoke_withheld:
        import preparation_withheld
        if args.concurrency is not None or args.ahead is not None:
            raise Problem("select the withheld decision separately from capacity")
        try:
            return print(json.dumps(preparation_withheld.command(api, root, args), indent=2))
        except (run_record.Problem, run_common.Problem, OSError, ValueError, KeyError, TypeError,
                subprocess.SubprocessError) as exc:
            raise Problem(f"cannot verify the withheld preparation: {exc}") from exc
    if args.job:
        raise Problem("--job requires a withheld disposition")
    if args.upgrade or args.rollback_upgrade:
        import preparation_upgrade
        if args.concurrency is not None or args.ahead is not None or args.reason:
            raise Problem("specify only the upgrade operation and its preview or confirmation")
        try:
            return print(json.dumps(preparation_upgrade.command(api, root, args), indent=2))
        except (run_record.Problem, run_common.Problem, OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
            raise Problem(str(exc)) from exc
    if args.confirm:
        raise Problem("--confirm requires an upgrade or withheld disposition")
    change = any((args.pause, args.resume, args.retry, args.skip, args.allow_held, args.revoke_held)) or args.concurrency is not None or args.ahead is not None
    home = api.watcher_root(root)
    if change and not args.preview:
        api.person_or_watcher("changing early setup")
        if home != root.resolve():
            raise Problem("change the preparation policy in the integration checkout")
        skipped_run = None
        with api.handover_lock(root), api.locked(root) as data:
            if args.skip and (e := _entry(data, args.skip)):
                skipped_run = (e.get("preparation") or {}).get("run")
            result = configure(api, root, data, args)
        if skipped_run:
            with contextlib.suppress(ERRORS):
                proof_line.HostBudget(root).release(skipped_run)
        api.commit(root, [api.LOG], "Update the advance setup policy",
                   "Keep the foreground turn and apply the preparation decision at the next watcher poll.")
    else:
        result = configure(api, home, api.read(home), args)
    print(json.dumps(result, indent=2))
