"""What itl's decisions lead to outside its journal: session logs in the private archive, and numbers for findings on the main line.

Both sides always know what has to happen, and look whether it has. Only one of them does it: itl for the kinds of work that the
writer's control file in Git gives to it, and the older side for the rest. Whoever takes over sees for itself what is still missing.
So nothing gets lost or is done twice, also if itl's journal is lost and filled again.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import tempfile
import time

from factory.base.problem import Problem
from factory.landing.commit_writer import LINE, WriterError

SPEND = 60    # seconds after which a pass starts nothing more of one kind. The next one goes on
TRIES = 3    # so often something can go wrong before a person has to know, since another landing can always come in between
LEASE = 3600    # more than a pass can take
MOST = 1000    # pieces to look at together


def _with_logs(authority, events: list) -> list:
    """The events whose logs are all in the archive, or were withdrawn by a person. Those must not be sent again."""
    from factory.landing.writer_effects import held
    names = {event["id"]: {(log["session"], log["log"]) for log in event["data"]["logs"]} for event in events}
    there = held(set().union(*names.values()), "withdrawn").keys()
    return [event for event in events if names[event["id"]] <= there]


def _transfer_logs(authority, work, event) -> None:
    from factory.landing.writer_effects import held, log_id, transfer
    from factory.rules.landings import logs
    said = work.show(event["inputs"][0])["event"]["data"]
    # The journal is not enough to act on. The writer's receipt has to say the same.
    landing = authority.receipt(said["submission"])
    if (not landing or (landing["descriptor"], landing["attempt"], landing["after"]) != (said["landing"], said["attempt"], event["data"]["line"])
            or logs(landing) != event["data"]["logs"]):
        raise WriterError("the accepted landing says something else about its logs")
    # One that was withdrawn would stop the others.
    there = held(map(log_id, cuts := landing["evidence"]["bindings"]), "withdrawn")
    transfer({**landing, "evidence": {"bindings": [cut for cut in cuts if log_id(cut) not in there]}})


def _with_numbers(authority, events: list) -> list:
    """All of them, once no finding on the main line and no mention of one waits for its number. A mention can come long after the number."""
    import writer_projections
    if not events:
        return []
    with tempfile.TemporaryDirectory() as folder:
        return [] if writer_projections.finding_outputs(authority, authority.ref(LINE), Path(folder)) else events


def _write_numbers(authority, work, event) -> None:
    from factory.older import sync
    import writer_projections
    writer_projections.render(sync.services(), authority, {
        "handler": "finding-numbers", "revision": event["data"]["line"], "repository": authority.baseline()["repository"]})


WORKS = {"uploads": (_with_logs, _transfer_logs), "numbers": (_with_numbers, _write_numbers)}    # which have happened, and how to do one
ASKS = {"LogsNeeded": "uploads", "FindingsNumbered": "numbers"}    # the decisions that lead to such work


def work_off(authority, work, before: dict) -> dict:
    """Look at whatever nobody has seen happen yet, and do what is itl's to do. For each kind of work: whether itl does it, how much is still
    open, and what keeps going wrong. BEFORE is the answer of the last pass."""
    from itl_work import claim, cover, retry, settle
    from factory.services.dark_box import told
    found = {}
    for name, (seen, act) in WORKS.items():
        tries = lambda row: next(one["try"] for one in row["consumers"] if one["consumer"] == name)  # noqa: B023, E731
        if stopped := [retry(name, row["event"]["id"], leased=True) for row in work.events(consumer=name, state="leased", data=False)]:
            work.apply(*stopped)    # only one pass runs at a time
        began, failed = time.monotonic(), None
        while not failed and time.monotonic() - began < SPEND and (rows := list(work.events(consumer=name, open=True, limit=MOST))):
            if there := {event["id"] for event in seen(authority, [row["event"] for row in rows])}:
                work.apply(*(cover(name, id_) for id_ in there))
            if not (left := [row for row in rows if row["event"]["id"] not in there]):
                continue
            with authority.effect_lock():    # who acts can't change until this piece is done
                if not mine(authority, name):
                    break
                # The least tried first, so what keeps failing can't hold up the rest. A claim is empty if its piece isn't due.
                claims = (work.one(claim(name, LEASE, event=row["event"]["id"])) for row in sorted(left, key=tries))
                if not (held := next((one for one in claims if one["work"]), None)):
                    break
                event = held["work"][0]["event"]
                try:
                    act(authority, work, event)
                    if not seen(authority, [event]):
                        raise Problem("it was done, but can't be seen")
                except Exception as error:
                    failed = told(error)
                work.apply(settle(name, event["id"], held["claim"], "retry" if failed else "done"))
        open_ = [tries(row) for row in work.events(consumer=name, open=True, data=False)]
        again = sum(open_) >= TRIES
        found[name] = {"itl": mine(authority, name), "open": len(open_), "failed": (failed or before.get(name, {}).get("failed")) if again else None}
    return found


def mine(authority, name: str) -> bool:
    """Whether itl carries out this work now. Nobody does while the writer is paused."""
    mode = authority.mode()
    return name in mode.get("itl", ()) and mode["mode"] == "active"


def hand_over(authority, works, to: str) -> dict:
    """Let `itl` carry out these kinds of work from now on, or the `older` side. That side can always have them back. itl gets them only
    if its dark run is ready for that."""
    from factory.services import dark_run
    if unknown := sorted(set(works) - WORKS.keys()):
        raise WriterError(f"there is no such work: {', '.join(unknown)}. It can be {' or '.join(WORKS)}")
    with authority.effect_lock(exclusive=True):    # so nobody is in the middle of it
        if to == "itl" and (why := dark_run.not_ready(dark_run.known(), works, authority.root, datetime.now(timezone.utc))):
            raise WriterError("itl can't take this over now: " + why)
        has = set(authority.mode().get("itl", ()))
        return authority.hand_over(has | set(works) if to == "itl" else has - set(works))
