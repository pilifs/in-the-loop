"""Sign one derived selection. Both the reader and the last offer check its authority."""
from __future__ import annotations

import uuid

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import pair_dispatch as rules, standing as policy
from factory.rules.pair_dispatch import canonical, require
from factory.services import dispatch_history as history, dispatch_line as line, dispatch_list as lists
from factory.services import dispatch_permission as permission
from factory.services import dispatch_close as closing
from factory.services.dispatch_files import read_file
from factory.services.pair_dispatch import event, guards, intake, roster, slot


LAPSED = "This message has lapsed. The pair has other work. Nothing to do."


class Outside(Problem):
    """Only a fresh ordinary approval can cover this requested work."""


def checked_pair(d, ref, book, team):
    require(team in book["teams"], "pair outside the signed list · exact team names " + ", ".join(book["teams"]))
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
        if any(closed):
            remaining = [name for name, done in zip(members, closed) if not done]
            hint = (f" · {remaining[0]} is still open. For reviewed, landed work send kind close."
                    if remaining else " · both seats already closed")
            raise Problem("questions need a running round" + hint)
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
            and rev == reviewer.get("revision"),
            "need a current handoff and matching review, or a closed previous round")
    require(not expected or rev == expected, "the handed-over revision changed")
    return rev, checks


def reservation(d, ref, name, batch):
    """A retired selection cannot race a first read. Never start work twice after collection."""
    old, generation = d.work.value(name)
    if old:
        row = d.work.show(old)
        from factory.rules import blanket
        require(row and row["event"]["kind"] in (history.APPROVAL, blanket.APPROVAL, "DispatchApproval", "DispatchChatApproval"),
                "entry already assigned")
        m = rules.decode(d.vault.read(row["event"]["data"]["manifest"]))
        states = [r["command"]["state"] for r in d.work.ask(*(
            {"show": s["delivery"]} for s in m["recipients"]))["answers"]]
        standing = m.get("standing")
        revoked = standing and ref != standing["grant"]
        expired = m["expires"] <= d.clock()
        unread = all(s in ("pending", "withdrawn", "accepted", "offered", "unknown", "attempting")
                     for s in states)
        unoffered = all(s in ("pending", "withdrawn") for s in states)
        retired = (expired or revoked or d.work.value(slot(m["draft"]))[0] != old
                   or all(s == "withdrawn" for s in states))
        if row["event"]["kind"] == blanket.APPROVAL:
            from factory.services.dispatch_blanket import GRANT
            info = m["blanket"]
            ended = d.work.value(GRANT)[0] != info["grant"] or d.clock() >= info["until"]
            unattended_unread = bool(m.get("group", {}).get("unattended")) and all(
                s in ("pending", "withdrawn", "accepted", "offered") for s in states)
            require((unoffered and (ended or retired)) or (unattended_unread and ended),
                    "blanket work already assigned")
            return itl.put(name, batch, generation)
        if not retired and standing and unoffered:
            retired = any(r["batch"] == old and r["lapsed"] for r in history.observations(d, ref))
        require(retired and unread and (unoffered or revoked or not standing and expired),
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
    require(set(info["members"]) == {s["name"] for s in team.values()}, "wrong pair assignments")
    require([x["name"] for x in m["recipients"]] == packet["seats"], "wrong standing audience")
    for seat in m["recipients"]:
        allowed = team.get(seat["role"])
        if req["kind"] != "start":
            require(seat["round"] == req["round"], "different running round")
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
    require(isinstance(request, dict) and request.get("list") == book["number"], "request names a different list")
    gate = intake(d)
    if gate:
        checks.extend(gate.guards())
        stamp = gate.standing(book, request)
    if request.get("kind") == "start":
        policy.shape(request)
        queue = request["queue"]
        name = history.taken(queue)
        old = d.work.value(name)[0]
        if old:
            try:
                reservation(d, ref, name, None)
            except Problem:
                raise Problem(f"{queue} already assigned · " + history.assignment(d, old)) from None
    try:
        number = policy.shape(request)
        team = request["team"]
        require(team in book["teams"], "pair outside the signed list · exact team names " + ", ".join(book["teams"]))
        if request["kind"] == "start":
            entry = book["entries"].get(request["queue"])
            require(entry, "entry outside the signed list")
            require(team in entry["pairs"], "pair not permitted for this entry · eligible " + ", ".join(entry["pairs"]))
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
    if request["kind"] == "close":
        state = closing.inspect(d, list(seats.values()), landed=False)
        if not state.remaining:
            raise closing.Finished(state.describe())
        rev = state.revision
        checks.extend(state.checks)
    else:
        rev, evidence = previous(d, request, members)
        checks += evidence
    at = int(d.clock())
    info = dict(request=request, members=members, revision=rev, at=at, grant=ref, until=grant["until"])
    if request["kind"] == "start":
        info["procedure"] = rules.PROCEDURE
    expiry = at + history.DAY
    packet, info["pages"] = policy.packet(book, info, expiry)
    checks += history.admission(d, ref, schedule=True)
    line.finalize(d, packet)
    origin = book["origin"]
    draft = key(["standing-draft", d.scope, uuid.uuid4().hex])
    doc = rules.freeze(canonical(packet), scope=d.scope, occurrence=draft, author=origin["name"],
                       seats=[seats[name] for name in packet["seats"]])
    doc.update(origin=origin, standing=info)
    if gate:
        doc["intake"] = stamp
    manifest = rules.select(doc, expiry)
    validate(d, grant, book, doc, manifest)
    proof = d.vault.save(permission.sign_selection(d, grant, lists.StandingKey, canonical(manifest)))
    batch, issuance = d.issuance(manifest, proof, standing_actor=actor, **({"standing_doc": doc} if gate else {}))
    if request["kind"] != "close":  # Close reservations are shared by all approval paths at issuance.
        for name in reservation_keys(info):
            checks.append(reservation(d, ref, name, batch))
    facts = dict(scope=d.scope, author=origin["owner"], document=d.vault.save(canonical(doc)))
    require(d.clock() < grant["until"], lists.CLOSED)
    d.work.apply(*checks, event(actor, "DispatchDraft", draft, facts), itl.put(slot(draft), "open", 0), *issuance)
    return batch


def progress(d, book, info):
    req = info["request"]
    if info["revision"] or req["kind"] == "ask":
        names = [book["teams"][req["team"]][role]["name"] for role in pairing.EDITORS]
        members = {n: info["members"][n] for n in names}
        _, evidence = previous(d, req, members, expected=info["revision"])
        return evidence
    # A start without Git evidence requires both exact previous assignments to have closed.
    for name, member in info["members"].items():
        assignment = pairing.event(d.work, member, "PairAssigned")
        close = pairing.event(d.work, key(["closed", member]), "PairHandoff")
        require(assignment["data"]["seat"] == name and close["data"]["member"] == member
                and close["data"]["state"] == "closed" and close["inputs"] == [member]
                and close["actor"] == assignment["actor"], "previous round has not closed")
    return []


def gate(d, m, batch, seat, state, *, collecting=False):
    info = m["standing"]
    ref, req = info["grant"], info["request"]
    if state in ("read", "completed"):
        return []
    grant, book = lists.verify(d, ref)
    require(d.work.value(lists.GRANT) == (ref, grant["generation"]),
            "This unread notice ended with its standing permission. Nothing to do.")
    if state not in ("pending", "attempting") or collecting and state == "attempting":
        checks = [itl.check(name=lists.GRANT, generation=grant["generation"])]
        if collecting:
            # The ticket already guards the reader. Pin the partner before observing
            # the two assignments so a concurrent change cannot revive a lapsed offer.
            for other in m["recipients"]:
                if other["name"] != seat["name"]:
                    for row in pairing.values(d.work, pairing.active(other["name"]), "pairs/owner/" + other["name"]):
                        checks.append(itl.check(name=row["name"], generation=row["generation"]))
            require(not any(row["batch"] == batch and row["lapsed"]
                            for row in history.observations(d, ref)), LAPSED)
        return checks
    _, checks = lists.active(d, ref, grant)
    checks += history.admission(d, ref, [seat["name"]], batch=batch)
    checks += checked_pair(d, ref, book, req["team"])
    if req["kind"] == "start":
        lists.intact(d, book["entries"][req["queue"]])
    checks += progress(d, book, info)
    for name in reservation_keys(info):
        value, version = d.work.value(name)
        require(value == batch, "work already assigned")
        checks.append(itl.check(name=name, generation=version))
    require(d.clock() < grant["until"], lists.CLOSED)
    return checks


def reader(d, m, seat, confirmation, pages):
    from factory.services.dispatch_terminal import quoted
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
                      quoted(req["question"]), "Reply with a short private status note through Pairs.",
                      f"python3 factory pairs leave {m['author']} answer-{seat['delivery'][:12]} FILE"])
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
    if any(row["batch"] == batch and row["lapsed"] for row in rows):
        return "pair has other work", set()
    try:
        progress(d, book, info)
    except Problem:
        return "handover changed" if info["revision"] else "round ended", set()
    if any(d.work.value("pairs/moving/" + n)[0] for n in info["members"]):
        return "moving", set()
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
    from factory.services import dispatch_groups as groups
    require(not intake(d), "no automatic fallback in the intake rehearsal")
    require(isinstance(request, dict) and isinstance(request.get("team"), str),
            f"{reason} · use dispatch group for ordinary approval")
    if request.get("kind") == "ask":
        raise Problem(f"{reason} · reword the question or use an ordinary group")
    require(request.get("kind") == "start", f"{reason} · use an ordinary group")
    number = policy.shape(request)
    team = request["team"]
    names = lists.catalog(d).get(team)
    require(names, f"{reason} · no eligible team for an ordinary group")
    seats, _ = lists.pair(d, names)
    worker, reviewer = (seats[role]["name"] for role in pairing.EDITORS)
    names = [worker, reviewer]
    queue = request["queue"]
    book = lists.frozen(d, request["list"])
    entry = book["entries"].get(queue)
    pages = []
    if entry:
        from factory.services.dispatch_pages import snapshot
        folder = lists.directory(d)
        for page in entry["pages"]:
            path = page["path"]
            copy = snapshot(d, path, folder, folder)
            require(copy["digest"], "ordinary draft needs a readable page · " + path)
            pages.append(dict(copy, members=names))
        heading = f"Start {queue} · " + entry["title"]
        text = (f"Check and finish your previous round before joining {number}. Sync in your existing workspaces. "
                f"Follow the attached pages. {rules.QUICK_WORK}\n" + "\n".join(copy["path"] for copy in pages))
        if "note" in request:
            text += "\nFile overlap · " + request["note"]
    else:
        heading = f"Work proposed for {queue} · missing work description"
        text = "No pages were supplied for this number. Wait for a separate approved assignment before starting."
    section = dict(members=names, text=text)
    packet = dict(seats=names, message=heading, everybody=f"Team {team} · {worker} builds, {reviewer} reviews.",
                  sections=[section])
    if "after" in request:
        section["after"] = request["after"]
    pin = key([d.scope, actor, request, seats, pages])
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
    claim = queue if entry else None
    return groups.submit(d, actor, lists.directory(d) / "suggestion", single=True,
                         fallback=groups.Fallback(packet, pages, claim, marker, generation))


def send(desk, actor, path):
    from factory.services import dispatch_groups as groups, dispatch_wait as watch
    request = rules.decode(read_file(path))
    try:
        batch = schedule(desk.d, actor, request)
    except closing.Finished as done:
        return [str(done) + " · nothing sent"], dict(complete=True)
    except Outside as why:
        number = alternative(desk.d, actor, request, str(why))
        return [f"Not sent · {why} · needs ordinary approval", *groups.listing(desk.d, number)], dict(group=number)
    lines, issues, _ = watch.drain(desk, actor, [batch])
    return [f"Standing batch {batch}", *lines, *issues,
            "Keep one background wait running · " + watch.watch_line(desk.d)], dict(batch=batch)
