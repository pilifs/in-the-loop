"""Advisor notes about deferred decisions. No delivery or permission path reads these notes."""
from __future__ import annotations

from pathlib import Path
import re

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import blanket as policy
from factory.rules.pair_dispatch import canonical, decode, prose, require
from . import dispatch_blanket as window, dispatch_blanket_audit as audit, dispatch_blanket_limits as limits
from . import dispatch_groups as groups, dispatch_permission as permission, dispatch_window as view
from .dispatch_files import read_file
from .dispatch_terminal import quoted
from .pair_dispatch import slot

TEXT = ("reason", "decision", "resume")
OPEN = {"open", "waiting", "blocked", "direct channel only", "expired unsigned", "evidence unavailable"}


def marker(ref):
    return limits.lock(ref, "decision-notes")


def restored(ref):
    return limits.lock(ref, "interactive-review")


def collecting(d, grant, ref, running):
    return (running and grant.get("collectDecisions") is True and d.clock() < grant["until"]
            and not d.work.value(restored(ref))[0])


def notifications(d, grant, ref):
    """An early return to conversation or a replacement is a one-time change for the advisor."""
    lines, changes = [], []
    def notice(tag, text):
        marker = limits.lock(ref, tag)
        if not d.work.value(marker)[0]:
            lines.append(text)
            changes.append(itl.put(marker, True, 0))
    if grant.get("collectDecisions") and d.work.value(restored(ref))[0]:
        notice("restored-notice", "Interactive review restored · dispatch decisions " + grant["number"])
    previous = int(grant["number"][1:])-1
    if previous and not d.work.value(limits.lock(ref, "previous-notice"))[0]:
        old_ref = d.work.value(window.window(f"B{previous}"))[0]
        if old_ref and d.work.value(marker(old_ref))[0]:
            notice("previous-notice", f"B{previous} ended · review its questions separately · dispatch decisions B{previous}")
    return lines, changes


def history(d, grant, ref):
    """Follow immutable versions from one per-window head. A prior note is never overwritten."""
    tip, generation = d.work.value(marker(ref))
    while tip:
        note = decode(d.vault.read(tip))
        require(note["window"] == ref and note["version"] == generation and generation > 0
                and note["advisor"] == grant["origin"]["assignment"], "decision history unavailable")
        yield note
        generation -= 1
        tip = note["previous"]
    require(not generation, "missing decision history")


def latest(d, grant, ref):
    notes = {}
    for note in history(d, grant, ref):
        notes.setdefault(note["source"], note)
    return notes


def message(d, grant, ref, match):
    number, direct, i = int(match[1]), match[2], int(match[3])
    require(d.work.value(window.keep(number))[0] == ref, "message outside this window")
    group, docs = groups.frozen(d, number)
    require(group["origin"] == grant["origin"], "different group sender")
    if direct:
        require(i <= len(group["yours"]), "no such direct item")
        return dict(origin=groups.group_id(number), work=f"direct item {number}-{i}", evidence=key(group),
                    status="direct channel only")
    require(i <= len(docs), "no such numbered message")
    doc = docs[i-1]
    selected = d.work.value(slot(doc["draft"]))[0]
    status = selected
    if selected not in ("open", "withdrawn", "cancelled"):
        approval = d.work.show(selected)["event"]
        require(approval["data"]["draft"] == doc["draft"], "wrong selection")
        status = "released under the window" if approval["kind"] == policy.APPROVAL else "personal approval"
    if selected == "open" and window.deferred(d, doc) <= d.clock():
        status = "expired unsigned"
    return dict(origin=doc["draft"], evidence=key(doc) if selected in ("open", "withdrawn", "cancelled") else selected,
                status=status,
                work=", ".join(doc["packet"]["seats"]))


def report(d, grant, source):
    row = d.work.show(source)
    require(row and row["event"]["kind"] == "PairHandoff", "no such waiting report")
    event = row["event"]
    data = event["data"]
    require(data["state"] in ("waiting", "blocked"), "name a waiting or blocked report")
    member = data["member"]
    assigned = pairing.event(d.work, member, "PairAssigned")
    who, owner = assigned["data"], assigned["actor"]
    name = who["seat"]
    seat = grant["seats"].get(name)
    require(who["role"] in pairing.EDITORS and event["actor"] == owner and event["inputs"] == [member],
            "not an editor's own report")
    outside = not (seat and who["team"] == seat["team"] and who["role"] == seat["role"]
                   and pairing.session(owner) == "pairs/session/" + seat["owner"])
    now = next(d.work.events(kind="PairHandoff", member=member, newest=True, limit=1))["event"]
    answer = d.work.value(limits.lock("answer", "answer " + source))[0]
    status = data["state"]
    if answer:
        status = "answer signed · check delivery"
    elif now["id"] != source or d.work.value(pairing.active(name))[0] != member:
        status = "superseded · " + now["data"]["state"]
    elif d.work.value("pairs/owner/" + name)[0] != pairing.session(owner):
        status = "superseded · owner changed"
    work = f"{who['team']}/{who['round']} · {name}"
    return dict(origin=source, work=work + (" · outside this window" if outside else ""),
                evidence=now["id"], status=status)


def observe(d, grant, ref, source):
    require(isinstance(source, str), "name a source")
    group = re.fullmatch(r"([1-9][0-9]{0,11})-(direct-)?([1-9][0-9]{0,11})", source)
    if group:
        return message(d, grant, ref, group)
    require(re.fullmatch("[0-9a-f]{32}", source), "name a waiting report, GROUP-N or GROUP-direct-N")
    return report(d, grant, source)


def parse(raw):
    note = decode(raw)
    if isinstance(note, dict) and set(note) == {"source", "followup"}:
        require(isinstance(note["source"], str) and "\n" not in prose(note["followup"], 512),
                "name a direct item and give one line about the discussion")
        return note
    require(isinstance(note, dict) and set(note) == {"source", *TEXT},
            "give source, reason, decision and resume")
    for field in TEXT:
        require("\n" not in prose(note[field], 512), "use one line for " + field)
    return note


def park(d, actor, number, file):
    """One append with the same evidence and window. It cannot decide the underlying item."""
    note = parse(read_file(Path(file)))
    grant, ref = view.lookup(d, number)
    require(grant, "no such window")
    if "followup" in note:
        return followup(d, actor, grant, ref, note)
    who, checks = window.active(d, ref, grant)
    require(actor == who, "only the enrolled actions advisor records a question")
    before = d.work.ask({"status": {}})["head"]
    active, _ = audit.state(d, grant, ref)
    require(collecting(d, grant, ref, active), "interactive review is in effect")
    observed = observe(d, grant, ref, note["source"])
    require(observed["status"] in ("open", "direct channel only", "waiting", "blocked"),
            "source already settled or superseded")
    tip, generation = d.work.value(marker(ref))
    saved = dict(note, **observed, window=ref, advisor=grant["origin"]["assignment"])
    prior = latest(d, grant, ref).get(note["source"])
    if prior and all(prior[k] == v for k, v in saved.items()):
        return "Already recorded · " + number + "/" + note["source"]
    raw = canonical(dict(saved, previous=tip, version=generation+1, at=int(d.clock())))
    digest = d.vault.save(raw)
    require(d.clock() < grant["until"], window.ENDED)
    d.work.apply(*checks, itl.check(name=restored(ref), generation=0),
                 itl.put(marker(ref), digest, generation), expect=before)
    return "Recorded for review · " + number + "/" + note["source"] + " · no action taken"


def followup(d, actor, grant, ref, note):
    """A direct conversation has no dispatcher receipt. Attribute the annotation to the advisor."""
    sender, who, snapshot = permission.origin(d)
    require(actor == who and sender == grant["origin"] and grant["scope"] == d.scope, "different advisor")
    tip, generation = d.work.value(marker(ref))
    earlier = latest(d, grant, ref).get(note["source"])
    require(earlier and earlier["status"] == "direct channel only", "name a recorded direct item")
    if earlier.get("followup") != note["followup"]:
        from .pair_dispatch import guards
        record = dict(earlier, followup=note["followup"], previous=tip, version=generation+1, at=int(d.clock()))
        d.work.apply(*guards(snapshot), itl.put(marker(ref), d.vault.save(canonical(record)), generation))
    return "Advisor follow-up recorded · no answer or permission issued"


def resume(d, actor, number):
    audit.access(d, actor)
    grant, ref = view.lookup(d, number)
    require(grant and grant.get("collectDecisions") is True, "no collection preference in this window")
    if actor.get("kind") != "person":
        require(permission.origin(d)[0] == grant["origin"], "only this window's advisor can restore review")
    if not d.work.value(restored(ref))[0]:
        d.work.apply(itl.put(restored(ref), True, 0))
    return f"Interactive review restored · dispatch decisions {number} · permissions unchanged"


def current(d, grant, ref, note):
    if "followup" in note:
        return dict(status="advisor noted a discussion · no authority", evidence=note["evidence"])
    try:
        return observe(d, grant, ref, note["source"])
    except (Problem, OSError, KeyError, ValueError):
        return dict(status="evidence unavailable", evidence=note["origin"])


def counts(d, grant, ref):
    notes = latest(d, grant, ref)
    return len(notes), sum(current(d, grant, ref, note)["status"] in OPEN for note in notes.values())


def previous(d, number):
    """Surface open questions after replacement without carrying the instruction forward."""
    old = range(int(number[1:])-1, 0, -1)
    refs = limits.snapshot(d.work, [{"value": window.window(f"B{n}")} for n in old])
    windows = [(n, row["value"]) for n, row in zip(old, refs, strict=True) if row["value"]]
    rows = limits.snapshot(d.work, [{"value": marker(ref)} for _, ref in windows])
    for (n, ref), row in zip(windows, rows, strict=True):
        if not row["value"]:
            continue
        try:
            prior = window.verify(d, ref, historical=True)
            _, pending = counts(d, prior, ref)
            if not pending:
                continue
            state = f"{pending} still open"
        except (Problem, OSError, KeyError, ValueError):
            state = "decision notes unavailable"
        yield f"B{n} · {state} · dispatch decisions B{n}"


def mode(d, grant, ref, running):
    number = grant["number"]
    if collecting(d, grant, ref, running):
        state = f"Collect decisions until {permission.utc(grant['until'])} · continue independent work"
    else:
        state = "Interactive review · check earlier questions now"
    older = list(previous(d, number))
    if not grant.get("collectDecisions"):
        return ["Interactive review · no deferral for " + number, *older[:3]]
    try:
        total, pending = counts(d, grant, ref)
        count = f"{total} recorded, {pending} open"
    except (Problem, OSError, KeyError, ValueError):
        count = "decision notes unavailable"
    return [f"{state} · {count} · dispatch decisions {number}", *older[:3]]


def listing(d, actor, number, *, details):
    audit.access(d, actor)
    grant, ref = view.lookup(d, number)
    require(grant, "no such window")
    running, _ = audit.state(d, grant, ref)
    lines = [*mode(d, grant, ref, running), "Advisor notes only · no decision, permission or delivery"]
    try:
        notes = latest(d, grant, ref)
    except (Problem, OSError, KeyError, ValueError):
        return [*lines, "Decision notes unavailable · check the original reports and groups."]
    for source, note in notes.items():
        now = current(d, grant, ref, note)
        lines.append(f"{grant['number']}/{source} · {note['work']} · {now['status']}")
        details.append(source + " · origin " + note["origin"] + " · latest evidence " + now["evidence"])
        for field in TEXT:
            lines.append(field.capitalize() + " · " + quoted(note[field]))
        if "followup" in note:
            lines.append("Advisor follow-up · " + quoted(note["followup"]))
    for note in history(d, grant, ref):
        details.append(f"Version {note['version']} · {permission.utc(note['at'])} · {note['source']} · "
                       f"{note['status']} · evidence {note['evidence']}")
        details.extend(field.capitalize() + " · " + quoted(note[field]) for field in TEXT)
        if "followup" in note:
            details.append("Advisor follow-up · " + quoted(note["followup"]))
    lines.append("Use --full for prior versions. Check unsigned messages and waiting reports with dispatch show "
                 + grant["number"])
    return lines
