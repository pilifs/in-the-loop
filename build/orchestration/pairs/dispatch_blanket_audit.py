"""Human audit views. Hold decisions come only from signed starts and signed terminal releases."""
from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.refs import key
from factory.base.problem import Problem
from factory.rules import blanket as policy
from factory.rules.pair_dispatch import decode, label, require
from factory.services import dispatch_blanket as window, dispatch_blanket_limits as limits, dispatch_line as line
from factory.services import dispatch_groups as groups, dispatch_permission as permission, dispatch_sources as sources
from factory.services.dispatch_terminal import quoted
from factory.services.pair_dispatch import CONTROL, Dispatch, slot

LIFT = "pairs.dispatch.lift/1"


def lift_key(batch, team, number):
    return window.GRANT + "/lift/" + key([batch, team, number])


def held(d, batch, grant, team, number):
    ref, _ = d.work.value(lift_key(batch, team, number))
    if not ref:
        return True
    proof = window.read_signed(d, ref)
    require(proof == dict(format=LIFT, scope=d.scope, batch=batch, grant=grant, team=team, round=number),
            "invalid release of a landing hold")
    return False


def archive(desk, grant):
    """Verify old signatures with the original scope. This reader has no transport."""
    from factory.services.dispatch_delivery import Deliveries
    d = desk.d
    if grant["scope"] == d.scope:
        return desk
    return Deliveries(Dispatch(d.work, d.vault, grant["scope"], d.verifier, clock=d.clock))


def unstarted(d, batch, m, part):
    """An expired reservation without even one offer cannot hold another channel's later start."""
    ref = m["blanket"]["grant"]
    seats = [s for s in m["recipients"] if s["team"] == part["team"]]
    now = d.clock()
    selected, grant, *rows = d.work.ask({"value": slot(m["draft"])}, {"value": window.GRANT},
                                         *({"show": s["delivery"]} for s in seats))["answers"]
    states = [row["command"]["state"] for row in rows]
    ended = (m.get("scope", d.scope) != d.scope
             or (selected["value"], selected["generation"]) != (batch, 2)
             or grant["value"] != ref
             or now >= min(m["expires"], m["blanket"]["until"]))
    if all(s in ("pending", "withdrawn") for s in states):
        return all(s == "withdrawn" for s in states) or d.programs is None or ended
    return (bool(m.get("group", {}).get("unattended")) and ended
            and all(s in ("pending", "withdrawn", "accepted", "offered") for s in states))


def hold_entries(desk, event, *, verified=None):
    d = desk.d
    ref, batch = event["data"]["grant"], event["id"]
    grant = verified.get(ref) if verified is not None else None
    if grant is None:
        grant = window.verify(d, ref, historical=True)
        if verified is not None:
            verified[ref] = grant
    if not grant["hold"]:
        return
    reader = archive(desk, grant)
    m = reader.manifest(batch)
    for part in m["group"]["checked"]["sections"]:
        team, number = part["team"], part["round"]
        if part["category"] not in policy.WORK or not held(reader.d, batch, ref, team, number):
            continue
        if unstarted(d, batch, m, part):
            continue
        item = dict(window=grant["number"], team=team, round=number, batch=batch)
        # Show discrepancies without transferring a hold to an unrelated round.
        for seat in m["recipients"]:
            if seat["team"] == team and seat["role"] == "worker":
                member = d.work.value(pairing.active(seat["name"]))[0]
                if member:
                    assigned = pairing.event(d.work, member, "PairAssigned")
                    item["current"] = assigned["data"]["round"]
                    last = next(d.work.events(kind="PairHandoff", member=member, newest=True, limit=1), None)
                    if last:
                        item["revision"] = last["event"]["data"].get("revision")
        yield item


def holds(desk, *, grant=None):
    """Fail closed on unavailable evidence, even after the author has gone away."""
    d = desk.d
    before = d.work.ask({"status": {}}, {"value": CONTROL})
    status, control = before["answers"]
    require(not status["paused"], "no landing answer while the journal is paused")
    # Only the successful signature check of an immutable opening is shared
    # within this scan. Each batch and lift still needs its own evidence.
    result, missing, verified = [], [], {}
    for row in d.work.events(kind=policy.APPROVAL, **({"grant": grant} if grant else {})):
        try:
            result.extend(hold_entries(desk, row["event"], verified=verified))
        except (Problem, KeyError, ValueError, TypeError, OSError):
            missing.append(row["event"]["id"])
    if missing:
        known = [f"HOLD · {r['window']} · {r['team']} · {r['round']}" for r in result]
        raise Problem("\n".join([*known, "Incomplete landing evidence. Do not land. Ask the user.",
                                 *("Cannot verify " + batch for batch in missing)]))
    # A concurrent new start cannot silently disappear from the answer.
    latest = d.work.ask({"status": {}}, {"value": CONTROL},
                        {"list": {"keys": {"kind": policy.APPROVAL}, "after": before["seq"], "limit": 1}})
    state, current, added = latest["answers"]
    require(not state["paused"] and current == control and not added["events"], "landing evidence moved, retry")
    return result


def held_rounds(desk, grant, ref):
    if not grant.get("hold"):
        return {}
    result = {}
    for row in holds(desk, grant=ref):
        team, number = row["team"], row["round"]
        result[team + "/" + number] = f"{team}/{number} · only Filip can lift with dispatch lift {row['window']} {team} {number}"
    return result


def lift(desk, name, team, number):
    from factory.services import dispatch_approval as terminal
    terminal.foreground()
    d = desk.d
    grant, _ = d.work.value(window.window(name))
    require(grant, "unknown blanket window")
    scope = window.verify(d, grant, historical=True)["scope"]
    matches = [r for r in holds(desk, grant=grant) if (r["window"], r["team"], r["round"]) == (name, team, number)]
    require(len(matches) == 1, "no unique held start for this window, team and round")
    batch = matches[0]["batch"]
    terminal.display(f"Remove the landing hold for {name} · {team}/{number} · {batch}\n"
                     "This leaves review and window 0's ordinary checks in place. Ctrl-C cancels.")
    ref = permission.signed(d, dict(format=LIFT, scope=scope, batch=batch, grant=grant,
                                   team=label(team), round=label(number)))
    d.work.apply(itl.put(lift_key(batch, team, number), ref, 0))
    terminal.display("Hold released for " + team + "/" + number)


def access(d, actor):
    if actor.get("kind") == "person":
        from factory.services.dispatch_signing import terminal
        terminal()
    else:
        _, caller, _ = permission.origin(d)
        require(actor == caller, "only the actions advisor or the person can show this report")


def state(d, g, ref, *, latch=False):
    if g["scope"] != d.scope:
        return False, "ended · previous activation"
    try:
        window.active(d, ref, g)
    except Problem:
        return False, "expired" if d.clock() >= g["until"] else "closed or replaced"
    blocked, reason, _, _ = limits.inspect(d, g, ref, latch=latch)
    if reason:
        return False, "stopped · " + reason
    suffix = " · blocked " + ", ".join(sorted(blocked)) if blocked else ""
    return True, "open until " + permission.utc(g["until"]) + suffix


def milestones(d, grant, ref):
    """Revisit current reports even if the merge occurred after the last journal event."""
    targets = {}
    for _, m in limits.approvals(d, ref):
        for part, section in zip(m["group"]["checked"]["sections"], m["sections"], strict=True):
            if part["category"] in policy.WORK:
                for name in section["members"]:
                    member = key(["assignment", name, part["team"], part["round"]])
                    targets[member] = (part["team"], part["round"], name)
    requests = [{"list": dict(keys=dict(kind="PairHandoff", member=member), newest=True, limit=1)}
                for member in targets]
    rounds = {}
    for member, row in zip(targets, limits.snapshot(d.work, requests), strict=True):
        if not row["events"]:
            continue
        event = row["events"][0]["event"]
        team, number, name = targets[member]
        seat = grant["seats"][name]
        if event["inputs"] != [member] or pairing.session(event["actor"]) != "pairs/session/" + seat["owner"]:
            continue
        data = event["data"]
        rounds.setdefault((team, number), {})[seat["role"]] = data
        if data["state"] in ("waiting", "blocked"):
            yield event["id"], f"{team}/{number} · {name} {data['state']} · question {event['id']} · dispatch show blanket"
    for (team, number), reports in rounds.items():
        if not all(role in reports for role in pairing.EDITORS):
            continue
        work, review = reports["worker"], reports["reviewer"]
        revision = work.get("revision")
        if work["state"] == review["state"] == "closed":
            yield [team, number, "closed"], f"{team}/{number} · both closed · check availability for the next start"
        elif (work["state"] == "handoff" and review["state"] == "reviewed" and revision
              and work.get("base") and work["base"] != revision and revision == review.get("revision")
              and not line.missing(d, [revision])):
            yield [team, number, revision], f"{team}/{number} · reviewed and landed {revision} · check review before close"
    for row in d.work.events(kind="PairAdvice", recipient=grant["origin"]["assignment"], after=grant["seq"]):
        yield row["event"]["id"], "A Pairs note for the actions advisor is held until the next Pairs stop."


def updates(d, actor, *, pairs=None):
    ref = d.work.value(window.LAST)[0]
    if not ref:
        return [], None, []
    grant = window.verify(d, ref, historical=True)
    access(d, actor)
    running, text = state(d, grant, ref, latch=True)
    marker = limits.lock(ref, "notice")
    old, version = d.work.value(marker)
    # Closing or stopping early and then reaching the deadline is one end.
    current = key(text if running else "ended")
    status = f"Blanket {grant['number']} · {text}"
    lines, changes = [], []
    if current != old and (not running or "blocked" in text):
        lines.append(status + " · check dispatch show blanket")
        changes.append(itl.put(marker, current, version))
    if running:
        from factory.services.dispatch_decisions import notifications
        extra, writes = notifications(d, grant, ref)
        lines.extend(extra)
        changes.extend(writes)
        if pairs is not None:
            from factory.services.dispatch_close import window_pairs
            pairs.extend(window_pairs(grant))
        notices = {limits.lock(ref, ["notice", token]): line for token, line in milestones(d, grant, ref)}
        seen = limits.snapshot(d.work, [{"value": k} for k in notices])
        for name, row in zip(notices, seen, strict=True):
            if not row["value"]:
                lines.append(notices[name])
                changes.append(itl.put(name, True, 0))
    return lines, status if running else None, changes


def landing(d, m, batch, part):
    team, number = part["team"], part["round"]
    if m["blanket"]["hold"] and held(d, batch, m["blanket"]["grant"], team, number):
        if unstarted(d, batch, m, part):
            return "never offered"
        return "landing waits for the user"
    try:
        _, review = sources.reviewed(d, dict(team=team, round=number))
    except Problem:
        return "no matching review yet"
    revision = review["event"]["data"]["revision"]
    head = line.tip(d)
    if head and (span := line.replay(d, revision, head.decode("ascii"))):
        revision = span[0]
    if line.git(d, "merge-base", "--is-ancestor", revision, "refs/remotes/origin/develop") is None:
        return "awaiting develop" if not line.missing(d, [revision]) else "not confirmed on develop"
    return "on develop · https://github.com/pilifs/in-the-loop/commit/" + revision


def questions(d, grant):
    for name in grant["seats"]:
        assignment = d.work.value(pairing.active(name))[0]
        if not assignment:
            continue
        try:
            row = sources.latest(d, d.work.show(assignment))
            event = row["event"]
            if event["data"]["state"] in ("waiting", "blocked"):
                try:
                    text = sources.report(d, row).decode().expandtabs()
                except (Problem, KeyError, OSError, ValueError):
                    yield f"{name} · {event['id']} · {event['data']['state']} · no report text"
                    continue
                safe = "".join(c if c.isprintable() or c == "\n" else " " for c in text)
                yield f"{name} · {event['id']}\n" + quoted(safe)
        except (Problem, KeyError, OSError, ValueError):
            continue


def excerpt(d, part, page):
    raw = d.vault.read(page["digest"])
    if part["category"] == "defect":
        record = decode(raw)
        text = " · ".join(str(record[k]) for k in ("symptom", "next") if record.get(k))
    elif part["category"] == "finding":
        lines = raw.decode().splitlines()
        text = " · ".join([lines[0], *(s for s in lines[1:] if "**Needs**" in s)])
    else:
        text = " ".join(raw.decode().splitlines())
    return quoted("".join(c if c.isprintable() else " " for c in text)[:240])


def accounting(d, grant, ref, *, events=False):
    """Count the decision once per message, then the individual command outcomes."""
    from collections import Counter
    from factory.services import dispatch_history as history
    decisions = list(limits.approvals(d, ref))
    rounds, sources_used, results = Counter(), Counter(), Counter()
    queries, targets, ledger = [], [], []
    for batch, message in decisions:
        code = groups.label(message)
        if events:
            ledger.append(f"{code} · signed {permission.utc(message['blanket']['at'])} · batch {batch}")
        for part in message["group"]["checked"]["sections"]:
            if part["category"] in policy.WORK:
                rounds[part["team"]] += 1
            sources_used[part["source"]] += 1
        for seat in message["recipients"]:
            targets.append((seat, message))
            queries.extend([{"show": seat["delivery"]}, {"value": history.offered(seat["delivery"])}])
    rows = limits.snapshot(d.work, queries)
    for seat, message in targets:
        row, start = next(rows), next(rows)["value"]
        command = row["command"]
        state = command["state"]
        require(row["event"]["id"] == seat["delivery"] and row["event"]["data"]["manifest"] == key(message),
                "inconsistent delivery evidence")
        results[state] += 1
        if state == "pending":
            _, section = line.section_for(message, seat["name"])
            if section.get("after"):
                results["conditional"] += 1
        if events:
            at = " · attempt " + permission.utc(start) if start is not None else ""
            receipt = " · receipt " + command["answer"] if command.get("answer") else ""
            ledger.append(f"{groups.label(message)} · {seat['name']} · {seat['delivery']} · {state}{at}{receipt}")
    cap = grant["limits"]
    attempts = results["unknown"] + results["attempting"]
    delivered = sum(results[k] for k in ("read", "completed", "offered", "accepted"))
    lines = [f"Signed {len(decisions)}/{cap['messages']} messages · {sum(rounds.values())} starts "
             f"(cap {cap['rounds']} per pair) · {sum(sources_used.values())} sections (cap {policy.source_summary(grant)})",
             f"Recipients {len(targets)} · offered or collected {delivered} · acknowledged {results['completed']} "
             f"· uncertain {attempts} · not offered {results['pending']} ({results['conditional']} conditional) "
             f"· withdrawn {results['withdrawn']}"]
    if events:
        lines.extend(f"Starts · {team} {n}/{cap['rounds']}" for team, n in sorted(rounds.items()))
        lines.extend(f"Sections · {source} {n}/{policy.source_limit(cap, source)}" for source, n in sorted(sources_used.items()))
        lines.extend(ledger)
    return lines


def report(desk, actor, name="blanket"):
    from factory.services.dispatch_close import COMPLETE, half_closed, window_pairs
    d = desk.d
    access(d, actor)
    ref = d.work.value(window.LAST if name == "blanket" else window.window(name))[0]
    if not ref:
        return ["No blanket window recorded.", *window.queued(d)]
    grant = window.verify(d, ref, historical=True)
    running, status = state(d, grant, ref)
    waiting = ["Held for Filip · " + text for text in held_rounds(desk, grant, ref).values()]
    log = []
    readers = {ref: archive(desk, grant)}
    total = d.work.value(groups.COUNTER)[0] or 0
    kept = limits.snapshot(d.work, [{"value": window.keep(n)} for n in range(1, total+1)])
    for n, row in enumerate(kept, 1):
        if not row["value"] or (row["value"] != ref and name != "blanket"):
            continue
        if row["value"] not in readers:
            readers[row["value"]] = archive(desk, window.verify(d, row["value"], historical=True))
        reader = readers[row["value"]]
        group, docs = groups.frozen(reader.d, n)
        own = row["value"] == ref
        for word in group["yours"]:
            if own:
                waiting.append(f"{n} · direct channel only\n" + quoted(word))
        for doc in docs:
            draft, info = doc["draft"], doc["group"]
            code = groups.label(doc)
            targets = ", ".join(doc["packet"]["seats"])
            selected = d.work.value(slot(draft))[0]
            if selected == "open":
                until = window.deferred(reader.d, doc)
                if until <= d.clock():
                    if own:
                        log.append(f"{code} · {targets} · expired unsigned draft")
                    continue
                if reader is not desk:
                    waiting.append(f"{code} · {targets} · previous activation · ask for a fresh draft\n"
                                   + quoted(doc["packet"]["message"]))
                    continue
                why = window.review_reason(d, doc)
                if why and why.endswith(COMPLETE):
                    if own:
                        log.append(f"{code} · {targets} · {COMPLETE} · no notice needed")
                    continue
                if why and why.startswith("waiting for the landing") and running and own:
                    log.append(f"{code} · {targets} · {why} · retry release after landing")
                    continue
                if window.has_selection(doc):
                    waiting.append(f"{code} · {targets} · {why or 'not released'} · check the queue receipt and window")
                    continue
                note, available = groups.personal_status(d, doc)
                action = f" · /dispatch-approve {code}" if available else ""
                waiting.append(f"{code} · {targets} · {why or 'not released'} · {permission.utc(until)}\n"
                               f"  /dispatch-show {n}{action}" + ("\n  " + note if note else ""))
                continue
            if not own:
                continue
            if selected == "cancelled":
                prior = groups.Cancelled(draft).for_display(d.work)
                if prior == "cancelled":
                    log.append(f"{code} · {targets} · cancelled")
                    continue
                selected = prior
            if selected == "withdrawn":
                log.append(f"{code} · {targets} · withdrawn")
                continue
            m = reader.manifest(selected)
            event = d.work.show(selected)
            when = permission.utc(event["recorded"]["at"] // 1000)
            if "blanket" not in m:
                log.append(f"{code} · {when} · {targets} · ordinary approval")
                continue
            require(m["blanket"]["grant"] == ref, "window mismatch")
            rows = reader.status(selected)
            where = f"dispatch show {n}" if reader is desk else "previous activation"
            states = {r["name"]: r["state"] + (" · " + r["availability"] if r["availability"] != "open" else "")
                      for r in rows}
            for r in rows:
                if r["state"] == "waiting" and r["availability"] in (
                        "source changed", "pair stopped", "blanket stopped", "permission closed",
                        "recipient changed", "sender changed", "stale", "expired"):
                    waiting.append(f"{code} · {r['name']} · {r['availability']} · check {where} before a fresh draft")
            log += [f"{code} · {permission.utc(m['blanket']['at'])} · {where}",
                    quoted(doc["packet"]["message"]), quoted(doc["packet"]["everybody"])]
            for part, section in zip(info["checked"]["sections"], m["sections"], strict=True):
                log += [f"{part['team']}/{part['round']} · " + ", ".join(f"{p} {states[p]}" for p in section["members"]),
                        "Source · " + part["source"], quoted(section["text"])]
                if part.get("selection"):
                    log.append("Filip's selection · " + part["selection"] + " · assigned by main:18")
                if part.get("authorizedBy"):
                    log.append("Started by batch " + part["authorizedBy"])
                if part["category"] in policy.WORK:
                    log.append(landing(reader.d, m, selected, part))
                for page in part["pages"]:
                    log.append(excerpt(d, part, page))
    remaining = [text for _, text, _ in half_closed(d, window_pairs(grant))] if running else []
    from factory.services import dispatch_ready as ready, dispatch_decisions as decisions
    entries = accounting(d, grant, ref, events=True)
    return [f"Blanket {grant['number']} · {status}", *decisions.mode(d, grant, ref, running),
            f"Check replacement consequences without message text · dispatch show {grant['number']} --impact",
            *entries[:2], *window.queued(d, grant, ref), "Waiting for you", *(waiting or ["None."]),
            "Waiting reports", *(list(questions(d, grant)) or ["None."]), *remaining,
            *ready.permissions(d, after=grant["until"]),
            "An independent list keeps its own deadline. A grant never extends this window.",
            "A signature counts even if no offer follows. A prior offer may be read or acknowledged later.",
            "Writer-line integration, develop and publication are separate. This report cannot prove publication.",
            "Decisions and delivery", *(log or ["None."]), "Receipt ledger", *entries[2:]]
