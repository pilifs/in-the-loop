#!/usr/bin/env python3
"""What the agents did: versioned events of an agent's turns, and a reader that explains them for any client.

    from itl_turns import explain
    report = explain(Events().read())       # rows of a journal. Other events are passed over
    python3 itl_turns.py trace.jsonl        # the same from a saved trace, --json for the whole answer

Whoever launches a client builds its events with `row`. This file needs Python alone: no client, no plugin and no
journal. It answers which attempt ran, which tools ended and how, what it used and cost, and what stays unknown.
Unknown is never zero. The events hold names, counts and digests, and never a prompt, a command, a path or a reply.
See turns.md.
"""
from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import sys

SCHEMA = "itl-agent-turns/v1"
SOURCE = "agent-turn/"  # and the client. Each client is a source of its own, and keeps its name in the answer
VERSION = 1
# What a launcher can see of its client. An attempt names what it observes, so that none seen and not looked for differ.
FACETS = ("progress", "tools", "tool-outcomes", "compaction", "usage", "cost")
# `input` is what was sent and not read from a cache. `cache_write` is a part of `input`, and `reasoning` of `output`.
TOKENS = ("input", "cache_read", "cache_write", "output", "reasoning")
OUTCOMES = ("answered", "failed", "cancelled", "mismatched", "not-started", "unknown")
SCOPES = ("attempt", "conversation")

_WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:@+/-]{0,199}")
_DIGEST = re.compile(r"[0-9a-f]{64}")
_ID = re.compile(r"[0-9a-f]{32}")
_KEY = re.compile(r"(.+)/(0|[1-9][0-9]{0,8})")


def _matches(pattern):
    return lambda value: isinstance(value, str) and pattern.fullmatch(value) is not None


_word, _digest = _matches(_WORD), _matches(_DIGEST)


def _one_of(*words):
    return lambda value: isinstance(value, str) and value in words


def _count(value):
    return type(value) is int and 0 <= value < 1 << 63


def _whole(value):
    return type(value) is int and -(1 << 63) <= value < 1 << 63


def _flag(value):
    return type(value) is bool


def _amount(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9]{1,18}(\.[0-9]{1,18})?", value) is not None


def _facets(value):
    return isinstance(value, list) and all(map(_one_of(*FACETS), value)) and len(set(value)) == len(value)


def _tokens(value):
    return isinstance(value, dict) and set(value) <= set(TOKENS) and all(map(_count, value.values()))


def _evidence(value):
    return isinstance(value, list) and all(
        isinstance(v, dict) and set(v) == {"what", "sha256"} and _word(v["what"]) and _digest(v["sha256"]) for v in value)


# Each kind with the facts that it must hold and those that it may. Every event also names its attempt, and may name its
# evidence: what was kept and its SHA-256, which shows nothing of the content. To change a kind, raise VERSION.
KINDS = {
    # Before anything is started. A request that is tried again keeps its `turn` and gets a new `attempt`.
    "TurnReserved": ({"turn": _word, "client": _word, "session": _word, "number": _count, "observes": _facets},
                     {"model": _word, "effort": _word, "resumes": _word, "prompt": _digest}),
    # The client's process is there, and the request may have arrived. Without this nobody knows, until it is settled.
    "TurnLaunched": ({}, {}),
    # The client named its conversation.
    "ConversationBound": ({"conversation": _word, "resumed": _flag}, {}),
    # How many messages the agent has finished in this attempt so far.
    "TurnProgressed": ({"messages": _count}, {}),
    # `call` is a name within the attempt. Never pass on a client's own ID if it says something.
    "ToolStarted": ({"call": _word, "tool": _word}, {}),
    "ToolEnded": ({"call": _word, "tool": _word, "outcome": _one_of("completed", "failed", "cancelled", "unknown")},
                  {"exit": _whole}),
    "ContextCompacted": ({"trigger": _one_of("auto", "manual", "unknown")}, {}),
    # What was used so far: in this attempt, or in the whole conversation by the client's own running counter. A later
    # report of an attempt replaces its earlier one. A count that the client didn't give is left out, and is no zero.
    "UsageReported": ({"scope": _one_of(*SCOPES), "tokens": _tokens}, {}),
    # The same for money. `basis` says if the client named the amount or somebody worked it out from a price list.
    "CostReported": ({"scope": _one_of(*SCOPES), "usd": _amount, "basis": _one_of("client", "estimate")}, {}),
    # Somebody asked the client to stop. It can still finish first.
    "CancelRequested": ({}, {"by": _one_of("person", "host", "limit")}),
    # The confirmed end, once. `client`: its own closing word. `host`: its process ended without one. `reconciled`:
    # nobody saw the end, and it was looked for later. Only then the outcome can be `unknown`, and one later answer may
    # replace it.
    "TurnSettled": ({"outcome": _one_of(*OUTCOMES), "basis": _one_of("client", "host", "reconciled")}, {"exit": _whole}),
}


def identity(source: str, key: str) -> str:
    """The ID that the journal gives this source and key (itl_events.identity)."""
    return hashlib.sha256(b"itl-event/v1\0" + source.encode(errors="replace") + b"\0" + key.encode(errors="replace")).hexdigest()[:32]


def problem(kind: str, data: dict) -> str | None:
    """Why these facts are no event of this version, or None."""
    if not isinstance(kind, str) or kind not in KINDS:
        return "unknown kind"
    if not isinstance(data, dict):
        return "no facts"
    needed, allowed = KINDS[kind]
    checks = {"attempt": _word, **needed, **allowed, "evidence": _evidence}
    if wrong := [name for name in checks if (name in data and not checks[name](data[name]))
                 or (name not in data and (name in needed or name == "attempt"))]:
        return "missing or unusable: " + ", ".join(wrong)
    if not data.keys() <= checks.keys():  # the name of a strange fact may say something itself
        return "facts that this kind doesn't have"
    if kind == "TurnSettled" and data["outcome"] == "unknown" and data["basis"] != "reconciled":
        return "an unknown outcome that nobody looked for"
    return None


def row(client: str, attempt: str, position: int, kind: str, /, *, start: str | None = None,
        occurred: str | None = None, **facts) -> dict:
    """One event, as `Events.append` takes it. The journal adds its ID (`identity`). POSITION counts the events of an attempt from 0, its reservation, so that a
    reader notices a missing one. START is the ID of the `ToolStarted` that a `ToolEnded` belongs to."""
    data = {"attempt": attempt, **({"client": client} if kind == "TurnReserved" else {}), **facts}
    if why := problem(kind, data):
        raise ValueError(f"{kind}: {why}")
    if not _word(client) or not _count(position) or (position == 0) != (kind == "TurnReserved"):
        raise ValueError("an attempt starts with its reservation, at position 0")
    source, key = SOURCE + client, f"{attempt}/{position}"
    inputs = [] if position == 0 else [identity(source, f"{attempt}/0"), *([start] if start else [])]
    return dict(source=source, key=key, kind=kind, version=VERSION, data=data, inputs=inputs, occurred=occurred)


def load(text: str) -> tuple[list[dict], list[dict]]:
    """The rows of a saved trace, one JSON object a line, and a gap for each line that can't be read. A cut file ends in
    one."""
    rows, gaps = [], []
    for number, line in enumerate(text.split("\n"), 1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except (ValueError, RecursionError):
            value = None
        if isinstance(value, dict):
            rows.append(value)
        else:
            gaps.append({"line": number, "why": "no readable event"})
    return rows, gaps


def explain(rows: Iterable[dict], *, gaps: Iterable[dict] = ()) -> dict:
    """What these events say, in the order in which they were recorded. A row that can't be used becomes a gap with its
    reason, and nothing is guessed from it. `used` and `cost` cover whole conversations, each counted once."""
    gaps, seen, attempts = list(gaps), {}, {}
    for item in rows:
        source = item.get("source")
        if not isinstance(source, str) or not source.startswith(SOURCE):
            continue
        if "id" not in item and isinstance(item.get("key"), str):  # one that was never in a journal
            item = {**item, "id": identity(source, item["key"])}
        ident, said = item.get("id"), (item.get("kind"), item.get("version"), item.get("data"), item.get("inputs"))
        if why := _unusable(item, source):
            # Repeat nothing that isn't checked: a strange event can hold anything.
            named = _KEY.fullmatch(item["key"]) if isinstance(item.get("key"), str) else None
            attempt = attempts.get((source, named[1])) if named else None
            if attempt:
                attempt["partial"] = True
            gaps.append({"event": ident if _matches(_ID)(ident) else None, "client": attempt and attempt["client"],
                         "attempt": attempt and attempt["attempt"], "why": why})
        elif ident in seen:  # the same event once more changes nothing
            if seen[ident] != said:
                if attempt := attempts.get((source, item["data"]["attempt"])):
                    attempt["partial"] = True  # nobody knows which one is right
                gaps.append({"event": ident, "client": source.removeprefix(SOURCE), "attempt": item["data"]["attempt"],
                             "why": "another event has this ID"})
        else:
            seen[ident] = said
            gaps += [{"event": ident, "client": source.removeprefix(SOURCE), "attempt": item["data"]["attempt"],
                      "why": why} for why in _take(attempts, source, item)]
    found = list(attempts.values())
    _ends(found)
    # A gap that belongs to no attempt here may hide another one.
    hidden = any((gap.get("client"), gap.get("attempt")) not in {(a["client"], a["attempt"]) for a in found} for gap in gaps)
    conversations = _conversations(found, gaps)
    for attempt in found:
        for name in [name for name in attempt if name.startswith("_")]:
            del attempt[name]
    return {"schema": SCHEMA, "attempts": found, "conversations": conversations,
            **{name: _total(name, [c[name] for c in conversations], hidden) for name in ("used", "cost")}, "gaps": gaps}


def _unusable(item, source):
    version, key = item.get("version"), item.get("key")
    if type(version) is int and version != VERSION:
        return f"version {version} needs another reader"
    if version != VERSION or type(version) is not int:
        return "no version"
    if why := problem(item.get("kind"), item.get("data")):
        return why
    named = _KEY.fullmatch(key) if isinstance(key, str) else None
    if (not _word(source.removeprefix(SOURCE)) or not named or named[1] != item["data"]["attempt"]
            or (named[2] == "0") != (item["kind"] == "TurnReserved") or item.get("id") != identity(source, key)
            or not isinstance(item.get("inputs"), list)):
        return "an ID that doesn't belong to it"
    return None


def _take(attempts, source, item):
    """Add one event to its attempt. Returns what is wrong with its place there."""
    kind, data = item["kind"], item["data"]
    name, position = (source, data["attempt"]), int(item["key"].rpartition("/")[2])
    if kind == "TurnReserved":
        if source != SOURCE + data["client"]:
            return ["a reservation for another client"]
        observes = set(data["observes"])
        attempts[name] = {
            **{k: data[k] for k in ("attempt", "turn", "client", "session", "number")},
            **{k: data.get(k) for k in ("model", "effort", "resumes")},
            "launched": False, "conversation": None, "resumed": None,
            "messages": 0 if "progress" in observes else None, "compactions": 0 if "compaction" in observes else None,
            "tools": [] if "tools" in observes else None, "used": None, "cost": None, "cancelRequested": False,
            "end": None, "outcome": None, "basis": None, "exit": None, "last": None,
            "notObserved": [facet for facet in FACETS if facet not in observes], "partial": False, "evidence": [],
            "next": 1, "_id": item["id"], "_calls": {}, "_reports": {}}
        problems = []
    elif name not in attempts:
        return ["its attempt has no reservation here"]
    else:
        attempt, problems = attempts[name], []
        if position < attempt["next"]:
            problems = ["it comes after a later event of its attempt"]
        else:
            if position > attempt["next"]:
                problems.append("events of its attempt are missing before it")
            attempt["next"] = position + 1
            why = ("it doesn't name the reservation of its attempt" if item["inputs"][:1] != [attempt["_id"]]
                   else _add(attempt, kind, data, item))
            problems += [why] if why else []
        attempt["partial"] |= bool(problems)
        if problems and problems != ["events of its attempt are missing before it"]:
            return problems
    attempt = attempts[name]
    attempt["last"] = {"kind": kind, "at": item["occurred"] if _word(item.get("occurred")) else None}
    attempt["evidence"] += data.get("evidence", ())
    return problems


def _add(attempt, kind, data, item):
    if attempt["outcome"] not in (None, "unknown") or attempt["outcome"] and kind != "TurnSettled":
        return "its attempt had ended"
    if kind == "TurnLaunched":
        if attempt["launched"]:
            return "its attempt was launched already"
        attempt["launched"] = True
    elif kind == "TurnSettled":
        if (data["outcome"] == "not-started") == attempt["launched"] and data["outcome"] != "unknown":
            return "its outcome doesn't fit a launch" if attempt["launched"] else "its attempt wasn't launched"
        attempt.update(outcome=data["outcome"], basis=data["basis"], exit=data.get("exit"))
    elif not attempt["launched"]:
        return "its attempt wasn't launched"
    elif kind == "ConversationBound":
        if attempt["conversation"]:
            return "its attempt has a conversation already"
        attempt.update(conversation=data["conversation"], resumed=data["resumed"])
    elif kind == "TurnProgressed":
        attempt["messages"] = max(attempt["messages"] or 0, data["messages"])
    elif kind == "ContextCompacted":
        attempt["compactions"] = (attempt["compactions"] or 0) + 1
    elif kind == "CancelRequested":
        attempt["cancelRequested"] = True
    elif kind == "UsageReported":
        attempt["_reports"]["used"] = (data["scope"], data["tokens"], None)
    elif kind == "CostReported":
        attempt["_reports"]["cost"] = (data["scope"], {"usd": Decimal(data["usd"])}, data["basis"])
    else:
        return _call(attempt["_calls"], kind, data, item)
    return None


def _call(calls, kind, data, item):
    tool = calls.get(data["call"])
    if kind == "ToolStarted":
        if tool:
            return "its call was there already"
        calls[data["call"]] = {"call": data["call"], "tool": data["tool"], "started": True, "outcome": None,
                               "exit": None, "_id": item["id"]}
        return None
    if tool is None:  # some calls are only told of when they are over
        if len(item["inputs"]) > 1:
            return "the start of its call is missing"
        tool = calls[data["call"]] = {"call": data["call"], "tool": data["tool"], "started": False}
    elif tool["outcome"] or tool["tool"] != data["tool"] or item["inputs"][1:] != [tool["_id"]]:
        return "it doesn't belong to the open call of that name"
    tool.update(outcome=data["outcome"], exit=data.get("exit"))
    return None


def _ends(attempts):
    """Say of each attempt if its end is confirmed. A last sign of life is no end."""
    latest = {(a["client"], a["session"]): a for a in attempts}
    for attempt in attempts:
        if attempt["_calls"]:
            attempt["tools"] = [{k: v for k, v in tool.items() if k != "_id"} for tool in attempt["_calls"].values()]
        followed = latest[attempt["client"], attempt["session"]] is not attempt
        attempt["end"] = ("missed" if attempt["outcome"] == "unknown" else "confirmed" if attempt["outcome"]
                          else "interrupted" if followed else "open")


def _conversations(attempts, gaps):
    """Count each conversation once, over all attempts that worked in it."""
    order = {}
    for attempt in attempts:
        # Only one that is known not to have started used nothing. Any other may have worked in the conversation that it
        # was sent into. Without a conversation it stands alone.
        if attempt["outcome"] != "not-started":
            place = attempt["conversation"] or attempt["resumes"]
            order.setdefault((attempt["client"], place, None if place else attempt["attempt"]), []).append(attempt)
    return [{"client": client, "conversation": place, "attempts": [a["attempt"] for a in members],
             **{name: _measure(name, place, members, gaps) for name in ("used", "cost")}}
            for (client, place, _), members in order.items()]


def _measure(name, place, members, gaps):
    """What a conversation used or cost, and the share of each attempt.

    A running counter also rises by what an attempt used whose report never came. So a rise belongs to all attempts since
    the report before it, and adding the counters of two attempts up would count the first one twice."""
    reports = [(a, *a["_reports"][name]) for a in members if a["_reports"].get(name) and a["_reports"][name][1]]
    for attempt in members:  # a report without a single count says only that nothing is known
        if name in attempt["_reports"]:
            attempt[name] = _shown(name, {}, None, covers=[attempt["attempt"]])
    if place is None and any(scope == "conversation" for _, scope, *_ in reports):  # another count may hold it already
        gaps.append({"client": members[0]["client"], "attempt": members[0]["attempt"],
                     "why": f"a running count without a named conversation can't be placed ({name})"})
        return _shown(name, {}, None, complete=False)
    bases = {basis for *_, basis in reports}
    basis = bases.pop() if len(bases) == 1 else "estimate" if bases else None
    scopes = {scope for _, scope, *_ in reports}
    fresh = members[0]["resumed"] is False
    settled = [a["outcome"] not in (None, "unknown") and not a["partial"] for a in members]
    whole = bool(reports) and reports[-1][0] is members[-1] and settled[-1]  # a later count covers an earlier gap
    if scopes == {"conversation"}:
        before, place_of, start = ({} if fresh else None), {a["attempt"]: i for i, a in enumerate(members)}, 0
        highest = {}
        for attempt, _, values, its in reports:
            end = place_of[attempt["attempt"]] + 1
            share = {} if before is None else {k: n - before.get(k, 0) for k, n in values.items()
                                               if k in before or (fresh and start == 0)}
            if any(n < highest.get(k, 0) for k, n in values.items()):  # also if the last report lacked it
                gaps.append({"client": attempt["client"], "attempt": attempt["attempt"],
                             "why": f"the running count of its conversation fell ({name})"})
                return _shown(name, {}, None, complete=False)
            attempt[name] = _shown(name, share, its, covers=[a["attempt"] for a in members[start:end]])
            before, start = values, end
            highest |= values
        return _shown(name, before, basis, complete=whole)
    for attempt, scope, values, its in reports:
        if scope == "attempt":
            attempt[name] = _shown(name, values, its, covers=[attempt["attempt"]])
    if len(scopes) > 1:
        gaps.append({"client": members[0]["client"], "conversation": place,
                     "why": f"its attempts count in two ways, so their sum is unknown ({name})"})
        return _shown(name, {}, None, complete=False)
    return _shown(name, _added([values for _, _, values, _ in reports]), basis,
                  complete=whole and fresh and all(settled) and len(reports) == len(members))


def _added(parts):
    """A count that one part lacks is missing in the sum."""
    return {k: sum(p[k] for p in parts) for k in (parts[0] if parts else ()) if all(k in p for p in parts)}


def _shown(name, values, basis, **more):
    if name == "cost":
        usd = values.get("usd")
        return {"usd": None if usd is None else format(usd, "f"), "basis": basis if values else None, **more}
    return {"tokens": {k: values[k] for k in TOKENS if k in values}, "missing": [k for k in TOKENS if k not in values],
            **more}


def _total(name, parts, hidden):
    """The sum over all conversations. If one of them is open, it is what is known so far."""
    complete = bool(parts) and not hidden and all(p["complete"] for p in parts)
    if name == "cost":
        known = [p for p in parts if p["usd"] is not None]
        bases = {p["basis"] for p in known}
        return _shown("cost", _added([{"usd": Decimal(p["usd"])} for p in known]),
                      bases.pop() if len(bases) == 1 else "estimate", complete=complete)
    return _shown("used", _added([p["tokens"] for p in parts if p["tokens"]]), None, complete=complete)


def describe(report: dict) -> str:
    """The answer for a person, a line for each thing that is known or missing."""
    def tokens(used):
        words = [f"{n} {k.replace('_', ' ')}" for k, n in used["tokens"].items()]
        if words and used["missing"]:
            words.append(f"{', '.join(used['missing']).replace('_', ' ')} not given")
        return " · ".join(words) or "unknown"

    def cost(value):
        return "unknown" if value["usd"] is None else f"{value['usd']} USD ({value['basis']})"

    def least(value, words):
        return words if value["complete"] or words == "unknown" else "at least " + words

    out, number = [], {(a["client"], a["attempt"]): a["number"] for a in report["attempts"]}
    for a in report["attempts"]:
        end = {"confirmed": a["outcome"], "missed": "nobody saw its end", "open": "no confirmed end",
               "interrupted": "no confirmed end, and another attempt followed"}[a["end"]]
        out.append(f"{a['client']} · session {a['session']} · attempt {a['number']} · {end}"
                   + (" after a request to stop" if a["cancelRequested"] else ""))
        if a["end"] != "confirmed":
            out.append(f"  last sign    {a['last']['kind']}" + (f" at {a['last']['at']}" if a["last"]["at"] else ""))
        place = (f"{a['conversation']} · {'resumed' if a['resumed'] else 'new'}" if a["conversation"] else
                 "never named" if a["launched"] else "none, and nothing says that it was launched")
        out.append(f"  conversation {place}")
        for tool in a["tools"] or ():
            state = tool["outcome"] or ("not observed" if "tool-outcomes" in a["notObserved"] else "no end seen")
            out.append(f"  tool {tool['call']:<7} {tool['tool']} · {state}"
                       + (f" · exit {tool['exit']}" if tool["exit"] is not None else ""))
        for name, show in (("used", tokens), ("cost", cost)):
            if a["launched"] and name not in a["notObserved"] and (name != "used" or "usage" not in a["notObserved"]):
                value = a[name]
                others = [str(number[a["client"], c]) for c in value["covers"] if c != a["attempt"]] if value else []
                out.append(f"  {name:<12} " + (show(value) if value else "not reported")
                           + (f" · together with attempt {', '.join(others)}" if others else ""))
        if a["notObserved"]:
            out.append("  not observed " + ", ".join(a["notObserved"]))
        if a["partial"]:
            out.append("  partial      some of its events are missing or unusable")
    for c in report["conversations"]:
        out.append(f"{c['client']} conversation {c['conversation'] or 'without a name'} · {least(c['used'], tokens(c['used']))} · "
                   f"{least(c['cost'], cost(c['cost']))}")
    for gap in report["gaps"]:
        named = {**gap, "attempt": number.get((gap.get("client"), gap.get("attempt")), gap.get("attempt"))}
        where = " ".join(f"{named[k]}" if k == "client" else f"{k} {named[k]}"
                         for k in ("client", "attempt", "conversation", "line", "event") if named.get(k) is not None)
        out.append(" · ".join(filter(None, ["gap", where, gap["why"]])))
    return "\n".join(out) or "No events of agent turns."


def main(args: list[str]) -> int:
    files = [a for a in args if a != "--json"]
    if len(files) != 1 or files[0].startswith("-"):
        print("expected itl_turns.py TRACE.jsonl [--json]", file=sys.stderr)
        return 2
    rows, gaps = load(Path(files[0]).read_text(encoding="utf-8", errors="replace"))
    report = explain(rows, gaps=gaps)
    print(json.dumps(report, indent=1) if "--json" in args else describe(report))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
