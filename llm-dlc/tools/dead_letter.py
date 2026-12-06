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
    entry.setdefault("history", []).append({"at": at, "action": action, **fields})


def landings(data: dict) -> int:
    """How many landings the queue has made (brief_queue.step counts each): what "after each landing" is measured by."""
    return (data.get("landings") or {}).get("n", 0)


def everywhere(data: dict) -> list[dict]:
    """Every entry the queue knows, in the queue or set aside: a name or a source is taken when either list has it."""
    return [*(data.get("entries") or []), *(data.get(LIST) or [])]


def put(root: Path, data: dict, entry: dict, blocker: dict, *, commit: str | None, at: str, hold: dict | None = None) -> dict:
    """Move ENTRY from the queue to the list, with its blocker and where it was. Returns the mark it was given."""
    entries = data["entries"]
    i = next(i for i, e in enumerate(entries) if e is entry)
    mark = {"blocker": blocker, "since": at, "commit": commit,
            "position": {"index": i, "after": entries[i - 1]["name"] if i else None,
                         "before": entries[i + 1]["name"] if i + 1 < len(entries) else None},
            "batch": batch_of(root, data, entry), "hold": hold, "landings": landings(data), "checked": landings(data)}
    del entries[i]
    entry[LIST] = mark
    data.setdefault(LIST, []).append(entry)
    history(entry, "dead-lettered", at, blocker=blocker, commit=commit, **({"hold": hold} if hold else {}))
    return mark


def back(data: dict, entry: dict, *, at: str, commit: str | None, why: str) -> dict:
    """Return ENTRY to the queue, where it was: after the entry it followed, else before the one it preceded, else at
    its index. Returns the mark it had."""
    mark = entry.pop(LIST)
    data[LIST] = [e for e in data.get(LIST) or [] if e is not entry]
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
        entry["retries"] = entry.get("retries", 0) + 1
    history(entry, "unblocked", at, commit=commit, why=why, blocker=mark["blocker"], blockedAt=mark.get("commit"))
    return mark


def still_blocked(root: Path, entry: dict, api, line: str | None, *, asked: bool = False, landings: int | None = None) -> str | None:
    """Why ENTRY's blocker still stands against the landed line, or None when the line has unblocked it. ASKED: a
    person released it, so a blocker that can only be found by trying is tried. LANDINGS: how many landings the
    queue has made, against the count the entry was set aside at (`mark["landings"]`): a blocker that can only be
    found by trying is tried again after a landing, and never because the queue committed a line of its own log.

    A refused landing stands until a person releases it, unless the refusal was one the queue can ask again without
    landing (`askable`: land_refusal reproduced it when the entry was set aside) and that check no longer refuses."""
    import proof_line
    import project_routing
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
        mark["checked"] = landings
        if why:
            if mark["blocker"]["kind"] in ("routing", "handoff", "land"):
                mark["blocker"]["why"] = why
            continue
        was = back(data, entry, at=at, commit=line, why="the landed line no longer holds its blocker")
        returned.append({"name": entry["name"], "unblockedBy": line, "blocker": was["blocker"], "blockedAt": was.get("commit"),
                         "since": was.get("since")})
    return returned


def rows(root: Path, data: dict) -> list[dict]:
    """The list as `list` and `status` show it."""
    out = []
    for e in data.get(LIST) or []:
        mark = e[LIST]
        out.append({"name": e["name"], "state": e["state"], "project": e.get("project"), "generation": e.get("generation"),
                    "blocker": mark["blocker"], "since": mark["since"], "blockedAt": mark.get("commit"),
                    "position": mark.get("position"), "batch": mark.get("batch"),
                    **({"held": hold} if (hold := held(root, e) or closed_with_round(data, e)) else {}),
                    **({"nextStep": step} if (step := next_step(root, e)) else {}),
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
