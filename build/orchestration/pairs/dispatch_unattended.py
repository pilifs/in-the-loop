"""Ordinary decisions within the operator's signed list, attributed to the actions advisor."""
from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.rules.pair_dispatch import canonical, require
from factory.services import dispatch_blanket_limits as limits, dispatch_history as history
from factory.services import dispatch_sources as sources
from factory.services.pair_dispatch import slot


def prior_start(d, ref, batch, *, queue=None, current=None):
    """Trace a follow-up to the original Q or an instruction to this exact round."""
    from factory.services.dispatch_delivery import Deliveries
    require(batch, "no recorded start for this work")
    message = Deliveries(d).manifest(batch)
    require(message.get("blanket", {}).get("grant") == ref
            and d.work.value(slot(message["draft"])) == (batch, 2), "start outside this window or cancelled")
    matches = []
    for part, section in zip(message["group"]["checked"]["sections"], message["sections"], strict=True):
        if current:
            match = part["category"] in ("queue", "followup") and (part["team"], part["round"]) == current
        else:
            match = part["category"] == "queue" and part["queue"] == queue
        if match:
            matches.append((part, section))
    require(len(matches) == 1, "no unique commissioned start")
    (part, section), = matches
    require(not queue or part["queue"] == queue, "this round belongs to a different Q")
    members = sources.assignment(d, part["team"], part["round"])
    by_name = {r["event"]["data"]["seat"]: r for r in members.values()}
    require(set(section["members"]) == by_name.keys(), "different commissioned members")
    sources.verify_reads(d, by_name, message, part["team"], d.work.show(batch)["seq"])
    return part["queue"], members


def report_pin(d, row):
    """An empty journal tail after join is distinct from a failed read."""
    latest = sources.latest(d, row, allow_initial=True)
    if latest is None:
        return None, None
    event = latest["event"]
    return event["id"], event["data"]["state"]


def scope(d, grant, ref, req, info, seats, *, recipient=None):
    """Resolve only the signed pages. No new task, team or permission comes from an attachment."""
    category, value = req["category"], req["reference"]
    team, number = info["team"], info["round"]
    if category == "followup":
        queue = value
        batch = d.work.value(history.taken(queue))[0]
        prior_start(d, ref, batch, queue=queue)
        info["authorizedBy"] = batch
    else:
        batch = d.work.value(limits.lock("round", [team, number]))[0]
        expected = value["queue"] if category == "answer" else value if category == "direction" else None
        queue, members = prior_start(d, ref, batch, queue=expected, current=(team, number))
        info["authorizedBy"] = batch
        if category == "close":
            return []
        for row in members.values():
            member = row["event"]
            name = member["data"]["seat"]
            require(d.work.value(pairing.active(name))[0] == member["id"], "the commissioned pair is no longer active")
            if (category == "direction" and (recipient is None or recipient == name)
                    and any(s["name"] == name for s in seats)):
                report_id, state = report_pin(d, row)
                info.setdefault("reports", {})[name] = report_id
                require(state not in ("waiting", "blocked"),
                        "use an answer with the exact waiting report")
    return sources.queue_pages(d, grant, grant["list"], queue, info, seats)


def available(d, grant, ref, doc, parts):
    """Called under the issue head fence. A parked question cannot silently become an answer."""
    from factory.services import dispatch_decisions as decisions, dispatch_groups as groups
    recorded = decisions.latest(d, grant, ref)
    require(groups.label(doc) not in recorded, "already parked")
    for part, section in zip(parts, doc["packet"]["sections"], strict=True):
        if part["category"] in ("queue", "followup"):
            for name in section["members"]:
                require(not d.work.value(pairing.active(name))[0], "pair still active · " + name)
        elif part["category"] == "answer":
            require(part["source"].split()[1] not in recorded, "question parked for the person")


def retired(d, m, seat):
    """An unread unattended answer or direction ends once its round or pinned report has moved on."""
    if not m.get("group", {}).get("unattended"):
        return False
    from factory.services import dispatch_line as line
    index, _ = line.section_for(m, seat["name"])
    part = m["group"]["checked"]["sections"][index - 1]
    category = part["category"]
    if category not in ("answer", "direction"):
        return False
    try:
        members = sources.assignment(d, part["team"], part["round"])
        for row in members.values():
            member = row["event"]
            if d.work.value(pairing.active(member["data"]["seat"]))[0] != member["id"]:
                return True
        if category == "answer":
            question_id = part["source"].split()[1]
            question = d.work.show(question_id)
            if not question or question["event"]["kind"] != "PairHandoff":
                return False
            member = next((r for r in members.values()
                           if r["event"]["id"] == question["event"]["data"]["member"]), None)
            if not member:
                return False
            return sources.latest(d, member)["event"]["id"] != question_id
        member = members[seat["role"]]
        if member["event"]["id"] != seat["assignment"]:
            return False
        report_id, _ = report_pin(d, member)
        # Only a later report proves supersession. A missing earlier record is an evidence gap.
        return report_id is not None and report_id != part["reports"][seat["name"]]
    except (Problem, itl.WorkError, KeyError, TypeError, ValueError):
        return False
    return False


def defer(d, actor, grant, ref, source, why):
    """Use the existing durable question history, including direct items with no draft."""
    from factory.services import dispatch_decisions as decisions
    from factory.services.dispatch_delivery import reconcile
    try:
        if source in decisions.latest(d, grant, ref):
            return f"{source} · already parked · dispatch decisions {grant['number']}"
        note = dict(source=source, reason=" ".join(why.split()).encode()[:512].decode(errors="ignore"),
                    decision="Does this need separate review or a change of scope?",
                    resume="Check dispatch show " + source.split("-")[0] + " and the original evidence.")
        result = reconcile(decisions.record)(d, actor, grant, ref, decisions.parse(canonical(note)))
    except (Problem, itl.WorkError, OSError, KeyError, ValueError, TypeError) as exc:
        detail = str(exc) if isinstance(exc, Problem) else "journal or evidence unavailable"
        return f"{source} · {why} · could not record ({detail}) · check dispatch window and park separately"
    return f"{result} · {why}"
