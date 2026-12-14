"""The brief queue's dead-letter list: entries with a named blocker, set aside so that the queue moves on.

Until 2026-12-04 a Proof Workflow entry that was blocked for a person's decision stayed at the head of the queue,
and `next` went no further: JUnit #6307's original (a frozen routing) and Spring #37234's (VF-108) each stopped
every brief behind them, and Spring's was withdrawn so that the queue could reach them. An entry whose blocker is
named now leaves `entries` for the list `deadLetter` in the same file, keeping its state, its blocker, its batch,
its position and the commit of the line at which it blocked:

    entry["deadLetter"] = {"blocker": {"kind", "stage", "step", "why", "run"}, "since": TIME, "commit": LINE,
                           "position": {"index", "after", "before"}, "batch": ID or None,
                           "hold": {"since", "by", "reason"} or None, "landings": N, "checked": N}

After each landing every entry of the list is asked again whether its blocker still stands, against the landed
line (`recheck`). One the line now unblocks returns to the queue at its position, and its record names the commit
that unblocked it: a line of the queue's log (`unblocked`), an event in the case's `assembly/GENERATION/` folder, and
the entry's own `history`. A held entry stays whatever the line does: by a hold of its own (`brief_queue.py hold
NAME`), or because its submitted batch is held (HOLDS, a committed file, so that a hold lands with the change that
needs it and is in force before any command is run against the queue).

Blocker kinds, and what asks each again:

  routing   the frozen routing leaves the case open (project_routing.checked)      the same check
  handoff   the domain gate refuses the setup's handoff (proof_line.handoff)        the same gate
  land      a phase's landing was refused; the phase awaits a decision             the landing's own checks, dry
  step      another step of the entry failed (brief, notes, checkpoint)             tried again when the line moved,
  start     a phase could not be started, RETRIES times in a row                    RETRIES times at most
  person    a person put it there (`hold NAME` on an entry of the queue)            only `release NAME`

Standard library only.
"""
from __future__ import annotations

import queue_state

from queue_state import everywhere, transition
from queue_settings import Problem

import json
from pathlib import Path

LIST = "deadLetter"
HOLDS = "llm-dlc/loops/dead-letter-holds.json"
RETRIES = 2   # how often an entry whose blocker can only be found by trying is tried again by itself
RETRIED = ("step", "start")


def holds(root: Path) -> dict:
    """The held batches, by the committed file: {BATCH: {"reason", "since", "by", "until"}}."""
    try:
        said = json.loads((Path(root) / HOLDS).read_text())
    except (OSError, ValueError):
        return {}
    return said.get("batches") or {} if isinstance(said, dict) else {}


def find(data: dict, name: str, removed: bool = False) -> tuple[str, dict] | None:
    """The entry of that name and the list it is in: `entries` or the dead-letter list. A removed entry only when asked."""
    for key in ("entries", LIST):
        for e in data.get(key) or []:
            if e["name"] == name and (removed or e.get("state") != "removed"):
                return key, e
    return None


def batch_of(root: Path, data: dict, entry: dict) -> str | None:
    """The submitted batch an entry belongs to: its own record of the submission, its generation entry's (a generated
    brief is queued by its list's entry), or the batch whose members name its case."""
    if (entry.get("submission") or {}).get("batch"):
        return entry["submission"]["batch"]
    if (entry.get(LIST) or {}).get("batch"):
        return entry[LIST]["batch"]
    parent = entry.get("generatedBy")
    if parent:
        for key in ("entries", LIST):
            for e in data.get(key) or []:
                if e["name"] == parent and (e.get("submission") or {}).get("batch"):
                    return e["submission"]["batch"]
    case = entry.get("project")
    if case:
        for path in sorted((Path(root) / "verification/project-submissions").glob("*/*.json")):
            try:
                members = json.loads(path.read_bytes()).get("members") or []
            except (OSError, ValueError):
                continue
            if any(m.get("case") == case for m in members):
                return path.parent.name
    return None


def held(root: Path, entry: dict) -> dict | None:
    """Why a dead-lettered entry stays whatever the line does: its own hold, or its batch's. None: it is asked again."""
    mark = entry.get(LIST) or {}
    if mark.get("hold"):
        return {"scope": "entry", **mark["hold"]}
    batch = mark.get("batch")
    if batch and batch in (said := holds(root)):
        return {"scope": "batch", "batch": batch, **said[batch]}
    return None


def round_of(data: dict, entry: dict) -> dict:
    """The record of the round ENTRY is a member of, as its parent brief holds it ({} for an entry that is none)."""
    member = entry.get("member") or {}
    if not member.get("parent"):
        return {}
    parent = next((e for e in everywhere(data) if e["name"] == member["parent"]), None)
    return ((parent or {}).get("rounds") or {}).get(member.get("round")) or {}


def closed_with_round(data: dict, entry: dict) -> dict | None:
    """Why a dead-lettered entry is no longer the line's to return: it is the member of a round that was sealed with
    it set aside. It stays with that round's record: no re-check asks it again, releases it or starts it, and its
    case is reassessed only through a new round (or by itself, under a new assessment key). On 2026-12-06 a re-check
    after a landing returned such a member, rewrote its handoff and started its domain run, four hours after its
    round had sealed with it blocked."""
    member = entry.get("member") or {}
    if not member.get("parent"):
        return None
    state = round_of(data, entry)
    if state.get("state") != "sealed":
        return None
    # Only a member the seal recorded as set aside: one it recorded otherwise (the budget stopped it, and it goes on
    # as an ordinary case of its family) and that met a blocker afterwards is the line's to return. A round sealed
    # before 2026-12-06 has no such list: there, a member that was set aside by the time of the seal.
    since = (entry.get(LIST) or {}).get("since")
    if "setAside" in state:
        if entry["name"] not in state["setAside"]:
            return None
    elif since and state.get("sealedAt") and str(since) > str(state["sealedAt"]):
        return None
    return {"scope": "round", "parent": member["parent"], "round": member["round"], "slot": member.get("slot"), "since": state.get("sealedAt"),
            "sealSha256": state.get("sealSha256"),
            "reason": (f"round {member['round']} of {member['parent']} is sealed with this member set aside: it stays with that round's "
                       f"record, and its case is reassessed only through a new round (a member declared `attempt: reassessment` "
                       f"that names {member.get('slot')}) or, by itself, under a new assessment key")}


def history(entry: dict, action: str, at: str, **fields) -> None:
    queue_state.history_of(entry).append({"at": at, "action": action, **fields})


def landings(data: dict) -> int:
    """How many landings the queue has made (brief_queue.step counts each): what "after each landing" is measured by."""
    return (data.get("landings") or {}).get("n", 0)


def put(root: Path, data: dict, entry: dict, blocker: dict, *, commit: str | None, at: str, hold: dict | None = None) -> dict:
    """Move ENTRY from the queue to the list, with its blocker and where it was. Returns the mark it was given."""
    entries = data["entries"]
    i = next(i for i, e in enumerate(entries) if e is entry)
    mark = {"blocker": blocker, "since": at, "commit": commit,
            "position": {"index": i, "after": entries[i - 1]["name"] if i else None,
                         "before": entries[i + 1]["name"] if i + 1 < len(entries) else None},
            "batch": batch_of(root, data, entry), "hold": hold, "landings": landings(data), "checked": landings(data)}
    transition(entry, "dead-letter", "queue", "entry set aside", record=mark)
    queue_state.set_aside(data, entry, i)
    history(entry, "dead-lettered", at, blocker=blocker, commit=commit, **({"hold": hold} if hold else {}))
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
    if mark["blocker"]["kind"] in RETRIED:
        queue_state.update_entry(entry, retries=entry.get("retries", 0) + 1)
    history(entry, "unblocked", at, commit=commit, why=why, blocker=mark["blocker"], blockedAt=mark.get("commit"))
    return mark


OUTCOMES = ("recovered", "superseded", "policy-held", "successor-planned")


def archive(data, decisions, *, at, by):
    """Keep terminal records available to the policy and round readers. Caller holds the queue lock."""
    changed = []
    for name, outcome, reason in decisions:
        found = find(data, name)
        if not found or found[0] != LIST:
            raise Problem(f"{name} is not in the dead-letter list")
        entry = found[1]
        mark = entry[LIST]
        if outcome not in OUTCOMES or not reason.strip():
            raise Problem(f"{name}: give an outcome ({', '.join(OUTCOMES)}) and a reason")
        if previous := mark.get("archive"):
            if (previous["outcome"], previous["reason"]) != (outcome, reason.strip()):
                raise Problem(f"{name} already has a different archive decision")
            continue
        policy = mark["blocker"].get("policy") == "provider-filter-stop"
        if not policy and not closed_with_round(data, entry):
            raise Problem(f"{name} is still actionable: only a sealed member or policy stop can be archived")
        if outcome == "policy-held" and not policy:
            raise Problem(f"{name} has no provider policy stop")
        decision = {"outcome": outcome, "reason": reason.strip(), "at": at, "by": by}
        queue_state.update_blocker(entry, archive=decision)
        history(entry, "archived", **decision)
        changed.append(name)
    return changed


def rows(root: Path, data: dict, *, archived=False) -> list[dict]:
    """The active list by default, or the original records with their archive decisions."""
    out = []
    for e in data.get(LIST) or []:
        mark = e[LIST]
        if bool(mark.get("archive")) != archived:
            continue
        out.append({"name": e["name"], "state": e["state"], "project": e.get("project"), "generation": e.get("generation"),
                    "blocker": mark["blocker"], "since": mark["since"], "blockedAt": mark.get("commit"),
                    "position": mark.get("position"), "batch": mark.get("batch"),
                    **({"held": hold} if (hold := held(root, e) or closed_with_round(data, e)) else {}),
                    **({"nextStep": step} if not archived and (step := next_step(root, e)) else {}),
                    **({"archive": mark["archive"], "disposition": "archived"} if archived else {}),
                    **({"reassessedBy": e["reassessedBy"]} if e.get("reassessedBy") else {}),
                    "runs": e.get("runs") or {}, "done": e.get("done") or []})
    return out


def next_step(root: Path, entry: dict) -> str | None:
    """What a person can do for an entry that the line will not unblock by itself. A frozen routing never benefits
    from a better classifier: it is frozen. The same pull request at the same revisions can be classified again
    under a new key, which records the new decision beside the frozen one; or the entry is removed."""
    blocker = entry[LIST]["blocker"]
    if blocker["kind"] == "routing":
        again = ", ".join(f"{r['key']} ({r['entry']})" for r in entry.get("reassessedBy") or [])
        return ((f"reassessed under {again}; this entry keeps its frozen decision: remove it when the reassessment has answered "
                 f"(`brief_queue.py remove {entry['name']}" + (f" --generation {entry['generation']}`)" if entry.get("generation") else "`)"))
                if again else
                f"its routing is frozen: `brief_queue.py reassess {entry['name']} KEY` classifies the same revisions again under a new "
                f"key, beside the frozen decision, or `brief_queue.py remove {entry['name']}"
                + (f" --generation {entry['generation']}`" if entry.get("generation") else "`") + " takes it off. A person's choice")
    if blocker["kind"] == "land":
        return f"its landing was refused and awaits a decision: when it is made, `brief_queue.py release {entry['name']}` asks again"
    if blocker["kind"] == "policy":
        return "it is held by policy, and is neither retried nor rerouted: its brief replaces the position or works without it"
    if blocker["kind"] == "person":
        return f"`brief_queue.py release {entry['name']}` returns it to the queue"
    return None


def line_of(row: dict) -> str:
    blocker, hold = row["blocker"], row.get("held")
    return (f"{row['name']} [{row['state']}] blocked at {blocker.get('step') or blocker.get('stage')} since {row['since']}"
            f" (line {str(row.get('blockedAt') or '?')[:12]}): {blocker['why']}"
            + (f"; batch {row['batch'][:12]}" if row.get("batch") else "")
            + (f"; HELD ({hold['scope']}) since {hold.get('since')}: {hold.get('reason') or hold.get('until') or 'no reason given'}"
               if hold else "; asked again after each landing")
            + (f". Next: {row['nextStep']}" if row.get("nextStep") else ""))
