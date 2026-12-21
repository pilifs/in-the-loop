"""Safe, conditional forecasts from a watcher queue, job lifecycle view and one ledger read.

No strings from a prompt, exception, command argument, runner output or private
note belong in this index. The words below are local labels for typed outcomes.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess


GROUPS = ("attention", "running", "next", "waiting", "settled")
INTAKE = "python3 llm-dlc/tools/brief_queue.py intake "
STATUS = "python3 llm-dlc/tools/sync.py writer status"
JOBS = "python3 jobs/pipeline.py status"
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,159}")
SESSION = re.compile(r"[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}", re.I)


def name(value):
    if isinstance(value, str) and NAME.fullmatch(value) and not SESSION.search(value):
        return value
    return None


def generation(value):
    return value if isinstance(value, int) else name(value)


def item(identity, group, owner, state, reason, inspect, **fields):
    return {"id": identity, "group": group, "owner": owner, "state": state, "reason": reason,
            "inspect": inspect, **{k: v for k, v in fields.items() if v is not None}}


def case_of(case):
    # Keep similarly named assessments distinct without disclosing arbitrary paths.
    match = re.fullmatch(r"verification/projects/([\w.-]+)/([\w.-]+)/(\d+)/[0-9a-f]{40,64}-[0-9a-f]{40,64}"
                         r"(?:/assessments/([\w.-]+))?", case or "")
    if match and all(name(s) for s in match.groups() if s):
        org, repo, pr, assessment = match.groups()
        return f"{org}/{repo}#{pr}" + (f"/{assessment}" if assessment else "")


def writer_rows(ledger, now, mode):
    import writer_effects
    import writer_polls

    polling = writer_polls.mode(ledger)["authority"]
    progress = ledger.consumer_progress()
    gaps = {(p["consumer"], p["nextOutstanding"]) for p in progress}
    rows = []
    # Select only joined evidence fields. A delivery detail can contain an exception
    # or an entire assembly record. Never serialize the unfiltered ledger.
    for d in ledger.db.execute("""
        SELECT d.event, d.consumer, d.state, d.tries, d.created, d.due, d.expiry, e.seq,
               json_extract(d.detail,'$.state') AS outcome, json_extract(d.detail,'$.member') AS member,
               json_extract(e.payload,'$.job') AS job, json_extract(e.payload,'$.receipt') AS receipt,
               COALESCE(json_extract(e.payload,'$.run'),json_extract(e.payload,'$.payload.run')) AS run,
               json_extract(e.payload,'$.payload.brief') AS brief,
               json_extract(e.payload,'$.aggregate') AS subject,
               json_extract(e.payload,'$.revision') AS revision
        FROM deliveries d JOIN events e ON d.event=e.id ORDER BY e.seq,d.consumer"""):
        event, consumer = name(d["event"]), name(d["consumer"])
        if not event or not consumer:
            raise ValueError("unrecognized delivery identity")
        owner = ("maintenance" if consumer in writer_effects.MAINTENANCE_CONSUMERS else
                 "poller" if consumer == "poll" and polling == "armed" else "operator")
        due, state = d["due"], d["state"]
        next_check = None
        if state == "done":
            group = "settled"
            reason = d["outcome"] if d["outcome"] in (
                "covered", "superseded", "superseded-backlog", "inapplicable", "inapplicable-trigger") else "completed"
            state = "covered" if reason in ("covered", "superseded", "superseded-backlog") else reason
        elif state == "blocked":
            group, reason, owner = "attention", "inspect blocked delivery", "operator"
        elif state == "waiting":
            group, state = "waiting", "parked"
            member = d["member"]
            reason = "awaiting " + member if member in ("comparison.json", "plan.json") else "awaiting prerequisite"
        elif state == "leased":
            next_check = d["expiry"]
            if next_check is None or next_check <= now:
                group, state, reason = "attention", "expired", "lease expired"
            else:
                group, reason = "running", "lease active"
        elif state in ("pending", "retry"):
            next_check = due or d["created"]
            if mode != "active":
                group, reason = "waiting", "writer paused"
            elif owner == "operator":
                group, reason = "waiting", "operator owned"
            elif due > now:
                group, reason = "waiting", "retry backoff" if state == "retry" else "scheduled"
            else:
                group = "attention" if now - next_check > 60 else "next"
                reason = "retry due" if state == "retry" else "due"
            if state == "pending":
                state = "scheduled" if due > now else "due"
        else:
            group, reason, state = "attention", "unknown delivery state", "unknown"
        case = case_of((d["subject"] or "").removeprefix("review/")) if consumer.startswith("review") else None
        brief = name(Path(d["brief"]).stem) if consumer == "review" and d["brief"] else None
        # Event plus consumer is the delivery key, including when one event fans out.
        if state == "blocked" and consumer == "review-intake" and d["job"] and d["receipt"]:
            command = ledger.command(ledger.selected(d["subject"])["command"])
            answer = (command or {}).get("answer") or {}
            receipt = (answer.get("receipts") or {}).get(d["job"]) or {}
            if command and command["kind"] == "PrepareReview" and receipt.get("receipt") != d["receipt"]:
                reason, owner = "selected review lacks exact receipt", "review"
        rows.append(item(f"writer/{consumer}/{event}", group, owner, state, reason,
                         f"{STATUS} --event {event}", consumer=consumer, event=event, seq=d["seq"],
                         firstGap=(consumer, event) in gaps, case=case, brief=brief, run=name(d["run"]), job=name(d["job"]),
                         receipt=name(d["receipt"]), revision=name(d["revision"]), attempts=d["tries"],
                         ageSeconds=max(0, int(now - d["created"])), dueAt=next_check))
    return rows, {"consumers": progress, "polling": polling, "deliveries": len(rows)}


def _capacity(root, policy):
    import assembly_capacity as machine

    state = root / "verification/.state"
    budget = machine.read(state)
    if not budget:
        return {"state": "unknown"}
    request = machine.demand(policy["sessionCPUs"], policy["sessionGiB"] * 2**30,
                             spool=policy["sessionSpoolGiB"] * 2**30)
    result = {"controllers": len(budget["controllers"]), "sessions": policy["sessions"]}
    for stage in ("domain", "setup"):
        why = machine.reason(state, budget, request, reserve=stage != "domain")
        result[stage] = ("unknown" if why and "claim" in why else
                         "spool" if why and "spool" in why else "memory" if why and "memory" in why else
                         "cpu" if why and "cpu" in why else "capacity" if why else "available")
    return result


def _project_turn(root, data, states, now):
    """Run the existing priority/budget choice on scratch counts. Never reserve a slot."""
    import brief_queue as queue
    import families
    import proof_line

    member = families.in_scope(data)
    prefix = proof_line.prefix(data["entries"], member)
    if not prefix or not data.get("assembly"):
        return {}, {}
    policy = {**proof_line.DEFAULTS, **data["assembly"]}
    share = families.settings(data, families.active(data) or families.BAU)["projectShare"]
    ledger = dict(data.get("assemblyLedger") or {})
    opened = proof_line.cases_in_flight(data, member)
    work = []
    for entry in prefix:
        key = entry["name"]
        state = states[key]
        step = state.get("nextStep", "")
        stage = step.split("-")[0]
        if stage not in ("setup", "domain", "generate"):
            continue
        row = dict(case=entry["project"], name=key, stage=stage, active=state["group"] == "running",
                   projectId=proof_line.project_id(root, entry["project"]),
                   why=None if state["group"] == "next" else state["reason"],
                   age=entry.get("readySince") or entry.get("added") or str(state["order"]),
                   opens=step.endswith("-start") and entry["project"] not in opened,
                   unblocks=bool(entry.get("unblocks")), mergeIntake=(entry.get("member") or {}).get("mergeIntake"))
        if policy["limitScope"] == "batch":
            row["batch"] = queue.dead_letter.batch_of(root, data, entry)
        work.append(row)
    if any(e.get("wholeBrief") for e in families.live(data)):
        from batch_queue import phase_activity
        active = phase_activity(queue, root, {"entries": [e for e in families.live(data) if e.get("wholeBrief")]})
    else:
        active = []
    choice, why = proof_line.choose(
        [*work, *active], {**policy, "projectShare": share or 1 << 30}, ledger,
        bool(data.get("hold") or families.park_hold(data)),
        lambda row=None: proof_line.scope_usage(ledger, policy, (row or {}).get("batch"), now),
        len(opened) + len(active))
    limits = _capacity(root, policy)
    reasons = {}
    for row in work:
        if row is choice:
            capacity = limits.get("domain" if row["stage"] == "domain" else "setup", "unknown")
            reasons[row["name"]] = None if capacity == "available" else f"host {capacity}"
        else:
            reasons[row["name"]] = ("budget limit" if why and "budget" in why else
                                    "controller capacity" if why and "capacity" in why else
                                    "in-flight limit" if why and "in flight" in why else "dispatcher priority")
    return reasons, limits


def _setup_batch(run, jobs, leg):
    """Only the leg's marker names the exact batch. Do not count unrelated jobs."""
    import queue_keeping

    marker = run.folder / "verification/.state/setup-waits" / f"single-{run.name}.json"
    if not marker.is_file():
        return None
    batch, mover = queue_keeping.setup_wait(run, jobs)
    if not batch or batch["leg"] != leg:
        return {"state": "unknown", "reason": "stale leg or missing batch"}
    counts = Counter()
    for j in batch["jobs"]:
        status = j["status"] if j["state"] in ("collected", "recorded-elsewhere") else j["state"]
        counts[name(status) or "unknown"] += 1
    decision = not mover or mover == "watcher"
    return {"batch": name(batch["batch"]), "counts": dict(counts), "size": len(batch["jobs"]),
            "state": "decision" if decision else "waiting",
            "reason": "batch needs judgment" if mover else "batch settled, continuation due"}


def queue_rows(root, data, jobs, now):
    import brief_queue as queue
    import early_setup
    import families
    import proof_line
    import queue_state
    import run_record

    live, active = families.live(data), families.active(data)
    lane = queue.lane(data)
    gates = {e["name"] for e in lane}
    if data.get("assembly"):
        gates.update(e["name"] for e in proof_line.prefix(data["entries"], families.in_scope(data)))
    records, owners, runs = {}, {}, {}
    for order, entry in enumerate(live, 1):
        key, family = name(entry["name"]), name(families.key_of(entry))
        if not key or not family:
            raise ValueError("unrecognized queue identity")
        settings = queue.effective(data, entry)
        step = queue_state.next_step(entry, queue._entry_steps(root, entry, settings))
        member, preparation = entry.get("member") or {}, entry.get("preparation") or {}
        tracking = generation(entry.get("generation", 0))
        for phase, run_id in (entry.get("runs") or {}).items():
            if name(run_id):
                owners[run_id] = dict(brief=key, generation=tracking, family=family, phase=name(phase))
                # A foreground handoff consumes the setup permit, but jobs
                # originating there retain its immutable generation.
                if phase == "setup" and run_id == preparation.get("run"):
                    owners[run_id]["preparationGeneration"] = generation(preparation.get("generation"))
                    if preparation.get("state") == "consumed" and "setup-land" in entry.get("done", ()):
                        owners[run_id]["setupLanding"] = (entry.get("landed") or {}).get(run_id)
        if preparation.get("state") in early_setup.OPEN and name(preparation.get("run")):
            owners.setdefault(preparation["run"], dict(
                brief=key, generation=tracking, preparationGeneration=generation(preparation.get("generation")),
                family=family, phase="setup"))
        run_id, status = queue.due_run(root, data, entry)
        if not run_id and preparation.get("state") in early_setup.BUSY:
            run_id = preparation.get("run")
            status = queue.run_state(root, run_id) if run_id else "none"
        run = run_record.Run(root, run_id) if run_id else None
        record = run.read() if run else {}
        leg = len(record.get("legs") or []) if record else None
        if run:
            runs[run_id] = leg
            if run_id in owners and (scope := record.get("scope")):
                owners[run_id]["scopeGeneration"] = generation(scope.get("generation"))
        fields = dict(brief=key, order=order, family=family, generation=tracking, phase=name(entry["state"]),
                      round=generation(member.get("round") or (entry.get("awaiting") or {}).get("round")),
                      nextStep=step, run=name(run_id), leg=leg, preparation=name(preparation.get("state")),
                      conditional=True, earlySetup=early_setup.enabled(entry),
                      preparationGeneration=generation(preparation.get("generation")))
        owner, group, state, reason = "watcher", "next", "eligible", "subject to dispatch gates"
        early = (record.get("queue") or {}).get("earlySetup")
        wrong_setup = early and (early.get("run"), early.get("family"), early.get("generation")) != (
            run_id, family, preparation.get("generation"))
        if run and (not record or status == "none" or wrong_setup or (record.get("memberGeneration") is not None
                                                     and record["memberGeneration"] != tracking)):
            group, state, reason = "attention", "unknown", "run or generation unavailable"
        elif status == "stopped" and (record.get("loop") or {}).get("pid") and not record["loop"].get("ended"):
            group, state, reason = "attention", "unknown", "controller status unavailable"
        elif status == "running":
            group, state, owner, reason = "running", "running", "controller", "controller active"
        elif run and (family in families.parks(data) or (active and family != active and not early)):
            group, state, reason = "waiting", "parked", "stopped phase awaits family turn"
            fields["dependency"] = name(active)
        elif run:
            batch = _setup_batch(run, jobs, leg) if record.get("setup") else None
            group, state, reason = "attention", "stopped", "inspect stopped phase"
            if batch:
                fields.update(batch=batch.get("batch"), batchCounts=batch.get("counts"))
                group, state, reason = ("waiting" if batch["state"] == "waiting" else "attention",
                                        batch["state"], batch["reason"])
                if group == "waiting":
                    owner, reason = "runner", "batch outstanding"
            elif entry.get("waiting"):
                group, state, reason = "waiting", "waiting", "phase jobs"
            elif entry.get("attention"):
                owner = families.attention_actor(entry["attention"])
                reason = "sign in required" if owner == "person" else "phase needs judgment"
            elif entry.get("parked"):
                group, state, reason = "waiting", "parked", "prerequisite"
            elif step in ("review-start", "final-start"):
                reason = "review gate" if step == "review-start" else "final pass gate"
            elif step and step.endswith("-land"):
                reason = "check landing or continuation"
        elif (entry.get("intake") or {}).get("pending"):
            group, state, reason = "attention", "pending", "admission incomplete"
        elif families.waiting_parent(entry):
            group, state, reason = "waiting", "waiting", "delegated round"
        elif entry.get("problem"):
            problem, workspace = entry["problem"], settings.get("workspace")
            if queue.landing.start_obstruction_cleared(root, step, workspace, problem):
                reason = "workspace cleared, recheck start"
            else:
                ancestry = problem == f"{step}: {queue.landing.unlanded_workspace(workspace)}"
                group, state = "attention", "blocked"
                reason = "land workspace owner first" if ancestry else "inspect failed step"
                if ancestry:
                    fields["dependency"] = name(workspace)
        elif preparation.get("state") == "blocked":
            group, state, reason = "attention", "blocked", "inspect setup"
        elif early_setup.enabled(entry) and early_setup.eligible(data, entry) is None:
            state, reason = "eligible", "advance setup"
            fields["phase"] = "setup"
        elif queue.generator_wait(root, entry):
            group, state, reason = "waiting", "waiting", "generator landing"
            fields["dependency"] = name(entry["generatorRun"].get("run"))
        elif entry.get("parked"):
            group, state, reason = "waiting", "parked", "prerequisite"
        elif entry.get("project") and (held := proof_line.held_for_scope(data, entry)[1]):
            group, state, reason = "waiting", "waiting", "scope or predecessor"
            fields["dependency"] = name(held.get("by"))
        elif entry.get("project") and step == "domain-start" and queue.proving.busy(data, entry):
            group, state, reason = "waiting", "waiting", "proving session busy"
        if group == "next" and reason != "advance setup":
            if data.get("hold"):
                group, state, reason = "waiting", "held", "queue hold"
            elif family in families.parks(data) or families.excluded(data, family):
                group, state, reason = "waiting", "parked", "family parked or excluded"
            elif active and family != active:
                group, state, reason = "waiting", "waiting", "family turn"
                fields["dependency"] = name(active)
            elif key not in gates:
                group, state, reason = "waiting", "waiting", "queue order"
                fields["dependency"] = name(lane[0]["name"]) if lane else None
            elif preparation.get("state") == "ready":
                reason = "setup ready for foreground"
        if early_setup.enabled(entry):
            fields["setupGate"] = early_setup.eligible(data, entry)
        fields["eligible"] = True if group == "next" else None if state == "unknown" else False
        records[key] = item("brief/" + key, group, owner, state, reason, INTAKE + "show " + key, **fields)
    priority, capacity = _project_turn(root, data, records, now)
    for key, reason in priority.items():
        row = records[key]
        if reason and row["group"] == "next":
            row.update(group="waiting", state="waiting", reason=reason, eligible=False)
            if reason == "host unknown":
                row.update(group="attention", state="unknown", eligible=None)
    rows = list(records.values())
    for entry in data.get("deadLetter") or []:
        if (entry.get("deadLetter") or {}).get("archive") or entry.get("state") == "removed":
            continue
        key = name(entry["name"])
        if key:
            rows.append(item("dead/" + key, "attention", "watcher", "blocked", "inspect dead letter",
                             "python3 llm-dlc/tools/brief_queue.py blocked --json", brief=key,
                             family=name(families.key_of(entry)), generation=generation(entry.get("generation"))))
    early = early_setup.summary(data)
    return rows, {"activeFamily": name(active), "held": bool(data.get("hold")), "capacity": capacity,
                  "earlySetup": {k: early[k] for k in ("maxEarlySetups", "maxPreparedAhead", "paused")},
                  "preparing": len(early["active"]), "ahead": len(early["ahead"])}, owners, runs


def _one(labels, label):
    values = labels.get(label)
    return name(values[0]) if isinstance(values, list) and len(values) == 1 else None


def _consumed_pin(root, job, owner, producer):
    """A conflict on the mutable pin can coexist with a verified immutable handoff."""
    import queue_keeping as keeper

    revision = name(owner.get("setupLanding"))
    labels, result = job.get("labels") or {}, job.get("result") or {}
    batch = _one(labels, "setup")
    identity, folder = job["id"], result.get("path")
    if (not revision or not re.fullmatch("[a-f0-9]{40}", revision) or not batch or owner.get("phase") != "setup"
            or job["state"] != "collected" or result.get("status") != "passed" or result.get("where") != "collected"
            or not re.fullmatch("[a-f0-9]{40}", name(result.get("sourceCommit")) or "")
            or folder not in (keeper.layout.result_rel(identity, "flat"), keeper.layout.result_rel(identity, "shards"))
            or job["batch"].get("id") != batch + "-pin"
            or keeper.job_batch.family_gate.owner(job) != dict(
                run=producer, family=owner.get("family"), generation=owner.get("preparationGeneration"))):
        return False

    import job_attention
    import job_events
    from loop_review import same
    from queue_events import landed_documents

    base = f"verification/setups/{batch}"
    mutable = base + "/pins.json"
    try:
        (_, receipt), (_, lock) = landed_documents(root, revision, folder + "/result.json", base + "/input-lock.json")
        spec = receipt["job"]["spec"]
        if (receipt["id"] != identity or receipt["status"] != "passed" or receipt["sourceCommit"] != result["sourceCommit"]
                or not result.get("finishedAt") or receipt["finishedAt"] != result["finishedAt"]
                or (receipt.get("attention") or []) != (result.get("attention") or [])
                or spec["id"] != identity or spec["labels"] != labels or spec["batch"] != job["batch"]
                or receipt["job"]["sha256"] != job_events.spec_digest(spec)
                or receipt["collected"]["conflicts"] != [mutable]
                or lock["schema"] != "itl-input-lock/v1" or lock["state"] != "pinned" or lock["batch"] != batch
                or lock["request"]["path"] != base + "/request.json" or lock["problems"] != []
                or not isinstance(lock["entries"], list) or not lock["entries"]):
            return False
        actions = job_attention.reasons(job_attention.from_receipt(receipt))
        inputs = lock["request"]["inputs"]
        if ([r["reason"] for r in actions if r["level"] == "action"] != ["outputs-unapplied"]
                or not re.fullmatch("[a-f0-9]{64}", inputs)):
            return False
        snapshot = f"{base}/pin-snapshots/{inputs}/pins-{identity}.json"
        if receipt["collected"]["applied"] != [snapshot]:
            return False
        (saved, pins), (applied, _) = landed_documents(root, revision, f"{folder}/outputs/{mutable}", snapshot)
        digest = hashlib.sha256(saved).hexdigest()
        outputs = sorted((o["path"], o["sha256"]) for o in receipt["outputs"])
        return (saved == applied and pins["schema"] == "itl-input-pins/v1" and pins["state"] == "pinned"
                and pins["batch"] == batch and pins["job"] == identity and pins["inputs"] == inputs
                and same(pins["entries"], lock["entries"]) and pins["problems"] == []
                and lock["from"] == [dict(row="pin", job=identity, status="passed", sha256=digest)]
                and outputs == sorted([(mutable, digest), (snapshot, digest)]))
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
        return False


def job_rows(root, view, now, owners, runs, service):
    import queue_keeping as keeper

    rows = []
    runner = view.get("runner") or {}
    runner_state = ("other workspace" if runner.get("elsewhere") else "local" if runner.get("atWork")
                    else "stopped" if runner.get("atWork") is False else "unknown")
    index = {job["id"]: job for job in view["jobs"]}
    automatic = set(service.get("actions", [])) if (service.get("verification") == "execute"
                and service.get("state") == "active" and not service.get("restart")) else set()
    delegated = {}
    if automatic:
        for proposal in keeper.proposals(root, view):
            action = proposal["action"]
            if action in automatic and (scope := keeper.delegated(root, proposal, index, view)):
                delegated[action] = set(scope["jobs"])

    def actor(action, identities):
        return "maintenance" if identities and set(identities) <= delegated.get(action, set()) else "watcher"

    local = [row for row in view["jobs"] if keeper._local_finish(row)]
    deadline = None
    staging = Path((view.get("snapshot") or {}).get("stateDir") or root / "verification/.state") / "assembly-staging"
    staged = next(staging.glob("*/*/result.json"), None)
    if local or staged or view.get("collectedNotCommitted") or view.get("stagedForRelease"):
        stamp = datetime.fromtimestamp(now, timezone.utc)
        # Same predicates as collection_due with the observer's clock.
        settling = (keeper.batch_settling(view, now=stamp) and not keeper.closing_phase(root, view["jobs"])
                    and not staged)
        if settling:
            deadline = min(datetime.fromisoformat(j["result"]["finishedAt"]).timestamp()
                           for j in local) + keeper.COLLECTION_WINDOW
        waiting = [j["id"] for j in local] + (view.get("stagedForRelease") or []) + (view.get("collectedNotCommitted") or [])
        rows.append(item("jobs/collection", "waiting" if settling else "next", actor("collect", waiting),
                         "scheduled" if settling else "due",
                         "oldest success deadline" if settling else "collect or reconcile staged results",
                         JOBS, dueAt=deadline, finished=len(local), unreleased=len(view.get("stagedForRelease") or []),
                         uncommitted=len(view.get("collectedNotCommitted") or [])))
    requests = {r["key"]: r for r in view.get("readiness", [])}
    for op, request in requests.items():
        if not request.get("unanswered") or not name(op):
            continue
        decision = bool(request.get("sourcesNotAllowed"))
        waiting = request.get("wantedBy") or []
        held = bool(view.get("drain") or waiting and all(i in index and (index[i].get("supersededBy")
                    or keeper.job_batch.family_gate.held(view.get("families"), index[i])) for i in waiting))
        rows.append(item("readiness/" + op, "attention" if decision else "waiting" if held else "next",
                         "person" if decision else actor("resolve", waiting), "blocked" if decision else "unanswered",
                         "source decision" if decision else "family or drain gate" if held else "admit resolution",
                         "python3 jobs/pipeline.py sources" if decision else JOBS,
                         readiness=op, requestedBy=len(request.get("wantedBy") or [])))
    for job in view["jobs"]:
        identity, state = name(job["id"]), name(job["state"])
        if not identity or not state:
            raise ValueError("invalid job identity")
        labels = job.get("labels") or {}
        submitted = job.get("submitted") or {}
        producer, batch = keeper._identity(job)
        producer = name(producer)
        batch_row = name(job["batch"].get("row")) if isinstance(job.get("batch"), dict) else None
        member, prep_gen = _one(labels, "proof-generation"), _one(labels, "early-setup")
        owner = owners.get(producer, {})
        expected = owner["scopeGeneration"] if owner.get("scopeGeneration") is not None else owner.get("generation")
        stale = bool(owner and ((member and member != str(expected)) or
                               (prep_gen and prep_gen != owner.get("preparationGeneration"))))
        if stale:
            owner = {}
        result, claim = job.get("result") or {}, job.get("claim") or {}
        location = name(result.get("where") or claim.get("where"))
        attempts = job.get("attempts") or []
        attempt = attempts[-1] if attempts else result.get("attempt") or {}
        needs = job.get("needs") or []
        prerequisites = [v for n in needs if (v := name(n.get("by") or n.get("job")))]
        readiness = [v for n in needs if (v := name(n.get("readiness")))]
        successors = [v for j in job.get("supersededBy") or [] if (v := name(j))]
        reasons = [name(r.get("reason")) or "unknown" for r in job.get("operationalReasons") or []
                   if r.get("level") == "action"]
        who, group, reason = "runner", "waiting", state
        if successors:
            group, reason, who = "settled", "superseded", "producer"
        elif stale:
            group, reason, who = "attention", "member generation changed", "watcher"
        elif state in ("collected", "recorded-elsewhere"):
            # A receipt from an archived campaign remains discoverable by ID.
            # Only current producers and open keeper issues can alert.
            group, reason = ("attention" if reasons and owner else "settled",
                             reasons[0] if reasons else name(result.get("status")) or "other head")
            who = "producer" if producer else "unknown"
            if (group == "attention" and reasons == ["outputs-unapplied"] and batch_row == "pin"
                    and _consumed_pin(root, job, owner, producer)):
                group, reason = "settled", "outputs-unapplied · pin verified in landed lock"
        elif state == "finished":
            if location == "staged-elsewhere":
                who, reason = "other workspace", "collect there"
            else:
                group, who = ("waiting" if deadline else "next"), actor("collect", [identity])
                reason = "success batch" if deadline else "collect now"
        elif state == "running":
            if not claim or not (claim.get("pid") or claim.get("alive")):
                group, reason, who = "attention", "claim unavailable", "unknown"
            else:
                group = "running"
        elif state in ("invalid", "blocked", "uncommitted", "unschedulable", "unknown"):
            group, who = "attention", "producer" if producer else "unknown"
        elif keeper.job_batch.family_gate.held(view.get("families"), job):
            who, reason, group = "watcher", "family or preparation gate", "waiting"
        elif state == "held":
            who, reason = "watcher", name((job.get("heldFor") or {}).get("kind")) or "runner gate"
        elif view.get("drain"):
            who, reason = "operator", "admission drained"
        elif state == "queued":
            if runner_state == "unknown":
                group, reason, who = "attention", "runner unavailable", "unknown"
            else:
                group = "next"
                if runner_state == "stopped":
                    who, reason = actor("runner", [identity]), "runner needed"
        elif state == "deferred":
            reason = "runner capacity or gate"
        elif readiness:
            who = "person" if any(requests.get(r, {}).get("sourcesNotAllowed") for r in readiness) else actor("resolve", [identity])
            reason = "readiness"
        elif prerequisites:
            reason = "prerequisite"
        rows.append(item("job/" + identity, group, who, state, reason, f"{JOBS} {identity}",
                         job=identity, producer=producer, run=producer, brief=owner.get("brief"),
                         generation=member or owner.get("generation"), family=_one(labels, "proof-family") or owner.get("family"),
                         phase=owner.get("phase"), batch=name(batch), batchRow=batch_row, preparationGeneration=prep_gen,
                         leg=generation(submitted.get("leg")), currentLeg=None if stale else runs.get(producer),
                         attempt=name(attempt.get("id")), attemptNumber=generation(attempt.get("number")),
                         where=location, status=name(result.get("status")), dependencies=prerequisites[:12],
                         readiness=readiness[:12], needsCount=len(needs), supersededBy=successors[:12],
                         dueAt=deadline if state == "finished" and location != "staged-elsewhere" else None))
    return rows, {"runner": runner_state, "drain": bool(view.get("drain")), "jobs": len(view["jobs"]),
                  "collectionDeadline": deadline, "diskHeld": bool((view.get("disk") or {}).get("heldSince"))}


def keeper_rows(root):
    import queue_keeping

    rows = []
    for read, reason in ((queue_keeping.keeper_issues, "check keeper decision"),
                         (queue_keeping.keeper_pending, "reconcile in-flight action")):
        for issue in read(root):
            identity = hashlib.sha256(json.dumps([issue.get(k) for k in ("action", "key", "occurrence")]).encode()).hexdigest()
            jobs = [j for j in issue.get("jobs") or [] if name(j)]
            job = jobs[0] if jobs else None
            rows.append(item(f"keeper/{identity}", "attention", "watcher", name(issue.get("state")) or "unknown",
                             reason, f"{JOBS} {job}" if job else JOBS, action=name(issue.get("action")),
                             job=job, affected=len(jobs), issue=name(issue.get("reason"))))
    return rows
