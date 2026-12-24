"""What a decision looked at, saved with its answer, so that the same question can be asked again later.

One private file a month, in a folder that every workspace of the repository shares. Nothing decides from it. A row that can't be
saved changes no decision: it is counted beside the rows, and `python3 factory now` says so.
"""
from __future__ import annotations

from contextlib import contextmanager, suppress
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import stat
import sys

from factory.base import person
from factory.base.problem import Problem

NAME = "itl-decisions-{:%Y-%m}.jsonl"
GAPS = "itl-decisions-gaps.jsonl"
TAIL = 1 << 20    # how far back an answer is looked for that says the same
RECENT = timedelta(days=2)


def actor():
    """A worker can import this file after a landing with the earlier person module still loaded."""
    who = getattr(person, "actor", None)
    return who() if who is not None else {"kind": "unknown"}


def _revision() -> str | None:
    """The commit that this checkout stands on. jj always leaves its hash in HEAD."""
    with suppress(OSError, ValueError, RuntimeError):
        git = Path(__file__).resolve().parents[2] / ".git"
        if git.is_file():
            git = git.parent / git.read_text().partition("gitdir:")[2].strip()
        if not (git / "HEAD").is_file():
            return None
        head = (git / "HEAD").read_text().strip()
        return None if head.startswith("ref:") else head
    return None


LOADED = _revision()    # when this program read its code. A program that watches its own files passes their digest instead


def folder(root, alone="llm-dlc/loop-summaries") -> Path:
    """Where the rows of the repository at ROOT are: with what all its workspaces share. Outside jj the program that saves them has a
    folder of its own there, ALONE."""
    repo = Path(root) / ".jj/repo"
    with suppress(OSError, ValueError, RuntimeError):
        shared = (repo.parent / repo.read_text().strip()) if repo.is_file() else repo
        if shared.is_dir():
            return shared.resolve()
    return Path(root) / alone


def _private(path, flags):
    """Do not follow a substituted link or wait for a pipe while a caller holds a lock."""
    fd = os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError("expected a regular file for decisions")
        return fd
    except BaseException:
        os.close(fd)
        raise


@contextmanager
def recording(folder, decision: str, about: str):
    """Guard only the work of gathering or saving evidence. The decision itself must stay outside."""
    try:
        yield
    except (Exception, SystemExit) as error:
        missed(folder, decision, about, error)


def save(folder, decision: str, about: str, basis: dict, answer: dict, *, by=None, code: str | None = None) -> bool:
    """Keep what DECISION about ABOUT read and answered, unless the last one said the same. Never raises."""
    with recording(folder, decision, about):
        now = datetime.now(timezone.utc)
        head = json.dumps({"decision": decision, "about": about})[:-1]
        said = json.dumps({"basis": basis, "answer": answer}, sort_keys=True, default=str)[1:] + "\n"
        path = Path(folder) / NAME.format(now)
        with open(path, "a+b", buffering=0, opener=_private) as file:
            file.seek(max(0, file.seek(0, os.SEEK_END) - TAIL))
            tail = file.read(TAIL)
            last = next((line for line in reversed(tail.splitlines(keepends=True)) if line.startswith(head.encode())), b"")
            if last.endswith(said.encode()):
                return True
            when = json.dumps({"at": f"{now:%Y-%m-%dT%H:%M:%S}.{now.microsecond // 1000:03}Z", "by": by or actor(), "code": code or LOADED})[1:-1]
            row = f"{head}, {when}, {said}".encode()
            if tail and not tail.endswith(b"\n"):    # a row that a full disk or a power cut left unfinished
                row = b"\n" + row
            if file.write(row) != len(row):
                raise OSError("only a part of the row was written")
        return True
    return False


@contextmanager
def answering(folder, decision: str, about: str, basis: dict | None, *, no=(Problem,)):
    """Yields what the answer goes into, and saves it at the end. An error of the kinds NO is an answer too, and is passed on."""
    answer = {}
    try:
        yield answer
    except no as why:
        with recording(folder, decision, about):
            answer["refused"] = str(why)
        raise
    finally:
        if answer and basis is not None:
            with recording(folder, decision, about):
                save(folder, decision, about, basis, answer)


def missed(folder, decision: str, about: str, error: BaseException) -> None:
    """Count a decision whose basis is lost. Never raises."""
    with suppress(Exception, SystemExit):
        print(f"note  {decision} of {about}: what it looked at was not saved ({type(error).__name__}: {error})", file=sys.stderr, flush=True)
    with suppress(Exception, SystemExit):
        with open(Path(folder) / GAPS, "a", opener=_private) as file:
            file.write(json.dumps({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "decision": decision,
                                   "about": about, "error": type(error).__name__}) + "\n")


def files(folder) -> list[Path]:
    pattern = NAME.replace("{:%Y-%m}", "[0-9]" * 4 + "-" + "[0-9]" * 2)
    return sorted(path for path in Path(folder).glob(pattern) if not path.is_symlink() and path.is_file())


def rows(folder, decision: str | None = None):
    """Every row, oldest first. An unfinished one is passed over."""
    for path in files(folder):
        yield from (row for row in _parsed(path) if decision in (None, row["decision"]))


def after(folder, place: str | None = None):
    """Every whole row behind a PLACE, oldest first: the place behind the row, its text and what it says. A place is a file and how far it was
    read. Files only grow, so a place stays good."""
    name, _, position = (place or "").partition("@")
    for path in files(folder):
        if path.name < name:
            continue
        with open(path, "rb", opener=_private) as file:
            if at := int(position) if path.name == name else 0:
                file.seek(at - 1)
                if file.read(1) != b"\n":
                    raise Problem(f"{path.name} isn't the file any more that was read up to {at}")
            for line in file:
                if not line.endswith(b"\n"):    # still being written, or torn. The next row ends it
                    break
                at += len(line)
                if row := _row(line):
                    yield f"{path.name}@{at}", line, row


def gaps(folder) -> list[dict]:
    path = Path(folder) / GAPS
    return list(_parsed(path)) if path.is_file() else []


def lately(folder, now: datetime) -> str:
    """How many decisions of the last two days lack what they looked at, or nothing."""
    lost = []
    try:
        for gap in gaps(folder):
            with suppress(TypeError, ValueError, KeyError, OverflowError):
                if now - datetime.fromisoformat(gap["at"]) < RECENT and "error" in gap:
                    lost.append(gap)
    except OSError:
        return "cannot read the record of decisions that could not be saved"
    if not lost:
        return ""
    last = lost[-1]
    return (f"{len(lost)} decision(s) of the last two days could not save what they looked at. The last was {last['decision']} of "
            f"{last['about']} ({last['error']}). The decisions themselves stand")


def _parsed(path):
    with open(path, "rb", opener=_private) as file:
        yield from (row for line in file if (row := _row(line)))


def _row(line: bytes) -> dict | None:
    with suppress(ValueError, RecursionError):
        row = json.loads(line)
        if isinstance(row, dict) and "decision" in row and "about" in row:
            return row
    return None
