"""Typed campaign messages for the disposable CAM-01 journal. No text is a grant."""
from __future__ import annotations

from datetime import datetime, timezone

from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import full_sha, key
from factory.rules import blanket, campaigns
from factory.rules.pair_dispatch import canonical, prose, require

FORMAT = "pairs.dispatch.campaign/1"
SCOPE = ("version", "campaign", "parent", "edition", "frozen", "manager", "generation")
ACTIONS = ("start", "question", "follow-up", "revision", "close")
EXCHANGE = ("parent", "exception", "summary")
MAXIMUM = dict(messages=60, closes=40, exchange=8, starts=3, discoveries=12)
DAY = 24 * 3600


def scope(view):
    return {k: view[k] for k in SCOPE}


def identity(view):
    return dict(scope(view), base=view["base"], members=view["members"], retained=view["retained"],
                control=view["control"])


def label(value, what):
    """A valid identifier still appears as words in the recipient's message."""
    pairing.word(value, what)
    blanket.check_text(value)


def task(campaign, name):
    prefix = campaign + "/task/"
    require(isinstance(name, str) and name.startswith(prefix), "task outside the campaign")
    label(name[len(prefix):], "task ID")
    return name


def sentence(text):
    require("\n" not in prose(text, 512), "use a single sentence")
    blanket.check_text(text)
    return text


def allowance(campaign, objective, work, limits):
    sentence(objective)
    require(isinstance(work, dict) and 1 <= len(work) <= 60, "supply scoped tasks")
    for name, entry in work.items():
        task(campaign, name)
        require(isinstance(entry, dict) and set(entry) == {"phase", "goal", "areas"}, "invalid allowed work")
        label(entry["phase"], "phase")
        sentence(entry["goal"])
        areas = entry["areas"]
        require(isinstance(areas, list) and len(areas) <= 32, "name the areas for discoveries")
        for area in areas:
            label(area, "area")
        require(len(areas) == len(set(areas)), "duplicate area")
    require(isinstance(limits, dict) and limits.keys() == MAXIMUM.keys(), "supply all campaign limits")
    for field, cap in MAXIMUM.items():
        require(type(limits[field]) is int and int(field != "discoveries") <= limits[field] <= cap,
                "invalid campaign limit for " + field)


def permission(view, origin, namespace, sequence, objective, work, limits, start, until):
    # A standalone workshop may already have finished its private work when
    # it first asks for a signature. Signing never changes the campaign phase.
    phase = view["previousState"] if view["state"] == "paused" else view["state"]
    require(view["eligible"] or phase in ("active", "consolidating")
            and view["state"] in ("paused", "consolidating") and view["protected"] and not view["holds"],
            "campaign inactive or held")
    for name in [view["campaign"], *view["retained"], *(m["seat"] for m in view["members"])]:
        require(name.casefold() not in ("filip", "main", "main-18", "dispatch-18", "sketch", "watcher", "operator"),
                "reserved campaign or member name")
        label(name, "campaign, team or seat")
    require(type(start) is int and type(until) is int and 0 < until-start <= DAY,
            "campaign permission must end within a day")
    allowance(view["campaign"], objective, work, limits)
    return dict(format=FORMAT, action="approve", namespace=namespace, sequence=sequence,
                commission=identity(view), membership=view["head"], origin=origin, objective=objective,
                work=work, limits=limits, start=start, until=until, operations=list(ACTIONS + EXCHANGE))


def review(doc):
    """Show the operator a summary followed by the exact bytes to sign."""
    require(doc["format"] == FORMAT, "expected a campaign document")
    lines = ["Campaign rehearsal only · no landing, publication, permission or hold changes."]
    if doc["action"] == "revoke":
        lines.append(f"Revoke {doc['campaign']} grant {doc['grant']}.")
    else:
        require(doc["action"] == "approve", "expected approval or revocation")
        c, limits = doc["commission"], doc["limits"]
        start, end = (datetime.fromtimestamp(doc[k], timezone.utc) for k in ("start", "until"))
        lines.extend([
            f"{c['campaign']} · {c['parent']} · edition {c['edition']} · {doc['objective']}",
            f"Manager {c['manager']} · generation {c['generation']} · advisor {doc['origin']['name']}",
            f"From {start:%Y-%m-%d %H:%M:%S} UTC until {end:%Y-%m-%d %H:%M:%S} UTC. No automatic renewal.",
            "The manager writes to these pairs.",
        ])
        for team in c["retained"]:
            seats = ", ".join(f"{m['role']} {m['seat']}" for m in recipients(c, team))
            lines.append(f"  {team} · {seats}")
        for name, work in sorted(doc["work"].items()):
            areas = ", ".join(work["areas"]) or "none"
            lines.append(f"  {name} · {work['phase']} · {work['goal']} · Discovery areas {areas}")
        lines.append(f"Limits · work messages {limits['messages']} · closes {limits['closes']} · "
                     f"starts per pair {limits['starts']} · discoveries {limits['discoveries']} · "
                     f"parent exchanges {limits['exchange']}")
    return "\n".join([*lines, "Exact document", canonical(doc).decode("ascii")])


def ticket(view, queue, *, held=False):
    """CAM-01's queue wire format. The item covers every assignment field."""
    require(isinstance(queue, dict) and set(queue) == set(SCOPE) | {
        "membership", "task", "attempt", "team", "round", "phase", "base", "item"}, "expected a CAM-01 queue item")
    core = {k: v for k, v in queue.items() if k != "item"}
    require(scope(view) == scope(queue) and queue["item"] == key(core)
            and queue["team"] in view["retained"], "different campaign assignment")
    task(queue["campaign"], queue["task"])
    for name in ("round", "phase"):
        label(queue[name], name)
    require(type(queue["attempt"]) is int and queue["attempt"] > 0, "invalid attempt")
    # A commissioned queue has replayed the private branch as it stood
    # at assignment. The earlier stand-in has only the admission base.
    full_sha(queue["base"])
    require(held or queue["base"] == view["base"], "wrong campaign base")
    return core


def queued(view, item, opened, queue, *, asking):
    """Read CAM-04's held task. Its queue-wide reservation is not a second assignment."""
    matches = [t for t in queue["tasks"].values() if t["held"] and t["held"]["work"]["item"] == item]
    require(len(matches) == 1, "no unique held task for this item")
    task = matches[0]
    held = task["held"]
    work = ticket(view, held["work"], held=True)
    require(task["task"] == work["task"] and (asking or held["version"] == task["version"])
            and held["reason"] == opened["evidence"] and held["status"] != "withdrawn",
            "queue assignment changed")
    waits = set(task["waitingFor"])
    if asking:
        # A changed prerequisite can stop work, but the original pair
        # must still be able to account for what it took.
        require(waits.isdisjoint({"released-outside-queue", "withdrawn"}), "queue task blocked")
    else:
        require(waits <= {"unknown"} and not task["decision"], "queue task blocked")
    exceptions = queue["summary"]["exceptions"]
    require("released-queue-reservation" not in exceptions and not any(
        view["outstanding"].get(other) == work["team"] for other in exceptions), "queue reservation changed")
    return work, task["reason"] if task["origin"] else None


def attempts(queue):
    for task in queue["tasks"].values():
        for attempt in task["attempts"]:
            yield task, attempt


def accepted(view, queue, item):
    """A settlement by acceptance can still need a close. Other settlements carry no such meaning."""
    campaigns.digest(item)
    matches = [(task, a) for task, a in attempts(queue) if a["work"]["item"] == item]
    require(len(matches) == 1, "no unique accepted attempt")
    task, attempt = matches[0]
    work = ticket(view, attempt["work"], held=True)
    expected = attempt["expected"]
    require(attempt["status"] == "on-branch" and task["accepted"] and expected
            and task["accepted"] == key(expected) and task["accepted"] in queue["included"]
            and task["version"] == attempt["version"] and task["task"] == work["task"]
            and all(expected.get(k) == v for k, v in work.items()),
            "queue acceptance is missing or superseded")
    history = [e for e in view["history"] if e.get("item") == item and e.get("action") in ("open", "settle")]
    require(len(history) == 2 and history[0]["action"] == "open" and history[1]["action"] == "settle"
            and history[0]["previous"] == work["membership"] and history[0]["team"] == work["team"]
            and history[0]["evidence"] == attempt["reason"], "different settled assignment")
    return work, history[0]["id"], expected


def pending(queue, name, reason):
    """A pending scope ruling may precede any assignment. Cite the decision and its actual source."""
    require(queue and reason in ("scope", "decision"), "expected a campaign queue decision")
    task(queue["campaign"], name)
    row = queue["tasks"].get(name)
    require(row and row["decision"], "no pending decision on this task")
    ref = row["decision"]
    question = queue["summary"]["decisions"].get(ref)
    require(question and question["task"] == name and question["version"] == row["version"]
            and question["owner"] == "Filip"
            and (reason == "decision" or question["issue"] == reason), "different queue decision")
    for event in reversed(queue["history"]):
        if event["reason"] == question["reason"] and (
            event["action"] == "block" and event["task"] == name or
            event["action"] == "discover" and event["specs"][0]["task"] == name
        ):
            return ref, event["id"]
    raise Problem("missing queue decision source")


def assignment(view, item, read, *, queue=None, asking=False):
    """Look up the actual outstanding offer. An old queue row alone cannot start work."""
    campaigns.digest(item)
    require(item in view["outstanding"], "assignment no longer outstanding")
    opens = {}
    for event in view["history"]:
        if event.get("action") == "open":
            opens[event["item"]] = event
    event = opens[item]
    if queue is not None:
        work, source = queued(view, item, event, queue, asking=asking)
    else:
        data = read(event["evidence"])
        require(set(data) == {"queue", "source"}, "missing queue evidence")
        work, source = ticket(view, data["queue"]), data["source"]
        for other, team in view["outstanding"].items():
            if other != item:
                prior = read(opens[other]["evidence"])["queue"]
                require(team != work["team"] and prior["task"] != work["task"], "ambiguous active assignment")
    require(key(work) == item and event["previous"] == work["membership"]
            and view["outstanding"][item] == event["team"] == work["team"]
            and event["generation"] == view["generation"], "queue and membership disagree")
    return work, event["id"], source


def question(work, seat, text):
    from factory.rules.standing import shape
    shape(dict(kind="ask", list="campaign", team=work["team"], round=work["round"], seat=seat, question=text))
    blanket.check_text(text)
    return text


def recipients(view, team):
    return sorted((m for m in view["members"] if m["team"] == team), key=lambda m: pairing.EDITORS.index(m["role"]))


def message(g, ref, actor, kind, args, to, body, *, work=None, evidence=()):
    """Reproducible bytes, including the signed grant and exact members, without a transport address."""
    require(kind in g["operations"] and to, "no authorized recipient")
    c = g["commission"]
    by = "main:18" if kind == "parent" else "the campaign manager"
    header = (f"Campaign rehearsal · from {by} · Filip has not read this message.\n"
              f"Campaign {c['campaign']} · {c['parent']} · edition {c['edition']} · manager generation {c['generation']}\n"
              "No authority over canonical landing, publication, permissions or holds.")
    if work:
        header += (f"\n{work['task']} · attempt {work['attempt']} · {work['team']}/{work['round']} · "
                   f"phase {work['phase']} · base {work['base']}")
    # The same membership head can be both an opening and the point of
    # approval. Keep one reference in its first position, as ITL inputs form a set.
    return dict(grant=ref, operation=kind, arguments=args, assignment=work,
                recipients=to, evidence=list(dict.fromkeys(evidence)), sender=campaigns.owner(actor), text=header+"\n"+body)


def budget(g, earlier, doc):
    kind = doc["operation"]
    cap = g["limits"]
    closes = sum(m["operation"] == "close" for m in earlier)
    exchange = sum(m["operation"] in EXCHANGE for m in earlier)
    if kind in EXCHANGE:
        require(exchange < cap["exchange"], "parent exchange limit reached")
        return
    if kind == "close":
        require(closes < cap["closes"], "campaign close limit reached")
        return
    require(len(earlier)-closes-exchange < cap["messages"], "campaign message limit reached")
    if kind in ("start", "follow-up"):
        team = doc["assignment"]["team"]
        starts = [m for m in earlier if m["operation"] in ("start", "follow-up")]
        require(sum(m["assignment"]["team"] == team for m in starts) < cap["starts"], "pair start limit reached")
        if kind == "follow-up":
            require(sum(m["operation"] == kind for m in starts) < cap["discoveries"], "discovery limit reached")
