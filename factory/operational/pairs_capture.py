"""One isolated reader remembers only immutable, selected facts from the same journal."""
from dataclasses import replace
import inspect
import os
import signal
import sys
import time

from factory.base import pairing
from factory.base.refs import OID, encoded, key
from factory.rules.pairs import Fact
from factory.services import pair_evidence as evidence
from . import pairs_board, pairs_checkpoint

ATTEMPTS = 5  # Absorb short bursts of appends within the child's single deadline.


class Unstable(ValueError):
    """All attempts saw changes. Discarding a saved prefix cannot help."""


def selection():
    """Invalidate selected facts if the reader, its rules or its accepted vocabulary changed."""
    from . import pairs_policy

    parts = (Fact, evidence.select, evidence.identity, evidence.choice, evidence.slot, evidence.address,
             evidence.full_sha, pairing.word, pairing.session, key, encoded)
    return key([pairs_policy.tool(), evidence.KINDS, evidence.DECISIONS, evidence.POINTS, pairing.ROLES,
                OID, *map(inspect.getsource, parts)])


def capture(work, authority, repository, previous=None, *, pause=None):
    """Bracket the writer observation with the same work head, even without a new event.

    ITL appends in place. Detect a copy restored over this directory even
    when it has already grown past the old sequence. Other kinds can follow
    the last pair event. Never skip past the event we can actually check.

    A move within this attempt can keep immutable events. Without a writer
    observation the result has no head, so it cannot supply a board. The
    child records the current position separately for the next attempt.
    """
    last = previous.events[-1:] if previous else ()
    known = len(previous.events) if previous else 0
    prefix = previous
    if previous:
        after = last[0].seq if last else 0
        if after < previous.seq:
            prefix = replace(previous, head="", seq=after)

    def anchors(cut):
        # The last event of the earlier position and of what this attempt has added to it.
        return tuple(dict.fromkeys((*last, *(cut.events[-1:] if cut else ()))))

    def held(rows, events):
        evidence.require(all(row and evidence.select(row, e.kind) == e for row, e in zip(rows, events, strict=True)))

    def unfinished(cut):
        events = anchors(cut)
        held(evidence.ask(work, [{"show": e.id} for e in events])[2], events)
        return replace(cut, head=""), None

    def long():
        return pause and prefix and len(prefix.events) - known > evidence.PAGE

    for left in reversed(range(ATTEMPTS)):
        try:
            cut, consumers = evidence.history(work, repository, prefix, pause=pause)
            if previous:
                evidence.require(cut.seq >= previous.seq and (not cut.head or cut.head != previous.head or cut.seq == previous.seq))
                # A pair fact in a range previously occupied by other kinds
                # invalidates the whole prefix. The retry starts cold.
                if len(cut.events) > known:
                    evidence.require(cut.events[known].seq > previous.seq)
            if consumers is None:
                return unfinished(cut)
            # A move from here on repeats only what came after this position.
            before, prefix = anchors(prefix), cut
            cut = replace(cut, bindings=tuple(evidence.bindings(work, cut, consumers)))
            line = evidence.writer(authority, *pairs_board.writer_inputs(cut))
            _, _, (status, *rows) = evidence.ask(work, [{"status": {}}, *({"show": e.id} for e in before)], cut)
            evidence.require(status["events"] == cut.seq and status["paused"] is cut.paused)
            held(rows, before)
            if left and line.problem == "writer-moved":
                raise evidence.Moved
            return cut, line
        except evidence.Moved:
            # A long reading keeps what it has covered, even if the journal never stands still for its end.
            if long() and (pause() or not left):
                return unfinished(prefix)
    raise Unstable("unstable work position")


def _serve(root, stamp, epoch, target, checkpoint=None):
    """No SQLite handle or publication authority. Recheck even a verified restart prefix."""
    from engine.python import itl_work
    from . import database, pairs_policy, pairs_wire, source

    previous = directory = None
    try:
        for request in sys.stdin.buffer:
            version, checked, deadline = request.split()
            remaining = float(deadline) - time.monotonic()
            evidence.require(remaining > 0)
            signal.setitimer(signal.ITIMER_REAL, remaining)
            # Leave time to validate, hand off the prefix and stop before the
            # hard alarm. No slice extends the observation's original deadline.
            stop = float(deadline) - remaining / 2
            pause = (lambda: time.monotonic() >= stop) if checkpoint is not None else None
            cfg = database.config(root)
            access = pairs_policy.permit(root, cfg)
            evidence.require(access.stamp == stamp and source.repository(root) == access.writer)
            # ITL appends in place. A restore can reuse the ID and reach the
            # same sequence, but installs a fresh directory. Pin the inode
            # across requests so even inode reuse cannot disguise a restore.
            home = pairs_policy.journal_home(cfg, access.work)
            work = itl_work.Work(root, timeout=5, attempts=1)

            def position():
                return evidence.ask(work, [{"status": {}}])[:2]

            starting = directory is None
            if starting:
                directory = os.open(home, os.O_DIRECTORY | os.O_PATH | os.O_NOFOLLOW)
                if checkpoint is not None:
                    files = pairs_checkpoint.identity(directory)
                    origin = key([files, selection()])
                    code = pairs_checkpoint.implementation()
                    previous = pairs_checkpoint.resume(checkpoint, access.work, origin, code=code, position=position)
            evidence.require(os.path.samestat(os.fstat(directory), home.lstat()))
            authority = evidence.LocalAuthority(root)
            try:
                cut, line = capture(work, authority, access.work, previous, pause=pause)
            except Unstable:
                raise
            except (ValueError, KeyError, IndexError, TypeError):
                if not starting or previous is None:
                    raise
                # The saved anchor or its suffix no longer fits. Only a fresh
                # full reading can establish a new position, within the same deadline.
                previous = None
                cut, line = capture(work, authority, access.work, None, pause=pause)
            evidence.require(os.path.samestat(os.fstat(directory), home.lstat()))
            evidence.require(source.repository(root) == access.writer and pairs_policy.permit(root, cfg) == access)
            if checkpoint is not None:
                evidence.require(pairs_checkpoint.identity(directory) == files)
                if starting or line is None:
                    evidence.require(code == pairs_checkpoint.implementation())
                if line is None:
                    pairs_checkpoint.send(checkpoint, origin, previous, cut, partial_code=code, target=position())
                else:
                    pairs_checkpoint.send(checkpoint, origin, previous, cut)
            os.ftruncate(target, 0)
            if line is None:
                # The parent will start a fresh child with the committed prefix.
                signal.setitimer(signal.ITIMER_REAL, 0)
                os.write(1, b"~")
                return
            board = pairs_board.board(cut, line, scope=access.scope, epoch=epoch, version=int(version),
                                      checked=int(checked), expires=int(checked) + min(60, cfg.max_age_seconds)*1000)
            payload = pairs_wire.encode(board)
            evidence.require(os.pwrite(target, payload, 0) == len(payload))
            previous = replace(cut, bindings=())
            del cut, line, board, payload
            signal.setitimer(signal.ITIMER_REAL, 0)
            os.write(1, b"+")
    finally:
        if directory is not None:
            os.close(directory)


if __name__ == "__main__":
    from pathlib import Path
    try:
        # Parent-side poll intervals also include unrelated writer work. Bound
        # the reader itself even while the parent is occupied or has exited.
        evidence.require(os.getsid(0) == os.getpid())
        signal.signal(signal.SIGALRM, lambda *_: os.killpg(os.getpid(), signal.SIGKILL))
        _serve(Path(sys.argv[1]), sys.argv[2], sys.argv[3], int(sys.argv[5]), int(sys.argv[4]))
    except Exception:
        sys.exit(1)
