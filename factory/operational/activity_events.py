"""Selected writer commands and receipts. Never infer current queue or process state from them."""
from __future__ import annotations

import json

from factory.base.refs import OID, encoded, key
from factory.operational import database, project, source

BRIEF = "ApproveBriefGeneration"
CONTINUE, FINISH = "ContinueRun", "FinishRun"
LAUNCH, START, END = "LaunchAgentLeg", "AgentLegStarted", "AgentLegEnded"
UNKNOWN, FINISHED = "LaunchReconciliationNeeded", "RunFinishObserved"
CANCEL, SELECT = "CancelRunGeneration", "SelectEligibleParent"
PREFIX = {BRIEF: "brief/", CONTINUE: "run/", SELECT: "parent/", CANCEL: "run-control/", FINISH: "finish/"}
REQUEST = {LAUNCH: CONTINUE, START: CONTINUE, END: CONTINUE, UNKNOWN: CONTINUE, FINISHED: FINISH}
KINDS = PREFIX.keys() | REQUEST.keys()
PHASES = ("generate", "setup", "domain", "review", "final")
OUTCOMES = ("clean", "stopped", "sign-in", "failed")
REFERENCES = ("brief", "approval", "run", "leg", "member", "request", "previous")
FIELDS = set(project.POSITION) | set(REFERENCES) | {"type", "version", "kind", "parent", "phase", "outcome", "generation"}


def _require(ok):
    if not ok:
        raise source.Gap("invalid-activity-event")


def _digest(value):
    _require(project._match(project.SHA, value))
    return value


def _name(value):
    _require(isinstance(value, str) and 0 < len(value) <= 256)
    return key(value)


def _member(value):
    # Older submissions also have text generation identifiers. Do not expose their spelling.
    if type(value) is int and 0 <= value < 2**63:
        return key(value)
    return _name(value)


def _cut(doc, repo):
    fields = {k: doc.get(k) for k in project.POSITION} if isinstance(doc, dict) else {}
    if not project._valid("until", fields) or fields["repository"] != repo or not fields["seq"]:
        raise database.Error("invalid-activity-position")
    return fields


def position(db, repo):
    """The exact last verified ledger row, including any tail outside the event filter."""
    row = db.execute("SELECT doc FROM activity_positions WHERE key=?", (repo + ":",)).fetchone()
    if not row:
        return None
    try:
        doc = json.loads(row[0])
        cut = _cut(doc, repo)
        if row[0] == encoded(dict(cut, type="activity_positions", version=1)):
            return cut
    except (ValueError, TypeError, RecursionError):
        pass
    raise database.Error("invalid-activity-position")


def _validate(doc):
    _require(set(doc) == FIELDS and doc["type"] == ("brief_events" if doc["kind"] == BRIEF else "run_events"))
    _require(doc["version"] == 1 and doc["kind"] in KINDS)
    _require(doc["generation"] is None or type(doc["generation"]) is int and 0 < doc["generation"] < 2**63)
    _require(doc["phase"] in (None, *PHASES) and doc["outcome"] in (None, *OUTCOMES))
    _require(doc["parent"] is None or project._match(OID, doc["parent"]))
    for field in REFERENCES:
        if doc[field] is not None:
            _digest(doc[field])


def _prior(db, at, identity, kind, **expected):
    """Resolve by exact event ID, never by a nearby name or an assumed consecutive sequence."""
    repo = at["repository"]
    row = db.execute("SELECT doc FROM run_events WHERE key=?", (repo + ":" + _digest(identity),)).fetchone()
    if not row:
        raise source.Gap("missing-activity-link")
    doc = json.loads(row[0])
    _validate(doc)
    before = _cut(doc, repo)
    if (before["seq"] >= at["seq"] or before["baseline"] != at["baseline"] or before["id"] != identity
            or doc["kind"] != kind or any(doc[k] != value for k, value in expected.items())):
        raise source.Gap("broken-activity-link")
    return doc


def _command(db, doc, event):
    kind, payload = doc["kind"], event["payload"]
    command = _digest(event["command"])
    repo = doc["repository"]
    _require(doc["id"] == key([repo, kind, command]))
    doc["generation"] = event["generation"]
    _require(doc["generation"] is not None)
    if kind == BRIEF:
        subject = event["aggregate"].removeprefix(PREFIX[kind])
        doc.update(brief=_name(subject), approval=_digest(payload["digest"]))
        member = payload.get("memberGeneration", payload.get("generation"))
        if member is not None:
            doc["member"] = _member(member)
    else:
        subject = payload["run"]
        doc["run"] = _name(subject)
    _require(event["aggregate"] == PREFIX[kind] + subject)
    if kind in (CONTINUE, FINISH, SELECT):
        doc["member"] = _member(payload["memberGeneration"])
    if kind in (CONTINUE, SELECT):
        doc["parent"] = source._oid(payload["parent"])
    if kind == CONTINUE:
        doc.update(phase=payload.get("phase"), leg=_name(payload["leg"]))
        if payload.get("entry") is not None:
            doc["brief"] = _name(payload["entry"])
        if payload.get("brief") is not None:
            doc["approval"] = _digest(payload["brief"]["digest"])
        if payload.get("dependency") is not None:
            # A review can name another run's end. Only the ID establishes the dependency.
            doc["previous"] = _prior(db, doc, payload["dependency"], END)["id"]
    if kind == FINISH:
        doc["phase"] = payload.get("stage")
    if kind in (CANCEL, FINISH):
        # Historical handovers before leg selection was recorded have no such link.
        if kind == CANCEL or payload.get("leg") is not None:
            selected = key([repo, CONTINUE, _digest(payload["leg"])])
            leg = _prior(db, doc, selected, CONTINUE, run=doc["run"])
            if kind == FINISH:
                _require((doc["phase"], doc["member"]) == (leg["phase"], leg["member"]))
            doc.update(previous=selected, leg=leg["leg"], brief=leg["brief"], approval=leg["approval"])


def _fact(db, doc, event):
    kind, repo = doc["kind"], doc["repository"]
    cause = _digest(event["cause"])
    aggregate = PREFIX[REQUEST[kind]] + event["run"]
    _require(event["aggregate"] == aggregate and doc["id"] == key([repo, kind, aggregate, cause]))
    doc["run"] = _name(event["run"])
    issuer = key([repo, REQUEST[kind], cause])
    issued = _prior(db, doc, issuer, REQUEST[kind], run=doc["run"])
    doc.update(request=issuer, previous=issuer)
    for field in ("brief", "approval", "leg", "member", "phase", "parent"):
        doc[field] = issued[field]
    if kind in (LAUNCH, START, UNKNOWN):
        _require(event["reservation"] == cause)
    if kind in (LAUNCH, START):
        _require(event["parent"] == doc["parent"])
    if kind in (LAUNCH, START, END):
        _require(_name(event["leg"]) == doc["leg"])
    if kind in (START, END):
        prior = LAUNCH if kind == START else START
        identity = key([repo, prior, aggregate, cause])
        doc["previous"] = _prior(db, doc, identity, prior, request=issuer, leg=doc["leg"], run=doc["run"])["id"]
    if kind in (END, FINISHED):
        _require(_member(event["memberGeneration"]) == doc["member"])
    if kind == END:
        _require(event["outcome"] in OUTCOMES)
        doc["outcome"] = event["outcome"]
    if kind == FINISHED:
        _require(event.get("stage") == doc["phase"])
        selected = key([repo, CONTINUE, _digest(event["leg"])]) if event.get("leg") is not None else None
        _require(selected == issued["previous"])


def _event(db, at, event):
    try:
        kind = event["kind"]
        _require(event["schema"] == "itl-writer-event/v1" and event["id"] == at["id"]
                 and event["repository"] == at["repository"] and kind in KINDS)
        doc = dict.fromkeys(FIELDS) | at
        doc.update(type="brief_events" if kind == BRIEF else "run_events", version=1, kind=kind)
        if kind in PREFIX:
            _command(db, doc, event)
        else:
            _fact(db, doc, event)
        _validate(doc)
        return doc
    except (KeyError, TypeError, AttributeError, ValueError, RecursionError):
        raise source.Gap("invalid-activity-event") from None


def catch_up(db, root, repo, target, *, check=lambda: None):
    """Advance only this projection, one durable transition at a time, through the supplied writer cut."""
    instance = database.instance(db)
    saved, target = position(db, repo), _cut(target, repo)
    source.pin(root, target)
    if saved:
        if saved == target:
            return
        if saved["seq"] >= target["seq"] or saved["baseline"] != target["baseline"]:
            raise source.Gap("activity-regressed")
        source.pin(root, saved)
    for at, event in source.transitions(root, saved, target, kinds=KINDS):
        doc = _event(db, at, event) if event is not None else None
        check()
        with db:
            db.execute("BEGIN IMMEDIATE")
            if database.instance(db) != instance or position(db, repo) != saved:
                raise database.Error("activity-moved")
            if doc:
                table, name = doc["type"], repo + ":" + doc["id"]
                if db.execute(f"SELECT 1 FROM {table} WHERE key=?", (name,)).fetchone():
                    raise source.Gap("conflicting-activity-event")
                db.execute(f"INSERT INTO {table} VALUES (?,?)", (name, encoded(doc)))
            db.execute("INSERT OR REPLACE INTO activity_positions VALUES (?,?)",
                       (repo + ":", encoded(dict(at, type="activity_positions", version=1))))
        saved = at
    if saved != target:
        raise source.Gap("missing-activity-endpoint")
    source.pin(root, target)
