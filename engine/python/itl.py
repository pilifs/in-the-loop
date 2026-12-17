"""Ask what changes under a proposed edit. No third-party Python packages.

Use a History as a context manager to keep the Rust index warm across forks.
A comparison carries no authority to execute a request.
"""
from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import asdict, dataclass
from graphlib import TopologicalSorter
from hashlib import sha256
import json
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
    return tuple(_name(i) for i in items)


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


def _local(binary, directory, at, *options):
    argv = [binary, "impact", "--export", *options]
    if directory is not None:
        argv.extend(["--offline", directory])
    if at is not None:
        argv.extend(["--at", _name(at)])
    return json.loads(subprocess.check_output(argv))


class History:
    """A fixed inventory. The caller establishes the origin of its facts."""

    def __init__(self, nodes, claims, *, revision, omitted=0, opaque=0, binary="itl"):
        self._nodes = _unique(nodes, Node)
        self._claims = _unique(claims, Claim)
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
        self._order = tuple(TopologicalSorter({k: n.needs for k, n in self.nodes.items()}).static_order())
        self._binary = binary
        self._worker = None
        self._pin = sha256(self.export()).hexdigest()

    nodes = property(lambda self: self._nodes)
    claims = property(lambda self: self._claims)
    revision = property(lambda self: self._revision)
    pin = property(lambda self: self._pin)
    omitted = property(lambda self: self._omitted)
    opaque = property(lambda self: self._opaque)

    def _indices(self, names):
        try:
            return [self._ids[k] for k in names]
        except KeyError as exc:
            raise ValueError(f"unknown observation {exc.args[0]}") from None

    def export(self):
        """Canonical private inventory. Keep its pin independently."""
        return _encode(dict(schema="itl-history/v1", revision=self.revision, omitted=self.omitted, opaque=self.opaque,
                            nodes=[asdict(n) for n in self.nodes.values()],
                            claims=[asdict(c) for c in self.claims.values()]))

    @classmethod
    def restore(cls, raw, *, expected, binary="itl"):
        if sha256(raw).hexdigest() != expected:
            raise ValueError("history differs from expected pin")
        data = json.loads(raw)
        history = cls((Node(**n) for n in data["nodes"]), (Claim(**c) for c in data["claims"]),
                      revision=data["revision"], omitted=data["omitted"], opaque=data["opaque"], binary=binary)
        if history.export() != raw:
            raise ValueError("expected canonical itl-history/v1")
        return history

    @classmethod
    def local(cls, directory=None, *, at=None, binary="itl"):
        """Read a verified local journal. A session alone implies no edge."""
        data = _local(binary, directory, at)
        if data["schema"] != "itl-workflow/v1":
            raise ValueError("unsupported workflow")
        if at is not None and data["workflow"]["revision"] != at:
            raise ValueError("wrong journal revision")
        return cls._workflow(data["workflow"], binary)

    @classmethod
    def _workflow(cls, w, binary, *, subjects=None):
        nodes, claims = [], []
        for step in w["steps"]:
            key = step["invocation"]
            needs = step["context"] + ["bytes/" + k for k in step["inputs"]]
            gap = ("missing completion" if step["outcome"] is None else
                   "capture gap" if step["gap"] else None)
            nodes.append(Node(key, needs, kind="invocation", gap=gap))
            if step["output"] is not None:
                nodes.append(Node("bytes/" + key, [key], kind="artifact", basis="observed",
                                  sha256=bytes(step["output"]).hex()))
            if subjects is None:
                claims.append(Claim(key, [key], verdict=_encode(step["outcome"]).decode()))
        if subjects is not None:
            claims = subjects
        return cls(nodes, claims, revision=w["revision"], opaque=w["opaque"], binary=binary)

    def trial(self, alternative, directory=None, *, at=None):
        """Attach a later local observation without revising the original claims."""
        data = _local(self._binary, directory, at, "--since", self.revision, "--replace", _name(alternative))
        if data["schema"] != "itl-trial/v1":
            raise ValueError("unsupported trial")
        t = data["trial"]
        if self._workflow(t["parent"], self._binary).pin != self.pin:
            raise ValueError("trial parent differs from this inventory")
        if t["alternative"] != alternative or (at is not None and t["revision"] != at):
            raise ValueError("wrong experiment or evidence revision")
        # The verified journal head binds the complete suffix. Project just the
        # new dependency closure and keep *only* the original claim inventory.
        attached = dict(revision=t["revision"], opaque=self.opaque + t["extra_opaque"],
                        steps=t["parent"]["steps"] + t["evidence"])
        branch = self._workflow(attached, self._binary, subjects=self.claims.values())
        evidence = tuple(step["invocation"] for step in t["evidence"])
        return Trial(self, branch, alternative, evidence, t["excluded_starts"], tuple(t["updated"]))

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
        def names(field):
            return frozenset(self._keys[i] for i in response[field])
        def links(field):
            return tuple(sorted((self._keys[i], self._keys[j]) for i, j in response[field]))
        return Impact(self, changed, withheld, pairs, names("first"), names("affected"),
                      names("incomplete"), links("transferred"), links("different"))

    def required(self, claims):
        """All upstream observations, including edits hidden by earlier ones."""
        todo = [v for name in _names(claims) for v in self.claims[name].needs]
        seen = set()
        while todo:
            v = todo.pop()
            if v not in seen:
                seen.add(v)
                todo.extend(self.nodes[v].needs)
        return frozenset(seen)

    def plan(self, changed, *, preserve, group_by, eligible=None, keep=()):
        """Maximal safe subset of the proposed groups, under exact dependency reuse.

        group_by(Node) must describe an available policy choice on every eligible
        occurrence. Only the supplied proposal is considered. No transfers here.
        """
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
        candidate = self.fork(k for label in allowed for k in groups[label])
        return Plan(candidate, frozenset(allowed), MappingProxyType(rejected), MappingProxyType(conflicts),
                    tuple(k for k in protected if candidate.status(k) != "supported"))

    def check(self, receipt):
        """Replay a canonical comparison against this independently selected inventory."""
        data = json.loads(receipt)
        if data["parent"] != self.pin:
            raise ValueError("comparison belongs to another history")
        result = self.fork(data["changed"], withhold=data["withheld"], replace=dict(data["replacements"]))
        if result.receipt() != receipt:
            raise ValueError("comparison differs from replay")
        return result.verify()


@dataclass(frozen=True)
class Plan:
    candidate: Impact
    allowed: frozenset
    exceptions: MappingProxyType
    conflicts: MappingProxyType
    unresolved: tuple[str, ...]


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
        predicts success and never grants support. Use a forecast without transfers.
        """
        if self.replacements:
            raise ValueError("plan on a forecast before selecting replacements")
        if budget is not None and (type(budget) is not int or budget < 0):
            raise ValueError("budget must be a nonnegative integer")
        h = self.history
        keys = tuple(sorted(set(_names(preserve))))
        if not keys:
            raise ValueError("select at least one claim to protect")
        targets = {v for k in keys for v in h.claims[k].needs}
        prices = dict(costs.items())
        changed = set(self.changed)
        for key, price in prices.items():
            if type(price) is not int or not 0 < price < 2**32:
                raise ValueError("use positive 32-bit integer costs")
            if key not in h.nodes or h.nodes[key].kind != "artifact":
                raise ValueError("only byte observations can carry a price")
            if key in self.incomplete or key in changed:
                raise ValueError(f"output {key} lacks reusable reference bytes")
        forecast = self.receipt()
        h.check(forecast)
        assumption = sha256(forecast).hexdigest(), tuple(sorted(prices.items()))
        query = dict(changed=h._indices(self.changed), withheld=h._indices(self.withheld),
                     costs=[[h._ids[k], price] for k, price in assumption[1]],
                     protect=h._indices(sorted(targets)))
        raw = h._send(dict(plan=query))["plan"]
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
        def replay(cut):
            affected, first = set(), set()
            missing = set(self.withheld)
            changes = set(self.changed)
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
        same, different = [], []
        for a, b in self.replacements:
            if (nodes[a].kind != "artifact" or nodes[b].kind != "artifact"
                    or a not in affected or a in self.changed or b in affected
                    or a in missing or b in missing):
                raise ValueError("unjustified transfer")
            (same if nodes[a].sha256 == nodes[b].sha256 else different).append((a, b))
        if same:
            affected, first, missing = replay(dict(same))
        if any(affected.isdisjoint(nodes[k].needs) for k, _ in self.replacements):
            raise ValueError("no remaining path to replacement")
        if (affected != self.affected or first != self.first or missing != self.incomplete
                or tuple(same) != self.transferred or tuple(different) != self.different):
            raise ValueError("incremental comparison differs from full replay")
        return self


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


def _check_minimum(impact, prices, targets, outputs, cost, flow):
    """Check the lower bound without solving another optimization problem.

    Any successful set must intercept every unit of flow from edits to
    protected inputs. No priced observation carries more than its price.
    """
    if (type(cost) is not int or len(set(outputs)) != len(outputs) or not set(outputs) <= prices.keys()
            or sum(prices[k] for k in outputs) != cost):
        raise ValueError("incorrect output cost")
    incoming, outgoing = defaultdict(int), defaultdict(int)
    changes = set(impact.changed)
    parents = {}
    for a, b, amount in flow:
        if b not in parents:
            parents[b] = set(impact.history.nodes[b].needs)
        if a not in parents[b] or type(amount) is not int or amount <= 0:
            raise ValueError("invalid flow edge")
        outgoing[a] += amount
        incoming[b] += amount
    value = 0
    for k in incoming.keys() | outgoing.keys():
        if k in prices and incoming[k] > prices[k]:
            raise ValueError("flow exceeds experiment cost")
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

    def __enter__(self):
        self.branch.__enter__()
        return self

    def __exit__(self, *_):
        self.branch.close()

    def evaluate(self, forecast, *, replace):
        """Check an output against a prior proposal, preserving every other edit."""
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
