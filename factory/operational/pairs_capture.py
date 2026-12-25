"""Read-only source adapter. The containing process bounds the whole verification."""
from dataclasses import replace

from factory.services import pair_evidence as evidence
from . import pairs_board


def capture(work, authority, repository):
    """Bracket the writer observation with the same work head, even without a new event."""
    for attempt in range(2):
        try:
            cut, consumers = evidence.history(work, repository, None)
            cut = replace(cut, bindings=tuple(evidence.bindings(work, cut, consumers)))
            line = evidence.writer(authority, *pairs_board.writer_inputs(cut))
            _, _, (status,) = evidence.ask(work, [{"status": {}}], cut)
            evidence.require(status["events"] == cut.seq and status["paused"] is cut.paused)
            if not attempt and line.problem == "writer-moved":
                continue
            return cut, line
        except evidence.Moved:
            continue
    raise ValueError("unstable work position")


def _produce(root, stamp, epoch, serial, checked):
    """This bounded child has no SQLite handle or publication authority."""
    import sys
    from engine.python import itl_work
    from . import database, pairs_policy, pairs_wire, source

    cfg = database.config(root)
    access = pairs_policy.permit(root, cfg)
    evidence.require(access.stamp == stamp and source.repository(root) == access.writer)
    cut, line = capture(itl_work.Work(root, timeout=5, attempts=1), evidence.LocalAuthority(root), access.work)
    evidence.require(source.repository(root) == access.writer and pairs_policy.permit(root, cfg) == access)
    board = pairs_board.board(cut, line, scope=access.scope, epoch=epoch, version=serial, checked=checked,
                              expires=checked + min(60, cfg.max_age_seconds)*1000)
    sys.stdout.buffer.write(pairs_wire.encode(board))


if __name__ == "__main__":
    from pathlib import Path
    import os
    import signal
    import sys
    try:
        # Parent-side poll intervals also include unrelated writer work. Bound
        # the reader itself even while the parent is occupied or has exited.
        evidence.require(os.getsid(0) == os.getpid())
        signal.signal(signal.SIGALRM, lambda *_: os.killpg(os.getpid(), signal.SIGKILL))
        signal.alarm(10)
        _produce(Path(sys.argv[1]), *sys.argv[2:4], *map(int, sys.argv[4:6]))
    except Exception:
        sys.exit(1)
