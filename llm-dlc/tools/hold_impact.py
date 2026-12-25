"""Local hold diagnostics. Neither the checkpoint nor any other gate reads this report.

Only a person's terminal receives the paths and revisions in Details. The saved comparison contains
counts and a fingerprint of the exact inputs. No command in this module changes a ref or requests work.
"""
from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass, field
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from types import SimpleNamespace

from factory.base.refs import OID, PLACES
from factory.base.problem import Problem
from cache_files import atomic_write
import checkpoint
import git_objects
import held_results as held
import publication_guard
from publication_guard.gates import public_target


class Unavailable(Exception):
    """Only fixed, public explanations may cross the command boundary."""


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def _date(value):
    try:
        return datetime.fromisoformat(value).isoformat(timespec="seconds")
    except (TypeError, ValueError):
        return None


def overview(rows):
    """Policy effects for a single hold snapshot. A participant may be registered on several holds."""
    waiting = any(r["state"] == held.WAITS for r in rows)
    kept = [r for r in rows if r["state"] == held.KEPT]
    covered = {session for r in kept for session in r["sessions"]}
    unknown = any(not r["sessions"] for r in kept)
    uploads = "all" if waiting else "unknown" if unknown else "registered" if kept else "none"
    items = []
    for row in rows:
        sessions, state = set(row["sessions"]), row["state"]
        blocked = sessions if waiting else sessions & covered
        items.append(dict(id=row["id"], state=state, at=_date(row["at"]),
                          decided=_date(row["decided"]["at"]) if row["decided"] else None,
                          exceptions=len((row["decided"] or {}).get("mayGo", [])),
                          registered=len(sessions) or None, covered=len(blocked) if sessions else None))
    return dict(holds=items, uploads=uploads, keptSessions=len(covered) or (None if unknown else 0),
                archive="unknown", claims="not checked", retainedHistory="not checked", scan="not checked")


@dataclass
class Details:
    paths: set = field(default_factory=set)
    records: set = field(default_factory=set)
    landing: set = field(default_factory=set)
    allowed: set = field(default_factory=set)

    def counts(self, at_tip):
        paths = {name for _, name in self.paths}
        return dict(paths=len(paths), versions=len(self.paths), atTip=len(paths & at_tip),
                    records=len({name for _, name in self.records}), recordVersions=len(self.records),
                    landing=len(self.landing))


def explain(rows, places, contents):
    """Every affected hold, even when the first would have stopped the authoritative check."""
    details = {row["id"]: Details() for row in rows}
    active = [row for row in rows if row["state"] != held.CLEARED]
    for row in active:
        item = details[row["id"]]
        for pair in places:
            path = pair[1]
            part = held._part(path, row["case"])
            if not part:
                continue
            if held._let_go(part, row):
                item.allowed.add(path)
                continue
            item.paths.add(pair)
            if held.landing_stops([row], [path]):
                item.landing.add(path)
            if held.RESULT.fullmatch(path):
                item.records.add(pair)

    records = [pair for pair in places if active and held.RESULT.fullmatch(pair[1])]
    if records:
        for pair, data in zip(records, contents(records), strict=True):
            for row, _ in held._record_stops(active, data):
                details[row["id"]].records.add(pair)
    return details


def _git(root, *args, absent=False):
    result = git_objects.git(root, *args, data=b"")
    if absent and result.returncode == 1:
        return None
    result.check_returncode()
    return result.stdout


def _commit(root, ref):
    raw = _git(root, "rev-parse", "--verify", "-q", "--end-of-options", ref + "^{commit}", absent=True)
    if raw is None:
        return None
    value = raw.decode().strip()
    if not re.fullmatch(OID, value):
        raise ValueError("invalid commit")
    return value


def _receipt(root):
    """A locally recorded later checkpoint can cover a retry before the tracking ref catches up."""
    common = _git(root, "rev-parse", "--path-format=absolute", "--git-common-dir").decode().strip()
    ledger = Path(common) / "itl-writer-v1/events.sqlite"
    if not ledger.is_file():
        return None
    with closing(sqlite3.connect(ledger.as_uri() + "?mode=ro", uri=True)) as db:
        row = db.execute("SELECT payload FROM events WHERE kind='DevelopCheckpointPublished' ORDER BY seq DESC LIMIT 1").fetchone()
    if row:
        after = json.loads(row[0])["after"]
        if not re.fullmatch(OID, after):
            raise ValueError("invalid receipt")
        return after


def _selection(root, rev):
    # selected() imports a ref into jj. public_target() checks the authorization without doing that.
    if publication_guard.protected(root):
        try:
            target = public_target(root, rev or "public", readonly=True)
            if not target or _commit(root, target) != target:
                raise ValueError
        except Exception:
            raise Unavailable("No authorized public selection is available. Check the protected writer.") from None
        kind, receipt = "public", None
    else:
        target = _commit(root, rev or PLACES[0][1])
        if not target:
            raise Unavailable("No local selection. Give --rev with a committed Git revision.")
        kind, receipt = ("requested" if rev else "line"), _receipt(root)
    develop, main = (_commit(root, ref) for _, ref in PLACES[1:])
    if not develop or not main:
        raise Unavailable("Local origin/develop or origin/main is unavailable. Check the tracking refs.")
    return kind, target, develop, main, receipt


def _ancestor(root, a, b):
    return _git(root, "merge-base", "--is-ancestor", a, b, absent=True) is not None


def _at_tip(root, target, paths):
    present = set()
    if paths:
        raw = _git(root, "ls-tree", "-r", "-z", "--name-only", target)
        if raw and not raw.endswith(b"\0"):
            raise ValueError("incomplete tree")
        present = paths.intersection(raw.decode(errors="surrogateescape").split("\0"))
    return present


def _check_blobs(root, places):
    """A raw diff can name a missing blob. Check their headers locally, without reading every file."""
    names = dict.fromkeys(oid for oid, _ in places)
    if names:
        checked = git_objects.git(root, "cat-file", "--batch-check=%(objectname) %(objecttype)",
                                  data="".join(oid + "\n" for oid in names).encode())
        if checked.returncode or checked.stdout != "".join(oid + " blob\n" for oid in names).encode():
            raise ValueError("incomplete local objects")


def _first(s, target, bases, hits):
    """The set of placements in a prefix only grows. Include everything each merge brought in."""
    spine = checkpoint.outgoing_commits(s, target, bases, first_parent=True)[::-1]
    low, high = 0, len(spine) - 1
    if not spine or spine[-1] != target:
        raise ValueError("incomplete first-parent history")
    while low < high:
        mid = (low + high) // 2
        if hits.intersection(checkpoint.placements(s, spine[mid], bases, strict=True)):
            high = mid
        else:
            low = mid + 1
    previous = spine[low - 1] if low else None
    if previous and not _ancestor(s.repo.REPO, bases[0], previous):
        previous = None
    return low, previous


def _compare(root, rows, selection):
    kind, target, develop, main, receipt = selection
    s = SimpleNamespace(repo=SimpleNamespace(REPO=root))
    if checkpoint.altered_view(s) or _git(root, "rev-parse", "--is-shallow-repository").strip() != b"false":
        raise Unavailable("Local history is incomplete or altered. A full checkout is required.")
    if _ancestor(root, target, develop) or (receipt and _ancestor(root, target, receipt)):
        return {"state": "covered", "commits": 0}, {}, None
    if not _ancestor(root, develop, target):
        raise Unavailable("The selection does not descend from local origin/develop. A checkpoint must move forward.")
    bases = [develop, main]
    commits = checkpoint.outgoing_commits(s, target, bases)
    if ((not commits and not _ancestor(root, target, main))
            or (commits and commits[0] != target) or any(not re.fullmatch(OID, c) for c in commits)):
        raise ValueError("incomplete local history")
    places = checkpoint.placements(s, target, bases, strict=True) if commits else []
    _check_blobs(root, places)

    def contents(records):
        for _, _, data in git_objects.blobs(root, [(oid, None) for oid, _ in records]):
            yield data

    details = explain(rows, places, contents)
    total = Details()
    for item in details.values():
        total.paths.update(item.paths)
        total.records.update(item.records)
        total.landing.update(item.landing)
    tip = _at_tip(root, target, {name for _, name in total.paths})
    hits = total.paths | total.records
    prior, candidate = _first(s, target, bases, hits) if hits else (None, None)
    affected = [r for r in rows if details[r["id"]].paths or details[r["id"]].records]
    sessions = {name for r in affected for name in r["sessions"]}
    counts = dict(total.counts(tip), sessions=len(sessions) if all(r["sessions"] for r in affected) else None)
    report = dict(state="blocked" if hits else "no hold found", commits=len(commits), earlier=prior,
                  candidate=bool(candidate), total=counts, byHold={key: d.counts(tip) for key, d in details.items()})
    return report, details, candidate


def _stamp():
    """A registration or edit during comparison invalidates it. Read the actual hold documents only once."""
    try:
        folders = [p for p in held.home().iterdir() if p.name.startswith("H")]
    except FileNotFoundError:
        return ()
    return tuple(sorted((p.name, st.st_ino, st.st_ctime_ns, st.st_size)
                        for p in folders for st in [(p / "hold.json").stat()]))


def _scope(selection, rows):
    return _digest([selection, [[r["id"], r["case"], r["state"], r["sessions"],
                                 (r["decided"] or {}).get("mayGo", [])] for r in rows]])


_COUNTS = {"paths", "versions", "atTip", "records", "recordVersions", "landing"}


def _valid(report, rows):
    """Treat a cache as untrusted input. In particular, never display arbitrary strings from it."""
    if report == {"state": "covered", "commits": 0}:
        return True
    def count(n):
        return type(n) is int and n >= 0

    return (set(report) == {"state", "commits", "earlier", "candidate", "total", "byHold"}
            and report["state"] in ("blocked", "no hold found") and count(report["commits"])
            and (report["earlier"] is None or count(report["earlier"])) and type(report["candidate"]) is bool
            and set(report["byHold"]) == {r["id"] for r in rows}
            and all(set(item) == _COUNTS and all(map(count, item.values())) for item in report["byHold"].values())
            and set(report["total"]) == _COUNTS | {"sessions"}
            and all(count(report["total"][k]) for k in _COUNTS)
            and (report["total"]["sessions"] is None or count(report["total"]["sessions"])))


def _saved(root, path, rows):
    try:
        cache = json.loads(path.read_bytes())
    except FileNotFoundError:
        return {"state": "not checked"}
    try:
        selection = _selection(root, None)
        observed = _date(cache["at"])
        if observed and cache["scope"] == _scope(selection, rows) and _valid(cache["counts"], rows):
            return dict(cache["counts"], at=observed, selection=selection[0], saved=True)
    except (KeyError, TypeError, ValueError, Unavailable):
        pass
    return {"state": "stale"}


def _read(root, *, compare=False, rev=None, private=None):
    try:
        stamp = _stamp()
        rows = held.holds(root)
        data = overview(rows)
    except (Problem, OSError, ValueError, KeyError, TypeError):
        raise Unavailable("Cannot read the held results. Landing, checkpoints and public uploads wait for a person to repair them.") from None
    path = held.home().parent / "hold-impact" / (_digest(held.repository(root)) + ".json")
    if not compare:
        try:
            data["checkpoint"] = _saved(root, path, rows)
        except Exception:
            data["checkpoint"] = {"state": "stale"}
        if stamp != _stamp():
            raise Unavailable("Holds changed during the read. Ask again.")
        return data

    if rev is not None and not rev.strip():
        raise Unavailable("Give a committed Git revision with --rev.")
    pins = _selection(root, rev)
    counts, details, candidate = _compare(root, rows, pins)
    if pins != _selection(root, rev) or stamp != _stamp():
        raise Unavailable("The selection or holds changed during comparison. Ask again.")
    observed = held.now()
    data["checkpoint"] = dict(counts, at=observed, selection=pins[0], saved=False)
    if private:
        row = next((r for r in rows if r["id"] == private.upper()), None)
        if not row:
            raise Unavailable("No such hold in this repository.")
        return row, details.get(row["id"], Details()), candidate, data["checkpoint"]
    if rev is None:
        try:
            atomic_write(path, json.dumps(dict(at=observed, scope=_scope(pins, rows), counts=counts)), private=True)
            data["checkpoint"]["saved"] = True
        except OSError:
            data["checkpoint"]["cacheUnavailable"] = True
    return data


def report(root, *, compare=False, rev=None):
    try:
        with git_objects.offline():
            return _read(root, compare=compare, rev=rev)
    except Unavailable:
        raise
    except Exception:
        # A Git error, damaged document or private store exception can name an input.
        raise Unavailable("Could not read the complete local comparison. Check the holds and local Git objects.") from None


def private_impact(root, ident):
    """Only the person's direct command reaches this. Never return these details to Factory."""
    if not held.person.at_terminal():
        raise held.Problem("only a person at their own terminal can do this")
    try:
        with git_objects.offline():
            row, details, candidate, report = _read(root, compare=True, private=ident)
    except Unavailable as error:
        raise held.Problem(str(error)) from None
    except Exception:
        raise held.Problem("Could not read the complete local comparison.") from None
    lines = (["Already covered by local tracking or a later checkpoint receipt."] if report["state"] == "covered" else
             [f"Local comparison of {report['commits']} outgoing commits. Full checkpoint still required."])
    for label, names in (("Held path", {name for _, name in details.paths}), ("Exception", details.allowed),
                         ("Related record", {name for _, name in details.records})):
        lines.extend(f"  {label}  {json.dumps(name)}" for name in sorted(names))
    if candidate:
        lines.append(f"Earlier candidate for a full check of all holds  {candidate}")
    lines.append("Check the participant list for missing reviewers, helpers and watchers.")
    return row, lines


def policy_inputs(root):
    """Read the same selection and outstanding public transfers before and after the private prompt."""
    if not held.person.at_terminal():
        raise held.Problem("only a person at their own terminal can do this")
    pins = pending = None
    with git_objects.offline():
        try:
            pins = _selection(root, None)
        except Exception:
            pass
        try:
            common = _git(root, "rev-parse", "--path-format=absolute", "--git-common-dir").decode().strip()
            path = Path(common) / "itl-writer-v1/events.sqlite"
            if path.is_file():
                with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
                    rows = db.execute("""SELECT e.id,e.payload FROM events e JOIN deliveries d ON e.id=d.event
                                         WHERE e.kind='PublicTransferRequested' AND d.consumer='public-transfer'
                                         AND d.state!='done' ORDER BY e.id""")
                    pending = tuple((ident, json.loads(data)["session"]) for ident, data in rows)
        except Exception:
            pass
    return pins, pending


def policy_effect(root, before, after):
    """A person's preview includes only records freed from *all* applicable holds."""
    pins, pending = policy_inputs(root)
    lines = []
    transfers = jobs = None
    if pending is None:
        lines.append("Outstanding public transfers unknown. No delivery was requested.")
    else:
        transfers = {key for key, sid in pending if held.upload_stops(before, sid) and not held.upload_stops(after, sid)}
        remaining = sum(bool(held.upload_stops(after, sid)) for _, sid in pending)
        lines.append(f"Outstanding public transfers  {len(pending)}. Newly permitted by holds  {len(transfers)}. Still held  {remaining}.")
    if pins is not None:
        try:
            def records(rows):
                _, details, _ = _compare(root, rows, pins)
                return {pair for d in details.values() for pair in d.records}
            with git_objects.offline():
                jobs = records(before) - records(after)
            lines.append(f"Job record versions released in the local outgoing range  {len(jobs)}")
            lines.extend("  " + json.dumps(name) for name in sorted({name for _, name in jobs}))
        except Exception:
            lines.append("Job record impact unknown. The complete local range could not be checked.")
    else:
        lines.append("Job record impact unknown. No eligible local selection.")
    def scope(rows):
        if any(r["state"] == held.WAITS for r in rows):
            return "all"
        return {s for r in rows if r["state"] == held.KEPT for s in r["sessions"]}
    return (scope(before), scope(after), transfers, jobs), lines
