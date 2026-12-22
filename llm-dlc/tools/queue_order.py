"""Whose turn it is. The queue works on its briefs in its own order, one at a time.

The brief at work is the one that has begun. When none has, it is the first in the queue. A brief that cannot go on
keeps its turn and says why, until the watcher moves it back (`brief_queue.py move`) or sets it aside (`hold NAME`).

`move` may put a brief that has begun behind others while no run of it is at work and nothing of it waits to land. It
is then marked `parked`: {"at", "by"}, with {"run", "receipt"} when its domain run was interrupted. From then on its
place in the queue decides its turn, as for a brief that has not begun. Its interrupted run is continued when the
turn comes, and until then the shared workspace is another brief's to use.
"""
from __future__ import annotations


def live(data: dict) -> list[dict]:
    return [e for e in data.get("entries") or [] if e.get("state") not in ("done", "removed")]


def begun(entry: dict) -> bool:
    return bool(entry.get("runs") or entry.get("done"))


def current(data: dict) -> dict | None:
    """The brief whose turn it is, or None when the queue has no unfinished one."""
    rows = live(data)
    return next((e for e in rows if begun(e) and not e.get("parked")), None) or next(iter(rows), None)


def before(data: dict, entry: dict) -> list[dict]:
    """The unfinished briefs that have their turn before ENTRY."""
    now, rows = current(data), live(data)
    place = next((i for i, e in enumerate(rows) if e is entry), len(rows))
    return [] if entry is now else [now, *(e for e in rows[:place] if e is not now)] if now else []


def suspended(entry: dict, run: dict) -> bool:
    """Whether the domain run that was interrupted when ENTRY was moved back is still as it was then."""
    mark = entry.get("parked") or {}
    name = (entry.get("runs") or {}).get("domain")
    return bool(name and name == mark.get("run") and run.get("name", name) == name
                and mark.get("receipt") and mark["receipt"] == run.get("endedLegReceipt") and run.get("stopAsked")
                and run.get("memberGeneration") == (entry.get("generation") or 0)
                and entry.get("state") == "domain" and "review-start" not in entry.get("done", ())
                and not (entry.get("runs") or {}).get("review"))


def waits(data: dict, entry: dict) -> str | None:
    """Why ENTRY's work is neither continued nor landed now: it was moved back, and another brief has the turn."""
    if not entry.get("parked") or (now := current(data)) is entry:
        return None
    return f"{entry['name']} was moved back in the queue and waits behind {now['name']}"
