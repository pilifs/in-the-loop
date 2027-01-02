"""Recipient-sized status from a scoped Q157 observation. No note text or judgments of activity."""
from factory.base.refs import key
from factory.rules import pair_mailbox, pair_updates, pairs, review_continuity


def closed_review(cut, worker, people):
    """A closed review remains evidence for finish, never an active review or a verdict."""
    reviewers = [p for p in people if p["role"] == "reviewer"]
    if len(reviewers) != 1 or reviewers[0]["active"] is not False:
        return None
    peer = reviewers[0]
    member = peer["assignment"]
    review = pairs.progress(cut.events).get(member)
    close = next((e for e in cut.events if e.member == member and e.state == "closed"), None)
    target = pairs.scope(worker, "handoff")
    if (target and target[1] != target[2] and close and close.id == key(["closed", member])
            and review and review.report and review.state == "reviewed" and review.actor == close.actor
            and (review.phase, review.base, review.revision) == target
            and review.seq > pairs.review_after(cut.events, worker["assignment"], target)):
        return peer["seat"]


def describe(recipient, cut, writer, issues):
    """Return the public fields, a watch version without ages or duplicate reports, and gaps."""
    selected = pair_mailbox.round_state(recipient, cut, writer)
    if selected.status == "unavailable":
        return None, "", ["round-binding"]
    prepared = pair_updates.prepare(cut)
    row, = pairs.evaluate(prepared, writer, 0)["rounds"]
    peers = {item.identity: item for item in selected.items if item.kind == "partner"}
    people = row["seats"]
    me, = [person for person in people if person["assignment"] == recipient.assignment]
    partners = []
    for person in people:
        identity = person["assignment"]
        if identity not in peers:
            continue
        item = peers[identity]
        partners.append(dict(seat=person["seat"], role=person["role"], assignment=identity,
                             generation=person["generation"], active=person["active"], current=person["current"],
                             state=item.state, watch=item.watch or None, moving=bool(person["moving"]),
                             report=person["progress"] if person["current"] else None))

    gaps = list(row["problems"])
    workers = [p for p in people if p["role"] == "worker" and p["active"]]
    worker = workers[0] if len(workers) == 1 else None
    hand = worker["progress"] if worker and pairs.scope(worker, "handoff") else None
    review = row["review"]
    reviewers = [p for p in people if p["role"] == "reviewer" and p["active"]]
    due = [p["seat"] for p in reviewers if p["current"] and p["assignment"] not in review["matches"]]
    if not worker:
        if workers or not any(p["role"] == "worker" and p["active"] is False for p in people):
            gaps.append("worker-unconfirmed")
    elif worker["current"] and not hand and (worker["progress"] or {}).get("state") == "handoff":
        gaps.append("incomplete-handoff")
    closed = hand and not reviewers and closed_review(prepared, worker, people)
    if hand and not reviewers and not closed:
        gaps.append("reviewer-unconfirmed")
    if selected.status == "partial" and not gaps and (not closed or writer.problem):
        gaps.append("round-incomplete")
    range_issue = hand and issues.get((hand["base"], hand["revision"]))
    if range_issue:
        gaps.append("range-" + range_issue)
    summary = review_continuity.summary(row)
    if closed:
        review = dict(review, state="closed-match", closedReviewer=closed)
        summary = (f"{closed} closed after reporting a matching review. The report still counts for finish. "
                   "Closure alone does not approve a landing.")
    elif hand and not reviewers:
        summary = "No matching final review could be confirmed. Leave the handoff open for the desk."
    if "move" in gaps:
        summary = "A partner is moving workspaces. Recheck before acting on this report."
    if not workers and not summary and not gaps:
        summary = "The worker closed. Check your own remaining obligations."
    if range_issue:
        summary = "Verify the exact handoff range with the worker before review."
    if not worker or not worker["current"] or gaps or closed:
        next_seats = []
    elif not hand or row["baseReplaced"]:
        next_seats = [worker["seat"]]
    elif row["integration"]["state"] in pairs.INCLUDED:
        next_seats = []
    else:
        next_seats = due

    # Only changes relevant to this recipient are wakeups. The journal head
    # and report event IDs remain evidence, not reasons to wake a second time.
    material = key([row["material"], [(p["assignment"], p["watch"]) for p in partners], range_issue])
    result = dict(partners=partners, handoff=hand, review=review, baseReplaced=row["baseReplaced"],
                  integration=row["integration"], summary=summary, next=next_seats,
                  evidence=dict(head=cut.head, seq=cut.seq, line=writer.line or None,
                                writer=writer.journal or None, control=writer.control))
    attention = bool(hand and (me["seat"] in next_seats or me["role"] == "worker"
                              and review["state"] in ("partial", "observed-match"))) or any(
        p["state"] in ("blocked", "incomplete", "closed") or p["watch"] for p in partners)
    result["attention"] = attention
    return result, material, sorted(set(gaps))
