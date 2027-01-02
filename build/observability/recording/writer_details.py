"""Optional, immutable detail attached to the generic writer rows of a complete scan.

Never copy a command payload, lease, actor, path, message, disclosure answer or
archive receipt. Historical v1 events retain their original inputs and payloads.
"""
import hashlib
import re

from factory_events import identity
from factory.landing.writer_ledger import encoded, fact_document


_OBJECT = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
_DIGEST = re.compile(r"[0-9a-f]{64}")
_PHASES = ("generate", "setup", "domain", "review", "final")
_INTERVENTIONS = ("manual-watcher-handover", "user-wakeup", "permission-denied", "permission-no-verdict")
_POLL_OUTCOMES = ("due", "clean", "failed", "stopped", "sign-in", "launch_unknown",
                  "permission-denied", "permission-no-verdict")
# The cause of a fact names the issuing command. Other causes may instead
# identify immutable inputs, an event, or a delivery. Never join by proximity.
_COMMANDS = {
    "QueueModeChanged": "ConfigureQueue",
    "OrdinaryPollAuthorized": "OrdinaryPollDue",
    "OrdinaryPollObserved": "OrdinaryPollDue",
    "WatcherAttentionRequested": "OrdinaryPollDue",
    "LaunchReconciliationNeeded": "ContinueRun",
    "AgentLegEnded": "ContinueRun",
    "RunFinishObserved": "FinishRun",
    "DevelopCheckpointPublished": "RequestCheckpoint",
    "MainAdvanced": "RequestPromotion",
}


def _object(value):
    return value if isinstance(value, dict) else {}


def _select(data, *, pins="", digests="", numbers="", choices=None):
    result = {}
    for names, pattern in ((pins, _OBJECT), (digests, _DIGEST)):
        for name in names.split():
            value = data.get(name)
            if isinstance(value, str) and pattern.fullmatch(value):
                result[name] = value
    for name in numbers.split():
        value = data.get(name)
        if type(value) is int and 0 <= value < 2**63:
            result[name] = value
    for name, options in (choices or {}).items():
        if data.get(name) in options:
            result[name] = data[name]
    return result


def _counts(data, **collections):
    return {name + "Count": len(data[name]) for name, shape in collections.items()
            if isinstance(data.get(name), shape)}


def _extra(kind, fact):
    p = _object(fact.get("payload"))
    if kind in ("SubmissionRecorded", "CommitLanded", "SubmissionSatisfied"):
        result = _select(fact, pins="pin descriptor", digests="predecessor")
        result.update(_counts(fact, parents=list, paths=list))
        evidence = _object(fact.get("evidence"))
        result.update(_counts(evidence, bindings=list, preparedReviews=dict))
        result.update(_select(evidence, pins="checkedBase", digests="preparedManifest"))
        integrity = _select(_object(evidence.get("integrity")), numbers="errors commits bindings",
                            choices={"status": ("passed", "already-reachable")})
        if integrity:
            result["integrity"] = integrity
        return result
    if kind == "WriterInitialized":
        # The index is a repository-relative path. Do not include its spelling.
        if isinstance(fact.get("bindingIndex"), str) and fact["bindingIndex"]:
            return dict(hasBindingIndex=True)
        return _counts(fact, bindingIndex=dict)
    if kind == "BaselineImported":
        return _select(fact, digests="inventory", numbers="entries historicalDeliveries")
    if kind == "LegacyRemoteIntentObserved":
        return _select(fact, pins="target", digests="inputSha256")
    if kind == "ConfigureVerification":
        result = _select(p, choices={"verification": ("watcher", "shadow", "execute")})
        actions = p.get("actions")
        if isinstance(actions, list) and all(a in ("collect", "resolve", "runner") for a in actions):
            result["actions"] = sorted(set(actions))
        return result
    if kind in ("QueueModeChanged", "ConfigureQueue"):
        return _select(fact if kind == "QueueModeChanged" else p,
                       choices={"authority": ("watcher-only", "armed", "stopped"), "scope": ("brief-queue",)})
    if kind == "OrdinaryPollDue":
        return _select(p, numbers="modeGeneration memberGeneration", choices={"outcome": _POLL_OUTCOMES})
    if kind in ("OrdinaryPollAuthorized", "OrdinaryPollObserved", "WatcherAttentionRequested"):
        return {**_select(fact, numbers="modeGeneration mutations", digests="source"),
                **_counts(fact, started=list, landed=list)}
    if kind in ("ContinueRun", "ApproveBriefGeneration"):
        brief = p if kind == "ApproveBriefGeneration" else _object(p.get("brief"))
        result = _select(p, numbers="memberGeneration pollGeneration runControl", pins="parent",
                         digests="dependency replaces")
        pins = _select(brief, numbers="revision generation", digests="definitionSha256 digest")
        if pins:
            result["brief"] = pins
        if isinstance(p.get("continuation"), str) and _DIGEST.fullmatch(p["continuation"]):
            result["continuation"] = True
        return result
    if kind == "SelectEligibleParent":
        return _select(p, pins="parent", numbers="memberGeneration")
    if kind == "AgentLegEnded":
        return _select(fact, pins="finalHead finalDirty", numbers="memberGeneration pollGeneration")
    if kind in ("FinishRun", "RunFinishObserved"):
        source = p if kind == "FinishRun" else fact
        result = _select(source, pins="commit", numbers="memberGeneration", choices={"stage": _PHASES})
        if type(source.get("journalPending")) is bool:
            result["journalPending"] = source["journalPending"]
        return {**result, **_counts(source, steps=list)}
    if kind == "ReviewEvidenceAvailable":
        if "job" not in fact and "receipt" not in fact:
            return {"basis": "registration-change"} if _select(fact, pins="revision") else {}
        if isinstance(fact.get("job"), str) and fact["job"] and _select(fact, digests="receipt"):
            return {"basis": "receipt"}
        return {}
    if kind == "PrepareReview":
        return {**_select(p, digests="plan handler"), **_counts(p, receipts=list)}
    if kind == "ViewPublished":
        return _counts(fact, files=dict, receipts=dict, changes=dict)
    if kind == "ClassifyCandidates":
        result = {**_select(p, pins="base"), **_counts(p, decisions=dict)}
        result.update(_counts(_object(p.get("confirmation")), edits=list))
        return result
    if kind == "JobReceiptObserved":
        result = _counts(fact, observations=list)
        if "observationsCount" in result:
            result["actionCount"] = sum(_object(item).get("level") == "action" for item in fact["observations"])
        return result
    if kind == "JobActionObserved":
        return _select(_object(fact.get("observation")),
                       choices={"level": ("action", "cleared", "wait", "info"),
                                "source": ("collector", "queue", "receipt")})
    if kind == "InterventionObserved":
        return _select(_object(fact.get("observation")), choices={"kind": _INTERVENTIONS})
    if kind == "InterventionWindow":
        result = _select(fact, numbers="completedCases completedCasesWithIdentifiedClientTelemetry")
        result.update(_counts(fact, observedClientRuns=list, unknownClientRuns=list))
        counts = _select(_object(fact.get("counts")), numbers=" ".join(_INTERVENTIONS))
        if counts:
            result["counts"] = counts
        return result
    if kind == "RequestCheckpoint":
        return _select(p, pins="before target")
    if kind == "RequestPromotion":
        return {**_select(p, pins="base target tree", digests="inventory"), **_counts(p, transfers=list)}
    if kind == "PublicTransferRequested":
        return _select(fact, digests="digest",
                       choices={"kindOfCut": ("trace-snapshot", "session-log", "subagent-log")})
    if kind == "TracePublished":
        return _select(fact, digests="named", choices={"readback": ("verified",)})
    if kind == "TraceWithdrawn":
        return {**_select(fact, choices={"readback": ("absent",)}), **_counts(fact, representations=list)}
    if kind == "MainAdvanced":
        return _select(fact, pins="tag tagTarget")
    if kind == "WriterRetentionObserved":
        return _counts(fact, pins=list)
    if kind == "WriterRetentionPlanned":
        return _select(_object(fact.get("receipt")), numbers="keepDays count refsBefore refsAfter")
    return {}


def _digest(value):
    return hashlib.sha256(encoded(value).encode()).hexdigest()


def _matches(fact, request):
    """A command ID alone cannot validate a different target or run."""
    kind = fact["kind"]
    p = _object(request.get("payload"))
    if kind in ("MainAdvanced", "DevelopCheckpointPublished"):
        old, new = p.get("base" if kind == "MainAdvanced" else "before"), p.get("target")
        return (fact["aggregate"] == request.get("aggregate") and len(_select(fact, pins="before after")) == 2
                and (old, new) == (fact.get("before"), fact.get("after"))
                and (kind != "MainAdvanced" or fact.get("tagTarget") == new))
    if kind == "QueueModeChanged":
        return (type(fact.get("generation")) is int and request["generation"] == fact["generation"]
                and p.get("authority") == fact.get("authority") in ("armed", "stopped", "watcher-only")
                and p.get("scope") == fact.get("scope") == "brief-queue")
    if kind in ("AgentLegEnded", "RunFinishObserved", "LaunchReconciliationNeeded"):
        if (fact["aggregate"] != request.get("aggregate") or not isinstance(p.get("run"), str)
                or p["run"] != fact.get("run")):
            return False
        if kind == "LaunchReconciliationNeeded":
            return fact.get("reservation") == request["command"]
        return (isinstance(p.get("leg"), str) and p["leg"] == fact.get("leg")
                and type(p.get("memberGeneration")) is int and type(fact.get("memberGeneration")) is int
                and p["memberGeneration"] == fact["memberGeneration"]
                and (kind != "RunFinishObserved" or p.get("stage") == fact.get("stage")))
    return isinstance(p.get("source"), str) and p["source"] == fact.get("source")


def _cause(fact, commands, blockers):
    kind, repo = fact["kind"], fact["repository"]
    cmd = fact.get("command")
    if kind in _COMMANDS.values() and isinstance(cmd, str) and _DIGEST.fullmatch(cmd):
        if fact["id"] == _digest([repo, kind, cmd]) and type(fact.get("generation")) is int:
            commands[kind, cmd] = fact
    if kind not in _COMMANDS and kind not in ("JobActionObserved", "JobActionCleared"):
        return None
    cause, aggregate = fact.get("cause"), fact.get("aggregate")
    if (not isinstance(cause, str) or not isinstance(aggregate, str)
            or fact["id"] != fact_document(repo, kind, aggregate, cause, {})["id"]):
        return None
    if kind in _COMMANDS:
        request = commands.get((_COMMANDS[kind], cause))
        return request["id"] if request and _matches(fact, request) else None
    # The blocker contains private detail. Use it only for the writer's exact
    # predecessor check. No part of it is copied into the detail observation.
    token = fact.get("blocker")
    if not isinstance(token, str) or not token:
        return None
    previous, prior = blockers.get((aggregate, token), (None, None))
    if kind != previous and cause == _digest([token, prior]):
        blockers[aggregate, token] = kind, fact["id"]
        return prior
    return None


def details(group, records):
    """Add bounded supplements to a complete ordered scan, after its generic rows."""
    commands, blockers = {}, {}
    last, count, repository = 0, 0, None
    for record in records:
        seq, ident, kind, p = (record[k] for k in ("seq", "id", "kind", "payload"))
        if repository is None:
            repository = p["repository"]
        if (type(seq) is not int or seq <= last or p["repository"] != repository
                or (p["id"], p["kind"]) != (ident, kind)):
            raise ValueError("inconsistent writer detail scan")
        last = seq
        fields = _extra(kind, p)
        cause = _cause(p, commands, blockers)
        if not fields and not cause:
            continue
        refs = [identity("writer/" + repository, ident)]
        if cause:
            refs.append(identity("writer/" + repository, cause))
        group.add("writer-detail/" + repository, ident, "WriterDetail",
                  dict(kind=kind, seq=seq, fields=fields), *refs)
        count += 1
    return count
