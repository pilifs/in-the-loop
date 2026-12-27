"""An offline comparison of a predeclared schedule with independently read local evidence."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
import re

from factory.base.refs import key

ACTIONS = {
    "pending": "Keep the inputs unchanged and retry the affected stream, then verify its bytes.",
    "unavailable": "Preserve the source and ask the owner to check the missing observation.",
    "irrecoverable": "Keep the earlier obligation open. Seek a protected copy of that exact version.",
    "missing": "Check the named follow-up and keep its source unchanged until readback succeeds.",
    "different": "Stop this stream and compare the receipt, destination and stored version.",
    "duplicate": "Reconcile the repeated occurrence against the pinned receipt before retrying.",
    "unexpected": "Keep the extra occurrence private and review its scope.",
    "blocked": "Resolve the earlier gap in this stream before counting its successor.",
}


def digest(body):
    return sha256(body).hexdigest()


@dataclass(frozen=True)
class Need:
    # Labels are fixed by the invented schedule, never derived from a provider path.
    label: str
    stream: str
    position: int
    destination: str
    generation: int
    digest: str
    required: bool = True


@dataclass(frozen=True)
class Read:
    stream: str
    position: int
    destination: str
    generation: int
    digest: str | None
    proof: str | None
    state: str = "complete"


def compare(scope, expected, observed, *, pin):
    """A receipt cannot supply its own expectation. One hole holds back only that stream."""
    if (pin != key([scope, [vars(n) for n in expected]]) or not expected
            or not isinstance(scope.get("case"), str) or not scope["case"]):
        raise ValueError("missing or changed effects schedule")
    def valid(row):
        return (isinstance(row.stream, str) and row.stream and isinstance(row.destination, str) and row.destination
                and type(row.position) is int and row.position > 0
                and type(row.generation) is int and row.generation > 0)

    found = defaultdict(list)
    for row in observed:
        if not valid(row):
            raise ValueError("invalid observation")
        found[row.stream, row.position].append(row)
    last, blocked, labels, states, proofs = {}, set(), set(), {}, []
    for n in expected:
        if (not valid(n) or type(n.required) is not bool or not isinstance(n.digest, str)
                or not re.fullmatch("[0-9a-f]{64}", n.digest) or not isinstance(n.label, str)
                or n.position != last.get(n.stream, 0) + 1 or n.label in labels
                or not re.fullmatch(r"[a-z0-9-]+", n.label)):
            raise ValueError("invalid effects schedule")
        last[n.stream] = n.position
        labels.add(n.label)
        rows = found.pop((n.stream, n.position), [])
        if not n.required:
            state = "unexpected" if rows else "excluded"
        elif len(rows) != 1:
            state = "duplicate" if rows else "missing"
        else:
            row, = rows
            if (row.destination, row.generation) != (n.destination, n.generation):
                state = "different"
            elif row.state in ("pending", "unavailable", "irrecoverable"):
                state = row.state
            elif (row.state != "complete" or row.digest != n.digest
                  or not isinstance(row.proof, str) or not re.fullmatch("[0-9a-f]{64}", row.proof)):
                state = "different"
            else:
                state = "blocked" if n.stream in blocked else "complete"
        if state in ACTIONS:
            blocked.add(n.stream)
        states[n.label] = state
        proofs.append([n.label, state, [vars(row) for row in rows]])
    extra = sum(map(len, found.values()))
    counts = Counter(states.values())
    if extra:
        counts["unexpected"] += extra
    gaps = sum(counts[k] for k in ACTIONS)
    # Destinations and deliberate exclusions are side-specific. Content and order must agree.
    cut = key([scope["case"], [[n.label, n.stream, n.position, n.generation, n.digest] for n in expected]])
    return dict(cut=cut, states=states, counts=dict(counts), gaps=gaps, verified=not gaps, authorized=False,
                next=[ACTIONS[k] for k in ACTIONS if counts[k]],
                evidence=key([pin, proofs, sorted(key(vars(o)) for rows in found.values() for o in rows)]))


def matrix(legacy, events):
    """A shared omission fails both columns. Explicit exclusions stay visible."""
    if legacy["cut"] != events["cut"] or legacy["states"].keys() != events["states"].keys():
        raise ValueError("different logical cuts")
    return dict(rows=[dict(effect=k, legacy=v, events=events["states"][k])
                      for k, v in legacy["states"].items()],
                columns={label:{k:v for k,v in answer.items() if k != "states"}
                         for label,answer in (("legacy", legacy), ("events", events))},
                verified=legacy["verified"] and events["verified"], authorized=False)
