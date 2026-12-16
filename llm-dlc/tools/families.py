"""Families of queue entries: whom a piece of work is for, and which family the brief queue works for now.

Until 2026-12-05 the queue took the first unfinished entry, and its dispatcher the Proof Workflow entries at the
head up to the first brief (proof_line.prefix). A product brief that delegated a round of proofs could therefore
never have them run while it was the open entry before them, and Kafka's brief asked the watcher to requeue it by
hand five times. The queue now selects a **family** first, and eligible work within it:

  - every entry belongs to one family. A brief is its own family, named for it, unless one is named for it
    (`add BRIEF family=KEY`, `set NAME family=KEY`); a standalone pull request belongs to the business-as-usual
    family (`bau`); a case a brief delegated (rounds.py) inherits its parent's family, and an explicit assignment
    that says otherwise is refused. Who assigned a family, and how, is on the entry (`family`). An entry from before
    families has no such record and is read by the same defaults: nothing of the history is rewritten;
  - one family is active at a time (`families.active` in the queue's file, with the turn's `epoch`), and only its
    entries start, are continued and land. The others are parked: their running jobs go on and their results are
    collected, their queued jobs wait (jobs/family_gate.py, which the runner reads), and nothing of theirs is
    resumed or landed until they are active again;
  - a turn is a family's chance to finish what it is in the middle of: for a brief with rounds, the brief itself,
    through every round it delegates (since 2026-12-06 a round that has drained gives the turn back to its parent
    brief, which is the one that can use its results; until then the turn ended with the round's last landing, and
    twice went to a brief that stood behind the one the user had put first); for `bau`, the entries that were
    eligible when the turn began (or the first `bauQuantum` of them). When the turn is over and the family is
    drained (no session at work, no landing due), the next turn goes to the waiting family that is ready and stands
    first in the queue's order; `move`, `--after` and `--before` are therefore the operator's control, and
    `families next KEY` is the operator's word for one turn: it is honoured when the active family's turn ends,
    when it cannot go on, and at the seal of a round of the active family. A family is passed over when the turn
    goes to a family that stands behind it in the queue's order (one that was asked for, or that went first by
    this very rule); one passed over `familyPassLimit` times while ready goes first whatever its place: that is
    the one use of age. Waiting for a family that stands before it, or behind a round of the active family, is not
    being passed over;
  - a hold a person sets holds every family: nothing new starts in any of them until it is lifted (`resume`). A
    brief with `holdAfter=yes` that has begun keeps the turn until it is done, when the queue holds itself: no
    other family is given a turn meanwhile, whatever becomes of its rounds;
  - a family may be parked until a named condition (`families park KEY --until landed:NAME` or `--until word`): it
    is given no turn until the entry NAME is done, or until a person or the watcher says `families unpark KEY`. Its
    entries stay in the queue, where `move` moves them. This is how turn order is changed; the dead-letter list is
    for blocked work;
  - a family that cannot go on (every entry of it waits for a person, the budget or a prerequisite that is stalled)
    gives its turn up early, and is not asked again until something of it has changed or a turn has ended;
  - a brief may declare an exclusive span with a round (`exclusive: {"through": ROUND}`, rounds.py): from that
    round's release until the named round of the same brief is sealed, no other family with a brief of its own is
    given a turn, so that no product change of another family lands between the two. Business as usual still takes
    its turns. The span ends with the seal, with the brief, or with `rounds abandon`;
  - the family gate adds no CPU, memory, disk, start or spend authority: the stages' limits, the cap on cases in
    flight, the host's reservations and the spend and start limits hold as before, within the family that is active.

`select` is the one writer of the selection. It is called by `brief_queue.py next` with the queue as it works on it,
and changes nothing unless a turn has ended. Standard library only.
"""
from __future__ import annotations

import queue_state

import hashlib
import json
import time
import re
import dead_letter
import proving

BAU = "bau"
NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,47}")
HISTORY = 40     # how many past turns the queue's file keeps (its log has every one)
# How an entry stands, for its family (stand): what counts as at work, as something that can go on by itself, and
# as waiting for something outside the queue.
STALL_SECONDS = 600   # how long a round may be out with nothing of it in the queue before its family gives the turn up
AT_WORK = ("running", "landing")
# `generator`: an entry a run submitted, which waits for that run's landing. The run is at work on this machine on the
# entry's behalf, so the entry's family keeps its claim to its turn, as the queue has always waited at such an entry.
MOVES = ("startable", "queue-step", "jobs", "generator")
OUTSIDE = ("person", "watcher", "budget", "prerequisite")


def attention_actor(attention) -> str:
    """Whether an `attention` record waits on a person (sign-in) or the watcher (failed/stopped run, stuck jobs)."""
    if isinstance(attention, dict):
        if attention.get("actor") in ("person", "watcher"):
            return attention["actor"]
        if "a person must sign in" in str(attention.get("why") or ""):
            return "person"
    return "watcher"


class Problem(ValueError):
    pass


def checked_key(key) -> str:
    if not isinstance(key, str) or not NAME.fullmatch(key):
        raise Problem(f"a family's name is 1 to 48 lowercase letters, digits and hyphens, beginning with a letter or a digit: {key!r}")
    return key


def key_of(entry: dict) -> str:
    """The family an entry belongs to: the one on record, else the default of its kind (see the header)."""
    record = entry.get("family")
    if isinstance(record, dict) and record.get("key"):
        return record["key"]
    return BAU if entry.get("project") else entry["name"]


def assignment(entry: dict) -> dict:
    """The family with who assigned it and how: the record, or the default that stands in for one."""
    record = entry.get("family")
    if isinstance(record, dict) and record.get("key"):
        return dict(record)
    if entry.get("project"):
        return {"key": BAU, "method": "default: a standalone pull request belongs to business as usual"}
    return {"key": entry["name"], "method": "default: a brief is its own family"}


def assign(entry: dict, key: str, *, method: str, by: str, at: str, parent: str | None = None) -> dict:
    """Record ENTRY's family. A case a brief delegated keeps its parent's: another one is refused, and so is a
    change of family for an entry that has begun (its sessions, jobs and landings were admitted under the old one)."""
    checked_key(key)
    current = entry.get("family") if isinstance(entry.get("family"), dict) else None
    member = entry.get("member") or {}
    if member.get("family") and key != member["family"]:
        raise Problem(f"{entry['name']} is a delegated case of {member.get('parent')} (round {member.get('round')}) and belongs to its "
                      f"family {member['family']}: it cannot be assigned to {key}")
    if current and current.get("key") == key:
        return current
    if current and current.get("method") == "inherited" and current.get("parent"):
        raise Problem(f"{entry['name']} inherited the family {current['key']} from {current['parent']}: it cannot be assigned to {key}")
    if has_begun(entry):
        raise Problem(f"{entry['name']} has begun in the family {key_of(entry)}: its family is not changed now")
    if key == BAU and not entry.get("project"):
        # A turn of business as usual is bounded by what was queued when it began: a brief there that delegated a
        # round would keep the turn open while its cases, released in the middle of it, stood outside the turn.
        raise Problem(f"{BAU} is the family of pull requests submitted by themselves: the brief {entry['name']} is its own family, "
                      f"or one that is named for it")
    queue_state.update_entry(entry, family={"key": key, "method": method, "by": by, "at": at, **({"parent": parent} if parent else {})})
    return entry["family"]


def live(data: dict) -> list[dict]:
    return [e for e in data.get("entries") or [] if e.get("state") not in ("done", "removed")]


def order(data: dict) -> list[str]:
    """The families with an unfinished entry, in the queue's order: each stands where its first such entry does."""
    return list(dict.fromkeys(key_of(e) for e in live(data)))


def of(data: dict, key: str) -> list[dict]:
    return [e for e in live(data) if key_of(e) == key]


def spans(data: dict) -> list[dict]:
    """The exclusive spans that are open: a round released with `exclusive.through`, whose named later round of the
    same brief is neither sealed nor abandoned, of a brief that has not ended."""
    out = []
    for entry in live(data):
        known = entry.get("rounds") or {}
        for round_, state in known.items():
            through = (state.get("exclusive") or {}).get("through")
            if not through or state.get("state") == "abandoned" or (known.get(through) or {}).get("state") in ("sealed", "abandoned"):
                continue
            out.append({"family": key_of(entry), "parent": entry["name"], "from": round_, "through": through, "since": state.get("releasedAt")})
    return out


def excluded(data: dict, key: str) -> dict | None:
    """The open span that keeps the family KEY from a turn, or None: another family's span, when KEY has a brief of
    its own (a family of cases alone lands no product change, and is never kept out)."""
    if not any(not e.get("project") for e in of(data, key)):
        return None
    return next((span for span in spans(data) if span["family"] != key), None)


def span_text(span: dict) -> str:
    return (f"the exclusive span of {span['parent']}: no other family with a brief of its own is given a turn between its rounds "
            f"{span['from']} and {span['through']} (it ends when round {span['through']} is sealed, when {span['parent']} ends, or "
            f"with `brief_queue.py rounds abandon {span['parent']} --reason TEXT`)")


def record(data: dict) -> dict:
    return queue_state.family_state(data)


def active(data: dict) -> str | None:
    return (data.get("families") or {}).get("active")


def policy(data: dict) -> dict:
    """The selection's controls, kept with the assembly policy (proof_line.DEFAULTS): `bauQuantum` (how many entries
    not yet begun a turn of `bau` takes; 0: all that are there when it begins), `familyPassLimit` (how often a ready
    family is passed over before it goes first), `familyYield` (`blocked`: a family gives its turn up early only when
    nothing of it can go on without a person, the budget or a stalled prerequisite; `jobs`: also when all it waits
    for is its own jobs)."""
    stored = data.get("assembly") or {}
    return {"bauQuantum": int(stored.get("bauQuantum", 0) or 0), "familyPassLimit": int(stored.get("familyPassLimit", 3) or 3),
            "familyYield": str(stored.get("familyYield", "blocked"))}


def settings(data: dict, key: str) -> dict:
    """A family's own settings (`brief_queue.py families set KEY NAME=VALUE`). `projectShare`: how many cases of one
    upstream project may be ahead in the family's generation at once. It keeps fairness between projects in `bau`
    (the assembly policy's value), and is off (0) for any other family unless set: a family whose cases share one
    project would have two of them ahead at a time."""
    own = dict(((data.get("families") or {}).get("settings") or {}).get(key) or {})
    if "projectShare" not in own:
        own["projectShare"] = int((data.get("assembly") or {}).get("projectShare", 2)) if key == BAU else 0
    return own


# -- a family parked until a condition, and a brief that holds the queue after it

def parks(data: dict) -> dict:
    return (data.get("families") or {}).get("parks") or {}


def known(data: dict) -> list[str]:
    """Every family an entry of the queue or of its dead-letter list belongs to, in the queue's order."""
    return list(dict.fromkeys([*order(data), *(key_of(e) for e in data.get("deadLetter") or [])]))


def until_of(text: str) -> dict:
    """A park's condition as it is typed: `landed:NAME` (the entry NAME is done) or `word` (`families unpark`)."""
    kind, _, name = str(text or "").partition(":")
    if kind == "word" and not name:
        return {"word": True}
    if kind == "landed" and name:
        return {"landed": name}
    raise Problem(f"a family is parked `--until landed:NAME` (the queue entry NAME is done) or `--until word` (until "
                  f"`brief_queue.py families unpark KEY`): {text!r}")


def park(data: dict, key: str, until: dict, *, by: str, at: str, reason: str = "") -> dict:
    """Park the family KEY until its condition is met: it is given no turn meanwhile. Nothing at work is interrupted:
    a parked family that is active finishes what is under way, and its turn then ends."""
    if key not in known(data):
        raise Problem(f"no family {key} with an entry in the queue or its dead-letter list: {', '.join(known(data)) or 'the queue has none'}")
    if until.get("landed"):
        name = until["landed"]
        named = entry_named(data, name)
        if named is None or named.get("state") == "removed":
            raise Problem(f"no queue entry {name}: a family is parked until an entry that is in the queue is done")
        if key_of(named) == key:
            raise Problem(f"{name} belongs to the family {key} itself: it would wait for its own entry for ever")
        if landed(data, name):
            raise Problem(f"{name} is done already: there is nothing to park {key} for")
        # An entry that will never be done lifts nothing: one a policy holds, and the member of a sealed round.
        mark = named.get("deadLetter") or {}
        if (mark.get("blocker") or {}).get("kind") == "policy":
            raise Problem(f"{name} is held by policy, and is never done: park {key} `--until word`, or until another entry")
        if mark and (closed := dead_letter.closed_with_round(data, named)):
            raise Problem(f"{name} will not be done: {closed['reason']}. Park {key} `--until word`, or until another entry")
        # A family that waits for an entry of a family that waits, in the end, for an entry of this one.
        family, seen = key_of(named), {key}
        while family in parks(data) and family not in seen:
            seen.add(family)
            other = entry_named(data, (parks(data)[family].get("until") or {}).get("landed"))
            if other is None:
                break
            family = key_of(other)
            if family == key:
                raise Problem(f"{name} belongs to the family {key_of(named)}, which is parked until an entry of {key} is done "
                              f"({' -> '.join([key, *sorted(seen - {key}), key])}): the two would wait for each other for ever")
    row = {"until": until, "by": by, "at": at, **({"reason": reason} if reason else {})}
    record(data).setdefault("parks", {})[key] = row
    if record(data).get("requested") == key:
        record(data).pop("requested")
    return row


def entry_named(data: dict, name: str | None) -> dict | None:
    """The entry NAME, in the queue or in its dead-letter list."""
    return next((e for e in [*(data.get("entries") or []), *(data.get("deadLetter") or [])] if e["name"] == name), None) if name else None


def landed(data: dict, name: str) -> bool:
    """Whether the work of the entry NAME has landed: it is done, and so is every brief its generation queued (a case
    is two entries: the list whose generation writes the brief, and the brief, which is set up and proved)."""
    named = entry_named(data, name)
    if named is None or named.get("state") != "done":
        return False
    made = [e for e in [*(data.get("entries") or []), *(data.get("deadLetter") or [])]
            if e.get("generatedBy") == name and e.get("state") != "removed" and e["name"] != name]
    return all(landed(data, e["name"]) for e in made)


def unpark(data: dict, key: str) -> dict:
    if key not in parks(data):
        raise Problem(f"the family {key} is not parked" + (f" ({', '.join(parks(data))} {'is' if len(parks(data)) == 1 else 'are'})" if parks(data) else ""))
    return record(data)["parks"].pop(key)


def park_met(data: dict, row: dict) -> str | None:
    """Why a park's condition is met, or None while it stands. An entry that left the queue (removed) lands nothing:
    its park stays, and says so, until a person's word lifts it."""
    name = (row.get("until") or {}).get("landed")
    if not name:
        return None
    return f"{name} is done" if landed(data, name) else None


def park_text(data: dict, key: str) -> str:
    row = parks(data)[key]
    name = row["until"].get("landed")
    named = next((e for e in [*(data.get("entries") or []), *(data.get("deadLetter") or [])] if e["name"] == name), None) if name else None
    what = ("a person's or the watcher's word" if not name else f"{name} is done" + (
        "" if named is not None and named.get("state") != "removed" else f" ({name} is no longer in the queue, so only a word lifts it)"))
    return (f"it is parked until {what} (by {row.get('by')}, {row.get('at')}" + (f": {row['reason']}" if row.get("reason") else "")
            + f"); `brief_queue.py families unpark {key}` lifts it")


def park_hold(data: dict) -> dict | None:
    """What keeps the active family from starting anything, when it is parked: its park, as a hold of the queue
    reads ({"since", "by", "reason", "family"}). A parked family is given no turn; one that is parked in the middle
    of its turn starts nothing more, what it has at work is landed, and its turn then ends (turn_over). Until
    2026-12-06 the park was only asked once the family had nothing left to start, so it stopped nothing."""
    key = active(data)
    row = parks(data).get(key) if key else None
    if not row:
        return None
    return {"since": row.get("at"), "by": row.get("by"), "family": key, "reason": f"the family {key} is parked: {park_text(data, key)}"}


def lift_parks(data: dict, at: str) -> list[dict]:
    """Lift every park whose condition is met. Returns a row for each, for the queue's log."""
    lifted = []
    for key, row in list(parks(data).items()):
        if why := park_met(data, row):
            record(data)["parks"].pop(key)
            lifted.append({"unparked": key, "why": why, "parkedAt": row.get("at"), "at": at})
    return lifted


def holds_after(data: dict, key: str | None, api) -> str | None:
    """The brief of KEY that has begun and holds the queue once it is done (`holdAfter=yes`), or None. The person who
    set it asked that nothing new start past that brief: until it is done, and the hold it sets is lifted, no other
    family is given a turn (on 2026-12-06 a round of such a brief was judged stuck, and the turn and a setup run went
    to the brief behind it)."""
    if not key:
        return None
    return next((name for family, name in keepers(data, api) if family == key), None)


def keepers(data: dict, api) -> list[tuple[str, str]]:
    """Every brief that has begun, is not done and holds the queue once it is (`holdAfter=yes`), as (family, name), in
    the queue's order and then the dead-letter list's. One that was set aside is still one: its hold is on what
    starts after it, and setting it aside ends nothing of that (on a stand-in queue a `hold NAME` of such a brief
    moved the turn to the brief behind it)."""
    found = []
    for entry in [*(data.get("entries") or []), *(data.get("deadLetter") or [])]:
        if entry.get("state") in ("done", "removed") or entry.get("project") or not has_begun(entry):
            continue
        if entry.get("wholeBrief") and "domain" not in entry.get("runs", {}) and key_of(entry) != active(data):
            continue
        if api.effective(data, entry).get("holdAfter") == "yes":
            found.append((key_of(entry), entry["name"]))
    return found


# -- how an entry stands, and its family

def _setup_batch_stand(root, run_name: str) -> str | None:
    """When a stopped setup run has an active setup-waits marker for its current leg with unsettled jobs, report
    `jobs` (or `watcher` when every job left waits on someone: `queue_keeping.setup_wait`) instead of `landing`."""
    if not root or not run_name:
        return None
    try:
        from pathlib import Path
        import queue_keeping
        import run_record

        root_path = Path(root)
        run = run_record.Run(root_path, run_name)
        data = run.read()
        if not data or not (data.get("setup") or (data.get("queue") or {}).get("phase") == "setup"):
            return None
        folder = Path(data.get("folder") or root_path)
        marker_path = folder / "verification/.state/setup-waits" / f"single-{run_name}.json"
        if not marker_path.is_file():
            return None
        marker = json.loads(marker_path.read_bytes())
        if not isinstance(marker, dict) or marker.get("leg") != len(data.get("legs") or []):
            return None
        status = queue_keeping.queue(root_path)
        _, mover = queue_keeping.setup_wait(run, status)
        return mover
    except (OSError, ValueError, TypeError, ImportError):
        return None
    return None


def deferred_domain(data, entry, run):
    """Only the exact interrupted leg that yielded its turn is suspended."""
    name = (entry.get("runs") or {}).get("domain")
    receipt = (data.get("families") or {}).get("deferredDomains", {}).get(name)
    return bool(receipt and receipt == run.get("endedLegReceipt") and run.get("stopAsked")
                and run.get("memberGeneration") == (entry.get("generation") or 0)
                and entry.get("state") == "domain" and "review-start" not in entry.get("done", ())
                and not entry["runs"].get("review"))


def stand(root, data: dict, entry: dict, api, *, deferred=None) -> str:
    """Where one entry stands, for its family's sake: `running` (a session of it is at work), `landing` (a run of it
    has stopped and its landing or its continuation is due), `startable`, `queue-step` (a step of the queue's own is
    due), `jobs` (it waits on its own jobs), `awaiting` (a brief whose round is out), or what it waits for outside
    the queue: `person`, `budget`, `prerequisite`; or `generator` (the run that submitted it has not landed); or
    `unreleased` (a case of a round whose release has not finished: rounds.unreleased)."""
    if entry.get("wholeBrief"):
        from batch_queue import standing
        return standing(api, root, data, entry)
    waits = entry.get("awaiting")
    if waits:
        if not waits.get("settled"):
            return "awaiting"
        # Its round has settled: its return is due. A return the budget kept back is asked of the budget as it is
        # now (a limit raised since makes it startable again), and one that failed names what a person fixes.
        if (waits.get("blocked") or {}).get("kind") == "budget":
            return "budget" if api.round_handoff.over_budget(api, data) else "startable"
        if str(entry.get("problem") or "").startswith("domain-start:"):
            return "person"   # the return itself failed; a problem of an earlier step that has since gone through is not it
        return (waits.get("blocked") or {}).get("kind") or "startable"
    settings = api.effective(data, entry)
    due = next((n for n in api.steps_of(settings) if n not in entry.get("done", [])), None)
    if due is None:
        return "queue-step"
    if (due in ("domain-land", "review-start", "final-start") and entry.get("state") in ("domain", "review", "final")
            and not entry.get("project") and key_of(entry) == active(data) and key_of(entry) in parks(data)
            and (domain := (entry.get("runs") or {}).get("domain"))):
        # A configured review is the next step even while its author is still working.
        current = entry["runs"].get("final") or entry["runs"].get("review") or domain
        if api.run_state(root, current) == "running":
            return "running"
        if (entry["state"] == "domain" and current == domain
                and "review-start" not in entry.get("done", ()) and not entry.get("reviewNote")
                and not entry.get("finalNote") and (receipt := api.parked_domain_receipt(root, entry, domain))):
            if deferred is not None:
                deferred[domain] = receipt
            return "watcher"
        if due in ("review-start", "final-start"):
            return "landing"
    if due.endswith("-land"):
        run = (entry.get("runs") or {}).get(due.split("-")[0])
        if run and api.run_state(root, run) == "running":
            return "running"
        if entry.get("parked"):
            return "prerequisite"
        if att := entry.get("attention"):
            return attention_actor(att)
        if entry.get("waiting"):
            return "jobs"
        if due == "setup-land" and run and not entry.get("project"):
            if wait_stand := _setup_batch_stand(root, run):
                return wait_stand
        return "landing"
    if due.endswith("-start"):
        if api.generator_wait(root, entry):
            return "generator"
        if entry.get("problem") and not entry.get("project"):
            if not api.landing.start_obstruction_cleared(root, due, settings.get("workspace"), entry["problem"]):
                return "person"
        if entry.get("project") and not has_begun(entry) and api.rounds.unreleased(data, entry):
            return "unreleased"   # its round's release is the queue's to finish: a moment, or a stall (blocked)
        if entry.get("project") and api.proof_line.held_for_scope(data, entry)[0]:
            # It waits for another entry's declared write, or for a position it comes after. Within its family that
            # entry is what moves; held by a parked family's entry, nothing of this one can start, and its family
            # gives its turn up instead of holding the queue (the two would wait for each other for ever).
            return "prerequisite"
        if due == "domain-start" and entry.get("project"):
            if proving.busy(data, entry):
                # It waits in the inbox of its proving session, whose turn another case has (proving.py): the same
                # kind of wait. The case that has the turn is what moves, and stands for itself; when that one waits
                # for a person, is set aside, or is another family's, nothing of this one can start, and its family
                # gives its turn up. Until 2026-12-06 it read as `startable`, and its family kept a turn in which
                # nothing of it could go on.
                return "prerequisite"
        return "startable"
    return "queue-step"


def standing(root, data: dict, key: str, api, among: list[dict] | None = None, *, deferred=None) -> dict:
    """A family's entries by how they stand. `drained`: no session of it is at work and no landing is due, which is
    when the queue may turn to another family. `moves`: something of it can go on without anyone outside the queue."""
    by = {}
    for entry in (of(data, key) if among is None else among):
        by.setdefault(stand(root, data, entry, api, deferred=deferred), []).append(entry["name"])
    return {"family": key, "by": by, "drained": not any(k in by for k in AT_WORK), "moves": any(k in by for k in MOVES + AT_WORK),
            "waitsFor": sorted(k for k in by if k in OUTSIDE)}


def signature(root, data: dict, key: str, api, own: bool = False) -> str:
    """What a parked family's readiness depends on, in one digest: its entries as they stand, the landings the line
    has had, the queue's hold and the limits. A family that gave its turn up is asked again when this has changed.
    OWN: its entries alone, for a turn that is kept for an operator's word (a limit that is changed, or a landing
    elsewhere, is not that word, and does not end the wait for it)."""
    rows = [[e["name"], e.get("state"), list(e.get("done") or []), e.get("problem"), bool(e.get("waiting")),
             attention_actor(e["attention"]) if e.get("attention") else False,
             e.get("parked"), bool((e.get("awaiting") or {}).get("settled")), stand(root, data, e, api)] for e in of(data, key)]
    limits = {k: (data.get("assembly") or {}).get(k) for k in ("maxSpendCents", "maxStarts", "mode")}
    held = sorted(e["name"] for e in data.get("deadLetter") or [] if key_of(e) == key)
    value = [rows, held] if own else [rows, (data.get("landings") or {}).get("n"), bool(data.get("hold")), limits, held]
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def resume_due(data: dict, key: str) -> list[str]:
    """The briefs of a family whose round has settled and that have not been given the results yet."""
    return [e["name"] for e in of(data, key) if (e.get("awaiting") or {}).get("settled") and not (e["awaiting"].get("blocked"))]


def cohort(data: dict, key: str) -> list[str]:
    """What a turn of KEY may work on. For `bau`: every entry of it that has begun, and of those that have not, the
    ones that are there now, or the first `bauQuantum` of them. For any other family: all of it, whenever it is
    queued, since a round's cases are released in the middle of its turn."""
    entries = of(data, key)
    if key != BAU:
        return [e["name"] for e in entries]
    quantum = policy(data)["bauQuantum"]
    begun = [e["name"] for e in entries if has_begun(e)]
    fresh = [e["name"] for e in entries if not has_begun(e)]
    return begun + (fresh[:quantum] if quantum else fresh)


def has_begun(entry: dict) -> bool:
    """Whether work on ENTRY has begun: a run or a step of its own, or it is the brief a case's generation wrote
    (the case began with the generation). A product brief written from a list or a handoff is new work that has not
    begun: it may still be given a family, and may start as a further agent beside a brief at work."""
    return bool(entry.get("runs") or entry.get("done") or (entry.get("generatedBy") and entry.get("project")))


def in_cohort(entry: dict, names) -> bool:
    """Whether ENTRY is of a turn's cohort: it was named when the turn began, or it is the brief that an entry named
    then has generated since (one case, in two entries)."""
    return entry["name"] in names or entry.get("generatedBy") in names


def scope(data: dict) -> list[dict]:
    """The entries the queue may have at work now, in its order: the active family's, within its turn's cohort for
    `bau`, without a brief that waits for its round (it holds no session and no slot). With no selection on record
    (a queue from before families, a test's) it is every unfinished entry, as it always was."""
    rec = data.get("families") or {}
    key = rec.get("active")
    if not key:
        if rec.get("kept"):
            return []   # a brief that holds the queue after it is set aside, and nothing of its family is left: nothing starts
        return [e for e in live(data) if key_of(e) not in parks(data) and not excluded(data, key_of(e))]
    turn = rec.get("turn") or {}
    bound = set(turn.get("cohort") or []) if key == BAU and turn.get("family") == key else None
    return [e for e in of(data, key) if (bound is None or in_cohort(e, bound)) and not waiting_parent(e)]


def waiting_parent(entry: dict) -> bool:
    """A brief whose round is out and has not settled: the logical brief is open, and nothing of it is runnable."""
    waits = entry.get("awaiting")
    return bool(waits) and not waits.get("settled")


def in_scope(data: dict):
    """The same as a test of one entry, for the dispatcher (proof_line.prefix)."""
    names = {e["name"] for e in scope(data)}
    return lambda entry: entry["name"] in names


def turn_over(root, data: dict, api, *, deferred=None) -> str | None:
    """Why the active family's turn is over, or None while it goes on. Only ever with the family drained."""
    rec = record(data)
    key, turn = rec.get("active"), rec.get("turn") or {}
    if not key:
        return "no family is active"
    mine = of(data, key)
    if not mine:
        return f"{key} has no unfinished entry left"
    state = standing(root, data, key, api, deferred=deferred)
    if not state["drained"]:
        return None
    if key in parks(data):   # before anything else: business as usual is parked like any family
        return f"{key} was parked ({park_text(data, key).split(';')[0]})"
    if key == BAU:
        if not any(in_cohort(e, set(turn.get("cohort") or [])) for e in mine):
            return f"the {len(turn.get('cohort') or [])} entr{'y' if len(turn.get('cohort') or []) == 1 else 'ies'} this turn of {BAU} began with are finished"
        return None
    asked = rec.get("requested")
    if resume_due(data, key) and asked and asked != key and asked in order(data) and not excluded(data, asked) and asked not in parks(data):
        # The seal of a round is where an operator's word for another family is honoured. With no such word the
        # turn stays: the brief whose round has drained is the one that can use its results.
        return (f"the round of {', '.join(resume_due(data, key))} is sealed, and {asked} was asked for: the brief is given its "
                f"round's results at its family's next turn")
    return None


def blocked(root, data: dict, api, last: dict | None = None) -> str | None:
    """Why the active family cannot go on now, or None. LAST is what the dispatcher just did for it (`started`,
    `steps`, `next`): a family for which it started and landed nothing, and of which nothing is at work or can go on
    by itself, waits for something outside the queue."""
    rec = record(data)
    key = rec.get("active")
    if not key or data.get("hold"):
        return None   # a held queue starts nothing for any family: no family is better off for a switch
    mine = scope(data) + [e for e in of(data, key) if waiting_parent(e)]
    state = standing(root, data, key, api, mine)
    if not state["drained"] or (last and (last.get("started") or last.get("steps"))):
        return None
    asked = (rec.get("turn") or {}).get("asked")
    if asked and not rec.get("requested") and asked == signature(root, data, key, api, own=True):
        # An operator asked for this turn (`families next`), for a family that could not go on by itself: it keeps the
        # turn while it stands as it did when the turn began, or until another family is asked for. Given up at once,
        # the word it was asked for (a run's `--finish`, a release) would be refused as stale again. Once something
        # of it has changed, its turn is an ordinary one.
        return None
    moves = set(state["by"]) & set(MOVES)
    spent = str((last or {}).get("next") or "")
    if "budget" in spent and "exhausted" in spent and moves <= {"startable"}:
        return f"budget: {spent}"
    if policy(data)["familyYield"] == "jobs":
        moves.discard("jobs")
    if moves:
        return None
    if "jobs" in state["by"]:
        return f"jobs: {len(state['by']['jobs'])} of its entries wait on their own jobs, and nothing else of it can start (familyYield=jobs)"
    if not state["waitsFor"]:
        # Only a round that is out, with nothing of it in the queue or with cases its release has not finished
        # (`unreleased`: an outage while they were submitted, a record that cannot be written). Between a handoff and its release, and between
        # the last report and the seal, that is a moment. A round that stays so cannot be released or settled (its
        # declaration is gone from the line, a record cannot be written): its family gives the turn up and says so,
        # where it used to hold the queue with no reason given. It is back when its cases are in the queue.
        out_ = [e for e in mine if waiting_parent(e)]
        if set(state["by"]) <= {"awaiting", "unreleased"} and out_ and api.round_handoff.looked_at(api, data, out_[0]):
            waits = out_[0]["awaiting"]
            at = api.proof_line.stamp_epoch(waits.get("lastProgress") or waits.get("since"))
            if at is not None and time.time() - at >= STALL_SECONDS:
                return (f"awaiting: the stuck-round rule: round {waits['round']} of {out_[0]['name']} is out, nothing of it can start, and it has neither "
                        f"been released nor settled since {waits.get('lastProgress') or waits.get('since')} "
                        f"({waits.get('held') or 'see `brief_queue.py rounds` and the `roundProblems` of `next`'})")
        return None
    return ", ".join(f"{kind}: {', '.join(state['by'][kind][:4])}{', ...' if len(state['by'][kind]) > 4 else ''}" for kind in state["waitsFor"])


def ready(root, data: dict, key: str, api) -> bool:
    """Whether a waiting family has something to do now: something of it can go on, and it has not given its turn up
    since it last changed."""
    rec = record(data)
    gave_up = (rec.get("blocked") or {}).get(key)
    if gave_up and gave_up.get("signature") == signature(root, data, key, api):
        return False
    state = standing(root, data, key, api)
    return state["moves"]


def select(root, data: dict, api, *, now: str, by: str = "the queue", last: dict | None = None) -> dict | None:
    """Keep the selection, or make the next one. Returns the change ({"from", "to", "epoch", "why"}) when a turn
    began, else None. Nothing changes while the active family is in the middle of its turn and can go on."""
    rec = record(data)
    rec.pop("passed", None)   # the counts of the rule before 2026-12-06, when every family behind the chosen one was counted
    families_ = order(data)
    key = rec.get("active")
    if not families_:
        if key:   # the queue has come to its end: nothing was chosen, and the log gets no line for it
            return {**_begin(data, None, now, by, f"{key} has no unfinished entry left, and no other family has one"), "plain": True}
        return None
    deferred = {}
    why = turn_over(root, data, api, deferred=deferred)
    gave_up = None
    if why is None:
        gave_up = blocked(root, data, api, last)
        if gave_up is None:
            rec.pop("kept", None)
            return None
        why = f"{key} cannot go on ({gave_up})"
    holding = keepers(data, api)
    if key and (keeper := next((name for family, name in holding if family == key), None)):
        # Nothing new starts past a brief that holds the queue after it, in any family: the turn stays where it is.
        rec["kept"] = {"family": key, "by": keeper, "instead": why, "at": (rec.get("kept") or {}).get("at") or now}
        return None
    rec.pop("kept", None)
    if why and deferred and key in parks(data):
        rec.setdefault("deferredDomains", {}).update(deferred)
    forced = None
    if holding:
        # Such a brief stands in another family (holdAfter was set while that family waited, or its turn was given up
        # before): the turn that ends here goes to it and to no one else. Where nothing of its family is left in the
        # queue (the brief itself is set aside), or its family is parked or kept out, nothing starts at all.
        family, keeper = holding[0]
        if family in families_ and family not in parks(data) and not excluded(data, family):
            forced = (family, f"{keeper} holds the queue once it is done (holdAfter=yes): no other family is given a turn while it is unfinished")
        else:
            rec["kept"] = {"family": family, "by": keeper, "instead": why, "at": now}
            if key is None:
                return None
            return {**_begin(data, None, now, by, f"{why}; {keeper} holds the queue once it is done (holdAfter=yes) and nothing of its family "
                                                   f"can go on (it is set aside, parked or kept out): nothing starts until it is released, or "
                                                   f"its holdAfter is taken back"), "plain": False}
    asked = rec.get("requested")
    parked_before = set(rec.get("blocked") or {})
    if why is not None and gave_up is None and key:
        rec["blocked"] = {}   # a turn has ended: every family that had given its turn up is asked again
    if gave_up:
        rec.setdefault("blocked", {})[key] = {"signature": signature(root, data, key, api), "why": gave_up, "at": now}
    shut = {f for f in families_ if excluded(data, f) or f in parks(data)}
    waiting = [f for f in families_ if f != key and f not in shut and ready(root, data, f, api)]
    limit = policy(data)["familyPassLimit"]
    passed = rec.setdefault("passedOver", {})
    chosen, how = None, None
    if forced:
        chosen, how = forced
    elif asked and asked in families_ and asked not in shut and not (asked == key and gave_up):
        # An operator's word is honoured whether or not the family can go on by itself: what it waits for may be the
        # very word that is refused while it is parked (blocked(), on a turn that was asked for).
        chosen, how = asked, "it was asked for (`families next`)"
    elif waiting:
        starved = [f for f in waiting if passed.get(f, 0) >= limit]
        if starved:
            chosen = max(starved, key=lambda f: (passed.get(f, 0), -families_.index(f)))
            how = f"it was ready and passed over {passed.get(chosen, 0)} times (familyPassLimit {limit})"
        else:
            chosen, how = waiting[0], "it is ready and stands first in the queue's order"
    elif key in families_ and not gave_up and key not in shut:
        chosen, how = key, "no other family is ready"
    elif key in families_ and key not in shut:
        return None   # it gave its turn up and nobody takes it: it stays where it is, and says why (`families`)
    elif all(f in shut for f in families_):
        if key is None:
            return None
        return {**_begin(data, None, now, by, f"{why}; every family with an unfinished entry is parked or kept out"), "plain": False}
    else:
        chosen, how = next(f for f in families_ if f not in shut), "it stands first in the queue's order, and no family is ready"
    if chosen == asked:
        rec.pop("requested", None)
    if chosen != key:
        # Passed over: the turn went to a family that stands behind it. One that only waits for the family before it
        # is in the order the operator gave the queue, however often the turn changes ahead of it.
        for f in waiting:
            if f != chosen and families_.index(chosen) > families_.index(f):
                passed[f] = passed.get(f, 0) + 1
    passed.pop(chosen, None)
    (rec.get("blocked") or {}).pop(chosen, None)
    for gone in [f for f in passed if f not in families_]:
        passed.pop(gone)
    # A turn that only follows the queue's order (the family before has nothing left, or there was none, and this one
    # stands first) is what the queue always did, and so is a family that goes on because nobody else is ready: both
    # are on the entries' own `start` lines, with the turn's number, and get no line of their own.
    plain = chosen == key or ((key is None or key not in families_) and chosen == families_[0])
    if shut and chosen != key:
        why += "; kept out: " + ", ".join(f"{f} ({'parked' if f in parks(data) else span_text(excluded(data, f)).split(':')[0]})" for f in sorted(shut))
        plain = False
    if gave_up and chosen != key:
        plain = False   # a turn that moved because a family could not go on is said, with what it moved to
    held = chosen == asked and chosen != key and (chosen in parked_before or chosen not in waiting)
    change = {**_begin(data, chosen, now, by, f"{why}; {chosen}: {how}"), **({"plain": True} if plain and not held else {})}
    if held:
        rec["turn"]["asked"] = signature(root, data, chosen, api, own=True)
    return change


def _begin(data: dict, key: str | None, now: str, by: str, why: str) -> dict:
    rec = record(data)
    before = rec.get("active")
    rec["epoch"] = int(rec.get("epoch") or 0) + 1
    rec["active"], rec["since"] = key, now
    rec["turn"] = ({"family": key, "epoch": rec["epoch"], "since": now, "cohort": cohort(data, key),
                    "landingsAt": (data.get("landings") or {}).get("n") or 0, "why": why, "by": by} if key else None)
    rec["history"] = ([*(rec.get("history") or []), {"epoch": rec["epoch"], "family": key, "from": before, "at": now, "why": why}])[-HISTORY:]
    return {"from": before, "to": key, "epoch": rec["epoch"], "why": why}


def ask_next(data: dict, key: str, api=None) -> None:
    """An operator's word: KEY gets the next turn that is given, whatever its place. It interrupts nothing."""
    if key not in order(data):
        raise Problem(f"no family {key} with an unfinished entry: {', '.join(order(data)) or 'the queue has none'}")
    if span := excluded(data, key):
        raise Problem(f"{key} is kept from a turn by {span_text(span)}")
    if key in parks(data):
        raise Problem(f"{key} cannot be asked for: {park_text(data, key)}")
    if api is not None and (keeper := next((name for family, name in keepers(data, api) if family != key), None)):
        raise Problem(f"{key} cannot be asked for: {keeper} holds the queue once it is done (holdAfter=yes), and nothing of another "
                      f"family starts before then. `brief_queue.py set {keeper} holdAfter=no` takes that back")
    record(data)["requested"] = key


def parked(data: dict) -> list[str]:
    """Every family the queue knows that is not the active one: those with an unfinished entry, and those of the
    dead-letter list (a case set aside may still have a job queued)."""
    known = order(data) + [key_of(e) for e in data.get("deadLetter") or []]
    return sorted(set(known) - {active(data)})


def refusal(data: dict, entry: dict, what: str) -> str | None:
    """Why something that resumes or lands ENTRY's work is refused now, or None: its family is parked."""
    key, now_ = key_of(entry), active(data)
    if not now_ or key == now_:
        return None
    return (f"{what} is refused: {entry['name']} belongs to the family {key}, which is parked (the active family is {now_}, "
            f"turn {record(data)['epoch']}). Its results are kept, and it is continued and landed when {key} is active again "
            f"(`brief_queue.py families`; `brief_queue.py families next {key}` asks for the next turn)")


def view(root, data: dict, api) -> dict:
    """The selection for a reader: the active family and since when, why its turn began, and each family with its
    place, how its entries stand, what it waits for, and why it is parked."""
    rec = data.get("families") or {}
    rows = []
    for place, key in enumerate(order(data), 1):
        state = standing(root, data, key, api)
        entries = of(data, key)
        row = {"family": key, "place": place, "active": key == rec.get("active"), "entries": len(entries),
               "stands": {k: len(v) for k, v in state["by"].items()}, "drained": state["drained"],
               "assigned": sorted({assignment(e)["method"] for e in entries})}
        if key in parks(data):
            row["parkedUntil"] = parks(data)[key]
        if key != rec.get("active"):
            gave_up = (rec.get("blocked") or {}).get(key)
            row["parked"] = (park_text(data, key) if key in parks(data) else
                             f"it is kept out by {span_text(span)}" if (span := excluded(data, key)) else
                             f"it gave its turn up: {gave_up['why']}" if gave_up else
                             "it waits for a turn: the active family's turn has not ended")
            if (rec.get("passedOver") or {}).get(key):
                row["passedOver"] = rec["passedOver"][key]
        elif key in parks(data):
            row["parked"] = f"{park_text(data, key)}: it starts nothing more, and its turn ends when what it has at work is landed"
        elif (kept := rec.get("kept")) and kept.get("family") == key:
            row["keeps"] = (f"it keeps the turn: {kept['by']} holds the queue once it is done (holdAfter=yes), so nothing of another "
                            f"family starts before then. Without it the turn would have moved: {kept['instead']}")
        if state["waitsFor"]:
            row["waitsFor"] = {kind: state["by"][kind] for kind in state["waitsFor"]}
        if key == rec.get("active") and (rec.get("turn") or {}).get("asked") == signature(root, data, key, api, own=True):
            row["holds"] = ("its turn was asked for (`families next`): it keeps it while it stands as it does, or until another "
                            "family is asked for")
        own = ((rec.get("settings") or {}).get(key))
        if own:
            row["settings"] = own
        rows.append(row)
    return {"active": rec.get("active"), "epoch": rec.get("epoch", 0), "since": rec.get("since"), "turn": rec.get("turn"),
            **({"requested": rec["requested"]} if rec.get("requested") else {}),
            **({"hold": data["hold"]} if data.get("hold") else {}),
            **({"kept": rec["kept"]} if rec.get("kept") else {}),
            **({"parks": {k: {**v, "text": park_text(data, k)} for k, v in parks(data).items()}} if parks(data) else {}),
            "spans": spans(data),
            "policy": {**policy(data), "note": "one family is active at a time; at most one product brief runs; the stages' "
                                               "and the machine's limits hold within the active family"},
            "families": rows, "history": (rec.get("history") or [])[-8:]}
