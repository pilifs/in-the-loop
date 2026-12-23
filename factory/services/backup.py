"""A private copy each day of the histories that exist only on this machine.

    python3 -m factory.services.backup [FOLDER ...]

One file holds all of itl's journals, the old writer's ledger and its Git refs. It goes to `itl-backups` in `~/.local/state` and
in each FOLDER, which belongs on another disk. The copy is tried at once: it is unpacked, itl reads every journal in it, and no
journal may have lost anything since the last good copy. If there is a problem, the copy is kept with `.problem` in its name,
and no older one is deleted.

`itl-backup.timer` runs this every day, and `python3 factory now` says when there is no good copy. How to look into one and
bring a journal back: llm-dlc/operating-notes.md#the-daily-backup-of-itls-journals
"""
from __future__ import annotations

import contextlib
from datetime import datetime, timedelta, timezone
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile

from factory import ROOT
from factory.base.problem import Problem
from factory.words import home, when

NAME = re.compile(r"itl-((\d{6})\d\dT\d{6}Z)(\.problem)?\.tar\.zst")
ID = re.compile("[0-9a-f]{64}")
DAYS = 14                     # the newest days that keep their copy, besides the first copy of every month
LATE = timedelta(days=2)


def state() -> Path:
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")


def known() -> list[str]:
    """The names of the copies on this machine."""
    folder = state() / "itl-backups"
    return os.listdir(folder) if folder.is_dir() else []


def good(names) -> list[str]:
    """The copies without a problem, oldest first."""
    return sorted(name for name in names if (copy := NAME.fullmatch(name)) and not copy[3])


def spare(names) -> set[str]:
    """The good copies that may go. Each day keeps its last one for a while, and each month its first one for good."""
    days = {name[:12]: name for name in good(names)}
    months = {NAME.fullmatch(name)[2]: name for name in reversed(days.values())}
    return {*good(names)} - {*list(days.values())[-DAYS:], *months.values()}


def overdue(names, now: datetime) -> str:
    """What somebody has to know, or nothing. Where there is no copy at all, nobody has set this up."""
    copies = sorted(filter(NAME.fullmatch, names))
    last = max(good(names), default="")
    at = datetime.fromisoformat(NAME.fullmatch(last)[1]) if last else None
    if not copies or copies[-1] == last and now - at < LATE:
        return ""
    since = f"since {when(at.isoformat(), now)}" if at else "yet"
    return f"no good backup of itl's journals {since}. `systemctl --user status itl-backup` says why"


@contextlib.contextmanager
def held(folder: Path, how=fcntl.LOCK_SH):
    """The lock that itl itself takes on a journal's folder: nobody writes to the journal until it is released."""
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, how)
        yield
    finally:
        os.close(fd)


def pack(tar: tarfile.TarFile, itl: Path) -> None:
    """Everything in itl's folder, each journal as it was at one moment."""
    name = lambda path: str(path.relative_to(itl.parent))

    def add(*paths):
        for path in paths:
            with contextlib.suppress(FileNotFoundError):    # a waiting event leaves the queue once it is in the journal
                tar.add(path, name(path), recursive=False)

    add(itl)
    for folder in sorted(itl.iterdir()):
        if folder.name == "repositories":    # the shared journals. Their files can be replaced, and their writers wait long enough
            add(folder)
            for journal in sorted(folder.iterdir()):
                with held(journal):
                    add(journal, *sorted(journal.rglob("*")))
        elif ID.fullmatch(folder.name):    # the journal of one checkout
            # First what waits, so that no event is missing in both places. One that is in both is recorded only once.
            add(folder, *sorted(folder.glob("queue")), *sorted(folder.glob("queue/*")))
            # Writers give up after two seconds. But the journal only grows, so it is enough to see where it ends. A new
            # one has neither file yet.
            with held(folder):
                files = [path.open("rb") for path in (folder / "tip", folder / "events") if path.exists()]
                ends = [tar.gettarinfo(arcname=name(Path(file.name)), fileobj=file) for file in files]
            for end, file in zip(ends, files):
                with file:
                    tar.addfile(end, file)
            add(*(path for path in sorted(folder.iterdir()) if path.name not in ("queue", "tip", "events")))
        else:
            add(folder, *sorted(folder.rglob("*")))


def writer(root: Path, folder: Path) -> None:
    """The old writer's ledger, and its refs with every commit that GitHub's develop doesn't have."""
    from factory.landing.commit_writer import PREFIX, Authority
    line = Authority(root)
    with (contextlib.closing(sqlite3.connect((line.directory / "events.sqlite").as_uri() + "?mode=ro", uri=True)) as live,
          contextlib.closing(sqlite3.connect(folder / "events.sqlite")) as copy):
        live.backup(copy)
    refs = line.call("for-each-ref", "--format=%(refname)", PREFIX)
    # Left to itself, Git took 2.4 GB for this. With these settings it takes 0.4 GB and a few seconds more.
    line.call("-c", "pack.threads=1", "-c", "pack.windowMemory=32m", "bundle", "create", "--quiet", str(folder / "refs.bundle"),
              "--stdin", data=refs + b"--not\nrefs/remotes/origin/develop\n")


def journals(copy: Path) -> list[Path]:
    """The journal of each checkout in an unpacked copy."""
    return sorted({path.parent for name in ("tip", "events") for path in copy.glob("itl/*/" + name)})


def asked(words, where, copy: Path) -> str:
    """What a program says against its part of an unpacked copy, or nothing."""
    try:
        run = subprocess.run(words, cwd=where, env={**os.environ, "XDG_STATE_HOME": str(copy)}, text=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    except OSError as no:
        return str(no)
    return "" if run.returncode == 0 else run.stderr.strip().partition("\n")[0] or f"exit {run.returncode}"


def unreadable(root: Path, copy: Path) -> list[str]:
    """Let itl, Git and SQLite read what they wrote."""
    parts = [*((folder.name[:8], ["itl", "replay", str(folder)], copy) for folder in journals(copy)),
             *((file.parent.name[:8], ["itl", "work", "audit"], json.loads(file.read_bytes())["path"])
               for file in sorted(copy.glob("itl/repositories/*/home"))),
             ("the writer's refs", ["git", "bundle", "verify", "--quiet", str(copy / "writer/refs.bundle")], root)]
    said = [f"{what}: {no}" for what, words, where in parts if (no := asked(words, where, copy))]
    with contextlib.closing(sqlite3.connect(copy / "writer/events.sqlite")) as ledger:
        no = ledger.execute("PRAGMA integrity_check").fetchone()[0]
        if no == "ok" and not ledger.execute("SELECT count(*) FROM events").fetchone()[0]:
            no = "it is empty"
    return said if no == "ok" else [*said, f"the writer's ledger: {no}"]


def shrunk(last: Path, copy: Path) -> list[str]:
    """Journals only grow. So each one in the last good copy has to be here too, and to begin with the same bytes."""
    lost = []
    with tarfile.open(last) as tar:
        for part in tar:
            now, what = copy / part.name, Path(part.name).parent.name[:8]
            grows = Path(part.name).match("itl/*/events")
            if not grows and not Path(part.name).match("itl/repositories/*/home"):
                continue
            if not now.exists():
                lost.append(f"{what}: gone since the last good copy, {last.name}")
            elif grows:
                with tar.extractfile(part) as old, now.open("rb") as file:
                    if any(file.read(len(block)) != block for block in iter(lambda: old.read(1 << 20), b"")):
                        lost.append(f"{what}: no longer begins as in the last good copy, {last.name}")
    return lost


def save(root: Path, itl: Path, places: list[Path], now: datetime) -> tuple[str, list[str]]:
    """Make a copy, try it, and put it in every place. Returns what is in it, and its problems. A copy that nobody could try
    is still better than none, so whatever goes wrong after the journals were read is only one of the problems."""
    from artifacts import write_durably
    from compression.zstd import CompressionParameter as Set
    first, *others = places
    problems, said = [], "a copy that could not be tried"
    with tempfile.TemporaryDirectory(dir=first, prefix=".new-") as work:
        new, copy, own = (Path(work) / part for part in ("new", "copy", "writer"))
        own.mkdir()
        try:
            writer(root, own)
        except Exception as no:
            problems.append(f"the old writer's store: {no}")
        with tarfile.open(new, "w:zst", options={Set.compression_level: 10, Set.checksum_flag: 1}) as tar:
            pack(tar, itl)
            tar.add(own, "writer")
        data = new.read_bytes()
        try:
            with tarfile.open(new) as tar:
                tar.extractall(copy, filter="data")
            problems += unreadable(root, copy)
            for name in good(os.listdir(first))[-1:]:
                problems += shrunk(first / name, copy)
            tips = [json.loads(path.read_bytes())["head"]["next"] for path in copy.glob("itl/*/tip")]
            said = f"{len(tips)} journals with {sum(tips):,} events"
        except Exception as no:
            problems.append(f"the copy could not be tried: {no!r}")
    # The first place comes last. So a good copy there says that all of this worked.
    for place in (*others, first):
        path = place / f"itl-{now:%Y%m%dT%H%M%SZ}{'.problem' if problems else ''}.tar.zst"
        try:
            write_durably(path, data)
        except OSError as no:
            problems.append(f"{home(place)}: {no.strerror}")
    if not problems:
        for place in places:
            for name in spare(os.listdir(place)):
                (place / name).unlink()
    return f"{said}, {len(data) / 1e6:.0f} MB", problems


def main(folders: list[str]) -> int:
    os.umask(0o077)
    places = [Path(folder) / "itl-backups" for folder in (state(), *folders)]    # nobody else's files are in there
    for place in places:
        if not place.parent.is_dir():
            raise Problem(f"there is no folder {place.parent}")
        place.mkdir(mode=0o700, exist_ok=True)
        if place.stat().st_mode & 0o077:
            raise Problem(f"others can read {place}")
    if len({place.stat().st_dev for place in places}) < len(places):
        raise Problem("two of the places are on the same disk")
    try:
        with held(places[0], fcntl.LOCK_EX | fcntl.LOCK_NB):
            for left in (path for place in places for name in (".new-*", ".itl-*") for path in place.glob(name)):
                shutil.rmtree(left) if left.is_dir() else left.unlink()    # by a run that was killed
            said, problems = save(ROOT, state() / "itl", places, datetime.now(timezone.utc))
    except BlockingIOError:
        raise Problem("another backup is at work") from None
    print(f"{said}, in {' and '.join(map(home, places))}", *(f"problem: {line}" for line in problems), sep="\n")
    return 1 if problems else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except Problem as no:
        raise SystemExit(f"no backup: {no}") from None
