"""Account for approved messages and for the actual first offers in a single window."""

from engine.python import itl_work as itl
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import blanket as policy
from factory.rules.pair_dispatch import decode, require
from factory.rules.standing import idle_seconds
from factory.services import dispatch_history as history
from factory.services import dispatch_close as closing
from factory.services.pair_dispatch import slot


def lock(ref, item):
    return "dispatch/blanket/" + key([ref, item])


def approvals(d, ref):
    for row in d.work.events(kind=policy.APPROVAL, grant=ref):
        e = row["event"]
        message = decode(d.vault.read(e["data"]["manifest"]))
        require(message["blanket"]["grant"] == ref and e["id"] == key(["approval", message["draft"], key(message)]),
                "inconsistent blanket decision")
        yield e["id"], message


def snapshot(work, requests):
    answers = []
    for start in range(0, len(requests), 128):
        answers += work.ask(*requests[start:start+128])["answers"]
    return iter(answers)


def save(d, name, value):
    if not d.work.value(name)[0]:
        try:
            d.work.apply(itl.put(name, value, 0))
        except itl.Refused:
            require(d.work.value(name)[0], "concurrent window update")


def mark(d, ticket, result):
    if "blanket" not in ticket.document:
        return []
    ref = ticket.document["blanket"]["grant"]
    changes = []
    if ticket.state == "pending" and result in ("attempting", "read"):
        marker = history.offered(ticket.delivery)
        changes.append(itl.put(marker, int(d.clock()), d.work.value(marker)[1]))
    if result == "unknown":
        stop = lock(ref, ["pair", ticket.seat["team"]])
        if not d.work.value(stop)[0]:
            changes.append(itl.put(stop, "unknown", 0))
    return changes


def inspect(d, g, ref, *, latch=False):
    """A late confirmation cannot erase a recorded stop. Keep blocks local to the affected pair."""
    decisions = list(approvals(d, ref))
    teams = sorted({s["team"] for s in g["seats"].values()})
    queries = [{"value": lock(ref, ["pair", t])} for t in teams]
    queries += [{"value": "pairs/owner/" + name} for name in g["seats"]]
    for _, m in decisions:
        queries.append({"value": slot(m["draft"])})
        for s in m["recipients"]:
            queries.extend([{"show": s["delivery"]}, {"value": history.offered(s["delivery"])}])
    rows = snapshot(d.work, queries)
    blocked = {t: why for t in teams if (why := next(rows)["value"])}
    for seat in g["seats"].values():
        if next(rows)["value"] != "pairs/session/" + seat["owner"]:
            blocked[seat["team"]] = "changed"
    now = d.clock()
    outstanding, attempts = {}, []
    for batch, m in decisions:
        selected = next(rows)["value"] == batch
        superseded = closing.replaced(d.work, m, batch)
        first, late, confirmed = None, False, True
        for seat in m["recipients"]:
            row, when = next(rows), next(rows)["value"]
            state = row["command"]["state"]
            if state == "unknown" or state == "attempting" and when is not None and now - when >= 600:
                blocked[seat["team"]] = "unknown"
            if not selected or state == "withdrawn" or state == "pending" and seat["name"] in superseded:
                continue
            if state not in ("read", "completed", "unknown") and closing.retired(d.work, m, seat):
                continue
            if state in ("pending", "accepted", "offered") and m.get("group", {}).get("unattended"):
                from factory.services import dispatch_unattended as unattended
                if unattended.retired(d, m, seat):
                    continue
            if state != "completed" and m["expires"] > now:
                outstanding[seat["name"]] = batch
            if state in ("accepted", "read", "completed") and when is not None:
                first = min(when, first if first is not None else when)
                confirmed &= state == "completed"
                if now - when >= g["limits"]["idle"]:
                    end = now
                    if state == "completed":
                        receipt = d.work.show(row["command"]["answer"])
                        end = min(now, receipt["recorded"]["at"] / 1000)
                    if end - when >= g["limits"]["idle"]:
                        idle = idle_seconds(when, end, history.stamps(d.work, seat["assignment"]))
                        late |= idle >= g["limits"]["idle"]
        if first is not None:
            attempts.append((first, late, confirmed))
    if latch:
        for team, reason in blocked.items():
            save(d, lock(ref, ["pair", team]), reason)
    stopped = d.work.value(lock(ref, "stop-all"))[0]
    if not stopped and len(blocked) >= g["limits"]["blocked"]:
        stopped = "three-pairs"
    streak = 0
    for _, late, confirmed in sorted(attempts, key=lambda a: a[0]):
        streak = streak + 1 if late else 0 if confirmed else streak
        if streak >= g["limits"]["misses"]:
            stopped = "three-misses"
            break
    if stopped and latch:
        save(d, lock(ref, "stop-all"), stopped)
    return blocked, stopped, outstanding, [m["group"]["checked"]["sections"] for _, m in decisions]


def earlier_offer(d, ref, seat):
    """A new window cannot forget a delivered notice that still needs confirmation."""
    for row in d.work.events(kind="DispatchDelivery", owner=seat["owner"], newest=True,
                             command_state=["read", "accepted", "offered", "attempting", "unknown"]):
        if row["recorded"]["at"] < (d.clock() - 86400) * 1000:
            break
        batch = row["event"]["data"]["batch"]
        decision = d.work.show(batch)["event"]
        if decision["kind"] != policy.APPROVAL or decision["data"]["grant"] == ref:
            continue
        m = decode(d.vault.read(decision["data"]["manifest"]))
        if m["expires"] > d.clock() and m["scope"] == d.scope and d.work.value(slot(m["draft"])) == (batch, 2):
            if m.get("group", {}).get("unattended") and row["command"]["state"] in ("accepted", "offered"):
                # A replacement makes this first read impossible. Reads and uncertain sends still need reconciliation.
                continue
            old = next((s for s in m["recipients"] if s["delivery"] == row["event"].get("id")), None)
            if (old and row["command"]["state"] in ("accepted", "offered", "attempting")
                    and closing.retired(d.work, m, old)):
                continue
            return True
    return False


def unconfirmed(d, ref, batch, name):
    """Name a pending landing condition only when no member of the section has had an offer."""
    from factory.services.dispatch_groups import label
    message = name + " has an unconfirmed message"
    for decision, m in approvals(d, ref):
        if decision != batch:
            continue
        code = label(m)
        message += " · " + code
        for index, section in enumerate(m["sections"], 1):
            if name not in section["members"] or not section.get("after"):
                continue
            seats = [s for s in m["recipients"] if s["name"] in section["members"]]
            rows = d.work.ask(*({"show": s["delivery"]} for s in seats))["answers"]
            if all(row["command"]["state"] == "pending" for row in rows):
                message += f" · if obsolete, withdraw the untouched section with dispatch withdraw {code} --section {index}"
        break
    return message


def available(d, g, ref, parts, people, *, releasing):
    serial = lock(ref, "serial")
    _, version = d.work.value(serial)
    blocked, stopped, outstanding, earlier = inspect(d, g, ref, latch=True)
    require(not stopped, "window stopped · " + str(stopped))
    checks = [itl.check(name=lock(ref, "stop-all"), generation=0)]
    for team in {p["team"] for p in parts}:
        require(team not in blocked, team + " stopped · " + str(blocked.get(team)))
        checks.append(itl.check(name=lock(ref, ["pair", team]), generation=0))
    if releasing:
        for target in people:
            name = target["name"]
            if name in outstanding:
                raise Problem(unconfirmed(d, ref, outstanding[name], name))
            require(not earlier_offer(d, ref, target), name + " has an unconfirmed message from an earlier window")
        policy.budget(g["limits"], earlier, parts)
        checks.append(itl.put(serial, version+1, version))
        for part in parts:
            if part["category"] == "answer":
                marker = lock("answer", part["source"])
                require(not d.work.value(marker)[0], "this question was already answered")
                checks.append(itl.put(marker, ref, 0))
    return checks
