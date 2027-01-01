"""Read-only checks before opening a window. No approval, notice, reservation or private page copy."""
from __future__ import annotations

import subprocess
from collections import Counter, defaultdict

from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import blanket as policy
from factory.rules.pair_dispatch import label, require
from factory.services import dispatch_blanket as window, dispatch_blanket_audit as audit, dispatch_blanket_limits as limits
from factory.services import dispatch_history as history, dispatch_list as lists, dispatch_permission as permission
from factory.services import dispatch_routes as routes, dispatch_sources as sources, dispatch_standing as standing
from factory.services.pair_dispatch import intake, roster


def permissions(d, *, after=None, active_grants=None):
    """Check each independent clock, including when the blanket has ended."""
    for name, marker in (("Standing", lists.GRANT), ("Chat", permission.PERMISSION), ("Blanket", window.GRANT)):
        ref = d.work.value(marker)[0]
        if not ref:
            yield name + " · none"
            continue
        try:
            if marker == lists.GRANT:
                grant, _ = lists.verify(d, ref)
            elif marker == permission.PERMISSION:
                grant = permission.permission(d, ref)
            else:
                grant = window.verify(d, ref, historical=True)
        except Problem:
            yield name + " · unknown · cannot verify in this activation"
            continue
        end = grant["until"]
        detail = grant.get("list") if marker == lists.GRANT else grant.get("number")
        state = "active"
        try:
            if marker == lists.GRANT:
                lists.active(d, ref, grant)
                if why := history.problem(d, ref, history.observations(d, ref)):
                    state = "stopped · " + why
            elif marker == permission.PERMISSION:
                permission.current(d, ref, grant)
            else:
                active, why = audit.state(d, grant, ref)
                if not active:
                    state = why
        except Problem:
            state = "expired" if end <= d.clock() else "unavailable"
        if active_grants is not None and state == "active":
            active_grants.add(marker)
        longer = " · outlives window" if state == "active" and after is not None and end > after else ""
        yield f"{name}{' ' + detail if detail else ''} · {state} · end {permission.utc(end)}{longer}"


def route(d, seat, actor, directory):
    """A program or relay listing cannot attest that a recipient will read."""
    if not d.programs:
        return "reader unavailable"
    name = seat["name"]
    try:
        d.programs.check(d, name, actor)
        if seat["client"] == "codex":
            return "queue installed · reader unknown" if d.programs.ready() else "queue unavailable"
        if seat["client"] == "claude":
            if not directory:
                directory.append(d.programs.directory(d, name, actor))
            if routes.claude_name(directory[0], actor):
                return "unique relay · reader unknown"
            return "relay unavailable or ambiguous"
        from factory.services.dispatch_recipient import collection
        hint = collection(d, seat["owner"])
        return {"inboxWait": "inbox wait running", "collecting": "recent wake · reader unknown"}.get(
            hint, "no inbox wait · reader unknown")
    except (Problem, OSError, subprocess.SubprocessError, ValueError, routes.NotStarted):
        return "route unknown · client check unavailable"


def selected(d, requested, alerts):
    """Keep individual refusals visible even when the actual opening would fail as a whole."""
    names = [label(n) for n in requested] if requested else sorted(
        {n for team in lists.catalog(d).values() for n in team})
    require(len(names) == len(set(names)), "duplicate seat")
    result, lines, directory = {}, [], []
    for name in names:
        try:
            entries, snap = roster(d.work, [name])
            seat, _, actor = entries[0]
            require(seat["role"] in pairing.EDITORS, "not an editor")
            active = next(a["value"] for a in snap["answers"][1:] if a["name"] == pairing.active(name))
            result[name] = dict(seat, active=bool(active))
            status = "open" if active else "closed"
            hint = route(d, seat, actor, directory)
            if "unavailable" in hint or "no inbox wait" in hint:
                alerts[hint].append(name)
            lines.append(f"{name} · {seat['team']}/{seat['round']} · {seat['role']} {status} · "
                         f"{seat['client']} · {hint}")
        except Problem as exc:
            alerts[str(exc)].append(name)
    for team in sorted({s["team"] for s in result.values()}):
        people = [s for s in result.values() if s["team"] == team]
        if len(people) != 2 or {s["role"] for s in people} != set(pairing.EDITORS):
            alerts["incomplete or ambiguous pair"].append(team)
        elif people[0]["round"] != people[1]["round"]:
            alerts["between rounds"].append(team)
        elif people[0]["active"] != people[1]["active"]:
            alerts["one seat closed · still open"].append(next(s["name"] for s in people if s["active"]))
    return result, lines


def matching(wanted, seats):
    people = []
    for role in pairing.EDITORS:
        expected = wanted[role]
        now = seats.get(expected["name"])
        require(now, "missing or unselected " + expected["name"])
        require(now["role"] == role and all(now[k] == expected[k] for k in ("name", "owner", "client", "team")),
                "owner, client, team or role changed for " + expected["name"])
        people.append(now)
    return people


def round_checks(d, book):
    """Read the two assignment IDs and round marker together for every candidate."""
    identities, queries = [], []
    for q, item in book["entries"].items():
        for team in item["pairs"]:
            number = team + "-" + q.lower()
            identities.append((q, team))
            for person in book["teams"][team].values():
                queries.append({"show": key(["assignment", person["name"], team, number])})
            queries.append({"value": limits.lock("round", [team, number])})
    answers = limits.snapshot(d.work, queries)
    return {pair: (next(answers), next(answers), next(answers)["value"]) for pair in identities}


def entry(d, book, q, item, seats, *, issues=(), held=False, checks=None, alerts=None):
    """Return unused work and possible teams separately from current availability."""
    if intake(d) and "intake" not in item:
        if alerts is not None:
            alerts["evidence unavailable"].append("legacy entry")
        return [], "evidence unavailable for legacy entry"
    reasons = list(issues)
    if held:
        reasons.append("held at opening")
    marker = history.taken(q)
    prior = d.work.value(marker)[0]
    if prior:
        try:
            standing.reservation(d, d.work.value(lists.GRANT)[0], marker, None)
        except Problem:
            reasons.append("taken · batch " + prior)
    try:
        if gate := intake(d):
            handle = gate.check_entry(item, queue=q)
            if gate.assigned(handle):
                reasons.append("taken · already issued")
        sources.wording(item["title"], "the queue title", source=True)
        if "number" in book:
            lists.intact(d, item)
    except Problem as exc:
        reasons.append(str(exc))
    if alerts is not None:
        for reason in reasons:
            alerts["taken" if reason.startswith("taken ·") else reason].append(q)
    candidates, details = [], []
    for team in item["pairs"]:
        number = team + "-" + q.lower()
        try:
            members = matching(book["teams"][team], seats)
            policy.describe(dict(category="queue", reference=q, round=number, sensitive="no"), members)
            if checks is None:
                used = any(d.work.show(key(["assignment", s["name"], team, number])) for s in members)
                reserved = True
            else:
                worker, reviewer, reserved = checks[q, team]
                used = worker or reviewer
            require(not used, "target round already used")
            if reserved:
                standing.reservation(d, d.work.value(lists.GRANT)[0], limits.lock("round", [team, number]), None)
            candidates.append(team)
            state = "active round" if any(s["active"] for s in members) else "both closed"
        except Problem as exc:
            state = str(exc)
            if alerts is not None and (not prior or "owner" in state or "unselected" in state):
                alerts[team + " · " + state].append(q)
        details.append(team + " · " + state)
    if not candidates:
        reasons.append("no eligible pair")
    return ([] if reasons else candidates), " · ".join([q, *reasons, *details])


def outstanding(desk, names, alerts=None):
    from factory.services.dispatch_wait import batches
    for batch in batches(desk.work, since=desk.d.clock()-2*history.DAY):
        try:
            rows = desk.status(batch)
        except Problem:
            if alerts is not None:
                alerts["delivery evidence unknown"].append(batch[:12])
            yield batch[:12] + " · delivery evidence unknown"
            continue
        for row in rows:
            if row["name"] not in names or row["state"] in ("acknowledged", "withdrawn"):
                continue
            condition = " · conditional" if row.get("landed") else ""
            state = {"unknown": "uncertain", "read": "read, unacknowledged"}.get(row["state"], row["state"])
            if alerts is not None:
                alerts[f"{state} · {row['availability']}{condition} · dispatch overview"].append(row["name"])
            yield f"{row['name']} · {state} · {row['availability']}{condition} · batch {batch}"


def report(desk, actor, *, number="", file="", requested=(), excluded=(), details=None):
    d = desk.d
    audit.access(d, actor)
    require(not (number and file), "choose a list number or a proposed --file")
    alerts = defaultdict(list)
    issues = {}
    if number:
        book = lists.frozen(d, number)
        require(book["origin"] == permission.origin(d)[0], "list belongs to another advisor assignment")
    elif file:
        book, _, issues = lists.proposal(d, file, preview=True)
    else:
        book = dict(entries={}, teams={})
    require(set(excluded) <= book["entries"].keys(), "name held entries in the proposed list")
    seats, checks = selected(d, requested, alerts)
    full = checks or ["No selected editor seats."]
    if book.get("omitted"):
        alerts["omitted teams"].extend(book["omitted"])
    rounds = round_checks(d, book)
    total, counts = 0, Counter()
    for q, item in book["entries"].items():
        possible, text = entry(d, book, q, item, seats, issues=issues.get(q, ()), held=q in excluded,
                               checks=rounds, alerts=alerts)
        if possible and len(item["pairs"]) != len(book["teams"]):
            alerts["only " + ", ".join(possible)].append(q)
        total += bool(possible)
        counts.update(possible)
        full.append(text)
    label = number or ("Proposed list" if file else "No list")
    lines = [f"{label} · {total} remaining queue start{'s' if total != 1 else ''} of {len(book['entries'])} "
             f"· {len(seats)} selected seats"]
    gate = intake(d)
    if gate and not total and getattr(gate, "queue_enabled", False) is not True:
        lines.append("No confirmed entries. Check the listed gaps." if book["entries"] and (alerts or issues) else
                     "Need more agreed work. Only the operator can submit planning editions.")
    if gate and getattr(gate, "queue_enabled", False) is True and book["entries"]:
        lines.append("Original entries · " + ", ".join(book["entries"]))
    if book["teams"]:
        full.append("Choices per team · " + ", ".join(f"{t} {counts[t]}" for t in sorted(book["teams"])))
        lines.append(f"{sum(bool(counts[t]) for t in book['teams'])} of {len(book['teams'])} teams have choices "
                     "· shared entries count once · default window 12 hours, at most 3 starts per pair")
    pending = list(outstanding(desk, seats, alerts))
    full += pending or ["No outstanding deliveries seen for selected seats in the last two days."]
    for reason, names in alerts.items():
        text = reason + " · " + ", ".join(names)
        lines.append(text if len(text) <= 150 else text[:146] + " …")
    lines.append("Read-only preview · no permission or delivery · reader and advisor liveness unknown")
    lines += list(permissions(d))
    lines.extend(window.queued(d))
    if details is None:
        return lines + full
    details.extend(full)
    lines.append("Use --full for each seat, entry and batch.")
    return lines
