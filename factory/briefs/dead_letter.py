"""The brief queue's set-aside list: briefs taken out of turn by name, so that the queue moves on.

`brief_queue.py hold NAME` moves a brief from `entries` to the list `deadLetter` of the same file. It keeps its state,
its runs and its place, and stays until `release NAME` puts it back:

    entry["deadLetter"] = {"blocker": {"kind", "stage", "step", "why", "run"}, "since": TIME, "commit": LINE,
                           "position": {"index", "after", "before"}, "hold": {"since", "by", "reason"}}

A blocker is of the kind `person`, or of the kind `policy` when a provider's filter stopped the brief's run. A policy
stop is never released: the brief is neither retried nor sent to another model. It can be archived, which takes it off
the list a watcher sees and keeps its record. Until December 2026 the queue also set entries aside by itself and asked
them again after each landing (llm-dlc/retired.md). Archived entries with other kinds of blocker are from that time.

Standard library only.
"""
from __future__ import annotations

from factory.briefs import queue_state

from factory.briefs.queue_state import everywhere, transition  # noqa: F401  (`everywhere` is read through this module)
from factory.briefs.queue_settings import Problem

LIST = "deadLetter"
POLICIES = {"provider-filter-stop": "held by policy after a provider filter stop"}
POLICY_NOTE = "it is neither retried nor rerouted to another model or client (the user's policy, VF-061)"
OUTCOMES = ("recovered", "superseded", "policy-held", "successor-planned")


def find(data: dict, name: str, removed: bool = False) -> tuple[str, dict] | None:
    """The entry of that name and the list it is in: `entries` or the set-aside list. A removed entry only when asked."""
    for key in ("entries", LIST):
        for e in data.get(key) or []:
            if e["name"] == name and (removed or e.get("state") != "removed"):
                return key, e
    return None


def history(entry: dict, action: str, at: str, **fields) -> None:
    queue_state.history_of(entry).append({"at": at, "action": action, **fields})


def landings(data: dict) -> int:
    """How many landings the queue has made."""
    return (data.get("landings") or {}).get("n", 0)


def put(data: dict, entry: dict, blocker: dict, *, commit: str | None, at: str, hold: dict) -> dict:
    """Move ENTRY from the queue to the list, with its blocker and where it was. Returns the mark it was given."""
    entries = data["entries"]
    i = next(i for i, e in enumerate(entries) if e is entry)
    mark = {"blocker": blocker, "since": at, "commit": commit,
            "position": {"index": i, "after": entries[i - 1]["name"] if i else None,
                         "before": entries[i + 1]["name"] if i + 1 < len(entries) else None}, "hold": hold}
    transition(entry, "dead-letter", "queue", "entry set aside", record=mark)
    queue_state.set_aside(data, entry, i)
    history(entry, "dead-lettered", at, blocker=blocker, commit=commit, hold=hold)
    return mark


def back(data: dict, entry: dict, *, at: str, commit: str | None, why: str) -> dict:
    """Return ENTRY to the queue, where it was: after the entry it followed, else before the one it preceded, else at
    its index. Returns the mark it had."""
    mark = entry[LIST]
    transition(entry, "return", "queue", "entry returned")
    queue_state.take_back(data, entry)
    entries, place = data["entries"], mark.get("position") or {}
    names = [e["name"] for e in entries]
    if place.get("after") in names:
        at_index = names.index(place["after"]) + 1
    elif place.get("before") in names:
        at_index = names.index(place["before"])
    else:
        at_index = min(place.get("index") or 0, len(entries))
    entries.insert(at_index, entry)
    history(entry, "unblocked", at, commit=commit, why=why, blocker=mark["blocker"], blockedAt=mark.get("commit"))
    return mark


def archive(data, decisions, *, at, by):
    """Take policy stops off the list a watcher sees, with the outcome. The caller holds the queue lock."""
    changed = []
    for name, outcome, reason in decisions:
        found = find(data, name)
        if not found or found[0] != LIST:
            raise Problem(f"{name} is not set aside")
        entry = found[1]
        mark = entry[LIST]
        if outcome not in OUTCOMES or not reason.strip():
            raise Problem(f"{name}: give an outcome ({', '.join(OUTCOMES)}) and a reason")
        if previous := mark.get("archive"):
            if (previous["outcome"], previous["reason"]) != (outcome, reason.strip()):
                raise Problem(f"{name} already has a different archive decision")
            continue
        if mark["blocker"].get("policy") not in POLICIES:
            raise Problem(f"{name} is still actionable: only a policy stop can be archived")
        decision = {"outcome": outcome, "reason": reason.strip(), "at": at, "by": by}
        queue_state.update_blocker(entry, archive=decision)
        history(entry, "archived", **decision)
        changed.append(name)
    return changed


def rows(data: dict, *, archived=False) -> list[dict]:
    """The list a watcher sees, or the archived records with the decision on each."""
    out = []
    for e in data.get(LIST) or []:
        mark = e[LIST]
        if bool(mark.get("archive")) != archived:
            continue
        out.append({"name": e["name"], "state": e["state"], "blocker": mark["blocker"], "since": mark["since"],
                    "blockedAt": mark.get("commit"), "position": mark.get("position"),
                    **({"held": mark["hold"]} if mark.get("hold") else {}),
                    **({"archive": mark["archive"], "disposition": "archived"} if archived else {"nextStep": next_step(e)}),
                    "runs": e.get("runs") or {}, "done": e.get("done") or []})
    return out


def next_step(entry: dict) -> str:
    if entry[LIST]["blocker"]["kind"] == "policy":
        return POLICY_NOTE
    return f"`brief_queue.py release {entry['name']}` returns it to the queue"


def line_of(row: dict) -> str:
    blocker, hold = row["blocker"], row.get("held") or {}
    return (f"{row['name']} [{row['state']}] set aside at {blocker.get('step') or blocker.get('stage')} since {row['since']}"
            f" (line {str(row.get('blockedAt') or '?')[:12]}): {blocker['why']}"
            + (f"; held by {hold['by']}" if hold.get("by") else "")
            + (f". Next: {row['nextStep']}" if row.get("nextStep") else ""))
