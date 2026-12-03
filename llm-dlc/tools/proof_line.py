"""Bounded dispatch for the contiguous Proof Workflow entries at the head of the watcher's queue."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2] / "jobs"))
import immutable

STAGES = ("generate", "setup", "domain")
# The spend cap (`maxSpendCents`) is held against what the phases' turns reported (session_costs.py, through the
# budget's `spent`), not against a flat charge. A phase that has reported nothing yet, or is still running, is charged
# a **reservation** instead: its stage's own (`generateReserveCents`, `setupReserveCents`, `domainReserveCents`), or
# `phaseCents` where that is 0. The stages' defaults are the upper end of what a phase of each kind cost on
# 2026-12-03 (a generation $7 to $11, a setup $6 to $16, a domain cycle $30 to $76 and up to $118): a reservation
# under the real cost admits more at once than the cap allows, and one over it only delays an admission until the
# phase has ended and its real cost stands in its place. Until 2026-12-04 `phaseCents` (500) was the whole charge of
# a phase, whatever it cost, and a queue that stored its policy before then still holds that key: it is kept, and
# read only for a stage whose own reservation is set to 0.
DEFAULTS = {"mode": "pipeline", "generate": 1, "setup": 1, "domain": 1, "sessions": 3, "cpus": 8,
            "memoryGiB": 48, "memoryFloorGiB": 8, "downloads": 2, "spoolGiB": 24, "high": 3, "low": 1,
            "projectShare": 2, "maxStarts": 100, "sessionCPUs": 2, "sessionGiB": 8, "sessionSpoolGiB": 1,
            "proofReserveCPUs": 1, "proofReserveGiB": 2, "phaseCents": 500, "maxSpendCents": 50000,
            "generateReserveCents": 1200, "setupReserveCents": 1600, "domainReserveCents": 7600}


def configured(settings):
    values = dict(DEFAULTS)
    for key, value in settings.items():
        if key not in values:
            raise ValueError(f"unknown assembly control {key}")
        values[key] = str(value) if key == "mode" else int(value)
    if values["mode"] not in ("pipeline", "drain", "serial"):
        raise ValueError("mode must be pipeline, drain or serial")
    if any(type(v) is int and v < 0 for v in values.values()) or min(values[k] for k in (*STAGES, "sessions", "high", "projectShare", "sessionCPUs", "sessionGiB")) < 1:
        raise ValueError("invalid stage or machine capacity")
    if values["low"] >= values["high"]:
        raise ValueError("the low-water mark must be below the high-water mark")
    return values


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def reservation(policy, stage):
    """What a phase of this stage is charged before its turns have reported anything."""
    own = policy.get(f"{stage}ReserveCents", DEFAULTS.get(f"{stage}ReserveCents", 0)) if stage in STAGES else 0
    return own or policy.get("phaseCents", DEFAULTS["phaseCents"])


def charge_of(phase):
    """What one phase counts against the spend cap. Once it has ended with every turn's cost known: exactly what its
    turns reported. While it runs, when it reported nothing, and when a turn of it ended with no cost reported (the
    client gave none, or the turn was ended from outside): what was reported or its reservation, whichever is more."""
    reported, reserved = phase.get("reportedCents"), phase.get("reservedCents", 0)
    if reported is None:
        return reserved
    if phase.get("open") or phase.get("unknownTurns") or not phase.get("turns"):
        return max(reported, reserved)
    return reported


def phases_of(ledger):
    """The ledger's phases by run. A ledger written before 2026-12-04 has charges alone: each is kept as it stands."""
    phases = ledger.setdefault("phases", {})
    for run, cents in ledger.get("charges", {}).items():
        phases.setdefault(run, {"stage": None, "reservedCents": cents, "admissions": 1, "open": False})
    return phases


def settle_spend(ledger, budget=None, policy=None):
    """Bring every phase's charge up to what its run's turns have reported by now, and say where the cap stands.
    Called before anything is admitted and after every landing, so a cost counts as soon as its turn reported it."""
    phases, charges = phases_of(ledger), ledger.setdefault("charges", {})
    for run, phase in phases.items():
        said = budget.spent(run) if budget is not None and hasattr(budget, "spent") else None
        if isinstance(said, dict) and said.get("turns"):
            phase.update(reportedCents=int(said["cents"]), turns=int(said["turns"]), unknownTurns=int(said.get("unknownTurns") or 0),
                         basis=said.get("basis") or "the run's turns")
        charges[run] = charge_of(phase)
    total = sum(charges.values())
    reported = sum(p.get("reportedCents") or 0 for p in phases.values())
    return {"chargedCents": total, "reportedCents": reported, "reservedBeyondReportedCents": total - reported,
            "openPhases": sum(1 for p in phases.values() if p.get("open")),
            "unknownTurns": sum(p.get("unknownTurns") or 0 for p in phases.values()),
            **({"capCents": policy["maxSpendCents"]} if policy else {})}


def group(directory):
    return "/".join(directory.split("/")[2:4])


def prefix(entries):
    out = []
    for entry in entries:
        if entry["state"] in ("done", "removed"):
            continue
        if not entry.get("project"):
            break
        out.append(entry)
    return out


def choose(rows, policy, ledger, held=False):
    """Select one boundary at a time. Counts active controllers once, including starters awaiting recovery."""
    live = [r for r in rows if r.get("active")]
    active = Counter(r["stage"] for r in live)
    ready = [r for r in rows if not r.get("active") and r["stage"] == "domain" and not r.get("why")]
    ahead = [r for r in rows if (r.get("active") and r["stage"] == "generate")
             or (r["stage"] == "setup" and not r.get("why"))] + ready
    depth = len(ahead)
    paused = ledger.get("paused", False)
    if depth >= policy["high"]:
        paused = True
    elif depth <= policy["low"]:
        paused = False
    ledger.update(paused=paused, ready=len(ready), ahead=depth)
    if held:
        return None, "queue held"
    if len(live) >= policy["sessions"]:
        return None, "session capacity"
    if ledger.get("starts", 0) >= policy["maxStarts"]:
        return None, "configured model admission budget exhausted"
    spent, cap = sum(ledger.get("charges", {}).values()), policy["maxSpendCents"]
    if spent >= cap:
        return None, f"configured model spend budget exhausted: {spent} of {cap} cents are charged"
    mode = policy["mode"]
    if mode == "drain":
        if live:
            return None, "draining active stages"
        mode = "serial"
    if mode == "serial" and live:
        return None, "serial controller in use"
    share = Counter(group(r["case"]) for r in ahead)
    candidates = []
    for r in rows:
        stage = r["stage"]
        if r.get("active") or r.get("why") or active[stage] >= policy[stage]:
            continue
        if mode == "serial" and r["case"] != rows[0]["case"]:
            continue
        if stage == "generate" and (paused or share[group(r["case"])] >= policy["projectShare"]):
            continue
        if stage == "setup" and not r.get("unblocks") and len(ready) >= policy["high"]:
            continue
        priority = 0 if r.get("unblocks") else {"domain": 1, "setup": 2, "generate": 3}[stage]
        candidates.append((priority, r["age"], r["case"], r))
    if not candidates:
        return None, "waiting for a case's gates or a stage slot"
    best = min(candidates, key=lambda x: x[:3])[-1]
    # The phase that is next by priority must fit with its reservation. A cheaper phase behind it is not started in
    # its place: a setup whose domain phase can no longer be paid for would be spent for nothing.
    if spent + reservation(policy, best["stage"]) > cap:
        return None, (f"configured model spend budget exhausted: {spent} of {cap} cents are charged, and the next "
                      f"{best['stage']} phase reserves {reservation(policy, best['stage'])}")
    return best, None


def stamp(entry, pair, tools):
    if "generation" not in entry:
        entry["toolRevision"] = tools
        entry["generation"] = digest([entry["project"], pair.get("before"), pair.get("after"), tools, entry.get("profile", [])])


def registered_questions(root, entry, brief):
    """Recover the generator's actual predictions. A setup stop can be reported without inventing claims."""
    directory = root / entry["project"]
    pair = json.loads((directory / "comparison.json").read_bytes())
    if pair.get("blocker"):
        return {"firstBlocker": pair["blocker"], "questions": []}
    if pair.get("routingSha256"):
        import project_routing
        decision = project_routing.checked(directory, pair)
        if decision["decision"] == "open":
            return {"questions": [], "routingSha256": pair["routingSha256"], "firstBlocker": decision["firstBlocker"]}
        if not (directory / "plan.json").is_file():
            raise ValueError("freeze the routed project plan, prerequisites and controls before setup")
    if (directory / "plan.json").is_file():
        from project_evidence import registered_plan
        plan = registered_plan(directory, pair)
        if plan.get("route", {}).get("kind") == "pinned-source":
            return {"disposition": "pinned-source", "routingSha256": pair["routingSha256"], "questions": []}
        questions = [{k:r[k] for k in ("id","role","statement","domain","basis","subjectId","method","control","falsifier")
                      if k in r} for r in plan["claims"]]
        if plan.get("blocker"):
            return {"firstBlocker": plan["blocker"], "questions": questions}
    else:
        questions = []
        for row in brief.splitlines():
            cells = [c.strip() for c in row.strip().strip("|").split("|")]
            if not row.strip().startswith("|") or len(cells) < 4:
                continue
            role = re.search(r"\b(intent|control|preservation|challenge|variation|remaining defect)\b", cells[0], re.I)
            if role and all(cells[:4]):
                questions.append({"id": cells[0], "role": role[0].lower(), "statement": cells[2],
                                  "domain": cells[1], "basis": cells[3]})
    roles = {r["role"].lower() for r in questions}
    if "intent" not in roles or not roles.intersection({"control","preservation"}):
        raise ValueError("generation owes a registered intent and unchanged control with their input and independent basis")
    return {"questions": questions}


def scoped(entry, run, token):
    if entry.get("generation") != token or run not in entry.get("runs", {}).values():
        raise ValueError("acknowledgment must name this case's run and generation")


def handoff(root, entry):
    directory = root / entry["project"]
    try:
        pair = json.loads((directory / "comparison.json").read_bytes())
        if pair.get("blocker"):
            return None, pair["blocker"]
        frozen = directory / "assembly" / entry["generation"] / "brief.md"
        authored = frozen.read_bytes()
        if hashlib.sha256(authored).hexdigest() != entry.get("briefSha256"):
            return None, "the registered brief differs from its frozen questions"
        current = (root / entry["copy"]).read_bytes()
        if current.split(b"\n## Setup record", 1)[0].rstrip() != authored.split(b"\n## Setup record", 1)[0].rstrip():
            return None, "the case brief changed after generation"
        raw = (directory / "handoff.json").read_bytes()
        bound = json.loads(raw)
        if bound["revisions"] != {"parent": pair["before"], "fix": pair["after"]} or bound["url"] != pair["url"]:
            return None, "the setup handoff belongs to a different comparison"
        if pair.get("routingSha256"):
            import project_routing
            decision = project_routing.checked(directory, pair)
            if decision["decision"] == "scope":
                return None, "this source disposition completes at publication"
            if decision["decision"] == "open":
                return None, decision["firstBlocker"]
        if hashlib.sha256((root / bound["lock"]).read_bytes()).hexdigest() != bound["lockSha256"]:
            return None, "the input lock changed after setup"
        if not bound["tasks"] or any(t["jobStatus"] != "passed" or not t["receiptKey"] or not t["jobReceiptSha256"] for t in bound["tasks"]):
            return None, "the original deployment needs its exact passed task receipt"
        if pair.get("routingSha256"):
            from project_evidence import registered_plan
            import project_environment
            roles = project_environment.admission(root, pair, registered_plan(directory, pair), bound)
            if not roles["eligible"]:
                return None, next(iter(roles["blocked"].values()), "no eligible question in the registered domain")
        else:
            roles = {}
        # An approved parent-test failure is already reflected in the setup task's fulfillment.
        return {"handoffSha256": hashlib.sha256(raw).hexdigest(), "receiptKeys": [t["receiptKey"] for t in bound["tasks"]],
                **({"environments": roles} if roles else {})}, None
    except (ValueError, OSError, KeyError, TypeError) as exc:
        stop = directory / "setup-stop.json"
        if stop.is_file():
            return None, json.loads(stop.read_bytes()).get("firstBlocker", str(exc))
        return None, f"original deployment handoff unavailable: {exc}"


def snapshot(root, rows, run_state, steps, settings, now, awaited=None):
    """AWAITED gives, for an entry that has not started, why the queue starts nothing for it yet (the run that
    submitted it produces its review itself and has not landed: brief_queue.generator_wait), or None."""
    work, boundaries = [], []
    for i, entry in enumerate(rows):
        due = next((n for n in steps(settings(entry)) if n not in entry["done"]), "complete")
        if due in ("brief", "notes", "checkpoint", "cleanup", "complete"):
            boundaries.append((entry, due))
            continue
        stage, edge = due.split("-")
        run = entry["runs"].get(stage)
        parked = entry.get("parked") or {}
        current = (run_state(root, run) if run else "none")
        active = edge == "land" and not parked
        if edge == "land" and current == "stopped" and entry.get("finished") == [run, entry["generation"]]:
            boundaries.append((entry, due))
            continue
        why = entry.get("supersededBy") and "superseded by " + entry["supersededBy"]
        if parked:
            why = "waiting for readiness " + parked["key"]
        if edge == "start" and not why and awaited:
            # Not a slot it holds and not a start: the entries behind it stay eligible (choose skips a row with a reason).
            why = awaited(entry)
        if stage == "setup" and edge == "start" and not why:
            import project_routing
            directory = root / entry["project"]
            pair = json.loads((directory / "comparison.json").read_bytes())
            decision = project_routing.checked(directory, pair)
            if decision and decision["decision"] == "open":
                why = decision["firstBlocker"]
        if stage == "domain" and edge == "start" and not why:
            _, why = handoff(root, entry)
            if not why:
                entry.setdefault("readySince", now())
        work.append(dict(case=entry["project"], name=entry["name"], stage=stage, age=entry.get("readySince") or entry.get("added") or str(i),
                         active=active, why=why, run=run, state=current, due=due,
                         unblocks=bool(entry.get("unblocks"))))
    return work, boundaries


def marker(entry, root, kind):
    pair = json.loads((root / entry["project"] / "comparison.json").read_bytes())
    scope = {"case": entry["project"], "generation": entry["generation"], "producer": entry["runs"].get(kind) or
             (entry["name"] if kind == "domain" else entry["name"] + "-" + kind)}
    if pair.get("setup", {}).get("created"):
        scope["setup"] = str(Path(pair["setup"]["request"]).parent)
    return scope


def event(root, entry, action, stage, run, **fields):
    import immutable
    # A single generation may park on several distinct readiness operations.
    payload = {"schema": "proof-line-event/v1", "case": entry["project"], "generation": entry["generation"],
               "toolRevision": entry["toolRevision"], "profile": entry.get("profile", []), "producer": run,
               "stage": stage, "action": action, **fields}
    key = digest([run, stage, action, fields.get("operation")])
    path = root / entry["project"] / "assembly" / entry["generation"] / (key + ".json")
    immutable.publish(path, immutable.encoded(payload))
    return str(path.relative_to(root))


def resume_record(root, entry, key, run, action):
    return root / entry["project"] / "assembly" / entry["generation"] / (digest([run, "domain", action, key]) + ".json")


def charge_admission(ledger, policy, run, continuation, stage=None):
    """Count one admission of a run (its start, or one continuation of a parked run) once, and reserve for it. The
    run's charge is then its reservation until its turns report (settle_spend): a run that is continued is one run
    with one record of turns, so what it cost is never counted a second time."""
    token = digest([run, continuation])
    admissions = ledger.setdefault("admissions", {})
    if token not in admissions:
        admissions[token] = run
        ledger["starts"] = ledger.get("starts", 0) + 1
        phase = phases_of(ledger).setdefault(run, {"stage": stage, "reservedCents": 0, "admissions": 0})
        phase.update(reservedCents=phase.get("reservedCents", 0) + reservation(policy, stage),
                     admissions=phase.get("admissions", 0) + 1, open=True)
        ledger.setdefault("charges", {})[run] = charge_of(phase)


def admit(root, data, api, budget, *, acknowledge=None, parked=None, resume=None, tools=None):
    """Called with the single queue lock. The controller itself refuses a second live run of a given name."""
    policy = {**DEFAULTS, **data["assembly"]}  # a policy stored before a control existed takes that control's default
    ledger = data.setdefault("assemblyLedger", {})
    report = {"workflow": "Proof Workflow", "startedRuns": [], "steps": [], "done": [], "blocked": {}}
    report["spend"] = settle_spend(ledger, budget, policy)
    if acknowledge:
        run, generation = acknowledge
        for e in data["entries"]:
            for kind, prior in e.get("runs", {}).items():
                if prior == run and e.get("generation") == generation and kind + "-land" in e["done"]:
                    report["alreadyFinished"] = run
                    return report
    skipped = set()
    while entries := prefix(data["entries"]):
        for entry in entries:
            if "generation" not in entry:
                pair = json.loads((root / entry["project"] / "comparison.json").read_bytes())
                entry["profile"] = [{"path": p, "sha256": immutable.digest((root / p).read_bytes())}
                                    for p in pair.get("projectHints", [])]
                stamp(entry, pair, tools or api.landing.commit_id(root, "@-"))
            if entry.get("parked") and hasattr(budget, "legs"):
                key, run = entry["parked"]["key"], entry["parked"]["run"]
                intent = resume_record(root, entry, key, run, "resume-request")
                # A controller start may have completed immediately before the watcher lost the queue lock.
                if intent.is_file() and budget.legs(run) > json.loads(intent.read_bytes())["priorLegs"]:
                    saved = event(root, entry, "resume", "domain", run, operation=key)
                    api.commit(root, [saved], "Recover the resumed project phase", run)
                    charge_admission(ledger, policy, run, key, "domain")
                    entry.pop("resumeReady", None)
                    del entry["parked"]
        # Retire only work that has not begun. An older running generation keeps its own finish and receipt.
        obsolete = [e for e in entries if e.get("supersededBy") and not any(
            s + "-start" in e["done"] and s + "-land" not in e["done"] for s in STAGES) and "domain-land" not in e["done"]]
        if obsolete:
            for e in obsolete:
                e.update(state="removed", disposition="superseded", ended=api.now())
                path = event(root, e, "superseded", "queue", e["name"], successor=e["supersededBy"])
                api.commit(root, [path], "Retain the superseded project generation", e["supersededBy"])
            continue
        if acknowledge or parked or resume:
            run, token = (acknowledge or parked or resume)[:2]
            target = next((e for e in entries if run in e.get("runs", {}).values() and e["generation"] == token), None)
            if target is None:
                raise ValueError(f"no current handoff for {run} at generation {token}")
            scoped(target, run, token)
            stage = next(k for k, v in target["runs"].items() if v == run)
            if resume and resume_record(root, target, resume[2], run, "resume").is_file():
                report["alreadyResumed"] = run
                return report
            if stage + "-land" in target["done"]:
                raise ValueError("this phase already landed")
            if api.run_state(root, run) == "running":
                raise ValueError(f"{run} is still running")
            if parked:
                key = parked[2]
                if not re.fullmatch(r"[0-9a-f]{64}", key) or stage != "domain":
                    raise ValueError("parking requires the domain run and an exact readiness key")
                if not budget.owns(key, target["project"]):
                    raise ValueError("the requested operation belongs to a different comparison")
                target["parked"] = {"key": key, "run": run}
                saved = event(root, target, "park", stage, run, operation=key)
                api.commit(root, [saved], "Park a project on its own prerequisite", f"{run} awaits readiness {key}.")
                budget.release(run)
            elif resume:
                key = resume[2]
                if target.get("parked") != {"key": key, "run": run} or not budget.ready(key):
                    raise ValueError("this parked run has no matching published readiness receipt")
                target["resumeReady"] = key
            else:
                target["finished"] = [run, token]
            acknowledge = parked = resume = None
        def settings(e):
            return {**api.effective(data, e), "workspace": "proof-line-" + digest(e["project"])[:18], "cycles": "1",
                    "session": "new", "generateSession": "new", "memory": str(policy["sessionGiB"]) + "G"}
        waits = getattr(api, "generator_wait", None)
        work, boundaries = snapshot(root, entries, api.run_state, api.steps_of, settings, getattr(api, "now", lambda: ""),
                                    (lambda e: waits(root, e)) if waits else None)
        for row in work:
            e = next(e for e in entries if e["name"] == row["name"])
            if e.get("resumeReady") and row["stage"] == "domain" and row["run"] == e["parked"]["run"]:
                row.update(why=None, active=False, unblocks=True)
            if row["why"]:
                report["blocked"][e["name"]] = row["why"]
        boundary = next(((e,n) for e,n in boundaries if (e["name"],n) not in skipped), None)
        if boundary:
            entry, due = boundary
            if due == "complete":
                entry["state"], entry["ended"] = "done", api.now()
                report["done"].append(entry["name"])
                if settings(entry).get("holdAfter") == "yes" and not data.get("hold"):
                    data["hold"] = {"since": api.now(), "by": entry["name"], "reason": "holdAfter"}
                continue
            try:
                if due == "brief":
                    questions = registered_questions(root, entry, (root / entry["brief"]).read_text())
                stop = api.step(root, data, entry, settings(entry), due, due.endswith("-land"))
            except (api.Problem, ValueError, OSError) as exc:
                stop = {"problem": str(exc)}
            if stop:
                report["blocked"][entry["name"]] = entry["problem"] = str(stop)
                skipped.add((entry["name"], due))
                continue
            entry["done"].append(due)
            entry.pop("problem", None)
            if due.endswith("-land"):
                kind = due.split("-")[0]
                run = entry["runs"][kind]
                budget.release(run)
                # The phase has ended: from here its charge is what its turns reported, if every one of them did.
                phases_of(ledger).setdefault(run, {"stage": kind, "reservedCents": 0, "admissions": 0})["open"] = False
                report["spend"] = settle_spend(ledger, budget, policy)
                recorded = event(root, entry, "finish", kind, run)
                api.commit(root, [recorded], "Record the completed project phase", f"{run} finished its pinned {kind} phase.")
                entry.pop("finished", None)
            if due == "brief" and entry.get("queued"):
                child = next(e for e in data["entries"] if e["name"] == entry["queued"])
                child.update(generation=entry["generation"], toolRevision=entry["toolRevision"], profile=entry.get("profile", []))
                if entry.get("supersededBy"):
                    child["supersededBy"] = entry["supersededBy"]
                child["briefSha256"] = hashlib.sha256((root / child["copy"]).read_bytes()).hexdigest()
                recorded = event(root, child, "freeze", "generate", entry["runs"].get("generate", entry["name"]), briefSha256=child["briefSha256"])
                frozen = Path(recorded).parent / "brief.md"
                immutable.publish(root / frozen, (root / child["copy"]).read_bytes())
                questions_path = frozen.with_name("questions.json")
                immutable.publish(root / questions_path, immutable.encoded(questions))
                api.commit(root, [recorded, str(frozen), str(questions_path)], "Freeze the generated project brief",
                           "The domain handoff uses these exact authored questions.")
            report["steps"].append(entry["name"] + " " + due)
            if due.endswith("-land") and getattr(api, "code_landed", lambda: False)():
                # The landing changed the queue's own code, which this call does not run: it takes no further step,
                # and its caller hands over to the landed code, which admits what is next (brief_queue.py, hand_over).
                report["codeLanded"] = True
                break
            continue
        for row in work:
            if (row["name"], row["due"]) in skipped:
                row["why"] = "awaiting another poll"
        row, why = choose(work, policy, ledger, bool(data.get("hold")))
        if row is None:
            report["next"] = why
            break
        entry = next(e for e in entries if e["name"] == row["name"])
        kind = row["stage"]
        scope = marker(entry, root, kind)
        run = scope["producer"]
        if why := budget.reserve(run, kind, policy):
            report["blocked"][entry["name"]] = why
            skipped.add((row["name"], row["due"]))
            continue
        events = {"briefSha256": entry.get("briefSha256")}
        if kind == "domain":
            bound, why = handoff(root, entry)
            if why:
                budget.release(run)
                report["blocked"][entry["name"]] = why
                skipped.add((row["name"], row["due"]))
                continue
            events.update(bound)
        try:
            continuation = entry.get("resumeReady")
            with budget.worker(scope):
                if entry.get("resumeReady"):
                    key = entry["resumeReady"]
                    saved = event(root, entry, "resume-request", kind, run, operation=key, priorLegs=budget.legs(run))
                    api.commit(root, [saved], "Register a single project continuation", run)
                    out = api.run_tool(root, "start", run)
                    saved = event(root, entry, "resume", kind, run, operation=key)
                    api.commit(root, [saved], "Record the resumed project phase", run)
                    del entry["resumeReady"], entry["parked"]
                else:
                    remembered = {k: data.get(k) for k in ("lastSession", "lastSessions", "lastSessionClient", "lastGenerateSession")}
                    # Project sessions are exclusive. A product brief resumes its own last session.
                    from copy import deepcopy
                    remembered = deepcopy(remembered)
                    try:
                        out = api.step(root, data, entry, settings(entry), row["due"], False) or {}
                    finally:
                        for key, value in remembered.items():
                            if value is None:
                                data.pop(key, None)
                            else:
                                data[key] = value
                    entry["done"].append(row["due"])
                    recorded = event(root, entry, "start", kind, run, **events)
                    api.commit(root, [recorded], "Record the admitted project phase",
                               f"{run} owns the {kind} phase of its pinned comparison.")
        except (api.Problem, ValueError, OSError) as exc:
            if api.run_state(root, run) == "none":
                budget.release(run)
            report["blocked"][entry["name"]] = entry["problem"] = str(exc)
            skipped.add((row["name"], row["due"]))
            continue
        charge_admission(ledger, policy, run, continuation, kind)
        report["startedRuns"].append({"case": entry["project"], "stage": kind, "run": run, "generation": entry["generation"]})
    report["spend"] = settle_spend(ledger, budget, policy)
    return report


def run_spent(root, run):
    """What a run's turns have reported so far, every one of them and each once (session_costs.py): {"cents",
    "turns", "unknownTurns"}, or None while no turn of it is on record. A run from before that record has its
    cycles' costs alone, where the watcher was asked about a cycle."""
    import session_costs
    import single_run
    state = single_run.Run(Path(root), run)
    said = session_costs.spent(state.dir)
    if said:
        return {"cents": said["cents"], "turns": said["turns"], "unknownTurns": said["unknownTurns"], "basis": "the run's turns"}
    costs = state.read().get("cycleCosts")
    if costs and all(isinstance(n, (float, int)) and not isinstance(n, bool) for n in costs.values()):
        return {"cents": session_costs.cents(sum(costs.values())), "turns": len(costs), "unknownTurns": 0,
                "basis": "the cycles the watcher was asked about"}
    return None


class HostBudget:
    def __init__(self, root):
        import sys
        sys.path.append(str(Path(__file__).resolve().parents[2] / "jobs"))
        import assembly_capacity
        import pipeline
        self.capacity = assembly_capacity
        self.root = Path(root)
        self.pipeline = pipeline
        config = pipeline.load_config()
        self.state = config["runner"]["state_dir"]
        if self.state.is_relative_to(pipeline.ROOT):
            self.state = self.root / self.state.relative_to(pipeline.ROOT)
        self.store = pipeline.readiness.Store(config["runner"]["readiness_dir"])

    def configure(self, policy):
        self.capacity.configure(self.state, policy)

    def reserve(self, run, stage, policy):
        req = self.capacity.demand(policy["sessionCPUs"], policy["sessionGiB"] * 2**30,
                                   spool=policy["sessionSpoolGiB"] * 2**30)
        return self.capacity.reserve(self.state, run, req, stage != "domain")

    def release(self, run):
        self.capacity.release(self.state, run)

    def spent(self, run):
        return run_spent(self.root, run)

    def legs(self, run):
        import single_run
        return len(single_run.Run(self.root, run).read().get("legs", []))

    def ready(self, key):
        receipt = self.store.receipt(key)
        return receipt and receipt.get("state") == "ready" and not self.store.verify(key)

    def owns(self, key, case):
        path = self.root / "verification/readiness" / (key + ".json")
        if not path.is_file():
            return False
        operation = json.loads(path.read_bytes())
        pair = json.loads((self.root / case / "comparison.json").read_bytes())
        describes = operation.get("describes", {})
        return (self.pipeline.readiness.key(operation) == key and describes.get("pullRequest") == pair["url"]
                and describes.get("revisions") == {"parent": pair["before"], "fix": pair["after"]})

    @staticmethod
    def worker(scope):
        import contextlib
        @contextlib.contextmanager
        def scoped_env():
            previous = os.environ.get("ITL_PROOF_SCOPE")
            os.environ["ITL_PROOF_SCOPE"] = json.dumps(scope)
            try:
                yield
            finally:
                if previous is None:
                    del os.environ["ITL_PROOF_SCOPE"]
                else:
                    os.environ["ITL_PROOF_SCOPE"] = previous
        return scoped_env()
