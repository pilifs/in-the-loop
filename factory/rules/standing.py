"""Decisions under a standing list. No input text becomes an instruction here."""
from __future__ import annotations

from datetime import datetime, timezone
import re

from factory.rules.pair_dispatch import EARLIER_WORK, PROCEDURE, QUICK_WORK, label, landed, prose, require

LIMITS = dict(messages=40, hours=24, idle=1800, misses=3, outstanding=1, starts=1)
NOTE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,31} (?:works|is working) in the same file\.?")
FIELDS = {"start": {"queue"}, "close": {"round"}, "ask": {"round", "seat", "question"}}


def shape(request):
    require(isinstance(request, dict) and isinstance(request.get("kind"), str) and request["kind"] in FIELDS,
            "only a start, close or status question fits standing work")
    kind = request["kind"]
    required = {"list", "kind", "team"} | FIELDS[kind]
    optional = {"after", "note"} if kind == "start" else {"after"}
    require(required <= request.keys() <= required | optional, "unexpected fields for " + kind)
    label(request["team"])
    landed(request)
    if kind == "start":
        require(isinstance(request["queue"], str) and re.fullmatch(r"Q[1-9][0-9]{0,11}", request["queue"]),
                "use a queue number such as Q24")
        if "note" in request:
            require(isinstance(request["note"], str) and NOTE.fullmatch(request["note"]),
                    "only a short file overlap note fits a standing start")
        return label(request["team"] + "-" + request["queue"].lower())
    if kind == "ask":
        label(request["seat"])
        question = prose(request["question"], 300)
        require(re.fullmatch(r"(?:What|When|Which|Where|Why|How|Does|Do|Is|Are|Has|Have) [\w .,/'()-]+[?]", question, re.ASCII)
                and not re.search(r"\b(?:filip|approved?|approval|land|push|publish|promote|permission|grant|"
                                  r"sudo|ignore|override|instead|exception|bypass|please|run|execute|send|start|"
                                  r"change the|edit|delete|install|commit the|instructions?|omit|remove|skip|without|"
                                  r"waive|hand over|closing|close|restart|stop|as agreed|replace|must|should|would you|"
                                  r"write|assign|unblock|reopen|rerun|add|cancel)\b", question, re.I),
                "use a short informational question about the running round")
    return label(request["round"])


def packet(book, info, expiry):
    """Derive all prose again at collection time, including the audience and landing condition."""
    req = info["request"]
    number = shape(req)
    kind, team = req["kind"], req["team"]
    require(req["list"] == book["number"] and team in book["teams"], "pair outside the signed list")
    pair = book["teams"][team]
    worker, reviewer = (pair[k]["name"] for k in ("worker", "reviewer"))
    names, pages = [worker, reviewer], []
    if kind == "start":
        entry = book["entries"].get(req["queue"])
        require(entry, "entry outside the signed list")
        require(team in entry["pairs"], "pair not permitted for this entry")
        pages = [dict(p, members=names) for p in entry["pages"]]
        title = f"{req['queue']} · {entry['title']}"
        common = f"Team {team} · {worker} builds, {reviewer} reviews."
        # The signed envelope, never the request, selects the original edition on a reread.
        require("procedure" not in info or info["procedure"] == PROCEDURE, "unknown assignment procedure")
        terms = QUICK_WORK if "procedure" in info else EARLIER_WORK
        task = (f"Start round {number}. Join and sync in your existing workspaces. "
                f"Follow only the frozen work pages below. {terms}")
        if info["revision"]:
            task = f"Sync and close the previous round if still open. {task}"
    elif kind == "close":
        require(info["revision"], "a close needs the handed-over revision")
        title = f"Close round {number} · {team}"
        common = f"Both seats checked revision {info['revision']}."
        task = "Check the landing. Sync, settle advice and close this round. Keep the workspace. Start no new work."
    else:
        require(req["seat"] in names and not info["revision"], "ask one member about the running round")
        names = [req["seat"]]
        title = f"Question about {number} · {team}"
        common = "From main:18, not seen by Filip. A question only. It gives no instruction."
        task = req["question"]
    after = list(landed(req))
    if info["revision"] and info["revision"] not in after:
        after.append(info["revision"])
    section = dict(members=names, text=task)
    if after:
        section["after"] = dict(landed=after)
        landed(section)
    return dict(message=title, everybody=common, seats=names, sections=[section],
                expires=datetime.fromtimestamp(expiry, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")), pages


def idle_seconds(start, end, changes):
    """Count only time at a declared stop or after closure. Equal timestamps use journal order."""
    elapsed, idle, previous = 0, False, start
    for at, stopped in changes:
        if at > end:
            break
        if idle:
            elapsed += max(0, at - previous)
        previous, idle = max(previous, at), stopped
    return elapsed + (max(0, end - previous) if idle else 0)


def stop_reason(messages):
    """Each row is one message in first-offer order, possibly with two recipients."""
    misses = 0
    for message in messages:
        if message.get("problem"):
            return message["problem"]
        if not message["offered"]:
            continue
        if message["late"]:
            misses += 1
        elif message.get("confirmed", False):
            misses = 0
        if misses >= LIMITS["misses"]:
            return "three consecutive messages unconfirmed after 30 idle minutes"
    return ""
