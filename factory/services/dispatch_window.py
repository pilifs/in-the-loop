"""A bounded return view. A signed grant and journal observations are the only inputs."""
from collections import Counter, defaultdict
from dataclasses import dataclass

from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import blanket as policy
from factory.rules.pair_dispatch import MAX_SEATS, deadline, require, select
from . import dispatch_blanket as window, dispatch_blanket_audit as audit, dispatch_blanket_limits as limits
from . import dispatch_close as closing, dispatch_groups as groups, dispatch_line as line, dispatch_list as lists
from . import dispatch_permission as permission, dispatch_ready as ready, dispatch_recipient as recipient
from .pair_dispatch import CONTROL, roster, slot, still_current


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


def progress(d, seats):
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
    for name, pair in rounds.items():
        worker, reviewer = (pair.get(k, {}) for k in pairing.EDITORS)
        rev = worker.get("revision")
        if (worker.get("state") == "handoff" and reviewer.get("state") == "reviewed" and rev
                and worker.get("base") and worker["base"] != rev and worker.get("phase")
                and all(worker[k] == reviewer.get(k) for k in ("phase", "base", "revision"))):
            where = pending if line.missing(d, [rev]) else landed
            where.append(f"{name} {rev[:12]}")
    return [brief("Active rounds", rounds), brief("Matching reviews awaiting landing", pending),
            brief("Reviewed on the line", landed), brief("Waiting or blocked reports", questions, 2)]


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
        for q, item in book["entries"].items():
            teams, reason = ready.entry(d, book, q, item, view.seats, held=q in g["excluded"], checks=checks)
            if not teams:
                if "taken ·" not in reason and q not in g["excluded"]:
                    missing.append(reason[:150])
                continue
            available.append(q)
            for team in teams:
                if (view.active and view.remaining and rounds[team] and view.clear(team)
                        and not any(limits.earlier_offer(d, view.ref, seat)
                                    for seat in view.seats.values() if seat["team"] == team)):
                    next_wave.append(f"{q} for {team}")
                    break
    return [brief("Unused queue entries", available),
            brief("Next wave candidates", next_wave) if next_wave else "No eligible queue start now.",
            *([brief("Queue issues", missing, 2)] if missing else [])]


def unsigned(d, doc, view):
    """Explain a potential release without latching stops or signing anything."""
    g, ref = view.grant, view.ref
    if deadline(doc["packet"]) <= d.clock():
        return "expired unsigned"
    if not view.active:
        return "window ended"
    try:
        parts = window.check_sections(d, doc, g, ref)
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
            yield f"{index} direct {i}", "direct channel only"
        states = limits.snapshot(d.work, [{"value": slot(doc["draft"])} for doc in docs])
        for doc, row in zip(docs, states, strict=True):
            if row["value"] == "open":
                yield groups.label(doc), unsigned(d, doc, view)
            elif number:
                state = row["value"]
                yield groups.label(doc), state if state in ("cancelled", "withdrawn") else "batch " + state


def summary(desk, actor, number="", *, group=0, returning=False):
    from .dispatch_decisions import mode
    d = desk.d
    audit.access(d, actor)
    grant, ref = lookup(d, number)
    if not grant:
        return ["No blanket window recorded.", *ready.permissions(d)]
    running, state = audit.state(d, grant, ref)
    title = f"{grant['number']} · {state}"
    if grant["scope"] != d.scope:
        return [title, "Previous activation · see dispatch show " + grant["number"]]
    blocked, stopped, busy, earlier = limits.inspect(d, grant, ref)
    seats, errors = members(d, grant)
    view = View(grant, ref, running and not stopped, blocked, busy, earlier, seats)
    if group:
        return [title, *(f"{code} · {why}" for code, why in drafts(d, view, group)),
                f"Inspect text and sources with dispatch show {group}"]
    cap = grant["limits"]
    left = view.rounds()
    lines = [title, f"Messages remaining {view.remaining}/{cap['messages']} · "
             f"rounds left {sum(left.values())} · cap {cap['rounds']} per pair · {cap['perSource']} per source"]
    lines.extend(mode(d, grant, ref, view.active))
    lines.append(brief("Rounds by team", (f"{name} {n}" for name, n in sorted(left.items())), 6))
    lines.extend(progress(d, seats))
    lines.append(brief("Blocked pairs", (f"{t} {why}" for t, why in sorted(blocked.items()))))
    lines.append(brief("Unconfirmed deliveries", sorted(busy)))
    if errors:
        lines.append(brief("Seat evidence missing", errors, 2))
    try:
        lines.extend(queue(d, view))
    except Problem as exc:
        lines.append("Queue unavailable · " + str(exc))
    items = list(drafts(d, view))
    lines.extend([brief("Check for release", (n for n, why in items if why == "candidate")),
                  brief("Other unsigned", (f"{n} {why[:112]}" for n, why in items if why != "candidate"), 2)])
    lines.append("Details · dispatch window " + grant["number"] + " --group N · dispatch show " + grant["number"])
    if not returning:
        lock = recipient.collection(d, grant["origin"]["owner"], landings=True)
        lines.append(f"Landing wait {lock} · advisor liveness unknown")
        if view.active and lock == "not running":
            from .dispatch_wait import watch_line
            lines.append("After restart or compaction start one background wait · " + watch_line(d))
    return lines
