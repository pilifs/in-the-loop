"""Typed campaign messages for the disposable CAM-01 journal. No text is a grant."""
from __future__ import annotations

from factory.base import pairing
from factory.rules import blanket
from factory.rules.pair_dispatch import prose, require
import json

FORMAT = "pairs.dispatch.campaign/1"
SCOPE = ("version", "campaign", "parent", "edition", "frozen", "manager", "generation")
ACTIONS = ("start", "question", "follow-up", "revision", "close")
EXCHANGE = ("parent", "exception", "summary")
MAXIMUM = dict(messages=60, closes=40, starts=3, discoveries=12)
DAY = 24 * 3600


def scope(view):
    return {k: view[k] for k in SCOPE}


def identity(view):
    return dict(scope(view), base=view["base"], members=view["members"], retained=view["retained"],
                control=view["control"])


def task(campaign, name):
    prefix = campaign + "/task/"
    require(isinstance(name, str) and name.startswith(prefix), "task outside the campaign")
    pairing.word(name[len(prefix):], "task ID")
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
        pairing.word(entry["phase"], "phase")
        sentence(entry["goal"])
        areas = entry["areas"]
        require(isinstance(areas, list) and len(areas) <= 32, "name the areas for discoveries")
        for area in areas:
            pairing.word(area, "area")
            blanket.check_text(area)
        require(len(areas) == len(set(areas)), "duplicate area")
    require(isinstance(limits, dict) and limits.keys() == MAXIMUM.keys(), "supply all campaign limits")
    for field, cap in MAXIMUM.items():
        require(type(limits[field]) is int and int(field != "discoveries") <= limits[field] <= cap,
                "invalid campaign limit for " + field)


def permission(view, origin, namespace, sequence, objective, work, limits, start, until):
    require(view["eligible"], "campaign inactive or held")
    for name in [view["campaign"], *view["retained"], *(m["seat"] for m in view["members"])]:
        require(name.casefold() not in ("filip", "main", "main-18", "dispatch-18", "sketch", "watcher", "operator"),
                "reserved campaign or member name")
    require(type(start) is int and type(until) is int and 0 < until-start <= DAY,
            "campaign permission must end within a day")
    allowance(view["campaign"], objective, work, limits)
    return dict(format=FORMAT, action="approve", namespace=namespace, sequence=sequence,
                commission=identity(view), membership=view["head"], origin=origin, objective=objective,
                work=work, limits=limits, start=start, until=until, operations=list(ACTIONS + EXCHANGE))


def review(doc):
    """The operator sees every value that will be signed, including both exact owners."""
    return ("Campaign rehearsal only · no authority over integration, publication or permissions.\n"
            "The manager writes the messages. No automatic renewal.\n" + json.dumps(doc, sort_keys=True, indent=2))
