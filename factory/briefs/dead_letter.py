"""The brief queue's set-aside list: briefs taken out of turn by name, so that the queue moves on.

`brief_queue.py hold NAME` moves a brief from `entries` to the list `deadLetter` of the same file. It keeps its state,
its runs and its place, and stays until `release NAME` puts it back:

    entry["deadLetter"] = {"blocker": {"kind", "stage", "step", "why", "run"}, "since": TIME, "commit": LINE,
                           "position": {"index", "after", "before"}, "hold": {"since", "by", "reason"}}

`after` and `before` name its neighbors. They count the briefs that are set aside themselves, each in its place.
With the queue's alone, two briefs that stood side by side would name the same brief before them, and could come back in
the wrong order.

A blocker is of the kind `person`, or of the kind `policy` when a provider's filter stopped the brief's run. A policy
stop is not released: the brief is neither retried nor sent to another model. It can be archived, which takes it off
the list a watcher sees and keeps its record. The one way back is a person's (`release NAME --end-review`): it ends a
stopped review after the rounds that it finished, and the brief goes on without the rest. The entry's history keeps the
stop and who ended the review. Until December 2026 the queue also set entries aside by itself and asked
them again after each landing (llm-dlc/retired.md). Archived entries with other kinds of blocker are from that time.

Standard library only.
"""
from __future__ import annotations

from factory.briefs import queue_order, queue_state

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


def with_those_aside(data: dict) -> list[dict]:
    """The queue's entries with the ones set aside in their places among them: after the entry each followed, else before
    the one it preceded. When all its neighbors are also set aside, use the last saved index to place the group."""
    line, aside = list(data["entries"]), list(data.get(LIST) or [])

    def place(side, step):
        for entry in reversed(aside):  # the last one set aside stood closest
            name = (entry[LIST].get("position") or {}).get(side)
            if name and (i := next((i for i, e in enumerate(line) if e["name"] == name), None)) is not None:
                line.insert(i + step, entry)
                del aside[index_in(aside, entry)]
                return True

    while aside:
        if place("after", 1) or place("before", 0):
            continue
        # No neighbor remains on the queue. The last brief taken out recorded
        # its index with the others already absent. Put it back first so a
        # later append stays behind the group whichever brief returns first.
        last = aside.pop()
        index = (last[LIST].get("position") or {}).get("index")
        if isinstance(index, int):
            line.insert(index, last)
    return line


def index_in(entries: list[dict], entry: dict) -> int | None:
    return next((i for i, e in enumerate(entries) if e is entry), None)


def put(data: dict, entry: dict, blocker: dict, *, commit: str | None, at: str, hold: dict) -> dict:
    """Move ENTRY from the queue to the list, with its blocker and where it was. Returns the mark it was given."""
    i, line = index_in(data["entries"], entry), with_those_aside(data)
    here = index_in(line, entry)
    mark = {"blocker": blocker, "since": at, "commit": commit,
            "position": {"index": i, "after": line[here - 1]["name"] if here else None,
                         "before": line[here + 1]["name"] if here + 1 < len(line) else None}, "hold": hold}
    transition(entry, "dead-letter", "queue", "entry set aside", record=mark)
    queue_state.set_aside(data, entry, i)
    history(entry, "dead-lettered", at, blocker=blocker, commit=commit, hold=hold)
    return mark


def back(data: dict, entry: dict, *, at: str, commit: str | None, why: str) -> dict:
    """Return ENTRY to the queue, where it was among the others (with_those_aside), else at its index. Returns the mark it
    had."""
    mark, entries, line = entry[LIST], data["entries"], with_those_aside(data)
    here = index_in(line, entry)
    if here is None:
        at_index = min((mark.get("position") or {}).get("index") or 0, len(entries))
    else:
        at_index = sum(not e.get(LIST) for e in line[:here])
    transition(entry, "return", "queue", "entry returned")
    queue_state.take_back(data, entry)
    entries.insert(at_index, entry)
    history(entry, "unblocked", at, commit=commit, why=why, blocker=mark["blocker"], blockedAt=mark.get("commit"))
    return mark


def ended_review(entry: dict, run: str) -> dict | None:
    """How a person ended the review RUN of this brief after a provider's filter had stopped it, or None."""
    return next((row for row in reversed(entry.get("history") or []) if row.get("action") == "review-ended" and row.get("run") == run), None)


def start_refusal(data: dict, run: str, session: str | None, queue: dict, review: dict | None, workspace: str | None) -> str | None:
    """Why RUN does not start after a provider's filter stop, or None. It would go on with the stopped session, or it would be
    another review of the work whose review was stopped, by whatever name, client or model. QUEUE is the queue's record of the
    run, REVIEW what it reviews. The author's final pass is no review."""
    if why := queue_state.flag_refusal(data, session, run):
        return why
    if queue.get("phase") == "final" or not review and queue.get("phase") != "review":
        return None
    for entry in everywhere(data):
        if entry.get("state") in ("done", "removed"):
            continue
        runs, aside = entry.get("runs") or {}, entry.get(LIST) or {}
        ended = ended_review(entry, runs.get("review"))
        stopped = (aside.get("blocker") or {}).get("policy") in POLICIES and entry.get("state") == "review"
        # While it has the turn, whatever is reviewed in its workspace is its work, also under another domain run's name.
        there = ended and not aside and workspace and workspace == queue_order.workspace(data, entry)
        if (ended or stopped) and (entry["name"] == queue.get("entry") or there or runs.get("domain") and runs["domain"] == (review or {}).get("domainRun")):
            return (f"{run} does not start: a provider's filter stopped the review of {entry['name']}"
                    + (", and a person ended it there" if ended else "") + f". The work gets no other review: {POLICY_NOTE}")
    return None


def told_of(ended: dict) -> str:
    """The same in a sentence, for the author's final pass, the landing's report and the queue's log."""
    n, planned = ended["finished"], ended.get("planned")
    left = f"round {n + 1}" if planned == n + 1 else f"rounds {n + 1} to {planned}" if planned else "the rounds after that"
    return (f"a provider's filter stopped {ended['run']} in round {n + 1}" + (f" of {planned}" if planned else "")
            + f". {ended['by'][:1].upper()}{ended['by'][1:]} ended the review there, so {left} never finished")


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
