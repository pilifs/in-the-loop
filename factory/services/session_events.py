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
assert DECLARATIONS.pop("schema") == "itl-events/v1"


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
    if actor == {"kind": "unknown"}:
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
    _require(isinstance(kind, str) and kind in DECLARATIONS and _opaque(operation), "invalid event identity")
    _actor(actor)
    _require(isinstance(occurred, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", occurred, re.ASCII),
             "expected UTC milliseconds")
    try:
        datetime.fromisoformat(occurred)
    except ValueError:
        raise Invalid("invalid event time") from None
    inputs = []
    declaration = DECLARATIONS[kind]
    _facts(declaration, facts, inputs)
    row = dict(id=operation, kind=kind, version=declaration["version"], item="session/" + facts["repo"],
               actor=actor, occurred=occurred, inputs=inputs, data=facts)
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
        self.heads = {}
        self.gaps = {}
        self.observed = {}
        self.prepared = {}
        self.git = {}
        self.bindings = {}

    def _data(self, key, kind):
        _require(key in self.events, "missing prerequisite", Gap)
        row = self.events[key]
        _require(row["kind"] == kind, "wrong prerequisite kind")
        return row["data"]

    def cut(self, key):
        sealed = self._data(key, "CutSealed")
        return dict(self._data(sealed["observation"], "CutObserved"), **sealed, cut=key)

    def required(self, revision):
        """Return the exact pins at acceptance, never the streams' latest heads."""
        _require(revision in self.bindings, "no accepted binding", Gap)
        link = self._data(self.bindings[revision], "CutBindingAccepted")
        return deepcopy(self._data(link["preparation"], "CutBindingPrepared"))

    def _position(self, data):
        stream, previous = data["stream"], data.get("previous")
        _require(previous == self.heads.get(stream), "stream head moved", Conflict)
        generation, boundary = 1, 0
        if previous:
            prior = self.cut(previous)
            generation = prior["generation"]
            if generation == data["generation"]:
                boundary = prior["boundary"]
        _require(data["generation"] == generation or previous and data["generation"] == generation + 1,
                 "missing stream generation", Gap)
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
                _require(data["revision"] == self.events[other[data["attempt"]]]["data"]["revision"],
                         "Git outcome differs", Conflict)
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
        for attempt, prep in self.prepared.items():
            if attempt not in self.git:
                continue
            result = self.events[self.git[attempt]]
            facts = result["data"]
            if facts["outcome"] != "refused" and facts["revision"] not in self.bindings:
                key = hashlib.sha256(_encode(["binding/v1", prep, result["id"]])).hexdigest()[:32]
                yield event("CutBindingAccepted", key, repo=self.repo, actor=result["actor"], occurred=result["occurred"],
                            preparation=prep, outcome=result["id"])

    def _add(self, row):
        item = validate(row)
        kind, key, data = item["kind"], item["id"], item["data"]
        _require(data["repo"] == self.repo, "different repository")
        if key in self.events:
            _require(self.events[key] == item, "event identity reused", Conflict)
            return False
        _require(len(self.events) < LIMIT, "prefix limit reached", Gap)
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
            self.heads[observation["stream"]] = key
            self.gaps.pop(observation["stream"], None)
        elif kind in ("CutBindingPrepared", "CutGitObserved", "CutBindingAccepted"):
            self._binding(kind, key, data)
        else:
            raise Invalid("unsupported session kind")
        self.events[key] = item
        return True


def replay(repo, events):
    view = View(repo)
    for row in events:
        view._add(row)
    return view
