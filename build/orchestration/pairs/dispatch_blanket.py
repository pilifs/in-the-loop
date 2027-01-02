"""A terminal signature delegates ordinary, source-backed assignments to one actions session."""
from __future__ import annotations

import re

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import blanket as policy
from factory.rules.pair_dispatch import EARLIER_WORK, MAX_SEATS, PROCEDURE, QUICK_WORK, SCOPE, canonical, decode, identity, label, require
from factory.services import dispatch_list as lists, dispatch_permission as permission, dispatch_sources as sources
from factory.services.pair_dispatch import CONTROL, guards, intake, roster, slot, still_current
from factory.services.dispatch_permission import utc

GRANT = "dispatch/blanket"
COUNT = GRANT + "/windows"
LAST = GRANT + "/last"
ENDED = "blanket window closed, replaced or expired"


class BlanketKey(permission.ChatKey):
    @property
    def namespace(self):
        return "itl-pairs-blanket-v1"


def window(number):
    require(re.fullmatch(r"B[1-9][0-9]{0,11}", number), "name a blanket window such as B1")
    return GRANT + "/" + number


def keep(number):
    return GRANT + "/group/" + str(number)


def read_signed(d, ref):
    signed = decode(d.vault.read(identity(ref)))
    return d.verifier.verify(d.vault.read(signed["payload"]), d.vault.read(signed["signature"]))


def _context(d, grant):
    """Only the enrolled queue in this activation can use the new terms."""
    gate = intake(d)
    require(getattr(gate, "queue_enabled", False) is True and gate.context == grant["additions"],
            "blanket window belongs to a different queue activation")


def verify(d, ref, *, historical=False):
    g = read_signed(d, ref)
    if g.get("format") == policy.ADDITIVE:
        required = policy.ADDITIVE_FIELDS
        require(g.keys() in (required, required | {"collectDecisions"}) and identity(g["additions"]),
                "invalid signed queue terms")
        if not historical:
            _context(d, g)
    elif policy.unattended(g):
        require(g.keys() == (policy.ADDITIVE_FIELDS - {"additions"}) | {"collectDecisions"}
                and g["collectDecisions"] is True and g["list"] and identity(g["book"]) and g["waiting"] is None,
                "invalid unattended terms")
    else:
        require(g.get("format") == policy.FORMAT and "additions" not in g, "invalid blanket window or activation")
    require(g["authority"] == SCOPE and identity(g["scope"])
            and (historical or g["scope"] == d.scope)
            and g["origin"]["name"] == permission.advisor(d) and g["origin"]["role"] == "actions"
            and 0 < g["until"] - g["start"] <= 86400 and type(g["hold"]) is bool
            and type(g.get("collectDecisions", False)) is bool
            and d.work.value(window(g["number"])) == (ref, 1), "invalid blanket window or activation")
    policy.limits(g["limits"], delegated=policy.unattended(g))
    return g


def active(d, ref, g):
    require(d.programs is not None and g["scope"] == d.scope, ENDED)
    if g.get("format") == policy.ADDITIVE:
        _context(d, g)
    sender, who, snap = permission.origin(d)
    still_current(sender, g["origin"])
    require(d.work.value(GRANT) == (ref, g["generation"])
            and d.work.value(CONTROL) == (None, g["control"])
            and g["start"] <= d.clock() < g["until"], ENDED)
    return who, [*guards(snap), itl.check(name=GRANT, generation=g["generation"])]


def current(d):
    """Unrelated approval paths remain usable when this permission is absent."""
    ref, _ = d.work.value(GRANT)
    if ref:
        try:
            g = verify(d, ref)
            active(d, ref, g)
            return g, ref
        except Problem:
            pass
    return None, None


def queued(d, grant=None, pin=None):
    """Read only after the desk has checked the operator or advisor."""
    if getattr(intake(d), "queue_enabled", False) is not True:
        return []
    from factory.services.dispatch_queue import overview
    try:
        return overview(d, grant, pin)
    except Problem as exc:
        return ["Queue evidence unavailable · " + str(exc)]


def retire(d, ref):
    if ref:
        try:
            g = verify(d, ref)
            (d.vault.folder / label(g["signer"])).unlink(missing_ok=True)
        except (OSError, Problem, KeyError):
            pass  # The journal revocation already took effect.


def opening(d, grant, book, waiting, previous=None, *, impact=None):
    limit = grant["limits"]
    hold = "WAIT for your signed release" if grant["hold"] else "normal develop procedure"
    additive = grant.get("format") == policy.ADDITIVE
    later = ("Later queue additions · only editions Filip selects for assignment at the attended queue command."
             if additive else "Later sources need a verified start approved by you, a signed list or this window. Otherwise they wait.")
    if policy.unattended(grant):
        later = "Follow-ups and routine decisions require a round started in this window."
    lines = [f"Blanket {grant['number']} · main:18 may release ordinary messages you have not read",
             f"Until {utc(grant['until'])} · {grant['origin']['name']} · Claude session {grant['origin']['owner']}",
             "Seats · " + ", ".join(f"{name} ({s['team']}, {s['client']})" for name, s in grant["seats"].items()),
             f"{limit['messages']} messages · {limit['rounds']} new rounds per pair · {policy.source_summary(grant)}",
             "One unconfirmed message per seat. Unknown delivery or changed recipient stops that pair.",
             "Stop at three blocked pairs or three consecutive misses after 30 idle minutes each.",
             ("Only the signed work pages qualify. They must stay unchanged." if policy.unattended(grant) else
              "Sources on the line or reviewed at opening qualify only while open and unchanged."),
             later,
             f"Writer line {grant['line']} · journal sequence {grant['seq']}",
             f"Landings for blanket starts only · {hold}. Typed approvals and signed lists keep their own rules.",
             ("Only ordinary work choices are delegated." if policy.unattended(grant) else
              "Your decisions, authority, rules, permissions and product direction stay with you."),
             "No watcher, landing, push, publication, installation, slow tests or exceptions to holds or reviews.",
             "A misleading report can still cause unwanted work. The shared administrator account is trusted."]
    if policy.unattended(grant):
        lines.extend(["UNATTENDED · dispatch group immediately releases eligible messages from this list.",
                      "main:18 chooses pairs, sequence, implementation, corrections, further review and routine answers.",
                      "Recipients check the signed work pages. Scope in prose requires their judgment.",
                      "Product direction, security holds and all reserved actions stay with you. Other questions wait."])
    elif additive:
        lines.extend(["Other later sources need a verified start approved by you, a signed list or this window. Otherwise they wait.",
                      "The opening list stays frozen. Additions share the same seats, limits, deadline and landing holds.",
                      "Intake alone gives no permission to start. Use --fixed for an opening list only."])
    else:
        lines.append("Fixed queue · only the list at opening can supply queue entries.")
    if grant.get("collectDecisions") and not policy.unattended(grant):
        lines.extend(["Collect decisions · main:18 defers interactive questions only for this window.",
                      "Leave the affected work waiting. No implied answers. Resume interactive review at the end.",
                      "To restore it earlier use dispatch resume " + grant["number"]])
    if previous:
        from factory.services import dispatch_impact
        from factory.services.dispatch_decisions import previous as questions
        lines.extend(questions(d, grant["number"]))
        lines.extend((impact or dispatch_impact.inspect(d, previous)).lines(opening=True))
    if book:
        from factory.services import dispatch_ready as ready
        choices, remaining = [], 0
        selected = {name: dict(seat, name=name, active=False) for name, seat in grant["seats"].items()}
        checks = ready.round_checks(d, book)
        for q, item in book["entries"].items():
            possible, _ = ready.entry(d, book, q, item, selected, checks=checks, held=q in grant["excluded"])
            remaining += bool(possible)
            status = "held" if q in grant["excluded"] else "taken or unavailable · check ready" if not possible else "listed"
            choices.append(f"{q} · {item['title']} · " + ", ".join(item["pairs"]) + " · " + status)
            choices.extend(f"  {p['path']} · {p['digest']}" for p in item["pages"])
        lines.extend([f"Queue frozen at opening · {book['number']} · {remaining} remaining before limits", *choices])
    elif additive:
        lines.append("No starting list. This window accepts Filip's authenticated queue additions.")
    else:
        lines.append("No queue entries. Open with --list L1 to include a reviewed queue.")
    if grant.get("omitted"):
        lines.append("Not included · unavailable or not an editor · " + ", ".join(grant["omitted"]))
    lines.extend(["Waiting now · eligible messages can go out immediately", *waiting] if waiting else ["No waiting group."])
    return [*lines, "Your key approves this window only. Ctrl-C cancels."]


def waiting_group(d, origin):
    from factory.services import dispatch_groups as groups
    number, generation = d.work.value(groups.latest(origin["name"]))
    if number and not d.work.value(keep(number))[0]:
        if pairing.event(d.work, groups.group_id(number), "DispatchGroup")["data"]["scope"] != d.scope:
            return None, generation, []
        group, docs = groups.frozen(d, number)
        if group["origin"] == origin and any(d.work.value(slot(doc["draft"]))[0] == "open" for doc in docs):
            return number, generation, groups.listing(d, number)
    return None, generation, []


def targets(d, requested):
    names = permission.seats(d, requested)
    # A grant can cover several messages. Pin all the pages of the roster
    # together in the single activation write.
    entries, checks = [], []
    for start in range(0, len(names), MAX_SEATS):
        seats, snap = roster(d.work, names[start:start + MAX_SEATS])
        entries.extend(seats)
        checks.extend(guards(snap))
    result = {s["name"]: {k: s[k] for k in ("team", "role", "client", "owner")}
              for s, _, _ in entries if s["role"] in pairing.EDITORS}
    require(result and (not requested or len(result) == len(names)), "select only enrolled editor seats")
    return result, checks


def authorize(d, hours=12, requested=None, *, number=None, hold=False, limits=None, excluded=(), collect=False,
              fixed=False, unattended=False):
    from factory.services import dispatch_approval as terminal, dispatch_groups as groups, dispatch_impact
    terminal.foreground()
    require(d.programs and type(hours) is int and 1 <= hours <= 24, "open a blanket window for 1 to 24 hours")
    require(type(unattended) is bool and (not unattended or (number and not intake(d))),
            "unattended mode requires --blanket --list L1 on the ordinary Pairs dispatcher")
    limits = policy.LIMITS if limits is None else limits
    policy.limits(limits, delegated=unattended)
    try:
        next(d.work.events(kind=policy.APPROVAL, limit=1, data=False), None)
    except itl.Refused as exc:
        if exc.reason != "undeclared":
            raise
        raise Problem(f"register {policy.APPROVAL} first · check itl work kinds") from None
    origin, _, _ = permission.origin(d)
    seats, _ = targets(d, requested)
    book = lists.frozen(d, number) if number else None
    guard = intake(d)
    source_checks = guard.book(book) if guard and book else []
    require(type(fixed) is bool, "invalid fixed queue choice")
    additions = None
    if not fixed and getattr(guard, "queue_enabled", False) is True:
        # Fence the signed queue state before observing the fixed-only switch, even without a book.
        if not book:
            source_checks = guard.guards()
        state, _ = guard.verifier.log.read()
        require(not state.disabled and type(state.fixed_only) is bool, "queue disabled or mode invalid")
        if not state.fixed_only:
            additions = identity(guard.context)
    require(not excluded or book and set(excluded) <= book["entries"].keys(), "name held entries in the opening list")
    omitted = [] if requested else sorted({r["event"]["data"]["seat"] for r in d.work.events(kind="PairAssigned")}
                                            - set(seats) - {origin["name"]})
    if book:
        require(book["origin"] == origin, "work list from another session")
        for entry in book["entries"].values():
            lists.intact(d, entry)
        for team in book["teams"].values():
            for member in team.values():
                if member["name"] in seats:
                    require(all(seats[member["name"]][k] == member[k] for k in ("client", "owner", "team")),
                            "queue owner changed since the list was frozen")
    previous, generation = d.work.value(GRANT)
    control = d.work.value(CONTROL)[1]
    _, count = d.work.value(COUNT)
    name = f"B{count+1}"
    if unattended:
        # Never import a draft that preceded this scope or its automatic release policy.
        group, waiting = None, []
        _, latest = d.work.value(groups.latest(origin["name"]))
    else:
        group, latest, waiting = waiting_group(d, origin)
    with permission.signer(d, GRANT, generation, "blanket-", BlanketKey) as (path, public):
        start = int(d.clock())
        grant = dict(format=policy.FORMAT, authority=SCOPE, scope=d.scope, number=name, origin=origin,
                     start=start, until=start+hours*3600, control=control, seats=seats, generation=generation+1,
                     public=public, signer=path.name, line=sources.tip(d), seq=d.work.ask({"status": {}})["seq"],
                     list=number, book=key(book) if book else None, hold=hold, limits=limits, waiting=group,
                     excluded=sorted(set(excluded)), omitted=omitted)
        if additions:
            grant.update(format=policy.ADDITIVE, additions=additions)
        if unattended:
            grant.update(format=policy.UNATTENDED, collectDecisions=True)
        if collect:
            grant["collectDecisions"] = True
        impact = dispatch_impact.inspect(d, previous) if previous else None
        terminal.display("\n".join(opening(d, grant, book, waiting, previous, impact=impact)))
        require(not impact or not impact.gaps, "Incomplete replacement evidence. Review again before signing.")
        ref = permission.signed(d, grant)
        if additions:
            _context(d, grant)
        current_origin, _, snap = permission.origin(d)
        actual, checks = targets(d, requested)
        for item in (book or {}).get("entries", {}).values():
            lists.intact(d, item)
        require(origin == current_origin and seats == actual and d.work.value(CONTROL) == (None, control)
                and start <= d.clock() < grant["until"], "window changed while signing")
        checks += [*source_checks, *guards(snap), itl.check(name=groups.latest(origin["name"]), generation=latest),
                   itl.put(window(name), ref, 0), itl.put(COUNT, count+1, count), itl.put(GRANT, ref, generation),
                   itl.put(LAST, ref, d.work.value(LAST)[1])]
        if group:
            checks.append(itl.put(keep(group), ref, 0))
        if impact:
            # Do not carry a pre-signature delivery state across an acknowledgment
            # or let one slip between the final observation and the replacement.
            current = dispatch_impact.inspect(d, previous)
            changed = "Replacement evidence changed. Review the window again before replacing it."
            require(current == impact and start <= d.clock() < grant["until"], changed)
            try:
                d.work.apply(*checks, expect=current.head)
            except itl.Refused as error:
                if error.reason == "headMoved":
                    raise Problem(changed) from None
                raise
        else:
            d.work.apply(*checks)
    retire(d, previous)
    terminal.display(f"{name} open until {utc(grant['until'])}. Keep one landing wait running.")


def deferred(d, doc):
    """Only an explicit ordinary approval can give an expired, unsigned draft a fresh deadline."""
    from factory.rules.pair_dispatch import deadline
    old = deadline(doc["packet"])
    if old > d.clock() or intake(d) or doc["group"].get("unattended"):
        return old
    ref = d.work.value(keep(doc["group"]["number"]))[0]
    if not ref:
        return old
    grant = verify(d, ref)
    if old <= grant["start"]:
        return old
    end = grant["until"]
    return end if d.clock() < end else max(old, end + 86400)


def details(doc, name=None, *, delegated=False):
    requests = doc["group"]["requests"]
    selected = []
    for s, req in zip(doc["packet"]["sections"], requests, strict=True):
        if not name or name in s["members"]:
            seats = [seat for seat in doc["recipients"] if seat["name"] in s["members"]]
            selected.append(policy.describe(req, seats, delegated=delegated))
    return selected


def has_selection(doc):
    return any("selection" in part for part in doc.get("group", {}).get("checked", {}).get("sections", ()))


def verify_message(d, raw, proof, ref):
    grant = verify(d, ref)
    m = BlanketKey(grant["public"], True).verify(raw, proof)
    info = m["blanket"]
    require("procedure" not in info or info["procedure"] == PROCEDURE, "unknown assignment procedure")
    doc = d.proposal(m["draft"])
    expected = doc["group"].get("checked", {}).get("sections")
    require(info["grant"] == ref and info["until"] == grant["until"] and info["hold"] == grant["hold"]
            and grant["start"] <= info["at"] < grant["until"] and info["at"] < m["expires"]
            and grant["origin"] == doc["origin"] and not m["edited"] and "renewed" not in m
            and d.work.value(keep(doc["group"]["number"]))[0] == ref and expected
            and len(expected) == len(m["sections"]), "wrong blanket approval")
    for seat in m["recipients"]:
        binding(grant, seat)
    delegated = policy.unattended(grant)
    require(doc["group"].get("unattended") == (ref if delegated else None), "wrong unattended scope")
    for part, basic in zip(expected, details(doc, delegated=delegated), strict=True):
        require(all(part[k] == v for k, v in basic.items()), "blanket section mismatch")
        if "selection" in part:
            require(grant["format"] == policy.ADDITIVE and part["category"] == "queue" and identity(part["selection"]),
                    "unexpected queue selection")
    return m


def binding(g, seat):
    target = g["seats"].get(seat["name"])
    require(target and all(seat[k] == v for k, v in target.items()), "outside the opening seats or changed recipient")


def check_sections(d, doc, g, ref, *, batch=None, name=None, use=None):
    if guard := intake(d):
        guard.validate(doc, use or ("offer" if batch else "issue"), name)
    frozen = doc["group"].get("checked", {})
    require(frozen.get("sections"), frozen.get("why", "missing a checked category at freezing"))
    now = sources.check(d, doc, g, ref, issued=batch, member=name)
    prior = [part for part, section in zip(frozen["sections"], doc["packet"]["sections"], strict=True)
             if not name or name in section["members"]]
    if policy.unattended(g) and name and len(prior) == 1 and prior[0]["category"] == "direction":
        # Before issue the full section must match. Delivery follows only this member's report.
        part, = prior
        require(name in part.get("reports", {}), "missing direction report evidence")
        prior = [dict(part, reports={name: part["reports"][name]})]
        if (len(now) == 1 and now[0].get("reports", {}).get(name) is not None and prior != now
                and dict(now[0], reports=prior[0]["reports"]) == prior[0]):
            raise Problem("report changed since this direction was frozen")
    require(prior == now and now, "source changed since freezing")
    return now


def review_reason(d, doc):
    """Recheck a retained source for the person even if an earlier check already held the message."""
    info = doc["group"]
    if not info.get("requests"):
        return "no declared source"
    reason = d.work.value(denied(doc["draft"]))[0]
    why = decode(d.vault.read(reason)) if reason else info.get("checked", {}).get("why")
    ref = d.work.value(keep(info["number"]))[0]
    try:
        g = verify(d, ref) if ref else None
        if info["checked"].get("sections"):
            check_sections(d, doc, g, ref)
        else:
            for section, req in zip(doc["packet"]["sections"], info["requests"], strict=True):
                if req.get("category") in ("defect", "finding"):
                    seats = [s for s in doc["recipients"] if s["name"] in section["members"]]
                    policy.describe(dict(req, sensitive="no"), seats)
                    sources.record(d, req["category"], req["reference"], sources.tip(d))
    except (Problem, OSError, ValueError, KeyError, TypeError) as exc:
        now = str(exc) if isinstance(exc, Problem) else "source unavailable"
        return f"{why} · now {now}" if why and why != now else now
    return why


def release_one(d, actor, doc, g, ref):
    from factory.services import dispatch_blanket_limits as limits, dispatch_history as history
    from factory.services.dispatch_standing import reservation
    from factory.rules.pair_dispatch import deadline, select
    who, checks = active(d, ref, g)
    require(actor == who, "only the authorized actions session can release")
    require(d.work.value(keep(doc["group"]["number"]))[0] == ref, "group outside this window")
    require(doc["origin"] == g["origin"], "different author")
    expires = deadline(doc["packet"])
    d.expiry(expires)
    checks.extend(guards(d.check_source(doc, doc["recipients"])))
    parts = details(doc, delegated=policy.unattended(g))
    checks.extend(limits.available(d, g, ref, parts, doc["recipients"], releasing=True))
    entries, snap = roster(d.work, [s["name"] for s in doc["recipients"]])
    checks.extend(guards(snap))
    for seat, (current_seat, _, owner) in zip(doc["recipients"], entries, strict=True):
        binding(g, seat)
        still_current(current_seat, seat)
        if d.programs:
            d.programs.check(d, seat["name"], owner)
    m = select(doc, expires)
    # An unrelated writer can invalidate this attempt, but can never permit a
    # source or a journal decision that changed across the actual signature.
    before = d.work.ask({"status": {}})["head"]
    checked = check_sections(d, doc, g, ref)
    if policy.unattended(g):
        from factory.services.dispatch_unattended import available
        available(d, g, ref, doc, checked)
    at = int(d.clock())
    require(at < g["until"], ENDED)
    m["blanket"] = dict(grant=ref, at=at, until=g["until"], hold=g["hold"])
    if any(part["category"] in policy.WORK for part in parts):
        m["blanket"]["procedure"] = PROCEDURE
    raw = canonical(m)
    signature = permission.sign_selection(d, g, BlanketKey, raw)
    verify_message(d, raw, signature, ref)
    batch, issuance = d.issuance(m, d.vault.save(signature), blanket_actor=actor)
    standing = d.work.value(lists.GRANT)[0]
    for part in checked:
        if part["category"] in policy.WORK:
            name = limits.lock("round", [part["team"], part["round"]])
            checks.append(reservation(d, standing, name, batch))
        if part["category"] == "queue":
            name = history.taken(part["source"].split()[1])
            checks.append(reservation(d, standing, name, batch))
    check_sections(d, doc, g, ref)
    d.expiry(expires)
    require(at <= d.clock() < g["until"], ENDED)
    d.work.apply(*checks, *issuance, expect=before)
    return batch


def denied(draft):
    return GRANT + "/reason/" + draft


def release(desk, actor, selector):
    from factory.services import dispatch_groups as groups, dispatch_wait as wait
    from factory.services.dispatch_delivery import reconcile
    from factory.services.dispatch_routes import offer
    from factory.services.dispatch_close import Finished, COMPLETE
    d = desk.d
    g, ref = current(d)
    require(g, ENDED)
    who, _ = active(d, ref, g)
    require(actor == who, "only the authorized actions session can release")
    number, indices = groups.parse(selector)
    group, docs = groups.frozen(d, number)
    require(group["origin"] == g["origin"] and d.work.value(keep(number))[0] == ref,
            "group outside this window")
    require(all(i <= len(docs) for i in indices), "no such message in this group")
    lines, batches, watching = [], [], False
    if policy.unattended(g):
        from factory.services.dispatch_unattended import defer
        require(group.get("unattended") == ref, "group from another window")
        if not indices:
            for i, _ in enumerate(group["yours"], 1):
                lines.append(defer(d, actor, g, ref, f"{number}-direct-{i}", "direct channel only"))
    for i, doc in enumerate(docs, 1):
        if indices and i not in indices:
            continue
        name = groups.label(doc)
        draft = doc["draft"]
        if d.work.value(slot(draft)) != ("open", 1):
            lines.append(f"{name} · already decided. No repeat.")
            continue
        try:
            batch = reconcile(release_one)(d, actor, doc, g, ref)
        except (Problem, itl.WorkError, OSError, KeyError, ValueError, TypeError) as exc:
            if d.work.value(slot(draft)) != ("open", 1):
                lines.append(f"{name} · already decided. No repeat.")
                continue
            why = str(exc) if isinstance(exc, Problem) else "evidence unavailable or state changed"
            if isinstance(exc, Finished) or why.endswith(COMPLETE):
                lines.append(f"{name} · {why} · nothing sent")
                continue
            if why.startswith("waiting for the landing"):
                lines.append(f"{name} · not now, try again after the landing · {why}")
                continue
            if isinstance(exc, itl.WorkError) or any(word in why for word in (
                    "moved", "moving", "unconfirmed message", "changed during lookup")):
                lines.append(f"{name} · not now, try again · {why}")
                continue
            if policy.unattended(g):
                if why.startswith("pair still active"):
                    lines.append(f"{name} · retry release after both close · {why}")
                else:
                    lines.append(defer(d, actor, g, ref, name, why))
                continue
            if intake(d) or has_selection(doc):
                lines.append(f"{name} · held · {why}")
                continue
            reason = denied(draft)
            try:
                d.work.apply(itl.put(reason, d.vault.save(canonical(why)), d.work.value(reason)[1]))
            except itl.Refused:
                pass
            lines.append(f"{name} · needs your approval · {why}")
            continue
        batches.append((name, batch))
        lines.extend(offer(desk, batch, advisor=actor))
        rows = desk.status(batch)
        watching |= wait.needs_watch(rows)
        if any(r["route"] == "relay" and r["state"] == "waiting" and r["availability"] == "open" for r in rows):
            from factory.services.dispatch_approval import executable
            lines.append(f"{executable(d)} relay {batch}")
    if watching:
        lines.append("Keep one background wait running · " + wait.watch_line(d))
    # The offer above is the single source of raw paste lines.
    return lines + groups.receipts(desk, batches, include_pastes=False), batches


def gate(d, m, batch, seat):
    """At the last gate re-read the source for this recipient, including after a delayed landing."""
    from factory.services import dispatch_blanket_limits as limits
    ref = m["blanket"]["grant"]
    grant = verify(d, ref)
    _, checks = active(d, ref, grant)
    doc = d.proposal(m["draft"])
    parts = check_sections(d, doc, grant, ref, batch=batch, name=seat["name"])
    checks.extend(limits.available(d, grant, ref, parts, [seat], releasing=False))
    require(d.clock() < grant["until"], ENDED)
    return checks


def status(d, m, batch):
    from factory.services import dispatch_blanket_limits as limits
    blocked = {}
    try:
        ref = m["blanket"]["grant"]
        g = verify(d, ref)
        active(d, ref, g)
        stopped, reason, _, _ = limits.inspect(d, g, ref)
        if reason:
            return {s["name"]: "blanket stopped" for s in m["recipients"]}
        doc = d.proposal(m["draft"])
        for seat in m["recipients"]:
            if seat["team"] in stopped:
                blocked[seat["name"]] = "pair stopped"
                continue
            try:
                check_sections(d, doc, g, ref, batch=batch, name=seat["name"])
            except (Problem, OSError, ValueError, KeyError, TypeError):
                blocked[seat["name"]] = "source changed"
    except Problem:
        return {s["name"]: "permission closed" for s in m["recipients"]}
    return blocked


def reader(d, m, seat, confirmation, pages):
    from factory.services.dispatch_terminal import quoted
    from factory.rules.pair_dispatch import instructions
    index = next(i for i, s in enumerate(m["sections"]) if seat["name"] in s["members"])
    part = m["group"]["checked"]["sections"][index]
    info = m["blanket"]
    attribution = "Filip has not read this"
    if part["category"] == "queue" and "selection" in part:
        attribution = f"Filip selected the work · main:18 assigned it · selection {identity(part['selection'])}"
    terms = QUICK_WORK if part["category"] in policy.WORK and info.get("procedure") == PROCEDURE else EARLIER_WORK
    lines = [f"{policy.HEADER} until {utc(info['until'])} · {attribution}",
             f"Source: {part['source']} · checked at {utc(info['at'])}",
             f"For {seat['name']} · {part['team']}/{part['round']} · Delivery {seat['delivery']}",
             f"{terms} No landing, push, publication, installation, permission, rule change or exception.",
             "If a step needs a user decision, leave it and ask the user."]
    delegated = m["group"].get("unattended")
    if delegated:
        lines[-1] = ("main:18 may choose implementation and sequencing within the signed work pages. "
                     "Report out-of-scope choices as waiting for later review. Preserve holds and stricter terms.")
    if part["category"] in policy.WORK:
        lines.append(f"Start round {part['round']} · " +
                     ("Landing waits for the user's release." if info["hold"] else "Normal develop landing by window 0."))
        lines.append("Work only within the verified source. Leave any other request and report it.")
    elif part["category"] == "close":
        lines.append("Check the landing. Sync, settle advice and close this round. Keep the workspace. Start no new work.")
        lines.append("Keep handoff or reviewed as the last report before closing.")
        if confirmation:
            lines.append(confirmation.rstrip())
        return "\n".join(lines)
    elif delegated:
        lines.append("Routine instruction from main:18 for this round only. Start no new work.")
    else:
        lines.append("This only answers the question. It starts no new work and decides nothing.")
    if confirmation:
        lines.append(confirmation.rstrip())
    lines.extend(quoted(text) for text in instructions(m, seat["name"]))
    lines.extend("Work file on the writer line · " + path for path in part.get("targets", []))
    for page in part["pages"]:
        data = d.vault.read(page["digest"])
        body = data.decode().expandtabs()
        lines.append("Frozen source · " + page["name"])
        lines.append(quoted("".join(c if c.isprintable() or c == "\n" else " " for c in body))
                     if len(body) <= 16000 else f"Verified copy · {d.vault.folder / page['digest']}")
    lines.extend(pages)
    return "\n".join(lines)
