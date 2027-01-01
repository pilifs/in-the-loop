"""Project a verified desk observation. No I/O, permission decisions or implied approval."""
from dataclasses import replace
import re

from factory.base.refs import full_sha, key
from factory.rules import pairs as rules
from factory.operational import pairs_wire as wire

# Only these literals may become participant names. Roles can swap between rounds.
TEAMS = {
    "age": ("AGE", "ad-r", "ag-r"),  # The review changed hands on 25 December 2026.
    "ask": ("SET", "se-r"), "axe": ("AXE", "ax-r"), "door": ("INK", "in-r"),
    "ink": ("INK", "in-r"), "jet": ("JET", "je-r"),
    "lab": ("LAB", "la-r"), "mat": ("MAT", "ma-r"), "merge": ("PRF", "pr-r"),
    "oco": ("OCO", "oc-r"), "prf": ("PRF", "pr-r"),
    "set": ("SET", "se-r"), "sha": ("SHA", "sh-r"), "spy": ("SPY", "sp-r"),
    "zip": ("ZIP", "zi-r"),
}
ROUND_NUMBER = r"[1-9][0-9]{0,5}"
ALIASES = key(["team-names/1", TEAMS, ROUND_NUMBER])


def require(ok):
    if not ok:
        raise ValueError("inconsistent pairs observation")


def _owned(journal):
    """Retain resumption barriers, but retire a predecessor's candidate before evaluating the desk.

    A closed assignment has lost its owner binding. Its own close event authenticates the
    terminal actor. A subsequent assignment with the same seat name supplies no evidence.
    """
    require(not journal.problem and journal.repository and journal.head and type(journal.seq) is int and journal.seq >= 0)
    bindings = {b.member: b for b in journal.bindings}
    require(len(bindings) == len(journal.bindings))
    assignments, closed, last_boundary = {}, {}, {}
    previous = 0
    for event in journal.events:
        require(previous < event.seq <= journal.seq and event.member not in closed)
        previous = event.seq
        if event.kind == "PairAssigned":
            require(event.id == event.member and event.id not in assignments)
            assignments[event.id] = event
        require(event.member in assignments)
        if event.kind == "PairHandoff" and event.state == "closed":
            closed[event.member] = event
        if event.kind == "PairBoundary":
            last_boundary[event.member] = event
    require(bindings.keys() <= assignments.keys())
    owners, live = {}, set()
    for member, binding in bindings.items():
        if binding.active:
            name = assignments[member].seat
            require(name not in live and member not in closed)
            live.add(name)
            if binding.owner and binding.generation > 0:
                owners[member] = binding.owner
        elif member in closed and closed[member].actor:
            owners[member] = closed[member].actor

    # Retain a non-current marker so observe() can still suggest checking the binding.
    # Removing the event outright would resurrect an earlier handoff of the same revision,
    # and hiding that work resumed would resurrect an earlier stop.
    events, reporters = [], {}
    for e in journal.events:
        if e.kind == "PairHandoff" and e.state != "closed":
            reporters[e.member] = e.actor
            if e.actor != owners.get(e.member):
                state = e.state if e.state in ("working", "testing") else "unknown"
                e = replace(e, state=state, phase="", base="", revision="", report=False)
        events.append(e)
    # A silent original assignment is known. A silent replacement is not a
    # fresh assignment event and has not reported anything about that work.
    for member, assigned in assignments.items():
        if assigned.actor and assigned.actor != owners.get(member):
            reporters.setdefault(member, assigned.actor)
    return replace(journal, events=tuple(events)), owners, closed, last_boundary, reporters


class Labels:
    """Approved display names are independent of opaque identities and material."""
    def __init__(self, scope, epoch):
        self.prefix = [wire.SCHEMA, scope, epoch]
        self.used = {}

    def opaque(self, kind, *values):
        return key([*self.prefix, kind, *values])[:32]

    def seat(self, team, name, ident):
        for approved in TEAMS.get(team, ()):
            if name == approved:
                return approved
        return self.label("seat", ident)

    def round(self, team, name, ident):
        if team in TEAMS:
            prefix, _, number = name.partition("-")
            if prefix == team and re.fullmatch(ROUND_NUMBER, number):
                return f"{team}-{number}"
        return self.label("round", ident)

    def label(self, kind, value):
        if not value:
            return None
        if kind == "revision":
            full_sha(value)
        text = self.opaque(kind, value)[:12]
        require(self.used.setdefault((kind, text), value) == value)
        return text if kind == "revision" else f"{kind}-{text}"


def _round(row, labels, owners, boundaries, reporters):
    gaps = set(row["problems"])
    seats, identifiers = [], {}
    for person in row["seats"]:
        member = person["assignment"]
        owner = owners.get(member)
        generation = person["generation"] if person["active"] else person["cleanup"]
        ident = identifiers[member] = labels.opaque("seat", member, generation, owner)
        progress, point, state = {}, boundaries.get(member), "assigned"
        if not owner or reporters.get(member, owner) != owner:
            point, state = None, "unknown"
            if member in reporters:
                gaps.add("current-owner-report")  # Also after closing: a report was left out.
        elif member in reporters:
            progress = person["progress"]
            state = progress["state"]
        seats.append(dict(id=ident, label=labels.seat(row["team"], person["seat"], ident), role=person["role"],
                          progress=state,
                          phase=labels.label("phase", progress.get("phase")),
                          revision=labels.label("revision", progress.get("revision")),
                          boundary=point.point if point and point.actor == owner else None,
                          cleanup=person["cleanup"], held=person["held"], inbox=person["inbox"]))
    actions = []
    if not row["closed"]:
        for action in row["actions"]:
            seat = identifiers[action["assignment"]] if action["owner"] else None
            actions.append(dict(id=labels.opaque("action", action["subject"], seat),
                                material=labels.opaque("action-material", action["material"]),
                                seat=seat, reason=action["reason"]))
    integration = row["integration"]
    admitted = None
    if integration["state"] in ("accepted", "satisfied"):
        admitted = labels.label("revision", full_sha(integration["after"]))
    ident = labels.opaque("round", row["subject"])
    return dict(id=ident, material=labels.opaque("round-material", row["material"], row["baseReplaced"]),
                label=labels.round(row["team"], row["round"], ident), closed=row["closed"], review=row["review"]["state"],
                integration=integration["state"], incoming=labels.label("revision", integration["incoming"]),
                admitted=admitted, baseReplaced=row["baseReplaced"], seats=seats, actions=actions, gaps=sorted(gaps))


def _listed(view, closed):
    """Every open round, then the eight that closed last."""
    opened = [row for row in view["rounds"] if not row["closed"]]
    history = [row for row in view["rounds"] if row["closed"]]
    history.sort(key=lambda r: max(closed[p["assignment"]].seq for p in r["seats"]), reverse=True)
    require(len(opened) <= 64)
    return opened + history[:8]


def writer_inputs(journal: rules.Journal):
    """Limit receipt lookups to listed rounds. Check all current bases after retiring old owners."""
    cut, _, closed, *_ = _owned(journal)
    rows = _listed(rules.evaluate(cut, rules.Writer("", "", problem="writer-unavailable"), 0), closed)
    seats = {p["assignment"] for row in rows for p in row["seats"]}
    return rules.candidates([e for e in cut.events if e.member in seats]), rules.open_bases(cut)


def board(journal: rules.Journal, writer: rules.Writer, *, scope, epoch, version, checked, expires):
    """Evaluate the existing policy at a single cut and validate the complete wire candidate."""
    cut, owners, closed, boundaries, reporters = _owned(journal)
    labels = Labels(scope, epoch)
    gaps = {"journal-paused"} if journal.paused else set()
    writer_pin = None
    if writer.problem:
        require(writer.problem in ("writer-moved", "writer-unavailable"))
        gaps.add(writer.problem)
        writer = rules.Writer("", "", problem=writer.problem)
    else:
        control = full_sha(writer.control) if writer.control is not None else None
        writer_pin = labels.opaque("writer", full_sha(writer.line), full_sha(writer.journal), control)
        require(len({r.incoming for r in writer.results}) == len(writer.results))
    view = rules.evaluate(cut, writer, checked)
    require(view["policy"] == wire.POLICY)
    rows = [_round(r, labels, owners, boundaries, reporters) for r in _listed(view, closed)]
    for row in rows:
        gaps.update(row["gaps"])
    result = dict(schema=wire.SCHEMA, policy=view["policy"], scope=scope, epoch=epoch, version=version,
                  checkedAtMs=checked, expiresAtMs=expires, state="partial" if gaps else "complete",
                  workPin=labels.opaque("work", journal.repository, journal.head, journal.seq), writerPin=writer_pin,
                  rounds=rows, gaps=sorted(gaps), limits=dict.fromkeys(("readiness", "approval", "clients", "watcher"), "unknown"))
    wire.encode(result)
    return result
