"""Two changes to the brief queue made at the same time, brought together.

`brief_queue.py next` no longer holds the queue's lock while it lands, publishes or starts a run (queue_lock.py): it
works on the queue as it read it, and when it saves, another command (`add`, `set`, `move`, `remove`, `hold`) may
have changed the file meanwhile. `merged(base, mine, theirs)` gives the queue with both changes: BASE is the queue
as the handover read it, MINE what the handover made of it, THEIRS the file as it stands.

The rules, each for a case that can happen:

  - a value only one side changed is that side's; where both changed a mapping, its keys are merged one by one;
  - a list of plain values (an entry's `done`) keeps what either side added and loses what either side removed;
  - entries are told apart by name, in whichever of the queue's lists they are (`entries`, `deadLetter`). An entry
    one side added is kept. An entry the handover moved between the lists is where the handover put it; otherwise it
    is where the other command left it;
  - the order of a list is the other command's when it reordered (a `move`), else the handover's, and an entry only
    one side has goes right after the entry it followed on that side;
  - an entry the other command removed stays removed (`state: removed`), with whatever the handover recorded for it;
  - any other value both sides changed is the handover's: it is the side that knows what a step did.

Standard library only.
"""
from __future__ import annotations

import copy
import json

ENTRY_LISTS = ("entries", "deadLetter")


def _key(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _plain_list(value) -> bool:
    return isinstance(value, list)


def _merge(base, mine, theirs):
    if mine == theirs or theirs == base:
        return mine
    if mine == base:
        return theirs
    if isinstance(mine, dict) and isinstance(theirs, dict):
        was = base if isinstance(base, dict) else {}
        out = {}
        for key in dict.fromkeys([*theirs, *mine]):
            if key in mine and key in theirs:
                out[key] = _merge(was.get(key), mine[key], theirs[key])
            elif key in mine:   # theirs has no such key: it took it away, unless it is new or the handover changed it
                if key not in was or mine[key] != was[key]:
                    out[key] = mine[key]
            elif key not in was or theirs[key] != was[key]:
                out[key] = theirs[key]
        return out
    if _plain_list(mine) and _plain_list(theirs):
        was = {_key(v) for v in base} if isinstance(base, list) else set()
        gone = (was - {_key(v) for v in theirs}) | (was - {_key(v) for v in mine})
        out, seen = [], set()
        for value in [*mine, *theirs]:
            k = _key(value)
            if k not in seen and k not in gone:
                seen.add(k)
                out.append(value)
        return out
    return mine


def _named(doc: dict) -> dict:
    return {e["name"]: (key, e) for key in ENTRY_LISTS for e in doc.get(key) or []}


def _woven(backbone: list[str], other: list[str]) -> list[str]:
    """BACKBONE with each name only OTHER has put right after the name it followed there (or first)."""
    out = list(backbone)
    for i, name in enumerate(other):
        if name in out:
            continue
        before = next((n for n in reversed(other[:i]) if n in out), None)
        out.insert(out.index(before) + 1 if before is not None else 0, name)
    return out


def merged(base: dict, mine: dict, theirs: dict) -> dict:
    """The queue with what both sides changed since BASE. It changes none of its arguments."""
    if theirs == base:
        return copy.deepcopy(mine)
    if mine == base:
        return copy.deepcopy(theirs)
    rest = lambda doc: {k: v for k, v in doc.items() if k not in ENTRY_LISTS}
    out = copy.deepcopy(_merge(rest(base), rest(mine), rest(theirs)))
    was, ours, others = _named(base), _named(mine), _named(theirs)
    entries, where = {}, {}
    for name in dict.fromkeys([*others, *ours]):
        b, m, t = was.get(name), ours.get(name), others.get(name)
        if m and t:
            entry = copy.deepcopy(_merge(b[1] if b else None, m[1], t[1]))
            removed_there = t[1].get("state") == "removed" and (not b or b[1].get("state") != "removed")
            if removed_there and entry.get("state") != "removed":
                entry["state"] = "removed"
                for key in ("disposition",):
                    if key in t[1]:
                        entry[key] = t[1][key]
            where[name] = m[0] if (b is None or m[0] != b[0]) else t[0]
            # A hold the other side set since the base (a person's `hold NAME`) stands whatever this side did with
            # the entry meanwhile: it is in the dead-letter list, with the mark that carries the hold.
            mark = lambda row: (row[1].get("deadLetter") or {}) if row else {}
            if mark(t).get("hold") and mark(t).get("hold") != mark(b).get("hold"):
                where[name] = "deadLetter"
                entry["deadLetter"] = copy.deepcopy({**mark(t), **{k: v for k, v in (entry.get("deadLetter") or {}).items() if k != "hold"},
                                                     "hold": mark(t)["hold"]})
        else:
            entry = copy.deepcopy((m or t)[1])
            where[name] = (m or t)[0]
        if entry.get("state") == "removed":
            where[name] = "entries"  # a removed entry is among the entries, where `reopen` looks for it
        if where[name] == "entries":
            entry.pop("deadLetter", None)  # the mark is the list's: an entry that is in the queue has none
        entries[name] = entry
    for key in ENTRY_LISTS:
        here = lambda doc: [e["name"] for e in doc.get(key) or [] if where.get(e["name"]) == key]
        base_order, my_order, their_order = here(base), here(mine), here(theirs)
        common = [n for n in base_order if n in their_order]
        reordered_there = [n for n in their_order if n in common] != common
        order = _woven(their_order, my_order) if reordered_there else _woven(my_order, their_order)
        if order or key in mine or key in theirs:
            out[key] = [entries[name] for name in order]
    return out
