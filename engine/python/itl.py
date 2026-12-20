"""Ask what changes under a proposed edit. No third-party Python packages.

Use a History as a context manager to keep the Rust index warm across forks.
A comparison carries no authority to execute a request.
"""
from __future__ import annotations

from collections import defaultdict, deque
from contextlib import nullcontext
from dataclasses import asdict, dataclass, field, replace
from graphlib import CycleError, TopologicalSorter
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from types import MappingProxyType


def _encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _name(value):
    if not isinstance(value, str) or not value:
        raise ValueError("expected a nonempty name")
    return value


def _names(items):
    if isinstance(items, str):
        raise ValueError("supply an iterable of names, for example [name]")
    names = []
    for item in items:  # _name, without a call and a generator for each of a history's names
        if not isinstance(item, str) or not item:
            raise ValueError("expected a nonempty name")
        names.append(item)
    return tuple(names)


def _static_order(graph):
    """The order `TopologicalSorter(graph).static_order()` gives, which results list their nodes in.

    The standard sorter keeps an object for each node and walks the whole graph once more to look for a cycle.
    This is its procedure on two dictionaries: nodes take their place where they are first named, as a key or as a
    need; those that wait for nothing go first, in that order; and each group releases its successors in the
    order they were declared, a repeated need counting each time. When some node is never released there is a
    cycle, and the standard sorter is asked, for the error it raises and the cycle it names.
    """
    waiting, after = {}, {}
    for node, needs in graph.items():
        waiting[node] = waiting.get(node, 0) + len(needs)
        for need in needs:
            if need not in waiting:
                waiting[need] = 0
            after.setdefault(need, []).append(node)
    ready = [node for node, count in waiting.items() if count == 0]
    order = []
    while ready:
        group, ready = ready, []
        order.extend(group)
        for node in group:
            for later in after.get(node, ()):
                waiting[later] -= 1
                if waiting[later] == 0:
                    ready.append(later)
    if len(order) != len(waiting):
        return tuple(TopologicalSorter(graph).static_order())
    return tuple(order)


def _row(item):
    """The fields of a node, claim, choice, arrival or continuation, as `asdict` gives them. Each of these checks
    that its fields hold names, numbers, Booleans, None or tuples of them, which `asdict` would copy through a
    recursive walk: that walk was most of an export, and every history makes one for its pin.
    """
    return {name: getattr(item, name) for name in item.__dataclass_fields__}


def _unique(rows, kind):
    items = {}
    for row in rows:
        if not isinstance(row, kind) or row.id in items:
            raise ValueError(f"expected unique {kind.__name__} entries")
        items[row.id] = row
    return MappingProxyType(items)


@dataclass(frozen=True)
class Node:
    id: str
    needs: tuple[str, ...] = ()
    kind: str = "decision"
    basis: str = "declared"
    gap: str | None = None
    # Only an artifact's entire value is its bytes. A receipt digest on
    # another node is for inspection and never licenses substitution.
    sha256: str | None = None

    def __post_init__(self):
        _name(self.id)
        _name(self.kind)
        _name(self.basis)
        object.__setattr__(self, "needs", _names(self.needs))
        if self.gap is not None:
            _name(self.gap)
        if self.sha256 is not None and not re.fullmatch("[0-9a-f]{64}", _name(self.sha256)):
            raise ValueError("invalid SHA-256")
        if self.kind == "artifact" and not self.sha256 and not self.gap:
            raise ValueError("an artifact needs a digest or a gap")


@dataclass(frozen=True)
class Claim:
    id: str
    evidence: tuple[str, ...]
    context: tuple[str, ...] = ()
    verdict: str = "observed"

    def __post_init__(self):
        _name(self.id)
        _name(self.verdict)
        for field in ("evidence", "context"):
            object.__setattr__(self, field, _names(getattr(self, field)))

    @property
    def needs(self):
        return self.evidence + self.context


@dataclass(frozen=True)
class Choice:
    """One ordered list at a decision boundary. A nonnegative integer
    indicates an eligible result with that rank. Equal ranks tie.
    """
    id: str
    candidates: tuple[tuple[str, int | str], ...]
    order: str = "earliest"
    basis: str = "declared"
    gap: str | None = None
    pass_bytes: bool = False

    def __post_init__(self):
        _name(self.id)
        _name(self.basis)
        if self.gap is not None:
            _name(self.gap)
        if self.order not in ("earliest", "listed") or type(self.pass_bytes) is not bool:
            raise ValueError("invalid selection rule")
        rows = tuple((_name(k), rank) for k, rank in self.candidates)
        if not rows or len(dict(rows)) != len(rows):
            raise ValueError("supply distinct candidate observations")
        for _, rank in rows:
            if not (type(rank) is int and 0 <= rank < 2**64 or
                    type(rank) is str and rank in ("pending", "rejected", "missing")):
                raise ValueError("expected a 64-bit unsigned rank, pending, rejected or missing")
        object.__setattr__(self, "candidates", rows)

    def _query(self):
        return dict(order=self.order, candidates=[dict(eligible=r) if type(r) is int else r
                                                   for _, r in self.candidates])

    def _replay(self):
        if any(r == "missing" for _, r in self.candidates):
            return "unknown"
        ranks = [(i if self.order == "listed" else r, i)
                 for i, (_, r) in enumerate(self.candidates) if type(r) is int]
        if not ranks:
            return "empty"
        best = min(ranks)[0]
        first = [i for rank, i in ranks if rank == best]
        return {"winner": first[0]} if len(first) == 1 else {"tie": first}

    def _winner(self, decision):
        if isinstance(decision, dict) and "winner" in decision:
            return self.candidates[decision["winner"]][0]

    def _node(self):
        result = self._replay()
        gap = self.gap
        if result == "unknown" or "tie" in result:
            gap = gap or ("missing candidate evidence" if result == "unknown" else "tied candidates")
        return Node(self.id, [k for k, _ in self.candidates], kind="choice", basis=self.basis, gap=gap)


@dataclass(frozen=True)
class Output:
    """One selected file. Map candidates to their observed artifacts."""
    id: str
    choice: str
    sources: tuple[tuple[str, str], ...]

    def __post_init__(self):
        _name(self.id)
        _name(self.choice)
        items = self.sources.items() if hasattr(self.sources, "items") else self.sources
        pairs = tuple(sorted((_name(k), _name(v)) for k, v in items))
        if len(dict(pairs)) != len(pairs):
            raise ValueError("expected at most one file per candidate")
        object.__setattr__(self, "sources", pairs)

    def _node(self, winner, inputs):
        key = dict(self.sources).get(winner)
        if key is None:
            return Node(self.id, [self.choice], kind="artifact", basis="selected", gap="missing selected output")
        source = inputs[key]
        return Node(self.id, [self.choice, key], kind="artifact", basis="selected",
                    sha256=source.sha256, gap=None if source.sha256 else "missing selected output")


@dataclass(frozen=True)
class Arrival:
    """A later receipt for an originally pending candidate, on the same rank clock."""
    choice: str
    candidate: str
    receipt: str
    at: int
    eligible: bool

    def __post_init__(self):
        for key in (self.choice, self.candidate, self.receipt):
            _name(key)
        if type(self.at) is not int or not 0 <= self.at < 2**64 or type(self.eligible) is not bool:
            raise ValueError("expected an unsigned arrival rank and Boolean eligibility")


@dataclass(frozen=True)
class Window:
    until: str | None
    through: int | None
    observed: tuple[Arrival, ...]
    remaining: tuple[str, ...]


@dataclass(frozen=True)
class Selection:
    previous: str | None
    proposed: str | None
    status: str
    tied: tuple[str, ...]


@dataclass(frozen=True)
class FileChange:
    previous: str | None
    proposed: str | None
    status: str


@dataclass(frozen=True)
class FileCheck:
    """One eligible candidate's file under a selection requirement."""
    choice: str
    candidate: str
    output: str
    source: str | None
    reference: str | None
    status: str


@dataclass(frozen=True)
class SelectionEvidence:
    """Evidence needed to explain a claim, including the selection itself."""
    status: str
    observations: tuple[Node, ...]
    decisions: MappingProxyType
    original: MappingProxyType
    proposed: MappingProxyType
    excluded: MappingProxyType
    outputs: MappingProxyType
    windows: MappingProxyType
    withheld: tuple[str, ...]
    _review: SelectionReview = field(repr=False)

    def checks(self):
        """Inspect required file comparisons, including holes in sparse rows.

        A single file comparison does not establish the entire decision.
        Do not materialize the candidate × file matrix for a sparse history.
        """
        review = self._review
        impact = review.impact
        for name in review.require_match:
            output = review._inventory.outputs[name]
            key = output.choice
            if key not in self.decisions:
                continue
            sources = dict(output.sources)
            reference = sources.get(self.decisions[key].previous)
            for candidate, rank in self.proposed[key].candidates:
                if type(rank) is not int:
                    continue
                source = sources.get(candidate)
                if source is None:
                    status = "missing file"
                elif source in impact.incomplete:
                    status = "incomplete source"
                elif source in impact.affected:
                    status = "changed source"
                elif reference is None or reference in impact.incomplete or reference in impact.affected:
                    status = "unavailable reference"
                elif impact.history.nodes[source].sha256 == impact.history.nodes[reference].sha256:
                    status = "matched"
                else:
                    status = "different"
                yield FileCheck(key, candidate, name, source, reference, status)


@dataclass(frozen=True)
class SelectionReview:
    impact: Impact
    decisions: MappingProxyType
    order: str | None
    ranks: tuple
    withheld: tuple[str, ...]
    parent: str
    windows: MappingProxyType
    wait_all: bool
    chain: bool
    outputs: MappingProxyType
    require_match: tuple[str, ...]
    excluded: MappingProxyType
    _inventory: History = field(repr=False)
    _scenarios: MappingProxyType = field(repr=False)

    def explain(self, claim):
        """Explain a selection including both file origins and the choice inputs.

        Impact.support follows the effective value. To justify a transfer we
        also need the old digest, each decision's visible inputs and every
        proposed source. Walk the union once, including chained transfers.
        """
        h = self.impact.history
        todo = list(h.claims[claim].needs)
        seen = set()
        while todo:
            k = todo.pop()
            if k in seen:
                continue
            seen.add(k)
            todo.extend(h.nodes[k].needs)
            if k in self.outputs and self.outputs[k].proposed is not None:
                todo.append(self.outputs[k].proposed)

        ordered = sorted(seen, key=h._ids.__getitem__)

        def relevant(rows):
            return MappingProxyType({k: rows[k] for k in ordered if k in rows})

        return SelectionEvidence(self.impact.status(claim), tuple(h.nodes[k] for k in ordered),
                                 relevant(self.decisions), relevant(self._inventory.choices), relevant(self._scenarios),
                                 relevant(self.excluded), relevant(self.outputs), relevant(self.windows),
                                 tuple(k for k in self.withheld if k in seen), self)

    def _waits(self):
        return {key: w.until for key, w in self.windows.items() if w.until is not None}

    @property
    def question(self):
        if self.require_match:
            return sha256(_encode(["itl-selection/v4", self.parent, self.order, self.ranks, self.withheld,
                                   self.wait_all, self._waits(), self.chain, self.require_match])).hexdigest()
        if self.wait_all or self.windows or self.chain:
            schema = "itl-selection/v3" if self.chain else "itl-selection/v2"
            return sha256(_encode([schema, self.parent, self.order, self.ranks, self.withheld,
                                   self.wait_all, self._waits()])).hexdigest()
        return sha256(_encode(["itl-selection/v1", self.impact.history.pin, self.order,
                               self.ranks, self.withheld])).hexdigest()

    def receipt(self):
        data = dict(schema="itl-selection/v1", parent=self.parent, order=self.order, ranks=self.ranks,
                    withheld=self.withheld, decisions={k: asdict(v) for k, v in self.decisions.items()},
                    comparison=sha256(self.impact.receipt()).hexdigest())
        if self.wait_all or self.windows or self.chain or self.require_match:
            data.update(schema="itl-selection/v3" if self.chain else "itl-selection/v2",
                        wait_all=self.wait_all, wait_for=self._waits(), windows={k: asdict(v) for k, v in self.windows.items()})
        if self.require_match:
            data.update(schema="itl-selection/v4", chain=self.chain, require_match=self.require_match,
                        excluded={k: dict(rows) for k, rows in self.excluded.items()})
        return _encode(data)


def _local(binary, directory, at, *options):
    argv = [binary, "impact", "--export", *options]
    if directory is not None:
        argv.extend(["--offline", directory])
    if at is not None:
        argv.extend(["--at", _name(at)])
    return json.loads(subprocess.check_output(argv))


@dataclass(frozen=True)
class Continuation:
    """Mark an existing dependency as the previous turn in a conversation.

    also_used retains a separate use of the result when context changes.
    receipt names a distinct completion if a choice saw just the start.
    """
    id: str
    previous: str
    also_used: bool = False
    receipt: str | None = None

    def __post_init__(self):
        _name(self.id)
        _name(self.previous)
        if type(self.also_used) is not bool:
            raise ValueError("expected a boolean for also_used")
        if self.receipt is not None:
            _name(self.receipt)


class History:
    """A fixed inventory. The caller establishes the origin of its facts."""

    def __init__(self, nodes, claims, *, revision, choices=(), arrivals=(), outputs=(),
                 continuations=(), omitted=0, opaque=0, binary="itl"):
        self._choices = _unique(choices, Choice)
        self._named = _unique(outputs, Output)
        rows = {key: dict(c.candidates) for key, c in self.choices.items()}
        files = []
        if self._choices or self._named:
            nodes = list(nodes)
            self._base_count = len(nodes)
            inputs = _unique(nodes, Node)
            winners = {k: c._winner(c._replay()) for k, c in self.choices.items()}
            for choice in self._choices.values():
                nodes.append(choice._node())
                if choice.pass_bytes:
                    output = Output("bytes/" + choice.id, choice.id,
                                    {k: "bytes/" + k for k, rank in choice.candidates
                                     if (type(rank) is int or rank == "pending") and "bytes/" + k in inputs})
                    selected = output._node(winners[choice.id], inputs)
                    if not selected.sha256:
                        raise ValueError("expected selected candidate bytes")
                    files.append(output)
                    nodes.append(selected)
            for output in self._named.values():
                if output.choice not in rows:
                    raise ValueError("output names an unknown choice")
                if any(src not in inputs for _, src in output.sources):
                    raise ValueError("unknown candidate file")
                nodes.append(output._node(winners[output.choice], inputs))
                files.append(output)
            for output in files:
                for key, src in output.sources:
                    if key not in rows[output.choice] or inputs[src].kind != "artifact" or key not in inputs[src].needs:
                        raise ValueError("candidate output must depend on that candidate")
        self._outputs = _unique(files, Output)
        self._nodes = _unique(nodes, Node)
        self._claims = _unique(claims, Claim)
        late, receipts = {}, {}
        latest = {key: max((v for v in values.values() if type(v) is int), default=-1)
                  for key, values in rows.items()}
        for arrival in arrivals:
            if not isinstance(arrival, Arrival):
                raise ValueError("expected arrival records")
            c, k, r = arrival.choice, arrival.candidate, arrival.receipt
            if (c not in self.choices or rows[c].get(k) != "pending" or (c, k) in late
                    or r not in self.nodes or k not in self.nodes[r].needs or r in self.choices):
                raise ValueError("expected a distinct receipt for a pending candidate")
            if receipts.setdefault(k, r) != r:
                raise ValueError("contradictory receipt for a single candidate")
            if arrival.at <= latest[c]:
                raise ValueError("late completion precedes an original result")
            late[c, k] = arrival
        self._arrivals = MappingProxyType(late)
        if receipts:
            if len(set(receipts.values())) != len(receipts):
                raise ValueError("each pending candidate needs its own receipt")
            # Another choice can have seen the same candidate *after* its
            # receipt arrived. Hiding the receipt must also affect that use.
            ordered = dict(self.nodes)
            for key, receipt in receipts.items():
                if (artifact := ordered.get("bytes/" + key)) and (
                        artifact.kind != "artifact" or key not in artifact.needs or receipt not in artifact.needs):
                    raise ValueError("a late output must depend on its candidate and receipt")
            for key, c in self.choices.items():
                extra = tuple(receipts[k] for k, rank in c.candidates if k in receipts and rank != "pending")
                ordered[key] = replace(ordered[key], needs=ordered[key].needs + extra)
            self._nodes = MappingProxyType(ordered)
        self._revision = _name(revision)
        if type(omitted) is not int or omitted < 0:
            raise ValueError("invalid omitted count")
        self._omitted = omitted
        if type(opaque) is not int or opaque < 0:
            raise ValueError("invalid opaque count")
        self._opaque = opaque
        self._ids = {name: i for i, name in enumerate(self.nodes)}
        self._keys = tuple(self.nodes)
        for rows in (self.nodes, self.claims):
            for row in rows.values():
                self._indices(row.needs)
        self._order = _static_order({k: n.needs for k, n in self.nodes.items()})
        if receipts:
            self._check_arrivals(receipts)
        self._continuations = _unique(continuations, Continuation)
        completions = dict(receipts)
        for edge in self.continuations.values():
            turn, prior = edge.id, edge.previous
            self._indices([turn, prior])
            if any(k in self.choices or self.nodes[k].kind in ("artifact", "completion") for k in (turn, prior)):
                raise ValueError("expected two conversation turns")
            source = edge.receipt or prior
            if (self.nodes[turn].needs.count(source) != 1
                    or completions.setdefault(prior, source) != source):
                raise ValueError("conversation differs from the recorded dependency")
            if edge.receipt and (self.nodes[source].kind != "completion" or self.nodes[source].needs != (prior,)):
                raise ValueError("expected the previous turn's completion")
        self._binary = binary
        self._directory = None
        self._local = False
        self._trials = ()
        self._projection = None
        self._worker = None
        self._pin = sha256(self.export()).hexdigest()

    nodes = property(lambda self: self._nodes)
    choices = property(lambda self: self._choices)
    outputs = property(lambda self: self._outputs)
    arrivals = property(lambda self: self._arrivals)
    continuations = property(lambda self: self._continuations)
    claims = property(lambda self: self._claims)
    revision = property(lambda self: self._revision)
    pin = property(lambda self: self._pin)
    omitted = property(lambda self: self._omitted)
    opaque = property(lambda self: self._opaque)

    def _check_arrivals(self, receipts):
        files = defaultdict(list)
        for output in self.outputs.values():
            for candidate, src in output.sources:
                if candidate in receipts and receipts[candidate] not in self.nodes[src].needs:
                    raise ValueError("a late output must depend on its candidate and receipt")
                files[output.choice, candidate].append(src)
        # Walk each choice's evidence from earliest to latest. An ancestor
        # examined at an earlier boundary needs no second visit later.
        for key, choice in self.choices.items():
            pending = {receipts[k]: self.arrivals.get((key, k)) for k, rank in choice.candidates
                       if rank == "pending" and k in receipts}
            if not pending:
                continue
            seen = set()
            def check(roots, through):
                todo = list(roots)
                while todo:
                    node = todo.pop()
                    if node in seen:
                        continue
                    if node == key or node in pending and (pending[node] is None or pending[node].at > through):
                        raise ValueError("receipt depends on the choice or a later observation")
                    seen.add(node)
                    todo.extend(self.nodes[node].needs)
            check(self.nodes[key].needs, -1)
            # An output offered at this boundary cannot read a receipt
            # that has yet to arrive, even through an intermediate step.
            for k, rank in choice.candidates:
                if type(rank) is int:
                    check(files.get((key, k), ()), -1)
            for a in sorted((a for a in pending.values() if a), key=lambda a: a.at):
                check([a.receipt], a.at)
                if a.eligible:
                    check(files.get((key, a.candidate), ()), a.at)

    def _indices(self, names):
        try:
            return [self._ids[k] for k in names]
        except KeyError as exc:
            raise ValueError(f"unknown observation {exc.args[0]}") from None

    def export(self):
        """Canonical private inventory. Keep its pin independently."""
        data = dict(schema="itl-history/v1", revision=self.revision, omitted=self.omitted, opaque=self.opaque,
                    claims=[_row(c) for c in self.claims.values()])
        if self.choices:
            data.update(schema="itl-history/v2", choices=[_row(c) for c in self.choices.values()])
        if self.arrivals:
            data.update(schema="itl-history/v3", arrivals=[_row(a) for a in self.arrivals.values()])
        if self._named:
            data.update(schema="itl-history/v4", outputs=[asdict(o) for o in self._named.values()])
        if self.continuations:
            data.update(schema="itl-history/v5", continuations=[_row(c) for c in self.continuations.values()])
        keys = self._keys[:self._base_count] if self.choices else self._keys
        return _encode(dict(data, nodes=[_row(self.nodes[k]) for k in keys]))

    @classmethod
    def restore(cls, raw, *, expected, binary="itl"):
        if sha256(raw).hexdigest() != expected:
            raise ValueError("history differs from expected pin")
        data = json.loads(raw)
        history = cls((Node(**n) for n in data["nodes"]), (Claim(**c) for c in data["claims"]),
                      choices=(Choice(**c) for c in data.get("choices", [])),
                      arrivals=(Arrival(**a) for a in data.get("arrivals", [])),
                      outputs=(Output(**o) for o in data.get("outputs", [])),
                      continuations=(Continuation(**c) for c in data.get("continuations", [])),
                      revision=data["revision"], omitted=data["omitted"], opaque=data["opaque"], binary=binary)
        # The pin is the digest of the canonical form, and these bytes have that digest only if they are it.
        if history.pin != expected:
            raise ValueError("expected a canonical history")
        return history

    def _packet(self, result):
        # Heads and roots are a recipe for rebuilding a projection. The
        # question separately binds the resulting inventory and intervention.
        return dict(schema="itl-journal-review/v1", trials=self._trials, head=self.revision,
                    question=result.question, result=json.loads(result.receipt()))

    def pack(self, receipt):
        """Save a checked question with its local journal boundaries.
        The recipient supplies their own journal, binary and question pin.
        """
        if not self._local and self._projection is None:
            raise ValueError("pack a local history or trial, use export for a custom inventory")
        with self._using():
            return _encode(self._packet(self.check(receipt)))

    @classmethod
    def _unpack(cls, data, directory, expected, binary):
        if (directory is None or not isinstance(data, dict) or data.get("schema") != "itl-journal-review/v1"
                or not re.fullmatch("[0-9a-f]{64}", _name(expected)) or expected != data["question"]):
            raise ValueError("expected a journal review for this question and a private snapshot")
        # Validate all command operands before delegating any reads. No
        # path, program name, option or script comes from the packet.
        trials = data["trials"]
        if not isinstance(trials, list):
            raise ValueError("invalid trial list")
        heads = [row["parent"] for row in trials] + [data["head"]]
        if len(set(heads)) != len(heads) or not all(re.fullmatch("[0-9a-f]{64}", _name(v)) for v in heads):
            raise ValueError("expected distinct journal heads")
        for row in trials:
            ids = row["roots"]
            if (not isinstance(ids, list) or not ids or not all(re.fullmatch("[0-9a-f]{32}", _name(v)) for v in ids)
                    or ids != sorted(set(ids))):
                raise ValueError("invalid trial roots")
        h = cls.local(directory, at=heads[0], binary=binary)
        for row, head in zip(trials, heads[1:]):
            if h.pin != row["inventory"]:
                raise ValueError("intermediate inventory differs from replay")
            h = h.trial(row["roots"], at=head).branch
        with h:
            result = h.check(_encode(data["result"]), expected=expected)
        return h, result

    @classmethod
    def replay(cls, raw, *, directory, expected, binary="itl"):
        """Rebuild each trial, returning the history and checked result."""
        try:
            h, result = cls._unpack(json.loads(raw), directory, expected, binary)
        except (KeyError, TypeError, AttributeError, RecursionError, subprocess.CalledProcessError) as exc:
            raise ValueError("invalid review or missing journal evidence") from exc
        if _encode(h._packet(result)) != raw:
            raise ValueError("journal review differs from replay")
        return h, result

    @classmethod
    def local(cls, directory=None, *, at=None, binary="itl"):
        """Read a verified local journal. A session alone implies no edge."""
        data = _local(binary, directory, at)
        if data["schema"] not in ("itl-workflow/v1", "itl-workflow/v2", "itl-workflow/v3", "itl-workflow/v4",
                                  "itl-workflow/v5"):
            raise ValueError("unsupported workflow")
        if at is not None and data["workflow"]["revision"] != at:
            raise ValueError("wrong journal revision")
        result = cls._workflow(data["workflow"], binary)
        result._local = True
        if directory is not None:
            result._directory = Path(directory).absolute()
        return result

    @classmethod
    def _workflow(cls, w, binary, *, subjects=None):
        nodes, claims, choices, arrivals, continuations = [], [], [], [], []
        steps = {s["invocation"]: s for s in w["steps"]}
        # Keep missing outcomes separate when a choice legitimately saw
        # the start while the outcome was still pending.
        pending = {c["invocation"] for step in w["steps"] for c in step.get("pick", {}).get("candidates", [])
                   if c["outcome"] is None}
        late = w.get("arrivals", {})
        if late and subjects is None and set(late) != {k for k in pending if steps[k]["outcome"] is not None}:
            raise ValueError("incomplete late observations")
        receipts = {k: "receipt/" + k if k in pending and (k in late or s["gap"] or s["outcome"] is None) else k
                    for k, s in steps.items()}
        # A journal has a handful of distinct outcomes. Encode each once, under what it prints as.
        verdicts = {}
        for step in w["steps"]:
            key = step["invocation"]
            if "conversation" in step:
                role = step["conversation"]
                parent = role["previous"]
                source = receipts[parent]
                continuations.append(Continuation(key, **role, receipt=source if source != parent else None))
            if pick := step.get("pick"):
                rows = []
                for c in pick["candidates"]:
                    outcome = c["outcome"]
                    value = ("pending" if outcome is None else
                             c["finished"] if outcome == {"Exit": 0} else "rejected")
                    rows.append((c["invocation"], value))
                    target = c["invocation"]
                    if outcome is None and target in late:
                        a = Arrival(key, target, receipts[target], **late[target])
                        if a.eligible != (steps[target]["outcome"] == {"Exit": 0}):
                            raise ValueError("arrival differs from the recorded completion")
                        arrivals.append(a)
                gap = any(c["gap"] or c["outcome"] is not None and steps[c["invocation"]]["gap"]
                          for c in pick["candidates"])
                choice = Choice(key, rows, pick["order"], "journal/" + pick["before"],
                                "capture gap" if gap else None, step["output"] is not None)
                decision = choice._replay()
                if (choice.id != pick["id"] or [k for k, _ in rows] != step["context"]
                        or _encode(decision) != _encode(pick["decision"])):
                    raise ValueError("recorded choice differs from the visible candidates")
                winner = choice._winner(decision)
                if step["output"] != (steps[winner]["output"] if winner else None):
                    raise ValueError("choice output differs from the selected candidate")
                choices.append(choice)
                verdict = winner or _encode(decision).decode()
            else:
                needs = [receipts[k] for k in step["context"]] + ["bytes/" + k for k in step["inputs"]]
                gap = ("missing completion" if step["outcome"] is None else
                       "capture gap" if step["gap"] else None)
                if receipts[key] != key:
                    nodes.append(Node(key, needs, kind="invocation"))
                    nodes.append(Node(receipts[key], [key], kind="completion", gap=gap))
                else:
                    nodes.append(Node(key, needs, kind="invocation", gap=gap))
                if step["output"] is not None:
                    nodes.append(Node("bytes/" + key, list(dict.fromkeys([key, receipts[key]])), kind="artifact", basis="observed",
                                      sha256=bytes(step["output"]).hex()))
                outcome = step["outcome"]
                verdict = verdicts.get(text := repr(outcome))
                if verdict is None:
                    verdict = verdicts[text] = _encode(outcome).decode()
            if subjects is None or key in subjects:
                claims.append(Claim(key, [receipts[key]], verdict=verdict))
        return cls(nodes, claims, choices=choices, arrivals=arrivals, continuations=continuations,
                   revision=w["revision"], opaque=w["opaque"], binary=binary)

    def trial(self, alternative, directory=None, *, at=None):
        """Attach one or several later local observations at the same verified head."""
        if directory is None:
            directory = self._directory
        roots = (_name(alternative),) if isinstance(alternative, str) else tuple(sorted(_names(alternative)))
        if not roots or len(set(roots)) != len(roots):
            raise ValueError("select distinct later observations")
        options = [arg for key in roots for arg in ("--replace", key)]
        data = _local(self._binary, directory, at, "--since", self.revision, *options)
        if data["schema"] not in ("itl-trial/v1", "itl-trial/v2", "itl-trial/v3", "itl-trial/v4", "itl-trial/v5",
                                  "itl-trial/v6"):
            raise ValueError("unsupported trial")
        return self._trial(data["trial"], roots, at, directory)

    def _trial(self, t, roots, at, directory=None):
        parent = t["parent"]
        if self._projection is None:
            if self._workflow(parent, self._binary).pin != self.pin:
                raise ValueError("trial parent differs from this inventory")
        else:
            # Rust checked that the previous head precedes every new root.
            # It saw the whole prefix. Keep our narrower branch, including
            # frozen gaps. A new dependency on an excluded or since-completed
            # observation would silently broaden the earlier question.
            full = {s["invocation"]: s for s in parent["steps"]}
            parent = self._projection
            steps = {s["invocation"]: s for s in parent["steps"]}
            for step in t["evidence"]:
                for key in step["context"] + step["inputs"]:
                    if key in full and steps.get(key) != full[key]:
                        raise ValueError("new evidence needs an excluded or updated start, reopen the original trial")
            # A branch is what its projection and its own claims build, so there is no second
            # inventory to compare with this one: the journal head alone names the parent.
        if t["parent"]["revision"] != self.revision:
            raise ValueError("trial parent differs from this inventory")
        if (t["alternative"], *t.get("additional", ())) != roots or (at is not None and t["revision"] != at):
            raise ValueError("wrong experiment or evidence revision")
        # The verified journal head binds the complete suffix. Project just the
        # new dependency closure and keep *only* the original claim inventory.
        attached = dict(revision=t["revision"], opaque=self.opaque + t["extra_opaque"],
                        steps=parent["steps"] + t["evidence"],
                        arrivals={**parent.get("arrivals", {}), **t.get("arrivals", {})})
        branch = self._workflow(attached, self._binary, subjects=self.claims)
        branch._projection = attached
        branch._trials = (*self._trials, dict(parent=self.revision, inventory=self.pin, roots=roots))
        if directory is not None:
            branch._directory = Path(directory).absolute()
        evidence = tuple(step["invocation"] for step in t["evidence"])
        if not set(roots) <= set(evidence):
            raise ValueError("incomplete trial observations")
        return Trial(self, branch, roots[0], evidence, t["excluded_starts"], tuple(t["updated"]), roots[1:])

    def _using(self):
        """Borrow a running index or briefly reopen one for a checked return."""
        return nullcontext(self) if self._worker is not None else self

    def __enter__(self):
        if self._worker is not None:
            raise RuntimeError("history is already open")
        inventory = dict(needs=[self._indices(n.needs) for n in self.nodes.values()],
                         missing=[i for i, n in enumerate(self.nodes.values()) if n.gap],
                         artifacts=[[i, list(bytes.fromhex(n.sha256))] for i, n in enumerate(self.nodes.values())
                                    if n.kind == "artifact" and n.sha256])
        self._worker = subprocess.Popen([self._binary, "impact", "--stdio"], stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE)
        try:
            if self._send(inventory) != {"schema": "itl-impact/v1"}:
                raise ValueError("unexpected engine reply")
        except BaseException:
            self.close()
            raise
        return self

    def close(self):
        if self._worker is not None:
            worker, self._worker = self._worker, None
            with worker:
                worker.stdin.close()

    def __exit__(self, *_):
        self.close()

    def _send(self, packet):
        if self._worker is None:
            raise RuntimeError("open this history with 'with history:' before exploring")
        self._worker.stdin.write(_encode(packet) + b"\n")
        self._worker.stdin.flush()
        line = self._worker.stdout.readline()
        if not line:
            raise ValueError("engine closed the comparison")
        answer = json.loads(line)
        if "error" in answer:
            raise ValueError(answer["error"])
        return answer

    def fork(self, changed=(), *, withhold=(), replace=None):
        """Replace only named bytes-only outputs. Other uses of the producer stay open."""
        changed = tuple(sorted(set(_names(changed))))
        withheld = tuple(sorted(set(_names(withhold))))
        pairs = tuple(sorted((_name(a), _name(b)) for a, b in (replace or {}).items()))
        response = self._send(dict(changed=self._indices(changed), withheld=self._indices(withheld),
                                   replacements=[self._indices(p) for p in pairs]))
        return self._impact(response, changed, withheld, pairs)

    def reuse(self, changed, *, matches, withhold=()):
        """Requalify permitted file matches together under a new edit.

        A target may have several alternatives. Keep original inputs when
        possible and require a finite explanation for every used match.
        """
        pairs = set()
        for pair in matches:
            old, new = _names(pair)
            if (old == new or (old, new) in pairs
                    or any(k not in self.nodes or self.nodes[k].kind != "artifact" for k in (old, new))
                    or not self.nodes[old].sha256 or self.nodes[old].sha256 != self.nodes[new].sha256):
                raise ValueError("supply distinct pairs of different files with known equal bytes")
            pairs.add((old, new))
        ordered = tuple(sorted(pairs))
        changed = tuple(sorted(set(_names(changed))))
        withheld = tuple(sorted(set(_names(withhold))))
        raw = self._send(dict(reuse=dict(changed=self._indices(changed), withheld=self._indices(withheld),
                                         replacements=[self._indices(p) for p in ordered])))
        used = tuple(sorted((self._keys[i], self._keys[j]) for i, j in raw["transferred"]))
        if not set(used) <= pairs or len(dict(used)) != len(used):
            raise ValueError("unexpected transfer")
        impact = self._impact(raw, changed, withheld, used).verify()
        # Full replay proved every selected match is grounded. Maximality
        # needs one additional check: no available edge can extend support.
        # Otherwise the first extra observation in a derivation would have
        # a supported source and a still affected, complete target.
        blocked = impact.incomplete.union(changed)
        for a, b in ordered:
            if a not in blocked and a in impact.affected and b not in impact.incomplete and b not in impact.affected:
                raise ValueError("replay missed a supported alternative")
        return Reuse(impact, ordered)

    def _impact(self, response, changed, withheld, pairs):
        def names(field):
            return frozenset(self._keys[i] for i in response[field])
        def links(field):
            return tuple(sorted((self._keys[i], self._keys[j]) for i, j in response[field]))
        return Impact(self, changed, withheld, pairs, names("first"), names("affected"),
                      names("incomplete"), links("transferred"), links("different"))

    def _wait(self, scenarios, waits):
        # Independently reconstruct each complete group through the selected
        # boundary. A rejected arrival can also set that boundary.
        queries, expected, windows, extra = [], [], {}, {}
        for key, target in sorted(waits.items()):
            c = scenarios[key]
            pending = {k: i for i, (k, rank) in enumerate(c.candidates) if rank == "pending"}
            if target is not None and target not in pending:
                raise ValueError("wait for a pending candidate in this choice")
            rows = [self.arrivals.get((key, k)) for k, _ in c.candidates]
            until = pending.get(target)
            queries.append(dict(selection=c._query(), until=until,
                                arrivals=[dict(at=a.at, eligible=a.eligible) if a else None for a in rows]))
            needed = [rows[until]] if target is not None else [rows[i] for i in pending.values()]
            cut = max(a.at for a in needed) if all(needed) else None
            seen = [i for i, a in enumerate(rows) if a and (cut is None or a.at <= cut)]
            observed = tuple(rows[i] for i in seen)
            updates = {a.candidate: a.at if a.eligible else "rejected" for a in observed}
            remaining = tuple(k for k in pending if k not in updates)
            windows[key] = Window(target, cut, observed, remaining)
            extra[key] = tuple(a.receipt for a in observed)
            scenarios[key] = replace(c, candidates=[(k, updates.get(k, rank)) for k, rank in c.candidates])
            expected.append(dict(through=cut, observed=seen, remaining=[pending[k] for k in remaining],
                                 decision=scenarios[key]._replay() if cut is not None else "unknown"))
        if _encode(self._send(dict(wait=queries))) != _encode(expected):
            raise ValueError("arrival window differs from independent replay")
        return windows, extra

    def _decision_branch(self, extra):
        if not extra:
            return self
        # Keep the original output digest and all original claim identities.
        # Add the receipts and files only to decisions that read them.
        nodes = [replace(n, needs=n.needs + extra[n.id]) if n.id in extra else n for n in self.nodes.values()]
        return History(nodes, self.claims.values(), binary=self._binary, revision=self.pin,
                       continuations=self.continuations.values(), omitted=self.omitted, opaque=self.opaque)

    def _matching(self, required, scenarios, before, after, extra, withheld):
        groups = defaultdict(dict)
        for key in required:
            output = self.outputs.get(key)
            if not output:
                raise ValueError("require a named selected output")
            groups[output.choice][key] = dict(output.sources)
        missing = self.fork(withhold=withheld).verify().incomplete
        requests, expected, exclusions = [], [], {}
        for key, columns in groups.items():
            c = scenarios[key]
            original = before[key]
            ref = original.get("winner") if isinstance(original, dict) else None
            # Build only observed cells. A partial row cannot pass the
            # filter, but its observed sources remain explicit inputs.
            eligible = {k: [] for k, rank in c.candidates if type(rank) is int}
            for sources in columns.values():
                for k, src in sources.items():
                    if k in eligible:
                        eligible[k].append(src)
            needs = dict.fromkeys(src for row in eligible.values() for src in row)
            rows, pins = [], []
            for candidate, rank in c.candidates:
                sources = eligible.get(candidate, ())
                ids = [None if src in missing else self._ids[src] for src in sources]
                values = [None if src in missing else self.nodes[src].sha256 for src in sources]
                if type(rank) is int and len(sources) < len(columns):
                    ids.append(None)
                    values.append(None)
                rows.append(ids)
                pins.append(values)
            extra[key] = (*extra.get(key, ()), *needs)
            requests.append(dict(selection=c._query(), reference=ref, files=rows))
            # Independent check over the named artifacts. Every eligible
            # row is read, including the ones later excluded from ranking.
            decision, excluded = "unknown", []
            if ref is not None and all(all(row) for row in pins):
                for i, row in enumerate(pins):
                    differences = [j for j, pin in enumerate(row) if pin != pins[ref][j]]
                    if differences:
                        excluded.append((i, differences))
                rejected = {i for i, _ in excluded}
                decision = replace(c, candidates=[(k, "rejected" if i in rejected else rank)
                                                  for i, (k, rank) in enumerate(c.candidates)])._replay()
            expected.append(dict(decision=decision, excluded=excluded))
            if after[key] != "unknown":
                after[key] = decision
            names = list(columns)
            exclusions[key] = {c.candidates[i][0]: tuple(names[j] for j in cols) for i, cols in excluded}
        if _encode(self._send(dict(matching=requests))) != _encode(expected):
            raise ValueError("file filter differs from independent replay")
        return exclusions

    def reselect(self, order=None, *, ranks=None, withhold=(), wait_for=None, wait_all=False, chain=True,
                 require_match=()):
        """Recompute choices under list priority, rank order or explicit scenarios.

        A rank edit is an assumption about an already observed candidate.
        It cannot create evidence for a pending, rejected or missing result.
        wait_for maps choices to pending candidates. wait_all waits for
        every pending candidate in each choice. Use observed arrivals only.
        require_match names selected outputs. Rank only candidates that
        match the original winner on all those files for their choice.
        """
        if not self.choices:
            raise ValueError("no recorded choices")
        if type(chain) is not bool:
            raise ValueError("expected a Boolean transfer option")
        # One selected output cannot enable a second transfer by itself.
        chain = chain and len(self.outputs) > 1
        ranks = {} if ranks is None else dict(ranks.items())
        if not ranks.keys() <= self.choices.keys():
            raise ValueError("unknown choice")
        if type(wait_all) is not bool or wait_all and wait_for:
            raise ValueError("use wait_all or wait_for")
        if wait_all:
            waits = {key: None for key, c in self.choices.items() if any(r == "pending" for _, r in c.candidates)}
        else:
            waits = {} if wait_for is None else {_name(k): _name(v) for k, v in wait_for.items()}
        if not waits.keys() <= self.choices.keys() or waits.keys() & ranks.keys():
            raise ValueError("wait on existing choices without reordering their clocks")
        scenarios = {}
        for key, choice in self.choices.items():
            updates = ranks.get(key, {})
            if not hasattr(updates, "keys") or not updates.keys() <= {k for k, r in choice.candidates if type(r) is int}:
                raise ValueError("can only reorder eligible observations")
            if any(type(v) is not int for v in updates.values()):
                raise ValueError("expected proposed ranks")
            scenarios[key] = replace(choice, order=choice.order if order is None else order,
                                     candidates=[(k, updates.get(k, r)) for k, r in choice.candidates])

        def decide(choices):
            rows = self._send(dict(select=[c._query() for c in choices.values()]))
            if _encode(rows) != _encode([c._replay() for c in choices.values()]):
                raise ValueError("selection differs from independent replay")
            return dict(zip(choices, rows, strict=True))

        withhold = tuple(sorted(set(_names(withhold))))
        required = tuple(sorted(set(_names(require_match))))
        windows, extra = self._wait(scenarios, waits) if waits else ({}, {})
        before, after = decide(self.choices), decide(scenarios)
        for key, window in windows.items():
            if window.through is None:
                after[key] = "unknown"
        excluded = self._matching(required, scenarios, before, after, extra, withhold) if required else {}
        branch = self._decision_branch(extra)
        if branch is self:
            impact = self._selection_impact(branch, before, after, withhold, chain)
        else:
            with branch:
                impact = self._selection_impact(branch, before, after, withhold, chain)
        decisions = {}
        for key, choice in self.choices.items():
            prior, result = before[key], after[key]
            blocked = not impact.affected.isdisjoint(branch.nodes[key].needs) or key in impact.incomplete
            tied = tuple(choice.candidates[i][0] for i in result.get("tie", ())) if isinstance(result, dict) else ()
            status = "unknown" if blocked else "changed" if prior != result else "same"
            decisions[key] = Selection(choice._winner(prior), None if blocked else choice._winner(result),
                                       status, tied)
        edits = tuple(sorted((k, tuple(sorted(v.items()))) for k, v in ranks.items()))
        results = {}
        matched, different = dict(impact.transferred), dict(impact.different)
        for key, output in self.outputs.items():
            decision = decisions[output.choice]
            sources = dict(output.sources)
            old, new = sources.get(decision.previous), sources.get(decision.proposed)
            status = ("matched" if key in matched else "different" if key in different else
                      "same" if decision.status == "same" and key not in impact.affected
                      and key not in impact.incomplete else "unknown")
            results[key] = FileChange(old, new, status)
        visible = {k: MappingProxyType(rows) for k, rows in excluded.items() if decisions[k].status != "unknown"}
        return SelectionReview(impact, MappingProxyType(decisions), order, edits, withhold,
                               self.pin, MappingProxyType(windows), wait_all, chain, MappingProxyType(results),
                               required, MappingProxyType(visible), self, MappingProxyType(scenarios))

    def _selection_impact(self, branch, before, after, withheld, chain):
        changed = [key for key in before if before[key] != after[key] and after[key] != "unknown"]
        # The parent node already holds any pre-existing tie or gap.
        gaps = [k for k, result in after.items() if "tie" in result or result == "unknown"]
        forecast = branch.fork(changed, withhold=(*withheld, *gaps)).verify()
        offers = []
        winners = {key: self.choices[key]._winner(after[key]) for key in changed}
        for a, output in self.outputs.items():
            winner = winners.get(output.choice)
            if winner and (b := dict(output.sources).get(winner)):
                if self.nodes[a].sha256 and self.nodes[b].sha256:
                    offers.append((output.choice, a, b))
        if not offers:
            return forecast
        if not chain:
            transfers = {a: b for key, a, b in offers if key in forecast.first and b not in forecast.affected
                         and forecast.incomplete.isdisjoint((a, b))}
            return (branch.fork(changed, withhold=forecast.withheld, replace=transfers).verify()
                    if transfers else forecast)

        raw = branch._send(dict(choices=dict(changed=branch._indices(changed),
                                             withheld=branch._indices(forecast.withheld),
                                             outputs=[branch._indices(row) for row in offers])))
        # Full independent replay. Each equality requires both a valid
        # source and all inputs to the new selection. Cycles and their
        # dependents are unavailable, even if every digest matches.
        nodes = branch.nodes
        proposed = {k: n.needs for k, n in nodes.items()}
        # One shared prerequisite per choice. Tuple keys are disjoint
        # from observation names. A decision's identity remains changed.
        proposed.update({(k,): nodes[k].needs for k in changed})
        for key, old, new in offers:
            if nodes[old].sha256 == nodes[new].sha256:
                proposed[old] = (new, (key,))
        ready = _supported(proposed, forecast.incomplete.union(changed))
        pairs = tuple(sorted((a, b) for key, a, b in offers if a not in forecast.incomplete
                             and b in ready and (key,) in ready))
        return branch._impact(raw, forecast.changed, forecast.withheld, pairs).verify()

    def isolate(self, changed, *, preserve, costs=None, withhold=()):
        """Minimize the price of dropping declared conversation links.

        Unpriced links stay in place. By default every separable link
        costs one unit. This is a structural question about future edits.
        At equal cost prefer starts with no affected retained input from
        outside the plan. See blocked for the original split and reason.
        A fresh start itself reopens historical decisions.
        """
        edits = tuple(sorted(set(_names(changed))))
        keys = tuple(sorted(set(_names(preserve))))
        if not edits or not keys or not set(keys) <= self.claims.keys():
            raise ValueError("supply edits and known claims to protect")
        sources = {k: c.receipt or c.previous for k, c in self.continuations.items() if not c.also_used}
        prices = dict.fromkeys(sources, 1) if costs is None else dict(costs.items())
        for key, price in prices.items():
            if key not in sources or type(price) is not int or not 0 < price < 2**32:
                raise ValueError("price only separable conversation links in positive 32-bit units")
        offers = tuple(sorted(prices.items()))
        targets = {v for k in keys for v in self.claims[k].needs}
        original = self.fork(edits, withhold=withhold).verify()
        query = dict(changed=self._indices(edits), protect=self._indices(sorted(targets)),
                     costs=[[self._ids[sources[k]], self._ids[k], price] for k, price in offers])
        producers = {key: turn for turn in prices for key in ("bytes/" + turn, "receipt/" + turn)
                     if key in self.nodes and key not in prices and turn in self.nodes[key].needs}
        answer = self._send(dict(isolate=query, producers=[self._indices(pair) for pair in producers.items()]))
        plan = answer["minimum"]
        def name(i):
            if type(i) is not int or not 0 <= i < len(self._keys):
                raise ValueError("invalid isolation observation")
            return self._keys[i]
        cut = tuple(map(name, plan["starts"])) if plan is not None else tuple(sorted(prices))
        cost = plan["cost"] if plan is not None else None
        if plan is not None:
            flow = [(name(a), name(b), value) for a, b, value in plan["flow"]]
            _check_minimum(original, prices, targets, cut, cost, flow, edges=sources)
        # Recompute forward exposure, including every independent role and
        # every claim outside the protection request.
        def reach(starts):
            removed = {k: sources[k] for k in starts}
            reached = set(edits)
            for k in self._order:
                if any(p in reached and p != removed.get(k) for p in self.nodes[k].needs):
                    reached.add(k)
            return removed, reached
        removed, reached = reach(cut)
        if [k for k in self.nodes if k in reached] != list(map(name, answer["exposed"])):
            raise ValueError("isolation differs from replay")
        bypass = tuple(map(name, answer["bypass"]))
        if plan is None:
            if (not bypass or bypass[0] not in edits or bypass[-1] not in targets
                    or any(a not in self.nodes[b].needs or removed.get(b) == a for a, b in zip(bypass, bypass[1:]))):
                raise ValueError("expected an unavoidable path")
        elif bypass or not reached.isdisjoint(targets):
            raise ValueError("an edit still reaches the protection set")
        # Both splits must meet the original lower bound. Verify the
        # rejected split and its specific retained input independently.
        blocked = None
        if problem := answer.get("blocked"):
            if plan is None:
                raise ValueError("unexpected blocked minimum")
            starts = tuple(map(name, problem["starts"]))
            turn, key = name(problem["turn"]), name(problem["input"])
            _check_minimum(original, prices, targets, starts, cost, flow, edges=sources)
            if (not reach(starts)[1].isdisjoint(targets) or turn not in starts
                    or key == sources[turn] or key not in self.nodes[turn].needs
                    or key not in original.affected or producers.get(key, key) in starts):
                raise ValueError("retained input does not block this minimum")
            blocked = BlockedStart(starts, turn, key)
        exposed = frozenset(k for k, c in self.claims.items() if not reached.isdisjoint(c.needs))
        migration = self.fork(cut, withhold=original.withheld).verify() if plan is not None else None
        return Isolation(original, keys, offers, cut if plan is not None else (), cost,
                         migration, exposed, bypass, blocked=blocked)

    def request(self, raw, *, expected):
        """Check a separately pinned experiment before choosing a command."""
        if len(raw) > 1024 * 1024 or sha256(raw).hexdigest() != expected:
            raise ValueError("request exceeds 1 MiB or differs from its expected pin")
        data = json.loads(raw)
        if (not isinstance(data, dict) or data.get("schema") not in ("itl-fresh-request/v1", "itl-fresh-request/v2")
                or data.get("parent") != self.revision):
            raise ValueError("expected a fresh request at this local journal head")
        try:
            if data["schema"] == "itl-fresh-request/v2":
                prior = data.pop("predecessor")
                original = _encode(dict(data, schema="itl-fresh-request/v1", attempts=prior["attempts"]))
                request = self.request(original, expected=prior["request"]).successor(at=prior["at"])
                if request.receipt() != raw:
                    raise ValueError("successor differs from replay")
                return request
            plan = self.isolate(data["changed"], preserve=data["preserve"], costs=dict(data["costs"]))
            if data["inputs"]:
                handoffs = defaultdict(list)
                for turn, producer in data["inputs"]:
                    handoffs[turn].append(producer)
                plan = plan.with_inputs(handoffs)
            request = plan.prepare(dict(data["attempts"]))
        except (KeyError, TypeError) as exc:
            raise ValueError("invalid fresh request") from exc
        if request.receipt() != raw:
            raise ValueError("fresh request differs from replay")
        return request

    def conversation(self, tip):
        """Return the declared lineage to this turn, oldest first."""
        if _name(tip) not in self.continuations and not any(c.previous == tip for c in self.continuations.values()):
            raise ValueError("no conversation declared for this turn")
        turns = [tip]
        while edge := self.continuations.get(turns[-1]):
            turns.append(edge.previous)
        return tuple(reversed(turns))

    def partition(self, turns, *, group_by, edits=None, keep=(), withhold=()):
        """Split one shared context chain and measure future exposure.

        The caller identifies a chain of direct context edges. Name a
        consumer in keep if it also requires that predecessor in another
        role. All other inputs remain. Each scenario is one joint edit.
        """
        turns = _names(turns)
        if not turns or len(set(turns)) != len(turns):
            raise ValueError("expected distinct turns in one shared conversation")
        self._indices(turns)
        retain = set(_names(keep))
        if not retain <= set(turns[1:]):
            raise ValueError("keep only consumers on the context chain")
        receipts = {}
        if self.continuations:
            for previous, turn in zip(turns, turns[1:]):
                edge = self.continuations.get(turn)
                if edge is None or edge.previous != previous:
                    raise ValueError(f"expected the declared conversation into {turn}")
                if edge.also_used:
                    retain.add(turn)
                if edge.receipt:
                    receipts[previous] = edge.receipt
        keep = tuple(sorted(retain))
        if edits is None:
            edits = {k: [k] for k in turns}
        scenarios = {_name(k): tuple(sorted(set(_names(v)))) for k, v in edits.items()}
        if not scenarios:
            raise ValueError("supply at least one edit")
        scenarios = dict(sorted(scenarios.items()))
        groups, last, chain, boundaries, inputs = {}, {}, [], {}, {}
        previous = None
        for key in turns:
            node = self.nodes[key]
            if key in self.choices or node.kind == "artifact":
                raise ValueError("context turns must be decisions, never choices or artifacts")
            group = _name(group_by(node))
            chain.append((key, group))
            parent = last.get(group)
            old = receipts.get(previous, previous)
            new = receipts.get(parent, parent)
            if previous is not None and node.needs.count(old) != 1:
                raise ValueError(f"expected one direct context edge into {key}")
            if previous != parent:
                boundaries[key] = (previous, parent)
                needs = [k for k in node.needs if k != old or key in retain]
                if new and new not in needs:
                    needs.append(new)
                inputs[key] = tuple(needs)
            groups.setdefault(group, len(groups))
            last[group] = previous = key

        query = dict(turns=[(self._ids[k], groups[g]) for k, g in chain], keep=self._indices(keep),
                     claims=[self._indices(c.needs) for c in self.claims.values()],
                     edits=[self._indices(v) for v in scenarios.values()])
        packet = dict(partition=query)
        if receipts:
            packet["receipts"] = [self._indices(pair) for pair in receipts.items()]
        answer = self._send(packet)
        expected = [[self._ids[k], self._ids[a], self._ids[b] if b else None]
                    for k, (a, b) in boundaries.items()]
        if answer["boundaries"] != expected:
            raise ValueError("context changes differ from replay")
        before = _exposure(self, scenarios, {}, answer["before"])
        after = _exposure(self, scenarios, inputs, answer["after"])
        migration = self.fork(boundaries, withhold=withhold).verify()
        return Partition(migration, tuple(chain), keep, MappingProxyType(scenarios),
                         MappingProxyType(boundaries), MappingProxyType(inputs), before, after)

    def required(self, claims):
        """All upstream observations, including edits hidden by earlier ones."""
        return self._upstream(v for name in _names(claims) for v in self.claims[name].needs)

    def _upstream(self, roots):
        todo = list(roots)
        seen = set()
        while todo:
            v = todo.pop()
            if v not in seen:
                seen.add(v)
                todo.extend(self.nodes[v].needs)
        return frozenset(seen)

    def plan(self, changed, *, preserve, group_by, eligible=None, keep=(), max_reopened=None):
        """Retain the most proposed edits under the supplied grouping and protections.

        group_by(Node) must describe an available policy choice on every eligible
        occurrence. An optional hard cap charges each reopened claim once. A
        missing premise under preserve is reported separately in unresolved.
        """
        if max_reopened is not None and (type(max_reopened) is not int or not 0 <= max_reopened < 2**32):
            raise ValueError("max_reopened must be an unsigned 32-bit integer")
        protected = _names(preserve)
        keep = _names(keep)
        self._indices(keep)
        required = self.required(protected) | set(keep)
        proposed = set(_names(changed))
        universe = proposed if eligible is None else set(_names(eligible))
        if not proposed <= universe:
            raise ValueError("proposal contains ineligible changes")
        groups = defaultdict(set)
        for key in sorted(universe):
            groups[group_by(self.nodes[key])].add(key)
        rejected, allowed, conflicts = {}, set(), {}
        for label, members in groups.items():
            selected = members & proposed
            if not selected:
                continue
            excluded = (members - proposed) | (members & required)
            if excluded:
                rejected[label] = frozenset(excluded)
                if selected - required:
                    conflicts[label] = (min(selected - required), min(excluded))
            else:
                allowed.add(label)
        deferred, curve = frozenset(), ()
        if max_reopened is not None:
            labels = [label for label in groups if label in allowed]
            choices = [sorted(groups[k]) for k in labels]
            query = dict(groups=[self._indices(g) for g in choices], limit=max_reopened,
                         claims=[self._indices(c.needs) for c in self.claims.values()])
            result = self._send(dict(limit=query))
            selected = result["selected"]
            if (any(type(i) is not int or not 0 <= i < len(choices) for i in selected)
                    or selected != sorted(set(selected))):
                raise ValueError("invalid selected groups")
            curve = _curve(self, choices, max_reopened)
            if _encode(curve) != _encode(result["curve"]):
                raise ValueError("reopening limits differ from independent replay")
            chosen = {labels[i] for i in selected}
            deferred = frozenset(allowed - chosen)
            allowed = chosen
        candidate = self.fork(k for label in allowed for k in groups[label]).verify()
        if curve and curve[-1] != (candidate.summary()["reopened"], len(candidate.changed)):
            raise ValueError("selected proposal misses the optimum")
        # Bind the partition induced by the caller's rule, never executable
        # callbacks or arbitrary display names for equivalent groups.
        question = sha256(_encode(["itl-plan/v1", self.pin, sorted(proposed), sorted(set(protected)),
                                   sorted(set(keep)), [sorted(g) for g in groups.values()], max_reopened])).hexdigest()
        return Plan(candidate, frozenset(allowed), MappingProxyType(rejected), MappingProxyType(conflicts),
                    tuple(sorted(k for k in set(protected) if candidate.status(k) != "supported")),
                    deferred, curve, question)

    def _forecasts(self, forecasts, *, plain=False):
        rows = {}
        for name, forecast in forecasts.items():
            if not isinstance(forecast, Impact):
                raise ValueError("expected a forecast for each proposal")
            if plain and forecast.replacements:
                raise ValueError("compare forks before selecting replacements")
            rows[_name(name)] = self.check(forecast.receipt())
        if not rows:
            raise ValueError("supply at least one forecast")
        return dict(sorted(rows.items()))

    def allocate(self, forecasts, *, preserve, budget, costs=None, offers=None):
        """Which matching files would restore the most protected pairs?

        Supply independent prices with costs, or name specific ways to
        supply each file with offers. Only inputs already supported in a
        forecast can qualify a procedure for that forecast.
        """
        if type(budget) is not int or not 0 <= budget < 2**64:
            raise ValueError("expected a nonnegative 64-bit budget")
        keys = tuple(sorted(set(_names(preserve))))
        if not keys or not set(keys) <= self.claims.keys():
            raise ValueError("select known claims to protect")
        rows = self._forecasts(forecasts)
        if (costs is None) == (offers is None):
            raise ValueError("specify independent costs or named offers")
        named = offers is not None
        if named:
            if not all(isinstance(o, Supply) for o in offers.values()):
                raise ValueError("expected a Supply for each offer")
            offers = dict(sorted((_name(k), o) for k, o in offers.items()))
        else:
            offers = {k: Supply(k, v) for k, v in sorted(costs.items())}
        prices = {k: o.cost for k, o in offers.items()}
        _validate_prices(self, {o.output: o.cost for o in offers.values()}, (k for f in rows.values() for k in f.changed))
        edits = [dict(changed=self._indices(f.changed), withheld=self._indices(f.withheld),
                      replacements=[self._indices(pair) for pair in f.replacements]) for f in rows.values()]
        query = dict(forecasts=edits, budget=budget, costs=[(self._ids[o.output], o.cost) for o in offers.values()],
                     claims=[self._indices(self.claims[k].needs) if self.claims[k].evidence else [] for k in keys])
        packet = dict(allocate=query)
        if named:
            packet["requires"] = [self._indices(o.needs) for o in offers.values()]
        answer = self._send(packet)
        ids = answer["selected" if named else "outputs"]
        names = tuple(offers) if named else self._keys
        if (any(type(i) is not int or not 0 <= i < len(names) or names[i] not in prices for i in ids)
                or ids != sorted(set(ids))):
            raise ValueError("unexpected experiment selection")
        selected = tuple(sorted(names[i] for i in ids))
        choices = (menu for f in rows.values() for menu in _alternatives(f, keys, prices, offers, budget))
        curve = _alternative_curve(((menu, 1) for menu in choices), budget, prices)
        if _encode(curve) != _encode(answer["curve"]):
            raise ValueError("experiment curve differs from independent replay")
        potential = _preview(rows, keys, offers, selected)
        if curve[-1] != (sum(prices[k] for k in selected), sum(map(len, potential.values()))):
            raise ValueError("proposed experiments miss the budget optimum")
        return Allocation(self, MappingProxyType(rows), keys, MappingProxyType(prices), budget,
                          selected, curve, MappingProxyType(potential), MappingProxyType(offers), named)

    def compare(self, forecasts, *, preserve, costs, budget=None):
        """Price one common experiment per output across named proposals.

        A price offers the same independent supply of matching bytes to every
        proposal. Neither the policy names nor a hoped-for match are evidence.
        """
        rows = self._forecasts(forecasts, plain=True)
        keys = tuple(sorted(set(_names(preserve))))
        prices = dict(sorted(costs.items()))
        union = self.fork({k for f in rows.values() for k in f.changed},
                          withhold={k for f in rows.values() for k in f.withheld})
        _validate_prices(self, prices, union.changed)
        # With common targets and one fixed graph every path from an edit
        # in the union is a path in at least one original proposal. A gap
        # on such a target precludes a complete joint answer.
        joint = union.plan_matches(preserve=keys, costs={k: v for k, v in prices.items()
                                                       if k not in union.incomplete}, budget=budget)
        groups = [self._indices(self.claims[k].needs) if self.claims[k].evidence else [] for k in keys]
        outputs = self._indices(prices)
        counts = {}
        for name, forecast in rows.items():
            query = dict(changed=self._indices(forecast.changed), withheld=self._indices(forecast.withheld),
                         claims=groups, outputs=outputs)
            result = self._send(dict(singles=query))
            if _encode(result) != _encode(_single_gains(forecast, keys, tuple(prices))):
                raise ValueError("single experiment gains differ from replay")
            counts[name] = result
        experiments = [Opportunity(k, cost, MappingProxyType({n: values[i] for n, values in counts.items()}))
                       for i, (k, cost) in enumerate(prices.items())]
        experiments.sort(key=lambda e: (-e.total, e.cost, e.output))
        return Comparison(self, MappingProxyType(rows), keys, MappingProxyType(prices), budget,
                          tuple(experiments), joint)

    def check(self, receipt, *, expected=None):
        """Replay a canonical comparison against this independently selected inventory."""
        data = json.loads(receipt)
        if data["parent"] != self.pin:
            raise ValueError("comparison belongs to another history")
        if data.get("schema") in ("itl-allocation/v1", "itl-allocation/v2"):
            rows = {k: self.fork(changed, withhold=missing, replace=dict(pairs))
                    for k, changed, missing, pairs in data["forecasts"]}
            if data["schema"] == "itl-allocation/v2":
                supply = dict(offers={k: Supply(**v) for k, v in data["offers"].items()})
            else:
                supply = dict(costs=data["costs"])
            result = self.allocate(rows, preserve=data["preserve"], budget=data["budget"], **supply)
            if result.receipt() != receipt:
                raise ValueError("allocation differs from replay")
        elif data.get("schema") == "itl-reuse/v1":
            result = self.reuse(data["changed"], withhold=data["withheld"], matches=data["matches"])
            if result.receipt() != receipt:
                raise ValueError("reuse comparison differs from replay")
        elif data.get("schema") == "itl-study/v1":
            rows = {k: self.fork(changed, withhold=missing) for k, changed, missing in data["forecasts"]}
            result = self.compare(rows, preserve=data["preserve"], costs=data["costs"], budget=data["budget"])
            if result.receipt() != receipt:
                raise ValueError("study differs from replay")
        elif data.get("schema") in ("itl-isolation/v1", "itl-isolation/v2"):
            result = self.isolate(data["changed"], preserve=data["preserve"], costs=dict(data["costs"]),
                                  withhold=data["withheld"])
            if "inputs" in data:
                handoffs = defaultdict(list)
                for turn, producer in data["inputs"]:
                    handoffs[turn].append(producer)
                result = result.with_inputs(handoffs)
            if result.receipt() != receipt:
                raise ValueError("isolation differs from replay")
        elif data.get("schema") == "itl-partition/v1":
            groups = dict(data["turns"])
            result = self.partition(groups, group_by=lambda n: groups[n.id], edits=data["edits"],
                                    keep=data["keep"], withhold=data["withheld"])
            if result.receipt() != receipt:
                raise ValueError("context partition differs from replay")
        elif data.get("schema") in ("itl-selection/v1", "itl-selection/v2", "itl-selection/v3", "itl-selection/v4"):
            review = self.reselect(data["order"], ranks={k: dict(v) for k, v in data["ranks"]},
                                   wait_all=data.get("wait_all", False), wait_for=data.get("wait_for"),
                                   chain=data.get("chain", data["schema"] == "itl-selection/v3"),
                                   require_match=data.get("require_match", ()),
                                   withhold=data["withheld"])
            if review.receipt() != receipt:
                raise ValueError("selection differs from replay")
            result = review
        else:
            result = self.fork(data["changed"], withhold=data["withheld"], replace=dict(data["replacements"]))
            if result.receipt() != receipt:
                raise ValueError("comparison differs from replay")
            result.verify()
        if expected is not None and expected != result.question:
            raise ValueError("comparison answers a different question")
        return result


def _exposure(h, scenarios, inputs, words):
    """Independent forward replay with Python integers, bounded per vertex."""
    count = len(h.claims)
    if len(words) != ((len(scenarios) + 63) // 64) * count:
        raise ValueError("incomplete exposure comparison")
    edits = list(scenarios.values())
    masks = dict.fromkeys(h.claims, 0)
    for start in range(0, len(edits), 1024):
        marks = {}
        for bit, roots in enumerate(edits[start:start+1024]):
            for root in roots:
                marks[root] = marks.get(root, 0) | (1 << bit)
        for k in h._order:
            mask = marks.get(k, 0)
            for parent in inputs.get(k, h.nodes[k].needs):
                mask |= marks[parent]
            marks[k] = mask
        for i, claim in enumerate(h.claims.values()):
            mask = 0
            for root in claim.needs:
                mask |= marks[root]
            for offset in range(0, min(1024, len(edits) - start), 64):
                word = words[(start + offset) // 64 * count + i]
                if type(word) is not int or word != (mask >> offset) & ((1 << 64) - 1):
                    raise ValueError(f"exposure differs from replay for {claim.id}")
            masks[claim.id] |= mask << start
    return MappingProxyType(masks)


@dataclass(frozen=True)
class BlockedStart:
    """A minimum whose turn retains an affected input without a replacement."""
    starts: tuple[str, ...]
    turn: str
    input: str


@dataclass(frozen=True)
class Isolation:
    """Reach after the chosen starts, or all allowed starts if impossible."""
    original: Impact
    preserve: tuple[str, ...]
    costs: tuple[tuple[str, int], ...]
    starts: tuple[str, ...]
    cost: int | None
    migration: Impact | None
    exposed: frozenset[str]
    bypass: tuple[str, ...]
    inputs: tuple[tuple[str, str], ...] = ()
    blocked: BlockedStart | None = None

    @property
    def incomplete(self):
        return self.original.incomplete_claims

    def _inputs(self):
        data = dict(schema="itl-isolation/v1", parent=self.original.history.pin,
                    changed=self.original.changed, withheld=self.original.withheld,
                    preserve=self.preserve, costs=self.costs)
        if self.inputs:
            data.update(schema="itl-isolation/v2", inputs=self.inputs)
        return data

    @property
    def question(self):
        return sha256(_encode(self._inputs())).hexdigest()

    def receipt(self):
        adoption = sha256(self.migration.receipt()).hexdigest() if self.migration is not None else None
        data = dict(self._inputs(), starts=self.starts, cost=self.cost, migration=adoption,
                    exposed=sorted(self.exposed), incomplete=sorted(self.incomplete), bypass=self.bypass)
        if self.blocked is not None:
            data["blocked"] = asdict(self.blocked)
        return _encode(data)

    def handoffs(self, turn):
        """Stable file producers in the context that this turn would lose."""
        if _name(turn) not in self.starts:
            raise ValueError("expected a planned fresh start")
        h = self.original.history
        edge = h.continuations[turn]
        roots = [edge.receipt or edge.previous]
        required = h._upstream(roots)
        actual = h._send(dict(required=h._indices(roots)))
        if sorted(actual) != sorted(h._indices(required)):
            raise ValueError("handoff ancestry differs from replay")
        direct = set(h.nodes[turn].needs)
        files = (h.nodes[k] for k in required)
        return tuple(sorted(n.id[6:] for n in files
                            if n.kind == "artifact" and n.sha256 and n.id.startswith("bytes/")
                            and n.id[6:] in n.needs and n.id not in direct
                            and n.id not in self.original.affected and n.id not in self.original.incomplete
                            and n.id not in self.migration.affected))

    def with_inputs(self, inputs):
        """Require selected handoffs in addition to the retained dependencies."""
        pairs = []
        for turn, producers in inputs.items():
            ids = _names(producers)
            if not ids or len(set(ids)) != len(ids) or not set(ids).issubset(self.handoffs(turn)):
                raise ValueError("choose distinct, stable handoffs from the removed context")
            pairs.extend((turn, key) for key in ids)
        if not pairs:
            raise ValueError("select a handoff")
        return replace(self, inputs=tuple(sorted(pairs)))

    def prepare(self, attempts=None):
        """Assign stable attempt IDs without recording or launching anything."""
        from collections.abc import Mapping
        from secrets import token_hex

        h = self.original.history
        if not h._local or h.omitted or self.original.withheld or not re.fullmatch("[0-9a-f]{64}", h.revision):
            raise ValueError("prepare from a local journal without omissions")
        plan = h.check(self.receipt(), expected=self.question)
        if (not plan.starts or not plan.incomplete.isdisjoint(plan.starts + plan.preserve)
                or any(h.claims[k].verdict == '"LaunchFailed"' for k in plan.starts)):
            raise ValueError("expected at least one fresh start and complete evidence for starts and protected outcomes")
        if attempts is None:
            attempts = {k: token_hex(16) for k in plan.starts}
        if not isinstance(attempts, Mapping):
            raise ValueError("map each planned turn to its new invocation ID")
        pairs = dict(attempts)
        roots = _names(pairs.values())
        if (set(pairs) != set(plan.starts) or len(set(roots)) != len(roots) or not h.nodes.keys().isdisjoint(roots)
                or not all(re.fullmatch("[0-9a-f]{32}", k) for k in plan.original.changed + roots)):
            raise ValueError("edit invocation or pick IDs and supply one distinct new ID per planned turn")
        from collections import Counter
        added = Counter(turn for turn, _ in plan.inputs)
        for turn in plan.starts:
            if len(h.nodes[turn].needs) - 1 + added[turn] > 4092:
                raise ValueError(f"too many dependencies for one start at {turn}")
            for key in plan._retained(turn):
                source = key.removeprefix("bytes/").removeprefix("receipt/")
                if source not in pairs and (key in plan.original.affected or key in plan.migration.affected):
                    raise ValueError(f"retained input {key} at {turn} would depend on a change")
        request = FreshRequest(plan, MappingProxyType(pairs))
        if len(request.receipt()) > 1024 * 1024:
            raise ValueError("request exceeds 1 MiB")
        # The projection intentionally omits most record IDs. The journal
        # owns the whole namespace, including sessions, finishes and links.
        parent = request.status(at=h.revision)
        if any(row["state"] != "unrecorded" for row in parent["starts"]):
            raise ValueError("attempt ID already used in the parent journal")
        return request

    def _retained(self, turn):
        h = self.original.history
        edge = h.continuations[turn]
        return (k for k in h.nodes[turn].needs if k != (edge.receipt or edge.previous))

    def observe(self, attempts, *, at=None, directory=None):
        """Check actual declarations, then offer independent outputs under
        both the initial edit and adoption of every planned fresh start.
        """
        h = self.original.history
        plan = h.check(self.receipt(), expected=self.question)
        pairs = {_name(k): _name(v) for k, v in attempts.items()}
        roots = tuple(sorted(pairs.values()))
        if not plan.starts or set(pairs) != set(plan.starts) or len(set(roots)) != len(roots):
            raise ValueError("supply one distinct new invocation per planned fresh start")
        return FreshReview(plan, *plan._observations(pairs, at, directory))

    def _observations(self, pairs, at, directory):
        # An interim review selects just the available evidence but keeps
        # every planned start in the before and after interventions.
        h = self.original.history
        roots = tuple(sorted(pairs.values()))
        inputs = tuple((k, v) for k, v in self.inputs if k in pairs)
        args = [arg for k, v in sorted(pairs.items()) for arg in ("--fresh", k, v)]
        args.extend(arg for k, v in inputs for arg in ("--handoff", k, v))
        directory = h._directory if directory is None else directory
        data = _local(h._binary, directory, at, "--since", h.revision, *args)
        t = data["trial"]
        marked = any("request" in s for s in t["parent"]["steps"] + t["evidence"])
        if data["schema"] != ("itl-fresh/v3" if marked else "itl-fresh/v2" if inputs else "itl-fresh/v1"):
            raise ValueError("unsupported fresh start comparison")
        with h._trial(data["trial"], roots, at, directory) as trial:
            branch = trial.branch
            before = branch.fork(self.original.changed + self.starts, withhold=self.original.withheld).verify()
            starts = _fresh(data, pairs, before, inputs)
            files = {"bytes/" + k: "bytes/" + s.attempt for k, s in starts.items()
                     if s.support == "independent" and s.output in ("same", "different")
                     and "bytes/" + k not in before.changed and "bytes/" + k not in before.incomplete}
            after = branch.fork(before.changed, withhold=before.withheld, replace=files).verify()
            restored = tuple(k for k in h.claims if before.status(k) == "reopened" and after.status(k) == "supported")
            return trial, MappingProxyType(starts), before, after, restored

    def check(self, raw, *, attempts, at, directory=None):
        """Replay at an independently selected later journal head."""
        result = self.observe(attempts, at=_name(at), directory=directory)
        if result.receipt() != raw:
            raise ValueError("fresh start review differs from replay")
        return result


def _request_status(h, spec, request, at, directory, budget=None):
    source = ["--request-stdin"] if request is None else ["--request", request]
    args = [h._binary, "impact", *source, spec.pin, "--status", "--json"]
    if directory is None:
        directory = h._directory
    if directory is not None:
        args.extend(["--offline", directory])
    if at is not None:
        args.extend(["--at", _name(at)])
    if budget is not None:
        if type(budget) is not int or not 0 <= budget < 2**64:
            raise ValueError("expected a nonnegative 64-bit budget")
        args.extend(["--budget", str(budget)])
    raw = spec.receipt() if request is None else None
    data = json.loads(subprocess.check_output(args, input=raw))
    if (data["request"] != spec.pin or data["parent"] != h.revision
            or at is not None and data["revision"] != at):
        raise ValueError("wrong request or journal boundary")
    return data


@dataclass(frozen=True)
class FreshRequest:
    """A pinned experiment with one new invocation per turn. It grants no authority."""
    plan: Isolation
    attempts: MappingProxyType
    predecessor: FreshRequest | None = None
    checkpoint: str | None = None

    def receipt(self):
        p = self.plan
        data = dict(schema="itl-fresh-request/v1", parent=p.original.history.revision,
                    changed=p.original.changed, costs=p.costs, preserve=p.preserve, inputs=p.inputs,
                    attempts=sorted(self.attempts.items()))
        if self.predecessor:
            data.update(schema="itl-fresh-request/v2", predecessor=dict(
                at=self.checkpoint, request=self.predecessor.pin, attempts=sorted(self.predecessor.attempts.items())))
        return _encode(data)

    @property
    def pin(self):
        return sha256(self.receipt()).hexdigest()

    def successor(self, *, at, directory=None):
        """Replace confirmed failures and their blocked consumers at a checked head.

        No launch follows from this question. Keep the original request and
        check its progress separately. An unconfirmed effect cannot be retried.
        """
        if self.predecessor:
            raise ValueError("expected the original v1 experiment")
        status = self.status(at=_name(at), directory=directory)
        progress = self._progress(status, directory)
        if progress.outstanding or progress.unconfirmed:
            raise ValueError("reconcile outstanding or uncertain attempts first")
        failed = set()
        for row in status["starts"]:
            k = row["turn"]
            if k in progress.blocked:
                continue
            observed = progress.starts[k]
            outcome = json.loads(observed.outcome)
            if row["gap"]:
                raise ValueError("cannot replace or carry a capture gap")
            if outcome == {"Exit": 0} and observed.support == "independent":
                continue
            if outcome == "LaunchFailed" or (isinstance(outcome, dict) and outcome.get("Exit")
                                              and observed.output == "missing"):
                failed.add(k)
            else:
                raise ValueError("expected a confirmed failure or independent success")
        if not failed:
            raise ValueError("no confirmed failed prerequisite to replace")
        attempts = dict(self.attempts)
        pin = self.pin
        for k in failed.union(progress.blocked):
            attempts[k] = sha256(_encode(["itl-fresh-replacement/v1", pin, k])).hexdigest()[:32]
        result = FreshRequest(self.plan, MappingProxyType(attempts), self, at)
        if len(result.receipt()) > 1024 * 1024:
            raise ValueError("request exceeds 1 MiB")
        rows = result.status(at=at, directory=directory)["starts"]
        for row in rows:
            fresh = row["turn"] in failed or row["turn"] in progress.blocked
            if row["state"] != ("unrecorded" if fresh else "recorded"):
                raise ValueError("reused observation or replacement attempt conflicts")
        return result

    def _check_origins(self, starts):
        pin = self.pin
        prior = self.predecessor
        original = prior.pin if prior else None
        for k, start in starts.items():
            expected = original if prior and start.attempt == prior.attempts[k] else pin
            if start.request != expected:
                raise ValueError("an attempt was not recorded under the required request")

    def command(self, turn, argv, *, request, files=None, instructions=None, output=None):
        """Return argv for a separate launch. Key files by original producer
        ID, supplying the new attempt's file when the producer also starts fresh.
        """
        if turn not in self.attempts or isinstance(argv, (str, bytes)) or not (args := list(argv)):
            raise ValueError("supply a requested turn and a nonempty program argument list")
        if self.predecessor and self.attempts[turn] == self.predecessor.attempts[turn]:
            raise ValueError("a reused attempt has already run")
        h = self.plan.original.history
        files = {} if files is None else files
        uses = []
        inputs = []
        for key in self.plan._retained(turn):
            if key.startswith("bytes/"):
                inputs.append(key[6:])
            else:
                uses.append(key.removeprefix("receipt/"))
        inputs.extend(k for t, k in self.plan.inputs if t == turn)
        if set(files) != set(inputs):
            raise ValueError(f"supply files for these original producers {sorted(set(inputs))}")
        if (output is not None) != ("bytes/" + turn in h.nodes):
            raise ValueError("supply a new output path exactly when the original turn supplied a file")
        cmd = [h._binary, "run", "--request", request, self.pin, "--once", self.attempts[turn]]
        for k in uses:
            cmd.extend(["--uses", self.attempts.get(k, k)])
        for k in inputs:
            cmd.extend(["--input", self.attempts.get(k, k), files[k]])
        if instructions is not None:
            cmd.extend(["--instructions", instructions])
        if output is not None:
            cmd.extend(["--output", output])
        return [*cmd, "--", *args]

    def status(self, request=None, *, at=None, directory=None, budget=None):
        """Check a file or this in-memory request against a journal prefix."""
        h = self.plan.original.history
        data = _request_status(h, self, request, at, directory, budget)
        if (data.get("schema") != "itl-fresh-status/v1" or "interim" not in data
                or sorted((s["turn"], s["attempt"]) for s in data["starts"]) != sorted(self.attempts.items())):
            raise ValueError("wrong request status")
        return data

    def progress(self, request=None, *, at=None, directory=None):
        """Recheck the entire proposal with just the attempts recorded so far."""
        status = self.status(request, at=at, directory=directory)
        return self._progress(status, directory)

    def _progress(self, status, directory):
        h = self.plan.original.history
        plan = h.check(self.plan.receipt(), expected=self.plan.question)
        rows = status["starts"]
        end = status["revision"]
        if any(row["state"] == "conflict" for row in rows):
            raise ValueError("conflicting attempt, inspect request status")
        pairs = {row["turn"]: row["attempt"] for row in rows if row["state"] == "recorded"}
        outstanding = tuple(row["turn"] for row in rows if row["state"] == "unrecorded")
        unconfirmed = tuple(row["turn"] for row in rows if row["turn"] in pairs and row["outcome"] is None)
        if pairs:
            _, starts, before, after, restored = plan._observations(pairs, end, directory)
            self._check_origins(starts)
        else:
            starts, restored = MappingProxyType({}), ()
            before = after = h.fork(plan.original.changed + plan.starts).verify()
        # Propagate only established failures, preserving the difference
        # between consuming a completed result and needing its file.
        blocked = {}
        for k in plan.starts:
            if k in starts:
                continue
            causes = set()
            for key in plan._retained(k):
                producer = key.removeprefix("bytes/").removeprefix("receipt/")
                causes.update(blocked.get(producer, ()))
                s = starts.get(producer)
                if s and (s.outcome == '"LaunchFailed"' or (key.startswith("bytes/")
                          and s.declarations == "match" and s.output == "missing")):
                    causes.add(s.attempt)
            if causes:
                blocked[k] = tuple(sorted(causes))
        if (len(outstanding) + len(pairs) + len(blocked) != len(self.attempts)
                or any(tuple(r.get("blocked_by", ())) != blocked.get(r["turn"], ())
                       or (r["state"] == "blocked") != (r["turn"] in blocked) for r in rows)
                or any(_encode(r["outcome"]).decode() != starts[r["turn"]].outcome
                       for r in rows if r["turn"] in starts)
                or set(unconfirmed) != {k for k, s in starts.items() if s.outcome == "null"}):
            raise ValueError("attempt status differs from replay")
        incomplete = after.incomplete_claims
        expected = dict(total=len(h.claims), reopened=[k for k in h.claims if after.status(k) == "reopened"],
                        incomplete=[k for k in h.claims if k in incomplete], restored=restored)
        if _encode(status["interim"]) != _encode(expected):
            raise ValueError("interim consequences differ from replay")
        return FreshProgress(self.pin, end, outstanding, unconfirmed, starts, before, after, restored,
                             MappingProxyType(blocked))

    def check_progress(self, raw, request=None, *, at, directory=None):
        result = self.progress(request, at=_name(at), directory=directory)
        if result.receipt() != raw:
            raise ValueError("experiment progress differs from replay")
        return result

    def plan_next(self, budget, *, at=None, directory=None):
        """Maximize the number of additional protected outcomes under a
        remaining budget. Assume the selected inputs and matches succeed.
        """
        if budget is None:
            raise ValueError("supply a remaining budget")
        status = self.status(at=at, directory=directory, budget=budget)
        progress = self._progress(status, directory)
        return _next_experiments(self.plan, progress, budget, status["proposal"])

    def check_next(self, raw, *, budget, at, directory=None):
        result = self.plan_next(budget, at=_name(at), directory=directory)
        if result.receipt() != raw:
            raise ValueError("experiment proposal differs from replay")
        return result

    def observe(self, *, at=None, directory=None):
        """Require this request at every selected start, even for failed attempts."""
        status = self.status(at=at, directory=directory)
        if any(s["state"] != "recorded" for s in status["starts"]):
            raise ValueError("expected every planned start under this request")
        result = self.plan.observe(self.attempts, at=status["revision"], directory=directory)
        self._check_origins(result.starts)
        return result

    def check(self, raw, *, at, directory=None):
        result = self.observe(at=_name(at), directory=directory)
        if result.receipt() != raw:
            raise ValueError("fresh request review differs from replay")
        return result


@dataclass(frozen=True)
class FreshStart:
    turn: str
    attempt: str
    previous: str
    continued_from: str | None
    missing_uses: tuple[str, ...]
    added_uses: tuple[str, ...]
    missing_inputs: tuple[str, ...]
    added_inputs: tuple[str, ...]
    instructions: str
    output: str
    original_outcome: str
    outcome: str
    declarations: str
    support: str
    handoffs: tuple[str, ...] = ()
    request: str | None = None


@dataclass(frozen=True)
class FreshProgress:
    """Interim comparison. Outstanding and unconfirmed entries name original turns."""
    request: str
    revision: str
    outstanding: tuple[str, ...]
    unconfirmed: tuple[str, ...]
    starts: MappingProxyType
    before: Impact
    after: Impact
    restored: tuple[str, ...]
    blocked: MappingProxyType

    @property
    def successful(self):
        """Independent starts with a verified zero exit and any required output."""
        return tuple(k for k, s in self.starts.items() if s.support == "independent"
                     and s.outcome == '{"Exit":0}' and s.output != "missing")

    def receipt(self):
        data = dict(schema="itl-fresh-progress/v1", request=self.request, revision=self.revision,
                    outstanding=self.outstanding, unconfirmed=self.unconfirmed,
                    starts=[asdict(s) for s in self.starts.values()], restored=self.restored,
                    before=sha256(self.before.receipt()).hexdigest(),
                    after=sha256(self.after.receipt()).hexdigest())
        if self.blocked:
            data.update(schema="itl-fresh-progress/v2", blocked=dict(self.blocked))
        return _encode(data)


@dataclass(frozen=True)
class Requirements:
    """All new starts, the narrower set of required matches, and any barriers."""
    starts: tuple[str, ...]
    matches: tuple[str, ...]
    blocked: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class NextExperiments:
    """One conditional optimum, using original turn IDs throughout."""
    progress: FreshProgress
    budget: int
    cost: int
    minimum_for_gain: int | None
    curve: tuple[tuple[int, int], ...]
    selected: tuple[str, ...]
    ready: tuple[str, ...]
    potential: tuple[str, ...]
    needs: MappingProxyType
    plan: Isolation

    def _proposal(self):
        return dict(budget=self.budget, cost=self.cost, minimum_for_gain=self.minimum_for_gain,
                    curve=self.curve, selected=self.selected, ready=self.ready,
                    potential=self.potential, needs={k: asdict(v) for k, v in self.needs.items()})

    def receipt(self):
        return _encode(dict(schema="itl-next-experiments/v1", request=self.progress.request,
                            revision=self.progress.revision, progress=sha256(self.progress.receipt()).hexdigest(),
                            **self._proposal()))

    def choose(self, *goals):
        """Price a competing set of protected outcomes from this same head."""
        requested = tuple(sorted(_names(goals)))
        eligible = {k: row for k, row in self.needs.items() if row.starts and not row.blocked}
        if not requested or len(set(requested)) != len(requested) or not set(requested) <= eligible.keys():
            raise ValueError("choose distinct outcomes that still need work and have no blockers")
        selected = {t for k in requested for t in eligible[k].starts}
        matches = {t for k in requested for t in eligible[k].matches}
        prices = dict(self.plan.costs)
        cost = sum(prices[t] for t in selected)
        if cost > self.budget:
            raise ValueError(f"these outcomes require {cost} units, budget is {self.budget}")
        pending = set(self.progress.outstanding)
        ready = tuple(sorted(t for t in selected if all(
            key.removeprefix("bytes/").removeprefix("receipt/") not in pending for key in self.plan._retained(t))))
        covered = tuple(sorted(k for k, row in eligible.items() if matches.issuperset(row.matches)))
        extra = tuple(sorted(k for k, row in eligible.items()
                             if selected.issuperset(row.starts) and not matches.issuperset(row.matches)))
        return ExperimentChoice(self.progress.request, self.progress.revision, self.budget, cost,
                                requested, tuple(sorted(selected)), ready, tuple(sorted(matches)), covered, extra)

    def check_choice(self, raw):
        """Rebuild a peer's proposal against this independently checked offer."""
        data = json.loads(raw)
        if not isinstance(data, dict) or not isinstance(data.get("goals"), list):
            raise ValueError("expected a list of requested outcomes")
        choice = self.choose(*data["goals"])
        if choice.receipt() != raw:
            raise ValueError("returned choice differs from replay")
        return choice


@dataclass(frozen=True)
class ExperimentChoice:
    """Conditional on the listed matches. Extra gains require additional equalities."""
    request: str
    revision: str
    budget: int
    cost: int
    goals: tuple[str, ...]
    selected: tuple[str, ...]
    ready: tuple[str, ...]
    matches: tuple[str, ...]
    potential: tuple[str, ...]
    extra: tuple[str, ...]

    def receipt(self):
        # Preserve the full integer range when exchanging files with a browser.
        return _encode(dict(asdict(self), schema="itl-experiment-choice/v1",
                            cost=str(self.cost), budget=str(self.budget)))


def _next_experiments(plan, progress, budget, proposal):
    """Reconstruct the work from the returned comparison, independently
    of the planner's launch graph, claimed gains and prerequisite lists.
    """
    h = plan.original.history
    changed = set(progress.after.changed)
    pending = set(progress.outstanding).union(progress.blocked)
    starts = set(plan.starts)
    files = {"bytes/" + k: k for k in starts}
    # Collapse single paths and joins that lead back to the same source.
    # Thousands of protected checks in one chain then share the traversal.
    source, joins = {}, {}
    for key in h._order:
        if key not in progress.after.affected:
            continue
        if key in changed or key in files:
            source[key] = key
            continue
        causes = {source[p] for p in h.nodes[key].needs if p in source}
        if len(causes) == 1:
            source[key] = causes.pop()
        else:
            source[key] = key
            joins[key] = causes
    deps = {k: tuple((p, key.startswith("bytes/")) for key in plan._retained(k)
                     if (p := key.removeprefix("bytes/").removeprefix("receipt/")) in starts)
            for k in pending}

    def trace(claim):
        matches, required, blocked = set(), set(), set()

        def returned(turn, *, match=False, file=False):
            row = progress.starts[turn]
            if row.outcome == "null":
                blocked.add((turn, "unconfirmed attempt"))
            elif row.support != "independent":
                blocked.add((turn, row.support))
            elif (match or file) and row.output not in ("same", "different"):
                blocked.add((turn, "missing output"))
            elif match and row.output == "different":
                blocked.add((turn, "different output"))

        # Follow only unresolved paths. Each planned producer is a
        # direct edit, so every encountered file is independently needed.
        todo = [source[k] for k in h.claims[claim].needs if k in source]
        seen = set()
        while todo:
            key = todo.pop()
            if key in seen:
                continue
            seen.add(key)
            if key in changed:
                blocked.add((key, "direct dependency"))
            elif key in files:
                turn = files[key]
                if turn in pending:
                    matches.add(turn)
                else:
                    returned(turn, match=True)
            else:
                todo.extend(joins[key])
        # Paying for a producer does not require its file to match
        # when only a downstream comparison uses the new file.
        todo = list(matches)
        while todo:
            turn = todo.pop()
            if turn in required:
                continue
            required.add(turn)
            for prior, file in deps[turn]:
                if prior in pending:
                    todo.append(prior)
                else:
                    returned(prior, file=file)
        return Requirements(tuple(sorted(required)), tuple(sorted(matches)), tuple(sorted(blocked)))

    needs = {k: trace(k) for k in plan.preserve}
    prices = dict(plan.costs)
    eligible = {k: row.starts for k, row in needs.items() if row.starts and not row.blocked}
    minimum = min((sum(prices[k] for k in row) for row in eligible.values()), default=None)
    curve = _spending_curve(((row, 1) for row in eligible.values()), budget, prices)
    chosen = set(proposal["selected"])
    if not chosen <= pending:
        raise ValueError("a proposed experiment already has a recorded attempt")
    potential = tuple(k for k, row in eligible.items() if chosen.issuperset(row))
    actions = {t for k in potential for t in needs[k].starts}
    cost = sum(prices[k] for k in actions)
    if actions != chosen or curve[-1] != (cost, len(potential)):
        raise ValueError("proposed starts miss the budget optimum")
    selected = tuple(k for k in plan.starts if k in actions)
    ready = tuple(k for k in selected if all(p not in pending for p, _ in deps[k]))
    result = NextExperiments(progress, budget, cost, minimum, curve, selected, ready, potential, MappingProxyType(needs), plan)
    if _encode(result._proposal()) != _encode(proposal):
        raise ValueError("experiment budget differs from replay")
    return result


@dataclass(frozen=True)
class FreshReview:
    plan: Isolation
    trial: Trial
    starts: MappingProxyType
    before: Impact
    after: Impact
    restored: tuple[str, ...]

    def receipt(self):
        t = self.trial
        rows = [asdict(s) for s in self.starts.values()]
        for row in rows:
            if not self.plan.inputs:
                del row["handoffs"]
            if row["request"] is None:
                del row["request"]
        schema = "itl-fresh-review/v2" if self.plan.inputs else "itl-fresh-review/v1"
        if any("request" in row for row in rows):
            schema = "itl-fresh-review/v3"
        return _encode(dict(schema=schema, plan=sha256(self.plan.receipt()).hexdigest(),
                            parent=t.parent.pin, revision=t.branch.revision, inventory=t.branch.pin,
                            evidence=t.evidence, updated=t.updated, excluded_starts=t.excluded_starts,
                            starts=rows, restored=self.restored,
                            before=sha256(self.before.receipt()).hexdigest(),
                            after=sha256(self.after.receipt()).hexdigest()))


def _fresh(data, pairs, before, inputs):
    """Reconstruct declarations from the verified projection. Instruction
    fingerprints stay private to the journal reader. Only their comparison
    crosses this boundary.
    """
    from collections import Counter

    def uses(step):
        result = Counter(step["context"])
        edge = step.get("conversation")
        if edge and not edge["also_used"]:
            result.subtract([edge["previous"]])
        return +result

    def delta(required, actual):
        expected = Counter(pairs.get(k, k) for k in required)
        observed = Counter(actual)
        return sorted((expected - observed).elements()), sorted((observed - expected).elements())

    t = data["trial"]
    handoffs = defaultdict(list)
    for turn, producer in inputs:
        handoffs[turn].append(producer)
    attempts = {s["invocation"]: s for s in t["evidence"]}
    originals = [s for s in t["parent"]["steps"] if s["invocation"] in pairs]
    starts = {}
    blocked = set()
    for old, check in zip(originals, data["starts"], strict=True):
        k = old["invocation"]
        v = pairs[k]
        new = attempts[v]
        previous = old["conversation"]["previous"]
        if old["conversation"]["also_used"] or new.get("pick"):
            raise ValueError("expected a separable turn and a new invocation")
        required = uses(old)
        missing, added = delta(required.elements(), uses(new).elements())
        lost, extra = delta(old["inputs"] + handoffs[k], new["inputs"])
        continued = new.get("conversation", {}).get("previous")
        instructions = check["instructions"]
        if instructions not in ("same", "different", "missing", "added", "unobserved"):
            raise ValueError("invalid instruction comparison")
        a, b = old["output"], new["output"]
        output = ("unobserved" if a is b is None else "added" if a is None else "missing" if b is None
                  else "same" if a == b else "different")
        if any(s["gap"] or s["outcome"] in (None, "LaunchFailed") for s in (old, new)):
            declarations = "unknown"
        elif missing or added or lost or extra or continued or instructions not in ("same", "unobserved"):
            declarations = "different"
        else:
            declarations = "match"
        row = dict(turn=k, attempt=v, previous=previous, continued_from=continued,
                   missing_uses=missing, added_uses=added, missing_inputs=lost, added_inputs=extra,
                   instructions=instructions, output=output, original_outcome=old["outcome"],
                   outcome=new["outcome"], declarations=declarations)
        if handoffs[k]:
            row["handoffs"] = tuple(handoffs[k])
        if "request" in new:
            if not re.fullmatch("[0-9a-f]{64}", _name(new["request"])):
                raise ValueError("invalid request pin")
            row["request"] = new["request"]
        if _encode(row) != _encode(check):
            raise ValueError("fresh start declarations differ from replay")
        if declarations == "unknown" or not before.incomplete.isdisjoint((k, v, "receipt/" + k, "receipt/" + v)):
            support = "incomplete evidence"
        elif declarations != "match":
            support = "changed declarations"
        elif v in before.affected:
            support = "depends on a change"
        elif not blocked.isdisjoint(required) or not blocked.isdisjoint(old["inputs"]):
            support = "blocked prerequisite"
        else:
            support = "independent"
        if support != "independent":
            blocked.add(k)
        for name in ("original_outcome", "outcome"):
            row[name] = _encode(row[name]).decode()
        for name in ("missing_uses", "added_uses", "missing_inputs", "added_inputs"):
            row[name] = tuple(row[name])
        starts[k] = FreshStart(**row, support=support)
    if set(starts) != set(pairs):
        raise ValueError("missing fresh start observation")
    return starts


@dataclass(frozen=True)
class Partition:
    """Adoption on the recorded graph and reach on two proposed readings.

    Exposure is structural. A separated path never grants support. Keep
    original missing evidence visible even across an omitted context edge.
    """
    migration: Impact
    turns: tuple[tuple[str, str], ...]
    keep: tuple[str, ...]
    edits: MappingProxyType
    boundaries: MappingProxyType
    inputs: MappingProxyType
    _before: MappingProxyType
    _after: MappingProxyType

    def exposed(self, edit, *, original=False):
        """Claims reached by the named edit, including incomplete ones."""
        mask = 1 << tuple(self.edits).index(edit)
        values = self._before if original else self._after
        return frozenset(k for k, bits in values.items() if bits & mask)

    def edits_for(self, claim, *, original=False):
        bits = (self._before if original else self._after)[claim]
        return tuple(k for i, k in enumerate(self.edits) if bits & (1 << i))

    @property
    def incomplete(self):
        return self.migration.incomplete_claims

    def summary(self):
        return dict(groups=len({group for _, group in self.turns}), boundaries=len(self.boundaries),
                    scenarios=len(self.edits), migration=self.migration.summary(),
                    pairs_before=sum(v.bit_count() for v in self._before.values()),
                    pairs_after=sum(v.bit_count() for v in self._after.values()))

    def path(self, claim, edit, *, original=False):
        """One shortest exposure path, or an empty tuple if none remains."""
        h = self.migration.history
        roots = set(self.edits[edit])
        via = dict.fromkeys(h.claims[claim].needs)
        todo = deque(via)
        while todo:
            key = todo.popleft()
            if key in roots:
                path = []
                while key is not None:
                    path.append(key)
                    key = via[key]
                return tuple(path)
            parents = h.nodes[key].needs
            for parent in parents if original else self.inputs.get(key, parents):
                if parent not in via:
                    via[parent] = key
                    todo.append(parent)
        return ()

    def _inputs(self):
        return dict(schema="itl-partition/v1", parent=self.migration.history.pin, turns=self.turns,
                    edits=dict(self.edits), keep=self.keep, withheld=self.migration.withheld)

    @property
    def question(self):
        return sha256(_encode(self._inputs())).hexdigest()

    def receipt(self):
        # Keep the result proportional to the input for dense studies.
        def pin(masks):
            size = (len(self.edits) + 7) // 8
            digest = sha256()
            for k in self.migration.history.claims:
                digest.update(masks[k].to_bytes(size, "little"))
            return digest.hexdigest()
        return _encode(dict(self._inputs(), boundaries=dict(self.boundaries), summary=self.summary(),
                            before=pin(self._before), after=pin(self._after),
                            migration=sha256(self.migration.receipt()).hexdigest()))


def _supported(needs, blocked):
    graph = TopologicalSorter(needs)
    try:
        graph.prepare()
    except CycleError:
        # graphlib still exposes the largest acyclic prefix.
        pass
    ready = set()
    while graph.is_active():
        batch = graph.get_ready()
        ready.update(k for k in batch if k not in blocked and ready.issuperset(needs[k]))
        graph.done(*batch)
    return ready


def _curve(history, groups, limit):
    """Independent check from the original graph. No Rust reach sets or argmax.

    Collect the groups reaching each claim in fixed-width batches. For each
    distinct footprint, compare every feasible union modulo claims no future
    group can reach. The number already spent continues to include them.
    """
    rows = [[] for _ in groups]
    for start in range(0, len(groups), 256):
        marks = {k: 1 << i for i, group in enumerate(groups[start:start+256]) for k in group}
        for k in history._order:
            bits = marks.get(k, 0)
            for parent in history.nodes[k].needs:
                bits |= marks[parent]
            marks[k] = bits
        for i, claim in enumerate(history.claims.values()):
            mask = 0
            for k in claim.needs:
                mask |= marks[k]
            while mask:
                bit = mask & -mask
                row = rows[start + bit.bit_length() - 1]
                if len(row) <= limit:
                    row.append(i)
                mask -= bit

    return _spending_curve(((tuple(row), len(group)) for group, row in zip(groups, rows, strict=True)), limit)


def _spending_curve(items, limit, prices=None):
    """Independently check each improvement, counting shared costs once."""
    return _alternative_curve((((row,), value) for row, value in items), limit, prices)


def _alternative_curve(items, limit, prices):
    def charge(keys):
        return len(keys) if prices is None else sum(prices[k] for k in keys)
    blocks = defaultdict(int)
    for menu, value in items:
        feasible = tuple(row for row in menu if charge(row) <= limit)
        if feasible:
            blocks[feasible] += value
    if all(len(m) == 1 and len(m[0]) <= 1 for m in blocks):
        paid = [(charge(m[0]), -n) for m, n in blocks.items() if m[0]]
        if len({c for c, _ in paid}) <= 1 or len({n for _, n in paid}) <= 1:
            spent, value = 0, blocks.get(((),), 0)
            curve = [(spent, value)]
            for price, negative in sorted(paid):
                spent += price
                if spent > limit:
                    break
                value -= negative
                curve.append((spent, value))
            return tuple(curve)
    last = {key: menu for menu in sorted(blocks) for row in menu for key in row}
    states = {(0, frozenset()): 0}
    for menu, value in sorted(blocks.items()):
        new = {}
        choices = [frozenset(row) for row in menu]
        finished = frozenset(k for row in choices for k in row if last[k] == menu)
        for (spent, retained), score in states.items():
            without = spent, retained - finished
            new[without] = max(new.get(without, 0), score)
            for hits in choices:
                cost = spent + charge(hits - retained)
                if cost <= limit:
                    taking = cost, (retained | hits) - finished
                    new[taking] = max(new.get(taking, 0), score + value)
        best = {}
        states = {}
        for key in sorted(new, key=lambda state: state[0]):
            if new[key] > best.get(key[1], -1):
                states[key] = best[key[1]] = new[key]
    curve = []
    for (cost, _), benefit in sorted(states.items()):
        if not curve or curve[-1][1] < benefit:
            curve.append((cost, benefit))
    return tuple(curve)


@dataclass(frozen=True)
class Plan:
    candidate: Impact
    allowed: frozenset
    exceptions: MappingProxyType
    conflicts: MappingProxyType
    unresolved: tuple[str, ...]
    deferred: frozenset
    curve: tuple[tuple[int, int], ...]
    question: str

    def receipt(self):
        """Compare with a fresh plan using independently selected goals and rule inputs."""
        return _encode(dict(schema="itl-plan/v1", question=self.question, curve=self.curve,
                            unresolved=self.unresolved, comparison=sha256(self.candidate.receipt()).hexdigest()))


@dataclass(frozen=True)
class Experiment:
    observation: str
    claims: tuple[str, ...]
    also_blocked: tuple[str, ...]


@dataclass(frozen=True)
class Impact:
    history: History
    changed: tuple[str, ...]
    withheld: tuple[str, ...]
    replacements: tuple[tuple[str, str], ...]
    first: frozenset[str]
    affected: frozenset[str]
    incomplete: frozenset[str]
    transferred: tuple[tuple[str, str], ...]
    different: tuple[tuple[str, str], ...]

    @property
    def question(self):
        return sha256(_encode(["itl-comparison/v1", self.history.pin, self.changed,
                               self.withheld, self.replacements])).hexdigest()

    @property
    def incomplete_claims(self):
        return frozenset(c.id for c in self.history.claims.values()
                         if not c.evidence or not self.incomplete.isdisjoint(c.needs))

    def status(self, claim):
        needed = self.history.claims[claim].needs
        if not self.affected.isdisjoint(needed):
            return "reopened"
        return "supported" if self.history.claims[claim].evidence and self.incomplete.isdisjoint(needed) else "unknown"

    def reusable(self, claim):
        return tuple(k for k in self.history.claims[claim].evidence
                     if k not in self.affected and k not in self.incomplete)

    def summary(self):
        result = dict(supported=0, reopened=0, unknown=0, incomplete=0, context_only=0,
                      omitted=self.history.omitted, total=len(self.history.claims) + self.history.omitted)
        for key, claim in self.history.claims.items():
            state = self.status(key)
            result[state] += 1
            result["incomplete"] += not claim.evidence or not self.incomplete.isdisjoint(claim.needs)
            if state == "reopened" and claim.evidence and self.reusable(key) == claim.evidence:
                result["context_only"] += 1
        return result

    def support(self, claim):
        """Trace all required observations in parent order, once per ID.

        Follow transferred bytes to their new source. Retain both digest
        observations but do not consult the old producer through that edge.
        """
        cut = dict(self.transferred)
        todo = list(self.history.claims[claim].needs)
        seen = set()
        while todo:
            key = todo.pop()
            if key not in seen:
                seen.add(key)
                if key in cut:
                    todo.append(cut[key])
                else:
                    todo.extend(self.history.nodes[key].needs)
        return tuple(self.history.nodes[k] for k in self.history._order if k in seen)

    def explain(self, claim):
        """One shortest path per distinct first change and gap, per support role."""
        row = self.history.claims[claim]
        cut = dict(self.transferred)
        withheld = set(self.withheld)
        for role, roots in (("evidence", row.evidence), ("context", row.context)):
            via = dict.fromkeys(roots)
            todo = deque(via)
            while todo:
                key = todo.popleft()
                node = self.history.nodes[key]
                if key in self.first or key in withheld or node.gap:
                    path, current = [], key
                    while current is not None:
                        path.append(current)
                        current = via[current]
                    yield dict(role=role, path=tuple(path), changed=key in self.first,
                               withheld=key in withheld, gap=node.gap)
                if key not in cut:
                    for parent in node.needs:
                        if parent not in via and (parent in self.affected or parent in self.incomplete):
                            via[parent] = key
                            todo.append(parent)

    def plan_matches(self, *, preserve, costs, budget=None):
        """Cheapest set of independently matching outputs that could protect every claim.

        Prices are positive integer units. This asks what to observe, never
        predicts success and never grants support. Already verified transfers
        need no further work. Prices offer new independent observations.
        """
        if budget is not None and (type(budget) is not int or budget < 0):
            raise ValueError("budget must be a nonnegative integer")
        h = self.history
        keys = tuple(sorted(set(_names(preserve))))
        if not keys:
            raise ValueError("select at least one claim to protect")
        targets = {v for k in keys for v in h.claims[k].needs}
        prices = dict(costs.items())
        _validate_prices(h, prices, self.changed)
        for key in prices:
            if key in self.incomplete:
                raise ValueError(f"output {key} lacks reusable reference bytes")
        forecast = self.receipt()
        assumption = sha256(forecast).hexdigest(), tuple(sorted(prices.items()))
        query = dict(changed=h._indices(self.changed), withheld=h._indices(self.withheld),
                     costs=[[h._ids[k], price] for k, price in assumption[1]],
                     protect=h._indices(sorted(targets)))
        packet = dict(plan=query)
        if self.replacements:
            packet["replacements"] = [h._indices(p) for p in self.replacements]
        # A returned fresh comparison owns a closed trial. Reuse an open
        # index when possible, otherwise reopen just for this question.
        with h._using():
            h.check(forecast)
            raw = h._send(packet)["plan"]
        # An empty primary set is a gap in claim binding, independent of
        # whether every context path can be covered.
        if raw is None or any(not h.claims[k].evidence for k in keys):
            blocked, reason, path = _unprotected(self, keys, prices)
            if not blocked:
                raise ValueError("engine rejected a feasible plan")
            return MatchPlan(*assumption, keys, (), None, budget, (), blocked, reason, path, ())
        outputs = tuple(h._keys[i] for i in raw["outputs"])
        flow = tuple((h._keys[i], h._keys[j], amount) for i, j, amount in raw["flow"])
        cost = raw["cost"]
        _check_minimum(self, prices, targets, outputs, cost, flow)
        remaining = set(_unprotected(self, h.claims, set(outputs))[0])
        if not remaining.isdisjoint(keys):
            raise ValueError("plan leaves a protected claim unsupported")
        potential = tuple(k for k in h.claims if k not in remaining and self.status(k) == "reopened")
        return MatchPlan(*assumption, keys, outputs, cost, budget, potential, (), None, (), flow)

    def experiments(self, claims=None):
        """Rank first observations by reach. A new response may change the graph.

        also_blocked names the reached claims with at least one other known
        cause or no primary support. This is exposure, never a savings forecast.
        """
        selected = self.history.claims if claims is None else dict.fromkeys(_names(claims))
        reached, other = defaultdict(list), defaultdict(list)
        for name in selected:
            if self.status(name) == "supported":
                continue
            reasons = list(self.explain(name))
            causes = {r["path"][0] for r in reasons}
            for key in causes:
                reached[key].append(name)
                if len(causes) > 1 or not self.history.claims[name].evidence:
                    other[key].append(name)
        return tuple(Experiment(k, tuple(reached[k]), tuple(other[k]))
                     for k in sorted(reached, key=lambda k: (-len(reached[k]), k)))

    def receipt(self):
        return _encode(dict(schema="itl-comparison/v1", parent=self.history.pin, changed=self.changed,
                            withheld=self.withheld, replacements=self.replacements, first=sorted(self.first),
                            affected=sorted(self.affected), incomplete=sorted(self.incomplete),
                            transferred=self.transferred, different=self.different,
                            outcomes={k: self.status(k) for k in self.history.claims}))

    def verify(self):
        """Independent full topological replay of the supplied graph, including gaps."""
        nodes = self.history.nodes
        changes = set(self.changed)
        def replay(cut):
            affected, first = set(), set()
            missing = set(self.withheld)
            for key in self.history._order:
                row = nodes[key]
                if row.gap or not missing.isdisjoint(row.needs):
                    missing.add(key)
                if key not in cut and not affected.isdisjoint(row.needs):
                    affected.add(key)
                elif key in changes:
                    first.add(key)
                    affected.add(key)
            return affected, first, missing

        affected, first, missing = replay(set())
        if len(dict(self.replacements)) != len(self.replacements):
            raise ValueError("provide only one replacement per target")
        same, different = [], []
        for a, b in self.replacements:
            if (nodes[a].kind != "artifact" or nodes[b].kind != "artifact"
                    or a not in affected or a in changes or b in changes
                    or a in missing or b in missing):
                raise ValueError("unjustified transfer")
            (same if nodes[a].sha256 == nodes[b].sha256 else different).append((a, b))
        if any(b in affected for _, b in self.replacements):
            # A matching source may itself need a transfer. Replacing
            # prerequisites must leave an acyclic chain to actual evidence.
            needs = {k: n.needs for k, n in nodes.items()}
            needs.update({a: (b,) for a, b in same})
            ready = _supported(needs, missing.union(self.changed))
            if any(b not in ready for _, b in self.replacements):
                raise ValueError("replacement evidence is affected or circular")
        supplies = dict(same)
        if supplies:
            affected, first, missing = replay(supplies)
        for k, _ in self.replacements:
            if not affected.isdisjoint(nodes[k].needs):
                continue
            # Every original prerequisite here is supported. Reinstating
            # just those edges can lose that support only by creating a
            # cycle back to k in the already grounded witness.
            if k not in supplies:
                raise ValueError("no remaining path to replacement")
            todo, seen = list(nodes[k].needs), set()
            while todo:
                key = todo.pop()
                if key == k:
                    break
                if key not in seen:
                    seen.add(key)
                    todo.extend((supplies[key],) if key in supplies else nodes[key].needs)
            else:
                raise ValueError("no remaining path to replacement")
        if (affected != self.affected or first != self.first or missing != self.incomplete
                or tuple(same) != self.transferred or tuple(different) != self.different):
            raise ValueError("incremental comparison differs from full replay")
        return self


@dataclass(frozen=True)
class Reuse:
    """A checked fork with a declared set of permitted file substitutions."""
    impact: Impact
    matches: tuple[tuple[str, str], ...]

    def _inputs(self):
        r = self.impact
        return dict(schema="itl-reuse/v1", parent=r.history.pin, changed=r.changed,
                    withheld=r.withheld, matches=self.matches)

    @property
    def question(self):
        return sha256(_encode(self._inputs())).hexdigest()

    def receipt(self):
        return _encode(dict(self._inputs(), transferred=self.impact.transferred,
                            comparison=sha256(self.impact.receipt()).hexdigest()))

    def reasons(self):
        """Report each alternative against the final supported observations."""
        r = self.impact
        used, edited = set(r.transferred), set(r.changed)
        for a, b in self.matches:
            if (a, b) in used:
                state = "used"
            elif a in r.incomplete:
                state = "incomplete reference"
            elif a in edited:
                state = "direct edit"
            elif b in r.incomplete:
                state = "incomplete source"
            elif b in r.affected:
                state = "changed source"
            else:
                state = "unneeded"
            yield a, b, state


@dataclass(frozen=True)
class MatchPlan:
    forecast: str
    prices: tuple[tuple[str, int], ...]
    preserve: tuple[str, ...]
    outputs: tuple[str, ...]
    cost: int | None
    budget: int | None
    potential: tuple[str, ...]
    blocked: tuple[str, ...]
    reason: str | None
    path: tuple[str, ...]
    flow: tuple[tuple[str, str, int], ...]

    @property
    def within_budget(self):
        return self.cost is not None and (self.budget is None or self.cost <= self.budget)

    def receipt(self):
        """Compare with a fresh plan computed from independently chosen inputs."""
        return _encode(dict(schema="itl-match-plan/v1", **asdict(self)))


def _unprotected(impact, keys, cuts):
    """Conditional propagation, kept separate from all observation receipts."""
    h = impact.history
    cuts = set(cuts).union(a for a, _ in impact.transferred)
    # One witness for a missing input or an uncovered edit. A local edit
    # remains an independent obstacle if an earlier difference is covered.
    via = dict.fromkeys(impact.changed)
    missing = set(impact.withheld)
    for k in h._order:
        row = h.nodes[k]
        if row.gap or k in missing:
            via[k] = None
        elif k not in cuts and k not in via:
            for parent in row.needs:
                if parent in via:
                    via[k] = parent
                    break
    blocked = tuple(k for k in keys if not h.claims[k].evidence or any(v in via for v in h.claims[k].needs))
    if not blocked:
        return (), None, ()
    row = h.claims[blocked[0]]
    if not row.evidence:
        return blocked, "missing primary evidence", ()
    end = next(k for k in row.needs if k in via)
    path = []
    while end is not None:
        path.append(end)
        end = via[end]
    start = path[-1]
    reason = h.nodes[start].gap or ("withheld" if start in missing else "uncovered edit")
    return blocked, reason, tuple(reversed(path))


def _check_minimum(impact, prices, targets, outputs, cost, flow, *, edges=None):
    """Check the lower bound without solving another optimization problem.

    Any successful set must intercept every unit of flow from edits to
    protected inputs. Each price limits flow through a vertex or a single
    incoming edge when an edge source is supplied for each priced vertex.
    """
    if (type(cost) is not int or len(set(outputs)) != len(outputs) or not set(outputs) <= prices.keys()
            or sum(prices[k] for k in outputs) != cost):
        raise ValueError("incorrect cut cost")
    charged = defaultdict(int)
    incoming, outgoing = defaultdict(int), defaultdict(int)
    changes = set(impact.changed)
    credited = {a for a, _ in impact.transferred}
    if not credited.isdisjoint(outputs):
        raise ValueError("verified transfers cannot be charged again")
    parents = {}
    for a, b, amount in flow:
        if b not in parents:
            parents[b] = set(impact.history.nodes[b].needs)
        if b in credited or a not in parents[b] or type(amount) is not int or amount <= 0:
            raise ValueError("invalid flow edge")
        outgoing[a] += amount
        incoming[b] += amount
        if b in prices and (edges is None or edges[b] == a):
            charged[b] += amount
    value = 0
    for k in incoming.keys() | outgoing.keys():
        if k in prices and charged[k] > prices[k]:
            raise ValueError("flow exceeds the offered price")
        balance = outgoing[k] - incoming[k]
        if (balance > 0 and k not in changes) or (balance < 0 and k not in targets):
            raise ValueError("flow does not connect edits to protected inputs")
        value += max(0, balance)
    if value != cost:
        raise ValueError("lower bound does not establish the minimum")


@dataclass(frozen=True)
class Trial:
    """A verified later journal observation that can inform several proposals."""
    parent: History
    branch: History
    alternative: str
    evidence: tuple[str, ...]
    excluded_starts: int
    updated: tuple[str, ...]
    additional: tuple[str, ...] = ()

    @property
    def alternatives(self):
        return (self.alternative, *self.additional)

    def __enter__(self):
        self.branch.__enter__()
        return self

    def __exit__(self, *_):
        self.branch.close()

    def evaluate(self, forecast, *, replace):
        """Check an output against a prior proposal, preserving every other edit."""
        if self.additional:
            raise ValueError("use a comparison to check several observations together")
        if forecast.history.pin != self.parent.pin:
            raise ValueError("forecast belongs to a different parent")
        before = self.parent.check(forecast.receipt())
        pairs = dict(before.replacements)
        old, new = "bytes/" + _name(replace), "bytes/" + self.alternative
        if old in pairs:
            raise ValueError("forecast already replaces that output")
        if old not in self.parent.nodes or new not in self.branch.nodes:
            raise ValueError("both invocations need a successful --output observation")
        pairs[old] = new
        after = self.branch.fork(before.changed, withhold=before.withheld, replace=pairs).verify()
        restored, unknown = [], []
        for key in self.parent.claims:
            if before.status(key) != "reopened":
                continue
            if after.status(key) == "supported":
                restored.append(key)
            elif after.status(key) == "unknown":
                unknown.append(key)
        return Finding(self, replace, before, after, tuple(restored), tuple(unknown))

    def check(self, raw, *, forecast, replace):
        """Verify the independently chosen proposal, experiment and output."""
        finding = self.evaluate(forecast, replace=replace)
        if raw != finding.receipt():
            raise ValueError("trial differs from replay")
        return finding


@dataclass(frozen=True)
class Finding:
    trial: Trial
    producer: str
    before: Impact
    after: Impact
    restored: tuple[str, ...]
    unknown: tuple[str, ...]

    def receipt(self):
        """A compact commitment. Replay requires the journal and original forecast."""
        return _encode(dict(schema="itl-finding/v1", parent=self.trial.parent.pin,
                            revision=self.trial.branch.revision, inventory=self.trial.branch.pin,
                            producer=self.producer, alternative=self.trial.alternative,
                            evidence=self.trial.evidence, updated=self.trial.updated,
                            excluded_starts=self.trial.excluded_starts,
                            forecast=sha256(self.before.receipt()).hexdigest(),
                            result=sha256(self.after.receipt()).hexdigest(),
                            restored=self.restored, unknown=self.unknown))


def _validate_prices(history, prices, changed):
    edits = set(changed)
    for key, price in prices.items():
        if type(price) is not int or not 0 < price < 2**32:
            raise ValueError("use positive 32-bit integer costs")
        if key not in history.nodes or history.nodes[key].kind != "artifact":
            raise ValueError("only byte observations can carry a price")
        if key in edits or not history.nodes[key].sha256:
            raise ValueError(f"output {key} lacks reusable reference bytes")


def _single_gains(forecast, keys, outputs):
    """Independent forward simulations. Each bit stops at just one output.

    Bound the width per vertex. Count restored claims in bit planes to
    avoid materializing a possibly quadratic table of claim IDs.
    """
    h = forecast.history
    edits = set(forecast.changed)
    claims = [h.claims[k].needs for k in keys if forecast.status(k) == "reopened"
              and h.claims[k].evidence and forecast.incomplete.isdisjoint(h.claims[k].needs)]
    if not claims:
        return [0] * len(outputs)
    counts = []
    for start in range(0, len(outputs), 2048):
        block = outputs[start:start+2048]
        full = (1 << len(block)) - 1
        stop = {k: 1 << i for i, k in enumerate(block)}
        marks = {}
        for k in h._order:
            bits = full if k in edits else 0
            for parent in h.nodes[k].needs:
                bits |= marks[parent]
            marks[k] = bits & ~stop.get(k, 0)
        planes = [0] * len(claims).bit_length()
        for needs in claims:
            carry = full
            for k in needs:
                carry &= ~marks[k]
            i = 0
            while carry:
                carry, planes[i] = carry & planes[i], carry ^ planes[i]
                i += 1
        counts.extend(sum(((bits >> i) & 1) << j for j, bits in enumerate(planes))
                      for i in range(len(block)))
    return counts


@dataclass(frozen=True)
class Supply:
    """An experiment to reproduce one file from already supported inputs."""
    output: str
    cost: int
    needs: tuple[str, ...] = ()

    def __post_init__(self):
        _name(self.output)
        if type(self.cost) is not int or not 0 < self.cost < 2**32:
            raise ValueError("use positive 32-bit integer costs")
        inputs = tuple(sorted(_names(self.needs)))
        if len(set(inputs)) != len(inputs):
            raise ValueError("list each required input once")
        object.__setattr__(self, "needs", inputs)

    def blocked_by(self, forecast):
        """Edited or incomplete observations that would disqualify this source."""
        forecast.history._indices(self.needs)
        return tuple(k for k in self.needs if k in forecast.affected or k in forecast.incomplete)


def _provisions(forecast, offers, selected):
    return {offers[k].output for k in selected if not offers[k].blocked_by(forecast)} - forecast.incomplete


def _alternatives(f, keys, prices, offers, budget):
    """Rebuild minimal sufficient sets from the original parent lists.
    Only traverse complete reopened claims, stopping at each direct edit.
    """
    h = f.history
    claims = [h.claims[k].needs for k in keys if f.status(k) == "reopened"
              and h.claims[k].evidence and f.incomplete.isdisjoint(h.claims[k].needs)]
    changes = set(f.changed)
    todo = [v for roots in claims for v in roots]
    relevant = set()
    while todo:
        key = todo.pop()
        if key in relevant or key not in f.affected:
            continue
        relevant.add(key)
        if key not in changes:
            todo.extend(h.nodes[key].needs)
    available = defaultdict(list)
    for name, procedure in offers.items():
        if procedure.cost <= budget and not procedure.blocked_by(f):
            available[procedure.output].append(frozenset([name]))
    options = {}
    work = 8_000_000

    def together(needs):
        nonlocal work
        result = None
        inputs = (options[k] for k in needs if k in options)
        for other in sorted(inputs, key=len):
            if other is result:
                continue
            if result is None:
                result = other
            elif not other or not result:
                return ()
            else:
                # Keep this independent of the order in which the Rust
                # index encounters children. Reduce by inclusion after union.
                work -= sum(map(len, result)) * len(other) + sum(map(len, other)) * len(result)
                if work < 0:
                    raise ValueError("too many alternatives for independent replay")
                merged = set()
                for left in result:
                    for right in other:
                        combined = left | right
                        if sum(prices[k] for k in combined) <= budget:
                            merged.add(combined)
                minimal = []
                for candidate in sorted(merged, key=len):
                    work -= len(minimal)
                    if work < 0:
                        raise ValueError("too many alternatives for independent replay")
                    if not any(smaller < candidate for smaller in minimal):
                        minimal.append(candidate)
                result = tuple(minimal)
        return result or ()

    for k in h._order:
        if k in relevant:
            required = () if k in changes else together(h.nodes[k].needs)
            if k in available:
                required += tuple(available[k])
            options[k] = required
    for roots in claims:
        if menu := together(roots):
            yield tuple(sorted(tuple(sorted(option)) for option in menu))


def _preview(forecasts, keys, offers, selected):
    selected = set(_names(selected))
    if not selected <= offers.keys():
        raise ValueError("select only offered experiments")
    result = {}
    for name, f in forecasts.items():
        remaining = set(_unprotected(f, keys, _provisions(f, offers, selected))[0])
        result[name] = tuple(k for k in keys if k not in remaining and f.status(k) == "reopened")
    return result


def _coverage(forecasts, preserve):
    result = dict(total=len(forecasts) * len(preserve), supported=0, reopened=0, unknown=0, incomplete=0)
    for f in forecasts.values():
        for k in preserve:
            result[f.status(k)] += 1
            c = f.history.claims[k]
            result["incomplete"] += not c.evidence or not f.incomplete.isdisjoint(c.needs)
    return result


@dataclass(frozen=True)
class Allocation:
    """One optimum and every improvement up to the stated budget."""
    history: History
    forecasts: MappingProxyType
    preserve: tuple[str, ...]
    costs: MappingProxyType
    budget: int
    selected: tuple[str, ...]
    curve: tuple[tuple[int, int], ...]
    potential: MappingProxyType
    offers: MappingProxyType
    _named: bool

    @property
    def outputs(self):
        """Unique target files of the selected experiments."""
        return tuple(sorted({self.offers[k].output for k in self.selected}))

    @property
    def cost(self):
        return self.curve[-1][0]

    @property
    def gain(self):
        return self.curve[-1][1]

    def preview(self, *selected):
        """Check any offered combination by name, even one above budget."""
        return _preview(self.forecasts, self.preserve, self.offers, selected)

    def remaining(self, proposal, claim):
        """First uncovered path under the proposal if every selected file matches."""
        if claim not in self.preserve:
            raise ValueError("select a protected claim")
        f = self.forecasts[proposal]
        _, reason, path = _unprotected(f, [claim], _provisions(f, self.offers, self.selected))
        return reason, path

    def summary(self):
        """The incomplete count overlaps reopened and unknown pairs."""
        return dict(_coverage(self.forecasts, self.preserve), potential=self.gain)

    def prepare(self, attempts=None, *, instructions=None):
        """Pin one new invocation per selected method. Optional instruction
        digests are private. Only the request hash enters the start marker.
        """
        from secrets import token_hex
        h = self.history
        if (not h._local and h._projection is None) or not self.selected:
            raise ValueError("prepare a nonempty selection from a local history or trial")
        with h._using():
            plan = h.check(self.receipt(), expected=self.question)
        pairs = ({k: token_hex(16) for k in plan.selected} if attempts is None else dict(attempts))
        if (pairs.keys() != set(plan.selected) or len(set(pairs.values())) != len(pairs)
                or not all(re.fullmatch("[0-9a-f]{32}", _name(v)) for v in pairs.values())):
            raise ValueError("supply one distinct new invocation ID per selected method")
        pins = {} if instructions is None else dict(instructions)
        if (not pins.keys() <= pairs.keys()
                or not all(re.fullmatch("[0-9a-f]{64}", _name(v)) for v in pins.values())):
            raise ValueError("supply an instruction SHA-256 only for selected methods")
        for k in plan.selected:
            offer = plan.offers[k]
            if len(offer.needs) > 4092:
                raise ValueError(f"too many dependencies for one start at {k}")
            for source in offer.needs:
                # A pick may have seen only a start. --uses refers to the
                # completion even when the projection names it separately.
                if "receipt/" + source in h.nodes:
                    raise ValueError(f"use receipt/{source} to require the completed attempt")
        req = SupplyRequest(plan, MappingProxyType(pairs), MappingProxyType(pins))
        if len(req.receipt()) > 1024 * 1024:
            raise ValueError("request exceeds 1 MiB")
        # The journal checks all record IDs at the parent, including sessions
        # and starts outside a narrower trial's projected inventory.
        status = req.status(at=h.revision)
        if any(s["state"] != "unrecorded" for s in status["starts"]):
            raise ValueError("attempt ID already used in the parent journal")
        return req

    def request(self, raw, *, expected):
        """Restore a separately pinned request against this allocation."""
        if len(raw) > 1024 * 1024 or sha256(raw).hexdigest() != expected:
            raise ValueError("request exceeds 1 MiB or differs from its expected pin")
        data = json.loads(raw)
        if (not isinstance(data, dict) or data.get("schema") != "itl-supply-request/v1"
                or data.get("allocation") != sha256(self.receipt()).hexdigest()
                or data.get("parent") != self.history.revision):
            raise ValueError("expected a request for this allocation")
        try:
            rows = dict(zip(self.selected, data["attempts"], strict=True))
            attempts = {k: row["attempt"] for k, row in rows.items()}
            pins = {k: row["instructions"] for k, row in rows.items() if "instructions" in row}
            req = self.prepare(attempts, instructions=pins)
        except (KeyError, TypeError) as exc:
            raise ValueError("invalid supply request") from exc
        if req.receipt() != raw:
            raise ValueError("supply request differs from replay")
        return req

    def observe(self, attempts, *, at=None, directory=None):
        """Check later local invocations by selected experiment name.

        An omitted attempt earns no credit. Recheck the original allocation
        at a later head to include outstanding results.
        """
        with self.history._using() as h:
            plan = h.check(self.receipt(), expected=self.question)
        ids = dict(sorted((_name(k), _name(v)) for k, v in attempts.items()))
        if not ids or not ids.keys() <= set(plan.selected) or len(set(ids.values())) != len(ids):
            raise ValueError("supply distinct later invocation IDs for selected experiments")
        with h.trial(ids.values(), directory, at=at) as trial:
            branch = trial.branch
            if branch.claims != h.claims or any(branch.nodes[k] != node for k, node in h.nodes.items()):
                raise ValueError("experiment changes the original inventory, review the new history")
            steps = {s["invocation"]: s for s in branch._projection["steps"]}
            evidence = {}
            for k, i in ids.items():
                if i in branch.choices:
                    raise ValueError("expected an invocation for each experiment")
                step = steps[i]
                evidence[k] = Attempt(i, tuple(sorted(branch.nodes[i].needs)),
                                      _encode(step["outcome"]).decode(), step["gap"],
                                      step["output"] is not None)
            results = {k: _returns(plan, k, branch, evidence) for k in plan.forecasts}
        return AllocationReview(plan, trial, MappingProxyType(evidence), MappingProxyType(results))

    def check(self, receipt, *, attempts, at, directory=None):
        """Reconstruct a return from a separately selected mapping and head."""
        result = self.observe(attempts, at=_name(at), directory=directory)
        if result.receipt() != receipt:
            raise ValueError("allocation return differs from replay")
        return result

    def _inputs(self):
        rows = [(k, f.changed, f.withheld, f.replacements) for k, f in self.forecasts.items()]
        if self._named:
            return dict(schema="itl-allocation/v2", parent=self.history.pin, forecasts=rows, preserve=self.preserve,
                        offers={k: asdict(v) for k, v in self.offers.items()}, budget=self.budget)
        return dict(schema="itl-allocation/v1", parent=self.history.pin, forecasts=rows,
                    preserve=self.preserve, costs=dict(self.costs), budget=self.budget)

    @property
    def question(self):
        return sha256(_encode(self._inputs())).hexdigest()

    def receipt(self):
        comparisons = {k: sha256(f.receipt()).hexdigest() for k, f in self.forecasts.items()}
        data = self._inputs()
        if self._named:
            data["selected"] = self.selected
        return _encode(dict(data, comparisons=comparisons, curve=self.curve,
                            outputs=self.outputs, potential=dict(self.potential), summary=self.summary()))


@dataclass(frozen=True)
class Opportunity:
    output: str
    cost: int
    gains: MappingProxyType

    @property
    def total(self):
        """Count proposal and claim pairs. One claim may benefit in several proposals."""
        return sum(self.gains.values())


@dataclass(frozen=True)
class Comparison:
    history: History
    forecasts: MappingProxyType
    preserve: tuple[str, ...]
    costs: MappingProxyType
    budget: int | None
    experiments: tuple[Opportunity, ...]
    joint: MatchPlan

    def next_experiment(self):
        """Most protected pairs restored by one match, breaking ties by price and ID."""
        return next((e for e in self.experiments if e.total and
                     (self.budget is None or e.cost <= self.budget)), None)

    def preview(self, *outputs):
        """Reopened protected claims that would regain support if these outputs matched."""
        return _preview(self.forecasts, self.preserve, {k: Supply(k, v) for k, v in self.costs.items()}, outputs)

    def allocate(self, budget):
        """Maximize gains across the same forecasts under a common budget."""
        return self.history.allocate(self.forecasts, preserve=self.preserve, costs=self.costs, budget=budget)

    def observe(self, trial, *, output=None, replace=None):
        """Offer later outputs to every proposal. Map old files to new invocation IDs."""
        if trial.parent.pin != self.history.pin:
            raise ValueError("trial belongs to another parent")
        if (output is None) == (replace is None):
            raise ValueError("name one output or supply a replacement mapping")
        offers = ({_name(output): trial.alternative} if replace is None else
                  {_name(k): _name(v) for k, v in replace.items()})
        if set(offers.values()) != set(trial.alternatives):
            raise ValueError("name exactly the selected trial observations")
        if any(k not in self.costs or not k.startswith("bytes/") for k in offers):
            raise ValueError("select priced local outputs")
        study = self.history.check(self.receipt(), expected=self.question)
        replacements = {k: "bytes/" + v for k, v in sorted(offers.items())}
        results = {}
        for name, before in study.forecasts.items():
            # A new observation can depend on an edit in just one proposal.
            after, states = _observe(trial.branch, before, replacements)
            reopened = [k for k in study.preserve if before.status(k) == "reopened"]
            restored = tuple(k for k in reopened if after.status(k) == "supported")
            unknown = tuple(k for k in reopened if after.status(k) == "unknown")
            blocked = set(_unprotected(before, study.preserve, dict(after.transferred))[0])
            if restored != tuple(k for k in reopened if k not in blocked):
                raise ValueError("observed support differs from conditional replay")
            results[name] = Observation(MappingProxyType(states), after, restored, unknown)
        return Update(study, trial, MappingProxyType(offers), MappingProxyType(results))

    def check(self, receipt, *, trial, output=None, replace=None):
        """Reproduce a study update using independently chosen evidence."""
        update = self.observe(trial, output=output, replace=replace)
        if update.receipt() != receipt:
            raise ValueError("experiment update differs from replay")
        return update

    def _inputs(self):
        rows = [(k, v.changed, v.withheld) for k, v in self.forecasts.items()]
        return dict(schema="itl-study/v1", parent=self.history.pin, forecasts=rows,
                    preserve=self.preserve, costs=dict(self.costs), budget=self.budget)

    @property
    def question(self):
        return sha256(_encode(self._inputs())).hexdigest()

    def receipt(self):
        return _encode(dict(self._inputs(), comparisons={k: sha256(f.receipt()).hexdigest()
                                                         for k, f in self.forecasts.items()},
                            experiments=[(e.output, dict(e.gains)) for e in self.experiments],
                            joint=sha256(self.joint.receipt()).hexdigest()))


def _observe(branch, before, replacements):
    """Check that every live and supported offer was used, including
    sources that depend on other matches. Full replay excludes cycles.
    """
    pairs = [(k, v) for k, v in replacements.items() if v in branch.nodes]
    query = dict(changed=branch._indices(before.changed), withheld=branch._indices(before.withheld),
                 replacements=[branch._indices(p) for p in pairs])
    raw = branch._send(dict(offers=query))
    return _verify_offers(branch, before, replacements, raw)


def _verify_offers(branch, before, replacements, raw):
    used = tuple(sorted((branch._keys[a], branch._keys[b]) for field in ("transferred", "different")
                        for a, b in raw[field]))
    after = branch._impact(raw, before.changed, before.withheld, used).verify()
    states = {}
    for old, new in replacements.items():
        if old not in before.affected:
            state = "unaffected"
        elif old in before.incomplete:
            state = "incomplete reference"
        elif after.affected.isdisjoint(branch.nodes[old].needs):
            state = "supports source" if (old, new) in after.transferred else "redundant"
        elif new not in branch.nodes:
            state = "missing output"
        elif new in after.incomplete:
            state = "incomplete source"
        elif new in after.affected:
            state = "changed source"
        else:
            state = "matched" if branch.nodes[old].sha256 == branch.nodes[new].sha256 else "different"
        states[old] = state
    expected = tuple(sorted((a, b) for a, b in replacements.items()
                            if states[a] in ("matched", "different", "supports source")))
    if expected != used:
        raise ValueError("experiment offers differ from replay")
    return after, states


@dataclass(frozen=True)
class Observation:
    statuses: MappingProxyType
    after: Impact
    restored: tuple[str, ...]
    unknown: tuple[str, ...]

    @property
    def status(self):
        values = set(self.statuses.values())
        return next(iter(values)) if len(values) == 1 else "mixed"


@dataclass(frozen=True)
class Update:
    study: Comparison
    trial: Trial
    offers: MappingProxyType
    results: MappingProxyType

    def allocate(self, budget, *, costs=None, offers=None):
        """Price new offers, preserving each verified transfer."""
        h = self.trial.branch
        with h._using():
            return h.allocate({k: r.after for k, r in self.results.items()}, preserve=self.study.preserve,
                              costs=costs, offers=offers, budget=budget)

    @property
    def output(self):
        return next(iter(self.offers)) if len(self.offers) == 1 else None

    def receipt(self):
        t = self.trial
        data = dict(study=sha256(self.study.receipt()).hexdigest(), revision=t.branch.revision,
                    inventory=t.branch.pin, evidence=t.evidence, updated=t.updated, excluded_starts=t.excluded_starts,
                    results={k: dict(restored=r.restored, unknown=r.unknown,
                                     comparison=sha256(r.after.receipt()).hexdigest())
                             for k, r in self.results.items()})
        if self.output is not None:
            data.update(schema="itl-study-update/v1", output=self.output, alternative=t.alternative)
            for k, r in self.results.items():
                data["results"][k]["status"] = r.status
        else:
            data.update(schema="itl-study-update/v2", offers=dict(self.offers))
            for k, r in self.results.items():
                data["results"][k]["statuses"] = dict(r.statuses)
        return _encode(data)


@dataclass(frozen=True)
class Attempt:
    """Direct observations from a local invocation. The command stays private."""
    id: str
    needs: tuple[str, ...]
    outcome: str
    gap: bool
    output: bool


def _returns(plan, proposal, branch, evidence):
    """Independently qualify each method from its declared prerequisites.
    Rust instead sees the actual source and follows its dependencies.
    """
    before = plan.forecasts[proposal]
    statuses, candidates, winners = {}, {}, {}
    for k in plan.selected:
        offer = plan.offers[k]
        target = offer.output
        attempt = evidence.get(k)
        if attempt is None:
            status = "not submitted"
        elif attempt.needs != offer.needs:
            status = "input mismatch"
        elif attempt.gap or attempt.outcome == "null":
            status = "incomplete source"
        elif not attempt.output:
            status = "missing output"
        else:
            source = "bytes/" + attempt.id
            candidates[k] = (target, source)
            if target in before.incomplete:
                status = "incomplete reference"
            elif target not in before.affected:
                status = "unaffected"
            elif not before.incomplete.isdisjoint(offer.needs):
                status = "incomplete source"
            elif not before.affected.isdisjoint(offer.needs):
                status = "changed source"
            elif branch.nodes[source].sha256 == branch.nodes[target].sha256:
                status = "matched"
            else:
                status = "different"
        statuses[k] = status
    for state in ("matched", "different"):
        for k, (target, source) in candidates.items():
            if statuses[k] == state:
                winners.setdefault(target, source)
    edit = dict(changed=branch._indices(before.changed), withheld=branch._indices(before.withheld),
                replacements=[branch._indices(p) for p in before.replacements])
    raw = branch._send(dict(forecast=edit, returns=[branch._indices(p) for p in candidates.values()]))
    if raw["statuses"] != [statuses[k] for k in candidates]:
        raise ValueError("experiment eligibility differs from replay")
    # Validate the surviving witnesses against the original edit. Bringing
    # in a better source may supersede a difference or an old transfer.
    original = branch.fork(before.changed, withhold=before.withheld).verify()
    after, _ = _verify_offers(branch, original, dict(before.replacements) | winners, raw["after"])
    reopened = [k for k in plan.preserve if before.status(k) == "reopened"]
    restored = tuple(k for k in reopened if after.status(k) == "supported")
    unknown = tuple(k for k in reopened if after.status(k) == "unknown")
    cuts = {a for k, (a, _) in candidates.items() if statuses[k] == "matched"}
    blocked = set(_unprotected(before, plan.preserve, cuts)[0])
    if (restored != tuple(k for k in reopened if k not in blocked)
            or not set(restored) <= set(plan.potential[proposal])
            or any(after.status(k) != "supported" for k in plan.preserve if before.status(k) == "supported")):
        raise ValueError("returned support differs from the qualified matches")
    return Observation(MappingProxyType(statuses), after, restored, unknown)


@dataclass(frozen=True)
class AllocationReview:
    """Support recovered under the selected procedures, one row per proposal."""
    plan: Allocation
    trial: Trial
    attempts: MappingProxyType
    results: MappingProxyType

    @property
    def gain(self):
        return sum(len(r.restored) for r in self.results.values())

    @property
    def missed(self):
        """Protected pairs the selected methods could have restored but didn't."""
        return {k: tuple(sorted(set(self.plan.potential[k]) - set(r.restored))) for k, r in self.results.items()}

    def summary(self):
        counts = _coverage({k: r.after for k, r in self.results.items()}, self.plan.preserve)
        return dict(counts, restored=self.gain, missed=self.plan.gain - self.gain)

    @property
    def transfers(self):
        """Every substitution used before or after these returns."""
        pairs = {p for row in self.results.values() for p in row.after.transferred}
        pairs.update(p for row in self.plan.forecasts.values() for p in row.transferred)
        return tuple(sorted(pairs))

    def reuse(self, changed, *, withhold=()):
        """Which of these file transfers could we make under another edit?"""
        with self.trial.branch._using() as h:
            return h.reuse(changed, matches=self.transfers, withhold=withhold)

    def allocate(self, budget, *, costs=None, offers=None):
        """Ask a new question with these returns available as evidence."""
        with self.trial.branch._using() as h:
            return h.allocate({k: r.after for k, r in self.results.items()}, preserve=self.plan.preserve,
                              costs=costs, offers=offers, budget=budget)

    def receipt(self):
        t = self.trial
        return _encode(dict(schema="itl-allocation-return/v1", allocation=sha256(self.plan.receipt()).hexdigest(),
                            revision=t.branch.revision, inventory=t.branch.pin, evidence=t.evidence,
                            updated=t.updated, excluded_starts=t.excluded_starts,
                            attempts={k: asdict(a) for k, a in self.attempts.items()},
                            results={k: dict(statuses=dict(r.statuses), restored=r.restored, unknown=r.unknown,
                                             comparison=sha256(r.after.receipt()).hexdigest())
                                     for k, r in self.results.items()},
                            missed=self.missed, summary=self.summary()))


@dataclass(frozen=True)
class SupplyRequest:
    """A checked allocation with a stable attempt for every chosen method."""
    plan: Allocation
    attempts: MappingProxyType
    instructions: MappingProxyType

    def _launch(self, method):
        offer = self.plan.offers[method]
        row = dict(attempt=self.attempts[method], output=offer.output.removeprefix("bytes/"),
                   inputs=[k[6:] for k in offer.needs if k.startswith("bytes/")],
                   uses=sorted(k.removeprefix("receipt/") for k in offer.needs if not k.startswith("bytes/")))
        if method in self.instructions:
            row["instructions"] = self.instructions[method]
        return row

    def receipt(self):
        # Row order binds the assignment even if two methods use identical
        # files. Arbitrary method names stay inside the allocation digest.
        return _encode(dict(schema="itl-supply-request/v1", parent=self.plan.history.revision,
                            allocation=sha256(self.plan.receipt()).hexdigest(),
                            attempts=[self._launch(k) for k in self.plan.selected]))

    @property
    def pin(self):
        return sha256(self.receipt()).hexdigest()

    def command(self, method, argv, *, request, output, files=None, instructions=None):
        """Construct argv for the worker. Key files by producer ID."""
        if method not in self.attempts or isinstance(argv, (str, bytes)) or not (args := list(argv)):
            raise ValueError("supply a selected method and a nonempty program argument list")
        launch = self._launch(method)
        files = {} if files is None else files
        if set(files) != set(launch["inputs"]):
            raise ValueError(f"supply files for these producers {launch['inputs']}")
        if output is None or (instructions is not None) != (method in self.instructions):
            raise ValueError("supply a new output and exactly the requested instructions")
        cmd = [self.plan.history._binary, "run", "--request", request, self.pin, "--once", self.attempts[method]]
        for k in launch["uses"]:
            cmd.extend(["--uses", k])
        for k in launch["inputs"]:
            cmd.extend(["--input", k, files[k]])
        if instructions is not None:
            cmd.extend(["--instructions", instructions])
        return [*cmd, "--output", output, "--", *args]

    def status(self, request=None, *, at=None, directory=None):
        """Inspect local reservations without attaching results or executing work."""
        data = _request_status(self.plan.history, self, request, at, directory)
        if (data.get("schema") != "itl-supply-status/v1"
                or data["allocation"] != sha256(self.plan.receipt()).hexdigest()):
            raise ValueError("wrong supply request status")
        for k, s in zip(self.plan.selected, data["starts"], strict=True):
            expected = self._launch(k)
            expected["instructions"] = k in self.instructions
            if _encode(expected) != _encode({field: s[field] for field in expected}):
                raise ValueError("attempt declarations differ from the supply request")
        return data

    def progress(self, request=None, *, at=None, directory=None):
        """Check all recorded returns against the same pinned parent."""
        status = self.status(request, at=at, directory=directory)
        end = status["revision"]
        rows = dict(zip(self.plan.selected, status["starts"], strict=True))
        states = {k: s["state"] for k, s in rows.items()}
        if "conflict" in states.values():
            raise ValueError("conflicting attempt, inspect request status")
        pairs = {k: self.attempts[k] for k, state in states.items() if state != "unrecorded"}
        review = None
        if pairs:
            review = self.plan.observe(pairs, at=end, directory=directory)
            steps = {s["invocation"]: s for s in review.trial.branch._projection["steps"]}
            pin = self.pin
            for k, a in review.attempts.items():
                step = steps[a.id]
                state = ("pending" if a.outcome == "null" else "incomplete" if a.gap else
                         "failed" if a.outcome != '{"Exit":0}' else "complete" if a.output else "incomplete")
                if (step.get("request") != pin or step.get("conversation") is not None
                        or a.needs != self.plan.offers[k].needs or state != states[k]
                        or a.outcome != _encode(rows[k]["outcome"]).decode()
                        or a.gap is not rows[k]["gap"] or a.output is not rows[k]["observed"]):
                    raise ValueError("attempt status differs from replay")
        return SupplyProgress(self, end, MappingProxyType(states), review)

    def check_progress(self, raw, request=None, *, at, directory=None):
        result = self.progress(request, at=_name(at), directory=directory)
        if result.receipt() != raw:
            raise ValueError("supply progress differs from replay")
        return result


@dataclass(frozen=True)
class SupplyProgress:
    request: SupplyRequest
    revision: str
    states: MappingProxyType
    review: AllocationReview | None

    @property
    def outstanding(self):
        return tuple(k for k, state in self.states.items() if state == "unrecorded")

    @property
    def unconfirmed(self):
        return tuple(k for k, state in self.states.items() if state == "pending")

    def receipt(self):
        return _encode(dict(schema="itl-supply-progress/v1", request=self.request.pin, revision=self.revision,
                            states=dict(self.states), review=sha256(self.review.receipt()).hexdigest() if self.review else None))

    def export(self):
        """Private review data for independent replay alongside a snapshot."""
        plan = self.request.plan
        return _encode(dict(schema="itl-supply-review/v1", allocation=plan.history._packet(plan),
                            request=json.loads(self.request.receipt()), progress=json.loads(self.receipt())))

    @classmethod
    def replay(cls, raw, *, directory, expected, at, binary="itl"):
        """Check this review against the prelaunch request pin and later journal head."""
        try:
            data = json.loads(raw)
            if (not isinstance(data, dict) or data.get("schema") != "itl-supply-review/v1"
                    or not re.fullmatch("[0-9a-f]{64}", _name(at)) or data["progress"]["revision"] != at
                    or data["progress"]["request"] != expected
                    or sha256(_encode(data["request"])).hexdigest() != expected
                    or sha256(_encode(data["allocation"]["result"])).hexdigest() != data["request"]["allocation"]):
                raise ValueError("expected a review for this request and revision")
            a = data["allocation"]
            _, plan = History._unpack(a, directory, a["question"], binary)
            if not isinstance(plan, Allocation):
                raise ValueError("expected a file allocation")
            request = plan.request(_encode(data["request"]), expected=expected)
            result = request.check_progress(_encode(data["progress"]), at=at)
        except (KeyError, TypeError, AttributeError, RecursionError, subprocess.CalledProcessError) as exc:
            raise ValueError("invalid supply review or missing journal evidence") from exc
        if result.export() != raw:
            raise ValueError("supply review differs from replay")
        return result
