"""Recipient-sized status from a scoped Q157 observation. No note text or judgments of activity."""
from factory.base.refs import key
from factory.rules import pair_mailbox, pair_updates, pairs, review_continuity


def describe(recipient, cut, writer, issues):
    """Return the public fields, a watch version without ages or duplicate reports, and gaps."""
    selected = pair_mailbox.round_state(recipient, cut, writer)
    if selected.status == "unavailable":
        return None, "", ["round-binding"]
    row, = pairs.evaluate(pair_updates.prepare(cut), writer, 0)["rounds"]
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
    if hand and not reviewers:
        gaps.append("reviewer-unconfirmed")
    if selected.status == "partial" and not gaps:
        gaps.append("round-incomplete")
    range_issue = hand and issues.get((hand["base"], hand["revision"]))
    if range_issue:
        gaps.append("range-" + range_issue)
    summary = review_continuity.summary(row)
    if "move" in gaps:
        summary = "A partner is moving workspaces. Recheck before acting on this report."
    if not workers and not summary and not gaps:
        summary = "The worker closed. Check your own remaining obligations."
    if range_issue:
        summary = "Verify the exact handoff range with the worker before review."
    if not worker or not worker["current"] or gaps:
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
