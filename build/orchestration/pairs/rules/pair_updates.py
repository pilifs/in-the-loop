"""One current observation per open editor round, from the same facts as the desk."""
from dataclasses import replace

from factory.base.refs import full_sha, key
from factory.rules import pairs, review_continuity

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
    for member, b in bindings.items():
        assigned = assignments[member]
        if b.active:
            require(assigned.seat not in live and member not in closed)
            live.add(assigned.seat)
            if b.owner and b.generation > 0:
                owners[member] = b.owner
            else:
                bindings[member] = replace(b, owner="")
        elif closed.get(member):
            owners[member] = closed[member]

    editors = {m: (a.team, a.round) for m, a in assignments.items() if a.role in ("worker", "reviewer")}
    opened = {group for m, group in editors.items() if m not in closed or m not in bindings}
    # Support seats can report a blocker, but cannot open a round by themselves.
    keep = {m for m, a in assignments.items() if (a.team, a.round) in opened}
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


def location(revision, state):
    if state == "outside":
        return f"{revision[:12]} is outside the line."
    detail = {"accepted": "", "satisfied": " It was already included.",
              "indirect": " Inclusion is indirect."}[state]
    return f"{revision[:12]} is on the line.{detail}"


def earlier_handoff(seats, last, writer, issues):
    """Only the latest worker can leave a handoff for a successor. Resuming retires it."""
    workers = [p for p in seats if p["role"] == "worker"]  # Assignment order.
    if len(workers) < 2 or not workers[-1]["active"] or workers[-2]["cleanup"] != "closed":
        return None
    seat = workers[-2]
    hand = last.get(seat["assignment"])
    if not hand or hand.state != "handoff" or not hand.revision or hand.revision == hand.base:
        return None
    if hand.base in writer.replaced_bases or issues.get((hand.base, hand.revision)) == "unrelated":
        return None
    state = next((r.state for r in writer.results if r.incoming == hand.revision), None)
    if state in (*pairs.INCLUDED, "outside"):
        return dict(seat=seat["seat"], revision=hand.revision, integration=state)


def notice(row, cut, writer, owners, last, silent, issues, now_ms=None):
    seats = [p for p in row["seats"] if p["role"] in ("worker", "reviewer")]
    active = [p for p in seats if p["active"]]
    uncertain = [p["seat"] for p in seats if p["active"] is None]
    workers = [p for p in active if p["role"] == "worker"] or [p for p in seats if p["role"] == "worker"]
    worker = workers[0] if len(workers) == 1 else None
    report = worker and last.get(worker["assignment"])
    handoff = report and report.state == "handoff"
    blockers = [p for p in row["seats"] if p["active"] and p["current"]
                and (p["progress"] or {}).get("state") in ("blocked", "incomplete")]
    scope = dict(phase=report.phase, base=report.base, revision=report.revision) if handoff else None
    review = row["review"]["state"]
    different = []
    earlier = None

    def show(kind, text, integration=None):
        # Never import a later assignment's generations through a closed seat.
        identities = [(p["assignment"], owners.get(p["assignment"]) if p["active"] is not False else "closed")
                      for p in seats]
        unrelated = handoff and issues.get((report.base, report.revision)) == "unrelated"
        explain = not (cut.paused or unrelated or kind in ("included", "reviewed") or integration in pairs.INCLUDED)
        detailed = explain and handoff and worker["active"] and pairs.scope(worker, "handoff") and not row["baseReplaced"]
        blocker = " ".join(f"{p['seat']} reported {p['progress']['state']}." for p in blockers
                           if not detailed or p["role"] != "reviewer")
        message = " ".join(filter(None, (blocker, text)))
        if different:
            message += " Review reported from a different base."
        material = [row["subject"], identities, scope, kind, message, integration, different]
        if earlier:
            message += f' Earlier handoff ({earlier["seat"]}) · ' + location(earlier["revision"], earlier["integration"])
            material.append(earlier)
        if explain:
            # Reading a minute later must not wake a bounded watch.
            detail = review_continuity.summary(row)
            if detail:
                material.append(detail)
                message = " ".join(filter(None, (message, review_continuity.summary(row, now_ms))))
        return dict(team=row["team"], round=row["round"], open=[p["seat"] for p in active],
                    uncertain=uncertain, kind=kind, message=message, material=key(material),
                    handoff=scope, review=review, otherReviewBases=different, integration=integration,
                    **({"earlierHandoff": earlier} if earlier else {}))

    if cut.paused:
        return show("check", "Work journal paused.")
    if uncertain or set(row["problems"]) - {"writer-conflict", "writer-unknown", "writer-base-unknown"}:
        return show("check", "Check assignment, ownership or report evidence.")
    if any(p["assignment"] in silent for p in active):
        return show("check", "The new owner has not reported yet.")
    if any(a["reason"] == "check-move" for a in row["actions"]):
        return show("check", "Check the pending workspace move.")
    if not worker:
        return show("check", "Check who owns the handoff.")
    if not worker["active"] and not handoff:
        return show("check", "Worker closed without a current handoff.")
    moving = any(p["moving"] for p in active)
    if not handoff:
        # A new worker has no handoff yet. Never revive one after that worker
        # has already superseded it, even if work on the new revision resumed.
        if not any(e["assignment"] == worker["assignment"] and e.get("state") == "handoff" for e in row["history"]):
            earlier = earlier_handoff(seats, last, writer, issues)
        if moving or blockers:
            return show("blocked" if blockers else "active", "Workspace move in progress." if moving else "")
        progress = [report.state, report.phase, report.revision[:12]] if report else ["assigned"]
        return show("active", " ".join(filter(None, [worker["seat"], *progress])) + ".")

    result = row["integration"]
    base, rev = report.base, report.revision
    progress = worker["progress"] or {}
    if not (rev and result["incoming"] == rev and progress.get("state") == "handoff"
            and all(progress.get(k, "") == v for k, v in scope.items())):
        return show("check", "Check the current handoff.")
    if base:
        full_sha(base)
    label = full_sha(rev)[:12]
    if base == rev:
        return show("check", f"{label} has no change from its base.", "no-change")
    if writer.problem:
        return show("check", f"Inclusion of {label} could not be verified.")
    if base in writer.replaced_bases or row["baseReplaced"]:
        return show("check", f"{label} is based on replaced history.")
    state = result["state"]
    if state == "conflict":
        return show("check", f"Writer evidence conflicts for {label}.", state)
    if state not in (*pairs.INCLUDED, "outside"):
        return show("check", f"Inclusion of {label} could not be verified.")
    checks = {a["reason"] for a in row["actions"]}
    if checks & {"check-binding", "check-holding"} or ("check-writer" in checks and "writer-base-unknown" not in row["problems"]):
        return show("check", f"Recheck ownership or inclusion of {label}.")
    problem = issues.get((base, rev))
    if problem == "unrelated":
        return show("check", f"The handoff base does not match {label}.")
    # The writer can place the head independently of review scope. For a
    # closed worker the terminal checks the retained base itself.
    if not base or problem or base in writer.unknown_bases or (worker["active"] and row["baseReplaced"] is None):
        return show("check", location(rev, state) + " The handoff base could not be verified.", state)
    if not report.report or not report.phase or review == "no-current-handoff":
        return show("check", location(rev, state) + " No current handoff for review.", state)
    if moving:
        return show("blocked" if blockers else "active", "Workspace move in progress.")
    different = other_bases(active, report, cut.events)
    if state in pairs.INCLUDED:
        detail = " Review still open." if review in ("unmatched", "partial") else ""
        return show("blocked" if blockers else "included", location(rev, state) + detail, state)
    if review == "observed-match":
        return show("blocked" if blockers else "reviewed", f"Matching review reported for {label}. Still outside the line.", state)
    return show("blocked" if blockers else "handoff",
                f'{worker["seat"]} handed over {label}. Still outside the line.', state)


def editor(person):
    """Work and binding facts for a bounded watch, without session or report identifiers."""
    progress = person["progress"] or {}
    fields = ("seat", "role", "assignment", "generation", "activeGeneration", "current", "report")
    return {**{k: person[k] for k in fields}, "state": progress.get("state", "assigned"),
            **{k: progress[k] for k in ("phase", "base", "revision") if k in progress}}


def board(cut, writer, now_ms, issues=None, *, with_editors=False):
    """Project a prepared journal. A problem never falls back to an earlier success."""
    if writer.problem:
        writer = pairs.Writer("", "", problem=writer.problem)
    else:
        full_sha(writer.line)
        full_sha(writer.journal)
        if len({r.incoming for r in writer.results}) != len(writer.results):
            raise ValueError("contradictory writer results")
    view = pairs.evaluate(cut, writer, now_ms)
    owners = {b.member: (b.owner, b.generation, b.active_generation) for b in cut.bindings}
    last = pairs.progress(cut.events)
    # Keep the confirmed assignment visible. An eventless replacement still
    # needs its own first report, even if the original owner never reported.
    silent = {e.id for e in cut.events if e.kind == "PairAssigned" and e.id not in last
              and e.id in owners and owners[e.id][0] != e.actor}
    rows = []
    for row in view["rounds"]:
        if row["closed"]:
            continue
        update = notice(row, cut, writer, owners, last, silent, issues or {}, now_ms)
        if with_editors:
            update["editors"] = [editor(p) for p in row["seats"]
                                 if p["role"] in ("worker", "reviewer") and p["active"] is not False]
        rows.append(update)
    rows.sort(key=lambda r: (ORDER.index(r["kind"]), r["team"], r["round"]))
    problems = [p for p in (writer.problem, "journal-paused" if cut.paused else "") if p]
    return dict(schema="factory.pairs.updates/v1", observedAt=now_ms, cut=view["cut"], problems=problems, updates=rows)
