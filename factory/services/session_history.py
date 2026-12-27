"""Offline session reads. The operator supplies both pins and a current authority check.

The census is an independent, approved projection of session-parity observations.
Only public release objects enter this reader. Nothing here discovers a checkout,
a journal, an archive, a policy or a default location for missing inputs.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
import re

from factory.landing import session_inventory as inventory
from factory.services import session_events, session_journal

GIT = re.compile("[0-9a-f]{40}")
ALIAS = re.compile("[a-zA-Z0-9_-]{1,128}")
BASE = "https://terminalvalue.net/raw-traces/"
LIMIT = 64 << 20
INVALID = (KeyError, TypeError, ValueError, AttributeError, OverflowError, RecursionError, IndexError)


class Incomplete(Exception):
    """Safe to report. Never include the failed input, local name or underlying error."""

    def __init__(self, state):
        super().__init__(state)
        self.state = state


def require(ok, state="unknown"):
    if not ok:
        raise Incomplete(state)


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def digest(data):
    return sha256(data).hexdigest()


def _document(raw, expected):
    require(raw is not None, "missing")
    require(type(raw) is bytes and len(raw) <= LIMIT and digest(raw) == expected, "stale")
    data = json.loads(raw)
    require(encode(data) == raw)
    return data


@dataclass(frozen=True)
class Pin:
    repo: str
    revision: str
    head: str
    seq: int
    prefix: str
    census: str
    edition: str

    def boundary(self):
        return dict(form=1, repo=self.repo, revision=self.revision,
                    head=self.head, seq=self.seq, prefix=self.prefix)

    def check(self, current):
        try:
            actual = current()
        except Exception:
            raise Incomplete("unavailable") from None
        require(actual is not None, "unavailable")
        require(actual == self, "stale")


def _replay(pin, raw):
    require(GIT.fullmatch(pin.revision) and inventory.label(pin.head) and inventory.natural(pin.seq))
    doc = _document(raw, pin.prefix)
    require(type(doc["seq"]) is int and doc["seq"] == pin.seq == len(doc["events"]) <= session_events.LIMIT)
    view = session_events.replay(pin.repo, doc["events"])
    require(session_journal.Prefix(pin.head, len(view.events), view).export() == raw)
    sealed = {stream: view.cut(key)["observation"] for stream, key in view.heads.items()}
    require(not view.gaps and view.observed == sealed and not any(view.joins()), "unavailable")
    return view


def _census(view, rows):
    """Reconcile every occurrence and binding, including those we must leave out."""
    require(isinstance(rows, list) and rows, "missing")
    links = defaultdict(set)
    children = set()
    for revision in view.bindings:
        for item in view.required(revision)["pins"]:
            links[item["cut"]].add(revision)
            if "childOf" in item:
                children.add(item["cut"])

    cuts = {key for key, event in view.events.items() if event["kind"] in ("CutSealed", "CutRevised")}
    indexed, selected, seen = {}, {}, set()
    for row in rows:
        inventory.capture(row)
        require(row.keys() == inventory.IDENTITY | {"origin", "cut", "state", "visibility", "current", "commits"})
        name, session, cut = row["occurrence"], row["session"], row["cut"]
        require(name not in indexed and type(row["current"]) is bool)
        require(isinstance(row["commits"], list) and all(GIT.fullmatch(r) for r in row["commits"]))
        require(len(row["commits"]) == len(set(row["commits"])))
        if cut is not None:
            require(row["origin"] == "itl" and cut in cuts and cut not in seen)
            seen.add(cut)
            fact = view.cut(cut)
            require(all(row[k] == fact[k] for k in ("session", "stream", "generation")))
            require((row["sha256"], row["bytes"]) == (fact["digest"], fact["length"]))
            require(set(row["commits"]) == links[cut])
            require(cut not in children or row["kind"] == "helper")
            if row["current"]:
                head = view.cut(view.heads[fact["stream"]])
                require(fact["observation"] == head["observation"], "stale")
        else:
            require(row["origin"] in (*inventory.LAYOUTS, "providers", "raw"))
            require(row["origin"] != "raw" or row["access"] == "restricted")
        require(row["state"] in ("verified", "excluded", "absent"), "unavailable")
        require(row["visibility"] in ("public", "held", "withdrawn", "private", "unrelated", "excluded", "absent"))
        if row["current"]:
            require(session not in selected)
            selected[session] = name
        indexed[name] = row
    require(cuts == seen and selected.keys() == {r["session"] for r in rows}, "missing")
    for head in view.heads.values():
        fact = view.cut(head)
        chosen = indexed[selected[fact["session"]]]
        if fact["cut"] not in children:
            require(chosen["cut"] and chosen["stream"] == fact["stream"], "stale")
    return indexed, selected


def _authorize(view, row, grant):
    """The independent decision can narrow access. ITL always has a veto on its own cuts."""
    state, cut = row["visibility"], row["cut"]
    if row["state"] != "verified":
        require(state == row["state"])
    if state != "public":
        require(grant is None)
        return state
    require(row["access"] == "ordinary" and row["kind"] not in ("helper", "tool-output"))
    require(grant is not None, "missing")
    require(grant.keys() == {"id", "receipt", "sha256", "bytes", "url", "metadata"})
    sid, sha = grant["id"], grant["sha256"]
    require(ALIAS.fullmatch(sid) and inventory.DIGEST.fullmatch(sha) and inventory.natural(grant["bytes"]))
    require(grant["url"] in (None, f"{BASE}{sid}/{sha}.jsonl.gz"))
    require(inventory.DIGEST.fullmatch(grant["metadata"]))
    if cut is None:
        # No ITL read grant for historical logs. Require an independent, exact
        # legacy verification even for a specifically eligible uncommitted log.
        require(row["origin"] in inventory.LAYOUTS or
                (row["origin"] == "providers" and row["kind"] == "uncommitted" and not row["commits"]))
        require(grant["receipt"] == "legacy-verified" and (sha, grant["bytes"]) == (row["sha256"], row["bytes"]))
    else:
        state = view.status(cut, "public", "read")
        require(state == "verified", state if state in ("held", "withdrawn") else "unavailable")
        decision = view.permissions[cut, "public"]
        target = view.events[decision]["data"]["target"]
        require((sha, grant["bytes"]) == (target["digest"], target["length"]))
        require(grant["receipt"] == view.verification(target), "stale")
    return "public"


def _approved(view, records, grants, pages):
    require(isinstance(grants, dict) and isinstance(pages, dict))
    require(grants.keys() <= records.keys() and pages.keys() == grants.keys(), "missing")
    aliases, sessions, blocked = {}, {}, set()
    for name, row in records.items():
        state = _authorize(view, row, grants.get(name))
        if state != "public":
            require(name not in grants)
            blocked.add((row["session"], row["sha256"]))
            continue
        grant, page = grants[name], pages[name]
        sid = grant["id"]
        require(aliases.setdefault(sid, row["session"]) == row["session"])
        require(sessions.setdefault(row["session"], sid) == sid)
        require(digest(encode(page)) == grant["metadata"], "stale")
        require(page.keys() == {"title", "note", "status", "policy", "gzipBytes", "brief"})
        require(all(isinstance(page[k], str) for k in ("title", "note", "status")))
        require(inventory.natural(page["policy"]) and inventory.natural(page["gzipBytes"]))
        require(page["brief"] is None or ALIAS.fullmatch(page["brief"]))
    for name, grant in grants.items():
        row = records[name]
        require(all((row["session"], sha) not in blocked for sha in (row["sha256"], grant["sha256"])), "held")


class History:
    """A quiescent, privately held snapshot. No provider, raw evidence or maker lookup."""

    def __init__(self, pin, current, prefix, census, edition, read):
        pin.check(current)
        try:
            view = _replay(pin, prefix)
            index = _document(census, pin.census)
            data = _document(edition, pin.edition)
            require(index.keys() == {"boundary", "occurrences", "grants"})
            require(data.keys() == {"boundary", "census", "pages", "pricing"})
            require(encode(index["boundary"]) == encode(data["boundary"]) == encode(pin.boundary()), "stale")
            require(data["census"] == pin.census, "stale")
            records, selected = _census(view, index["occurrences"])
            grants, pages = index["grants"], data["pages"]
            _approved(view, records, grants, pages)
            self._records, self._grants, self._pages = records, grants, pages
            self._pricing = data["pricing"]
            self._selected = {grants[n]["id"]: n for n in selected.values() if n in grants}
            self._coverage = dict(occurrences=len(records), sessions=len(selected), visible=len(self._selected),
                                  states=dict(Counter(records[n]["visibility"] for n in selected.values())))
        except INVALID:
            raise Incomplete("unknown") from None
        self.pin, self._current, self._read = pin, current, read
        self.check()

    def check(self):
        self.pin.check(self._current)

    def coverage(self):
        self.check()
        return json.loads(encode(self._coverage))

    def _load(self, name):
        grant = self._grants[name]
        self.check()
        try:
            raw = self._read(grant["sha256"])
        except (FileNotFoundError, KeyError):
            raise Incomplete("missing") from None
        except Exception:
            raise Incomplete("unavailable") from None
        require(raw is not None, "missing")
        require(type(raw) is bytes and len(raw) == grant["bytes"] <= LIMIT and digest(raw) == grant["sha256"], "stale")
        self.check()
        return raw

    def trace(self, revision):
        """Answer about immutable pins. A later head cannot supply an earlier URL."""
        self.check()
        require(GIT.fullmatch(revision))
        rows = []
        for name, record in self._records.items():
            if revision not in record["commits"]:
                continue
            if grant := self._grants.get(name):
                rows.append(dict(session=grant["id"], binding=record["sha256"],
                                 representation=grant["sha256"], publicUrl=grant["url"], state="available"))
            elif record["visibility"] in ("held", "withdrawn", "absent"):
                rows.append(dict(state=record["visibility"]))
        states = {r["state"] for r in rows}
        state = next(iter(states)) if len(states) == 1 else "partial" if rows else "unbound"
        self.check()
        return dict(schema="itl-trace-view/v1", revision=revision, change=None, madeBy=[],
                    asOf=self.pin.revision, state=state, bindings=rows)
