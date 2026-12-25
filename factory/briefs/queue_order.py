"""Whose turn it is. Briefs that share a workspace take turns, in the order of the queue. Briefs with different
workspaces (their setting `workspace`) work side by side.

The brief at work in a workspace is the one that has begun. When none has, it is the first in the queue. A brief that
cannot go on keeps its turn and says why, until the watcher moves it back (`brief_queue.py move`) or sets it aside
(`hold NAME`). It stops no brief of another workspace.

`move` may put a brief that has begun behind others while no run of it is at work and nothing of it waits to land. It
is then marked `parked`: {"at", "by"}, with {"run", "receipt"} when its domain run was interrupted. From then on its
place in the queue decides its turn, as for a brief that has not begun. Its interrupted run is continued when the
turn comes, and until then the workspace is another brief's to use.
"""
from __future__ import annotations

from factory.briefs.queue_settings import effective


def live(data: dict) -> list[dict]:
    return [e for e in data.get("entries") or [] if e.get("state") not in ("done", "removed")]


def begun(entry: dict) -> bool:
    return bool(entry.get("runs") or entry.get("done"))


def workspace(data: dict, entry: dict) -> str:
    return effective({"defaults": {}, **data}, entry)["workspace"]


def by_workspace(data: dict) -> dict[str, dict]:
    """One turn per workspace, in queue order. Keep this selection only while reading the same queue."""
    lanes: dict[str, list[dict]] = {}
    for entry in live(data):
        lanes.setdefault(workspace(data, entry), []).append(entry)
    return {where: next((e for e in lane if begun(e) and not e.get("parked")), lane[0])
            for where, lane in lanes.items()}


def turns(data: dict) -> list[dict]:
    """The briefs whose turn it is, one for each workspace, in the order of the queue."""
    return list(by_workspace(data).values())


def named(data: dict) -> dict:
    """Whose turn it is, for a report: the first brief as `current`, and with several workspaces each one's as `turns`."""
    now = {where: e["name"] for where, e in by_workspace(data).items()}
    return {"current": next(iter(now.values()), None), **({"turns": now} if len(now) > 1 else {})}


def has_turn(data: dict, entry: dict) -> bool:
    return any(e is entry for e in turns(data))


def ahead(data: dict, entry: dict) -> dict | None:
    """The brief that has the turn in ENTRY's workspace, when that is another one."""
    now = by_workspace(data).get(workspace(data, entry))
    return None if now is entry else now


def standing(data: dict) -> dict:
    """The hold and the unfinished briefs in their order, in a few words each. For the record of what depended on them."""
    now = turns(data)
    return {"hold": data.get("hold"), "earlySetup": data.get("earlySetup"),
            **({"plannedHold": data["plannedHold"]} if data.get("plannedHold") else {}),
            "order": [{"name": e["name"], "state": e.get("state"), "workspace": workspace(data, e), "turn": any(e is t for t in now),
                       "begun": begun(e), "parked": bool(e.get("parked")),
                       "holdAfter": effective({"defaults": {}, **data}, e).get("holdAfter")} for e in live(data)]}


def before(data: dict, entry: dict) -> list[dict]:
    """The unfinished briefs that begin or began before ENTRY, whatever their workspace."""
    now, rows = turns(data), live(data)
    if any(e is entry for e in now):
        return []
    place = next((i for i, e in enumerate(rows) if e is entry), len(rows))
    return [*now, *(e for e in rows[:place] if not any(e is n for n in now))]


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
    if not entry.get("parked") or not (now := ahead(data, entry)):
        return None
    return f"{entry['name']} was moved back in the queue and waits behind {now['name']}"
