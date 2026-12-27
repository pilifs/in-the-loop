"""Factory session facts for a disposable ITL journal. No archive, Git or client access."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import tomllib


KINDS = Path(__file__).with_name("session-events.toml")
FORM = 1
LIMIT = 1024
MAX_BYTES = 16384
DECLARATIONS = tomllib.loads(KINDS.read_text(encoding="utf-8"))
if DECLARATIONS.pop("schema") != "itl-events/v1":
    raise ValueError("unsupported session declarations")


class Invalid(ValueError):
    """A fact cannot be shared under this contract."""


class Gap(Invalid):
    """A required fact or a complete prefix is unavailable."""


class Conflict(Invalid):
    """A stable identity or an accepted transition would be overwritten."""


def _require(ok, reason, error=Invalid):
    if not ok:
        raise error(reason)


def _opaque(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{32}", value)


def _facts(spec, values, references):
    """Use the ITL declarations as a closed field list. Narrow 'name' to an opaque handle."""
    required, optional = spec["facts"], spec.get("optional", {})
    _require(type(values) is dict and required.keys() <= values.keys() <= (required | optional).keys(),
             "missing or undeclared fact")
    for key, field in (required | optional).items():
        if key in values:
            _field(field, values[key], references)


def _field(field, value, references):
    if isinstance(field, dict):
        if "list" in field:
            _require(type(value) is list and len(value) <= 32, "invalid list")
            for item in value:
                _field(field["list"], item, references)
        else:
            _facts(field, value, references)
    elif isinstance(field, list):
        _require(isinstance(value, str) and value in field, "invalid choice")
    elif field == "flag":
        _require(type(value) is bool, "invalid flag")
    elif field == "number":
        _require(type(value) is int and 0 <= value < 2**63, "invalid count")
    elif field in ("git", "digest"):
        sizes = (64,) if field == "digest" else (40, 64)
        _require(isinstance(value, str) and len(value) in sizes and re.fullmatch("[0-9a-f]+", value), "invalid digest")
    else:
        _require(field in ("event", "name") and _opaque(value), "expected opaque reference")
        if field == "event" and value not in references:
            references.append(value)


def _actor(actor):
    if actor in ({"kind": "unknown"}, {"kind": "person", "known": "terminal"}):
        return
    _require(type(actor) is dict and _opaque(actor.get("id")), "invalid actor")
    if actor.get("kind") == "service":
        _require(actor.keys() == {"kind", "id", "known"} and actor["known"] == "process", "invalid recorder")
    else:
        _require(actor.keys() == {"kind", "id", "client", "known"} and actor["kind"] == "agent"
                 and actor["known"] in ("session", "stated") and actor["client"] in ("claude", "codex", "agy"),
                 "invalid actor basis")


def _encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def event(kind, operation, *, occurred, actor, **facts):
    """Build one v1 ITL event. The caller allocates the operation ID once, before retrying."""
    return _event(DECLARATIONS, kind, operation, occurred, actor, facts)


def _event(declarations, kind, operation, occurred, actor, facts):
    _require(isinstance(kind, str) and kind in declarations and _opaque(operation), "invalid event identity")
    _actor(actor)
    _require(isinstance(occurred, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", occurred, re.ASCII),
             "expected UTC milliseconds")
    try:
        datetime.fromisoformat(occurred)
    except ValueError:
        raise Invalid("invalid event time") from None
    inputs = []
    declaration = declarations[kind]
    _facts(declaration, facts, inputs)
    if kind == "CutGitObserved":
        for field in ("landing", "line"):
            _require((field in facts) == (facts["outcome"] != "refused"), "inconsistent Git evidence")
    row = dict(id=operation, kind=kind, version=declaration["version"], item="session/" + facts["repo"],
               actor=actor, occurred=occurred, inputs=sorted(inputs), data=facts)
    _require(len(_encode(row)) <= MAX_BYTES, "event too large")
    return deepcopy(row)


def validate(row):
    """Recheck the envelope on every read, including input order and the attribution basis."""
    _require(type(row) is dict and type(row.get("data")) is dict and type(row.get("version")) is int,
             "invalid session envelope")
    try:
        expected = event(row["kind"], row["id"], occurred=row["occurred"], actor=row["actor"], **row["data"])
    except (KeyError, TypeError):
        raise Invalid("invalid session envelope") from None
    _require(row == expected, "session envelope does not match its facts")
    return expected


class View:
    """One bounded repository prefix. Build only through replay, then discard or read it."""

    def __init__(self, repo):
        _require(_opaque(repo), "expected repository reference")
        self.repo = repo
        self.events = {}
        self._cuts = {}
        self.heads = {}
        self.gaps = {}
        self.observed = {}
        self.prepared = {}
        self.git = {}
        self._winners = {}
        self.bindings = {}
        self.permissions = {}
        self.descriptors = set()
        self.representations = {}
        self.requests = {}
        self.attempts = {}
        self.receipts = {}
        self.corrected = set()
        self.stale = set()

    def _data(self, key, kind):
        _require(key in self.events, "missing prerequisite", Gap)
        row = self.events[key]
        _require(row["kind"] == kind, "wrong prerequisite kind")
        return row["data"]

    def cut(self, key):
        _require(key in self._cuts, "missing sealed cut", Gap)
        return dict(self._cuts[key])

    def required(self, revision):
        """Return the exact pins at acceptance, never the streams' latest heads."""
        _require(revision in self.bindings, "no accepted binding", Gap)
        link = self._data(self.bindings[revision], "CutBindingAccepted")
        prepared = self._data(link["preparation"], "CutBindingPrepared")
        outcome = self._data(link["outcome"], "CutGitObserved")
        return deepcopy({**prepared, **outcome, "binding": self.bindings[revision]})

    def _position(self, data):
        stream, previous = data["stream"], data.get("previous")
        _require(previous == self.heads.get(stream), "stream head moved", Conflict)
        generation, boundary = 1, 0
        if previous:
            prior = self.cut(previous)
            _require(data.get("session", prior["session"]) == prior["session"], "stream changed session", Conflict)
            generation = prior["generation"]
            if generation == data["generation"]:
                boundary = prior["boundary"]
        if stream in self.gaps:
            generation = self._data(self.gaps[stream], "CutGap")["generation"]
        latest = generation + 1 if previous or stream in self.gaps else generation
        _require(generation <= data["generation"] <= latest, "missing stream generation", Gap)
        if "boundary" in data:
            _require(data["boundary"] > boundary, "boundary did not advance", Conflict)

    def _pins(self, pins):
        _require(pins, "no cuts")
        streams = set()
        roots = {p["cut"] for p in pins if "childOf" not in p}
        for pin in pins:
            stream = self.cut(pin["cut"])["stream"]
            _require(stream not in streams, "repeated stream")
            streams.add(stream)
            if "childOf" in pin:
                _require(pin["childOf"] in roots, "child lacks its parent cut", Gap)
            authors = pin["authors"]
            expected = 0 if pin["basis"] == "unknown" else 2 if pin["basis"] == "ambiguous" else 1
            _require(len(authors) == len(set(authors)) and min(len(authors), 2) == expected,
                     "inconsistent author evidence")

    def _binding(self, kind, key, data):
        if kind in ("CutBindingPrepared", "CutGitObserved"):
            table, other = (self.git, self.prepared) if kind == "CutGitObserved" else (self.prepared, self.git)
            if kind == "CutBindingPrepared":
                self._pins(data["pins"])
            _require(data["attempt"] not in table, "attempt already recorded", Conflict)
            if data["attempt"] in other:
                peer = self.events[other[data["attempt"]]]["data"]
                prepared, result = (data, peer) if table is self.prepared else (peer, data)
                revision = prepared["revision"]
                _require(revision == result["revision"], "Git outcome differs", Conflict)
                if result["outcome"] != "refused":
                    rank = (result["outcome"] != "accepted", data["attempt"])
                    if revision in self._winners:
                        previous = self._winners[revision]
                        pinned = self.events[self.prepared[previous[1]]]["data"]
                        _require(all(prepared[k] == pinned[k] for k in ("change", "pins")),
                                 "ambiguous commit pins", Conflict)
                        rank = min(rank, previous)
                    self._winners[revision] = rank
            table[data["attempt"]] = key
        else:
            prepared = self._data(data["preparation"], "CutBindingPrepared")
            outcome = self._data(data["outcome"], "CutGitObserved")
            revision = prepared["revision"]
            _require(outcome["attempt"] == prepared["attempt"] and outcome["revision"] == revision
                     and outcome["outcome"] in ("accepted", "satisfied"), "Git did not accept this preparation")
            _require(revision not in self.bindings, "revision already bound", Conflict)
            self.bindings[revision] = key

    def joins(self):
        """Propose the same association on recovery, in either arrival order. Git is authoritative."""
        yield from self._joins(sorted(self._winners.items()))

    def _joins(self, winners):
        for revision, (_, attempt) in winners:
            if revision in self.bindings:
                continue
            prep = self.prepared[attempt]
            result = self.events[self.git[attempt]]
            key = hashlib.sha256(_encode(["binding/v1", prep, result["id"]])).hexdigest()[:32]
            yield event("CutBindingAccepted", key, repo=self.repo, actor=result["actor"], occurred=result["occurred"],
                        preparation=prep, outcome=result["id"])

    def _permission(self, kind, key, data):
        target = data.get("target", data)
        scope = target["cut"], target["access"]
        cut = self.cut(scope[0])
        prior = self.permissions.get(scope)
        _require(data.get("previous") == prior, "permission moved", Conflict)
        generation = 0
        if prior:
            _require(self.events[prior]["kind"] != "CutWithdrawn", "access withdrawn", Conflict)
            earlier = self.events[prior]["data"]
            generation = earlier.get("target", earlier)["permission"]
        _require(target["permission"] == generation + 1, "permission generation missing", Gap)
        if kind == "CutPermission":
            accepted = self._data(data["binding"], "CutBindingAccepted")
            pins = self._data(accepted["preparation"], "CutBindingPrepared")["pins"]
            _require(any(p["cut"] == scope[0] for p in pins), "binding does not require this cut")
            _require(target["storeGeneration"] > 0, "missing store generation")
            _require(target["descriptor"] not in self.descriptors, "descriptor reused", Conflict)
            allowed = {"raw": ("protected", ("archive",)), "ordinary": ("rendered", ("archive",)),
                       "public": ("release", ("candidate", "read"))}
            encoding, purposes = allowed[scope[1]]
            _require(target["encoding"] == encoding and target["purpose"] in purposes, "wrong access class")
            if encoding == "rendered":
                _require(all(target[f] == cut[f] for f in ("length", "digest")), "wrong rendered prefix")
            identity = (scope[0], encoding, target["length"], target["digest"])
            rep = target["representation"]
            _require(self.representations.get(rep, identity) == identity, "representation changed", Conflict)
            self.representations[rep] = identity
            self.descriptors.add(target["descriptor"])
        self.permissions[scope] = key

    def _current(self, decision):
        grant = self._data(decision, "CutPermission")
        target = grant["target"]
        return grant["allow"] and self.permissions[(target["cut"], target["access"])] == decision

    def _effect(self, kind, key, data):
        if kind == "CutCorrected":
            self._data(data["receipt"], "CutReceipt")
            _require(data["receipt"] not in self.corrected, "already corrected", Conflict)
            self.corrected.add(data["receipt"])
            return
        if kind == "CutEffectRequested":
            decision = data["decision"]
            _require(self._current(decision), "no current permission", Conflict)
            _require(decision not in self.requests, "operation already requested", Conflict)
            _require(data["descriptor"] == self.events[decision]["data"]["target"]["descriptor"], "wrong descriptor")
            self.requests[decision] = key
            return
        request = data["request"]
        operation = self._data(request, "CutEffectRequested")
        decision = operation["decision"]
        last = self.attempts.get(request)
        if kind == "CutEffectAttempted":
            _require(data["descriptor"] == operation["descriptor"], "wrong descriptor")
            _require(self._current(decision) and data.get("previous") == last, "stale attempt", Conflict)
            _require(self._result(last) != "verified", "already verified", Conflict)
            self.attempts[request] = key
            return
        attempt = self._data(data["attempt"], "CutEffectAttempted")
        _require(attempt["request"] == request and attempt["result"] == "performed", "no matching completion")
        _require(data["target"] == self.events[decision]["data"]["target"], "receipt target differs", Conflict)
        _require(data["attempt"] not in self.receipts, "attempt already checked", Conflict)
        # Preserve a late readback as history. It cannot satisfy a retry, move or withdrawal.
        if not self._current(decision) or data["attempt"] != last:
            self.stale.add(key)
        self.receipts[data["attempt"]] = key

    def _result(self, attempt):
        if not attempt:
            return "requested"
        receipt = self.receipts.get(attempt)
        if not receipt:
            return self.events[attempt]["data"]["result"]
        if receipt in self.corrected:
            return "corrected"
        return self.events[receipt]["data"]["observed"]

    def status(self, cut, access, purpose="archive"):
        """Only the latest explicit grant can contribute to the current answer."""
        decision = self.permissions.get((cut, access))
        if not decision:
            return "unauthorized"
        if self.events[decision]["kind"] == "CutWithdrawn":
            return "withdrawn"
        if self.events[decision]["data"]["target"]["purpose"] != purpose:
            return "unauthorized"
        if not self._current(decision):
            return "held"
        request = self.requests.get(decision)
        return self._result(self.attempts.get(request)) if request else "authorized"

    def verification(self, target):
        """Return the exact live receipt ID for this descriptor, or None. Never infer by digest."""
        _field(DECLARATIONS["CutReceipt"]["facts"]["target"], target, [])
        if self.status(target["cut"], target["access"], target["purpose"]) != "verified":
            return None
        decision = self.permissions[target["cut"], target["access"]]
        if self.events[decision]["data"]["target"] == target:
            return self.receipts[self.attempts[self.requests[decision]]]
        return None

    def effects(self):
        """Describe outstanding work only. A completed attempt awaits verification, not another send."""
        for (cut, access), decision in self.permissions.items():
            request = self.requests.get(decision)
            if request:
                target = self.events[decision]["data"]["target"]
                state = self.status(cut, access, target["purpose"])
                if state != "verified":
                    yield dict(request=request, decision=decision, attempt=self.attempts.get(request), state=state,
                               target=deepcopy(target))

    def _add(self, row):
        item = validate(row)
        key, data = item["id"], item["data"]
        _require(data["repo"] == self.repo, "different repository")
        if key in self.events:
            _require(self.events[key] == item, "event identity reused", Conflict)
            return False
        _require(len(self.events) < LIMIT, "prefix limit reached", Gap)
        return self._apply(item)

    def _apply(self, item):
        """Apply one validated, fresh event after its reader's identity and size checks."""
        kind, key, data = item["kind"], item["id"], item["data"]
        _require(all(ref in self.events for ref in item["inputs"]), "missing prerequisite", Gap)
        if kind in ("CutObserved", "CutGap"):
            self._position(data)
            if kind == "CutGap":
                self.gaps[data["stream"]] = key
                self.observed.pop(data["stream"], None)
            else:
                self.observed[data["stream"]] = key
        elif kind == "CutSealed":
            observation = self._data(data["observation"], "CutObserved")
            self._position(observation)
            _require(self.observed.get(observation["stream"]) == data["observation"], "observation superseded", Gap)
            self._cuts[key] = {**observation, **data, "cut": key}
            self.heads[observation["stream"]] = key
            self.gaps.pop(observation["stream"], None)
        elif kind == "CutRevised":
            # Same private input. The new occurrence inherits neither a binding nor permission.
            self._cuts[key] = {**self.cut(data["revises"]), **data, "cut": key}
        elif kind in ("CutBindingPrepared", "CutGitObserved", "CutBindingAccepted"):
            self._binding(kind, key, data)
        elif kind in ("CutPermission", "CutWithdrawn"):
            self._permission(kind, key, data)
        elif kind in ("CutEffectRequested", "CutEffectAttempted", "CutReceipt", "CutCorrected"):
            self._effect(kind, key, data)
        else:
            raise Invalid("unsupported session kind")
        self.events[key] = item
        return True


def replay(repo, events):
    view = View(repo)
    for row in events:
        view._add(row)
    return view
