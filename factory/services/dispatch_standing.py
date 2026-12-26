"""Sign one derived selection. Both the reader and the last offer check its authority."""
from __future__ import annotations

import re
import uuid

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import pair_dispatch as rules, standing as policy
from factory.rules.pair_dispatch import canonical, require
from . import dispatch_history as history, dispatch_line as line, dispatch_list as lists
from . import dispatch_permission as permission
from .dispatch_files import read_file
from .pair_dispatch import event, guards, roster, slot


class Outside(Problem):
    """Only a fresh ordinary approval can cover this requested work."""


def checked_pair(d, ref, book, team):
    require(team in book["teams"], "pair outside the signed list")
    names = book["teams"][team]
    for seat in names.values():
        if d.work.value("pairs/owner/" + seat["name"])[0] != "pairs/session/" + seat["owner"]:
            history.pause(d, ref, seat["name"] + " · recipient changed")
    actual, snapshot = lists.pair(d, [names[k]["name"] for k in pairing.EDITORS])
    if actual != names:
        history.pause(d, ref, team + " · recipient changed")
    return guards(snapshot)


def latest(work, ref):
    """A later working report invalidates an earlier handoff. Closing preserves its evidence."""
    rows = work.events(kind="PairHandoff", member=ref, newest=True)
    last = next(rows, None)
    data = last["event"]["data"] if last else {}
    if data.get("state") == "closed":
        previous = next(rows, None)
        data = previous["event"]["data"] if previous else {}
    return data, itl.check(keys=dict(kind="PairHandoff", member=ref), after=last["seq"] if last else 0)


def previous(d, req, members, *, expected=None):
    """Use the original assignments even if one recipient has already joined the new round."""
    kind = req["kind"]
    closed = [not d.work.value(pairing.active(name))[0] for name in members]
    if kind == "ask":
        require(not any(closed), "questions need a running round")
        return None, []
    if kind == "start" and all(closed) and not expected:
        return None, []
    require(kind != "close" or not all(closed) or expected, "the round is already closed")
    checks, reports = [], []
    for member in members.values():
        report, check = latest(d.work, member)
        checks.append(check)
        reports.append(report)
    worker, reviewer = reports
    rev = worker.get("revision")
    require(worker.get("state") == "handoff" and reviewer.get("state") == "reviewed" and rev
            and worker.get("base") and worker["base"] != rev
            and all(worker.get(k) == reviewer.get(k) for k in ("base", "revision", "phase")),
            "need a current handoff and matching review, or a closed previous round")
    require(not expected or rev == expected, "the handed-over revision changed")
    return rev, checks


def reservation(d, ref, name, batch):
    """Only a completely unoffered, retired selection can give back an entry or a team."""
    old, generation = d.work.value(name)
    if old:
        row = d.work.show(old)
        require(row and row["event"]["kind"] == history.APPROVAL, "entry already assigned")
        m = rules.decode(d.vault.read(row["event"]["data"]["manifest"]))
        states = [r["command"]["state"] for r in d.work.ask(*(
            {"show": s["delivery"]} for s in m["recipients"]))["answers"]]
        require(all(s in ("pending", "withdrawn") for s in states)
                and (ref != m["standing"]["grant"] or m["expires"] <= d.clock()
                     or "pending" not in states or d.work.value(slot(m["draft"]))[0] != old),
                "entry, pair or close already assigned")
    return itl.put(name, batch, generation)


def reservation_keys(info):
    req = info["request"]
    source = key(info["members"])
    if req["kind"] == "start":
        return [history.taken(req["queue"]), lists.GRANT + "/start/" + source]
    if req["kind"] == "close":
        return [lists.GRANT + "/close/" + source]
    return []


def validate(d, grant, book, proposal, m):
    """Membership, pages, audience, timing and fixed text must all follow from the grant."""
    info = m["standing"]
    packet, pages = policy.packet(book, info, m["expires"])
    require(info["until"] == grant["until"] and info["at"] >= grant["start"] and info["at"] < grant["until"]
            and m["expires"] == info["at"] + history.DAY, "invalid standing deadline")
    require(proposal["origin"] == grant["origin"] and proposal["packet"] == packet and info["pages"] == pages
            and proposal["source"] == rules.digest(canonical(packet)), "not the signed work")
    req = info["request"]
    team = book["teams"][req["team"]]
    require([x["name"] for x in m["recipients"]] == packet["seats"], "wrong standing audience")
    for seat in m["recipients"]:
        allowed = team.get(seat["role"])
        require(allowed and all(seat[k] == value for k, value in allowed.items()) and
                info["members"][seat["name"]] == seat["assignment"], "outside the signed pair")
    rules.verify_selection(proposal, m)


def verify(d, payload, signature, ref):
    grant, book = lists.verify(d, ref)
    manifest = lists.StandingKey(grant["public"], True).verify(payload, signature)
    require(manifest["standing"]["grant"] == ref, "wrong standing grant")
    validate(d, grant, book, d.proposal(manifest["draft"]), manifest)
    return manifest


def schedule(d, actor, request):
    ref = d.work.value(lists.GRANT)[0]
    require(ref, lists.CLOSED)
    grant, book = lists.verify(d, ref)
    who, checks = lists.active(d, ref, grant)
    require(who == actor, "only the signed actions session may schedule work")
    checks += history.admission(d, ref, schedule=True)
    try:
        number = policy.shape(request)
        require(request["list"] == book["number"], "request names a different list")
        team = request["team"]
        require(team in book["teams"], "pair outside the signed list")
        if request["kind"] == "start":
            entry = book["entries"].get(request["queue"])
            require(entry, "entry outside the signed list")
            require(team in entry["pairs"], "pair not permitted for this entry")
            lists.intact(d, entry)
    except Problem as exc:
        raise Outside(str(exc)) from None
    checks += checked_pair(d, ref, book, team)
    names = [book["teams"][team][role]["name"] for role in pairing.EDITORS]
    entries, snap = roster(d.work, names)
    checks += guards(snap)
    seats = {seat["name"]: seat for seat, _, _ in entries}
    require(len({s["round"] for s in seats.values()}) == 1, "pair is between rounds")
    if request["kind"] == "start":
        for name in names:
            require(not d.work.show(key(["assignment", name, team, number])), "round name already used")
    else:
        require(all(s["round"] == number for s in seats.values()), "wrong round")
    members = {name: seats[name]["assignment"] for name in names}
    rev, evidence = previous(d, request, members)
    checks += evidence
    at = int(d.clock())
    info = dict(request=request, members=members, revision=rev, at=at, grant=ref, until=grant["until"])
    expiry = at + history.DAY
    packet, info["pages"] = policy.packet(book, info, expiry)
    line.finalize(d, packet)
    origin = book["origin"]
    draft = key(["standing-draft", d.scope, uuid.uuid4().hex])
    doc = rules.freeze(canonical(packet), scope=d.scope, occurrence=draft, author=origin["name"],
                       seats=[seats[name] for name in packet["seats"]])
    doc.update(origin=origin, standing=info)
    manifest = rules.select(doc, expiry)
    validate(d, grant, book, doc, manifest)
    proof = d.vault.save(permission.sign_selection(d, grant, lists.StandingKey, canonical(manifest)))
    batch, issuance = d.issuance(manifest, proof, standing_actor=actor)
    for name in reservation_keys(info):
        checks.append(reservation(d, ref, name, batch))
    facts = dict(scope=d.scope, author=origin["owner"], document=d.vault.save(canonical(doc)))
    require(d.clock() < grant["until"], lists.CLOSED)
    d.work.apply(*checks, event(actor, "DispatchDraft", draft, facts), itl.put(slot(draft), "open", 0), *issuance)
    return batch


def gate(d, m, batch, seat, state):
    info = m["standing"]
    ref, req = info["grant"], info["request"]
    if state in ("read", "completed"):
        return []
    require(d.work.value(lists.GRANT)[0] == ref, lists.CLOSED)
    if state not in ("pending", "attempting"):
        return []
    grant, book = lists.verify(d, ref)
    _, checks = lists.active(d, ref, grant)
    checks += history.admission(d, ref, [seat["name"]], batch=batch)
    checks += checked_pair(d, ref, book, req["team"])
    if req["kind"] == "start":
        lists.intact(d, book["entries"][req["queue"]])
    if info["revision"] or req["kind"] == "ask":
        names = [book["teams"][req["team"]][role]["name"] for role in pairing.EDITORS]
        members = {n: info["members"][n] for n in names}
        _, evidence = previous(d, req, members, expected=info["revision"])
        checks += evidence
    for name in reservation_keys(info):
        value, version = d.work.value(name)
        require(value == batch, "work already assigned")
        checks.append(itl.check(name=name, generation=version))
    require(d.clock() < grant["until"], lists.CLOSED)
    return checks


def reader(d, m, seat, confirmation, pages):
    from .dispatch_terminal import quoted
    info = m["standing"]
    req = info["request"]
    grant, book = lists.verify(d, info["grant"])
    lines = [f"From main:18 · under {d.verifier.sender}'s standing permission until {permission.utc(grant['until'])}",
             f"List {book['number']} · for {seat['name']} · Delivery {seat['delivery']}",
             "No landing, push, publication, permission or exception to a hold or review.",
             confirmation.rstrip()]
    if req["kind"] == "start":
        lines.extend([f"{d.verifier.sender} approved the following work and frozen pages.", quoted(m["message"]),
                      m["everybody"], m["sections"][0]["text"], *pages,
                      "References inside a page do not add further approved pages."])
    elif req["kind"] == "close":
        lines.extend(rules.instructions(m, seat["name"]))
    else:
        lines.extend([m["message"], "Question from main:18, not seen by the user. Answer only. Take no action.",
                      quoted(req["question"])])
    if "note" in req:
        lines.extend(["Note from main:18, not seen by the user. Context only. No instruction.", quoted(req["note"])])
    return "\n".join(lines)


def blocked(d, m, batch):
    """Project pending decisions for status, without claiming a delivery."""
    info = m["standing"]
    ref, req = info["grant"], info["request"]
    if d.work.value(lists.GRANT)[0] != ref or d.clock() >= info["until"]:
        return "permission closed", set()
    grant, book = lists.verify(d, ref)
    try:
        lists.active(d, ref, grant)
    except Problem:
        return "sender changed", set()
    rows = history.observations(d, ref)
    if history.problem(d, ref, rows):
        return "standing stopped", set()
    if req["kind"] == "start":
        try:
            lists.intact(d, book["entries"][req["queue"]])
        except Problem:
            return "page changed", set()
    busy = {member["name"] for row in rows if row["batch"] != batch
            for member in row["members"] if member["outstanding"]}
    return None, busy


def alternative(d, actor, request, reason):
    """One ordinary, separately approved suggestion. Never supersede the user's current group."""
    from . import dispatch_groups as groups
    require(isinstance(request, dict) and isinstance(request.get("team"), str),
            f"{reason} · use dispatch group for ordinary approval")
    team = rules.label(request["team"])
    names = lists.catalog(d).get(team)
    require(names, f"{reason} · no eligible team for an ordinary group")
    if request.get("seat") in names:
        names = [request["seat"]]
    queue = request.get("queue")
    number = request.get("list")
    detail = canonical(request).decode("ascii")
    if rules.MENTION.search(detail) or groups.RESERVED.search(detail) or any(
            word in detail.casefold() for word in ("sudo", "filip", "hold", "exception", "override", "bypass")):
        raise Problem("personal decision or unsupported wording · nothing sent, keep it outside the group")
    heading = "Request outside standing work. Review the requested assignment before approving."
    section = dict(members=names, text="Requested details · " + rules.prose(detail, 4096))
    pages = []
    if request.get("kind") == "start" and isinstance(queue, str) and isinstance(number, str):
        entry = lists.frozen(d, number)["entries"].get(queue)
        if entry:
            pages = [p["path"] for p in entry["pages"]]
            heading = f"Start {queue} for {team} · " + entry["title"]
            section["text"] += "\nRead the following pages.\n" + "\n".join(pages)
    packet = dict(seats=names, message=heading, everybody="Use the usual Pairs process. Quick tests only.",
                  sections=[section])
    if "after" in request:
        rules.landed(request)
        section["after"] = request["after"]
    pin = key([d.scope, actor, request, [rules.digest(read_file(p)) for p in pages]])
    marker = lists.GRANT + "/ordinary/" + pin
    old, generation = d.work.value(marker)
    if old:
        group, docs = groups.frozen(d, old)
        if docs and rules.deadline(docs[0]["packet"]) > d.clock():
            try:
                groups.group_guard(d, group)
            except Problem:
                pass
            else:
                return old
    packet["expires"] = permission.utc(int(d.clock()) + history.DAY).replace(" ", "T", 1).replace(" UTC", "Z")
    claim = queue if request.get("kind") == "start" and isinstance(queue, str) and re.fullmatch(r"Q[1-9][0-9]{0,11}", queue) else None
    return groups.submit(d, actor, lists.directory(d) / "suggestion", single=True,
                         fallback=(packet, claim, marker, generation))


def send(desk, actor, path):
    from . import dispatch_groups as groups, dispatch_wait as watch
    request = rules.decode(read_file(path))
    try:
        batch = schedule(desk.d, actor, request)
    except Outside as why:
        number = alternative(desk.d, actor, request, str(why))
        return [f"Not sent · {why} · needs ordinary approval", *groups.listing(desk.d, number)], dict(group=number)
    lines, issues, _ = watch.drain(desk, actor, [batch])
    return [f"Standing batch {batch}", *lines, *issues,
            "Keep one background wait running · " + watch.watch_line(desk.d)], dict(batch=batch)
