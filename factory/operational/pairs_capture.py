"""One isolated reader remembers only immutable, selected facts from the same journal."""
from dataclasses import replace
import os
import signal
import sys
import time

from factory.services import pair_evidence as evidence
from . import pairs_board


def capture(work, authority, repository, previous=None):
    """Bracket the writer observation with the same work head, even without a new event.

    The journal only grows, so the last remembered event at its place vouches for all before it. A copy
    put back into the same directory can be longer than the one it replaced and lack that event.
    """
    last = previous.events[-1:] if previous else ()
    for attempt in range(2):
        try:
            cut, consumers = evidence.history(work, repository, previous)
            if previous and previous.head == cut.head:
                evidence.require(previous.seq == cut.seq)
            cut = replace(cut, bindings=tuple(evidence.bindings(work, cut, consumers)))
            line = evidence.writer(authority, *pairs_board.writer_inputs(cut))
            _, _, (status, *known) = evidence.ask(work, [{"status": {}}, *({"show": e.id} for e in last)], cut)
            evidence.require(status["events"] == cut.seq and status["paused"] is cut.paused)
            evidence.require(all(row and row["seq"] == e.seq for row, e in zip(known, last)))
            if not attempt and line.problem == "writer-moved":
                continue
            return cut, line
        except evidence.Moved:
            continue
    raise ValueError("unstable work position")


def _serve(root, stamp, epoch, target):
    """No SQLite handle or publication authority. EOF from the ingester retires the prefix."""
    from engine.python import itl_work
    from . import database, pairs_policy, pairs_wire, source

    previous = directory = None
    try:
        for request in sys.stdin.buffer:
            version, checked, deadline = request.split()
            remaining = float(deadline) - time.monotonic()
            evidence.require(remaining > 0)
            signal.setitimer(signal.ITIMER_REAL, remaining)
            cfg = database.config(root)
            access = pairs_policy.permit(root, cfg)
            evidence.require(access.stamp == stamp and source.repository(root) == access.writer)
            # ITL appends in place. A restore can reuse the ID and reach the
            # same sequence, but installs a fresh directory. Pin the inode
            # across requests so even inode reuse cannot disguise a restore.
            home = pairs_policy.journal_home(cfg, access.work)
            if directory is None:
                directory = os.open(home, os.O_DIRECTORY | os.O_PATH | os.O_NOFOLLOW)
            evidence.require(os.path.samestat(os.fstat(directory), home.lstat()))
            cut, line = capture(itl_work.Work(root, timeout=5, attempts=1), evidence.LocalAuthority(root),
                                access.work, previous)
            evidence.require(os.path.samestat(os.fstat(directory), home.lstat()))
            evidence.require(source.repository(root) == access.writer and pairs_policy.permit(root, cfg) == access)
            board = pairs_board.board(cut, line, scope=access.scope, epoch=epoch, version=int(version),
                                      checked=int(checked), expires=int(checked) + min(60, cfg.max_age_seconds)*1000)
            payload = pairs_wire.encode(board)
            os.ftruncate(target, 0)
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
        _serve(Path(sys.argv[1]), sys.argv[2], sys.argv[3], int(sys.argv[4]))
    except Exception:
        sys.exit(1)
