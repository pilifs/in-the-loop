"""Who holds a campaign's seats, and what they still owe from ordinary work. Reads the campaign's journal and changes nothing."""
from __future__ import annotations

from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import campaign_roster as settlement, campaigns as rules
from factory.rules.pair_dispatch import decode
from factory.services.pair_dispatch import slot


def rounds(work, **keys):
    """The rounds that campaigns opened for their own participants, by assignment and in the journal's order."""
    return {row["event"]["data"]["member"]: row["event"]["data"] for row in work.events(kind="CampaignRound", **keys)}


class History:
    """Every assignment, and each close that the session of that assignment recorded itself."""
    def __init__(self, work):
        self.known, self.latest, self.editing, last = {}, {}, {}, {}
        for row in work.events(kind="PairAssigned"):
            event, data = row["event"], row["event"]["data"]
            self.latest[data["seat"]] = self.known[event["id"]] = event
            if data["role"] in pairing.EDITORS:
                self.editing.setdefault((data["team"], data["round"]), {})[data["seat"]] = event
        for row in work.events(kind="PairHandoff"):
            last[row["event"]["data"]["member"]] = row["seq"], row["event"]
        # Somebody may have joined and closed between the two readings. Whoever decides on this compares the journal's head again.
        self.closed = {ref: seq for ref, (seq, end) in last.items() if ref in self.known and end["id"] == key(["closed", ref])
                       and end["data"]["state"] == "closed" and end["inputs"] == [ref] and end["actor"] == self.known[ref]["actor"]}

    def pair(self, team, round_):
        """Both editors of a round by seat, or nothing if the records don't show exactly one of each."""
        editors = self.editing.get((team, round_), {})
        return editors if sorted(e["data"]["role"] for e in editors.values()) == sorted(pairing.EDITORS) else {}

    def finished(self, team, round_, people, owner, *, after=0):
        """Whether all these PEOPLE took the round with the same session and role, and both partners closed it. The recipient
        itself, OWNER, did that AFTER this place in the journal."""
        editors = self.pair(team, round_)
        took = {name: (rules.owner(e["actor"]), e["data"]["role"]) for name, e in editors.items()}
        return (people.items() <= took.items() and all(e["id"] in self.closed for e in editors.values())
                and any(took[name][0] == owner and self.closed[editors[name]["id"]] > after for name in people))


def _message(work, history, event):
    """What the message asked for, and whether its recipient has gone on to another assignment since it was signed. The journal
    has only its digest, the signed text is in the dispatcher's private store."""
    data = event["data"]
    try:
        message = decode(work.messages.read(data["manifest"]))
        [seat] = [s for s in message["recipients"] if s["delivery"] == event["id"]]
        rules.require(seat["owner"] == data["owner"] and data["batch"] == key(["approval", message["draft"], data["manifest"]]), "another message")
        return settlement.asked(message, event["id"]), history.latest[seat["name"]]["id"] != seat["assignment"]
    except (Problem, AttributeError, KeyError, TypeError, ValueError, OSError):
        return None, False  # Whoever can't read it can't call it done either.


def _opened(work, event):
    """The place in the journal where this recipient read the message, or None if the record doesn't fit."""
    ref = event["id"]
    row = work.show(key(["receipt", ref, "read"]))
    read = row["event"] if row else {}
    return row["seq"] if (read and read["kind"] == "DispatchReceipt" and read["inputs"] == [ref] and read["data"] == dict(delivery=ref, result="read")
                          and rules.owner(read["actor"]) == event["data"]["owner"]) else None


def _cancelled(work, event):
    return work.value(slot(work.show(event["data"]["batch"])["event"]["data"]["draft"]))[0] == "cancelled"


def outstanding(work, history, owners, *, since=0):
    """The ordinary messages that still bind one of these sessions, as (delivery, session, why). SINCE is a place in the journal
    up to which they were already settled."""
    found = []
    for row in work.events(kind="DispatchDelivery", after=since):
        event, state = row["event"], row["command"]["state"]
        owner = event["data"]["owner"]
        if owner not in owners:
            continue
        request, lapsed = _message(work, history, event)
        unread = state in settlement.UNREAD
        # Opening a message checks in the same step that it isn't cancelled and that its recipient still has the assignment it
        # was signed for. Neither ever comes back, so after either one nobody can open it.
        since_read = 0 if unread else _opened(work, event)
        why = settlement.owed(state, request=request, void=lapsed or unread and _cancelled(work, event),
                              finished=bool(request) and since_read is not None and history.finished(*request[1:], owner, after=since_read))
        if why:
            found.append((event["id"], owner, why))
    return found


def observe(work, state, *, since=0):
    """Compare the journal with the admitted roster, in both directions. A window title or a stopped flag proves nothing.

    Returns who has a round of this campaign open, and what no longer fits as (team, why). The team is None if it concerns the
    campaign as a whole. SINCE is the place of the admission, which settled everything before it."""
    teams, changed, open_ = state["retained"], [], {}
    if not teams:
        return open_, changed

    def fits(condition, team, why):
        if not condition:
            changed.append((team, why))
        return condition

    history, own = History(work), rounds(work, campaign=state["campaign"])
    members = {m["seat"]: m for m in state["members"] if m["team"] in teams}
    # Each value belongs to the team that relies on it. Two regrouped teams can rely on the same earlier round.
    expected = {("pairs/session/" + state["manager"], None): None, ("dispatch/standing/entry/" + state["parent"], None): None}
    owners, prior = {state["manager"]: None}, {}
    for name, m in members.items():
        team, ref = m["team"], m["assignment"]
        original, latest = history.known.get(ref), history.latest.get(name)
        # Work that an earlier session of this seat took on may still be open.
        owners.update({rules.owner(e["actor"]): team for e in history.known.values() if e["data"]["seat"] == name})
        owners[m["owner"]] = team
        if not fits(original and original["data"]["seat"] == name and rules.owner(original["actor"]) == m["owner"]
                    and all(m[k] == original["data"].get(k) for k in ("role", "workspace", "folder")), team,
                    f"{name}: changed assignment or workspace"):
            continue
        prior.setdefault((original["data"]["team"], original["data"]["round"]), set()).add(team)
        if latest["id"] != ref:  # Since then only rounds of this campaign, with the same owner, workspace and team.
            fits(latest["id"] in own and latest["actor"] == original["actor"]
                 and all(m[k] == latest["data"].get(k) for k in ("role", "team", "workspace", "folder")), team,
                 f"{name}: changed assignment or workspace")
            if latest["id"] not in history.closed:
                open_[name] = latest["id"]
        session = "pairs/session/" + m["owner"]
        fields = {pairing.active(name): open_.get(name), "pairs/owner/" + name: session, session: name,
                  "pairs/home/" + name: m["folder"], "pairs/workspace/" + m["workspace"]: name}
        if name not in open_:  # In an open round its owner reconciles an interrupted move. The others go on.
            fields["pairs/moving/" + name] = None
        expected.update({(field, team): value for field, value in fields.items()})
    # An open partner can keep the round busy even after the first seat closed.
    for seat, event in history.latest.items():
        data = event["data"]
        for team in {data["team"]} & {*teams} or prior.get((data["team"], data["round"]), ()):
            expected.setdefault((pairing.active(seat), team), None)
    # Standing dispatch reserved the original editor IDs, before any regrouping. What an editor did later doesn't close that round.
    sources = [({n: m["assignment"] for n, m in members.items() if m["team"] == t}, t) for t in teams]
    for previous, relying in prior.items():
        editors = history.pair(*previous)
        for team in sorted(relying):
            fits(editors, team, "/".join(previous) + ": ambiguous previous pair")
            for name, event in editors.items():
                fits(event["id"] in history.closed, team, f"{name}: no confirmed close of " + "/".join(previous))
            sources.append(({name: event["id"] for name, event in editors.items()}, team))
    expected.update({("dispatch/standing/start/" + key(source), team): None for source, team in sources})
    # Approval can outlive a round. The admission settled the members' earlier messages, a later manager may have others.
    for delivery, owner, why in outstanding(work, history, owners, since=since):
        seat = next((m["seat"] for m in members.values() if m["owner"] == owner), owner[:12])
        fits(False, owners[owner], f"{seat} {why}. An outstanding ordinary offer: {delivery[:12]}")
    current = {row["name"]: row for row in pairing.values(work, *sorted({name for name, _ in expected}))}
    for (name, team), value in expected.items():
        if fits(current[name]["value"] == value, team, f"{name}: assignment, owner, workspace or standing reservation changed"):
            if name.startswith("pairs/active/"):
                fits(current[name]["generation"] > 0, team, f"{name}: missing assignment history")
    return open_, changed
