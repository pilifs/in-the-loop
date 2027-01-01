"""Read only the named round after a handoff. No advice queues, report bodies or further writes."""
import re
import time

from factory.base import pairing
from factory.base.refs import key
from factory.rules import pairs
from factory.services import pair_evidence as evidence
from factory.services.pair_evidence import require, select


def latest(kind, **keys):
    return {"list": dict(keys=dict(kind=kind, **keys), newest=True, limit=1)}


def read(room, identity):
    """Verify immutable lists by their last event and read mutable bindings together.

    Other teams can advance the journal throughout. Do not reuse a read when
    the roster or progress changed or the exact handoff has been superseded.
    """
    hand = select(room.work.show(identity), "PairHandoff")
    require(hand.id == identity and hand.state == "handoff")
    worker = select(room.work.show(hand.member), "PairAssigned")
    require(worker.id == hand.member and worker.role == "worker")
    cut, line, now, _ = scoped(room, worker, hand=hand)
    return pairs.evaluate(cut, line, now)


def scoped(room, participant, *, hand=None, limit=None):
    """Read the participant's team and round. Validate the same immutable tails under one set of bindings."""
    work = room.work
    path = pairing.common_dir(room.root) / "itl/repository"
    repository = path.read_text().strip()
    require(re.fullmatch("[0-9a-f]{32}", repository))

    def events(kind, **keys):
        options = {"limit": limit + 1} if limit else {}
        result = [select(row, kind) for row in work.events(kind=kind, **keys, **options)]
        if limit and len(result) > limit:
            raise OverflowError("round history")
        return result

    assigned = events("PairAssigned", team=participant.team)
    members = [p for p in assigned if p.round == participant.round and p.role in pairing.EDITORS]
    require(participant in members and all(p.id == key(["assignment", p.seat, participant.team, p.round]) for p in members))

    # Include every report for the resumption and repeated-handoff rules. Only
    # the most recent explicit boundary is needed for the current watch.
    facts = list(members)
    queries = [latest("PairAssigned", team=participant.team)]
    heads = [assigned[-1].id]
    names = set()
    for p in members:
        reports = events("PairHandoff", member=p.id)
        require(all(r.member == p.id and r.seq > p.seq for r in reports))
        facts.extend(reports)
        if limit and len(facts) > limit:
            raise OverflowError("round history")
        queries.append(latest("PairHandoff", member=p.id))
        heads.append(reports[-1].id if reports else None)
        # A replacement who has not reported cannot inherit the outgoing
        # session's assignment evidence, even with an unchanged event sequence.
        names.update([pairing.active(p.seat), "pairs/owner/" + p.seat, "pairs/moving/" + p.seat,
                      (reports[-1] if reports else p).actor])
        if p.workspace:
            names.add("pairs/workspace/" + p.workspace)
    issues = {}
    if hand:
        require(hand in facts)
        line = evidence.writer(evidence.LocalAuthority(room.root), pairs.candidates(facts), [hand.base])
    elif pairs.handoffs(facts):
        from factory.services import pair_updates
        authority = evidence.LocalAuthority(room.root)
        line = evidence.writer(authority, pairs.candidates(facts), sorted({h.base for h in pairs.handoffs(facts) if h.base}))
        issues = pair_updates.range_problems(authority, pairs.Journal(repository, "", 0, tuple(facts)))
    else:
        line = pairs.Writer("", "")
    now = time.time_ns() // 1_000_000
    if not hand:
        # A new session can own the same assignment without a new report.
        # Discover its reverse key, then verify both directions in the
        # final observation. A moving owner must not supply the old report.
        for owner in pairing.values(work, *("pairs/owner/" + p.seat for p in members)):
            if owner["value"]:
                require(re.fullmatch(r"pairs/session/[0-9a-f]{64}", owner["value"]))
                names.add(owner["value"])
    queries.extend(latest("PairBoundary", member=p.id) for p in members)
    head, seq, answers = evidence.ask(work, [{"status": {}}, *queries, *({"value": k} for k in sorted(names))])
    status, *answers = answers
    require(status["events"] == seq and not status["paused"] and path.read_text().strip() == repository)
    for expected, answer in zip(heads, answers):
        require([r["event"]["id"] for r in answer["events"]] == ([expected] if expected else []))
    for p, answer in zip(members, answers[len(heads):]):
        if answer["events"]:
            boundary = select(answer["events"][0], "PairBoundary")
            require(boundary.member == p.id and boundary.seq > p.seq)
            facts.append(boundary)
    values = {r["name"]: r for r in answers[len(queries):]}
    require(values.keys() == names and all(type(r["generation"]) is int and r["generation"] >= 0
                                           for r in values.values()))
    bindings = []
    for p in members:
        active = values[pairing.active(p.seat)]
        owner = values["pairs/owner/" + p.seat]
        who = owner["value"]
        if (who not in names or values[who]["value"] != p.seat
                or p.workspace and values["pairs/workspace/" + p.workspace]["value"] != p.seat):
            who = ""
        current = active["value"] == p.id
        move = values["pairs/moving/" + p.seat]
        require(active["generation"] and not (hand and current and move["value"]))
        bindings.append(pairs.Binding(p.id, current, owner["generation"] if current else 0, who if current else "",
                                      moving=(move["value"] or "") if current else "",
                                      move_generation=move["generation"], active_generation=active["generation"]))
    facts.sort(key=lambda e: e.seq)
    require(facts[-1].seq <= seq and len({e.seq for e in facts}) == len(facts))
    cut = pairs.Journal(repository, head, seq, tuple(facts), tuple(bindings))
    return cut, line, now, issues
