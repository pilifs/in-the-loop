"""One attended request to the existing interactive client. No mailbox or draft."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import fcntl
import os
import stat
import subprocess
import sys

from engine.python import itl_work as itl
from factory.base.problem import Problem
from factory.rules.pair_dispatch import identity, label, require
from factory.services import dispatch_codex, dispatch_pane
from factory.services.dispatch_approval import foreground
from factory.services.dispatch_installation import connect
from factory.services.pair_dispatch import guards, roster


@contextmanager
def exclusive(d, owner):
    d.vault.check()
    path = d.vault.folder / ("compact-" + identity(owner))
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        meta = os.fstat(fd)
        require(stat.S_ISREG(meta.st_mode) and meta.st_uid == os.getuid() and meta.st_nlink == 1
                and not meta.st_mode & 0o077, "expected a private compact lock")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Problem("Another compact or settings request is in progress.") from None
        yield
    finally:
        os.close(fd)


def compact(d, name, *, dry_run):
    """Pin the session and the actual generations, including close, move and stop/restart."""
    require(d.programs is not None and not d.verifier.rehearsal, "Compact needs the installed dispatcher.")
    entries, snapshot = roster(d.work, [label(name)])
    seat, _, actor = entries[0]
    d.programs.check(d, name, actor)

    def check():
        foreground()
        current, now = roster(d.work, [name])
        require(current == entries and guards(snapshot) == guards(now), "Seat or dispatch changed. Check the client.")
        d.programs.check(d, name, actor)

    with exclusive(d, seat["owner"]):
        pane = dispatch_pane.locate(actor)
        if pane is not None:
            answer = dispatch_pane.compact(pane, actor, check, dry_run)
        else:
            require(actor["client"] == "codex", "No dedicated tmux client for this conversation.")
            answer = dispatch_codex.compact(actor["id"], check, dry_run)
        return f"{name} · {seat['client']} · {answer}"


def main(words):
    parser = argparse.ArgumentParser(prog="dispatch compact", allow_abbrev=False,
                                     description="Request one native compaction from your foreground terminal.")
    parser.add_argument("seat", help="registered Pairs name")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="check the route without sending")
    mode.add_argument("--idle", action="store_true",
                      help="send now. You have checked the client is idle with an empty prompt and no pending work.")
    args = parser.parse_args(words)
    try:
        foreground()
        print(compact(connect(), args.seat, dry_run=args.dry_run))
        return 0
    except Problem as exc:
        print(str(exc), file=sys.stderr)
    except (itl.WorkError, OSError, ValueError, LookupError, TypeError, subprocess.SubprocessError, KeyboardInterrupt):
        note = ("Compact check incomplete. Nothing was sent." if args.dry_run
                else "Compact unconfirmed. Check the client before any further request.")
        print(note, file=sys.stderr)
    return 1
