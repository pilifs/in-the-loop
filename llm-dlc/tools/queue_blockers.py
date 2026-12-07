"""Re-evaluate queue blockers against the pinned sources, setup, and current landing."""
from __future__ import annotations
import json
from pathlib import Path
import proof_line
import queue_state
import project_routing
from dead_letter import LIST, RETRIES, back, held, closed_with_round

def still_blocked(root: Path, entry: dict, api, line: str | None, *, asked: bool = False, landings: int | None = None) -> str | None:
    """Why ENTRY's blocker still stands against the landed line, or None when the line has unblocked it. ASKED: a
    person released it, so a blocker that can only be found by trying is tried. LANDINGS: how many landings the
    queue has made, against the count the entry was set aside at (`mark["landings"]`): a blocker that can only be
    found by trying is tried again after a landing, and never because the queue committed a line of its own log.

    A refused landing stands until a person releases it, unless the refusal was one the queue can ask again without
    landing (`askable`: land_refusal reproduced it when the entry was set aside) and that check no longer refuses."""
    mark = entry[LIST]
    blocker = mark["blocker"]
    kind = blocker["kind"]
    try:
        if kind == "routing":
            directory = Path(root) / entry["project"]
            decision = project_routing.checked(directory, json.loads((directory / "comparison.json").read_bytes()))
            return decision["firstBlocker"] if decision and decision["decision"] == "open" else None
        if kind == "handoff":
            why = proof_line.handoff(root, entry)[1]
            return None if why == proof_line.SCOPE_NOTE else why
        if kind == "land":
            dry = getattr(api, "land_refusal", None)
            if asked:
                return dry(root, entry, blocker.get("run")) if dry else None
            if not dry or not blocker.get("askable"):
                return blocker["why"]
            return dry(root, entry, blocker.get("run"))
    except (OSError, ValueError, KeyError) as exc:
        return f"its blocker could not be asked again: {exc}"
    if kind == "policy":
        return blocker["why"]   # nothing the line lands lifts a policy's hold, and neither does a release
    if kind == "person":
        if blocker.get("batchHold") and not held(root, entry):
            return None  # it was there for its batch's hold alone (a reopened generation), and the hold has ended
        return None if asked else blocker["why"]
    if asked:
        return None
    if entry.get("retries", 0) >= RETRIES:
        return f"{blocker['why']} (tried again {RETRIES} times; `brief_queue.py release {entry['name']}` tries once more)"
    return None if landings is not None and landings != mark.get("landings") else blocker["why"]


def recheck(root: Path, data: dict, api, line: str | None, at: str, landings: int | None = None) -> list[dict]:
    """After a landing: ask every entry of the list again, and return to the queue each one the line has unblocked.
    Returns a row for each entry that returned, naming the commit that unblocked it. A held entry is not asked, and
    neither is one that was asked since the last landing (LANDINGS, the queue's count of them)."""
    returned = []
    for entry in list(data.get(LIST) or []):
        mark = entry[LIST]
        if held(root, entry) or closed_with_round(data, entry) or (landings is not None and mark.get("checked") == landings):
            continue
        why = still_blocked(root, entry, api, line, landings=landings)
        queue_state.update_blocker(entry, checked=landings)
        if why:
            if mark["blocker"]["kind"] in ("routing", "handoff", "land"):
                queue_state.update_blocker(entry, blocker={**mark["blocker"], "why": why})
            continue
        was = back(data, entry, at=at, commit=line, why="the landed line no longer holds its blocker")
        returned.append({"name": entry["name"], "unblockedBy": line, "blocker": was["blocker"], "blockedAt": was.get("commit"),
                         "since": was.get("since")})
    return returned

