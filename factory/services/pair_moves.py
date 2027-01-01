"""Move only the participant's working change. Never rewrite a handed-off commit."""
from __future__ import annotations

from dataclasses import dataclass
import json
import uuid

from engine.python import itl_work as itl
from factory.base import pairing as seats
from factory.base import pair_replay
from factory.base.places import watcher_root
from factory.base.problem import Problem
from factory.base.refs import full_sha
from factory.briefs import queue_order, queue_state
from factory.landing import landing
import run_common


@dataclass(frozen=True)
class Snapshot:
    revision: str
    change: str
    parent: str
    dirty: bool


def jj(root, *args, snapshot=False):
    answer = run_common.jj(root, *args, snapshot=snapshot)
    if answer.returncode:
        if "stale" in answer.stderr.lower():
            raise Problem("stale workspace, run python3 llm-dlc/tools/unstale.py there and inspect restored files")
        raise Problem(answer.stderr.strip()[:350] or "could not inspect the workspace")
    return answer.stdout.strip()


def inspect(root, *, snapshot=True):
    # Every move takes a snapshot, even if the parent looks current. Inspection
    # for a read-only explanation can ask for the recorded working copy alone.
    template = ('commit_id ++ " " ++ change_id ++ " " ++ parents.map(|p| p.commit_id()).join(",")'
                ' ++ " " ++ if(empty, "clean", "dirty") ++ " " ++ if(conflict, "conflict", "ok")'
                ' ++ " " ++ if(description, "named", "unnamed")')
    current = jj(root, "log", "-r", "@", "--no-graph", "-T", template, snapshot=snapshot)
    fields = current.split()
    if len(fields) != 6 or "," in fields[2] or fields[4:] != ["ok", "unnamed"]:
        raise Problem("preserve the current merge, conflict or named change before moving")
    revision, change, parent, state = fields[:4]
    return Snapshot(revision, change, parent, state == "dirty")


def verify_scope(root, base, revision):
    if (not landing.is_ancestor(root, base, revision)
            or jj(root, "log", "-r", f"{revision} ~ (working_copies() | conflicts())",
                  "--no-graph", "-T", "commit_id") != revision):
        raise Problem("supply an exact committed, conflict-free revision descending from the base")


def line(root):
    default = watcher_root(root)
    tip = queue_state.writer_tip(default)
    if tip:
        return tip
    parents = run_common.working_parents(default)
    if len(parents) != 1:
        raise Problem("the default workspace has no single integration parent")
    return parents[0]


class Line:
    """Where a round starts and returns to: the canonical line. A rehearsal journal can name a campaign's private one."""
    def __init__(self, root):
        self.root = root

    def tip(self):
        return line(self.root)

    def keeps(self, revision):
        """Whether something other than this workspace holds a revision that isn't on the line, so a clean one may leave it."""
        return False

    def report(self, revision):
        """The owner names a revision as theirs. On the canonical line it needs nobody to keep it."""

    def follow(self, partner, revision):
        """Refuse a partner's revision that this round can't take. On the canonical line the partner's own report is enough."""


def home(room, seat, assignment=None):
    """The assignment decides, never the folder or a name. An ordinary journal has only the canonical line."""
    if isinstance(room.work, seats.ReservationJournal):
        return room.work.home(room.root, seat, assignment)
    return Line(room.root)


def available(root, workspace):
    if workspace == "default" or workspace.startswith(("prepare-", "watcher-merge-", "early-setup-")):
        raise Problem("use the assigned private workspace, outside integration and managed work")
    if run_common.loops_in(root) or workspace in queue_order.by_workspace(queue_state.read(watcher_root(root))):
        raise Problem("a managed run or queue owns this workspace")


def incorporated(root, revision, tip, *, replay=True):
    """Only an exact writer receipt permits leaving a clean, replayed parent."""
    if landing.is_ancestor(root, revision, tip):
        return True
    if replay:
        from factory.services.pair_evidence import LocalAuthority
        return bool(pair_replay.resolve(LocalAuthority(root), revision, tip))
    return False


def ready(root, workspace, base=None):
    available(root, workspace)
    before, base = inspect(root), base or Line(root)
    if before.dirty or not (incorporated(root, before.parent, base.tip(), replay=type(base) is Line)
                            or base.keeps(before.parent)):
        raise Problem("finish edits and integrate the previous assignment before changing domains")
    return before


def draft_allowed(root, before, target):
    if jj(root, "log", "-r", "children(@) | (@ & (immutable() | bookmarks() | remote_bookmarks() | tags()))",
          "--no-graph", "-T", "commit_id"):
        raise Problem("the draft is shared, named or has descendants")
    def paths(a, b):
        # As JSON, one path a line. Read plainly, a name would lose a space or a line break at its edge.
        text = jj(root, "diff", "--from", a, "--to", b, "-T",
                  r'if(status == "renamed", json(source.path()) ++ "\n") ++ json(target.path()) ++ "\n"')
        return {json.loads(line) for line in text.split("\n") if line}
    draft = paths(before.parent, before.revision)
    incoming = paths(before.parent, target)
    if any(a == b or a.startswith(b + "/") or b.startswith(a + "/") for a in draft for b in incoming):
        raise Problem("draft overlaps the incoming line, leave it in place for review")


def reconcile(room, me, guards, move, generation, *, expect=None):
    data = seats.event(room.work, move, "PairMove")["data"]
    now = inspect(room.root)
    if data["member"] != me.id:
        raise Problem("the unfinished move belongs to another assignment")
    # An interrupted owner may have gone on editing, which gives the same change a new commit. The change and its
    # parent say whether jj moved it. A draft that is empty after the move needs a look.
    same = now.change == data["change"]
    if same and now.parent == data["parent"]:
        result = "unchanged"
    elif now.parent == data["target"] and (not data["draft"] or same and now.dirty):
        result = "moved"
    else:
        raise Problem("workspace differs from both recorded states, preserve edits and inspect the move")
    fact = dict(member=me.id, after=now.revision, result=result)
    room.work.apply(*guards, room.record("PairMoveChecked", "checked-" + move, fact, [move]),
                    itl.put("pairs/moving/" + me.name, None, generation), expect=expect)
    return dict(result=result, parent=now.parent, before=data["before"], after=now.revision)


def borrowed_parent(work, me, before):
    """Only a clean reviewer may leave a worker revision it followed with this tool.

    A reviewer commit, even with an empty working copy above it, changes the parent.
    Never infer this exception from a matching topic, a workspace name or an empty diff.
    """
    if me.role != "reviewer" or before.dirty:
        return False
    # An interrupted move that changed nothing says nothing about the parent. The last one that did move decides.
    result = next((row["event"] for row in work.events(kind="PairMoveChecked", member=me.id, newest=True)
                   if row["event"]["data"]["result"] == "moved"), None)
    if not result:
        return False
    move = seats.event(work, result["inputs"][0], "PairMove")
    return (move["data"]["member"] == me.id and move["data"]["target"] == before.parent
            and not move["data"]["draft"] and len(move["inputs"]) == 2
            and any(source != me.id and seats.event(work, source, "PairHandoff")["data"].get("revision") == before.parent
                    for source in move["inputs"]))


def settled(progress):
    """The owner's own report decides. While it names unfinished work, the files stay where they are."""
    if progress.get("state") in ("testing", "waiting", "blocked"):
        raise Problem(f"you last reported {progress['state']}. When that is over and nothing uses these files, "
                      f"run pairs status working {progress['phase']} and repeat the sync")


def sync(room, *, draft=False, partner=None, revision=None, finish=None):
    root = room.root
    workspace = seats.location(root)
    with seats.lock(room.common, workspace):
        me, guards = room.current(moving=True)
        if finish and (me.id != finish.assignment or draft or partner or revision):
            raise Problem("finish requires the original assignment and a clean catch-up")
        if me.role not in seats.EDITORS:
            raise Problem("only the assigned worker or reviewer can move a workspace")
        available(root, workspace)
        moving = "pairs/moving/" + me.name
        old, generation = room.work.value(moving)
        if old:
            expect = finish.guard(me, None, old) if finish else None
            return reconcile(room, me, guards, old, generation, expect=expect)
        before, base = inspect(root), home(room, me.name, me.id)
        tip = base.tip()
        target = tip
        sources = [me.id]
        if partner or revision:
            if draft or not (partner and revision):
                raise Problem("use both --partner and --rev with a clean workspace")
            peer = seats.member(room.work, partner)
            if ({me.role, peer.role} != set(seats.EDITORS)
                    or any(me.data[k] != peer.data[k] for k in ("team", "round"))):
                raise Problem("choose an assigned partner from the same team and round")
            target = full_sha(revision)
            status = next(room.work.events(kind="PairHandoff", member=peer.id, newest=True, limit=1), None)
            if not status or status["event"]["data"].get("revision") != target:
                raise Problem("partner has not reported that exact revision as current")
            base.follow(peer.id, target)
            sources.append(status["event"]["id"])
            guards.extend([peer.guard, itl.check(keys={"kind": "PairHandoff", "member": peer.id}, after=status["seq"])])
            if jj(root, "log", "-r", f"{target} ~ (working_copies() | conflicts())",
                  "--no-graph", "-T", "commit_id") != target:
                raise Problem("a partner must supply a committed, conflict-free revision")
        if before.dirty and not draft:
            raise Problem("uncommitted edits, finish them or explicitly rebase a private draft with --draft")
        if before.parent == target:
            return dict(result="current", parent=target)
        if not incorporated(root, before.parent, tip, replay=not before.dirty and type(base) is Line):
            if finish or (not (partner and landing.is_ancestor(root, before.parent, target)) and not borrowed_parent(room.work, me, before)
                    and (partner or before.dirty or not base.keeps(before.parent))):
                raise Problem("the parent contains unlanded work, preserve it for the watcher")
        settled(room.progress(me.id))
        if before.dirty:
            draft_allowed(root, before, tip)
        move = uuid.uuid4().hex
        facts = dict(member=me.id, before=before.revision, change=before.change, parent=before.parent,
                     target=target, draft=before.dirty)
        expect = finish.guard(me, target, None) if finish else None
        room.work.apply(*guards, room.record("PairMove", move, facts, sources), itl.put(moving, move, generation),
                        expect=expect)
        if not partner and base.tip() != tip:
            raise Problem("line moved before catch-up, run pairs sync to reconcile")
        if finish:
            finish.guard(me, target, move)
        # Test the original snapshot inside jj's own transaction. Advancing an
        # idle checkout uses the same jj new as landing.onto_line. An empty
        # selection must never leave edits behind in an anonymous change.
        original = f"(@ & {before.revision})"
        if before.dirty:
            jj(root, "rebase", "-r", original, "--onto", target, snapshot=True)
        else:
            jj(root, "new", f"{target} & descendants(roots(::{original}))", snapshot=True)
        return reconcile(room, me, guards[:2], move, generation + 1)
