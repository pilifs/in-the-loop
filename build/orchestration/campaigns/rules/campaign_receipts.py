"""Reduce confirmed CAM-02 histories into the transitions CAM-04 can observe."""
from factory.base.refs import key
from factory.rules.campaigns import require

# The transport can lose a reply even though the recipient read the offer.
NEXT = {
    "pending": {"attempting", "withdrawn"},
    "attempting": {"accepted", "unknown", "read", "withdrawn"},
    "unknown": {"read", "withdrawn"},
    "accepted": {"read", "withdrawn"},
    "read": {"acknowledged"},
}
SENT = {"accepted", "read", "acknowledged"}
READ = {"read", "acknowledged"}


def position(row):
    return dict(ref=row["ref"], seq=row["seq"])


def transitions(batch, members):
    """Preserve every observation. Derive the same ordered prefix regardless of poll frequency."""
    require(len(members) == 2 and {m["role"] for m in members} == {"worker", "reviewer"}
            and len({m["owner"] for m in members}) == 2, "need both distinct recipients")
    merged = sorted(((row, m["role"]) for m in members for row in m["events"]), key=lambda p: p[0]["seq"])
    events, status, seen, sources = [], {}, {batch["ref"]}, [position(batch)]
    active, handoff, prior = False, False, batch["seq"]

    def add(action, after=None):
        events.append(dict(action=action, status=after, sources=sources.copy()))

    for row, role in merged:
        require(row["seq"] > prior and row["ref"] not in seen, "duplicate or unordered receipt")
        seen.add(row["ref"])
        prior = row["seq"]
        if row.get("rejected"):
            continue
        sources.append(position(row))
        state = row["state"]
        if state == "pending":
            require(status.get(role) in (None, "withdrawn"), "replacement without withdrawal")
            status[role] = state
        elif row["kind"] == "delivery":
            require(state in NEXT.get(status.get(role), ()), "missing or reordered delivery receipt")
            status[role] = state
        else:
            require(status.get(role) in READ, "work before the recipient read")
            if role == "worker" and row["kind"] == "activity":
                if state in ("working", "testing"):
                    active = True
                if state == "handoff":
                    # An exact final report itself proves the worker did work.
                    active = handoff = True
        states = set(status.values())
        last = events[-1]["status"] if events else "assigned"
        if "unknown" in states and last in ("assigned", "sent"):
            add("delivery", "unknown")
        if len(status) == 2 and states <= SENT and last in ("assigned", "unknown"):
            add("delivery", "sent")
        if len(status) == 2 and states <= READ:
            if events[-1]["status"] == "sent":
                add("delivery", "received")
            if active and events[-1]["status"] == "received":
                add("activity", "active")
            if handoff and events[-1]["status"] == "active":
                add("activity", "in-review")
    # Only a final confirmed withdrawal of BOTH unread commands retires
    # the delivery. A single withdrawal can still be followed by a retry.
    if len(status) == 2 and set(status.values()) == {"withdrawn"} and not any(m.get("member") for m in members):
        add("withdrawn")
    return events


def cessation(members, closed):
    """Reading or joining requires a close. An unread command also requires a withdrawal."""
    require(len(members) == 2 and len({m["owner"] for m in members}) == 2, "need both members")
    proofs = []
    for member in members:
        if member["read"] or member.get("member"):
            if member["owner"] not in closed:
                return []
            proofs.append(position(closed[member["owner"]]))
        if not member["read"]:
            if member["delivery"] != "withdrawn":
                return []
            row = next(e for e in reversed(member["events"]) if e["kind"] == "delivery")
            require(row["state"] == "withdrawn", "missing withdrawal receipt")
            proofs.append(position(row))
    return sorted(proofs, key=lambda p: p["seq"])


def pending(work, version, transitions, history):
    """An interrupted write can append a suffix only. Never skip over a missing source."""
    actual = [e for e in history if e.get("item") == work["item"]
              and e["action"] in ("delivery", "activity", "withdrawn")]
    steps = []
    for change in transitions:
        fields = dict(item=work["item"], task=work["task"], observed=change["sources"], taskVersion=version)
        if change["status"]:
            fields["status"] = change["status"]
        reason = key(["campaign-receipt/v1", work, change["action"], fields])
        steps.append(dict(fields, action=change["action"], reason=reason))
    require(len(actual) <= len(steps) and all(all(e.get(k) == v for k, v in step.items())
            for e, step in zip(actual, steps)), "recorded queue progress differs from source history")
    return steps[len(actual):]


def acceptance(history, branch, expected, review):
    """Link the current CAM-04 receipt to the checked child and the actual CAM-03 branch decision."""
    require(expected["review"] == review["id"] and expected["revision"] == review["revision"]
            and review["positive"] is True, "wrong accepted review or revision")
    accepted = next((e for e in reversed(history) if e["action"] == "advance"
                     and e["receipt"] == key(expected)), None)
    require(accepted and accepted["local"] == expected and key(accepted["checks"]) == expected["checks"]
            and accepted["checks"]["result"] == "passed", "missing checked integration receipt")
    trial = next((e for e in history if e["id"] == accepted["trial"] and e["action"] == "trial"), None)
    require(trial and trial["review"] == review["id"] and trial["source"] == expected["revision"]
            and trial["result"] == "passed" and trial["candidate"] == accepted["after"]
            and trial["checks"] == accepted["checks"] and trial["branch"] == accepted["branch"],
            "missing matching trial")
    require(any(e["previous"] == accepted["branch"] and e["head"] == accepted["after"]
                and e["evidence"] == key(accepted["accepted"]) for e in branch["history"]),
            "missing matching branch decision")
    return accepted
