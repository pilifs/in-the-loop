"""Bounded dispatch for the contiguous Proof Workflow entries at the head of the watcher's queue."""
from __future__ import annotations

import queue_state
import run_record

import contextlib
import hashlib
import json
import os
import re
import sys
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2] / "jobs"))
import immutable

import dead_letter
import families
import proving
import rounds
import project_pr
import project_routing
import run_common
import worker_view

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
            "memoryGiB": 48, "memoryFloorGiB": 8, "downloads": 5, "spoolGiB": 24, "high": 3, "low": 1,
            "projectShare": 2, "maxStarts": 100, "sessionCPUs": 2, "sessionGiB": 8, "sessionSpoolGiB": 1,
            "proofReserveCPUs": 1, "proofReserveGiB": 2, "phaseCents": 500, "maxSpendCents": 50000,
            "generateReserveCents": 1200, "setupReserveCents": 1600, "domainReserveCents": 7600,
            # Since 2026-12-04 (in-the-loop-proof-workflow-operations). `inFlight`: how many cases may be open at once,
            # across every stage, a phase that waits on its jobs included (0: twice `sessions`, so that every running
            # slot can be filled while as many cases again wait on their jobs); the stages' own numbers (`generate`,
            # `setup`, `domain`) and `sessions` count the phases with an agent at work alone. `autoLand`: 1, a phase whose run
            # ended by itself with nothing of its own outstanding is landed by the dispatcher; 0, it waits for
            # `next --finish`, as every phase did until then. `limitScope`: what `maxSpendCents` and `maxStarts` are
            # held against: the current `wave` (from the first admission after the line had no Proof Workflow entry
            # left to the next time it has none), the candidate's submitted `batch`, the last `limitHours` hours
            # (`period`), or everything the ledger ever counted (`lifetime`, which is all there was until then, so
            # every later wave needed a person to raise both). Either limit may be `unlimited`.
            "inFlight": 0, "autoLand": 1, "limitScope": "wave", "limitHours": 24,
            # Since 2026-12-05 (in-the-loop-parent-child-assembly-operations): the queue works for one family of
            # entries at a time (families.py). `bauQuantum`: how many entries not yet begun one turn of the standalone
            # pull requests takes (0: all that are queued when the turn begins). `familyPassLimit`: how often a family
            # that is ready is passed over for one before it in the queue's order, before it goes first. `familyYield`:
            # `blocked`, a family gives its turn up early only when nothing of it can go on without a person, the
            # budget or a stalled prerequisite; `jobs`, also when all it waits for is its own jobs.
            "bauQuantum": 0, "familyPassLimit": 3, "familyYield": "blocked"}
UNLIMITED = "unlimited"
LIMITS = ("maxSpendCents", "maxStarts")
WORDS = {"mode": ("pipeline", "drain", "serial"), "limitScope": ("wave", "batch", "period", "lifetime"),
         "familyYield": ("blocked", "jobs")}


def configured(settings):
    values = dict(DEFAULTS)
    for key, value in settings.items():
        if key not in values:
            raise ValueError(f"unknown assembly control {key}")
        if key in WORDS:
            values[key] = str(value)
        elif key in LIMITS and str(value) == UNLIMITED:
            values[key] = UNLIMITED
        else:
            values[key] = int(value)
    for key, words in WORDS.items():
        if values[key] not in words:
            raise ValueError(f"{key} must be {', '.join(words[:-1])} or {words[-1]}")
    if any(type(v) is int and v < 0 for v in values.values()) or min(values[k] for k in (*STAGES, "sessions", "high", "projectShare", "sessionCPUs", "sessionGiB", "limitHours", "familyPassLimit")) < 1:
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


def intake_limit(link, ledger, reservation_cents):
    if not link or not reservation_cents:
        return None
    share = [link["sha256"], link["pool"]]
    charged = sum(charge_of(phase) for phase in ledger.get("phases", {}).values() if phase.get("intakeShare") == share)
    if charged + reservation_cents > link["capCents"]:
        return (f"configured model budget of the {link['pool']} intake share exhausted: {charged} of "
                f"{link['capCents']} cents charged, next reservation {reservation_cents}")
    return None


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
            if said.get("split"):  # where the turns' time went: tests, waits on jobs, the rest (session_costs.py)
                phase["split"] = said["split"]
        charges[run] = charge_of(phase)
    total = sum(charges.values())
    reported = sum(p.get("reportedCents") or 0 for p in phases.values())
    # `chargedCents` and `starts` are the ledger's lifetime totals, kept for reports whatever the limits are held
    # against; `scope` says what the limits count (scope_usage), which is what an admission is refused for.
    scoped = {}
    if policy:
        starts, cents = scope_usage(ledger, policy)
        scoped = {"capCents": policy["maxSpendCents"], "maxStarts": policy["maxStarts"], "starts": ledger.get("starts", 0),
                  "scope": {"limits": policy.get("limitScope", "lifetime"), "starts": starts, "chargedCents": cents,
                            **({"wave": ledger["wave"]} if ledger.get("wave") else {})}}
    return {"chargedCents": total, "reportedCents": reported, "reservedBeyondReportedCents": total - reported,
            "openPhases": sum(1 for p in phases.values() if p.get("open")),
            "unknownTurns": sum(p.get("unknownTurns") or 0 for p in phases.values()), **scoped}


def scope_usage(ledger, policy, batch=None, epoch=None):
    """The starts and the cents that count against `maxStarts` and `maxSpendCents`, by the policy's `limitScope`. A
    start counts where it was admitted. A phase's whole charge counts where the phase was first admitted, so a run
    continued in a later wave is not paid for twice. A ledger from before admissions were logged (2026-12-04) has
    lifetime totals alone: its phases count for `lifetime` and for nothing narrower."""
    scope = policy.get("limitScope", "lifetime")
    charges = ledger.get("charges", {})
    if scope == "lifetime":
        return ledger.get("starts", 0), sum(charges.values())
    log = ledger.get("admissionLog") or []
    if scope == "wave":
        wave = ledger.get("wave") or {}
        inside = (lambda row: row.get("wave") == wave.get("n")) if wave.get("open") else (lambda row: False)
    elif scope == "batch":
        inside = lambda row: row.get("batch") == batch  # no batch found: limited with the others of none
    else:
        import time
        since = (time.time() if epoch is None else epoch) - policy.get("limitHours", DEFAULTS["limitHours"]) * 3600
        inside = lambda row: (row.get("epoch") or 0) >= since
    first = {}
    for row in log:
        first.setdefault(row["run"], row)
    return (sum(1 for row in log if inside(row) and not row.get("leg")),
            sum(charges.get(run, 0) for run, row in first.items() if inside(row)))


def in_flight_cap(policy):
    """How many cases may be open at once: the policy's `inFlight`, or twice its sessions where that is 0."""
    return policy.get("inFlight") or 2 * policy.get("sessions", DEFAULTS["sessions"])


def cases_in_flight(data, member=None):
    """The cases that are open: something of the case has begun (a run, a step, a generation that is done) and
    something of it is not done. A case set aside in the dead-letter list is not in the queue's entries and is not
    counted: it waits for a person, and the cap is there for what the dispatcher keeps opening. With MEMBER (the test
    of the entries this dispatch works on: the active family's), only those cases: a parked family's open cases wait
    with it, and must not keep the active family from opening its own."""
    began, unfinished = set(), set()
    for e in data["entries"]:
        if e.get("state") == "removed" or not e.get("project"):
            continue
        if member and e.get("state") != "done" and not member(e):
            continue
        if e["state"] == "done" or e.get("runs") or e.get("done"):
            began.add(e["project"])
        if e["state"] != "done":
            unfinished.add(e["project"])
    return began & unfinished


def group(directory):
    """Older replays have only a case path. Locate the project root even under a loop prefix."""
    parts = Path(directory).parts
    for i, part in enumerate(parts[:-2]):
        if part == "projects" and i and parts[i - 1] in ("verification", "java-verification", "java-formal-verification"):
            return "/".join(parts[i + 1:i + 3]).lower()
    return str(directory)  # An opaque case or whole-brief phase is its own group.


def project_id(root, directory, pair=None):
    """Share generation slots across all PRs and assessments of the pinned upstream repository."""
    try:
        if pair is None:
            pair = json.loads((root / directory / "comparison.json").read_bytes())
        owner, repo, _ = project_pr.identity(pair["url"])
        return f"{owner}/{repo}"
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        # Legacy rows and incomplete comparisons still participate in scheduling. The existing gates
        # decide whether an actual comparison can launch.
        return group(directory)


def prefix(entries, member=None):
    """The Proof Workflow entries the dispatcher works on: those at the head of the queue, up to the first brief.
    With MEMBER (families.in_scope: the active family's entries, without a brief whose round is out), every other
    entry is passed over, so a brief that waits for the round it delegated does not stand before its own cases."""
    out = []
    for entry in entries:
        if entry["state"] in ("done", "removed"):
            continue
        if member and not member(entry):
            continue
        if not entry.get("project"):
            break
        out.append(entry)
    return out


def held_for_scope(data, entry):
    """Why an entry that has not begun waits for another's write, or for a position it comes after: (why, record) or
    (None, None). An entry may declare what it writes beyond its own case (`work.writes`: a shared helper, an asset
    index); one writer at a time is admitted for an overlapping scope, whatever the two entries' types. Reading a
    frozen asset is declared nowhere and overlaps nothing. An entry that waits holds nobody up: the dispatcher goes
    on to every compatible entry behind it."""
    work = entry.get("work") or {}
    began = lambda e: bool(e.get("runs") or e.get("done") or e.get("generatedBy"))   # a generated brief carries a case that began
    if began(entry):
        return None, None   # it has begun: it holds its scope until it is done
    if out := rounds.unreleased(data, entry):
        return (f"round {out[1]} of {out[0]} is not released yet: nothing of a round starts before each of its memberships has "
                f"its entry and its record"), {"release": out[1], "by": out[0]}
    mine = work.get("writes") or []
    for other in data["entries"]:
        if other is entry or other.get("state") in ("done", "removed") or not began(other):
            continue
        clash = rounds.overlap(mine, (other.get("work") or {}).get("writes") or [])
        if clash:
            return (f"waits for {other['name']} to land its write to {clash[0][1]}: this entry writes {clash[0][0]}, and one "
                    f"writer at a time is admitted for an overlapping scope"), {"by": other["name"], "scope": clash[0][1], "mine": clash[0][0]}
    member = entry.get("member") or {}
    for slot in work.get("after") or []:
        # The position's case is carried by its generation entry and then by the brief that entry generated: it has
        # settled when neither is unfinished here (a case set aside in the dead-letter list holds nobody up).
        before = next((o for o in data["entries"] if (o.get("member") or {}).get("slot") == slot and o.get("state") not in ("done", "removed")
                       and (o["member"].get("parent"), o["member"].get("round")) == (member.get("parent"), member.get("round"))), None)
        if before is not None:
            return f"comes after {slot} of its round ({before['name']}), which has not settled", {"after": slot, "by": before["name"]}
    return None, None


def choose(rows, policy, ledger, held=False, usage=None, in_flight=None):
    """Select one boundary at a time. Counts active controllers once, including starters awaiting recovery. USAGE
    gives the starts and cents that count against the limits (for a row's batch when the limits are per batch);
    IN_FLIGHT is how many cases are open, for the cap on them."""
    if held:
        # Observing a held queue must not change which side of the high/low watermark it resumes on.
        return None, "queue held"
    usage = usage or (lambda row=None: (ledger.get("starts", 0), sum(ledger.get("charges", {}).values())))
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
    if len(live) >= policy["sessions"]:
        return None, "session capacity"
    per_batch = policy.get("limitScope") == "batch"
    cap, most = policy["maxSpendCents"], policy["maxStarts"]
    started, spent = usage()
    # A limit that is reached stops what would count against it: a new start, a new reservation. A phase whose jobs
    # are back is neither (charge_admission, `leg`), and is continued all the same: left waiting it would keep its
    # case open and the wave from ending, for a limit it does not touch.
    exhausted = None
    if not per_batch and most != UNLIMITED and started >= most:
        exhausted = "configured model admission budget exhausted"
    elif not per_batch and cap != UNLIMITED and spent >= cap:
        exhausted = f"configured model spend budget exhausted: {spent} of {cap} cents are charged"
    if exhausted and not any(r.get("resume") and not r.get("ownerContinue") and not r.get("active") and not r.get("why") for r in rows):
        return None, exhausted
    mode = policy["mode"]
    if mode == "drain":
        if live:
            return None, "draining active stages"
        mode = "serial"
    if mode == "serial" and live:
        return None, "serial controller in use"
    def project(row):
        return row.get("projectId") or group(row["case"])

    share = Counter(project(r) for r in ahead)
    candidates, capped, spent_out = [], False, None
    for r in rows:
        stage = r["stage"]
        if r.get("active") or r.get("why") or active[stage] >= policy[stage]:
            continue
        if exhausted and (not r.get("resume") or r.get("ownerContinue")):
            continue
        if r.get("opens") and in_flight is not None and in_flight >= in_flight_cap(policy):
            capped = True  # a case that is not open yet: nothing new while the open ones are at their cap
            continue
        if not r.get("resume") or r.get("ownerContinue"):
            limit = intake_limit(r.get("mergeIntake"), ledger, reservation(policy, stage))
            if limit:
                spent_out = limit
                continue
        if per_batch and (not r.get("resume") or r.get("ownerContinue")):
            b_started, b_spent = usage(r)
            if (most != UNLIMITED and b_started >= most) or (cap != UNLIMITED and b_spent + reservation(policy, stage) > cap):
                spent_out = (f"configured model budget of the batch {str(r.get('batch'))[:12]} exhausted: {b_started} "
                             f"start(s), {b_spent} of {cap} cents are charged")
                continue
        if mode == "serial" and r["case"] != rows[0]["case"]:
            continue
        if stage == "generate" and (paused or share[project(r)] >= policy["projectShare"]):
            continue
        if stage == "setup" and not r.get("unblocks") and len(ready) >= policy["high"]:
            continue
        # A phase whose jobs are back goes first: its case is open, and holds a workspace and its jobs' disk.
        priority = 0 if r.get("unblocks") or r.get("resume") else {"domain": 1, "setup": 2, "generate": 3}[stage]
        candidates.append((priority, r["age"], r["case"], r))
    if not candidates:
        if capped:
            return None, (f"cases in flight are at their cap: {in_flight} of {in_flight_cap(policy)} are open, "
                          f"and nothing new is opened until one is done")
        return None, exhausted or spent_out or "waiting for a case's gates or a stage slot"
    best = min(candidates, key=lambda x: x[:3])[-1]
    if best.get("resume") and not best.get("ownerContinue"):
        return best, None  # a leg of an admitted phase: it reserves nothing more
    # The phase that is next by priority must fit with its reservation. A cheaper phase behind it is not started in
    # its place: a setup whose domain phase can no longer be paid for would be spent for nothing.
    if not per_batch and cap != UNLIMITED and spent + reservation(policy, best["stage"]) > cap:
        return None, (f"configured model spend budget exhausted: {spent} of {cap} cents are charged, and the next "
                      f"{best['stage']} phase reserves {reservation(policy, best['stage'])}")
    return best, None


def stamp(entry, pair, tools):
    if "generation" not in entry:
        queue_state.update_entry(entry, toolRevision=tools)
        queue_state.assign_generation(entry, digest([entry["project"], pair.get("before"), pair.get("after"), tools, entry.get("profile", [])]))


def registered_questions(root, entry, brief):
    """Recover the generator's actual predictions. A setup stop can be reported without inventing claims."""
    directory = root / entry["project"]
    pair = json.loads((directory / "comparison.json").read_bytes())
    if pair.get("blocker"):
        return {"firstBlocker": pair["blocker"], "questions": []}
    if pair.get("routingSha256"):
        decision = project_routing.checked(directory, pair)
        if decision["decision"] == "open":
            return {"questions": [], "routingSha256": pair["routingSha256"], "firstBlocker": decision["firstBlocker"]}
        if not (directory / "plan.json").is_file():
            raise ValueError("freeze the routed project plan, prerequisites and controls before setup")
    if (directory / "plan.json").is_file():
        from project_evidence import check_readback_pins, pinned_runtime, registered_plan
        plan = registered_plan(directory, pair)
        if plan.get("route", {}).get("kind") == "pinned-source":
            return {"disposition": "pinned-source", "routingSha256": pair["routingSha256"], "questions": []}
        questions = [{k:r[k] for k in ("id","role","statement","domain","basis","subjectId","method","control","falsifier")
                      if k in r} for r in plan["claims"]]
        if plan.get("blocker"):
            return {"firstBlocker": plan["blocker"], "questions": questions}
        pinned_runtime(root, plan)
        check_readback_pins(root, plan)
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
        import durable_brief
        cur_txt = current.decode("utf-8", errors="replace")
        auth_txt = authored.decode("utf-8", errors="replace")
        if durable_brief.is_durable_text(cur_txt) or durable_brief.is_durable_text(auth_txt):
            cur_body = durable_brief.strip_for_body(cur_txt).split("\n## Setup record", 1)[0].rstrip()
            auth_body = durable_brief.strip_for_body(auth_txt).split("\n## Setup record", 1)[0].rstrip()
            if cur_body != auth_body:
                return None, "the case brief changed after generation"
        elif current.split(b"\n## Setup record", 1)[0].rstrip() != authored.split(b"\n## Setup record", 1)[0].rstrip():
            return None, "the case brief changed after generation"
        raw = (directory / "handoff.json").read_bytes()
        bound = json.loads(raw)
        if bound["revisions"] != {"parent": pair["before"], "fix": pair["after"]} or bound["url"] != pair["url"]:
            return None, "the setup handoff belongs to a different comparison"
        if pair.get("routingSha256"):
            decision = project_routing.checked(directory, pair)
            if decision["decision"] == "scope":
                return None, SCOPE_NOTE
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


SCOPE_NOTE = "this source disposition completes at publication"


def snapshot(root, rows, run_state, steps, settings, now, awaited=None, phase=None):
    """AWAITED gives, for an entry that has not started, why the queue starts nothing for it yet (the run that
    submitted it produces its review itself and has not landed: brief_queue.generator_wait), or None.

    PHASE gives, for a phase whose run has stopped and that nobody acknowledged, where it stands and why: `ended`
    (it ended by itself with nothing of its own outstanding: its landing is due), `waiting` (its own jobs are out: it
    holds no running slot and no session), `resume` (they are back and it has not read them: it is continued when
    its stage has a running slot), or `attention` (it stopped in a way that takes judgment). Without PHASE such a
    phase is as it was until 2026-12-04: it holds its slot until `next --finish` names it.

    A row's `blocker` names the kind of a reason that stands until the line or a person changes something (the
    frozen routing, the domain gate): such an entry is set aside in the dead-letter list (dead_letter.py)."""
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
        if edge == "land" and current == "stopped" and entry.get("finished") == [run, entry["generation"]]:
            boundaries.append((entry, due))
            continue
        stands, said = (phase(entry, stage, run) if phase and edge == "land" and not parked and current == "stopped"
                        else (None, None))
        if stands == "ended":
            boundaries.append((entry, due))
            continue
        active = edge == "land" and not parked and stands is None
        why, blocker = entry.get("supersededBy") and "superseded by " + entry["supersededBy"], None
        if parked:
            why = "waiting for readiness " + parked["key"]
        if stands in ("waiting", "attention"):
            why = said
        intake = (entry.get("member") or {}).get("mergeIntake")
        if intake and not active and not why:
            from merge_intake import live_gate
            why = live_gate(root, intake)
        if edge == "start" and not why and awaited:
            # Not a slot it holds and not a start: the entries behind it stay eligible (choose skips a row with a reason).
            why = awaited(entry)
        pair = None
        if stage == "generate" and edge == "start" and not why and entry.get("project"):
            pair_path = root / entry["project"] / "comparison.json"
            if pair_path.is_file():
                pair = json.loads(pair_path.read_bytes())
                if pair.get("blocker"):
                    why, blocker = f"unresolved comparison blocker: {pair['blocker']}", "routing"
        if stage == "setup" and edge == "start" and not why:
            directory = root / entry["project"]
            pair = json.loads((directory / "comparison.json").read_bytes())
            decision = project_routing.checked(directory, pair)
            if decision and decision["decision"] == "open":
                why, blocker = decision["firstBlocker"], "routing"
        if stage == "domain" and edge == "start" and not why:
            _, why = handoff(root, entry)
            if not why:
                queue_state.mark_ready(entry, now())
            elif why != SCOPE_NOTE:
                blocker = "handoff"
        if intake and edge == "start" and not why:
            from merge_intake import effort_at
            try:
                effort_at(root, entry, stage)
            except (KeyError, OSError, ValueError) as exc:
                why, blocker = f"intake {stage} effort decision withheld: {exc}", "handoff"
        work.append(dict(case=entry["project"], name=entry["name"], stage=stage, age=entry.get("readySince") or entry.get("added") or str(i),
                         projectId=project_id(root, entry["project"], pair),
                         active=active, why=why, run=run, state=current, due=due, blocker=blocker,
                         waiting=stands == "waiting", resume=stands in ("resume", "owner-continue"),
                         ownerContinue=stands == "owner-continue", attention=stands == "attention",
                         blocked=said if stands == "resume" and isinstance(said, list) else None,
                         unblocks=bool(entry.get("unblocks")),
                         **({"mergeIntake": entry["member"]["mergeIntake"]} if (entry.get("member") or {}).get("mergeIntake") else {})))
    return work, boundaries


def marker(entry, root, kind):
    pair = json.loads((root / entry["project"] / "comparison.json").read_bytes())
    scope = {"case": entry["project"], "generation": entry["generation"], "producer": entry["runs"].get(kind) or
             (entry["name"] if kind == "domain" else entry["name"] + "-" + kind),
             # The family its jobs are labelled with (jobs/family_gate.py), and what it declared it writes beyond its
             # own case, which its landing admits (assembly_records.PHASE_RULES, `declared`).
             "family": families.key_of(entry)}
    if (entry.get("work") or {}).get("writes"):
        scope["writes"] = list(entry["work"]["writes"])
    if entry.get("view"):
        scope["view"] = {k: entry["view"].get(k) for k in ("name", "mode", "sha256")}
        if rounds.narrows(entry["view"]):
            # What its checkout hides (worker_view.py), for a view that asks to narrow: since 2026-12-06 no other
            # does. It goes to the run's start beside the scope and never into it: the scope is written into the
            # worker's own checkout, and must not list what the worker is not shown.
            try:
                scope["viewTree"] = worker_view.hidden(root, entry)
            except (worker_view.Problem, OSError) as exc:
                scope["viewTree"] = {"unresolved": str(exc), "view": scope["view"]}
    if pair.get("setup", {}).get("created"):
        scope["setup"] = str(Path(pair["setup"]["request"]).parent)
    return scope


def phase_plan(root, entry, stage):
    """Observe the registered plan before the controller can edit the comparison."""
    if stage == "generate":
        return None
    try:
        return immutable.digest((root / entry["project"] / "plan.json").read_bytes())
    except OSError:
        return None


def launch_choice(entry, kind, run, settings, out, plan_sha):
    """Only the acknowledged queue settings. Never publish a session, prompt, path or defaults inferred later."""
    import agent_client

    record = out.get("ranWith") or {}
    if (out.get("started") != run or record.get("entry") != entry["name"] or record.get("phase") != kind
            or record.get("kind") != "proof-" + kind):
        return None
    names = ("client", "model", "effort")
    keys = names if kind == "domain" else (kind + "Client", kind, kind + "Effort")
    given = record.get("settings") or {}
    requested = {name: given.get(k) for name, k in zip(names, keys, strict=True)}
    if (any(given.get(k) != settings.get(k) for k in keys)
            or any(not isinstance(v, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", v)
                   for v in requested.values()) or out.get("model") != requested["model"]):
        return None
    try:
        selected = agent_client.plan(**requested)
    except agent_client.Problem:
        return None
    return dict(schema="proof-launch-choice/v1", requested=requested, selectedInvocation=selected,
                planSha256=plan_sha)


def event(root, entry, action, stage, run, **fields):
    import immutable
    # A single generation may park on several distinct readiness operations.
    # An event is committed with its case: a blocker's words name files relative to the checkout, or with `~`.
    fields = run_common.portable_value(fields, root)
    payload = {"schema": "proof-line-event/v1", "case": entry["project"], "generation": entry["generation"],
               "toolRevision": entry["toolRevision"], "profile": entry.get("profile", []), "producer": run,
               "stage": stage, "action": action, **fields}
    key = digest([run, stage, action, fields.get("operation")])
    path = root / entry["project"] / "assembly" / entry["generation"] / (key + ".json")
    # After a lost queue write a second pass can find a running controller without
    # a new acknowledgement. Compare the common event bytes, keeping only its original
    # observation. Never invent a choice for an already recorded launch.
    if action == "start" and path.is_file() and "launchChoice" not in payload:
        previous = json.loads(path.read_bytes())
        if "reusedSetup" not in previous:
            payload.pop("reusedSetup", None)
        if "launchChoice" in previous:
            payload["launchChoice"] = previous["launchChoice"]
    immutable.publish(path, immutable.encoded(payload))
    return str(path.relative_to(root))


def resume_record(root, entry, key, run, action):
    return root / entry["project"] / "assembly" / entry["generation"] / (digest([run, "domain", action, key]) + ".json")


def charge_admission(ledger, policy, run, continuation, stage=None, *, batch=None, at=None, epoch=None, family=None, turn=None, intake=None):
    """Count one admission of a run (its start, or one continuation of a parked run) once, and reserve for it. The
    run's charge is then its reservation until its turns report (settle_spend): a run that is continued is one run
    with one record of turns, so what it cost is never counted a second time. Each admission is also a row of the
    ledger's log, with the wave it belongs to, its batch and its time: what the limits are held against by scope
    (scope_usage), while `starts` and `charges` stay the lifetime totals."""
    token = digest([run, continuation])
    admissions = ledger.setdefault("admissions", {})
    if token not in admissions:
        admissions[token] = run
        # A phase that went on after its jobs came back (`jobs-N`) is the phase that was admitted, in the session it
        # had: a leg of it, logged, and neither a start against `maxStarts` nor a second reservation. Waiting on
        # jobs is how a phase works, and six such waits must not read as a spent budget.
        leg = str(continuation or "").startswith("jobs-")
        if leg:
            ledger["continuations"] = ledger.get("continuations", 0) + 1
        else:
            ledger["starts"] = ledger.get("starts", 0) + 1
        wave = ledger.get("wave")
        if not wave or not wave.get("open"):
            wave = ledger["wave"] = {"n": (wave or {}).get("n", 0) + 1, "since": at, "open": True}
        if epoch is None:
            import time
            epoch = time.time()
        ledger.setdefault("admissionLog", []).append(
            {"run": run, "stage": stage, "wave": wave["n"], "batch": batch, "at": at, "epoch": round(epoch, 3),
             **({"continuation": continuation} if continuation else {}), **({"leg": True} if leg else {}),
             # The family that was active and its turn: recorded with the admission, in the one save that records it.
             **({"family": family, "turn": turn} if family else {})})
        phase = phases_of(ledger).setdefault(run, {"stage": stage, "reservedCents": 0, "admissions": 0})
        if intake:
            phase.setdefault("intakeShare", [intake["sha256"], intake["pool"]])
        phase.update(reservedCents=phase.get("reservedCents", 0) + (0 if leg and phase.get("reservedCents") else reservation(policy, stage)),
                     admissions=phase.get("admissions", 0) + 1, open=True)
        ledger.setdefault("charges", {})[run] = charge_of(phase)


@contextlib.contextmanager
def _untimed(root, run):
    yield lambda kind, name: contextlib.nullcontext()


# A setup phase that ended by itself is not always done: its agent may have ended its turn before its last job was
# collected, or with a record that says the setup is incomplete. Jackson Core #1825's setup ended at 16:15 on
# 2026-12-05 one minute after its rebuild job had finished and before that job's result was collected; the next poll
# found no job outstanding and none returned since, landed it, and the notes step then failed on an empty `## Setup
# record`. What a setup owes when it ends is asked of the queue (`api.setup_owes`: its record, and its record's own
# word on its plan), and the handoff a landing writes may send it back as well (brief_queue.step, `notes`). For each
# the same run is continued, in its session, as it is when its jobs return. Never twice for one kind, and
# OWED_LIMIT times at most: a setup that still owes after that lands as it is, and its entry is set aside with the
# reason, as before. A continuation is counted (`asked`) where it is made: by the dispatcher when it continues the
# run, by the notes step when it sends a landed setup back (whoever then continues it), and here when the run has
# had a leg since it was found to owe (the watcher continued it by hand, or a `next` was cut off before it recorded
# its own start), so that nothing is asked of a run twice because the count was kept somewhere else.
OWED_LIMIT = 2
# The kinds, and for each the kinds after which it is not asked again: a handoff that refuses a setup whose record
# already said its plan incomplete says nothing the agent was not continued for.
OWED = {"record": (), "plan": (), "handoff": ("plan",)}


def owed_of(entry, run):
    """What RUN has been continued for, and what it is to be continued for next: {"run", "asked": [...], "pending"?}."""
    owed = entry.get("owed") or {}
    return owed if owed.get("run") == run else {"run": run, "asked": []}


def may_owe(entry, run, kind):
    """Whether the setup run RUN may be continued for something of KIND that it owes."""
    asked = [a.get("kind") for a in owed_of(entry, run).get("asked") or []]
    return kind in OWED and len(asked) < OWED_LIMIT and kind not in asked and not any(k in asked for k in OWED[kind])


def owe(entry, run, kind, why, *, legs=None, at=None):
    """RUN is to be continued for what it owes: the dispatcher continues it when its stage has a running slot. LEGS:
    how many legs the run had when this was found, so that a leg it has had since is seen. AT: counted now, at this
    time (the notes step's return of a landed setup), and not again when the run is continued."""
    owed = owed_of(entry, run)
    asked = [*(owed.get("asked") or []), *([{"kind": kind, "why": why, "at": at, "by": "notes"}] if at is not None else [])]
    queue_state.update_entry(entry, owed={**owed, "asked": asked, "pending": {"kind": kind, "why": why, **({"legs": legs} if legs is not None else {})}})


def counted(entry, run, legs, at):
    """What RUN was to be continued for has been asked of it, in the leg after LEGS: on record once, and no longer
    pending. A return the notes step counted already is given its leg, not a second row."""
    owed = owed_of(entry, run)
    pending = owed.get("pending")
    if not pending:
        return None
    rows = [dict(a) for a in owed.get("asked") or []]
    row = next((a for a in rows if a.get("kind") == pending["kind"] and "legs" not in a), None)
    if row is not None:
        row["legs"] = legs
    else:
        rows.append({"kind": pending["kind"], "why": pending["why"], "legs": legs, "at": at})
    queue_state.update_entry(entry, owed={"run": run, "asked": rows})
    return {"kind": pending["kind"], "why": pending["why"]}


def session_of(api, root, run):
    """The session a run's own record names, or None: for a start whose step could not say (the run was there
    already: an earlier `next` started it and was cut off before the queue recorded the step)."""
    tool = getattr(api, "single_run", None)
    try:
        return tool.Run(root, run).read().get("session") if tool else None
    except (OSError, ValueError, AttributeError):
        return None


def attention_actor(why: str | None) -> str:
    """Who must act on a stopped phase's `attention` state: `'person'` only for sign-in stops, `'watcher'`
    for all watcher-actionable stops (failed/stopped runs, stuck jobs, unreadable state)."""
    return "person" if "a person must sign in" in str(why or "") else "watcher"


def phase_of(root, entry, stage, run, end, jobs):
    """Where a phase stands whose run has stopped, from what the run and the runner recorded: (`ended` | `waiting`
    | `resume` | `attention`, why). END is how the run's last leg ended ({"status", "stopAsked", "signIn", "legs",
    "ended"}); JOBS the jobs the phase submitted ({"outstanding": [ids], "returnedSince": [ids]}: those that will
    still move by themselves, and those whose attempt ended after the leg did). Nothing here is a judgment: a run
    that ended in any way but by itself is the watcher's, and so is one whose records cannot be read."""
    if end is None or jobs is None:
        return "attention", f"{run} has stopped, and its end or its jobs could not be read: `single_run.py status {run}`"
    if end.get("signIn"):
        return "attention", (f"{run} stopped because a person must sign in: {end['signIn']}. Nothing continues it or lands it "
                             f"until they have" + (f": {end['signInNext']}" if end.get("signInNext") else ""))
    if end.get("status") != 0:
        return "attention", (f"{run} did not end well (status {end.get('status')}): read its record, then `single_run.py start "
                             f"{run}` continues it, or `next --finish {run} {entry['generation']}` lands it as it is")
    if end.get("stopAsked"):
        return "attention", (f"{run} was stopped: `single_run.py start {run}` continues it, or `next --finish {run} "
                             f"{entry['generation']}` lands it as it is")
    out = jobs.get("outstanding") or []
    if out:
        return "waiting", f"waiting for {len(out)} job(s) of its own ({', '.join(out[:3])}{', ...' if len(out) > 3 else ''})"
    seen_waiting = (entry.get("waiting") or {}).get("run") == run and (entry["waiting"].get("legs") == end.get("legs"))
    if stuck := jobs.get("stuck") or []:
        # During setup, when a readiness resolution fails/withholds while the run waited (or returned after the leg
        # ended), dependent task jobs transition from `waiting` to `blocked` with no attempts. Wake the setup agent
        # automatically once per distinct blocked set (up to OWED_LIMIT times) so it can read the withheld receipt
        # and adjust, instead of stranding the phase in manual attention (#1775, #1078).
        only_blocked = all(str(s).endswith(" (blocked)") for s in stuck)
        prior_blocked = [c.get("blocked") for c in entry.get("continued") or []
                         if isinstance(c, dict) and c.get("run") == run and c.get("blocked")]
        if (stage == "setup" and only_blocked and (seen_waiting or jobs.get("returnedSince"))
                and sorted(stuck) not in prior_blocked and len(prior_blocked) < OWED_LIMIT):
            return "resume", sorted(stuck)
        # "No job outstanding" is also what a job that never started looks like. Landing the phase would publish a
        # stage whose own job did not run, so it is the watcher's to read.
        return "attention", (f"{run} ended with {len(stuck)} job(s) of its own that never ran and will not start as things are "
                             f"({', '.join(stuck[:3])}{', ...' if len(stuck) > 3 else ''}): read `python3 jobs/pipeline.py status`, "
                             f"then `single_run.py start {run}` has its agent read them, or `next --finish {run} "
                             f"{entry['generation']}` lands it as it is")
    if seen_waiting or jobs.get("returnedSince"):
        return "resume", None
    if stage == "domain" and proving.open_cases(entry) and end.get("continueCase"):
        return "owner-continue", None
    return "ended", None


@dataclass
class _Admission:
    """The queue and external services used across one call to admit. Each poll supplies its current policy and ledger."""
    root: Path
    data: dict
    api: Any
    budget: Any
    report: dict
    clock: Callable[[], str]
    epoch: Callable[[], float] | None

    def recover_entries(self, entries, ledger, policy, tools):
        """Repair interrupted starts and bind each new entry to its generation before admitting work."""
        for entry in entries:
            owner_run = (entry.get("runs") or {}).get("domain")
            if owner_run and proving.open_cases(entry) and "domain-land" not in (entry.get("done") or []):
                legs = self.budget.legs(owner_run)
                saved = entry.get("jobCheckpoint")
                if saved and legs > saved["legs"]:
                    # A restart after the case took its workspace back.
                    queue_state.discard_field(entry, "jobCheckpoint")
                # A start may have succeeded just before its event was committed or the ledger
                # saved. The per-leg intent and the run's new leg together prove the admission.
                operation = f"owner-{legs - 1}"
                if legs > 1 and digest([owner_run, operation]) not in ledger.get("admissions", {}):
                    intent = resume_record(self.root, entry, operation, owner_run, "continue")
                    if intent.is_file():
                        self.api.commit(self.root, [str(intent.relative_to(self.root))], "Recover the PR owner's continuation", owner_run)
                        charge_admission(ledger, policy, owner_run, operation, "domain",
                                         intake=(entry.get("member") or {}).get("mergeIntake"),
                                         batch=dead_letter.batch_of(self.root, self.data, entry) if policy.get("limitScope") == "batch" else None,
                                         at=self.clock(),
                                         epoch=self.epoch and self.epoch(), family=families.key_of(entry),
                                         turn=(self.data.get("families") or {}).get("epoch"))
            if "generation" not in entry:
                pair = json.loads((self.root / entry["project"] / "comparison.json").read_bytes())
                queue_state.update_entry(entry, profile=[{"path": p, "sha256": immutable.digest((self.root / p).read_bytes())}
                                    for p in pair.get("projectHints", [])])
                stamp(entry, pair, tools or self.api.landing.commit_id(self.root, "@-"))
            if entry.get("parked") and hasattr(self.budget, "legs"):
                key, run = entry["parked"]["key"], entry["parked"]["run"]
                intent = resume_record(self.root, entry, key, run, "resume-request")
                # A controller start may have completed immediately before the watcher lost the queue lock.
                if intent.is_file() and self.budget.legs(run) > json.loads(intent.read_bytes())["priorLegs"]:
                    saved = event(self.root, entry, "resume", "domain", run, operation=key)
                    self.api.commit(self.root, [saved], "Recover the resumed project phase", run)
                    charge_admission(ledger, policy, run, key, "domain", at=self.clock(), epoch=self.epoch and self.epoch(),
                                     intake=(entry.get("member") or {}).get("mergeIntake"))
                    queue_state.discard_field(entry, "resumeReady", None)
                    queue_state.discard_field(entry, "parked")

    def apply_handoff(self, entries, acknowledge, parked, resume):
        """Apply a watcher’s command to its exact generation. Return true for a previously completed resume."""
        run, token = (acknowledge or parked or resume)[:2]
        target = next((e for e in entries if run in e.get("runs", {}).values() and e["generation"] == token), None)
        if target is None:
            raise ValueError(f"no current handoff for {run} at generation {token}")
        scoped(target, run, token)
        stage = next(k for k, v in target["runs"].items() if v == run)
        if resume and resume_record(self.root, target, resume[2], run, "resume").is_file():
            self.report["alreadyResumed"] = run
            return True
        if stage + "-land" in target["done"]:
            raise ValueError("this phase already landed")
        if self.api.run_state(self.root, run) == "running":
            raise ValueError(f"{run} is still running")
        if parked:
            key = parked[2]
            if not re.fullmatch(r"[0-9a-f]{64}", key) or stage != "domain":
                raise ValueError("parking requires the domain run and an exact readiness key")
            if not self.budget.owns(key, target["project"]):
                raise ValueError("the requested operation belongs to a different comparison")
            queue_state.update_entry(target, parked={"key": key, "run": run})
            saved = event(self.root, target, "park", stage, run, operation=key)
            self.api.commit(self.root, [saved], "Park a project on its own prerequisite", f"{run} awaits readiness {key}.")
            self.budget.release(run)
        elif resume:
            key = resume[2]
            if target.get("parked") != {"key": key, "run": run} or not self.budget.ready(key):
                raise ValueError("this parked run has no matching published readiness receipt")
            queue_state.update_entry(target, resumeReady=key)
        else:
            queue_state.update_entry(target, finished=[run, token])
            legs = self.budget.legs(run) if hasattr(self.budget, "legs") else None
            occurrence = digest([run, token, legs, "manual-watcher-handover"])
            queue_state.append_command(self.root, {"time": self.clock(), "action": "manual-watcher-handover",
                                                  "run": run, "generation": token, "occurrence": occurrence, "id": occurrence})
            # A landing somebody asked for, of the run as it stands: the notes step sends no such setup back
            # (brief_queue.step), since its answer would be the same word again, without end.
            queue_state.update_entry(target, asIs={"run": run, "legs": self.budget.legs(run) if hasattr(self.budget, "legs") else None, "at": self.clock()})
        return False

    def stopped_phase_reader(self, policy):
        # Where a phase stands whose run has stopped, read from its records: only when the queue can read how a run
        # ended and the runner which jobs are a run's own, and the policy has the dispatcher land by itself.
        stands = None
        if policy.get("autoLand") and hasattr(self.api, "run_end") and hasattr(self.budget, "jobs"):
            owes = getattr(self.api, "setup_owes", None)

            def stands(entry, stage, run):
                end = None
                try:
                    end = self.api.run_end(self.root, run)
                    jobs = self.budget.jobs(run, (end or {}).get("ended"))
                except (OSError, ValueError, KeyError) as exc:
                    self.report.setdefault("jobObservations", {})[run] = [{
                        "job": run, "reason": "observation-unavailable", "level": "action",
                        "source": "queue-head" if end else "run-end", "observedAt": (end or {}).get("ended")}]
                    queue_state.update_entry(entry, jobObservations=self.report["jobObservations"][run])
                    return "attention", f"{run} has stopped, and where it stands could not be read: {exc}"
                observed = (end or {}).get("ended")
                rows = list((jobs or {}).get("observations", []))
                if end is None or jobs is None:
                    rows.append({"job": run, "reason": "observation-unavailable", "level": "action",
                                 "source": "run-end" if end is None else "queue-head", "observedAt": observed})
                elif not rows:
                    for key, level in (("outstanding", "wait"), ("stuck", "action")):
                        rows.extend({"job": job, "reason": "job-" + key, "level": level, "source": "queue",
                                     "observedAt": observed} for job in jobs.get(key, []))
                if rows:
                    self.report.setdefault("jobObservations", {})[run] = rows
                    queue_state.update_entry(entry, jobObservations=rows)
                else:
                    self.report.get("jobObservations", {}).pop(run, None)
                    if not self.report.get("jobObservations"):
                        self.report.pop("jobObservations", None)
                    if "jobObservations" in entry:
                        queue_state.discard_field(entry, "jobObservations")
                where, why = phase_of(self.root, entry, stage, run, end, jobs)
                if where == "ended" and stage == "setup":
                    # It ended by itself with nothing of its own outstanding. Is its setup written down, and does its
                    # own record call it complete? If not, it is continued, not landed (OWED_LIMIT, above).
                    pending = owed_of(entry, run).get("pending")
                    if pending and pending.get("legs") is not None and (end.get("legs") or 0) > pending["legs"]:
                        # It has had a leg since: somebody continued it (the watcher, by hand; a `next` that was cut
                        # off before it recorded its start). That was the continuation, and it is counted as one.
                        counted(entry, run, pending["legs"], self.clock())
                        pending = None
                    if pending:
                        return "resume", None
                    try:
                        said = owes(self.root, entry, run) if owes else None
                    except (OSError, ValueError, KeyError):
                        said = None       # what cannot be read is not held against the run: it lands, and its notes step says what is missing
                    if said and may_owe(entry, run, said["kind"]):
                        owe(entry, run, said["kind"], said["why"], legs=end.get("legs"))
                        return "resume", None
                return where, why
        return stands

    def mark_waits(self, entries, work, set_aside):
        """Mark waiting and blocked rows and release their idle reservations. Report whether an entry left the queue."""
        # Only a cleanly stopped domain run whose own jobs are still outstanding can give up its
        # workspace. Recompute eligibility every poll; yesterday's waiting flag is not evidence.
        job_waiters = {r["name"] for r in work if r["stage"] == "domain" and r["waiting"]}
        for e in entries:
            parked_run = (e.get("parked") or {}).get("run")
            if parked_run and not e.get("resumeReady") and proving.open_cases(e) == 2 and hasattr(self.api, "run_end"):
                if self.api.run_state(self.root, parked_run) == "stopped":
                    end = self.api.run_end(self.root, parked_run)
                    if end and end.get("status") == 0 and not end.get("stopAsked") and not end.get("signIn"):
                        job_waiters.add(e["name"])
        gone = False
        for row in work:
            e = next(e for e in entries if e["name"] == row["name"])
            if e.get("resumeReady") and row["stage"] == "domain" and row["run"] == e["parked"]["run"]:
                row.update(why=None, active=False, unblocks=True)
            if row["due"].endswith("-start") and not row["why"] and (e.get("work") or e.get("member")):
                # What it declared it writes, and the positions it comes after: it waits, and holds nobody up.
                row["why"], held = held_for_scope(self.data, e)
                if held:
                    queue_state.update_entry(e, scopeHeld=held)
                else:
                    queue_state.discard_field(e, "scopeHeld", None)
            acquiring = row["due"] == "domain-start" or row.get("resume") or e.get("resumeReady")
            if row["stage"] == "domain" and acquiring and not row["why"] and proving.key_of(e):
                # Its proving session has one turn at a time: it waits in the session's inbox, and holds nobody up.
                row["why"] = proving.busy(self.data, e, job_waiters)
                if row["why"]:
                    observed = self.report.setdefault("jobObservations", {}).setdefault(row.get("run") or e["name"], [])
                    wait = {"job": e["name"], "reason": "waiting-for-proving-session", "level": "wait",
                            "source": "proving-session", "observedAt": (e.get("jobCheckpoint") or {}).get("at")}
                    if wait not in observed:
                        observed.append(wait)
                    queue_state.update_entry(e, jobObservations=observed)
            if row.get("ownerContinue"):
                legs = self.budget.legs(row["run"])
                if e.get("ownerReadyLeg") != legs:
                    self.budget.release(row["run"])
                    queue_state.update_entry(e, ownerReadyLeg=legs)
            if row["waiting"] or row["attention"]:
                # No agent is at work for it: it gives its session reservation back, once, and keeps its case open.
                key = "waiting" if row["waiting"] else "attention"
                legs = self.budget.legs(row["run"]) if hasattr(self.budget, "legs") else None
                if (e.get(key) or {}).get("run") != row["run"] or e[key].get("legs") != legs:
                    record = {"run": row["run"], "since": self.clock(), "legs": legs, "why": row["why"]}
                    if key == "attention":
                        record["actor"] = attention_actor(row["why"])
                    queue_state.update_entry(e, **{key: record})
                    self.budget.release(row["run"])
                self.report.setdefault(key, {})[e["name"]] = row["why"]
            elif row["why"] and row.get("blocker") and set_aside(e, row["blocker"], row["stage"], row["due"], row["why"]):
                gone = True
                continue
            if row["why"]:
                self.report["blocked"][e["name"]] = row["why"]
        return gone

    def refused_landing(self, entry, due, why, ledger, policy, aside):
        # A refused landing: the phase awaits a decision. It gives its slot back at once, is closed at what
        # its turns really cost, and its entry leaves the queue until the line or a person lifts the refusal.
        kind = due.split("-")[0]
        run = entry["runs"][kind]
        self.budget.release(run)
        refused = phases_of(ledger).setdefault(run, {"stage": kind, "reservedCents": 0, "admissions": 0})
        refused.update(open=False, awaiting="decision", refused={"at": self.api.now(), "why": why})
        for key in ("waiting", "attention"):
            queue_state.discard_field(entry, key, None)
        queue_state.update_entry(entry, finished=[run, entry["generation"]])  # when it is asked again, its landing is what is due
        self.report.setdefault("refusedLandings", []).append({"name": entry["name"], "run": run, "stage": kind, "why": why})
        self.report["spend"] = settle_spend(ledger, self.budget, policy)
        # Whether the landing's refusal can be asked again without landing: only then does a later
        # landing lift it by itself (dead_letter.still_blocked). Any other refusal awaits a person.
        dry = getattr(self.api, "land_refusal", None)
        try:
            seen = bool(dry and dry(self.root, entry, run))
        except (self.api.Problem, ValueError, OSError):
            seen = False
        if aside:
            aside(self.root, self.data, entry, {"kind": "land", "stage": kind, "step": due, "why": why, "run": run, "askable": seen}, self.report)

    def finished_landing(self, entry, due, ledger, policy):
        kind = due.split("-")[0]
        run = entry["runs"][kind]
        self.budget.release(run)
        # The phase has ended: from here its charge is what its turns reported, if every one of them did.
        closed = phases_of(ledger).setdefault(run, {"stage": kind, "reservedCents": 0, "admissions": 0})
        closed["open"] = False
        for key in ("awaiting", "refused"):
            closed.pop(key, None)
        self.report["spend"] = settle_spend(ledger, self.budget, policy)
        recorded = event(self.root, entry, "finish", kind, run)
        with getattr(self.api, "following_landing", _untimed)(self.root, run) as timed, timed("commits", "phase-event"):
            self.api.commit(self.root, [recorded], "Record the completed project phase", f"{run} finished its pinned {kind} phase.")
        for key in ("finished", "waiting", "attention", "jobCheckpoint", "ownerReadyLeg"):
            queue_state.discard_field(entry, key, None)
        if kind == "domain" and (key := proving.key_of(entry)):
            # The turn has landed. A fork whose round was sealed or abandoned, or whose brief ended, while
            # this turn was open could not be ended then: it is ended now (proving.overdue).
            late = proving.overdue(self.data, key, at=self.clock())
            if late and hasattr(self.api, "log"):
                self.api.log(self.root, "proving-session-ended", entry["name"], **late)
        if kind == "domain" and proving.forks(entry) is not None and hasattr(self.api, "fork_record_refresh"):
            # A turn of a forked proving session has landed: the family's record of its forks takes the
            # turn's facts and the story the fork wrote of the case (fork_record.py). Never a landing's failure.
            self.api.fork_record_refresh(self.root, self.data, families.key_of(entry),
                                    f"{run} landed its turn of the family's forked proving session.")

    def freeze_child(self, entry, questions):
        child = next(e for e in self.data["entries"] if e["name"] == entry["queued"])
        queue_state.assign_generation(child, entry["generation"])
        queue_state.update_entry(child, toolRevision=entry["toolRevision"], profile=entry.get("profile", []))
        # The generated brief's entry carries the same case on: it keeps the family, the membership of a
        # round, the declared write scope and the view of the entry that generated it.
        from copy import deepcopy
        for key in ("family", "member", "work", "view"):
            if entry.get(key) is not None:
                queue_state.update_entry(child, **{key: deepcopy(entry[key])})
        if entry.get("supersededBy"):
            queue_state.update_entry(child, supersededBy=entry["supersededBy"])
        queue_state.update_entry(child, briefSha256=hashlib.sha256((self.root / child["copy"]).read_bytes()).hexdigest())
        recorded = event(self.root, child, "freeze", "generate", entry["runs"].get("generate", entry["name"]), briefSha256=child["briefSha256"])
        frozen = Path(recorded).parent / "brief.md"
        immutable.publish(self.root / frozen, (self.root / child["copy"]).read_bytes())
        questions_path = frozen.with_name("questions.json")
        immutable.publish(self.root / questions_path, immutable.encoded(questions))
        self.api.commit(self.root, [recorded, str(frozen), str(questions_path)], "Freeze the generated project brief",
                   "The domain handoff uses these exact authored questions.")

    def continue_phase(self, entry, row, kind, run):
        # Its jobs are back and it has not read them: the same run is continued, in the same session, as
        # the watcher did by hand (`single_run.py jobs` and then `start`).
        legs = self.budget.legs(run) if hasattr(self.budget, "legs") else len(entry.get("continued", []))
        continuation = f"owner-{legs}" if row.get("ownerContinue") else f"jobs-{legs}"
        # A setup that is continued for what it owes (`owe`): asked once it is continued, for whatever reason.
        owed = owed_of(entry, run)
        pending = owed.get("pending")
        saved = event(self.root, entry, "continue", kind, run, operation=continuation,
                      **({"owed": {k: pending[k] for k in ("kind", "why")}} if pending else {}))
        self.api.run_tool(self.root, "start", run)
        self.api.commit(self.root, [saved], "Record the continued project phase",
                   f"{run} is continued for what its setup still owes ({pending['kind']}): {pending['why']}" if pending else
                   f"{run} continues its registered PR work." if row.get("ownerContinue") else
                   f"{run} reads what its jobs returned.")
        queue_state.discard_field(entry, "ownerReadyLeg", None)
        checkpoint = queue_state.discard_field(entry, "jobCheckpoint", None)
        queue_state.discard_field(entry, "asIs", None)   # a landing asked for the run as it stood: this leg's is another
        if pending:
            pending = counted(entry, run, legs, self.api.now())
            self.report.setdefault("owed", {})[entry["name"]] = pending
            if hasattr(self.api, "log"):
                self.api.log(self.root, "setup-continued", entry["name"], run=run, owed=pending["kind"], why=pending["why"], leg=legs + 1)
        queue_state.phase_log(entry, "continued").append({"run": run, "at": self.api.now(),
                                                  **({"fromJobCheckpoint": checkpoint} if checkpoint else {}),
                                                  **({"ownerRequested": True} if row.get("ownerContinue") else {}),
                                                  **({"blocked": row["blocked"]} if row.get("blocked") else {}),
                                                  "after": (queue_state.discard_field(entry, "waiting", None) or {}).get("why") or (pending or {}).get("why")})
        return continuation

    def start_phase(self, entry, row, kind, run, events, settings):
        if kind == "domain" and (key := proving.key_of(entry)):
            # A turn that will never land left its work in the session's workspace: this one starts a
            # new session in a fresh workspace, with nothing of it underneath (proving.prepare).
            closed = proving.prepare(self.data, key, at=self.clock())
            if closed and hasattr(self.api, "log"):
                self.api.log(self.root, "proving-session-closed", entry["name"], **closed)
            # A fork whose life does not reach this case (another round's, another brief's) is ended
            # here, so that the turn starts the key's next session: a fork of the parent as it is now.
            ended = proving.renew(self.data, key, entry, at=self.clock())
            if ended and hasattr(self.api, "log"):
                self.api.log(self.root, "proving-session-ended", entry["name"], **ended)
        starts_with = settings(entry, kind)
        if differs := rounds.settings_differ((entry.get("member") or {}).get("settings"), kind, starts_with):
            # Never on other settings than its membership resolved: a hand step that was missed, or one
            # that was made, does not decide who works a member (`brief_queue.py set` on a member says so).
            raise ValueError(f"{entry['name']} would start its {kind} phase on other settings than its membership "
                             f"resolved ({'; '.join(differs)}): nothing is started. `brief_queue.py rounds` shows "
                             f"the resolved settings")
        if (entry.get("member") or {}).get("mergeIntake"):
            from merge_intake import effort_at
            decision_path, decision = effort_at(self.root, entry, kind)
            immutable.publish(self.root / decision_path, immutable.encoded(decision))
            self.api.commit(self.root, [str(decision_path)], "Freeze the intake effort and its evidence before the phase", run)
            events = {**events, "intakeEffortReceipt": str(decision_path), "intakeEffortSha256": digest(decision)}
        plan_sha = phase_plan(self.root, entry, kind) if not events.get("intakeEffortReceipt") else None
        with queue_state.preserve_session_history(self.data):
            out = self.api.step(self.root, self.data, entry, starts_with, row["due"], False) or {}
            if kind == "domain" and (key := proving.key_of(entry)):
                # A step that names no session found the run there already: its own record says which.
                session = (out.get("session") or session_of(self.api, self.root, run)
                           or (None if starts_with["session"] == "new" else starts_with["session"]))
                # How a new session began (a fork of the parent's, or fresh and why): what the step did,
                # or what the run's own record says when the step found the run there already.
                origin = out.get("provingStart") or (self.api.proving_origin(self.root, run) if hasattr(self.api, "proving_origin") else None)
                proving.began(self.data, key, entry, run, session, client=starts_with.get("client"), family=families.key_of(entry),
                              at=self.clock(), workspace=starts_with.get("workspace"), origin=origin)
        queue_state.transition(entry, "step-finished", "queue", "project phase started", step=row["due"])
        if not events.get("intakeEffortReceipt"):
            choice = launch_choice(entry, kind, run, starts_with, out, plan_sha)
            if choice:
                events = dict(events, launchChoice=choice)
        if (kind == "domain" and not entry.get("runs", {}).get("setup")
                and {"setup-start", "setup-land", "notes"} <= set(entry.get("done", ()))):
            events = dict(events, reusedSetup=True)
        recorded = event(self.root, entry, "start", kind, run, **events)
        self.api.commit(self.root, [recorded], "Record the admitted project phase",
                   f"{run} owns the {kind} phase of its pinned comparison.")


def admit(root, data, api, budget, *, acknowledge=None, parked=None, resume=None, tools=None, only=None):
    """Called by one handover at a time (brief_queue.py holds the handover's lock, not the queue's: after each step
    `api.sync` saves the queue and takes in what other commands changed). The controller itself refuses a second
    live run of a given name. ONLY (families.in_scope): given the queue, the test of the entries this dispatch works
    on, which is the active family's; without it, the entries at the head of the queue, as before families."""
    report = {"workflow": "Proof Workflow", "startedRuns": [], "steps": [], "done": [], "blocked": {}}
    policy = {**DEFAULTS, **data["assembly"]}  # a policy stored before a control existed takes that control's default
    report["spend"] = settle_spend(queue_state.assembly_ledger(data), budget, policy)
    if acknowledge:
        run, generation = acknowledge
        for e in data["entries"]:
            for kind, prior in e.get("runs", {}).items():
                if prior == run and e.get("generation") == generation and kind + "-land" in e["done"]:
                    report["alreadyFinished"] = run
                    return report
    sync, doing = getattr(api, "sync", None), getattr(api, "doing", lambda text: None)
    aside, recheck = getattr(api, "set_aside", None), getattr(api, "recheck", None)
    epoch = getattr(api, "epoch", None)
    clock = getattr(api, "now", lambda: "")
    line = lambda: (api.line(root) if hasattr(api, "line") else tools)

    def set_aside(entry, kind, stage, due, why, run=None):
        """The entry leaves the queue for the dead-letter list, with its blocker; False where the queue has none."""
        if not aside:
            return False
        aside(root, data, entry, {"kind": kind, "stage": stage, "step": due, "why": why, **({"run": run} if run else {})}, report)
        return True

    dispatch = _Admission(root, data, api, budget, report, clock, epoch)
    skipped = set()
    while True:
        if sync:
            sync(data)  # saved, with what another command changed meanwhile: nothing of the queue is held across this
        policy = {**DEFAULTS, **data["assembly"]}
        ledger = queue_state.assembly_ledger(data)
        member = only(data) if only else None
        close_wave(data, ledger, policy, clock, member)
        if recheck:
            recheck(root, data, report)  # after a landing: an entry of the dead-letter list the line unblocked is back
            member = only(data) if only else None
        entries = prefix(data["entries"], member)
        if not entries:
            break
        dispatch.recover_entries(entries, ledger, policy, tools)
        # Retire only work that has not begun. An older running generation keeps its own finish and receipt.
        obsolete = [e for e in entries if e.get("supersededBy") and not any(
            s + "-start" in e["done"] and s + "-land" not in e["done"] for s in STAGES) and "domain-land" not in e["done"]]
        if obsolete:
            for e in obsolete:
                queue_state.transition(e, "remove", "queue", "superseded")
                queue_state.update_entry(e, disposition="superseded", ended=api.now())
                path = event(root, e, "superseded", "queue", e["name"], successor=e["supersededBy"])
                api.commit(root, [path], "Retain the superseded project generation", e["supersededBy"])
            continue
        if acknowledge or parked or resume:
            if dispatch.apply_handoff(entries, acknowledge, parked, resume):
                return report
            acknowledge = parked = resume = None
        def settings(e, stage=None):
            s = {**api.effective(data, e), "workspace": "proof-line-" + digest(e["project"])[:18], "cycles": "1",
                 "session": "new", "generateSession": "new", "memory": str(policy["sessionGiB"]) + "G"}
            if stage == "domain" and (key := proving.key_of(e)):
                # A turn of a proving session (proving.py): in the session's own workspace, continuing its session,
                # or starting the key's first one (and the first after a provider's flag closed the one before).
                s.update(workspace=proving.workspace_of(data, key), session=proving.session_for(data, key) or "new")
            return s
        stands = dispatch.stopped_phase_reader(policy)
        waits = getattr(api, "generator_wait", None)
        work, boundaries = snapshot(root, entries, api.run_state, api.steps_of, settings, getattr(api, "now", lambda: ""),
                                    (lambda e: waits(root, e)) if waits else None, stands)
        gone = dispatch.mark_waits(entries, work, set_aside)
        if gone:
            continue  # the queue has moved on past what was set aside: look again
        boundary = next(((e,n) for e,n in boundaries if (e["name"],n) not in skipped), None)
        if boundary:
            entry, due = boundary
            if due == "complete":
                queue_state.transition(entry, "complete", "queue", "project complete")
                queue_state.update_entry(entry, ended=api.now())
                report["done"].append(entry["name"])
                if settings(entry).get("holdAfter") == "yes" and not data.get("hold"):
                    queue_state.transition(data, "hold", "queue", "holdAfter", record={"since": api.now(), "by": entry["name"], "reason": "holdAfter", "source": "holdAfter"})
                continue
            landing = due.endswith("-land")
            try:
                if due == "brief":
                    questions = registered_questions(root, entry, (root / entry["brief"]).read_text())
                doing(f"{due} of {entry['name']}" + (f" (landing {entry['runs'][due.split('-')[0]]})" if landing else ""))
                stop = api.step(root, data, entry, settings(entry), due, landing)
                failed = False
            except (api.Problem, ValueError, OSError) as exc:
                stop, failed = {"problem": str(exc)}, True
            if stop:
                why = stop["problem"] if failed else str(stop)
                queue_state.update_entry(entry, problem=why)
                report["blocked"][entry["name"]] = why
                skipped.add((entry["name"], due))
                if failed and landing:
                    dispatch.refused_landing(entry, due, why, ledger, policy, aside)
                elif failed and due in ("brief", "notes", "checkpoint") and not why.startswith(getattr(api, "LINE_LEVEL", ())):
                    # A step of the entry's own that fails names what the entry lacks. A step that failed for the
                    # line's sake (a checkpoint the remote refused) is asked again where it is, at the next poll.
                    set_aside(entry, "step", due, due, why)
                continue
            queue_state.transition(entry, "step-finished", "queue", "project step finished", step=due)
            for key in ("problem", "retries"):
                queue_state.discard_field(entry, key, None)
            if landing:
                dispatch.finished_landing(entry, due, ledger, policy)
            if due == "brief" and entry.get("queued"):
                dispatch.freeze_child(entry, questions)
            report["steps"].append(entry["name"] + " " + due)
            if landing and getattr(api, "code_landed", lambda: False)():
                # The landing changed the queue's own code, which this call does not run: it takes no further step,
                # and its caller hands over to the landed code, which admits what is next (brief_queue.py, hand_over).
                report["codeLanded"] = True
                break
            continue
        flying = cases_in_flight(data, member)
        per_batch = policy.get("limitScope") == "batch"
        for row in work:
            if (row["name"], row["due"]) in skipped:
                row["why"] = "awaiting another poll"
            row["opens"] = row["due"].endswith("-start") and row["case"] not in flying
            if per_batch:
                row["batch"] = dead_letter.batch_of(root, data, next(e for e in entries if e["name"] == row["name"]))
        usage = lambda row=None: scope_usage(ledger, policy, (row or {}).get("batch"), epoch and epoch())
        # Fairness between upstream projects is a family's own setting: the policy's `projectShare` for the standalone
        # pull requests, and off for a family unless it sets one (families.settings).
        turn = families.record(data) if only else {}
        share = families.settings(data, turn.get("active") or families.BAU)["projectShare"] if only else policy["projectShare"]
        parked = families.park_hold(data) if only else None   # the active family is parked: it starts nothing more, and lands what it has
        live_batches = [e for e in data["entries"] if e.get("wholeBrief") and e["state"] not in ("done", "removed")]
        concurrent = []
        if live_batches:
            from batch_queue import phase_activity
            concurrent = phase_activity(api, root, {"entries": live_batches})
        row, why = choose([*work, *concurrent], {**policy, "projectShare": share or 1 << 30}, ledger,
                          bool(data.get("hold") or parked), usage, len(flying) + len(concurrent))
        if row is None and why == "queue held" and parked and not data.get("hold"):
            why = parked["reason"]
        if row is None:
            report["next"] = why
            break
        entry = next(e for e in entries if e["name"] == row["name"])
        kind = row["stage"]
        scope = marker(entry, root, kind)
        run = scope["producer"]
        if (kind == "setup" and not row.get("resume") and hasattr(api, "reuse_setup")
                and api.run_state(root, run) == "none" and api.reuse_setup(root, data, entry)):
            report["steps"].append(entry["name"] + " reused setup")
            continue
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
            try:  # the plan revision the phase starts under, when a later phase revised the frozen plan (project_plan.py)
                import project_plan
                state = project_plan.in_force(root / entry["project"])
                if state.get("revision"):
                    events["planRevision"] = {"revision": state["revision"], "planSha256": state["planSha256"]}
            except (ImportError, OSError, ValueError, KeyError):
                pass
        if kind == "domain" and proving.open_cases(entry) == 2:
            other = proving.open_turn(data, proving.key_of(entry), entry)
            if other:
                # choose admitted this switch after the normal capacity, write scope, family and
                # budget gates. Save the stopped run through its own checked landing. Its final
                # domain-land, review publication and spend settlement are still ahead of it.
                previous = other["runs"]["domain"]
                budget.release(run)  # choose again against the current capacity after landing
                try:
                    landed = api.run_tool(root, "land", previous)
                except (api.Problem, ValueError, OSError) as exc:
                    report["blocked"][entry["name"]] = f"cannot switch from {previous}: {exc}"
                    skipped.add((row["name"], row["due"]))
                    continue
                other["jobCheckpoint"] = {"session": proving.session_for(data, proving.key_of(other)),
                                          "legs": budget.legs(previous), "commit": landed["commit"], "at": clock()}
                if hasattr(api, "log"):
                    api.log(root, "case-job-checkpoint", other["name"], run=previous, forEntry=entry["name"],
                            **other["jobCheckpoint"])
                report.setdefault("jobCheckpoints", []).append(previous)
                if getattr(api, "code_landed", lambda: False)():
                    report["codeLanded"] = True
                    break
                continue  # persist the checkpoint and reconsider jobs, holds and the candidate
        try:
            continuation = entry.get("resumeReady")
            doing(f"starting {run}")
            with budget.worker(scope):
                if entry.get("jobCheckpoint"):
                    api.onto_line(root, proving.workspace_of(data, proving.key_of(entry)))
                if row.get("resume"):
                    continuation = dispatch.continue_phase(entry, row, kind, run)
                elif entry.get("resumeReady"):
                    key = entry["resumeReady"]
                    saved = event(root, entry, "resume-request", kind, run, operation=key, priorLegs=budget.legs(run))
                    api.commit(root, [saved], "Register a single project continuation", run)
                    out = api.run_tool(root, "start", run)
                    saved = event(root, entry, "resume", kind, run, operation=key)
                    api.commit(root, [saved], "Record the resumed project phase", run)
                    queue_state.discard_field(entry, "jobCheckpoint", None)
                    queue_state.discard_field(entry, "resumeReady")
                    queue_state.discard_field(entry, "parked")
                else:
                    dispatch.start_phase(entry, row, kind, run, events, settings)
        except (api.Problem, ValueError, OSError) as exc:
            if api.run_state(root, run) == "none":
                budget.release(run)
            why = str(exc)
            queue_state.update_entry(entry, problem=why)
            report["blocked"][entry["name"]] = why
            skipped.add((row["name"], row["due"]))
            # A start that fails the same way poll after poll is a blocker with a name, not a wait: after RETRIES
            # more tries its entry is set aside, and the queue reaches what is behind it.
            failures = entry.get("startFailures") or {}
            failures = {"due": row["due"], "why": why, "n": failures.get("n", 0) + 1 if (failures.get("due"), failures.get("why")) == (row["due"], why) else 1}
            queue_state.update_entry(entry, startFailures=failures)
            if failures["n"] > dead_letter.RETRIES and api.run_state(root, run) == "none":
                queue_state.discard_field(entry, "startFailures")
                set_aside(entry, "start", kind, row["due"], why, run)
            continue
        queue_state.discard_field(entry, "startFailures", None)
        queue_state.discard_field(entry, "attention", None)
        batch = None
        if per_batch:
            batch = row.get("batch")
        charge_admission(ledger, policy, run, continuation, kind, batch=batch, at=clock(), epoch=epoch and epoch(),
                         intake=(entry.get("member") or {}).get("mergeIntake"),
                         family=families.key_of(entry), turn=(data.get("families") or {}).get("epoch"))
        report["startedRuns"].append({"case": entry["project"], "stage": kind, "run": run, "generation": entry["generation"],
                                      **({"continued": continuation} if row.get("resume") else {})})
    ledger = queue_state.assembly_ledger(data)
    close_wave(data, ledger, policy, clock, only(data) if only else None)
    report["spend"] = settle_spend(ledger, budget, policy)
    if sync:
        sync(data)
    return report


def close_wave(data, ledger, policy, clock, member=None):
    """End the open wave when nothing of it is open: the dispatcher has no Proof Workflow entry left to work on, or
    no phase is open and no case is in flight (its last entries left by a command: `remove`, `hold NAME`, `move`, a
    review settled without a run). Its totals are kept for reports, and the next admission begins a new wave."""
    wave = ledger.get("wave") or {}
    if not wave.get("open"):
        return
    # Nothing of the wave is open: no phase of an entry that is still in the queue (one that left with a stopped phase,
    # by `hold NAME` or `remove`, keeps its ledger phase open and is no longer the wave's to wait for), no case in
    # flight, and every Proof Workflow entry the dispatcher still has was added after the wave's last admission. An
    # entry that was there before it is the wave's own, not yet reached: in serial mode every case but one is.
    live = {run for e in data["entries"] if e.get("state") not in ("done", "removed") for run in (e.get("runs") or {}).values()}
    last = max((str(row.get("at") or "") for row in ledger.get("admissionLog") or [] if row.get("wave") == wave.get("n")), default="")
    later = all(str(e.get("added") or "") > last for e in prefix(data["entries"], member)) if last else False
    idle = later and not any(p.get("open") for run, p in phases_of(ledger).items() if run in live) and not cases_in_flight(data)
    # A parked family's open cases are the wave's too: the wave does not end, and its limits do not start again, while
    # a case that was admitted in it waits for its family's next turn.
    parked_open = bool(member) and bool(cases_in_flight(data))
    if (not prefix(data["entries"], member) and not parked_open) or idle:
        starts, cents = scope_usage(ledger, {**policy, "limitScope": "wave"})
        wave.update(open=False, ended=clock(), starts=starts, chargedCents=cents)
        ledger.setdefault("waves", []).append(dict(wave))


def stamp_epoch(stamp):
    """Seconds since the epoch for a time as the tools write it (ISO 8601, `Z` or an offset), or None."""
    if not stamp:
        return None
    from datetime import datetime, timezone
    try:
        when = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return None
    return (when if when.tzinfo else when.replace(tzinfo=timezone.utc)).timestamp()


# The states of a job (jobs/lifecycle.py) that neither move by themselves nor are a return.
STUCK = ("uncommitted", "invalid", "unschedulable", "blocked", "held")


def jobs_of(mine, since, outstanding=("waiting", "deferred", "queued", "running", "finished")):
    """From the view's rows of a run's own jobs: which are outstanding, and which returned after SINCE (epoch
    seconds: when the run's last leg ended), by the end of their last attempt. Superseded jobs are excluded from
    outstanding/stuck/observations so replaced failures never permanently trap a phase in attention (#1775, #1078)."""
    active = [j for j in mine if not j.get("supersededBy")]
    out = [j["id"] for j in active if j.get("state") in outstanding]
    back = [j["id"] for j in mine if j.get("state") not in outstanding and since is not None and any(
        (stamp_epoch(a.get("finishedAt")) or 0) > since for a in j.get("attempts") or [])]
    # A job that will not start as things are, and has never run: nothing came back for the run to read, and nothing will.
    stuck = [f"{j['id']} ({j.get('state')})" for j in active if j.get("state") in STUCK and not j.get("attempts")]
    rows = [reason for job in active for reason in job.get("operationalReasons", [])]
    return {"outstanding": out, "returnedSince": back, "stuck": stuck, "all": len(mine),
            **({"observations": rows} if rows else {})}


def collector_observations(root):
    """Outstanding hook failures can outlive their phase. Read the collector's small record directly."""
    if not (root / "jobs/pipeline.py").is_file():
        return []
    import sys
    modules = str(Path(__file__).resolve().parents[2] / "jobs")
    if modules not in sys.path:
        sys.path.append(modules)
    import pipeline
    path = pipeline.load_config()["runner"]["state_dir"] / "last-collect.json"
    try:
        record = json.loads(path.read_bytes())
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        return [{"job": "collector", "reason": "observation-unavailable", "level": "action",
                 "source": "collector", "observedAt": None}]
    incidents = pipeline.job_attention.hooks(record, [], [], None)
    return [{"job": job, "reason": "collection-hook", "level": "action", "source": "collector",
             "hook": key, "occurrence": value["openedAt"], "observedAt": value["openedAt"]}
            for key, value in incidents.items() if not value.get("clearedAt") for job in value["jobs"] or ["collector"]]


def run_spent(root, run):
    """What a run's turns have reported so far, every one of them and each once (session_costs.py): {"cents",
    "turns", "unknownTurns"}, or None while no turn of it is on record. A run from before that record has its
    cycles' costs alone, where the watcher was asked about a cycle."""
    import session_costs
    state = run_record.Run(Path(root), run)
    said = session_costs.spent(state.dir)
    if said:
        return {"cents": said["cents"], "turns": said["turns"], "unknownTurns": said["unknownTurns"], "basis": "the run's turns",
                **({"split": said["split"]} if said.get("split") else {})}
    costs = state.read().get("cycleCosts")
    if costs and all(isinstance(n, (float, int)) and not isinstance(n, bool) for n in costs.values()):
        return {"cents": session_costs.cents(sum(costs.values())), "turns": len(costs), "unknownTurns": 0,
                "basis": "the cycles the watcher was asked about"}
    return None


class QueueReadError(ValueError):
    """Reading the verification job queue or a workspace head failed transiently."""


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

    def reserve(self, run, stage, policy, *, leave_for_domain=False):
        req = self.capacity.demand(policy["sessionCPUs"], policy["sessionGiB"] * 2**30,
                                   spool=policy["sessionSpoolGiB"] * 2**30)
        return self.capacity.reserve(self.state, run, req, stage != "domain", leave_for_domain=leave_for_domain)

    def release(self, run):
        self.capacity.release(self.state, run)

    def spent(self, run):
        return run_spent(self.root, run)

    def legs(self, run):
        return len(run_record.Run(self.root, run).read().get("legs", []))

    # The states of a job (jobs/lifecycle.py) that still move by themselves: the phase that submitted it waits.
    # A job that is blocked, held, unschedulable or invalid will not start as things are, and one that is collected
    # or recorded on another head has returned: for the phase both are something to read, not something to wait for.
    OUTSTANDING = ("waiting", "deferred", "queued", "running", "finished")

    def observed_view(self):
        """The exact queue view from the last jobs() decision, including readiness and resolver identities."""
        if not getattr(self, "_view", None):
            raise QueueReadError("no verification queue observation")
        return self._view[1]

    def jobs(self, run, ended=None):
        """The jobs a phase's run submitted (their `proof-producer` label is the run): those still outstanding, and
        those whose attempt ended after ENDED, the time the run's last leg ended, which the run has not read. The
        view is read once for a pass and again whenever it is older than the leg's end."""
        import subprocess
        import time
        since = stamp_epoch(ended)
        cached = getattr(self, "_view", None)
        if cached is None or cached[0] <= (since or 0) + 1 or time.time() - cached[0] > 20:
            taken = time.time()
            try:
                ran = subprocess.run([sys.executable, str(self.root / "jobs/pipeline.py"), "view"], cwd=self.root,
                                     capture_output=True, text=True)
            except OSError as exc:
                raise QueueReadError(f"the job queue could not be read (python3 jobs/pipeline.py view): {exc}") from None
            try:
                view = json.loads(ran.stdout)
            except ValueError:
                raise QueueReadError(f"the job queue could not be read (python3 jobs/pipeline.py view): {ran.stderr.strip()[-300:]}") from None
            # "None of its jobs is outstanding" must be the queue's answer, not the look of a queue that was not read:
            # a view that says its queue is unavailable, or that lacks the line the run's workspace is on (where a
            # phase commits its jobs), answers nothing about the run. Never cache an unavailable view.
            snapshot = view.get("snapshot") or {}
            said = str((snapshot.get("views") or {}).get("queue") or "")
            if said.startswith("unavailable") or "jobs" not in view:
                raise QueueReadError(f"the job queue could not be read (python3 jobs/pipeline.py view): {said or 'no jobs in the view'}")
            cached = self._view = (taken, view)
        snapshot = cached[1].get("snapshot") or {}
        said = str((snapshot.get("views") or {}).get("queue") or "")
        if said.startswith("unavailable") or "jobs" not in cached[1]:
            raise QueueReadError(f"the job queue could not be read (python3 jobs/pipeline.py view): {said or 'no jobs in the view'}")
        if (head := self.workspace_head(run)) and head not in (snapshot.get("queueHeads") or []):
            raise QueueReadError(f"the view of the job queue does not hold the line of {run}'s workspace ({head[:12]}): its jobs "
                                 f"cannot be told from none")
        mine = [j for j in cached[1].get("jobs") or [] if (j.get("labels") or {}).get("proof-producer") == [run]]
        result = jobs_of(mine, since, self.OUTSTANDING)
        running = {row["id"]:row["attempts"] for row in mine if row.get("attempts") and not row.get("supersededBy")}
        if running:
            result["attempts"] = running
        return result

    def workspace_head(self, run):
        """The commit the run's workspace stands on, where its jobs are committed; None when the run names no
        workspace or the workspace is gone (a landed run's). Raises when jj cannot say."""
        import subprocess
        workspace = run_record.Run(self.root, run).read().get("workspace")
        if not workspace or not (self.root / ".jj").exists():
            return None
        try:
            known = subprocess.run(["jj", "--ignore-working-copy", "workspace", "list", "-T", 'name ++ "\n"'], cwd=self.root,
                                   capture_output=True, text=True)
        except OSError as exc:
            raise QueueReadError(f"jj could not list the workspaces: {exc}") from None
        if known.returncode != 0:
            raise QueueReadError(f"jj could not list the workspaces: {known.stderr.strip()[-200:]}")
        if workspace not in known.stdout.split():
            return None
        try:
            asked = subprocess.run(["jj", "--ignore-working-copy", "log", "--no-graph", "-r", f"{workspace}@-", "-T", 'commit_id ++ "\n"'],
                                   cwd=self.root, capture_output=True, text=True)
        except OSError as exc:
            raise QueueReadError(f"jj could not say where the workspace {workspace} stands: {exc}") from None
        if asked.returncode != 0 or not asked.stdout.split():
            raise QueueReadError(f"jj could not say where the workspace {workspace} stands: {asked.stderr.strip()[-200:]}")
        head = asked.stdout.split()[0]
        if head == run_common.JJ_ROOT_COMMIT:
            raise QueueReadError(f"jj resolved workspace {workspace} to the empty root commit")
        return head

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
            tree = scope.get("viewTree")
            given = {"ITL_PROOF_SCOPE": json.dumps({k: v for k, v in scope.items() if k != "viewTree"}),
                     "ITL_PROOF_VIEW": json.dumps(tree) if tree else None}
            previous = {key: os.environ.get(key) for key in given}
            for key, value in given.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
            try:
                yield
            finally:
                for key, value in previous.items():
                    if value is None:
                        os.environ.pop(key, None)
                    else:
                        os.environ[key] = value
        return scoped_env()
