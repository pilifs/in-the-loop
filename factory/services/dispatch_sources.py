"""Resolve blanket evidence from the writer line and the enrolled seats' own records."""
import re

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.refs import key
from factory.base.problem import Problem
from factory.rules import blanket as policy, standing
from factory.rules.pair_dispatch import PACKET, decode, digest, identity, require
from factory.services import dispatch_line as line, dispatch_list as lists, dispatch_history as history
from factory.services.dispatch_files import read_file


def tip(d):
    head = line.tip(d)
    require(head and re.fullmatch(b"[a-f0-9]{40}(?:[a-f0-9]{24})?", head), "writer line unavailable")
    return head.decode("ascii")


def blob(d, head, path):
    spec = head + ":" + path
    size = line.git(d, "cat-file", "-s", spec)
    require(size and size.isdigit() and int(size) <= 2 * 1024 * 1024, "source missing or too large on the line")
    data = line.git(d, "cat-file", "blob", spec, raw=True)
    require(data and len(data) == int(size), "cannot read source on the line")
    return data


def record(d, cat, ref, head):
    if cat == "defect":
        raw = blob(d, head, "llm-dlc/regressions/" + ref + ".json")
        policy.open_defect(ref, decode(raw))
        return raw
    raw = blob(d, head, "verification/findings.md")
    return policy.finding(ref, raw.decode()).encode()


def assignment(d, team, number):
    members = {}
    for row in d.work.events(kind="PairAssigned", team=team):
        event = row["event"]
        data = event["data"]
        if data["round"] != number or data["role"] not in pairing.EDITORS:
            continue
        name = data["seat"]
        require(data["role"] not in members and data["team"] == team and event["id"] ==
                key(["assignment", name, team, number]), "ambiguous pair assignment")
        members[data["role"]] = row
    require(set(members) == set(pairing.EDITORS), "no assigned worker and reviewer in that round")
    return members


def latest(d, member, *, allow_initial=False):
    assignment = member["event"]
    seen = False
    for row in d.work.events(kind="PairHandoff", member=assignment["id"], newest=True):
        seen = True
        event = row["event"]
        require(event["actor"] == assignment["actor"] and row["seq"] > member["seq"]
                and event["inputs"] == [assignment["id"]] and event["data"]["member"] == assignment["id"],
                "a different session reported on the assignment")
        if event["data"]["state"] != "closed":
            return row
    if allow_initial and not seen:
        return None
    raise Problem("no report for that round")


def report(d, row):
    data = row["event"]["data"]
    ref = identity(data.get("digest"))
    require(data.get("report") == {"in": "pairs", "id": ref}, "missing original pair report")
    common = (line.repository(d) / ".git").resolve()
    if d.verifier.rehearsal:
        state = d.vault.folder.parent / "state"
    else:
        from factory.services.dispatch_installation import home
        state = home() / ".local/state"
    path = state / "in-the-loop/pairs" / key(str(common)) / ref
    require(path.resolve() == path, "indirect pair report")
    raw = read_file(path, 32768)
    require(digest(raw) == ref, "pair report changed")
    return raw


def reviewed(d, ref):
    members = assignment(d, ref["team"], ref["round"])
    worker, reviewer = (latest(d, members[k]) for k in ("worker", "reviewer"))
    work, review = worker["event"]["data"], reviewer["event"]["data"]
    name = members["reviewer"]["event"]["data"]["seat"]
    require(work["state"] == "handoff" and review["state"] == "reviewed" and
            work.get("revision") and work["revision"] == review.get("revision")
            and work.get("base") and work["base"] != work["revision"]
            and name == ref.get("reviewer", name) and work["revision"] == ref.get("revision", work["revision"]),
            "need the enrolled reviewer's matching review of this handoff")
    return members, reviewer


def verify_reads(d, by_name, m, team, earliest):
    """Each member must have read its signed start before joining."""
    selected = {s["name"]: s for s in m["recipients"]}
    for name, member in by_name.items():
        seat = selected[name]
        actor = member["event"]["actor"]
        delivery = seat["delivery"]
        read = d.work.show(key(["receipt", delivery, "read"]))
        require(seat["team"] == team and seat["role"] == member["event"]["data"]["role"]
                and pairing.session(actor) == "pairs/session/" + seat["owner"]
                and read and earliest < read["seq"] < member["seq"]
                and read["event"]["kind"] == "DispatchReceipt" and read["event"]["actor"] == actor
                and read["event"]["inputs"] == [delivery]
                and read["event"]["data"] == dict(delivery=delivery, result="read"))


def started(d, members, grant):
    """A structured, signed start must precede both joins. Prose cannot prove a round."""
    from factory.services.dispatch_delivery import Deliveries
    worker = members["worker"]["event"]
    team, number = (worker["data"][k] for k in ("team", "round"))
    by_name = {r["event"]["data"]["seat"]: r for r in members.values()}
    owner = pairing.session(worker["actor"]).split("/")[-1]
    structured = False
    for row in d.work.events(kind="DispatchDelivery", owner=owner, command_state=["read", "completed"], newest=True):
        if row["seq"] >= min(m["seq"] for m in members.values()):
            continue
        batch = row["event"]["data"]["batch"]
        try:
            m = Deliveries(d).manifest(batch)
            if "standing" in m:
                req = m["standing"]["request"]
                if req["kind"] != "start" or req["team"] != team or standing.shape(req) != number:
                    continue
            else:
                if "blanket" in m and m["blanket"]["grant"] != grant:
                    continue
                claims = m.get("group", {}).get("requests", [])
                if not any(c.get("round") == number and c.get("category") in policy.ORDINARY_WORK
                           and set(s["members"]) == set(by_name)
                           for c, s in zip(claims, m["sections"])):
                    continue
            structured = True
            verify_reads(d, by_name, m, team, row["seq"])
            return batch
        except (Problem, KeyError):
            continue
    if structured:
        raise Problem(f"{team}/{number} · cannot verify both original members' reads before joining")
    raise Problem(f"{team}/{number} · no structured start with a verified worker read · a name in prose cannot prove a start")


def compare_record(d, cat, ident, revision, raw, where):
    try:
        prior = record(d, cat, ident, revision)
    except Problem:
        raise Problem(f"{ident} · record missing or unavailable in the {where} {revision[:12]}") from None
    require(prior == raw, f"{ident} · record changed from the {where} {revision[:12]}")


def origin(d, req, raw, grant, ref, head):
    """Check the opening snapshot, or the exact reviewed range that introduced a later record."""
    cat, ident = req["category"], req["reference"]
    if not grant:
        return None
    try:
        if record(d, cat, ident, grant["line"]) == raw:
            return None
    except Problem:
        pass
    require("assignment" in req, f"{ident} · missing assignment · trace the source with team, round, revision and reviewer")
    source = req["assignment"]
    members, review = reviewed(d, source)
    data = review["event"]["data"]
    require(data.get("base") and data["base"] != data["revision"], "no reviewed range to trace")
    revision, base = data["revision"], data["base"]
    replay = line.replay(d, revision, head)
    require((replay or line.git(d, "merge-base", "--is-ancestor", revision, head) is not None)
            and line.git(d, "merge-base", "--is-ancestor", base, revision) is not None,
            "cannot confirm the reviewed revision and base on the writer line")
    compare_record(d, cat, ident, revision, raw, "reviewed revision")
    merge = replay or line.bringing_merge(d, revision)
    require(merge and line.git(d, "merge-base", "--is-ancestor", grant["line"], merge[1]) is not None,
            "no later bringing merge for the source")
    compare_record(d, cat, ident, merge[0], raw, "bringing merge")
    if cat == "defect":
        path = "llm-dlc/regressions/" + ident + ".json"
        previous = line.git(d, "ls-tree", merge[1], "--", path)
        require(previous is not None and (not previous or blob(d, merge[1], path) != raw),
                "defect predates this landing")
    else:
        # A number assigned only during integration cannot prove which pair originated it.
        before = blob(d, merge[1], "verification/findings.md").decode()
        require(not re.search(r"^### " + re.escape(ident) + r"\b", before, re.M),
                "cannot trace this finding to the reviewed revision")
    return started(d, members, ref)


def wording(text, where="the message text", *, source=False):
    try:
        policy.check_text(text, source=source)
    except Problem as exc:
        location = " · " + policy.source_location(text) if source else ""
        raise Problem(f"{exc} in {where}{location}") from None


def queue_pages(d, grant, number, queue, info, seats):
    book = lists.frozen(d, number)
    if grant:
        require(grant["list"] == number and grant["book"] == key(book), "not the signed queue")
        require(queue not in grant["excluded"], "held queue item")
    item = book["entries"].get(queue)
    require(item and info["team"] in item["pairs"], "entry or pair outside the queue shown at opening")
    if policy.unattended(grant):
        pair = book["teams"][info["team"]]
        for seat in seats:
            require(all(seat[k] == v for k, v in pair[seat["role"]].items()), "different commissioned pair")
        info["queue"] = queue
    lists.intact(d, item)
    wording(item["title"], "the queue title", source=True)
    info.update(list=number, title=item["title"])
    return [(page["path"], d.vault.read(page["digest"])) for page in item["pages"]]


def evidence(d, req, info, seats, grant, ref, save, *, recipient=None):
    cat, value = req["category"], req["reference"]
    pages = []
    delegated = policy.unattended(grant)
    if delegated and cat != "queue":
        from factory.services.dispatch_unattended import scope
        pages = scope(d, grant, ref, req, info, seats, recipient=recipient)
    if cat == "queue":
        number = req.get("list") or (grant or {}).get("list")
        require(number, "no queue list named at opening")
        if number.startswith("A") and not delegated:
            from factory.services.queue_authority import addition
            info["selection"] = number[1:]
            pages.append(addition(d, grant, ref, info))
            info.update(list=number, title="Selected ordinary work " + value)
        else:
            pages = queue_pages(d, grant, number, value, info, seats)
        if info.get("issued"):
            require(d.work.value(history.taken(value))[0] == info["issued"], "queue entry was reassigned")
        else:
            from factory.services.dispatch_standing import reservation
            reservation(d, d.work.value(lists.GRANT)[0], history.taken(value), None)
    elif cat in ("defect", "finding"):
        head = tip(d)
        raw = record(d, cat, value, head)
        info["authorizedBy"] = origin(d, req, raw, grant, ref, head)
        require(tip(d) == head, "writer line moved during the source check")
        pages.append((value, raw))
    elif cat == "review":
        members, review = reviewed(d, value)
        data = review["event"]["data"]
        info.update(review=review["event"]["id"], revision=data["revision"])
        if grant and review["seq"] > grant["seq"]:
            info["authorizedBy"] = started(d, members, ref)
        pages.append(("Review " + value["reviewer"], report(d, review)))
    elif cat == "close":
        from factory.services import dispatch_close as closing
        state = closing.inspect(d, seats, batch=info.get("issued"), landed=not save)
        if not state.remaining:
            raise closing.Finished(state.describe())
        info.update(review=state.review, revision=state.revision)
    elif cat == "answer":
        question = d.work.show(value["question"])
        require(question and question["event"]["kind"] == "PairHandoff"
                and question["event"]["data"]["state"] in ("waiting", "blocked"), "no waiting question")
        pair = assignment(d, info["team"], info["round"])
        member = next((m for m in pair.values() if m["event"]["id"] == question["event"]["data"]["member"]), None)
        require(member and member["event"]["data"]["seat"] in {s["name"] for s in seats}
                and latest(d, member)["event"]["id"] == value["question"]
                and d.work.value(pairing.active(member["event"]["data"]["seat"]))[0] == member["event"]["id"],
                "the member is no longer waiting")
        text = report(d, question)
        pages.append(("Question", text))
        if not delegated:
            pages.append(answer_page(d, grant, value["page"]))
    for name, raw in pages:
        require(0 < len(raw) <= PACKET, "source exceeds the page limit")
        if (delegated or cat in ("queue", "answer")) and name != "Question":
            continue  # Exact bytes approved at opening or read from the writer line.
        wording(name, "the source name", source=True)
        wording(raw.decode(), "the source " + name, source=True)
    return [dict(name=name, digest=d.vault.save(raw) if save else digest(raw)) for name, raw in pages]


def answer_page(d, grant, path):
    require(re.fullmatch(r"[\w./-]{1,500}\.(?:md|txt)", path) and not path.startswith("/")
            and all(p not in (".", "..", "") for p in path.split("/")), "name a text page on the line")
    policy.check_text(path)
    supporting = blob(d, tip(d), path)
    require(not grant or blob(d, grant["line"], path) == supporting, "answer page changed since opening")
    return path, supporting


def tracked_page(d, page):
    """A repository filename is a work target. Never import instructions from its namesake on disk."""
    name = page["path"]
    path = name.removeprefix("./")
    why = "unfrozen page " + name
    require(page.get("reason") == "not in the reports folder" and not name.startswith(("/", "~/"))
            and all(p not in ("", ".", "..") for p in path.split("/")), why)
    head = tip(d)
    entry = line.git(d, "ls-tree", "-z", head, "--", path)
    if not entry and "/" not in name:
        files = line.git(d, "ls-tree", "-rz", "--name-only", head)
        matches = [f for f in (files or b"").split(b"\0") if f.endswith(b"/" + name.encode())]
        require(len(matches) == 1, why)
        path = matches[0].decode()
        require(re.fullmatch(r"[\w./-]{1,500}", path), why)
        policy.check_text(path)
        entry = line.git(d, "ls-tree", "-z", head, "--", path)
    require(entry and entry.startswith((b"100644 blob ", b"100755 blob "))
            and entry.endswith(b"\t" + path.encode() + b"\0"), why)
    # A landing can change the file that the pair will edit. Only the path is
    # part of the request. Supporting evidence is frozen separately in evidence().
    return path


def check(d, doc, grant=None, ref=None, *, issued=None, member=None, save=False):
    """Reconstruct every source. An ineligible section leaves the whole message for ordinary approval."""
    group = doc["group"]
    pkt = doc["packet"]
    delegated = policy.unattended(grant)
    require(group.get("unattended") == (ref if delegated else None), "different window for this group")
    wording(pkt["message"])
    wording(pkt["everybody"], "the common text")
    targets = []
    for page in group["pages"]:
        policy.check_text(page["path"])
        if not page["digest"]:
            targets.append((tracked_page(d, page), page["members"]))
            continue
        if delegated:
            continue  # Compare with each affected section's own signed pages below.
        lists.intact(d, dict(pages=[page]))
        wording(d.vault.read(page["digest"]).decode(), "the attachment " + page["path"])
    details = []
    for section, req in zip(pkt["sections"], group["requests"], strict=True):
        if member and member not in section["members"]:
            continue
        wording(section["text"], "the section for " + ", ".join(section["members"]))
        if delegated and req.get("category") in ("answer", "direction"):
            for text in (pkt["message"], pkt["everybody"], section["text"]):
                policy.same_round(text)
        elif req.get("category") in ("answer", "close"):
            for text in (pkt["message"], pkt["everybody"], section["text"]):
                policy.context(text)
                if req["category"] == "answer":
                    policy.check_answer(text)
            for page in group["pages"]:
                if page["digest"] and set(page["members"]).intersection(section["members"]):
                    policy.context(d.vault.read(page["digest"]).decode())
        seats = [s for s in doc["recipients"] if s["name"] in section["members"]]
        info = policy.describe(req, seats, delegated=delegated)
        if info["category"] == "close":
            require(not any(set(p["members"]).intersection(section["members"]) for p in group["pages"]),
                    "a close carries no attachments")
        files = [path for path, names in targets if set(names).intersection(section["members"])]
        if files:
            info["targets"] = files
        if issued:
            info["issued"] = issued
        if info["category"] in policy.WORK and not issued:
            for seat in seats:
                require(not d.work.show(key(["assignment", seat["name"], info["team"], info["round"]])),
                        "target round already used")
        info["pages"] = evidence(d, req, info, seats, grant, ref, save, recipient=member)
        if delegated:
            signed = {(p["name"], p["digest"]) for p in info["pages"] if p["name"] != "Question"}
            for page in group["pages"]:
                if page["digest"] and set(page["members"]).intersection(section["members"]):
                    require((page["path"], page["digest"]) in signed, "use only the signed work pages")
        info.pop("issued", None)
        details.append(info)
    return details


def freeze(d, doc, grant, ref):
    from factory.services.pair_dispatch import intake
    if gate := intake(d):
        gate.validate(doc, "group")
        return dict(sections=check(d, doc, grant, ref, save=True))
    try:
        return dict(sections=check(d, doc, grant, ref, save=True))
    except (Problem, itl.WorkError, OSError, KeyError, ValueError, TypeError) as exc:
        return dict(why=str(exc) if isinstance(exc, Problem) else "cannot establish the source")
