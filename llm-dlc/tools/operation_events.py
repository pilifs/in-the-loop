"""Count observed interventions. An observation never grants permission to continue."""
import hashlib
import json
import re
from datetime import datetime, timezone

KINDS = ("manual-watcher-handover", "user-wakeup", "permission-denied", "permission-no-verdict")


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def identifier(value):
    return value if isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9_./:#-]{1,240}", value) else identity(value)


def instant(value):
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return (1, (stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)).timestamp())
    except (ValueError, AttributeError):
        return (0, str(value))  # a rehearsal's injected clock


def report(journal, clients=(), since=None, until=None):
    occurrences, coverage, completed, members, observed_cases, journal_ids = {}, set(), {}, {}, set(), set()
    unknown = set()
    interventions = {}
    lower, upper = instant(since) if since else None, instant(until) if until else None

    def inside(at):
        return (lower is None or at and instant(at) >= lower) and (upper is None or at and instant(at) <= upper)

    def add(run, kind, source, token, at, correlation=None):
        if not run or kind not in KINDS or not token or not inside(at):
            return
        run, token = identifier(run), identifier(token)
        key = (run, kind, correlation or (source + "/" + token))
        row = occurrences.setdefault(key, {"run": run, "kind": kind, "at": at, "sources": []})
        ref = {"source": source, "id": token}
        if ref not in row["sources"]:
            row["sources"].append(ref)

    for item in journal:
        at = item.get("time")
        if not inside(at):
            continue
        event = item.get("id") or identity(item)
        journal_ids.add(event)
        run = item.get("run") or item.get("name")
        if item.get("action") == "transition":
            for index, op in enumerate(item.get("operations") or []):
                if op.get("actor") == "watcher" and op.get("event") in ("hold", "resume", "remove", "return"):
                    key = identifier(event) + "/" + str(index)
                    interventions[key] = {"run": identifier(run) if run else None, "reason": "watcher-" + op["event"],
                                          "at": at, "source": "queue", "id": key}
        if item.get("action") == "member" and item.get("entry"):
            members.setdefault((run, str(item.get("round"))), set()).add(item["entry"])
        if item.get("action") == "settled" and item.get("byOutcome") and run:
            completed[(run, str(item.get("round")))] = item["byOutcome"].get("reported", 0)
        if item.get("action") in KINDS:
            add(run, item["action"], "queue", event, at, item.get("occurrence"))
    for doc in clients:
        run, session = doc.get("run"), doc.get("session_id")
        tools = doc.get("tools")
        if not run or not session or not isinstance(tools, list):
            unknown.add(identifier(run) if run else "unattributed")
            continue
        def call_id(item):
            token = item.get("id") or item.get("callId")
            if not token and doc.get("source", {}).get("log_sha256") and isinstance(item.get("seq"), int):
                token = doc["source"]["log_sha256"] + "/" + str(item["seq"])
            return token
        identified = [t for t in tools if isinstance(t, dict) and call_id(t)]
        if len(identified) != len(tools) or not tools and not (doc.get("window") or doc.get("source", {}).get("log_sha256")):
            unknown.add(identifier(run))
        window = doc.get("window")
        covered_window = isinstance(window, list) and len(window) == 2 and all(isinstance(at, str) and inside(at) for at in window)
        if (identified and not since and not until) or any(inside(t.get("start") or t.get("at")) for t in identified) or covered_window:
            coverage.add(identifier(run))
            observed_cases.add(doc.get("case") or run)
        for item in identified:
            token = call_id(item)
            kind = item.get("permissionOutcome")
            if item.get("error_kind") == "denied":
                kind = "permission-denied"
            elif item.get("error_kind") == "blocked" and "no verdict" in str(item.get("error", "")).lower():
                kind = "permission-no-verdict"
            if kind in KINDS[2:] and token:
                add(run, kind, "client/" + identifier(session), token, item.get("start") or item.get("at"), item.get("occurrence"))
        for item in doc.get("observations", []):
            source = "watcher-report" if item.get("source") == "watcher-report" else "client/" + identifier(session)
            add(run, item.get("kind"), source, item.get("id"), item.get("at"), item.get("occurrence"))
            corroborating = item.get("corroboratingQueueEvent")
            if corroborating in journal_ids and item.get("occurrence"):
                add(run, item.get("kind"), "queue", corroborating, item.get("at"), item["occurrence"])
    events = sorted(occurrences.values(), key=lambda row: (row["run"], row["at"] or "", row["kind"], row["sources"][0]["id"]))
    completed_members = set().union(*(cases for key, cases in members.items() if completed.get(key) == len(cases)))
    return {"schema": "run-interventions/v1", "window": [since, until], "completedCases": sum(completed.values()),
            "completedCasesWithIdentifiedClientTelemetry": len(completed_members & observed_cases),
            "observedClientRuns": sorted(coverage), "unknownClientRuns": sorted(unknown),
            "clientCoverage": "observed for listed runs" if coverage else "unknown",
            "manualWatcherInterventions": {"observed": len(interventions) + sum(r["kind"] == KINDS[0] for r in events),
                                           "unknownRun": sum(not r["run"] for r in interventions.values()),
                                           "transitions": [interventions[k] for k in sorted(interventions)]},
            "counts": {kind: sum(row["kind"] == kind for row in events) for kind in KINDS}, "events": events}
