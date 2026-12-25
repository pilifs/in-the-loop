"""Read-only shadow replay of the queue lifecycle events. Supply a journal and an optional matching state snapshot."""
from __future__ import annotations

import argparse
import copy
from collections import Counter
import hashlib
import subprocess
import json
import re
from pathlib import Path

from factory.briefs import queue_state as state


# Three exact add events in the run workspace, documented in verification/findings.md (entry 35).
CALIBRATION_ADDS = ('752f96d8994c5468fea8fb8999f72408517e3a84d8d361be97890dbd3e99aeb4', 'a1acd1f3a96a987608963994846cbfbc6e45680ee0e0c227cfb8f1171969ec3a', '0c100790668c4924249f94405fc6930eb0d7cc294ef689592f4d5b80befebded')


INFORMATION = frozenset(("add-source", "defaults", "notes", "set", "failed", "brief", "held", "move", "handover", "wrote",
                         "delegate", "member", "hold-entry", "hold-batch", "family", "family-asked", "family-settings",
                         "family-parked", "family-unparked", "reassess", "proving-session-ended", "round-problem",
                         "archive-dead-letter", "preparation", "preparation-policy", "machine",
                         "plan-hold", "withdraw-plan", "finish-setup"))


# Observations carry evidence, never permission to transition.
OBSERVATIONS = {
    "family-assigned": ("name",),
    "setup-reused": ("name", "record"),
    "setup-record": ("name", "run"),
    "fork-record-deferred": ("family", "why"),
    "fork-record-problem": ("family", "why"),
    "handover-refused": ("why",),
    "release-batch": ("batch",),
    "proving-session-closed": ("name",),
    "review-notes-mirrored": ("name", "run", "source"),
    "review-warning": ("name", "why"),
    "review-skipped": ("name", "domainRun", "why"),
    "final-pending": ("name", "run", "why"),
    "final-warning": ("name", "run", "why"),
    "final-skipped": ("name", "run", "why"),
    "review-pending": ("name", "domainRun", "why"),
    "review-waived": ("name", "domainRun", "why"),
    "case-job-checkpoint": ("name", "run", "forEntry", "session", "commit", "at"),
    "setup-continued": ("name", "run", "owed", "why"),
    "delegate-withdrawn": ("name", "reason"),
    "manual-watcher-handover": ("run", "generation", "occurrence", "id"),
}
EVIDENCE = json.loads(Path(__file__).with_name("viewer-queue-regressions.json").read_bytes())
PAIRS = {p["transition"]["id"]: p for p in EVIDENCE["reviewPairs"]}


# The log records steps the queue no longer takes (llm-dlc/retired.md): delegated rounds, handoffs published without a
# run, and reopened withdrawals. Their rules are kept here, to check those lines and for nothing else.
ROUND_STEPS = frozenset(("round-release", "round-seal", "resume-round", "abandon-round"))
RETIRED = ROUND_STEPS | {"await-round", "reuse-setup", "publish-handoff", "reopen"}
RECORDED_STATES = state.ALL_STATES | {"awaiting"}
RECORDED_STEPS = state.STEPS | state.RETIRED_STEPS


def _pin(value):
    return bool(re.fullmatch("[0-9a-f]{64}", value or ""))


def _retired(entry, event, *, phase=None, step=None, record=None, generation=None, round_id=None, plan=None, seal=None):
    """One recorded step that the queue no longer takes (llm-dlc/retired.md), held to the rule it was taken under."""
    at, done, runs, wait = entry.get("state"), entry["done"], entry["runs"], entry.get("awaiting") or {}
    def need(condition, why):
        if not condition:
            raise ValueError(f"{entry.get('name')}: {why}")
    need(not entry.get("deadLetter"), f"cannot {event} an entry that is set aside")
    if event in ROUND_STEPS:
        need(at == "awaiting" and round_id == wait.get("round") and _pin(plan) and plan == wait.get("planSha256"), "another round or plan is awaited")
    if event == "await-round":
        need(at in state.ACTIVE and _pin(record.get("planSha256")) and record.get("round") and record["run"] == runs.get("domain")
             and {"domain-start", "domain-land"} <= set(done), "a round handoff requires its landed domain run")
        entry.update(awaiting=record, state="awaiting",
                     done=[s for s in done if s not in ("domain-start", "review-start", "final-start", "domain-land")])
        for name in ("review", "final"):
            runs.pop(name, None)
        for name in ("reviewNote", "reviewHandover", "finalNote"):
            entry.pop(name, None)
    elif event == "round-release":
        status = (entry.get("rounds") or {}).get(round_id) or {}
        need(status.get("planSha256") == plan, "a release requires its declared round")
        status["membersOnLine"] = True
    elif event == "round-seal":
        need(_pin(record.get("sealSha256")) and (wait.get("settled") or record)["sealSha256"] == record["sealSha256"], "a round has one seal")
        wait.setdefault("settled", record)
    elif event in ("resume-round", "abandon-round"):
        resumed = event == "resume-round"
        need(not resumed or seal and seal == (wait.get("settled") or {}).get("sealSha256"), "a return requires the exact settled receipt")
        del entry["awaiting"]
        entry["state"] = "domain" if resumed else "done"
    elif event == "reuse-setup":
        need(entry.get("project") and not runs.get("setup") and not runs.get("domain")
             and not set(done) & {"setup-start", "setup-land", "notes"}, "only an unstarted setup reused a handoff")
        done.extend(("setup-start", "setup-land", "notes"))
    elif event == "publish-handoff":
        need(step in ("source-handoff", "reuse-handoff") and (done == ["classify", step, "publish"] or not done and not runs),
             "a direct handoff overwrote no run")
        entry["done"] = ["classify", step, "publish"]
    else:   # reopen
        reached = next((p for p in reversed(state.PHASES) if p + "-start" in done and (p not in ("review", "final") or runs.get(p))), "queued")
        need(at == "removed" and entry.get("disposition") != "superseded" and generation == entry.get("generation") and phase == reached,
             "a reopening requires the withdrawn generation at the phase it had reached")
        entry["state"] = phase


def apply(entry, event, actor, reason, **args):
    """Take one recorded step, under the rule it was taken by."""
    if event in RETIRED:
        _retired(entry, event, **args)
    elif entry.get("state") == "awaiting" and event in ("bind-run", "dead-letter", "remove"):
        # A brief that waited for its round could be withdrawn or set aside like one in its domain phase.
        entry["state"] = "domain"
        state.transition(entry, event, actor, reason, **args)
        if entry["state"] == "domain":
            entry["state"] = "awaiting"
    else:
        state.transition(entry, event, actor, reason, **args)


def subject(entry, event):
    """What the log says of an entry before and after a step, with the parts that only retired steps changed
    (llm-dlc/retired.md)."""
    row = state.event_subject(entry, event)
    if event in ("hold", "resume"):
        return row
    if entry.get("disposition") == "superseded":
        row["disposition"] = "superseded"
    known = {k: {f: r[f] for f in ("planSha256", "membersOnLine") if f in r}
             for k, r in (entry.get("rounds") or {}).items() if isinstance(r, dict)}
    if event == "await-round" and isinstance(entry.get("rounds"), dict):
        row["rounds"] = known
    if wait := entry.get("awaiting"):
        row["rounds"] = {wait["round"]: known.get(wait["round"], {})}
        row["awaiting"] = {k: wait[k] for k in ("round", "planSha256", "phase", "run", "since") if k in wait}
        if wait.get("settled"):
            row["awaiting"]["settled"] = {"sealSha256": wait["settled"].get("sealSha256")}
    return row


def observation(row):
    action = row["action"]
    def digest(v):
        return isinstance(v, str) and bool(re.fullmatch("[0-9a-f]{64}", v))
    if any(not isinstance(row.get(k), str) or not row[k].strip() for k in ("time", *OBSERVATIONS[action])):
        return False
    if action == "manual-watcher-handover":
        return digest(row["generation"]) and digest(row["occurrence"]) and row["id"] == row["occurrence"]
    if not isinstance(row.get("by"), str) or not row["by"].strip():
        return False
    if action == "family-assigned":
        return isinstance(row.get("family"), dict) and bool(row["family"].get("key"))
    if action == "review-warning":
        run = row.get("domainRun") or row.get("run")
        return isinstance(run, str) and bool(run.strip())
    if action in ("review-waived", "final-warning", "final-skipped"):
        head = row.get("head")
        return isinstance(head, list) and len(head) == 1 and bool(re.fullmatch("[0-9a-f]{40}", str(head[0])))
    if action == "delegate-withdrawn":
        return digest(row.get("planSha256")) and str(row.get("round", "")).isdigit()
    if action in ("setup-continued", "case-job-checkpoint"):
        n = row.get("leg" if action == "setup-continued" else "legs")
        return type(n) is int and n > 0
    return True


def legacy_review(row, op, notes):
    """The three pre-76575108 dispatches consumed review-start without launching a reviewer."""
    pair = PAIRS.get(row["id"])
    if not pair or op.get("args") != {"step": "review-start"}:
        return None
    name = row["name"]
    item = op["input"]
    evidence = notes.get((name, item["runs"].get("domain")), [])
    if len(evidence) != 1:
        raise ValueError("missing or ambiguous review observation")
    note, = evidence
    for doc, ref in ((row, pair["transition"]), (note, pair["note"])):
        if (doc["name"] != name or name != ref["subject"] or doc["action"] != ref["action"]
                or hashlib.sha256(state.row_bytes(doc)).hexdigest() != ref["sha256"]):
            raise ValueError("review evidence mismatch")
    if (op["event"] != "step-finished" or op["actor"] != "queue" or item["name"] != name
            or item.get("generation") != row["before"].get("generation")
            or note.get("generation") != item.get("generation") or "review" in item["runs"]
            or item["runs"]["domain"] != note["domainRun"] or "review-start" in item["done"]
            or dict(item, done=[*item["done"], "review-start"]) != op["result"]):
        raise ValueError("invalid historical review operation")
    return dict(name=name, transaction=row["id"], outcome=pair["outcome"],
                note=pair["note"]["sha256"], transition=pair["transition"]["sha256"])


def replay(rows, snapshot=None, *, root=None):
    durable, ids = {}, set()
    notes, legacy = {}, []
    entries, expected, placements = {}, {}, set()
    additions, witnessed, exceptions = {}, {}, []
    revision = None
    if root:
        got = subprocess.run(["git", "-C", str(root), "rev-parse", "--verify", "HEAD^{commit}"], capture_output=True, text=True)
        revision = got.stdout.strip() if got.returncode == 0 else None
    queue = {}
    compared, differences, informational, implied = Counter(), [], Counter(), Counter()
    for line, row in enumerate(rows, 1):
        action, name = row["action"], row.get("name")
        if action in OBSERVATIONS:
            if not observation(row):
                differences.append({"line": line, "event": action, "why": "invalid observation"})
            else:
                informational[action] += 1
                if action in ("review-skipped", "review-warning") and row.get("domainRun"):
                    notes.setdefault((name, row["domainRun"]), []).append(row)
            continue
        if action == "failed" and name:
            witnessed[name] = str(row.get("problem", ""))
        if action in INFORMATION:
            informational[action] += 1
            continue
        if action in ("hold", "resume") and None in durable:
            informational[action] += 1
            continue
        if action in ("hold", "resume"):
            if action == "resume":
                if not queue.get("hold"):
                    implied["hold evidenced only by heldSince"] += 1
                    if not row.get("heldSince"):
                        differences.append({"line": line, "why": "resume lacks its prior hold time"})
                elif row.get("heldSince") != queue["hold"]["since"]:
                    differences.append({"line": line, "why": "resumed a different hold"})
            apply(queue, action, "watcher", "historical " + action,
                             record={"since": row["time"], "by": row["by"], "reason": row.get("reason")})
            compared[action] += 1
            continue
        if action == "transition":
            try:
                key = row["id"]
                if key in ids or not isinstance(key, str) or not row.get("time"):
                    raise ValueError("duplicate or invalid transaction identity")
                ids.add(key)
                before, after = row["before"], row["after"]
                if name in durable and before != durable[name]:
                    raise ValueError("durable state does not follow the previous transaction")
                exception = None
                for operation in row["operations"]:
                    if decoded := legacy_review(row, operation, notes):
                        exception = decoded
                        continue
                    item = copy.deepcopy(operation["input"])
                    if operation["event"] == "await-round" and "rounds" not in item and "rounds" in operation["result"]:
                        # A retired step (llm-dlc/retired.md), recorded before the input carried the awaited round's
                        # plan (2026-12-07): the plan the result names is the one the entry held, since the handoff
                        # changes no round.
                        item["rounds"] = copy.deepcopy(operation["result"]["rounds"])
                        exceptions.append({"line": line, "name": name, "why": "an await-round recorded without its round's plan in its input (before 2026-12-07)"})
                    apply(item, operation["event"], operation["actor"], operation["reason"], **operation["args"])
                    if subject(item, operation["event"]) != operation["result"]:
                        raise ValueError("transition result differs from the declared rule")
                if before == after:
                    raise ValueError("unchanged transition in journal")
                if name is not None:
                    initial = {"state": "queued", "done": [], "runs": {}, "placement": "entries"}
                    predicted = copy.deepcopy(before if before is not None else initial)
                    if after is None or after.get("state") not in RECORDED_STATES:
                        raise ValueError("invalid durable destination")
                    # Reapply each committed field change, leaving concurrent changes it did not touch intact.
                    for op in row["operations"]:
                        lhs, rhs = op["input"], op["result"]
                        for field in ("state", "done", "runs"):
                            if lhs.get(field) != rhs.get(field):
                                if field == "state" and predicted["state"] == "removed" and op["event"] != "reopen":
                                    continue
                                if field == "done":
                                    for value in set(lhs["done"]) - set(rhs["done"]):
                                        if value in predicted["done"]:
                                            predicted["done"].remove(value)
                                    predicted["done"].extend(v for v in rhs["done"] if v not in lhs["done"] and v not in predicted["done"])
                                elif field == "runs":
                                    for key in set(lhs["runs"]) - set(rhs["runs"]):
                                        if predicted["runs"].get(key) == lhs["runs"][key]:
                                            predicted["runs"].pop(key, None)
                                    predicted["runs"].update({k: v for k, v in rhs["runs"].items() if lhs["runs"].get(k) != v})
                                else:
                                    predicted[field] = rhs[field]
                        if op.get("supersededBy"):
                            if not (op["supersededBy"] == "concurrent withdrawal" and op["event"] == "dead-letter"
                                    and before["state"] == after["state"] == "removed" and after["placement"] == "entries"):
                                raise ValueError("unexplained superseded transition")
                            continue
                        if op["event"] in ("return", "dead-letter"):
                            predicted["placement"] = "deadLetter" if op["event"] == "dead-letter" else "entries"
                        if lhs.get("awaiting") != rhs.get("awaiting") or lhs.get("rounds") != rhs.get("rounds"):
                            if w := rhs.get("awaiting"):
                                predicted["awaiting"] = {k:v for k,v in w.items() if k in ("round", "planSha256", "phase", "run")}
                                if (rhs.get("rounds", {}).get(w["round"]) or {}).get("membersOnLine"):
                                    predicted["awaiting"]["membersOnLine"] = True
                                if w.get("settled"):
                                    predicted["awaiting"]["sealSha256"] = w["settled"]["sealSha256"]
                            else:
                                predicted.pop("awaiting", None)
                    for field in ("state", "done", "runs", "placement", "awaiting"):
                        if predicted.get(field) != after.get(field):
                            raise ValueError(f"durable {field} differs from the authorized operations")
                elif not row["operations"] or row["operations"][-1]["result"].get("hold") != after:
                    raise ValueError("saved hold differs from the authorized operation")
                durable[name] = after
                if exception:
                    legacy.append(exception)
                compared[action] += 1
            except (KeyError, ValueError, TypeError, state.Problem) as exc:
                differences.append({"line": line, "event": action, "why": str(exc)})
            continue
        if name in durable and action in ("add", "start", "remove", "dead-letter", "release", "unblocked", "done",
                                          "reported", "await-round", "settled", "round-abandoned", "reopen"):
            informational[action] += 1
            continue
        if not name:
            differences.append({"line": line, "event": action, "why": "missing entry name"})
            continue
        e = entries.setdefault(name, {"name": name, "state": "queued", "done": [], "runs": {}})
        old = expected.setdefault(name, "queued")
        try:
            if action == "add":
                additions[name] = hashlib.sha256(json.dumps(row,sort_keys=True).encode()).hexdigest()
                if old == "removed":
                    entries[name] = {"name": name, "state": "queued", "done": [], "runs": {}}
                expected[name] = "queued"
            elif action == "start":
                run = row["run"]
                phase = (row.get("ranWith") or {}).get("phase") or next((p for p in ("setup", "generate") if run.endswith("-" + p)), "domain")
                if old == "awaiting":
                    wait = e["awaiting"]
                    apply(e, "resume-round", "queue", "historical return", round_id=row["round"]["returns"],
                                     plan=wait["planSha256"], seal=row["round"]["sealSha256"])
                else:
                    if old in state.PHASES and old != phase and old + "-land" not in e["done"]:
                        # This journal starts the next phase after the previous one landed; it did not log each landing.
                        apply(e, "step-finished", "queue", "implied by the next start", step=old + "-land")
                        implied["prior landing"] += 1
                    apply(e, "phase-start", "queue", "historical start", phase=phase)
                e["runs"][phase] = run
                apply(e, "step-finished", "queue", "historical start", step=phase + "-start")
                expected[name] = phase
            elif action == "await-round":
                if "domain-land" not in e["done"]:
                    apply(e, "step-finished", "queue", "landed declaration", step="domain-land")
                    implied["parent landing"] += 1
                wait = {k: row[k] for k in ("round", "planSha256", "run", "phase")}
                apply(e, "await-round", "queue", "landed declaration", record=wait)
                expected[name] = "awaiting"
            elif action == "settled":
                apply(e, "round-seal", "queue", "sealed receipt", round_id=row["round"],
                                 plan=e["awaiting"]["planSha256"], record={"sealSha256": row["sealSha256"]})
            elif action in ("reuse-handoff", "source-handoff", "reported", "done"):
                if action.endswith("-handoff"):
                    apply(e, "publish-handoff", "queue", "direct publication", step=action)
                if old != "done":
                    apply(e, "complete", "queue", "historical " + action)
                expected[name] = "done"
            elif action == "dead-letter":
                apply(e, "dead-letter", "queue", "recorded blocker", record={"blocker": row["blocker"]})
                placements.add(name)
            elif action in ("release", "unblocked"):
                if row.get("returned") == "the queue" or action == "unblocked":
                    apply(e, "return", "watcher", "released blocker")
                    placements.discard(name)
            elif action == "reopen":
                apply(e, "reopen", "person", "recorded reopening", phase=row["state"], generation=row.get("generation"))
                expected[name] = row["state"]
            elif action == "round-abandoned":
                wait = e["awaiting"]
                apply(e, "abandon-round", "watcher", "abandoned", round_id=row["round"], plan=wait["planSha256"])
                expected[name] = "done"
            elif action == "remove":
                if name in placements:
                    apply(e, "return", "watcher", "withdrawn from dead letters")
                    placements.discard(name)
                apply(e, "remove", "watcher", "historical withdrawal")
                expected[name] = "removed"
            else:
                raise ValueError("unclassified journal action")
            actual = entries[name]
            if actual["state"] != expected[name] or bool(actual.get("deadLetter")) != (name in placements):
                raise ValueError(f"expected {expected[name]}, observed {actual['state']}")
            compared[action] += 1
        except (KeyError, ValueError, state.Problem) as exc:
            differences.append({"line": line, "name": name, "event": action, "why": str(exc)})
    gaps = []
    if snapshot is not None:
        snapshot = state.migrate(snapshot)
        if snapshot.get("hold") and root:
            snapshot["hold"] = state.run_common.portable_value(snapshot["hold"], root)
        state.validate(snapshot)
        by_name = {e["name"]: e for e in state.everywhere(snapshot)}
        projected = state.audit_view(snapshot)
        for name, projection in durable.items():
            if projected.get(name) != projection:
                differences.append({"name": name, "why": "snapshot differs from its last durable transition"})
        for missing in sorted(expected.keys() - by_name.keys() - durable.keys()):
            if additions.get(missing) in CALIBRATION_ADDS and expected[missing] == "queued" and not entries[missing]["runs"]:
                exceptions.append({"name": missing, "why": "VF-094: the submission was made in the run workspace"})
            else:
                differences.append({"name": missing, "why": "journal entry missing from snapshot"})
        if None not in durable and (queue.get("hold") or {}).get("since") != (snapshot.get("hold") or {}).get("since"):
            differences.append({"why": "active hold differs from the journal"})
        for e in by_name.values():
            if e["name"] in durable:
                continue
            model = entries.get(e["name"], {})
            if e["name"] in entries:
                if (e["name"] in placements) != bool(e.get("deadLetter")):
                    differences.append({"name": e["name"], "why": "wrong placement"})
                for phase, run in model.get("runs", {}).items():
                    actual = e["runs"].get(phase)
                    if actual != run:
                        if actual and f"single_run.py land {actual}:" in witnessed.get(e["name"], ""):
                            exceptions.append({"name": e["name"], "why": "later landing names a replacement run", "run": actual})
                        else:
                            differences.append({"name": e["name"], "why": f"{phase} run differs"})
                if set(model.get("done", [])) - set(e["done"]):
                    differences.append({"name": e["name"], "why": "witnessed completed steps missing"})
                waiting = model.get("awaiting") or {}
                if waiting.get("round") != (e.get("awaiting") or {}).get("round"):
                    differences.append({"name": e["name"], "why": "waiting round differs"})
            observed = expected.get(e["name"])
            if observed == e["state"]:
                continue
            row = {"name": e["name"], "journal": observed, "snapshot": e["state"]}
            # A completed proof-line phase has a separately committed finish event. Require the exact
            # generation, stage and producer; a generic project path is no evidence of completion.
            phase = "generate" if e.get("brief") else "domain"
            producer = e["runs"].get(phase)
            witness = None
            if (root and observed == "queued" and e["state"] == "done" and e.get("project")
                    and e.get("generation") and phase + "-land" in e["done"] and "checkpoint" in e["done"]):
                directory = Path(e["project"]) / "assembly" / e["generation"]
                if revision and not directory.is_absolute() and ".." not in directory.parts:
                    paths = subprocess.check_output(["git", "-C", str(root), "ls-tree", "-r", "--name-only", revision,
                                                     "--", str(directory)], text=True).splitlines()
                    for path in paths:
                        if not path.endswith(".json"):
                            continue
                        fact = json.loads(subprocess.check_output(["git", "-C", str(root), "show", f"{revision}:{path}"]))
                        if (fact.get("action"), fact.get("stage"), fact.get("generation"), fact.get("producer")) == (
                                "finish", phase, e["generation"], producer):
                            witness = f"{revision}:{path}"
                            break
            if witness:
                gaps.append({**row, "evidence": witness})
            else:
                differences.append({**row, "why": "queue snapshot disagrees with its command journal"})
    return {"legacyReviews": legacy, "compared": dict(compared), "informational": dict(informational), "implied": dict(implied),
            "historicalExceptions": exceptions, "separateProjectRecords": gaps, "differences": differences}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("journal", type=Path, nargs="?", help="a journal file; without it, the checkout's whole log "
                        "(the frozen llm-dlc/loops/queue.jsonl, then llm-dlc/loops/queue-journal/), read as the queue reads it")
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2], help="checkout holding the matching assembly records")
    args = parser.parse_args()
    lines = args.journal.read_text().splitlines() if args.journal else state.journal_lines(args.root)
    report = replay((json.loads(line) for line in lines if line.strip()),
                    json.loads(args.snapshot.read_bytes()) if args.snapshot else None, root=args.root)
    print(json.dumps(report, indent=2))
    return bool(report["differences"])
