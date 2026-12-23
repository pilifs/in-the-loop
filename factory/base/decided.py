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
import sys

from factory.base.person import actor
from factory.base.problem import Problem

NAME = "itl-decisions-{:%Y-%m}.jsonl"
GAPS = "itl-decisions-gaps.jsonl"
TAIL = 1 << 20    # how far back an answer is looked for that says the same
RECENT = timedelta(days=2)


def _revision() -> str | None:
    """The commit that this checkout stands on. jj always leaves its hash in HEAD."""
    with suppress(OSError):
        git = Path(__file__).resolve().parents[2] / ".git"
        if git.is_file():
            git = git.parent / git.read_text().partition("gitdir:")[2].strip()
        head = (git / "HEAD").read_text().strip()
        return None if head.startswith("ref:") else head
    return None


LOADED = _revision()    # when this program read its code. A program that watches its own files passes their digest instead


def folder(root) -> Path:
    """Where the rows of the repository at ROOT are: with what all its workspaces share, or beside the brief queue outside jj."""
    repo = Path(root) / ".jj/repo"
    with suppress(OSError, ValueError):
        shared = repo if repo.is_dir() else (repo.parent / repo.read_text().strip())
        if shared.is_dir():
            return shared.resolve()
    return Path(root) / "llm-dlc/loop-summaries"


def basis(folder, decision: str, about: str, read):
    """What READ() tells of what a decision looks at, or None. Never raises, so the decision is made either way.

    Read here only what the record alone needs. What the decision needs too, it reads in its own place and order."""
    try:
        return read()
    except Exception as error:  # noqa: BLE001
        missed(folder, decision, about, error)
        return None


def save(folder, decision: str, about: str, basis: dict, answer: dict, *, by=None, code: str | None = None) -> bool:
    """Keep what DECISION about ABOUT read and answered, unless the last one said the same. Never raises."""
    try:
        now = datetime.now(timezone.utc)
        head = json.dumps({"decision": decision, "about": about})[:-1]
        said = json.dumps({"basis": basis, "answer": answer}, sort_keys=True, default=str)[1:] + "\n"
        path = Path(folder) / NAME.format(now)
        with open(os.open(path, os.O_RDWR | os.O_APPEND | os.O_CREAT, 0o600), "r+b", buffering=0) as file:
            file.seek(max(0, file.seek(0, os.SEEK_END) - TAIL))
            tail = file.read()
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
    except Exception as error:  # noqa: BLE001  the decision stands, whatever went wrong here
        missed(folder, decision, about, error)
        return False


@contextmanager
def answering(folder, decision: str, about: str, basis: dict | None, *, no=(Problem,)):
    """Yields what the answer goes into, and saves it at the end. An error of the kinds NO is an answer too, and is passed on."""
    answer = {}
    try:
        yield answer
    except no as why:
        answer["refused"] = str(why)
        raise
    finally:
        if answer and basis is not None:
            save(folder, decision, about, basis, answer)


def missed(folder, decision: str, about: str, error: Exception) -> None:
    """Count a decision whose basis is lost. Never raises."""
    with suppress(Exception):
        print(f"note  {decision} of {about}: what it looked at was not saved ({type(error).__name__}: {error})", file=sys.stderr, flush=True)
        with open(Path(folder) / GAPS, "a") as file:
            file.write(json.dumps({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "decision": decision,
                                   "about": about, "error": type(error).__name__}) + "\n")


def files(folder) -> list[Path]:
    return sorted(Path(folder).glob(NAME.replace("{:%Y-%m}", "[0-9]*-[0-9]*")))


def rows(folder, decision: str | None = None):
    """Every row, oldest first. An unfinished one is passed over."""
    for path in files(folder):
        yield from (row for row in _parsed(path) if decision in (None, row["decision"]))


def gaps(folder) -> list[dict]:
    path = Path(folder) / GAPS
    return list(_parsed(path)) if path.is_file() else []


def lately(folder, now: datetime) -> str:
    """How many decisions of the last two days lack what they looked at, or nothing."""
    lost = [gap for gap in gaps(folder) if now - datetime.fromisoformat(gap["at"]) < RECENT]
    if not lost:
        return ""
    last = lost[-1]
    return (f"{len(lost)} decision(s) of the last two days could not save what they looked at. The last was {last['decision']} of "
            f"{last['about']} ({last['error']}). The decisions themselves stand")


def _parsed(path):
    with path.open("rb") as file:
        for line in file:
            with suppress(ValueError):
                yield json.loads(line)
