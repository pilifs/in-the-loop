"""A bounded return view. A signed grant and journal observations are the only inputs."""
from collections import Counter, defaultdict
from dataclasses import dataclass

from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import blanket as policy
from factory.rules.pair_dispatch import MAX_SEATS, deadline, require, select
from factory.services import dispatch_blanket as window, dispatch_blanket_audit as audit, dispatch_blanket_limits as limits
from factory.services import dispatch_close as closing, dispatch_groups as groups, dispatch_line as line, dispatch_list as lists
from factory.services import dispatch_permission as permission, dispatch_ready as ready, dispatch_recipient as recipient
from factory.services.pair_dispatch import intake, roster, slot, still_current


def brief(title, items, limit=3):
    items = list(items)
    extra = len(items) - limit
    tail = f" · {extra} more" if extra > 0 else ""
    return f"{title} {len(items)}" + (" · " + ", ".join(items[:limit]) if items else "") + tail


def lookup(d, number=""):
    ref = d.work.value(window.window(number) if number else window.LAST)[0]
    require(ref or not number, "no such window")
    return (window.verify(d, ref, historical=True), ref) if ref else (None, None)


def retained(d, grant, ref, number=0):
    """A window can also cover the refresh waiting when the person signed."""
    if number:
        require(d.work.value(window.keep(number))[0] == ref, "group outside this window")
        yield number
        return
    total = d.work.value(groups.COUNTER)[0] or 0
    first = grant.get("waiting") or 1
    rows = limits.snapshot(d.work, [{"value": window.keep(i)} for i in range(first, total+1)])
    for i, row in enumerate(rows, first):
        if row["value"] == ref:
            yield i


def members(d, grant):
    seats, errors = {}, []
    def read(names):
        try:
            records, snap = roster(d.work, names)
        except Problem as exc:
            if len(names) > 1:
                for name in names:
                    read([name])
            else:
                errors.append(f"{names[0]} · {exc}")
            return
        active = {r["name"]: r["value"] for r in snap["answers"][1:]}
        for seat, _, _ in records:
            name = seat["name"]
            try:
                window.binding(grant, seat)
                seats[name] = dict(seat, active=bool(active[pairing.active(name)]))
            except Problem:
                errors.append(name + " changed")
    names = list(grant["seats"])
    for i in range(0, len(names), MAX_SEATS):
        read(names[i:i+MAX_SEATS])
    return seats, errors


def reports(d, seats):
    """Latest report of each still-active signed member, including rounds begun earlier."""
    people = [s for s in seats.values() if s["active"]]
    queries = [{"list": dict(keys=dict(kind="PairHandoff", member=s["assignment"]), newest=True, limit=1)}
               for s in people]
    for seat, rows in zip(people, limits.snapshot(d.work, queries), strict=True):
        if not rows["events"]:
            continue
        event = rows["events"][0]["event"]
        if (event["inputs"] == [seat["assignment"]] and event["data"]["member"] == seat["assignment"]
                and pairing.session(event["actor"]) == "pairs/session/" + seat["owner"]):
            yield seat, event


def progress(d, seats, *, pending_ids=None, held=()):
    rounds, questions, pending, landed = defaultdict(dict), [], [], []
    for seat in seats.values():
        if seat["active"]:
            rounds[seat["team"] + "/" + seat["round"]]
    for seat, event in reports(d, seats):
        label = seat["team"] + "/" + seat["round"]
        data = event["data"]
        rounds[label][seat["role"]] = data
        if data["state"] in ("waiting", "blocked"):
            questions.append(seat["name"] + " " + event["id"])
            if pending_ids is not None:
                pending_ids.add(event["id"])
    for name, pair in rounds.items():
        if name in held:
            continue
        worker, reviewer = (pair.get(k, {}) for k in pairing.EDITORS)
        rev = worker.get("revision")
        if (worker.get("state") == "handoff" and reviewer.get("state") == "reviewed" and rev
                and worker.get("base") and worker["base"] != rev and worker.get("phase")
                and all(worker[k] == reviewer.get(k) for k in ("phase", "base", "revision"))):
            where = pending if line.missing(d, [rev]) else landed
            where.append(f"{name} {rev[:12]}")
    return [brief(title, rows, 2) for title, rows in (
        ("Active rounds", rounds), ("Matching reviews awaiting landing", pending),
        ("Reviewed on the line", landed), ("Waiting or blocked reports", questions)) if rows]


def outside(d, grant, pending_ids):
    """Only current editor status and the report ID. No text or recipient rights."""
    names = sorted({n for team in lists.catalog(d).values() for n in team} - grant["seats"].keys())
    active = limits.snapshot(d.work, [{"value": pairing.active(n)} for n in names])
    entries = [(n, r["value"]) for n, r in zip(names, active, strict=True) if r["value"]]
    assigned = limits.snapshot(d.work, [{"show": ref} for _, ref in entries])
    seats = {}
    for (name, ref), row in zip(entries, assigned, strict=True):
        event = row["event"]
        if event["data"]["role"] in pairing.EDITORS and event["data"]["seat"] == name:
            seats[name] = dict(name=name, active=True, assignment=ref,
                               owner=pairing.session(event["actor"]).split("/")[-1])
    for seat, event in reports(d, seats):
        if event["data"]["state"] in ("waiting", "blocked"):
            pending_ids.add(event["id"])
            yield seat["name"] + " " + event["id"]


@dataclass
class View:
    grant: dict
    ref: str
    active: bool
    blocked: dict
    busy: dict
    earlier: list
    seats: dict

    @property
    def remaining(self):
        return max(0, self.grant["limits"]["messages"] - len(self.earlier))

    def rounds(self):
        used = Counter(p["team"] for parts in self.earlier for p in parts if p["category"] in policy.WORK)
        return {s["team"]: max(0, self.grant["limits"]["rounds"]-used[s["team"]])
                for s in self.grant["seats"].values()}

    def clear(self, team):
        people = [s for s in self.seats.values() if s["team"] == team]
        return (team not in self.blocked and len(people) == 2 and {s["role"] for s in people} == set(pairing.EDITORS)
                and not any(s["active"] or s["name"] in self.busy for s in people))


def queue(d, view):
    """Count unused entries once and show a next wave only for a currently free pair."""
    g = view.grant
    available, next_wave, missing = [], [], []
    if g["list"]:
        book = lists.frozen(d, g["list"])
        require(key(book) == g["book"], "opening list changed")
        rounds = view.rounds()
        checks = ready.round_checks(d, book)
        scheduled = set()
        for q in sorted(book["entries"], key=lambda n: int(n[1:])):
            item = book["entries"][q]
            teams, reason = ready.entry(d, book, q, item, view.seats, held=q in g["excluded"], checks=checks)
            if not teams:
                if "taken ·" not in reason and q not in g["excluded"]:
                    missing.append(reason[:150])
                continue
            available.append(q)
            for team in teams:
                if (view.active and len(scheduled) < view.remaining and team not in scheduled
                        and rounds[team] and view.clear(team)
                        and not any(limits.earlier_offer(d, view.ref, seat)
                                    for seat in view.seats.values() if seat["team"] == team)):
                    next_wave.append(f"{q} for {team}")
                    scheduled.add(team)
                    break
    if g.get("format") == policy.ADDITIVE:
        return [f"Opening list · {g['list'] or 'none'} · {len(available)} unused before limits",
                *([brief("Unused original entries", available)] if available else []),
                brief("Opening list candidates", next_wave, 4),
                *([brief("Opening list issues", missing, 2)] if missing else [])]
    if intake(d):
        from factory.rules.planning_dispatch import shortage
        state = shortage(verified=len(available), missing=bool(missing), busy=bool(available and not next_wave),
                         unresolved=bool(view.busy), remaining=view.remaining, expired=not view.active)
        missing = state["reasons"] + missing
    return [*([brief("Unused queue entries", available)] if available else []),
            brief("Next wave candidates", next_wave, 4) if next_wave else "No eligible queue start now.",
            *([brief("Queue issues", missing, 2)] if missing else [])]


def unsigned(d, doc, view):
    """Explain a potential release without latching stops or signing anything."""
    g, ref = view.grant, view.ref
    if not view.active:
        return window.review_reason(d, doc) or "not sent before the end"
    if deadline(doc["packet"]) <= d.clock():
        return "expired unsigned"
    try:
        parts = window.check_sections(d, doc, g, ref)
        if policy.unattended(g):
            from factory.services.dispatch_unattended import available
            available(d, g, ref, doc, parts)
        policy.budget(g["limits"], view.earlier, parts)
        for seat in doc["recipients"]:
            window.binding(g, seat)
            actual = view.seats.get(seat["name"])
            require(actual, "seat unavailable")
            still_current({k: v for k, v in actual.items() if k != "active"}, seat)
            require(seat["team"] not in view.blocked, "pair stopped")
            require(seat["name"] not in view.busy and not limits.earlier_offer(d, ref, seat),
                    "awaiting confirmation")
        manifest = select(doc, deadline(doc["packet"]))
        manifest["blanket"] = {"grant": ref}
        closing.reserve(d, manifest, None)
        return "candidate"
    except Problem as exc:
        return str(exc)


def drafts(d, view, number=0):
    for index in retained(d, view.grant, view.ref, number):
        group, docs = groups.frozen(d, index)
        for i, _ in enumerate(group["yours"], 1):
            yield f"{index}-direct-{i}", "direct channel only"
        states = limits.snapshot(d.work, [{"value": slot(doc["draft"])} for doc in docs])
        for doc, row in zip(docs, states, strict=True):
            if row["value"] == "open":
                yield groups.label(doc), unsigned(d, doc, view)
            elif number:
                state = row["value"]
                yield groups.label(doc), state if state in ("cancelled", "withdrawn") else "batch " + state


def deliveries(desk, view):
    """Earlier windows, standing lists and personal approvals may still occupy a seat."""
    from factory.services.dispatch_wait import batches
    observed = defaultdict(list)
    for batch in batches(desk.work, since=desk.d.clock() - 2*86400):
        try:
            rows = desk.status(batch)
        except Problem:
            observed["Delivery evidence unavailable"].append(batch[:12])
            continue
        for row in rows:
            name, status, condition = row["name"], row["state"], row["availability"]
            if name not in view.seats or status in ("acknowledged", "withdrawn") or condition in (
                    "cancelled", "expired", "already closed", "close replaced", "superseded"):
                continue
            if condition == "permission closed" and status in ("waiting", "accepted", "offered"):
                continue
            if status == "waiting":
                detail = name if condition == "open" else f"{name} ({condition})"
                observed["Not offered yet"].append(detail)
            elif status == "unknown":
                observed["Uncertain delivery"].append(name)
            else:
                observed["Unconfirmed deliveries"].append(name)
            view.busy[name] = batch
    return [brief(title, rows) for title, rows in observed.items()]


def wait_status(d, needed):
    try:
        owner = permission.origin(d)[0]["owner"]
        lock = recipient.collection(d, owner, landings=True)
    except Problem:
        lock = "unknown"
    yield f"Landing wait {lock} · advisor liveness unknown"
    if needed and lock == "not running":
        from factory.services.dispatch_wait import watch_line
        yield "After restart or compaction start one background wait · " + watch_line(d)


def summary(desk, actor, number="", *, group=0, returning=False):
    from factory.services import dispatch_decisions as decisions
    d = desk.d
    audit.access(d, actor)
    grant, ref = lookup(d, number)
    active_grants = set()
    if not grant:
        lines = ["No blanket window recorded.", *ready.permissions(d, active_grants=active_grants), *window.queued(d)]
        if not returning:
            lines.extend(wait_status(d, lists.GRANT in active_grants))
        return lines
    running, state = audit.state(d, grant, ref)
    title = f"{grant['number']} · {state}"
    if grant["scope"] != d.scope:
        return [title, "Previous activation · see dispatch show " + grant["number"]]
    blocked, stopped, busy, earlier = limits.inspect(d, grant, ref)
    seats, errors = members(d, grant)
    view = View(grant, ref, running and not stopped, blocked, busy, earlier, seats)
    pending = deliveries(desk, view) if view.active else []
    if group:
        return [title, *(f"{code} · {why}" for code, why in drafts(d, view, group)),
                f"Inspect text and sources with dispatch show {group}"]
    cap = grant["limits"]
    left = view.rounds()
    recorded = set()
    lines = [title, *decisions.mode(d, grant, ref, view.active, seen=recorded)]
    if view.active:
        lines.append(f"Messages remaining {view.remaining}/{cap['messages']} · "
                     f"rounds left {sum(left.values())} · cap {cap['rounds']} per pair · {policy.source_summary(grant)}")
        lines.append(brief("Rounds by team", (f"{name} {n}" for name, n in sorted(left.items())), 6))
        lines.extend(pending)
        try:
            lines.extend(queue(d, view))
        except Problem as exc:
            lines.append("Queue unavailable · " + str(exc))
    else:
        lines.extend(audit.accounting(d, grant, ref))
        lines.extend(ready.permissions(d, after=grant["until"], active_grants=active_grants))
        lines.append("No new offers from this window. Check independent permissions separately.")
    lines.extend(window.queued(d, grant, ref))
    if not line.tip(d):
        lines.append("Writer line unavailable · landing status unknown")
    pending_ids = set()
    held = audit.held_rounds(desk, grant, ref)
    if held:
        lines.append(brief("Held for Filip", held.values(), 2))
    lines.extend(progress(d, seats, pending_ids=pending_ids, held=held))
    if view.active:
        others = list(outside(d, grant, pending_ids))
        if others:
            lines.append(brief("Waiting outside this window", others, 2))
    if blocked:
        lines.append(brief("Blocked pairs", (f"{t} {why}" for t, why in sorted(blocked.items()))))
    if errors:
        lines.append(brief("Seat evidence missing", errors, 2))
    items = list(drafts(d, view))
    available = [n for n, why in items if why == "candidate"]
    waiting = [f"{n} {why[:100]}" for n, why in items if why != "candidate"]
    if available:
        lines.append(brief("Check for release", available))
    if waiting:
        lines.append(brief("Unsigned items for review", waiting, 2))
    if decisions.collecting(d, grant, ref, view.active):
        pending_ids.update(n for n, why in items if why != "candidate" and
                           not why.startswith(("waiting for the landing", "pair still active"))
                           and not why.endswith(closing.COMPLETE))
        pending_ids.difference_update(recorded)
        if pending_ids:
            lines.append(f"{len(pending_ids)} not recorded yet · check decisions · dispatch park {grant['number']} FILE")
    lines.append("Details · dispatch window " + grant["number"] + " --group N · dispatch show " + grant["number"])
    if not returning:
        needed = view.active or lists.GRANT in active_grants or window.GRANT in active_grants
        lines.extend(wait_status(d, needed))
    return lines
