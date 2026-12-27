"""An opt-in participant, identified by the caller's session, never a tmux window number."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import fcntl
from pathlib import Path
import re
import subprocess

from engine.python import itl_work as itl
from . import person
from .problem import Problem
from .refs import key, WriterError

ROLES = ("worker", "reviewer", "advisor", "actions", "log", "watcher")
EDITORS = ("worker", "reviewer")


def word(value, what="name"):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}", value):
        raise Problem(f"use a short {what} with letters, digits, dots, dashes or underscores")
    return value


def common_dir(root):
    git = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                         cwd=root, capture_output=True, text=True)
    if git.returncode or not git.stdout.strip():
        raise Problem("cannot locate the repository shared by these workspaces")
    return Path(git.stdout.strip()).resolve()


def session(actor):
    if actor["kind"] != "agent":
        raise Problem("this operation needs an identified interactive agent session")
    return "pairs/session/" + key([actor["client"], actor["id"]])


def active(seat):
    return "pairs/active/" + word(seat, "agent name")


def selected(work, name):
    value, generation = work.value(name)
    return value, itl.check(name=name, generation=generation)


def event(work, identity, kind):
    row = work.show(identity)
    if not row or row["event"]["kind"] != kind:
        raise Problem(f"unknown {kind} record")
    return row["event"]


def values(work, *names):
    return work.ask(*({"value": name} for name in names))["answers"]


def reservation(field, value):
    return f"pairs/reserved/{field}/{value}"


class ReservationJournal(itl.Work):
    """Only an explicitly provisioned rehearsal journal has cross-round reservations."""

    retention = None

    def send(self, request):
        # The disposable cleanup adapter serializes acquisition with removal.
        # Cover both admission and opening a branch at their common write.
        if self.retention is None:
            return super().send(request)
        with self.retention.writing(request["changes"]):
            return super().send(request)

    @contextmanager
    def writer(self):
        # Work.writer() yields a plain Work. Keep the reservation checks for batches
        # too, even though the fixture pays for a process per request.
        yield self

    def ordinary_checks(self, **resources):
        names = [reservation(field, value) for field, value in resources.items()]
        rows = values(self, *names)
        if any(row["value"] is not None for row in rows):
            raise Problem("reserved for a campaign")
        return [itl.check(name=r["name"], generation=r["generation"]) for r in rows]

    def home(self, root, seat, assignment=None):
        """The line of a round, like pair_moves.Line. Never answer with the canonical one for want of a better."""
        raise Problem("this journal can't tell the lines of its campaigns")

    def campaign_round(self, root, actor, campaign, data):
        """The line and the terms of a new round that the campaign opens for its own participant."""
        raise Problem("this journal opens no campaign rounds")

    def campaign_workspaces(self):
        """The workspaces that campaigns keep between rounds, by name and by folder key, each with its owner."""
        raise Problem("this journal can't tell the workspaces of its campaigns")


@dataclass
class Member:
    id: str
    data: dict
    guard: dict

    @property
    def name(self):
        return self.data["seat"]

    @property
    def role(self):
        return self.data["role"]


def member(work, name):
    identity, guard = selected(work, active(name))
    if not identity:
        raise Problem(f"{name} has no active assignment")
    data = event(work, identity, "PairAssigned")["data"]
    if data["seat"] != name:
        raise Problem("assignment and agent disagree")
    return Member(identity, data, guard)


def open_workspaces(work):
    """Whose workspaces the open rounds keep. A round is open while one of its agents has it, and then it keeps those of all its
    agents. Each is there by the name that jj gave it and by its enrolled folder's key, since jj can forget the name.
    A campaign in a rehearsal journal keeps its own between rounds too."""
    reserved = work.campaign_workspaces() if isinstance(work, ReservationJournal) else {}
    for _ in range(3):
        try:
            rows = list(work.events(kind="PairAssigned"))
        except itl.Refused as nobody:
            if nobody.reason == "undeclared":   # no pair has ever used this journal
                return reserved
            raise
        assigned = {row["event"]["id"]: row["event"]["data"] for row in rows}
        seats = sorted({data["seat"] for data in assigned.values()})
        # One moment for all of this: who is active, and whether anybody has joined since the list.
        *current, later = work.ask(*({"value": active(seat)} for seat in seats), {"list": {
            "keys": {"kind": "PairAssigned"}, "after": rows[-1]["seq"] if rows else 0, "limit": 1}})["answers"]
        if later["events"]:
            continue
        if len(current) != len(seats) or not all(row["generation"] for row in current):   # joining sets it with the assignment
            raise Problem("the assignments of the pairs are incomplete")
        rounds = {(assigned[row["value"]]["team"], assigned[row["value"]]["round"]) for row in current if row["value"] is not None}
        return reserved | {where: f"{data['seat']} in the open pairs round {data['team']}/{data['round']}" for data in assigned.values()
                if (data["team"], data["round"]) in rounds and (data["role"] in EDITORS or "workspace" in data)
                for where in (word(data["workspace"], "workspace"), word(data["folder"], "folder key"))}
    raise Problem("the pairs changed while they were read")


def location(root):
    import run_common
    known = run_common.workspaces(root)
    names = [name for name, path in known.items() if path and path.resolve() == root.resolve()]
    if len(names) != 1:
        raise Problem("cannot identify this jj workspace and its folder")
    return word(names[0], "workspace")


def validate(root, work, seat, actor, *, moving=False):
    me = member(work, seat)
    if me.data.get("workspace"):
        if location(root) != me.data["workspace"] or key(str(root.resolve())) != me.data["folder"]:
            raise Problem(f"{seat} works only in its assigned workspace {me.data['workspace']}")
        owner = work.value("pairs/workspace/" + me.data["workspace"])[0]
        if owner != seat:
            raise Problem("workspace ownership has changed")
    if not moving and work.value("pairs/moving/" + seat)[0]:
        raise Problem("unfinished workspace move, reconcile with pairs sync")
    owner, guard = selected(work, "pairs/owner/" + seat)
    if owner != session(actor):
        raise Problem("this session no longer owns the assignment")
    return me, [me.guard, guard]


@contextmanager
def lock(common, workspace):
    folder = common / "itl/pairs"
    folder.mkdir(mode=0o700, exist_ok=True)
    with (folder / (key(workspace) + ".lock")).open("a") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Problem("another pair operation is using this workspace") from None
        yield


def enroll_guard(common, root, caller, workspace):
    """Mark only the paths and sessions to check. ITL still decides who owns each."""
    folder = common / "itl/pairs"
    for item in (caller, str(root.resolve()) if workspace else None):
        if item:
            (folder / key(item)).touch(mode=0o600, exist_ok=True)


@contextmanager
def commit_guard(authority):
    """Protect paired sync.py commits, including those made through factory."""
    common, root = authority.directory.parent, authority.root
    flags = common / "itl/pairs"
    actor = person.actor()
    caller = session(actor) if actor["kind"] == "agent" else None
    if actor["kind"] == "person" or not any((flags / key(v)).exists() for v in (caller, str(root.resolve())) if v):
        yield
        return

    try:
        ws = location(root)
        work = itl.Work(root)
        with lock(common, ws):
            keys = ["pairs/workspace/" + ws]
            if caller:
                keys.append(caller)
            rows = values(work, *keys)
            owner = rows[0]["value"]
            seat = rows[1]["value"] if caller else None
            if owner and owner != seat:
                raise Problem(f"{ws} belongs to {owner}")
            if seat:
                me, _ = validate(root, work, seat, actor)
                if me.role not in EDITORS:
                    raise Problem("this assignment is read-only")
            yield
    except WriterError:
        raise
    except (itl.WorkError, Problem) as exc:
        raise WriterError(f"pairs: {exc}") from exc
