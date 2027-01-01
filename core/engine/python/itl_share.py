"""Share one consequence question. The sender keeps the original names and the key.

A fixed scope needs every edge in the selected ancestry, so each numbered
slot carries a commitment directly. Only explicitly opened slots convey
descriptive fields. Never send a private record or key to a recipient.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
import hmac
import json
import re
from secrets import token_bytes
from types import MappingProxyType

from itl import Claim, History, Impact, Node, _encode, _names


def _pin(value):
    return sha256(_encode(value)).hexdigest()


def _load(raw):
    data = json.loads(raw)
    if not isinstance(data, dict) or _encode(data) != raw:
        raise ValueError("expected a canonical document")
    return data


def _closure(h, protect, replacements):
    # Both sides of a transfer need their own complete reference history.
    # A claim's post-transfer support alone omits the old producer.
    sources = dict(replacements)
    required = set()
    todo = [k for name in protect for k in h.claims[name].needs]
    while todo:
        k = todo.pop()
        if k not in required:
            required.add(k)
            todo.extend(h.nodes[k].needs)
            if k in sources:
                todo.append(sources[k])
    return required


def _commit(slot, opening):
    return _pin(["itl-opening/v1", slot, opening])


def _validate(scope):
    def fields(row, names):
        if type(row) is not dict or row.keys() != set(names.split()):
            raise ValueError("invalid review fields")

    def digest(value):
        if type(value) is not str or not re.fullmatch("[a-f0-9]{64}", value):
            raise ValueError("invalid review commitment")

    fields(scope, "schema subject nodes claims changed withheld replace opaque omitted outside")
    fields(scope["outside"], "nodes claims changed withheld replacements")
    digest(scope["subject"])
    for count in (scope["opaque"], scope["omitted"], *scope["outside"].values()):
        if type(count) is not int or count < 0:
            raise ValueError("invalid review count")
    for name, prefix in (("nodes", "n"), ("claims", "c")):
        rows = scope[name]
        if type(rows) is not dict or any(prefix + str(i) not in rows for i in range(len(rows))):
            raise ValueError("expected consecutively numbered slots")
    if not scope["claims"]:
        raise ValueError("expected protected claims")
    nodes = scope["nodes"]
    def refs(row):
        if type(row) is not list or any(type(k) is not str or k not in nodes for k in row):
            raise ValueError("invalid observation references")
    for row in nodes.values():
        fields(row, "needs commitment")
        digest(row["commitment"])
        refs(row["needs"])
    for row in scope["claims"].values():
        fields(row, "evidence context")
        refs(row["evidence"])
        refs(row["context"])
    for edits in (scope["changed"], scope["withheld"]):
        refs(edits)
        if sorted(set(edits)) != edits:
            raise ValueError("invalid edit order")
    if type(scope["replace"]) is not dict:
        raise ValueError("invalid replacements")
    refs(list(scope["replace"]))
    refs(list(scope["replace"].values()))


class Review:
    """Private sender state. Bind a proposal and protected claims before sharing."""

    def __init__(self, impact, *, protect, _key=None):
        h = impact.history
        self._impact = h.check(impact.receipt())
        self.protect = tuple(dict.fromkeys(_names(protect)))
        if not self.protect:
            raise ValueError("select at least one claim")
        self._key = token_bytes(32) if _key is None else _key
        if len(self._key) != 32:
            raise ValueError("expected a private review key")
        # Use a fresh key per review. Restoring a private record reproduces
        # the salts only for that specific inventory, proposal and scope.
        subject = _pin(["itl-subject/v1", self.protect, sha256(impact.receipt()).hexdigest()])
        def derive(label):
            return hmac.digest(self._key, (subject + "/" + label).encode(), "sha256").hex()

        required = _closure(h, self.protect, impact.replacements)
        self.names = MappingProxyType({f"n{i}": k for i, k in enumerate(k for k in h.nodes if k in required)})
        by_name = {name: slot for slot, name in self.names.items()}
        self.slots = MappingProxyType(by_name)
        self._facts = {}
        nodes = {}
        for slot, key in self.names.items():
            n = h.nodes[key]
            # Send no identifier or verdict field. Free text and hashes
            # can themselves be identifying. Each reveal is explicit.
            opening = dict(salt=derive(slot), kind=n.kind, basis=n.basis, gap=n.gap, sha256=n.sha256)
            self._facts[slot] = opening
            nodes[slot] = dict(needs=[by_name[k] for k in n.needs], commitment=_commit(slot, opening))
        claims = {}
        for i, key in enumerate(self.protect):
            row = h.claims[key]
            claims[f"c{i}"] = dict(evidence=[by_name[k] for k in row.evidence],
                                    context=[by_name[k] for k in row.context])
        def selected(keys):
            return sorted(by_name[k] for k in keys if k in required)
        pairs = {by_name[a]: by_name[b] for a, b in impact.replacements if a in required}
        changed = selected(impact.changed)
        withheld = selected(impact.withheld)
        outside = dict(nodes=len(h.nodes) - len(required), claims=len(h.claims) - len(claims),
                       changed=len(impact.changed) - len(changed), withheld=len(impact.withheld) - len(withheld),
                       replacements=len(impact.replacements) - len(pairs))
        self._scope = dict(schema="itl-scope/v1", subject=derive("subject"), nodes=nodes, claims=claims,
                           changed=changed, withheld=withheld, replace=pairs, opaque=h.opaque,
                           omitted=h.omitted, outside=outside)
        self.pin = _pin(self._scope)
        # Prove the compact projection agrees before allowing any disclosure.
        with read(self.export(reveal=self.slots), expected=self.pin, binary=h._binary) as view:
            result = view.impact
            for field in ("affected", "incomplete", "first"):
                if set(selected(getattr(impact, field))) != getattr(result, field):
                    raise ValueError("selected paths differ from full replay")
            if any(result.status(f"c{i}") != impact.status(k) for i, k in enumerate(self.protect)):
                raise ValueError("selected outcomes differ from full replay")
            for field in ("transferred", "different"):
                links = {(by_name[a], by_name[b]) for a, b in getattr(impact, field) if a in required}
                if links != set(getattr(result, field)):
                    raise ValueError("selected transfers differ from full replay")

    def private(self):
        """Keep this recipe on the sender's machine. It contains the secret key."""
        return _encode(dict(schema="itl-private-review/v1", key=self._key.hex(),
                            receipt=json.loads(self._impact.receipt()), protect=self.protect))

    @classmethod
    def restore(cls, history, raw, *, expected):
        data = _load(raw)
        review = cls(history.check(_encode(data["receipt"])), protect=data["protect"],
                     _key=bytes.fromhex(data["key"]))
        if review.pin != expected or review.private() != raw:
            raise ValueError("different private review")
        return review

    def _open(self, reveal):
        names = set(_names(reveal))
        if not names <= self.slots.keys():
            raise ValueError("can only reveal observations within the review")
        return {self.slots[k]: self._facts[self.slots[k]] for k in names}

    def export(self, *, reveal=()):
        """Send the numbered question, plus exactly the authorized observations."""
        return _encode(dict(scope=self._scope, openings=self._open(reveal)))

    def evidence(self, reveal):
        """Optional second pin requiring exactly these slots to be open."""
        return _pin([self.pin, sorted(self._open(reveal))])

    def disclose(self, reveal):
        """Send additional openings for the same question without repeating its graph."""
        return _encode(dict(scope=self.pin, openings=self._open(reveal)))

    def check(self, reply, *, expected, revealed):
        """Check a recipient's narrower edit, then evaluate it on the entire parent.

        Changes outside the selected ancestry remain in place. This returns a
        forecast, with no inherited substitutions or permission to execute.
        """
        if sha256(reply).hexdigest() != expected:
            raise ValueError("different proposal")
        data = _load(reply)
        h = self._impact.history
        with read(self.export(reveal=revealed), expected=self.pin, binary=h._binary) as view:
            narrower = view.narrow(keep=data["keep"])
            if reply != narrower.receipt():
                raise ValueError("proposal differs from replay on the disclosed evidence")
            keep = {self.names[k] for k in narrower.keep}
            result = h.fork(set(self._impact.changed) - keep, withhold=self._impact.withheld).verify()
            for i, name in enumerate(self.protect):
                state = narrower.impact.status(f"c{i}")
                if state != "unknown" and state != result.status(name):
                    raise ValueError("proposal disagrees with full replay")
            return result


@dataclass(frozen=True)
class Proposal:
    keep: tuple[str, ...]
    impact: Impact
    evidence: str

    def receipt(self):
        return _encode(dict(schema="itl-return/v1", scope=self.impact.history.revision, keep=self.keep, evidence=self.evidence,
                            comparison=sha256(self.impact.receipt()).hexdigest()))

    @property
    def pin(self):
        return sha256(self.receipt()).hexdigest()


class View:
    """A recipient's numbered history. Only the supplied scope can be evaluated."""

    def __init__(self, scope, openings, binary):
        _validate(scope)
        self.pin = _pin(scope)
        self.evidence = _pin([self.pin, sorted(openings)])
        self.outside = MappingProxyType(scope["outside"])
        self.omitted = scope["omitted"]
        self._edit = tuple(scope["changed"])
        self._pairs = scope["replace"]
        nodes = []
        self.hidden = frozenset(scope["nodes"].keys() - openings.keys())
        self._withheld = tuple(self.hidden.union(scope["withheld"]))
        if not openings.keys() <= scope["nodes"].keys():
            raise ValueError("unexpected opening")
        for slot, row in scope["nodes"].items():
            if slot in self.hidden:
                nodes.append(Node(slot, row["needs"], kind="undisclosed", basis="withheld", gap="withheld"))
            else:
                opening = openings[slot]
                if (type(opening) is not dict or opening.keys() != {"salt", "kind", "basis", "gap", "sha256"}
                        or _commit(slot, opening) != row["commitment"]):
                    raise ValueError("observation differs from its commitment")
                nodes.append(Node(slot, row["needs"], opening["kind"], opening["basis"],
                                  opening["gap"], opening["sha256"]))
        claims = [Claim(slot, **row, verdict="undisclosed") for slot, row in scope["claims"].items()]
        self.history = History(nodes, claims, revision=self.pin, opaque=scope["opaque"], binary=binary)
        if _closure(self.history, self.history.claims, self._pairs.items()) != self.history.nodes.keys():
            raise ValueError("expected only the protected ancestry and replacement evidence")

    def __enter__(self):
        h = self.history.__enter__()
        try:
            result = h.fork(self._edit, withhold=self._withheld).verify()
            # A hidden replacement source must never give its target credit.
            # Its unverified transfer also leaves a visible gap at that target.
            # Follow missing facts through every proposed substitution as
            # well as the original edges, including nested source chains.
            children = defaultdict(list)
            for key, n in h.nodes.items():
                for parent in n.needs:
                    children[parent].append(key)
            for old, source in self._pairs.items():
                children[source].append(old)
            missing = set(result.incomplete)
            todo = list(missing)
            while todo:
                for child in children[todo.pop()]:
                    if child not in missing:
                        missing.add(child)
                        todo.append(child)
            blocked = self._pairs.keys() & missing
            if blocked:
                result = h.fork(self._edit, withhold=(*self._withheld, *blocked)).verify()
            valid = {a: b for a, b in self._pairs.items() if a not in result.incomplete and b not in result.incomplete}
            self.unverified = tuple(sorted(self._pairs.keys() - valid.keys()))
            self.impact = (h.fork(self._edit, withhold=result.withheld, replace=valid).verify()
                           if valid else result)
        except BaseException:
            h.close()
            raise
        return self

    def __exit__(self, *_):
        self.history.close()

    def narrow(self, *, keep):
        """Leave some proposed edits unchanged. Start a fresh forecast without transfers."""
        keep = tuple(sorted(set(_names(keep))))
        if not set(keep) <= set(self._edit):
            raise ValueError("can only remove edits from the selected proposal")
        return Proposal(keep, self.history.fork(set(self._edit) - set(keep), withhold=self._withheld).verify(),
                        self.evidence)

    def summary(self):
        return dict(selected=self.impact.summary(), outside=dict(self.outside), omitted=self.omitted,
                    opaque=self.history.opaque, hidden=len(self.hidden), unverified=len(self.unverified),
                    execution_authorized=False)


def read(raw, *, expected, disclosures=(), evidence=None, binary="itl"):
    """Check the pinned question and every opening. Enter to run both graph readers."""
    doc = _load(raw)
    if (set(doc) != {"scope", "openings"} or type(doc["scope"]) is not dict
            or _pin(doc["scope"]) != expected or doc["scope"].get("schema") != "itl-scope/v1"
            or type(doc["openings"]) is not dict):
        raise ValueError("different review question")
    openings = doc["openings"]
    for raw in disclosures:
        more = _load(raw)
        if (set(more) != {"scope", "openings"} or more["scope"] != expected
                or type(more["openings"]) is not dict):
            raise ValueError("different disclosure scope")
        for k, v in more["openings"].items():
            if _encode(openings.setdefault(k, v)) != _encode(v):
                raise ValueError("conflicting openings")
    view = View(doc["scope"], openings, binary)
    if evidence is not None and view.evidence != evidence:
        raise ValueError("different set of disclosed observations")
    return view
