"""Read the writer's retained action stream. The writer alone advances its journal and ledger."""
from __future__ import annotations

from contextlib import contextmanager
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import time

from factory.base.refs import BASE, JOURNAL, LINE, OID, WriterError, key
from factory.landing.commit_writer import Authority, FORMAT
from factory.landing import writer_window

ACTIONS = {"JobActionObserved", "JobActionCleared"}
DESCRIPTORS = {"WriterInitialized", "CommitLanded", "SubmissionSatisfied", "LineReplaced"}


class Gap(Exception):
    """Evidence missing or inconsistent. Keep the last good position."""


class Unavailable(Exception):
    """A probe could not finish. Retry without declaring a gap."""


@contextmanager
def _guard():
    """Only fixed reasons may leave this adapter."""
    try:
        yield
    except sqlite3.Error as error:
        if (getattr(error, "sqlite_errorcode", 0) & 255) in (
                sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED, sqlite3.SQLITE_CANTOPEN, sqlite3.SQLITE_IOERR):
            raise Unavailable("ledger-unavailable") from None
        raise Gap("invalid-ledger") from None
    except (OSError, subprocess.SubprocessError, WriterError):
        raise Unavailable("source-unavailable") from None
    except (KeyError, IndexError, TypeError, ValueError, RecursionError, OverflowError):
        raise Gap("invalid-source") from None


def path(root: Path) -> Path:
    with _guard():
        return Authority(root).directory / "events.sqlite"


def _oid(value):
    if not isinstance(value, str) or not re.fullmatch(OID, value):
        raise Gap("invalid-descriptor")
    return value


def _repository(base):
    if not base:
        raise Gap("missing-baseline")
    doc = base[1]
    if (doc.get("kind") != "WriterInitialized" or doc.get("line") != "develop"
            or not re.fullmatch(r"[A-Za-z0-9._-]{1,128}", doc["repository"])):
        raise Gap("invalid-baseline")
    return doc["repository"]


def repository(root: Path) -> str:
    with _guard():
        return _repository(Authority(root).look(BASE)[BASE])


def _payload(row, repo):
    doc = json.loads(row.raw)
    if (not isinstance(doc, dict) or doc.get("repository") != repo or doc.get("id") != row.id
            or not re.fullmatch(r"[a-f0-9]{64}", row.id) or doc.get("kind") != row.kind or row.seq <= 0):
        raise Gap("invalid-ledger-event")
    return doc


def _check(row, at):
    if not row or (row.seq, row.id, row.digest) != (at["seq"], at["id"], at["digest"]):
        raise Gap("changed-anchor")
    _payload(row, at["repository"])


def _position(repo, baseline, journal, line, row):
    return dict(repository=repo, baseline=baseline, journal=journal, line=line,
                seq=row.seq, id=row.id, digest=row.digest)


def _pin(authority, saved):
    refs = authority.look(BASE, JOURNAL, LINE)
    repo = _repository(refs[BASE])
    base = refs[BASE][0]
    if saved and (saved["baseline"], saved["repository"]) != (base, repo):
        raise Gap("changed-baseline")
    if not refs[JOURNAL] or not refs[LINE]:
        raise Gap("missing-journal")
    tip, latest = refs[JOURNAL]
    if (latest["repository"] != repo or latest["kind"] not in DESCRIPTORS or latest["line"] != "develop"
            or latest["after"] != refs[LINE][0]):
        raise Gap("journal-line-mismatch")

    ledger = authority.directory / "events.sqlite"
    if not ledger.is_file():
        raise Gap("missing-ledger")
    window = writer_window.read(ledger, after_seq=saved["seq"] if saved else 0, limit=0, repository=repo)
    if saved:
        _check(window.anchor, saved)
    if not window.endpoint or not window.indexed or not window.journal:
        raise Gap("missing-ledger-boundary")
    _payload(window.endpoint, repo)

    # Git commonly leads the ledger by a few seconds. Pin the indexed descriptor in
    # that case. The tip describes lag, never evidence for events not yet indexed.
    journal = _oid(window.journal)
    previous = _oid(saved["journal"]) if saved else base
    if ((previous != journal and not authority.ancestor(previous, journal))
            or (journal != tip and not authority.ancestor(journal, tip))):
        raise Gap("journal-diverged")
    sides = {journal, previous} - {base, tip}
    known = {base: refs[BASE], tip: refs[JOURNAL]}
    if sides:
        known.update(authority.look(*sides))
    if not known[journal] or not known[previous]:
        raise Gap("missing-descriptor")
    if saved and known[previous][1]["after"] != saved["line"]:
        raise Gap("changed-line")
    current = known[journal][1]
    indexed = _payload(window.indexed, repo)
    if (current["kind"] not in DESCRIPTORS or current["line"] != "develop"
            or indexed != dict(current, id=window.indexed.id, descriptor=journal)):
        raise Gap("changed-descriptor")
    at = _position(repo, base, journal, _oid(current["after"]), window.endpoint)
    return dict(at, tip=tip, tip_line=latest["after"])


def pin(root: Path, saved: dict | None) -> dict:
    """Resolve both endpoints. A landing can race the two reads or be between ref renames."""
    with _guard():
        authority = Authority(root)
        for attempt in range(3):
            try:
                return _pin(authority, saved)
            except Gap as error:
                if str(error) not in ("journal-line-mismatch", "journal-diverged"):
                    raise
                if attempt == 2:
                    if (authority.directory / "step.json").exists():
                        raise Unavailable("refs-moving") from None
                    raise
                time.sleep(0.01)


def transitions(root: Path, saved: dict | None, head: dict, *, canonical=False, kinds=None):
    """Yield each action at its own journal cut and one final through for a filtered tail.

    In canonical mode include one Delta per admission affecting jobs or receipts.
    A separate stream may select its own kinds and verify historical descriptors
    without rereading all those job and receipt blobs.
    Verify every row, including those outside the filter. Never hold the source open
    while the reducer works, and compare both ends again in every read transaction.
    """
    if saved and saved["seq"] == head["seq"]:
        return
    selected_kinds = ACTIONS if kinds is None else kinds
    with _guard():
        authority = Authority(root)
        repo, base = head["repository"], head["baseline"]
        journal = saved["journal"] if saved else None
        line = saved["line"] if saved else None
        after = saved["seq"] if saved else 0
        previous = saved
        while after < head["seq"]:
            window = writer_window.read(authority.directory / "events.sqlite", after_seq=after,
                                        through_seq=head["seq"], repository=repo)
            if previous:
                _check(window.anchor, previous)
            _check(window.endpoint, head)
            if not window.events or not window.indexed or not window.journal:
                raise Gap("missing-ledger-boundary")
            if window.journal != head["journal"] and not authority.ancestor(head["journal"], _oid(window.journal)):
                raise Gap("journal-diverged")
            selected, descriptors = [], {}
            for row in window.events:
                event = _payload(row, repo)
                if row.kind in DESCRIPTORS:
                    oid = _oid(event["descriptor"])
                    if (event["schema"] != FORMAT or event["line"] != "develop"
                            or event["previous"] != journal or event["before"] != line
                            or row.id != key([repo, "develop", oid]) or not journal and oid != base):
                        raise Gap("broken-journal")
                    journal, line = oid, _oid(event["after"])
                    if canonical or kinds is not None:
                        descriptors[row.seq] = event
                if not journal:
                    raise Gap("missing-baseline")
                if row.seq == head["seq"] and (journal, line) != (head["journal"], head["line"]):
                    raise Gap("changed-descriptor")
                if row.kind in selected_kinds or (canonical and row.seq in descriptors) or row.seq == head["seq"]:
                    selected.append((_position(repo, base, journal, line, row), event if row.kind in selected_kinds else None))
            deltas = {}
            if descriptors:
                from factory.operational import admissions

                if journal != head["journal"] and not authority.ancestor(journal, head["journal"]):
                    raise Gap("journal-diverged")
                if canonical:
                    deltas = admissions.deltas(root, descriptors)
                else:
                    admissions._verify(admissions._Objects(root), descriptors)
            for at, event in selected:
                item = deltas.get(at["seq"], event)
                if item is not None or at["seq"] == head["seq"]:
                    yield at, item
            previous = _position(repo, base, journal, line, window.events[-1])
            after = previous["seq"]
