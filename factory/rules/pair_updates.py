"""One current observation per open editor round, from the same facts as the desk."""
from dataclasses import replace

from factory.base.refs import full_sha, key
from factory.rules import pairs

ORDER = ("check", "blocked", "included", "reviewed", "handoff", "active")


def prepare(journal: pairs.Journal) -> pairs.Journal:
    """Select open editor rounds and retire predecessor reports before looking up receipts.

    A replacement changes bindings without appending an event. A closed seat
    can already be in another round, so only its close identifies its last owner.
    """
    def require(ok):
        if not ok:
            raise ValueError("inconsistent pair assignments")

    require(not journal.problem and journal.repository and journal.head and type(journal.seq) is int and journal.seq >= 0)
    assignments, closed = {}, {}
    previous = 0
    for e in journal.events:
        require(previous < e.seq <= journal.seq and e.member not in closed)
        previous = e.seq
        if e.kind == "PairAssigned":
            require(e.id == e.member and e.member not in assignments)
            assignments[e.member] = e
        require(e.member in assignments)
        if e.kind == "PairHandoff" and e.state == "closed":
            closed[e.member] = e.actor

    bindings = {b.member: b for b in journal.bindings}
    require(len(bindings) == len(journal.bindings) and bindings.keys() <= assignments.keys())
    owners, live = {}, set()
    last = pairs.progress(journal.events)
    for member, b in bindings.items():
        assigned = assignments[member]
        if b.active:
            require(assigned.seat not in live and member not in closed)
            live.add(assigned.seat)
            if b.owner and b.generation > 0 and (member in last or assigned.actor == b.owner):
                owners[member] = b.owner
            else:
                # In particular, a silent replacement has no fresh assignment event.
                bindings[member] = replace(b, owner="")
        elif closed.get(member):
            owners[member] = closed[member]

    editors = {m: (a.team, a.round) for m, a in assignments.items() if a.role in ("worker", "reviewer")}
    opened = {group for m, group in editors.items() if m not in closed or m not in bindings}
    keep = {m for m, group in editors.items() if group in opened}
    events = []
    for e in journal.events:
        if e.member not in keep:
            continue
        if e.kind == "PairHandoff" and e.state != "closed" and e.actor != owners.get(e.member):
            # Preserve the barrier. Removing this event could revive an earlier handoff or review.
            e = replace(e, state="unknown", phase="", revision="", base="", report=False)
        events.append(e)
    return replace(journal, events=tuple(events), bindings=tuple(b for m, b in bindings.items() if m in keep))


def writer_inputs(cut):
    # A reviewer can still need the closing worker's range. The desk checks
    # bases for active workers only, since only they can make a move.
    closed = {b.member for b in cut.bindings if not b.active}
    bases = set(pairs.open_bases(cut))
    bases.update(h.base for h in pairs.handoffs(cut.events) if h.member in closed and h.base)
    return pairs.candidates(cut.events), sorted(bases)


def other_bases(seats, handoff, events):
    """A review of the same head from a different base never fills a gap in coverage."""
    target = (handoff.phase, handoff.base, handoff.revision)
    since = pairs.review_after((e for e in events if e.state != "closed"), handoff.member, target)
    bases = set()
    for person in seats:
        scope = pairs.scope(person, "reviewed")
        if person["role"] == "reviewer" and scope and person["progress"]["seq"] > since:
            phase, base, rev = scope
            if phase == handoff.phase and rev == handoff.revision and base != handoff.base:
                bases.add(base)
    return sorted(bases)


def notice(row, cut, writer, bindings, last, invalid):
    seats = row["seats"]
    active = [p for p in seats if p["active"]]
    uncertain = [p["seat"] for p in seats if p["active"] is None]
    workers = [p for p in active if p["role"] == "worker"] or [p for p in seats if p["role"] == "worker"]
    worker = workers[0] if len(workers) == 1 else None
    report = worker and last.get(worker["assignment"])
    handoff = report and report.state == "handoff"
    blockers = [p["seat"] for p in active if p["current"]
                and (p["progress"] or {}).get("state") in ("blocked", "incomplete")]
    blocker = ", ".join(blockers) + " reported blocked or incomplete work." if blockers else ""
    scope = dict(phase=report.phase, base=report.base, revision=report.revision) if handoff else None
    review = row["review"]["state"]
    different = []

    def show(kind, text, integration=None):
        owners = []
        for person in active:
            b = bindings[person["assignment"]]
            owners.append((b.member, b.owner, b.generation, b.active_generation))
        message = " ".join(filter(None, (blocker, text)))
        if different:
            message += " Review reported from a different base."
        version = key([row["subject"], owners, scope, kind, message, integration, different])
        return dict(team=row["team"], round=row["round"], open=[p["seat"] for p in active],
                    uncertain=uncertain, kind=kind, message=message, material=version,
                    handoff=scope, review=review, otherReviewBases=different, integration=integration)

    if cut.paused:
        return show("check", "Work journal paused.")
    if uncertain or set(row["problems"]) - {"writer-conflict", "writer-unknown", "writer-base-unknown"}:
        return show("check", "Check assignment, ownership or report evidence.")
    if any(p["moving"] for p in active):
        return show("blocked" if blockers else "active", "Workspace move in progress.")
    if not handoff:
        if blockers:
            return show("blocked", "")
        if not worker:
            return show("check", "Check who owns the handoff.")
        if not worker["active"]:
            return show("check", "Worker closed without a current handoff.")
        progress = [report.state, report.phase, report.revision[:12]] if report else ["assigned"]
        return show("active", " ".join(filter(None, [worker["seat"], *progress])) + ".")

    result = row["integration"]
    base, rev = report.base, report.revision
    if not (report.report and report.phase and rev and base and result["incoming"] == rev):
        return show("check", "Check the current handoff.")
    full_sha(base)
    label = full_sha(rev)[:12]
    if base == rev:
        return show("check", f"{label} has no change from its base.", "no-change")
    if base in writer.replaced_bases or row["baseReplaced"]:
        return show("check", f"{label} is based on replaced history.")
    if base in writer.unknown_bases or (base, rev) in invalid:
        return show("check", f"The base of {label} could not be verified.")
    state = result["state"]
    if writer.problem or state not in (*pairs.INCLUDED, "outside"):
        return show("check", f"Inclusion of {label} could not be verified.")
    different = other_bases(active, report, cut.events)
    if state in pairs.INCLUDED:
        detail = {"accepted": "", "satisfied": " It was already included.",
                  "indirect": " Inclusion is indirect."}[state]
        return show("blocked" if blockers else "included", f"{label} is on the line.{detail}", state)
    if review == "observed-match":
        return show("reviewed", f"Matching review reported for {label}. Still outside the line.", state)
    return show("blocked" if blockers else "handoff",
                f'{worker["seat"]} handed over {label}. Still outside the line.', state)


def board(cut, writer, now_ms, invalid=()):
    """Project a prepared journal. A problem never falls back to an earlier success."""
    if not writer.problem:
        full_sha(writer.line)
        full_sha(writer.journal)
        if len({r.incoming for r in writer.results}) != len(writer.results):
            raise ValueError("contradictory writer results")
    view = pairs.evaluate(cut, writer, now_ms)
    bindings = {b.member: b for b in cut.bindings}
    last = pairs.progress(cut.events)
    rows = [notice(row, cut, writer, bindings, last, invalid) for row in view["rounds"] if not row["closed"]]
    rows.sort(key=lambda r: (ORDER.index(r["kind"]), r["team"], r["round"]))
    problems = [p for p in (writer.problem, "journal-paused" if cut.paused else "") if p]
    return dict(schema="factory.pairs.updates/v1", observedAt=now_ms, cut=view["cut"], problems=problems, updates=rows)
