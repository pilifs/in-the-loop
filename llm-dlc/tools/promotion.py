"""The release inventory: what a promotion of one commit of `develop` is expected to account for, and what holds it.

A promotion says of the commits between the remote's `main` (P) and a commit of `develop` (D) that their logs are
published or withdrawn, their originals are in the private archive, and a default run covers the tree. Until
2026-12-02 that was worked out during the promotion, from a candidate workspace and whatever workspaces still
stored the logs. This module works the same answer out from records that exist before anyone
promotes, and writes nothing a person did not ask for:

  the expected set   comes from Git alone: every commit of `ancestors(D) - ancestors(P)`, merge parents included,
                     with each `LLM-Trace` line it carries (every pair, two for one session included, and a
                     trailer from before logs were named by their hash marked as legacy) and each job whose
                     result it added. That is the denominator: a member with no receipt is open, and is named.
  the facts          are small immutable records, written once by the command that saw the thing happen and
                     never rewritten: a *binding* of each commit to its trailers and jobs when a checkpoint
                     publishes it (`record_bindings`), and a *publication* of each log when its upload is
                     verified from the served URL, or a withdrawal (`record_publication`), and what the rules
                     and the decisions in force made of a log not yet public (`record_decisions`). They are lines in this
                     machine's state folder (`facts/`), an index that can be rebuilt, and each batch is sealed
                     into the private archive, which is the copy that survives the machine. A correction is a
                     later record; the latest for a key stands.
  the inventory      (`itl-release-inventory/v2`) reconciles the two with the archive's custody receipts. Digests
                     are algorithm-qualified and whole (`sha256:<64 hex>`), every member has an explicit kind,
                     the expected counts are stated, and each member says whether its bytes are verified, are
                     recorded as absent (a disclosed gap, a withdrawal), or are only claimed by an older record
                     (`basis: inferred`, with what it was inferred from). The inventory of 2026-11
                     (`itl-promotion-inventory/v1`) abbreviated a trace's hash to 12 digits; it stays readable as
                     written, and `compare` resolves each of its prefixes only through a unique full trailer.

`sync.py release inventory --rev REV [--base P] [--of PROMOTION] [--json]` prints it, and with `--of` compares
it with what that promotion recorded: per commit, per job, per trace and per original, every difference named.
It is the shadow of the writer that moves `main`: it changes nothing.

The command boundary declares the services this workflow consumes in Services.
"""
from __future__ import annotations

from sync_interfaces import Services
from measure import perf

from functools import partial
import git_objects
import fcntl
import gzip
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import checkpoint
import promotion_records
from promotion_records import utc
from checkpoint import DEVELOP, MAIN, REMOTE, git, have, is_ancestor, jq, remote_ref

INVENTORY_SCHEMA = "itl-release-inventory/v2"
BINDING_SCHEMA = "itl-commit-binding/v1"
PUBLICATION_SCHEMA = "itl-publication/v1"
DECISION_SCHEMA = "itl-redaction-decision/v1"
RECEIPT_SCHEMA = "itl-release-receipt/v1"
STATE_SCHEMA = "itl-release/v1"
GATE_SCHEMA = "itl-release-gate/v1"
STAGE = "alpha"                       # Retained for existing tag names and receipt readers.
TAG_PREFIX = "promotion-alpha/"       # + the whole commit id: an annotated tag on the commit `main` became
TAG_MARK = "Receipt (itl-release-receipt/v1):"
TAG_KEPT = "refs/in-the-loop/release-tags/"   # + the commit: holds a tag object that has no name yet, so no `git gc` prunes it
RECEIPT_MAX = 64 << 10                # a tag's message apart from its list of withdrawn logs: the detail is the inventory
TAG_MAX = 4 << 20                     # the whole message: the withdrawn logs are listed one by one, however many
ID_RE = re.compile(r"\d{8}T\d{6}Z-[0-9a-f]{12}")
WRITER = "promotion.py/1"
VERIFIED, ABSENT, CLAIMED, OPEN = "verified", "recorded-absent", "claimed", "open"


def qualified(sha: str) -> str:
    return f"sha256:{sha}"


def canonical(doc) -> bytes:
    return (json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode()


# --------------------------------------------------------------------------- the facts

def facts_dir(s: Services) -> Path:
    return s.state.STATE / "facts"


def _append(s: Services, name: str, rows: list[dict]) -> None:
    if not rows:
        return
    path = facts_dir(s) / name
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with open(path, "ab+") as f:  # one write: lines of one batch stay together, whoever else appends
        # A line a kill cut short has no end: what follows starts on a line of its own, or it would be read as part
        # of that fragment and dropped with it.
        f.seek(0, os.SEEK_END)
        cut = False
        if f.tell():
            f.seek(-1, os.SEEK_END)
            cut = f.read(1) != b"\n"
        f.write((("\n" if cut else "") + "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows)).encode())


def _read(s: Services, name: str, *, required=False) -> list[dict]:
    try:
        lines = (facts_dir(s) / name).read_text().splitlines()
    except FileNotFoundError:
        return []
    except OSError:
        if required:
            raise
        return []
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except ValueError:
            continue  # a line cut short by a kill: the record was never whole, and its batch is in the archive
    return out


def _seal(s: Services, name: str, rows: list[dict], logical: str, source: dict | None = None) -> str | None:
    """The durable copy of a batch of facts: one ordinary occurrence in the private archive. None where capture is
    off, where this machine has no archive yet (a fact never starts one, as a checkpoint's receipt does not) or
    where it cannot be opened; the lines in the state folder are then the only copy, and say so. Facts kept
    somewhere other than this machine's state folder (a test points it at a folder of its own) go only into an
    archive that was named with them: on 2026-12-02 a test file run by hand, outside the runner that switches
    capture off, sealed 24 batches of made-up publications into this machine's archive."""
    try:
        import artifacts
        if artifacts.off() or not rows or not (artifacts.home() / "journal.sqlite").exists():
            return None
        machine = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "llm-traces"
        if Path(s.state.STATE) != machine and not os.environ.get("ITL_ORIGINALS_HOME"):
            return None
        folder = facts_dir(s) / "sealing"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{name}-{hashlib.sha256(canonical(rows)).hexdigest()[:16]}.json"
        path.write_bytes(canonical({"schema": "itl-release-facts/v1", "kind": name, "records": rows}))
        archive = artifacts.Archive()
        try:
            record = archive.capture(path, "release-facts", logical, source=source or {})
        finally:
            archive.close()
        path.unlink(missing_ok=True)
        artifacts.kick()
        return record["id"] if record else None
    except Exception:
        return None


def record_bindings(s: Services, commits: list[str], tip: str) -> int:
    """Bind each commit a checkpoint just published to the trace lines it carries and the jobs whose results it
    added: written after the commit exists and is immutable, from the commit itself. Returns how many were bound."""
    known = {b["commit"] for b in _read(s, "bindings.jsonl")}
    todo = [c for c in commits if c not in known]
    if not todo:
        return 0
    rows = []
    for c in commit_rows(s, todo):
        rows.append({"schema": BINDING_SCHEMA, "repository": repository(s), "commit": c["commit"], "tree": c["tree"],
                     "parents": c["parents"], "trailers": c["trailers"], "legacy_trailers": c["legacy_trailers"], "jobs": c["jobs"],
                     "basis": "recorded", "bound_at": utc(), "by": f"checkpoint {tip}", "host": socket.gethostname()})
    _append(s, "bindings.jsonl", rows)
    _seal(s, "bindings", rows, f"facts/bindings/{tip}.json", {"commit": tip})
    return len(rows)


def record_publication(s: Services, session: str, sha: str, disposition: str, **detail) -> dict:
    """One log's publication decision as it happened: `public` when its upload was verified from the served URL
    (`url`, `verified_how`), `withdrawn` with its reason and the restricted occurrence that holds the original
    (a log withheld before it was ever public included), `unpublished` when it was taken off the CDN with no
    withdrawal recorded, `resealed` when the log a commit names was sealed again before its upload and went out
    under another name (`as`: that log's digest, which has a `public` record of its own; `restored` and `marked`
    count what changed, sync.Uploader.sealed_again). The latest for a log stands, so one taken down is not read as
    public from the fact of its upload."""
    row = {"schema": PUBLICATION_SCHEMA, "session": session, "digest": qualified(sha), "disposition": disposition,
           "basis": "recorded", "at": utc(), "host": socket.gethostname(), "policy": {"redaction": s.state.REDACTION_POLICY}, **detail}
    _append(s, "publications.jsonl", [row])
    if disposition == "withdrawn":
        archive_follows(withdrawn={sha: str(detail.get("reason") or "withdrawn from publication")})
    return row


def archive_follows(withdrawn: dict[str, str] | None = None, refused=(), eligible=(), scanner: str = "") -> tuple[int, int]:
    """Have the private archive's ordinary class follow what was just recorded of these logs: one withdrawn from
    publication is closed to readers for good, one the rules refuse is closed until they pass it, and one they
    had closed and now pass is opened (artifacts.py close_log, reopen_log). Until 2026-12-03 a log sealed there
    stayed readable by any agent whatever became of it. Returns (closed, reopened). A machine with no archive
    journal, or with capture off, has nothing to follow; an archive that cannot be written says so and stops
    neither the withdrawal nor the check that asked."""
    if not (withdrawn or refused or eligible):
        return 0, 0
    try:
        import artifacts
        if artifacts.off() or not (artifacts.home() / "journal.sqlite").exists():
            return 0, 0
        archive = artifacts.Archive()
        try:
            closed = sum(archive.close_log(sha, "withdrawn", reason, "a withdrawal from publication") for sha, reason in sorted((withdrawn or {}).items()))
            more, reopened = archive.follow_decisions(refused, eligible, scanner)
            waiting = archive.marks_waiting()
        finally:
            archive.close()
        if (closed or more or reopened) and waiting:
            artifacts.kick()  # the marks are for readers elsewhere: the uploader publishes them
        return closed + more, reopened
    except Exception as e:
        print(f"warn: the private archive could not be told which logs are closed to readers ({type(e).__name__}: {e}); "
              "the next check tells it again", file=sys.stderr)
        return 0, 0


def record_decisions(s: Services, decided: dict[tuple[str, str], str], scanner: str) -> int:
    """What the rules and the decisions in force made of each log that is not public yet, when `check` read it:
    `eligible` (nothing found, or everything found is waived by a recorded decision), `needs-a-person` (something
    no rule removes and nobody has decided on) or `refused` (something the redactor would still change). One line
    when a log is first judged under a version of the rules, and one when its state changes: a decision arriving
    is a later record, never an edit. It authorizes nothing: a publication reads the detection and the decisions
    again when it happens (sync.Uploader). Returns how many lines were written."""
    if not decided:
        return 0
    latest = {(r.get("session"), r.get("digest"), r.get("scanner")): r.get("state") for r in _read(s, "decisions.jsonl")}
    now, host = utc(), socket.gethostname()
    rows = [{"schema": DECISION_SCHEMA, "session": sid, "digest": qualified(sha), "state": state, "scanner": scanner,
             "policy": {"redaction": s.state.REDACTION_POLICY}, "at": now, "host": host}
            for (sid, sha), state in sorted(decided.items()) if latest.get((sid, qualified(sha), scanner)) != state]
    _append(s, "decisions.jsonl", rows)
    refused = {sha for (_, sha), state in decided.items() if state == "refused"}
    archive_follows(refused=refused, eligible={sha for (_, sha), state in decided.items() if state == "eligible"} - refused, scanner=scanner)
    return len(rows)


def decision_lag(s: Services, days: float = 7) -> dict | None:
    """From a log's sealing to its first redaction decision, for the logs sealed in the last `days`, and what waits
    for a person now. A sealed log that was already public (this checkout's manifests give its URL) has nothing to
    decide and is not counted. None on a machine with no archive journal: nothing is sealed there."""
    try:
        import artifacts
        if artifacts.off() or not (artifacts.home() / "journal.sqlite").exists():
            return None
        archive = artifacts.Archive()
        try:
            sealed = {}
            for r in archive.rows(kind="trace-log"):
                name = str(r.get("logical") or "").rsplit("/", 1)[-1].split(".", 1)[0]
                if r.get("session") and len(name) == 64:
                    sealed.setdefault((r["session"], qualified(name)), r.get("captured_at"))
        finally:
            archive.close()
    except Exception:
        return None
    parse = lambda text: datetime.strptime(text[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
    since = datetime.now(timezone.utc).timestamp() - days * 86400
    first, latest = {}, {}
    for r in _read(s, "decisions.jsonl"):
        if r.get("schema") == DECISION_SCHEMA:
            key = (r["session"], r["digest"])
            first.setdefault(key, r)
            latest[key] = r
    try:
        manifests = s.traces.all_manifests()
    except Exception:
        manifests = {}
    public = {(sid, qualified(sha)) for sid, m in manifests.items() for sha, info in (m.get("logs") or {}).items()
              if isinstance(info, dict) and info.get("url")}
    # A sealed log counts when it was judged, or when it is a log of a session this checkout has and is not public
    # yet. One of a session no checkout knows waits for nobody: the two logs of a made-up session that a test run by
    # hand sealed into this machine's archive on 2026-12-02 would otherwise read "not judged yet" for good.
    sealed = {key: at for key, at in sealed.items() if key in first or (key[0] in manifests and key not in public)}
    took = []
    for key, at in sealed.items():
        if at and parse(at) >= since and key in first:
            took.append(max(0.0, parse(first[key]["at"]) - parse(at)))  # judged before a commit named it: no wait at all
    took.sort()
    pick = lambda q: round(took[min(len(took) - 1, int(q * len(took)))], 1) if took else None
    recent = [key for key, at in sealed.items() if at and parse(at) >= since]
    states: dict[str, int] = {}
    for key in recent:
        if key in public:
            continue  # published since: nothing of it waits now (it stayed in the tally under its last state)
        state = latest[key]["state"] if key in latest else "not judged yet"
        states[state] = states.get(state, 0) + 1
    return {"sealed": len(recent), "decided": len(took), "seal_to_decision_seconds_p50": pick(0.5),
            "seal_to_decision_seconds_p95": pick(0.95),
            "within_a_minute": round(sum(1 for x in took if x <= 60) / len(took), 3) if took else None, "now": states}


def seal_publications(s: Services, rows: list[dict]) -> str | None:
    return _seal(s, "publications", rows, f"facts/publications/{utc().replace(':', '')}.json")


_LAST_PUBLICATIONS = {}


def publications(s: Services) -> dict[tuple[str, str], dict]:
    """The recorded decision that stands for each (session, qualified digest): the latest, except that a withdrawal
    stands over whatever was recorded after it. A log that was withdrawn is never public again under the same
    digest (a corrected log has another), so an upload that was already under way when the log was withheld, or
    an `unpublish` with no reason afterwards, does not make it publishable again. The latest is the latest by its
    time, and by its place in the file within one second: a record restored from the archive (`restore_facts`) is
    written after records that are newer than it, and does not stand over them."""
    import trace_publication
    path = facts_dir(s) / "publications.jsonl"
    try:
        st = path.stat()
    except FileNotFoundError:
        return {}
    stamp = (path, st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
    if (cached := _LAST_PUBLICATIONS.get(stamp)) is not None:
        return cached
    # Stat on every check. Never retain a failed read as a negative withdrawal decision.
    rows = []
    for line in path.read_bytes().splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if row.get("schema") == PUBLICATION_SCHEMA:
            rows.append(row)
    current = trace_publication.publication_facts(rows)
    _LAST_PUBLICATIONS.clear()
    _LAST_PUBLICATIONS[stamp] = current
    return current


def bindings(s: Services) -> dict[str, dict]:
    return {r["commit"]: r for r in _read(s, "bindings.jsonl") if r.get("schema") == BINDING_SCHEMA}


# What `_seal` put in the archive, by kind: the fact file, the schema of a record, and what a record must hold to be read.
SEALED_FACTS = {"bindings": ("bindings.jsonl", BINDING_SCHEMA, ("commit", "tree", "parents", "trailers", "legacy_trailers", "jobs")),
                "publications": ("publications.jsonl", PUBLICATION_SCHEMA, ("session", "digest", "disposition", "at"))}


def sealed_facts(s) -> tuple[dict[str, list[dict]], dict]:
    """Every record in the batches of facts the private archive holds, by kind, each batch fetched and checked
    against its inventory byte for byte (artifacts.Reader), with what was seen on the way: the batches read, those
    not verified in the store yet (this machine sealed them and its own files hold their records), and those that
    could not be read, with why. The decisions `check` records are not among them: they are worked out again from
    the logs and the rules. Reads the archive as any agent may, and writes nothing but the reader's cache."""
    import artifacts
    found, seen = {kind: [] for kind in SEALED_FACTS}, {"batches": 0, "pending": 0, "unreadable": [], "store": None}
    journal = artifacts.Archive() if (artifacts.home() / "journal.sqlite").exists() else None
    scratch = Path(artifacts.cache_home()) / "facts-read" / f"{os.getpid()}"
    try:
        reader = artifacts.Reader(journal=journal)
        for doc in reader.find(kind="release-facts"):
            if (doc.get("custody") or {}).get("state") != "remote_verified":
                seen["pending"] += 1
                continue
            try:
                batch = json.loads(Path(reader.fetch(doc["id"], scratch / doc["id"], flat=True)["to"]).read_text())
            except (artifacts.Unavailable, artifacts.StoreError, OSError, ValueError) as e:
                seen["unreadable"].append(f"{doc['id']}: {e}")
                continue
            kind = batch.get("kind") if isinstance(batch, dict) and batch.get("schema") == "itl-release-facts/v1" else None
            if kind not in SEALED_FACTS or not isinstance(batch.get("records"), list):
                seen["unreadable"].append(f"{doc['id']}: not a batch of bindings or of publications")
                continue
            _, schema, needs = SEALED_FACTS[kind]
            found[kind] += [r for r in batch["records"] if isinstance(r, dict) and r.get("schema") == schema and all(k in r for k in needs)]
            seen["batches"] += 1
        seen["store"] = reader.remote_error
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
        if journal is not None:
            journal.close()
    return found, seen


def restore_facts(s: Services, write: bool) -> dict:
    """What the archive's sealed batches hold and this machine's fact files lack, and with `write` its addition to
    them: after the state folder was lost, or on a machine that takes a promotion over from another. A binding is
    added for a commit that has none here (it is a function of the commit, whoever bound it); a publication record
    when it is not here word for word. Records are only ever added, and `publications` reads them by their times, so
    an older record written after a newer one does not stand over it, and a withdrawal stands wherever it is.
    A record that a log is public or was taken down is added only for a session this checkout has a manifest of:
    one of a session it does not know says nothing here yet (its commits have not arrived, and a later run adds
    it), or never will (the 142 records of made-up sessions that a test run by hand sealed on 2026-12-02). A
    withdrawal is added whatever the session: a log can be withheld before any commit names it."""
    sealed, seen = sealed_facts(s)
    bound, here = set(bindings(s)), {canonical(r) for r in _read(s, "publications.jsonl")}
    known = set(s.traces.all_manifests())
    add: dict[str, list[dict]] = {"bindings": [], "publications": []}
    for r in sealed["bindings"]:
        if r["commit"] not in bound:
            bound.add(r["commit"])
            add["bindings"].append(r)
    unknown = set()
    for r in sorted(sealed["publications"], key=lambda r: str(r["at"])):
        if canonical(r) in here:
            continue
        if r["disposition"] != "withdrawn" and r["session"] not in known:
            unknown.add(canonical(r))
            continue
        here.add(canonical(r))
        add["publications"].append(r)
    seen["of_unknown_sessions"] = len(unknown)
    # All of what the archive holds, or nothing: a record that a log is public, restored without the take-down that
    # followed it in a batch that could not be read, or that this machine sealed and the store has not verified yet,
    # would make the log read as public. Until 2026-12-02 what was found was written whatever was missing.
    whole = not (seen["pending"] or seen["unreadable"] or seen["store"])
    if write and whole:
        for kind, rows in add.items():
            _append(s, SEALED_FACTS[kind][0], rows)
    return {**seen, "sealed": {kind: len(rows) for kind, rows in sealed.items()}, "lacking": {kind: len(rows) for kind, rows in add.items()},
            "withdrawals_lacking": sum(1 for r in add["publications"] if r["disposition"] == "withdrawn"), "written": write and whole,
            "whole": whole}


def repository(s: Services) -> str:
    """The remote's address without anything a URL can carry of an account: host and path."""
    r = git(s, "remote", "get-url", REMOTE)
    url = r.stdout.decode().strip() if r.returncode == 0 else ""
    if "://" in url:
        url = url.split("://", 1)[1].rsplit("@", 1)[-1]
    elif "@" in url and ":" in url:
        url = url.split("@", 1)[1].replace(":", "/", 1)
    else:
        url = Path(url).name  # a folder on this machine: its name, never the path that leads to it
    return url.removesuffix(".git") or "unknown"


# --------------------------------------------------------------------------- the expected set

def commit_rows(s: Services, commits: list[str]) -> list[dict]:
    """Each commit named, from Git: tree, parents, every trace line (digest-qualified; a line with no digest apart)
    and the jobs whose result it added."""
    out = []
    for at in range(0, len(commits), 500):
        page = commits[at:at + 500]
        # As promotion_records.frozen reads them: a merge lists no file of its own, since what it brought in is its parents'.
        r = git(s, "log", "--no-walk=unsorted", "--format=%x01%H%x00%T%x00%P%x00%B%x00", "--name-only", "--no-renames",
                "--stdin", data="\n".join(page).encode() + b"\n", timeout=600)
        if r.returncode:
            raise RuntimeError(f"git log: {r.stderr.decode(errors='replace').strip()[:300]}")
        for entry in r.stdout.decode(errors="replace").split("\x01")[1:]:
            sha, tree, parents, message, names = entry.split("\0", 4)
            jobs = sorted({found[0] for path in names.split() if (found := promotion_records.layout.result_id_of(path)) and found[1] == "result.json"})
            pairs = s.repo.TRAILER_RE.findall(message)
            out.append({"commit": sha, "tree": tree, "parents": parents.split(), "summary": message.strip().split("\n", 1)[0],
                        "trailers": [[sid, qualified(digest)] for sid, digest in pairs if digest],
                        "legacy_trailers": [sid for sid, digest in pairs if not digest], "jobs": jobs})
    return out


def frozen_range(s: Services, base: str, head: str) -> list[str]:
    r = git(s, "rev-list", head, "--not", base, timeout=600)
    if r.returncode:
        raise RuntimeError(f"git rev-list: {r.stderr.decode(errors='replace').strip()[:300]}")
    return r.stdout.decode().split()


# --------------------------------------------------------------------------- the inventory

LISTED = ("subagent-log", "session-log")  # the logs a session's manifest lists and no trace line names


def changed_manifests(s: Services, base: str, head: str) -> set[str]:
    """The sessions whose manifest differs between the two commits' trees."""
    r = git(s, "diff", "--name-only", "--no-renames", base, head, "--", s.traces.TRACES.relative_to(s.repo.REPO).as_posix() + "/", timeout=600)
    if r.returncode:
        raise RuntimeError(f"git diff: {r.stderr.decode(errors='replace').strip()[:300]}")
    return {parts[-2] for line in r.stdout.decode(errors="replace").splitlines() if (parts := line.split("/"))[-1] == "manifest.json" and len(parts) >= 2}


def manifests_in(s: Services, rev: str, sessions) -> tuple[dict[str, dict], list[str]]:
    """(the manifests of these sessions as the commit holds them, the sessions whose manifest there is no JSON
    object). A checkpoint does not parse a manifest, so a damaged one can be on `develop`: it is named, and never
    ends the command (until 2026-12-02 one damaged manifest anywhere in the tree ended every dry run and promotion
    with a traceback)."""
    files = s.repo.tree_files([(rev, f"{s.traces.TRACES.relative_to(s.repo.REPO).as_posix()}/{sid}/manifest.json") for sid in sessions])
    out, unreadable = {}, []
    for (_, path), raw in files.items():
        if raw is None:
            continue
        sid = path.split("/")[-2]
        try:
            doc = json.loads(raw)
        except ValueError:
            doc = None
        if isinstance(doc, dict):
            out[sid] = doc
        else:
            unreadable.append(sid)
    return out, sorted(unreadable)


def named_how(t: dict) -> str:
    """How a log comes to be a promotion's to publish: by a commit's trace line, or by its session's manifest."""
    if t["kind"] == "subagent-log":
        return "its session's manifest lists it as a subagent's log"
    if t["kind"] == "session-log":
        return "its session's manifest names it as the session's current log"
    return f"commit {t['first_commit'][:12]} names it"


def inventory(s: Services, base: str, head: str, manifests_at: str | None = None, archive: bool = True, test=..., *, settle=False) -> dict:
    """The release inventory of `ancestors(head) - ancestors(base)`. `manifests_at` is the commit whose tree's
    session manifests are read for what older records claim (a log's URL, a withdrawal): the frozen commit itself,
    or for a promotion that already landed the record commit it put on top. `test` is the passed default run that
    covers the tree, when the caller knows it (None: none yet); otherwise it is looked up, which compares the tree
    with every run on record when none covers it."""
    commits = promotion_records.frozen(s, base, head)
    shas = [c["commit"] for c in commits]
    rows = {c["commit"]: c for c in commit_rows(s, shas)}
    bound, published = bindings(s), publications(s)
    sessions = {sid for c in rows.values() for sid, _ in c["trailers"]} | {sid for c in rows.values() for sid in c["legacy_trailers"]}
    # The range's sessions: those a trace line of it names, and those whose manifest it changed (a commit writes down
    # every session lately at work, whoever made it). Both are read from Git, so what a promotion must account for
    # is the same before and after it publishes.
    manifests, unreadable = manifests_in(s, manifests_at or head, sorted(sessions | changed_manifests(s, base, head)))
    members, snapshots, open_items = [], {}, []
    for c in commits:
        row = rows[c["commit"]]
        members.append({"kind": "commit", "commit": c["commit"], "change": c["change"], "summary": c["summary"], "merge": c["merge"],
                        "parents": row["parents"], "trailers": row["trailers"], "legacy_trailers": row["legacy_trailers"], "jobs": row["jobs"],
                        "binding": {"basis": "recorded", "by": bound[c["commit"]]["by"], "at": bound[c["commit"]]["bound_at"]}
                        if c["commit"] in bound else {"basis": "inferred", "from": "the commit's message and tree, read at inventory time"}})
        for sid, digest in row["trailers"]:
            snapshots.setdefault((sid, digest), []).append(c["commit"])
    # The logs no trace line names, which a session's manifest lists and which are published with it, as `sync.py
    # upload` and so the earlier writer always published them: each subagent's log (`subagents[].log`) and the
    # session's current log (`log`: a session that wrote on after its last commit, or made none and was written down
    # by someone else's). Until 2026-12-02 this inventory was of the trace lines alone, and a promotion by this
    # writer would have left them unpublished: subagents' logs were added that day, with a rule that asked whether a
    # log was already public, so that one this promotion published was no longer a member when its inventory was
    # sealed, and the current logs were added after an independent review found both. Expected: those the manifests
    # of the range's sessions list.
    last_of = {sid: c["commit"] for c in reversed(commits) for sid, _ in rows[c["commit"]]["trailers"]}  # the newest commit of each session
    listed: dict[tuple[str, str], str] = {}
    for sid, m in sorted(manifests.items()):
        subs = m.get("subagents") if isinstance(m.get("subagents"), list) else []
        named = [(sub["log"].get("sha256"), "subagent-log") for sub in subs if isinstance(sub, dict) and isinstance(sub.get("log"), dict)]
        if isinstance(m.get("log"), dict):
            named.append((m["log"].get("sha256"), "session-log"))
        for sha, kind in named:
            if isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha) and (sid, qualified(sha)) not in snapshots:
                listed.setdefault((sid, qualified(sha)), kind)
    open_items += [f"manifest {sid}: the session's manifest in the tree is not a JSON object, and the logs it lists cannot be accounted for"
                   for sid in unreadable]
    tagged = released(s)  # a withdrawal an earlier promotion's tag records stands here too, on a machine that has no fact of it
    traces = []
    for (sid, digest), named_by in [*snapshots.items(), *((key, [last_of.get(key[0], head)]) for key in listed)]:
        sha = digest.split(":", 1)[1]
        logs = (manifests.get(sid) or {}).get("logs")
        info = logs.get(sha) if isinstance(logs, dict) and isinstance(logs.get(sha), dict) else None
        fact = published.get((sid, digest))
        of_subagent = (sid, digest) in listed
        row = {"kind": listed.get((sid, digest), "trace-snapshot"), "session": sid, "digest": digest,
               "commits": 0 if of_subagent else len(named_by), "first_commit": named_by[-1],
               "binding": "listed" if info is not None or of_subagent else ("no manifest of its session in the tree" if sid not in manifests
                                                                              else "its session's manifest does not list it")}
        # A withdrawal on record anywhere stands over a publication: this machine may hold the fact of an upload
        # that another machine's withdrawal, landed in the tree, came after.
        # A log sealed again before its upload is public under the name it was given then: the fact of it, a release
        # tag's receipt or the tree's manifest says which, and that log's own publication is the evidence.
        again = (fact.get("as") if fact and fact["disposition"] == "resealed" else None) or (tagged.get((sid, sha)) or {}).get("as") \
            or (qualified(info["resealed"]) if info and isinstance(info.get("resealed"), str) else None)
        again = again if isinstance(again, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", again) else None
        other = published.get((sid, again)) if again else None
        other_info = logs.get(again.split(":", 1)[1]) if again and isinstance(logs, dict) else None
        other_info = other_info if isinstance(other_info, dict) else None
        if fact and fact["disposition"] == "withdrawn":
            row.update(disposition="withdrawn", bytes=ABSENT, evidence={"basis": fact.get("basis", "recorded"), "kind": "publication", "at": fact["at"],
                                                                         "reason": fact.get("reason"), "occurrence": fact.get("occurrence")})
        elif info and info.get("withdrawn"):
            row.update(disposition="withdrawn", bytes=ABSENT, evidence={"basis": "inferred", "from": "the session's manifest in the tree",
                                                                         "reason": info["withdrawn"], "occurrence": info.get("withheldOccurrence")})
        elif (tagged.get((sid, sha)) or {}).get("disposition") == "withdrawn":
            row.update(disposition="withdrawn", bytes=ABSENT, evidence={"basis": "recorded", "kind": "release tag", "tag": tagged[sid, sha]["tag"]})
        elif fact and fact["disposition"] == "public":
            row.update(disposition="public", bytes=VERIFIED, url=fact.get("url"),
                       evidence={"basis": "recorded", "kind": "publication", "at": fact["at"], "how": fact.get("verified_how")})
        elif again and ((other and other["disposition"] == "withdrawn") or (other_info and other_info.get("withdrawn"))
                        or (tagged.get((sid, again.split(":", 1)[1])) or {}).get("disposition") == "withdrawn"):
            # The log this one was sealed again as was withdrawn: sealed again, this one would be that log, so the
            # withdrawal stands for it and nothing publishes it a second time (an independent review, 2026-12-04).
            row.update(disposition="withdrawn", bytes=ABSENT,
                       evidence={"basis": "recorded" if other and other["disposition"] == "withdrawn" else "inferred",
                                 "of": f"the log this one was sealed again as before its upload ({again}), which was withdrawn",
                                 "reason": (other or {}).get("reason") or (other_info or {}).get("withdrawn"),
                                 "occurrence": (other or {}).get("occurrence") or (other_info or {}).get("withheldOccurrence")})
        elif other and other["disposition"] == "public":
            row.update(disposition="public", bytes=VERIFIED, url=other.get("url"), resealed=again,
                       evidence={"basis": "recorded", "kind": "publication", "at": other["at"], "how": other.get("verified_how"),
                                 "of": "the log this one was sealed again as before its upload; this one is in the private archive"})
        elif again and not other and (tagged.get((sid, again.split(":", 1)[1])) or {}).get("disposition") == "public":
            row.update(disposition="public", bytes=CLAIMED, url=s.traces.log_url(sid, again.split(":", 1)[1]), resealed=again,
                       evidence={"basis": "recorded", "kind": "release tag", "tag": tagged[sid, again.split(":", 1)[1]]["tag"],
                                 "of": "the log this one was sealed again as before its upload"})
        elif again and not other and other_info and other_info.get("url"):
            row.update(disposition="public", bytes=CLAIMED, url=other_info["url"], resealed=again,
                       evidence={"basis": "inferred", "from": "the session's manifest in the tree, which names the log this one was "
                                                               "sealed again as and that log's URL"})
        elif fact and fact["disposition"] == "resealed":  # sealed again, and that log is not public (any more): to publish again
            row.update(disposition="pending", bytes=OPEN, evidence={"basis": "recorded", "kind": "publication", "at": fact["at"], "state": "resealed"})
            open_items.append(f"trace {sid}/{sha}: sealed again before an upload as {again or 'another log'}, which is not on record as public")
        elif fact:  # taken off the CDN since, with no withdrawal: whatever a manifest still claims, it is to publish again or to withdraw
            row.update(disposition="pending", bytes=OPEN, evidence={"basis": "recorded", "kind": "publication", "at": fact["at"],
                                                                     "state": fact["disposition"]})
            open_items.append(f"trace {sid}/{sha}: taken off the CDN on {fact['at']} with no reason recorded, and neither published again "
                              f"(`sync.py upload`) nor withdrawn (`sync.py unpublish {sid} {sha} --reason ...`): a promotion does not put "
                              "back what a person took down")
        elif info and info.get("url"):
            row.update(disposition="public", bytes=CLAIMED, url=info["url"],
                       evidence={"basis": "inferred", "from": "the URL in the session's manifest in the tree: an earlier promotion verified "
                                                               "it when it was uploaded, and no receipt of that was kept"})
        else:
            row.update(disposition="pending", bytes=OPEN, evidence=None)
            open_items.append(f"trace {sid}/{sha}: " + ("a subagent's log its session's manifest lists, published nowhere on record" if row["kind"] == "subagent-log"
                                                         else "its session's current log, which the manifest names and no trace line does, published nowhere on record"
                                                         if row["kind"] == "session-log"
                                                         else "named by a commit and published nowhere on record" if info is not None
                                                         else f"the binding is missing ({row['binding']})"))
        # a clone reads this log's address from the manifest: the receipt need not list it
        row["url_in_tree"] = bool(info and info.get("url")) or bool(row.get("resealed") and info and info.get("resealed") and other_info and other_info.get("url"))
        traces.append(row)
    legacy = [{"kind": "legacy-trailer", "session": sid, "commit": c["commit"]} for c in rows.values() for sid in c["legacy_trailers"]]
    from factory.landing.writer_workspace import configured
    strict = archive and manifests_at is None and configured(s.repo.REPO) is not None
    orig = promotion_records.originals(s, commits, head, settle=settle, traces=traces if strict else None) if archive else {
        "jobs": 0, "by_kind": {}, "occurrences": [], "unverified": [], "gaps": [], "note": "not asked"}
    originals = [{"kind": "original", "occurrence": o["id"], "of": o["kind"], "job": o["job"], "session": o["session"], "access": o["access"],
                   "custody": o["state"], "bytes": VERIFIED if o["state"] == "remote_verified" else
                   ABSENT if o["state"] == "missing_input" and (not strict or "absence" in o) else OPEN,
                   **{field: o[field] for field in ("absence", "absenceReceipt") if field in o}}
                 for o in orig["occurrences"]]
    gaps = [{"kind": "job-gap", "job": job, "bytes": ABSENT,
             "why": "no original in the archive: collected before capture began, or on a machine whose archive this one cannot see"} for job in orig["gaps"]]
    open_items += [f"original {u}" for u in orig["unverified"]]
    if strict:
        open_items += [f"original job {g['job']} has no archive receipt" for g in gaps]
        if orig.get("note"):
            open_items.append("original archive unavailable")
    tree = promotion_records.tree_of(s, head)
    if test is ...:
        test = promotion_records.covering(s, tree)
    decisions = s.decisions.decision_problems(head)
    open_items += [f"decision {d}" for d in decisions]
    doc = {
        "schema": INVENTORY_SCHEMA, "repository": repository(s), "base": base, "frozen": head, "tree": tree, "built_at": utc(),
        "expected": {"commits": len(commits), "merges": sum(c["merge"] for c in commits), "trace_snapshots": len(snapshots),
                     "subagent_logs": sum(1 for kind in listed.values() if kind == "subagent-log"),
                     "session_logs": sum(1 for kind in listed.values() if kind == "session-log"),
                     "trailers": sum(len(r["trailers"]) for r in rows.values()), "legacy_trailers": len(legacy),
                     "jobs": len({j for r in rows.values() for j in r["jobs"]}), "sessions": len(sessions)},
        "held": {"traces": _count(traces, "disposition"), "trace_bytes": _count(traces, "bytes"), "originals": _count(originals, "bytes"),
                 "originals_by_kind": orig["by_kind"], "job_gaps": len(gaps), "bindings": _count([m["binding"] for m in members], "basis")},
        "test": {"covering_run": test, "tree": tree}, "policy": {"redaction": s.state.REDACTION_POLICY, "decisions_open": len(decisions)},
        "archive_note": orig.get("note"), "open": open_items, "closed": not open_items and test is not None,
        "members": {"commits": members, "traces": traces, "legacy_trailers": legacy, "originals": originals, "job_gaps": gaps},
    }
    return digested(doc)


def digested(doc: dict) -> dict:
    """The inventory with its digest: of everything it says but when it was built."""
    doc["digest"] = qualified(hashlib.sha256(canonical({k: v for k, v in doc.items() if k not in ("built_at", "digest")})).hexdigest())
    return doc


def tested(doc: dict, record: dict | None) -> dict:
    """The inventory with the default run that covers its tree written in, once the gate has found or made one."""
    doc["test"] = {"covering_run": record, "tree": doc["tree"]}
    doc["closed"] = not doc["open"] and record is not None
    return digested(doc)


def _count(rows: list[dict], key: str) -> dict:
    out: dict = {}
    for r in rows:
        out[r[key]] = out.get(r[key], 0) + 1
    return dict(sorted(out.items()))


# --------------------------------------------------------------------------- the writer

# What decides whether a commit may become `main`: named in the review view when the range itself changes one.
GATE_TOOLS = ("lib/tools/test_costs.py", "lib/tools/default_run.py", "lib/tools/cost_tier.py",
              "build/checks/test_costs.py", "build/checks/default_run.py", "build/checks/cost_tier.py",
              "llm-dlc/tools/redaction_rules.py",
              "llm-dlc/tools/redactor.py", "llm-dlc/tools/checkpoint.py", "llm-dlc/tools/promotion.py")


class Blocked(promotion_records.Blocked):
    """The release cannot go on, and why. `main` and every tag are where they were."""


def releases(s: Services) -> Path:
    return s.state.STATE / "releases"


def tag_name(commit: str) -> str:
    return TAG_PREFIX + commit


def state_path(s: Services, base: str, head: str) -> Path:
    return releases(s) / f"{base[:12]}-{head[:12]}.json"


def save(s: Services, path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    s.state.atomic_write(path, json.dumps(state, indent=1) + "\n")


def _load(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def observed(s: Services, tag: str) -> dict:
    """What the remote holds now, asked of the remote: `main`, `develop`, and the tag with the commit it points at."""
    r = git(s, "ls-remote", REMOTE, f"refs/heads/{MAIN}", f"refs/heads/{DEVELOP}", f"refs/tags/{tag}", f"refs/tags/{tag}^{{}}", timeout=60)
    if r.returncode:
        raise RuntimeError(f"cannot read {REMOTE}: {r.stderr.decode(errors='replace').strip()[:300]}")
    refs = {ref: sha for sha, _, ref in (line.partition("\t") for line in r.stdout.decode().splitlines())}
    return {"main": refs.get(f"refs/heads/{MAIN}"), "develop": refs.get(f"refs/heads/{DEVELOP}"),
            "tag": refs.get(f"refs/tags/{tag}"), "tag_commit": refs.get(f"refs/tags/{tag}^{{}}") or refs.get(f"refs/tags/{tag}")}


def log_source(s: Services, sid: str, sha: str, folder: Path, locations=None, *, strict_archive=False) -> tuple[Path | None, str]:
    """(file, where it came from) for the bytes of a log a release is about to publish, with no workspace changed:
    the asking checkout's own copy, then the private archive by the digest alone (this machine's spool, then the
    store), then another workspace of this machine, which is recovery and is said to be. Each is used only when
    it holds the content of its name: the uploader checks the bytes it is about to send."""
    own = s.traces.log_path(sid, sha)
    if own.exists():
        return own, "this checkout"
    dest = folder / "logs" / sid / f"{sha}.jsonl.gz"
    if dest.exists():
        return dest, "the private archive"
    try:
        import artifacts
        options = {"strict": True} if strict_archive else {}
        if not artifacts.off() and (how := artifacts.log_from_archive(sha, dest, **options)):
            return dest, f"the private archive ({how})"
    except Exception:
        if strict_archive:
            raise
    if locations is not None:
        for root in locations.holders(sid, sha)[1]:
            return Path(root) / locations.trace_dir / sid / "logs" / f"{sha}.jsonl.gz", f"another workspace, as recovery ({root})"
    return None, "nowhere"


def log_at_hand(s: Services, sid: str, sha: str, folder: Path, locations) -> bool:
    """Whether log_source would find the bytes, asked without placing or fetching anything: a dry run writes nothing.
    The store is taken at the journal's word that the object was verified there."""
    if s.traces.log_path(sid, sha).exists() or (folder / "logs" / sid / f"{sha}.jsonl.gz").exists():
        return True
    try:
        import artifacts
        if not artifacts.off() and (artifacts.home() / "journal.sqlite").exists():
            if any(p.is_file() for p in artifacts.ordinary_log_paths(sha)):
                return True
            if sha in locations.verified_objects():
                return True
    except Exception:
        pass
    return bool(locations.holders(sid, sha)[1])


def withheld_here(s, doc: dict, locations) -> dict[tuple[str, str], dict]:
    """The logs still to publish that a session's manifest in a workspace of this machine marks as withdrawn: a
    decision someone took that neither a commit of the range nor a recorded fact says. `review withhold` and
    `delegate withhold` record the fact since 2026-12-02; before, the mark was in the workspace's manifest alone,
    and a promotion, which reads the commit and never a working copy, would have published the log. (session, log)
    -> the reason, the restricted occurrence that holds the log, and the workspace."""
    pending = {(t["session"], t["digest"].split(":", 1)[1]) for t in doc["members"]["traces"] if t["disposition"] == "pending"}
    out: dict[tuple[str, str], dict] = {}
    for sid in sorted({sid for sid, _ in pending}):
        for root in locations.roots:
            m = promotion_records.read_json(Path(root) / locations.trace_dir / sid / "manifest.json")
            logs = m.get("logs") if isinstance(m, dict) else None
            for sha, info in (logs.items() if isinstance(logs, dict) else []):
                if (sid, sha) in pending and (sid, sha) not in out and isinstance(info, dict) and info.get("withdrawn"):
                    out[sid, sha] = {"reason": str(info["withdrawn"]), "occurrence": info.get("withheldOccurrence"), "where": str(root)}
    return out


def record_withheld(s: Services, state: dict, marks: dict[tuple[str, str], dict]) -> int:
    """Each of those marks as a fact, said to be inferred and from where: the log is then withdrawn for the inventory,
    the receipt and every reader, and is never sent."""
    rows = [record_publication(s, sid, sha, "withdrawn", reason=mark["reason"], occurrence=mark["occurrence"], basis="inferred",
                               inferred_from=f"the session's manifest in the workspace {Path(mark['where']).name}", by=f"release {state['id']}")
            for (sid, sha), mark in sorted(marks.items())]
    seal_publications(s, rows)
    return len(rows)


def publish_pending(s: Services, state: dict, doc: dict, folder: Path) -> dict:
    """Publish each log the frozen commits name that is on record nowhere as public or withdrawn: the bytes already
    sealed, read under the rules and the decisions as they are now (from the detection store when these bytes were
    scanned under these rules), put where nothing is written over and verified from the served URL, through the
    host's transfer budget. Each publication is recorded as a fact when it is verified, so a release that stops
    after this has nothing to do again. No workspace is changed: no log is adopted, no manifest rewritten."""
    work = {"to_publish": 0, "published": 0, "scans": 0, "from": {}}
    # Not a log a person took off the CDN: that one stays open in the inventory until a person publishes or withdraws it.
    pending = [t for t in doc["members"]["traces"] if t["disposition"] == "pending" and (t.get("evidence") or {}).get("state") != "unpublished"]
    if not pending:
        return work
    work["to_publish"] = len(pending)
    locations, paths, missing = promotion_records.WorkspaceLogs(s), {}, []
    for t in pending:
        sid, sha = t["session"], t["digest"].split(":", 1)[1]
        path, where = log_source(s, sid, sha, folder, locations)
        if path is None:
            missing.append(f"trace {sid}/{sha}: {named_how(t)}, and its bytes are in no workspace of this machine, not in "
                           f"the archive's spool and not in its store. Whoever ran session {sid[:8]} seals it again (`sync.py sync {sid}` "
                           "in a checkout that has its transcript, then a commit), or it is withdrawn with `sync.py unpublish --reason`"
                           + (": a snapshot of a subagent that has written on since may not be made again" if t["kind"] == "subagent-log" else ""))
        else:
            paths[sid, sha] = path
            work["from"][where.split(" (")[0]] = work["from"].get(where.split(" (")[0], 0) + 1
    if missing:
        raise Blocked(f"{len(missing)} log(s) of the frozen commits cannot be published:\n  " + "\n  ".join(missing[:50]))
    try:
        redact = s.state.Redactor(at=state["commit"])  # the decisions the promoted commit holds, whichever checkout asks
    except RuntimeError as e:
        raise Blocked(f"the redaction decisions of {state['commit'][:12]} could not be read ({e}): nothing was published")
    # The caches of the state folder as it is now (a test points it elsewhere), with the machine's detection store.
    full = s.state.full_audit([])  # `LLM_TRACES_FULL=1`: nothing kept is trusted, here as in `check` and `upload`, and every log is read
    scans, checks = (s.state.ScanCache(redact, s.state.STATE / s.state.SCAN_CACHE.name, trusted=not full),
                     s.state.CheckCache(redact, s.state.STATE / s.state.CHECK_CACHE.name, trusted=not full))
    jobs, puts = s.traces.upload_jobs()
    def place(sid: str, data: bytes) -> Path:
        """Where a log sealed again before its upload is kept: beside what the release took from the archive, in no workspace."""
        dest = folder / "logs" / sid / f"{hashlib.sha256(data).hexdigest()}.jsonl.gz"
        if not dest.exists():
            s.state.atomic_write(dest, gzip.compress(data, compresslevel=s.traces.GZIP_LEVEL, mtime=0))
        return dest

    uploader = s.traces.Uploader(redact, scans, checks, s.traces.UploadRecord(s.state.STATE / s.traces.UPLOADS.name), puts, where=lambda sid, sha: paths[sid, sha], place=place)
    before, facts, failed = perf.counters.get("scan texts", 0), [], []
    from concurrent.futures import ThreadPoolExecutor, as_completed
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        running = {pool.submit(uploader, sid, sha): (sid, sha) for sid, sha in paths}
        for done in as_completed(running):
            sid, sha = running[done]
            try:
                url = done.result()
            except Exception as e:
                failed.append(f"trace {sid}/{sha}: {e}")
                continue
            if (sid, sha) in s.traces.withdrawn_logs():
                # Withheld while its upload was under way: the withdrawal stands, and what is on the CDN is to take down.
                failed.append(f"trace {sid}/{sha}: it was withdrawn while it was being uploaded, and is on the CDN at {url}. "
                              f"`sync.py unpublish {sid} {sha} --reason ...` takes it down")
                continue
            if again := uploader.resealed.get((sid, sha)):  # what went out is the log this one was sealed again as
                facts.append(record_publication(s, sid, sha, "resealed", **{"as": qualified(again["sha256"])}, restored=again["restored"],
                                                marked=again["marked"], by=f"release {state['id']}"))
                work["resealed"] = work.get("resealed", 0) + 1
                sha = again["sha256"]
            facts.append(record_publication(s, sid, sha, "public", url=url, verified_how="read back through the CDN and hashed",
                                            by=f"release {state['id']}"))
    s.state.save_previewed(scans, checks)
    seal_publications(s, facts)
    work["published"] = len({(r["session"], r["digest"]) for r in facts if r["disposition"] == "public"})
    work["scans"] = int(perf.counters.get("scan texts", 0) - before)
    if failed:
        raise Blocked(f"{len(failed)} log(s) could not be published; what was verified is recorded, and the same command goes on from "
                      "there:\n  " + "\n  ".join(failed[:50]))
    return work


def tests_checkout(s: Services, head: str) -> Path:
    """The promotions' own workspace (the jj workspace named `promote`), with its working copy on the frozen commit: where the
    default run is made when no passed run covers the tree. It holds no one's work."""
    root = promotion_records.candidate_workspace(s, head)
    run = lambda *a: subprocess.run([s.repo.JJ, "--quiet", *a], cwd=root, capture_output=True, text=True, timeout=1800)
    if "stale" in (run("status").stderr or ""):
        subprocess.run([sys.executable, str(root / "llm-dlc" / "tools" / "unstale.py")], cwd=root, capture_output=True, timeout=600)
    changed = run("diff", "--name-only").stdout.splitlines()
    if foreign := [p for p in changed if not promotion_records.is_record(p)]:
        raise Blocked(f"the workspace {root} holds changes no promotion makes ({', '.join(foreign[:5])}): it is for promotions only, "
                      "and they are left as they are")
    parent = run("log", "--no-graph", "-r", "@-", "-T", 'commit_id ++ "\n"').stdout.split()
    if parent != [head] or changed:
        at = run("log", "--no-graph", "-r", "@", "-T", "change_id").stdout.strip()
        if run("new", head).returncode:
            raise Blocked(f"the workspace {root} could not be moved to {head[:12]}")
        if changed and at:
            run("abandon", at)  # generated files of an interrupted promotion of another commit
    return root


def run_default(s: Services, head: str, log: Path) -> int:
    """The default run on the frozen commit's tree, in the promotions' workspace and a memory cap of its own. A run
    that passes records the tree it tested (lib/tools/default_run.py), which is what the gate then reads."""
    root = tests_checkout(s, head)
    argv = [sys.executable, str(root / "lib" / "tools" / "test_costs.py"), "run", "--rust-jobs", "2"]
    if shutil.which("systemd-run"):
        argv = ["systemd-run", "--user", "--scope", "-q", "-p", "MemoryMax=8G", "-p", "MemorySwapMax=0", *argv]
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "wb") as out:
        proc = subprocess.Popen(argv, cwd=root, env={**os.environ,"ITL_TEST_CONTEXT":"promotion"}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        for line in proc.stdout:
            sys.stdout.buffer.write(line)
            sys.stdout.buffer.flush()
            out.write(line)
        return proc.wait()


def gate(s: Services, state: dict, folder: Path, skipped: str | None) -> dict:
    """A passed default run must cover the frozen commit's tree: one already recorded, or one run now. The old
    writer's gate, on the tree that `main` will be: there is no generated commit whose tree it could be instead."""
    began = time.monotonic()
    tree = state["tree"]
    record, ran, exit_code = promotion_records.covering(s, tree), False, None
    if record is None and skipped is None:
        if ids := promotion_records.test_investigations(s, tree):
            raise Blocked("investigate the original test inputs before promotion: " + ", ".join(ids))
        print(f"no passed default run covers tree {tree[:12]}: running it in the promotions' workspace", flush=True)
        ran, exit_code = True, run_default(s, state["commit"], folder / "gate" / "default-run.log")
        record = promotion_records.covering(s, tree)
        if record is None and (ids := promotion_records.test_investigations(s, tree)):
            raise Blocked("default tests require investigation against the original input: " + ", ".join(ids))
    passed = record is not None or skipped is not None
    doc = {"schema": GATE_SCHEMA, "release": state["id"], "commit": state["commit"], "tree": tree, "passed": passed,
           "covering_run": record, "coveringReceiptHit": record is not None and not ran,
           "waitSeconds": round(time.monotonic()-began,3), "ran_here": ran, "exit": exit_code, "skipped": skipped if record is None else None, "at": utc()}
    (folder / "gate").mkdir(parents=True, exist_ok=True)
    s.state.atomic_write(folder / "gate" / "gate.json", json.dumps(doc, indent=1) + "\n")
    if not passed:
        raise Blocked(f"the default run did not pass for tree {tree[:12]} (exit {exit_code}; its log is "
                      f"{folder / 'gate' / 'default-run.log'}). A default run that fails is taken up before new work")
    if record is None:
        print(f"promoting without a passed default run, as asked: {skipped}", file=sys.stderr)
    else:
        print(f"the default run covers tree {tree[:12]}: tree {record['tree'][:12]}, {record['when']} ({record['tally']})")
    return doc


def public_receipt(s: Services, state: dict, doc: dict, gate_doc: dict, occurrence: str) -> dict:
    """The small record a clone can read from the tag: what moved, what was accounted for, under which policy and
    test result, and where the whole inventory is. It names no value, no private path and no credential; a trace's
    address follows from its trailer, so only the withdrawn ones are listed."""
    traces = doc["members"]["traces"]
    run = gate_doc.get("covering_run")
    return {
        "schema": RECEIPT_SCHEMA, "stage": STAGE, "id": state["id"], "writer": WRITER, "repository": doc["repository"],
        "base": state["base"], "commit": state["commit"], "tree": state["tree"], "tag": tag_name(state["commit"]),
        "expected": doc["expected"],
        "held": {"trace_logs": doc["held"]["traces"], "originals": doc["held"]["originals"], "job_gaps": doc["held"]["job_gaps"]},
        "withdrawn": sorted(f"{t['session']}/{t['digest']}" for t in traces if t["disposition"] == "withdrawn"),
        # A log sealed again before its upload is public under another name than the one its line gives: listed one by
        # one, `SESSION/sha256:NAMED=sha256:PUBLISHED`, since a clone knows it from nowhere else.
        "resealed": sorted(f"{t['session']}/{t['digest']}={t['resealed']}" for t in traces if t["disposition"] == "public" and t.get("resealed")),
        # No trace line names a subagent's log or a session's current log: a clone knows from here which of them this
        # promotion accounts for as public, where the manifest in the tree does not give the address itself.
        "subagent_logs": sorted(f"{t['session']}/{t['digest']}" for t in traces
                                if t["kind"] == "subagent-log" and t["disposition"] == "public" and not t.get("url_in_tree")),
        "session_logs": sorted(f"{t['session']}/{t['digest']}" for t in traces
                               if t["kind"] == "session-log" and t["disposition"] == "public" and not t.get("url_in_tree")),
        "unlisted": sum(1 for t in traces if t["binding"] != "listed"),
        "inventory": {"schema": doc["schema"], "digest": doc["digest"], "occurrence": occurrence,
                      "read": f"python3 llm-dlc/tools/artifacts.py fetch {occurrence} --to DIR" if occurrence else None},
        "test": {"passed": run is not None, "covering_run": ({**{k: run[k] for k in ("tree", "when", "tally", "run", "outcome") if k in run},
                                                         **({"firstAttempt": "unknown"} if "run" not in run else {})} if run else None),
                 "ran_here": gate_doc.get("ran_here", False), "skipped": gate_doc.get("skipped")},
        "policy": {"checkpoint": checkpoint.POLICY, "redaction": s.state.REDACTION_POLICY},
        "lookup": {"trace_log": s.traces.log_url("SESSION", "SHA256"), "of": "each `LLM-Trace: SESSION sha256:SHA256` line of the commits, unless listed as withdrawn; "
                                                                        "one listed as resealed is at the address of the log named after `=`"},
        "decided": {"at": utc(), "asked_by": "a person at a terminal" if s.state.person_at_terminal() else "a command without a terminal"},
    }


def tag_message(receipt: dict) -> str:
    held, test = receipt["held"], receipt["test"]
    logs = held["trace_logs"]
    ran = (f"covered by a passed default run of tree {test['covering_run']['tree'][:12]} ({test['covering_run']['when']}, {test['covering_run']['tally']})"
           if test["covering_run"] else f"NOT covered by a default run, as asked: {test['skipped']}")
    return "\n".join([
        f"Alpha promotion of {receipt['commit'][:12]}: main is this commit", "",
        "An alpha release tag records this promotion (llm-dlc/specification.md, Promotions).",
        f"`{REMOTE}/{MAIN}` moved from {receipt['base'][:12]} to this commit,",
        f"{receipt['expected']['commits']} commit(s) of `{DEVELOP}`. Nothing was committed on top of it and nothing was merged back.", "",
        f"Logs of the range's sessions (the snapshots its trace lines name, and the subagents' and current logs their manifests list): "
        f"{logs.get('public', 0)} public"
        + (f" ({len(receipt['resealed'])} of them sealed again before the upload, under the name the receipt gives)" if receipt.get("resealed") else "")
        + f", {logs.get('withdrawn', 0)} withdrawn. Originals in the private archive: "
        + (", ".join(f"{n} {state}" for state, n in sorted(held["originals"].items())) or "none recorded")
        + f"; {held['job_gaps']} job(s) disclosed as gaps. The tree is {ran}.", "",
        TAG_MARK, json.dumps(receipt, indent=1, sort_keys=True), ""])


def read_receipt(message: str) -> dict | None:
    """The receipt a release tag's message carries, or None for a tag that is not one."""
    at = message.find("\n" + TAG_MARK + "\n")
    if at < 0:
        return None
    try:
        doc = json.loads(message[at + len(TAG_MARK) + 2:])
    except ValueError:
        return None
    return doc if isinstance(doc, dict) and doc.get("schema") == RECEIPT_SCHEMA else None


def receipt_problems(s: Services, receipt: dict, message: str) -> list[str]:
    """What keeps a receipt and its tag's message from becoming public: its size, a credential's field or a signed
    URL, and anything the redaction rules find in it, read as strictly as a commit's message."""
    problems = []
    # The withdrawn logs are listed one by one, since a clone knows them from nowhere else, and a range with many of
    # them must still be promotable: the bound on a small public record is on everything else the message says.
    fixed = len(tag_message({**receipt, "withdrawn": [], "resealed": [], "subagent_logs": [], "session_logs": []}).encode())  # the listed logs likewise: one by one
    if fixed > RECEIPT_MAX:
        problems.append(f"the tag's message is {fixed:,} bytes apart from its withdrawn logs, over the {RECEIPT_MAX:,} a public receipt may be")
    if len(message.encode()) > TAG_MAX:
        problems.append(f"the tag's message is {len(message.encode()):,} bytes, over the {TAG_MAX:,} a tag may be")
    text = message.lower()
    problems += [f"it holds `{needle}`" for needle in ("x-amz-signature", "x-amz-credential", "secret_access_key", "access_key_id", "authorization")
                 if needle in text]
    try:
        redact = s.state.Redactor(at=receipt["commit"])  # under the decisions the logs were published under: the commit's
    except (RuntimeError, KeyError) as e:
        return problems + [f"the redaction decisions of its commit could not be read ({e}), so it was not read under them"]
    if found := checkpoint.content_kinds(s, redact, message.encode(), strict=True):
        problems.append("the redaction rules find in it: " + ", ".join(f"{kind} ×{n}" for kind, n in found.items()))
    if any(ord(c) < 32 and c not in "\n\t" for c in message):
        problems.append("a control character")
    return problems



def make_tag(s: Services, name: str, commit: str, message: str, kept: str | None = None) -> str:
    """The annotated tag as an object of this repository, with no name here yet: a tag this repository has under
    `refs/tags/` is then always one the remote took (`name_tag`), and a try whose push did not land leaves nothing
    a reader could take for a record. An earlier try's object is kept when it says the same of the same commit.
    Returns the object's id."""
    if kept:
        raw = git_objects.read(partial(git, s), "tag", kept)
        head, _, body = raw.stdout.decode(errors="replace").partition("\n\n")
        if raw.returncode == 0 and f"object {commit}\n" in head + "\n" and f"\ntag {name}\n" in head + "\n" and body.rstrip("\n") == message.rstrip("\n"):
            return kept
    who = lambda key: jq(s, "config", "get", f"user.{key}").stdout.strip() or git(s, "config", "--get", f"user.{key}").stdout.decode().strip()
    clean = lambda text, default: re.sub(r"[<>\n\r]", "", text).strip() or default
    tagger = f"{clean(who('name'), 'in-the-loop')} <{clean(who('email'), 'in-the-loop@localhost')}> {int(time.time())} +0000"
    r = git(s, "mktag", data=f"object {commit}\ntype commit\ntag {name}\ntagger {tagger}\n\n{message.rstrip(chr(10))}\n".encode())
    made = r.stdout.decode().strip()
    if r.returncode or not re.fullmatch(r"[0-9a-f]{40,64}", made):
        raise Blocked(f"the tag {name} could not be made: {r.stderr.decode(errors='replace').strip()[:300]}")
    git(s, "update-ref", TAG_KEPT + commit, made)  # not a tag of this repository: no reader of release tags looks there
    return made


def name_tag(s: Services, name: str, tag_object: str) -> None:
    """Give the tag its name in this repository, once the remote is seen to hold exactly this object under it. A name
    left here by something else gives way: the remote's is the record."""
    if git(s, "rev-parse", "-q", "--verify", f"refs/tags/{name}").stdout.decode().strip() != tag_object:
        git(s, "update-ref", f"refs/tags/{name}", tag_object)
    git(s, "update-ref", "-d", TAG_KEPT + name.removeprefix(TAG_PREFIX))



def one_update(s: Services, main: str) -> tuple[str, str]:
    """Whether the remote takes `main` and the tag in one update, both or neither (git's `atomic`), asked before
    anything is published. The question is put by a push that could change nothing, twice over: it is a dry run,
    and the one ref it names is `main` at the commit the remote already has it at. To prepare even that, git reads
    what the remote announces to whoever pushes, and its packet trace shows the announcement. One of

      yes      the remote announces `atomic`;
      no       it does not: this writer cannot promote to it, and says so before a log is published;
      refused  the remote let no push be prepared (no right to write there, most likely): the same;
      unknown  git prepared the push and showed no announcement (a transport that asks the remote nothing about a
               ref that does not change). It blocks nothing: git itself refuses, before anything is sent, a
               remote that cannot take the update whole, and `main` stays;

    with the reason in words."""
    perf.count("subprocess git push --dry-run")
    env = {**os.environ, "GIT_TRACE_PACKET": "1", "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C"}
    try:
        r = subprocess.run(["git", "-C", str(s.repo.REPO), "push", "--dry-run", "--atomic", "--no-verify", "--no-follow-tags", REMOTE,
                            f"{main}:refs/heads/{MAIN}"], capture_output=True, timeout=120, env=env)
    except subprocess.TimeoutExpired:
        return "refused", "it did not answer in two minutes"
    said = r.stderr.decode(errors="replace")
    announced = None
    for line in said.splitlines():
        # The first line of what a remote lists for a push ends in what it can do, after a NUL the trace writes as \0.
        caps = line.split("\\0", 1)[1].split() if "packet:" in line and "\\0" in line else []
        if "report-status" in caps or "report-status-v2" in caps:
            announced = set(caps)
            break
    if "does not support --atomic push" in said or (announced is not None and "atomic" not in announced):
        return "no", "it does not announce `atomic`, git's name for taking several refs together or none"
    if announced is not None:
        return "yes", "it announces `atomic`"
    if r.returncode:
        own = " ".join(l.strip() for l in said.splitlines() if l.strip() and "packet:" not in l)
        return "refused", own[-300:] or f"git push ended with {r.returncode}"
    return "unknown", "git showed nothing of what the remote announces to a push"


def push(s: Services, head: str, base: str, tag: str, tag_object: str, main_too: bool = True) -> tuple[bool, str, dict | None]:
    """Move the remote's `main` from BASE to exactly HEAD and create the tag, in one atomic update: both or neither.
    `main` moves only if it is still at BASE, forward only, and the tag is made only if the remote has none of that
    name; nothing is forced, and `develop` is not touched. Whatever git answered, or did not, the remote is read
    afterwards and its state is what counts: it is returned with the answer (None when it could not be read). With
    `main_too` off only the tag is sent (the remote already holds the commit as `main` and not the tag: a remote
    that took the two apart), as an update of one ref, which asks nothing of the remote that any remote lacks."""
    from publication_guard.gates import send
    # Take the checkpoint lock in the same order as a checkpoint (before the publication guard).
    # A slow upload, archive verification or default run must never hold this lock.
    folder = s.state.STATE / "checkpoints"
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "lock").open("ab") as lock:
        deadline = time.monotonic() + checkpoint.LOCK_WAIT
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise Blocked("waiting for the checkpoint lock timed out before the promotion push")
                time.sleep(0.2)
        return send(s.repo.REPO, head, base, lambda: _send(s, head, base, tag, tag_object, main_too),
                    branch=MAIN, tag=tag, tag_object=tag_object)


def _send(s, head, base, tag, tag_object, main_too):
    if main_too and (base == head or not is_ancestor(s, base, head)):
        # The lease alone would let `main` go from BASE to a commit that does not hold it: asked here, whoever calls.
        return False, f"{base[:12]} is not an earlier commit of {head[:12]}'s line: {MAIN} only ever moves forward, and nothing was sent", None
    refs = ([f"{head}:refs/heads/{MAIN}"] if main_too else []) + [f"{tag_object}:refs/tags/{tag}"]
    leases = ([f"--force-with-lease=refs/heads/{MAIN}:{base}"] if main_too else []) + [f"--force-with-lease=refs/tags/{tag}:"]
    try:
        r = git(s, "push", *(["--atomic"] if main_too else []), "--no-follow-tags", "--no-verify", *leases, REMOTE, *refs, timeout=600)
        said = r.stderr.decode(errors="replace").strip()
    except subprocess.TimeoutExpired:
        r, said = None, "git push did not answer in time"
    try:
        there = observed(s, tag)
    except RuntimeError as e:
        return False, f"{said or 'git push failed'}; and the remote could not be read to see what it holds: {e}", None
    if there["main"] == head and there["tag"] == tag_object:
        return True, "pushed" if r is not None and r.returncode == 0 else "the push's answer was lost or an error, and the remote holds the commit and the tag", there
    if there["main"] == head and there["tag"] is None:
        return False, (f"the remote's {MAIN} is at {head[:12]} and it has no tag {tag}: it took the two apart. The same command sends "
                       f"the tag alone ({said[-200:] or 'no answer'})"), there
    if there["tag"] and there["tag"] != tag_object:
        return False, f"the remote already has a tag {tag}, with another record ({there['tag'][:12]}): it is never written over", there
    return False, f"the remote's {MAIN} is at {(there['main'] or 'nothing')[:12]}, not {head[:12]}, and nothing was changed: {said[-300:] or 'git push failed'}", there


def unblocked_cut(doc: dict, missing: set[tuple[str, str]]) -> tuple[str, int] | None:
    """The newest commit of the range that owes none of what is open, and how many commits a promotion of it would
    cover: the earlier cut that can still be offered when a later one is blocked. `missing` are the snapshots
    (session, qualified digest) whose bytes are nowhere; the originals that are not verified are the inventory's.
    A commit owes one of them when it names the snapshot, carries a trace line of the session or added the job's
    result, and so does every commit after it. None when nothing of that kind is open, when every commit owes
    something, or when an open original belongs to no job or session (it cannot be said which commits it holds up)."""
    commits = {m["commit"]: m for m in doc["members"]["commits"]}
    waiting = [o for o in doc["members"]["originals"] if o["bytes"] == OPEN]
    in_range_jobs = {j for m in commits.values() for j in m["jobs"]}
    in_range_sessions = {sid for m in commits.values() for sid in [*m["legacy_trailers"], *(sid for sid, _ in m["trailers"])]}
    # An open original that came in by its source commit alone, or whose receipt could not be read (open, and not a
    # member), belongs to no commit that can be named: nothing is offered then.
    if (sum(1 for o in doc["open"] if o.startswith("original ")) != len(waiting)
            or any(o.get("job") not in in_range_jobs and o.get("session") not in in_range_sessions for o in waiting)):
        return None
    jobs, sessions = {o["job"] for o in waiting if o.get("job")}, {o["session"] for o in waiting if o.get("session")}
    # A log that is nowhere and that only its session's manifest lists holds up every commit that carries a trace line
    # of the session: none names it. When no commit of the range does, it cannot be said which commits it holds up.
    unnamed = {t["session"] for t in doc["members"].get("traces", []) if t.get("kind") in LISTED and (t["session"], t["digest"]) in missing}
    if unnamed - in_range_sessions:
        return None
    sessions |= unnamed
    owing = {c for c, m in commits.items() if set(m["jobs"]) & jobs or set(m["legacy_trailers"]) & sessions
             or any(sid in sessions or (sid, digest) in missing for sid, digest in m["trailers"])}
    if not owing:
        return None
    children: dict[str, list[str]] = {}
    for c, m in commits.items():
        for parent in m["parents"]:
            children.setdefault(parent, []).append(c)
    stack = list(owing)
    while stack:
        for child in children.get(stack.pop(), []):
            if child not in owing:
                owing.add(child)
                stack.append(child)
    # Only a commit that holds the base can be promoted: a line that forked before it and was merged later is in the
    # range, and `main` is not an ancestor of its commits.
    on_line, stack = set(), [doc["base"]]
    while stack:
        for child in children.get(stack.pop(), []):
            if child not in on_line:
                on_line.add(child)
                stack.append(child)
    free = (set(commits) - owing) & on_line
    if not free:
        return None

    def covers(commit: str) -> int:
        seen, stack = set(), [commit]
        while stack:
            c = stack.pop()
            if c in commits and c not in seen:
                seen.add(c)
                stack.extend(commits[c]["parents"])
        return len(seen)
    heads = sorted(c for c in free if not any(child in free for child in children.get(c, [])))
    best = max(heads, key=covers)
    return best, covers(best)


def review(s: Services, state: dict, doc: dict, develop: str, folder: Path) -> tuple[str, int]:
    """The review view of the old writer, from the inventory: source changes by finished change, the test receipt,
    the decisions, the evidence, and what would block. Returns it with the number of blockers."""
    commits = promotion_records.frozen(s, state["base"], state["commit"])
    plan = {"public": [], "withdrawn": [], "upload": [], "missing": []}
    locations = promotion_records.WorkspaceLogs(s)
    marks, nowhere, going = withheld_here(s, doc, locations), set(), []
    for t in doc["members"]["traces"]:
        sha = t["digest"].split(":", 1)[1]
        name = f"{t['session']}/{sha[:12]}"
        if t["disposition"] in ("public", "withdrawn") or (t["session"], sha) in marks:
            plan["public" if t["disposition"] == "public" else "withdrawn"].append(name)
            continue
        if (t.get("private") or {}).get("digest") or log_at_hand(s, t["session"], sha, folder, locations):
            plan["upload"].append(name)
            going.append((t["session"], t["digest"], name))
        else:
            nowhere.add((t["session"], t["digest"]))
            plan["missing"].append(f"{name}: {named_how(t)}, it is published nowhere on record, and its bytes are in no "
                                   "workspace of this machine and not in the archive as this machine knows it (the store itself is asked "
                                   "when the promotion runs)")
    # Record legacy workspace withdrawals before issuing transfers. Only a missing ordinary
    # receipt for the exact withheld pair can be cleared by that decision.
    withheld = {"original " + promotion_records.missing_trace_receipt(sid, sha) for sid, sha in marks}
    orig = {"jobs": doc["expected"]["jobs"], "by_kind": doc["held"]["originals_by_kind"], "note": doc.get("archive_note"),
            "unverified": [o[len("original "):] for o in doc["open"] if o.startswith("original ") and o not in withheld],
            "gaps": [g["job"] for g in doc["members"]["job_gaps"]]}
    view = promotion_records.review(s, {"id": state["id"], "base": state["base"], "frozen": state["commit"]}, commits, plan, orig, develop)
    view = view.replace(f"# Promotion {state['id']}", f"# Alpha promotion {state['id']}: `{MAIN}` becomes the commit itself", 1)
    view = view.replace("the promotion runs the default run in the candidate workspace", "the promotion runs the default run in the promotions' workspace")
    unlisted = sum(1 for t in doc["members"]["traces"] if t["binding"] != "listed")
    extra = [f"Inventory {doc['digest'][:19]}…: {doc['expected']['commits']} commit(s), {doc['expected']['trailers']} trace line(s) naming "
             f"{doc['expected']['trace_snapshots']} snapshot(s), {doc['expected']['legacy_trailers']} from before logs were named by their hash, "
             f"{doc['expected']['jobs']} job(s). Bindings: " + ", ".join(f"{n} {basis}" for basis, n in doc["held"]["bindings"].items()) + "."]
    if unlisted:
        extra.append(f"{unlisted} snapshot(s) are named by a commit and listed by no manifest of their session in this tree: they are found "
                     "by their digest, and the receipt counts them.")
    if doc["expected"].get("subagent_logs") or doc["expected"].get("session_logs"):
        extra.append(f"{doc['expected'].get('subagent_logs', 0)} of the logs are subagents' logs and {doc['expected'].get('session_logs', 0)} are "
                     "sessions' current logs, which the manifests of the range's sessions list and no trace line names (a session the range "
                     "names, or whose manifest it changed): each is published with its session, as `sync.py upload` always published them, "
                     "and the receipt lists those whose address the tree does not give.")
    if marks:
        extra.append(f"{len(marks)} log(s) still to publish are marked withdrawn in a session's manifest in a workspace of this machine, and by "
                     "no commit of the range: the promotion records each as withdrawn and does not publish it.")
    if empty := sum("absence" in o for o in doc["members"]["originals"]):
        extra.append(f"{empty} missing job output record(s) match failed jobs that reported no outputs.")
    if (plan["missing"] or orig["unverified"]) and (cut := unblocked_cut(doc, nowhere)):
        about = next(m["summary"] for m in doc["members"]["commits"] if m["commit"] == cut[0])
        extra.append(f"An earlier cut is not held up by the missing logs and unverified originals above: `{cut[0][:12]}` ({about}), "
                     f"{cut[1]} of the {doc['expected']['commits']} commit(s). `sync.py release --rev {cut[0][:12]} --dry-run` shows it; "
                     "promoting it leaves the rest for a later promotion.")
    if doc.get("archive_note"):
        extra.append(f"BLOCKS: what the private archive holds of this range cannot be established here ({doc['archive_note']}). A promotion "
                     "is made on a machine that has the archive's journal.")
    # What was made of each log to publish when it was last read (the facts `check` and the sealing record): said
    # here, before anything goes out. The promotion reads each again under the rules and decisions in force then.
    # Under the rules in use on this machine now: a line another workspace wrote under other rules says nothing here
    # (until 2026-12-02 the last line stood, whichever rules wrote it, and the count of what blocks went by it).
    try:
        scans = s.state.ScanCache(s.state.Redactor(at=state["commit"]), s.state.STATE / s.state.SCAN_CACHE.name)
        scanner = scans.store.scanner[:16] if scans.store else scans.fingerprint[:16]
    except Exception:
        scanner = None
    made = {(r["session"], r["digest"]): r["state"] for r in _read(s, "decisions.jsonl")
            if r.get("schema") == DECISION_SCHEMA and scanner in (None, r.get("scanner"))}
    undecided = [name for sid, digest, name in going if made.get((sid, digest)) == "needs-a-person"]
    refused = [name for sid, digest, name in going if made.get((sid, digest)) == "refused"]
    if unread_yet := sum(1 for sid, digest, _ in going if (sid, digest) not in made):
        extra.append(f"{unread_yet} log(s) to publish were not read under the rules in use here yet: the promotion reads each when it "
                     "publishes, and what the rules would still change blocks then.")
    if undecided:
        extra.append(f"{len(undecided)} log(s) to publish hold a value of a review kind nobody has decided on, as last read under "
                     "rules of before redaction policy 10 (`sync.py review` lists the findings): each is sealed again with a marker in "
                     "place of the value before it is published, and the log as its commit names it stays in the private archive: "
                     + ", ".join(undecided[:20]) + (f", and {len(undecided) - 20} more" if len(undecided) > 20 else "") + ".")
    if refused:
        extra.append(f"BLOCKS: {len(refused)} log(s) to publish hold what the rules in use would still change, as last read: "
                     + ", ".join(refused[:20]) + (f", and {len(refused) - 20} more" if len(refused) > 20 else "")
                     + ". The promotion publishes none of them: withdraw each, or commit a log redacted under the rules in use.")
    damaged = [o for o in doc["open"] if o.startswith("manifest ")]
    extra += [f"BLOCKS: {o}. A later commit that puts the manifest right, checkpointed, is what can be promoted." for o in damaged]
    # The tools that judge a promotion, changed by the range being promoted: the run that covers this tree was made by
    # the tree's own runner, and the person deciding is told so. Nothing blocks: a change to them is ordinary work.
    changed = git(s, "diff", "--name-only", state["base"], state["commit"], "--", *GATE_TOOLS)
    if changed.returncode == 0 and (names := changed.stdout.decode().split()):
        extra.append(f"This range changes {len(names)} of the tools that judge a promotion ({', '.join(f'`{n}`' for n in names)}): the test "
                     "runner and its record of what was tested, the redaction rules, the checkpoint or this writer. The default run that "
                     "covers the tree was made and recorded by the tree's own; the promotion itself runs the tools of the checkout it is "
                     "asked from. Read those changes as what they are before promoting.")
    # Which decisions are in force: the commit's, and how this checkout's files differ from them, since the person
    # asking sees `check` and `review` under the checkout's.
    unread = 0
    try:
        held, here = s.decisions.decisions_at(state["commit"]), s.decisions.decisions_at(None)
        differ = lambda a, b: sum(1 for name, entries in a.items() for fid, e in entries.items() if (b.get(name) or {}).get(fid) != e)
        line = (f"Redaction decisions are read from the commit, whichever checkout asks: its allow list approves "
                f"{len(held.get(s.decisions.ALLOWLIST.name) or {})} value(s) and its reviewed findings hold {len(held.get(s.decisions.REVIEWED.name) or {})}.")
        if only_here := differ(here, held):
            line += (f" {only_here} decision(s) in this checkout's files are not in the commit and are not in force for this promotion: "
                     "checkpoint the commit that carries them, and promote that one.")
        if only_there := differ(held, here):
            line += f" {only_there} decision(s) of the commit are not in this checkout's files, and are in force as the commit holds them."
        extra.append(line)
    except RuntimeError as e:
        unread = 1
        extra.append(f"BLOCKS: the redaction decisions of the commit could not be read ({e}).")
    extra.append(f"The record is the tag `{tag_name(state['commit'])}` on the commit: no commit is made on top, and `{DEVELOP}` is not touched.")
    decisions = [o for o in doc["open"] if o.startswith("decision ")]
    stale = [o for o in doc["open"] if "taken off the CDN" in o]
    return view + "\n".join(extra) + "\n", (len(plan["missing"]) + len(orig["unverified"]) + len(decisions) + len(stale)
                                             + bool(doc.get("archive_note")) + len(refused) + unread + len(damaged))


def usage() -> int:
    print("usage: sync.py release --rev REV [--dry-run]\n       sync.py release rehearse --rev REV [--base REV] [--keep]\n"
          "       sync.py release show [REV] [--json]\n       sync.py release inventory (--rev REV [--base REV] | --of PROMOTION) [--json]\n"
          "       sync.py release pilot [--days N] [--json]\n       sync.py release render\n"
          "       sync.py release facts [--restore] [--json]", file=sys.stderr)
    return 2


def cmd_release(s: Services, args: list[str]) -> int:
    if args[:1] == ["inventory"]:
        return s.operations.release_inventory(args[1:])
    if args[:1] == ["show"]:
        return s.operations.show_release(args[1:])
    if args[:1] == ["pilot"]:
        return s.operations.pilot_release(args[1:])
    if args[:1] == ["render"]:
        return s.operations.render_release(args[1:])
    if args[:1] == ["facts"]:
        return s.operations.release_facts(args[1:])
    if args[:1] == ["rehearse"]:
        return s.operations.rehearse_release(args[1:])
    queue_only = "--queue" in args
    args = [a for a in args if a != "--queue"]
    args, skipped = s.operations.without_skip_tests(args)
    for i, a in enumerate(args):
        revision = i > 0 and args[i - 1] == "--rev"
        if a.split("=", 1)[0] in checkpoint.REFUSED_ARGS or "*" in a or (":" in a and not revision and not a.startswith("--")):
            print(f"sync.py release: {a!r} is not for this command. It moves {REMOTE}'s {MAIN} forward to one revision of {DEVELOP} and "
                  "tags it: no other ref or remote, no pattern, no force", file=sys.stderr)
            return 2
    dry = "--dry-run" in args
    rest = [a for a in args if a != "--dry-run"]
    if len(rest) != 2 or rest[0] != "--rev":
        return usage()
    with s.repo.read_only_jj():
        if not dry:
            from factory.landing.writer_workspace import configured
            if authority := configured(s.repo.REPO):
                from factory.landing import writer_publication
                try:
                    return writer_publication.release(s, authority, rest[1], skipped, queue_only)
                except (OSError, RuntimeError, ValueError) as exc:
                    print(f"promotion: {exc}", file=sys.stderr)
                    return 1
        if queue_only:
            return usage()
        if skipped is not None and not dry and not s.state.person_at_terminal() and not s.traces.rehearsal_state():
            print("refused: only a person, at their own terminal, can promote without a passed default test run", file=sys.stderr)
            return 1
        return s.operations.release_revision(rest[1], dry, skipped)


def _release(s: Services, rev: str, dry: bool, skipped: str | None, *, request=None, expected_base=None) -> int:
    started = time.perf_counter()

    def no(why: str) -> int:
        print(f"not promoted: {why}", file=sys.stderr)
        return 1
    if os.environ.get("ITL_REHEARSAL") or os.environ.get("LLM_TRACES_CDN") or s.traces.rehearsal_state():
        if why := promotion_records.out_of_bounds(s):
            return no(why)
    try:
        from publication_guard.gates import selected
        target = selected(s, rev, promotion=True) or checkpoint.resolve(s, rev)
        there = observed(s, tag_name(target["commit"]))
        if expected_base and there["main"] != expected_base and there["tag_commit"] != target["commit"]:
            return no("the selected remote main changed after the promotion request")
    except (ValueError, RuntimeError) as e:
        return no(str(e))
    if dry:
        return _asked(s, target, there, True, skipped, started, no)
    # One promotion at a time on this machine, from before its state is read until it ends: a second command never
    # writes over the record of one at work. Another machine's meets the remote's lease.
    releases(s).mkdir(parents=True, exist_ok=True)
    lock = open(releases(s) / "lock", "w")
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return no("another promotion is at work on this machine: ask again when it has ended")
        if request is None and expected_base is None:
            from factory.landing.writer_workspace import configured
            if configured(s.repo.REPO):
                return no("the writer changed before the release lock. Retry the same selected revision")
        return _asked(s, target, there, False, skipped, started, no, request=request)
    finally:
        lock.close()


def _asked(s: Services, target: dict, there: dict, dry: bool, skipped: str | None, started: float, no, *, request=None) -> int:
    head, main, develop = target["commit"], there["main"], there["develop"]
    if main is None:
        return no(f"{REMOTE} has no {MAIN}")
    if develop is None:
        return no(f"{REMOTE} has no {DEVELOP} yet: a promotion takes a commit that is on it. Create it with `sync.py checkpoint --bootstrap`")
    if target["conflict"]:
        return no(f"{head[:12]} holds an unresolved conflict")
    if not have(s, main) or not have(s, develop):
        return no(f"{REMOTE}'s {MAIN} or {DEVELOP} is at a commit this repository does not have: fetch first (`jj git fetch --remote {REMOTE}`)")
    earlier = [(p, d) for p in sorted(releases(s).glob("*.json")) if (d := _load(p)) and d.get("commit") == head and d.get("schema") == STATE_SCHEMA]
    if main == head or is_ancestor(s, head, main):
        # `main` already holds the commit. A promotion of it by this machine whose push went out and whose record did
        # not is finished from what the remote holds: the one whose tag the remote has, if there are several.
        for _, d in earlier:
            # A push that did not answer in time, was seen to have changed nothing, and landed afterwards: the intent
            # was dropped, and the remote's tag is the object this promotion made. It is this promotion's all the same.
            made = (d.get("tag") or {}).get("object")
            if d.get("stage") not in ("promoted", "superseded") and not d.get("pushing") and made and made == there["tag"]:
                d["pushing"] = {"commit": head, "tag": tag_name(head), "tag_object": made, "at": utc(),
                                "restored": "the intent had been dropped, and the remote holds this promotion's tag"}
        open_ = [(p, d) for p, d in earlier if d.get("stage") not in ("promoted", "superseded") and d.get("pushing")]
        open_.sort(key=lambda found: found[1]["pushing"].get("tag_object") != there["tag"])
        mine = bool(open_) and there["tag"] is not None and open_[0][1]["pushing"].get("tag_object") == there["tag"]
        if dry or not open_ or not (mine or main == head):
            print(f"nothing to promote: {REMOTE}/{MAIN} ({main[:12]}) already holds {head[:12]}"
                  + (f", and the tag {tag_name(head)} records it" if there["tag_commit"] == head else ""))
            return 0
        path, state = open_[0]
        fresh = False  # what is left of it is an acknowledgment, or a tag sent alone: neither needs two refs to move as one
    else:
        if head != develop and not is_ancestor(s, head, develop):
            return no(f"{head[:12]} is not on {REMOTE}'s {DEVELOP} ({develop[:12]}): checkpoint it first (`sync.py checkpoint --rev ...`). "
                      "A promotion takes code others could already read")
        if not is_ancestor(s, main, head):
            return no(f"{REMOTE}'s {MAIN} ({main[:12]}) is not an ancestor of {head[:12]}: {MAIN} holds commits this revision does not. Take "
                      f"{MAIN} into the line with an ordinary merge, checkpoint the merge, and promote that. {MAIN} is never forced")
        if there["tag"] is not None:
            return no(f"{REMOTE} already has the tag {tag_name(head)} and its {MAIN} is at {main[:12]}, not at the commit the tag records: "
                      "a tag is never written over, and this needs a person")
        path = state_path(s, main, head)
        state = _load(path)
        if state is not None and (state.get("schema"), state.get("base"), state.get("commit")) != (STATE_SCHEMA, main, head):
            return no(f"{path} is not the record of a promotion of {head[:12]} from {main[:12]}: it is left as it is, and needs a person")
        fresh = True
        if state is None:
            state = {"schema": STATE_SCHEMA, "id": f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{head[:12]}", "base": main, "commit": head,
                     "tree": promotion_records.tree_of(s, head), "stage": "frozen", "started": utc()}
            if moved := [d for _, d in earlier if d.get("base") != main and d.get("stage") != "promoted"]:
                # Another promotion moved `main` since an earlier try of this one: what that try published and verified
                # are facts and stand; the range, the inventory and the receipt are of the base observed now.
                state["after"] = {"release": moved[-1]["id"], "its_base": moved[-1]["base"]}
    folder = releases(s) / state["id"]
    if not fresh and mine and there["tag_commit"] == head:
        # Git has accepted the exact pair. Reconcile the frozen request without creating
        # a new selection or judging today's inventory as if it preceded the push.
        try:
            if request is not None:
                request(state, None, folder)
            else:
                _cut(s, path, state, folder, skipped, started, acknowledge_only=True)
        except promotion_records.Blocked as e:
            return no(str(e))
        return 0
    try:
        doc = inventory(s, state["base"], head, test=None, settle=request is not None and not dry)
        view, blockers = review(s, state, doc, develop, folder)
    except RuntimeError as e:
        return no(str(e))
    whole = None
    if fresh:
        answer, why = one_update(s, main)
        if answer in ("no", "refused"):
            blockers += 1
            whole = (f"{REMOTE} does not take `{MAIN}` and the tag in one update ({why}), and this writer moves both or neither. Enable atomic "
                     f"push support on the remote before retrying" if answer == "no" else
                     f"{REMOTE} let no push be prepared ({why})")
            view += f"BLOCKS: {whole}. Asked before anything is published.\n"
        else:
            view += (f"One update: {REMOTE} takes `{MAIN}` and the tag together or neither ({why})" if answer == "yes" else
                     f"One update: whether {REMOTE} takes `{MAIN}` and the tag together could not be learned beforehand ({why}); git refuses "
                     f"the push before anything is sent if it cannot") + ".\n"
    print(view)
    if dry:
        print(f"dry run: nothing was published, tagged or pushed. {blockers} thing(s) above would block the promotion"
              + (" until the private archive verifies them, a person decides them or they are found" if blockers else "") + ".")
        return 0
    if whole:
        return no(f"{whole}. Nothing was published, tagged or pushed")
    folder.mkdir(parents=True, exist_ok=True)
    s.state.atomic_write(folder / "review.md", view)
    save(s, path, state)
    try:
        if request is not None:
            if blockers:
                raise Blocked(f"resolve the {blockers} preflight blocker(s) above before authorizing public transfers")
            request(state, doc, folder)
            return 0
        _cut(s, path, state, folder, skipped, started, doc)
    except promotion_records.Blocked as e:
        state["last_failure"] = {"at": utc(), "stage": state.get("stage"), "reason": str(e)}
        save(s, path, state)
        try:
            where = observed(s, tag_name(head))["main"]
        except RuntimeError:
            where = None
        print(f"not promoted: {e}\n{REMOTE}/{MAIN} is at {(where or 'a commit that could not be read')[:12]}. The promotion {state['id']} "
              f"is kept as it stands ({path}); " + ("it was a rehearsal's: ask again with `sync.py release rehearse`, from the "
                                                       "repository, never with this command in the rehearsal's checkout"
                                                       if os.environ.get("ITL_REHEARSAL") else "the same command continues it"), file=sys.stderr)
        return 1
    except Exception as e:  # a fault of the tools, not a refusal: the record still says where it stopped and why
        state["last_failure"] = {"at": utc(), "stage": state.get("stage"), "reason": f"the command failed: {type(e).__name__}: {e}"[:500]}
        save(s, path, state)
        raise
    return 0


def _cut(s: Services, path: Path, state: dict, folder: Path, skipped: str | None, started: float, doc: dict | None = None,
         *, acknowledge_only=False) -> None:
    base, head, tag = state["base"], state["commit"], tag_name(state["commit"])
    timing, now = state.setdefault("timing_seconds", {}), {}

    def step(name: str, fn):
        t = time.perf_counter()
        try:
            return fn()
        finally:
            now[name] = time.perf_counter() - t
            timing[name] = round(timing.get(name, 0) + now[name], 2)  # over every try; `now` is this command's alone
            save(s, path, state)

    def holds(there: dict) -> bool:
        return bool(there["main"]) and (there["main"] == head or is_ancestor(s, head, there["main"]))
    there = observed(s, tag)
    pushing = state.get("pushing") or {}
    mine = bool(pushing) and there["tag"] is not None and there["tag"] == pushing.get("tag_object")
    if acknowledge_only and not (mine and there["tag_commit"] == head and holds(there)):
        raise Blocked("the remote no longer confirms the exact promotion tag and main history")
    if pushing and there["main"] == head and there["tag"] not in (None, pushing.get("tag_object")):
        # Another promotion of this very commit landed first, from another machine: its tag is the record.
        state["stage"] = "superseded"
        save(s, path, state)
        git(s, "update-ref", "-d", TAG_KEPT + head)  # this promotion's tag object is no one's record: the collector may have it
        raise Blocked(f"the remote's {MAIN} is at {head[:12]} and its tag {tag} is another promotion's record ({there['tag'][:12]}), "
                      "not this one's: that promotion landed first and stands. What this one published and verified are facts, "
                      "and there is nothing left to do")
    if mine and not holds(there):
        raise Blocked(f"the remote holds this promotion's tag {tag} and its {MAIN} is at {(there['main'] or 'nothing')[:12]}, which does not "
                      f"hold {head[:12]}: this command does not mend that, and it needs a person")
    if mine:
        pass  # the push went out and its record did not: acknowledged below, from what the remote holds
    elif pushing and there["main"] == head:
        # The remote holds the commit as `main` and not the tag: it took the two apart, or the tag was removed.
        done, how, there = step("push", lambda: push(s, head, base, tag, pushing["tag_object"], main_too=False))
        if not done:
            raise Blocked(how)
    else:
        if pushing:
            state.pop("pushing")  # an intent the remote never took: nothing of it is there, and nothing is finished from it
            save(s, path, state)
        if there["main"] != base:
            raise Blocked(f"{REMOTE}'s {MAIN} moved from {base[:12]} to {(there['main'] or 'nothing')[:12]} since this promotion froze its "
                          "set. What it published and verified stands; the same command works the range out again from where "
                          f"{MAIN} is now")
        if there["tag"] is not None:
            raise Blocked(f"{REMOTE} already has the tag {tag} and its {MAIN} is at {base[:12]}: a tag is never written over, and this needs a person")
        doc = doc or inventory(s, base, head, test=None)
        if marks := withheld_here(s, doc, promotion_records.WorkspaceLogs(s)):
            state["withheld_recorded"] = state.get("withheld_recorded", 0) + record_withheld(s, state, marks)
            doc = inventory(s, base, head, test=None)
        work, before = step("publish", lambda: s.operations.publish_pending_logs(state, doc, folder)), state.get("work") or {}
        # Over every try of this promotion: a log an earlier try published is counted, and is not published again.
        state["work"] = {**work, "to_publish": before.get("to_publish", work["to_publish"]),
                         "published": before.get("published", 0) + work["published"], "scans": before.get("scans", 0) + work["scans"],
                         "from": {k: before.get("from", {}).get(k, 0) + work["from"].get(k, 0) for k in {**before.get("from", {}), **work["from"]}},
                         "workspace_adoptions": 0, "manifest_rewrites": 0, "return_merges": 0, "commits_made": 0}
        commits = promotion_records.frozen(s, base, head)
        from factory.landing.writer_workspace import configured
        required = doc["members"]["traces"] if configured(s.repo.REPO) else None
        orig = step("originals", lambda: promotion_records.originals(s, commits, head, settle=True, traces=required))
        if orig.get("note"):
            # No journal, or one that could not be read: nothing was found unverified because nothing could be asked.
            # Only an inventory that was actually read can say that a range owes nothing.
            raise Blocked(f"what the private archive holds of the frozen set cannot be established here: {orig['note']}. A promotion is "
                          "made on a machine that has the archive's journal (`python3 llm-dlc/tools/artifacts.py status`)")
        if orig["unverified"]:
            raise Blocked(f"{len(orig['unverified'])} original(s) of the frozen set are not verified in the private archive (run "
                          "`python3 llm-dlc/tools/transfers.py status`; the uploader works them under the host's budget):\n  "
                          + "\n  ".join(orig["unverified"][:50]))
        doc = step("inventory", lambda: inventory(s, base, head, test=None))
        if doc["open"]:
            raise Blocked(f"{len(doc['open'])} member(s) of the release's inventory are open:\n  " + "\n  ".join(doc["open"][:50]))
        gate_doc = step("gate", lambda: gate(s, state, folder, skipped))
        state["gate"], state["stage"] = gate_doc, "gate passed"
        doc = tested(doc, gate_doc["covering_run"])  # the run the gate went by is the one the inventory names
        if (state.get("inventory") or {}).get("digest") != doc["digest"]:
            # Sealed and verified in the store before `main` may depend on it. An earlier try's stands when the
            # inventory says the same: what it holds is then the same, apart from when it was built.
            data = json.dumps(doc, indent=1, sort_keys=True).encode() + b"\n"
            (folder / "inventory.json").write_bytes(data)
            sealing = {"id": state["id"], "base": base, "frozen": head, "candidate": None, "tree": state["tree"]}
            occurrence = step("seal", lambda: promotion_records.seal(s, folder / "inventory.json", "release-inventory",
                                                           f"releases/{state['id']}/inventory.json", sealing, wait=True))
            state["inventory"] = {"digest": doc["digest"], "occurrence": occurrence, "sha256": hashlib.sha256(data).hexdigest()}
        fresh, kept = public_receipt(s, state, doc, gate_doc, state["inventory"]["occurrence"]), state.get("receipt")
        if not (kept and all(kept.get(k) == v for k, v in fresh.items() if k != "decided")):
            state["receipt"] = fresh  # prepared before anything moves; a try that changes nothing it says keeps the earlier one
        message = tag_message(state["receipt"])
        if problems := receipt_problems(s, state["receipt"], message):
            state.pop("receipt")
            raise Blocked("the release's receipt is not one that may be published: " + "; ".join(problems))
        state["tag"] = {"name": tag, "object": make_tag(s, tag, head, message, (state.get("tag") or {}).get("object"))}
        state["stage"] = "tag made"
        if required is not None:
            from factory.landing.writer_publication import check_publications
            check_publications(s, doc["members"]["traces"])
        state["pushing"] = pushing = {"commit": head, "tag": tag, "tag_object": state["tag"]["object"], "at": utc()}  # on disk before the push
        save(s, path, state)
        done, how, there = step("push", lambda: push(s, head, base, tag, pushing["tag_object"]))
        if not done:
            if there is not None and there["main"] != head and there["tag"] != pushing["tag_object"]:
                state.pop("pushing")  # the remote was read, and it took nothing of this push
                save(s, path, state)
            raise Blocked(how)
        state["main"] = {"before": base, "after": head, "pushed": how, "at": utc()}
    # From here on the remote holds this promotion's tag: `main` was moved to the commit with it, in the same update.
    pushing = state["pushing"]
    if there is None or there["tag"] != pushing["tag_object"]:
        there = observed(s, tag)
    if there["tag"] != pushing["tag_object"] or there["tag_commit"] != head or not holds(there):
        raise Blocked(f"the remote's {MAIN} is at {(there['main'] or 'nothing')[:12]} and its tag {tag} at "
                      f"{(there['tag_commit'] or 'nothing')[:12]}: not the promotion this command recorded")
    if "main" not in state:  # the push went out and the command ended before this was written: say so, from the remote
        state["main"] = {"before": base, "after": head, "at": utc(), "intended": pushing["at"],
                         "pushed": "the push went out and the command ended before it was recorded: the remote holds the commit "
                                   "and the tag, and this entry was written by the command that continued the promotion"}
    if there["main"] != head:
        state["main"]["since"] = f"{MAIN} has moved on to {there['main'][:12]}, by a later promotion"
    if have(s, there["main"]):
        # As a fetch would leave it: a push whose answer was lost, or one acknowledged by a later command, did not
        # move this repository's view of the remote's `main`, and a release tag is read as a record only on it.
        git(s, "update-ref", f"refs/remotes/{REMOTE}/{MAIN}", there["main"])
    name_tag(s, tag, pushing["tag_object"])
    jq(s, "git", "import")
    checkpoint.ensure_immutable(s)
    state["main"]["observed"], state["develop_observed"] = there["main"], there["develop"]
    state["stage"], state["finished"] = "acknowledging", utc()
    state.pop("last_failure", None)
    timing["total"] = round(time.perf_counter() - started, 2)  # of the command that moved `main`
    timing["eligible_cut_to_main"] = round(timing["total"] - now.get("gate", 0), 2)  # apart from the time its test run took
    # Keep the on-disk intent recoverable until both local records exist. A failure
    # while writing either must not save a premature "promoted" stage in _asked.
    completed = {**state, "stage": "promoted"}
    s.state.atomic_write(folder / "receipt.json", json.dumps(completed, indent=1) + "\n")
    if not promotion_records.seal(s, folder / "receipt.json", "release-receipt", f"releases/{state['id']}/receipt.json",
                 {"id": state["id"], "base": base, "frozen": head, "candidate": None, "tree": state["tree"]}, wait=False):
        raise Blocked("Git accepted the promotion. Retry to seal its receipt in the private archive")
    save(s, path, completed)
    state.update(completed)
    shutil.rmtree(folder / "logs", ignore_errors=True)  # what the archive handed over to be published: it holds them
    work = state.get("work") or {}
    print(f"promoted: {REMOTE}/{MAIN} {base[:12]} -> {head[:12]}, the commit of {DEVELOP} itself ({state['receipt']['expected']['commits']} "
          f"commit(s), tree {state['tree'][:12]}), in {timing['eligible_cut_to_main']:.1f} s apart from tests")
    print(f"  tag: {tag} (an alpha release tag), carrying the receipt; inventory {state['inventory']['digest'][:19]}…")
    print(f"  work: {work.get('published', 0)} log(s) published now, {work.get('scans', 0)} read by the scanner now, 0 adopted into a workspace, "
          f"0 manifest(s) rewritten, 0 commit(s) made, 0 merged back; {DEVELOP} is at {(there['develop'] or 'nothing')[:12]}, untouched")
    print(f"  receipt: {folder / 'receipt.json'}")
    if work.get("published"):
        print(f"  pages: the manifests and the overview in {head[:12]}'s tree are from before these logs were public. `sync.py release render` "
              "in any checkout brings its pages up to what is on record, as an ordinary change to commit; nothing waits on it")


# --------------------------------------------------------------------------- reading a release

def release_tags(s: Services) -> list[dict]:
    """Every release tag of this repository that can be a promotion's record: its name is the alpha prefix and the
    commit it points at, that commit is `main` or an earlier commit of `main` as this repository last saw the
    remote's, and its message carries a receipt for that commit under an id of the writer's form. The writer gives
    a tag its name here only once the remote holds it (name_tag); every other arrives by a fetch. Its name, its
    object, its commit and its receipt each. What a tag says is as good as the remote's protection of
    `promotion-alpha/*`, which is the remote's setting."""
    r = git(s, "for-each-ref", f"--merged=refs/remotes/{REMOTE}/{MAIN}", "--format=%(refname:short)%00%(objectname)%00%(*objectname)%00%(contents)%00%01",
            f"refs/tags/{TAG_PREFIX}")
    out = []
    for entry in (r.stdout.decode(errors="replace").split("\0\x01") if r.returncode == 0 else []):
        fields = entry.lstrip("\n").split("\0", 3)
        if len(fields) != 4:
            continue
        name, obj, commit, message = fields
        receipt = read_receipt("\n" + message)
        if (receipt and commit and receipt.get("commit") == commit and name == tag_name(commit) and ID_RE.fullmatch(str(receipt.get("id")))
                and re.fullmatch(r"[0-9a-f]{40,64}", str(receipt.get("base")))):
            out.append({"tag": name, "object": obj, "commit": commit, "receipt": receipt})
    return sorted(out, key=lambda row: row["receipt"].get("decided", {}).get("at") or "")


def released(s: Services, *, read_only=False) -> dict[tuple[str, str], dict]:
    """What the release tags say of each log, for a reader with nothing but Git: every `LLM-Trace` line of the commits
    a release covered names a log that is public at the address its line gives, unless the receipt lists it as
    withdrawn. (session, log) -> {"tag", "disposition"}. The ranges are read once a tag and kept beside the state
    (`releases/index.json`), an index that is rebuilt from the tags whenever it is not there."""
    path = releases(s) / "index.json"
    index = _load(path) or {}
    out, changed = {}, False
    for row in release_tags(s):
        entry = index.get(row["object"])
        if entry is None:
            base, commit = row["receipt"].get("base"), row["commit"]
            if not (base and have(s, base) and have(s, commit) and is_ancestor(s, base, commit)):
                continue  # a clone that does not reach the range, or a receipt whose range is none: nothing is said of it
            trailers = {(sid, digest) for c in commit_rows(s, frozen_range(s, base, commit)) for sid, digest in c["trailers"]}
            # And the subagents' logs the receipt lists as public: no trace line names one.
            listed = {tuple(item.split("/", 1)) for field in ("subagent_logs", "session_logs") for item in row["receipt"].get(field) or []
                      if isinstance(item, str) and "/sha256:" in item}
            entry = index[row["object"]] = {"tag": row["tag"], "traces": [list(pair) for pair in sorted(trailers | listed)]}
            changed = True
        withdrawn = {item for item in row["receipt"].get("withdrawn") or [] if isinstance(item, str) and "/sha256:" in item}
        for sid, digest in entry["traces"]:
            if out.get((sid, digest.split(":", 1)[1]), {}).get("disposition") != "withdrawn":  # a withdrawal stands, whichever tag says it
                out[sid, digest.split(":", 1)[1]] = {"tag": row["tag"], "disposition": "withdrawn" if f"{sid}/{digest}" in withdrawn else "public"}
        # A withdrawn log that only a manifest lists (a subagent's, a session's current one) is named by no trace line:
        # the receipt's own list is what says so (until 2026-12-02 it was read only for the logs the lines name).
        for item in withdrawn:
            sid, digest = item.split("/", 1)
            out[sid, digest.split(":", 1)[1]] = {"tag": row["tag"], "disposition": "withdrawn"}
        # A log the receipt lists as sealed again before its upload: the name its line gives is not public, the other is.
        for item in row["receipt"].get("resealed") or []:
            if isinstance(item, str) and (m := re.fullmatch(r"([^/]+)/sha256:([0-9a-f]{64})=(sha256:[0-9a-f]{64})", item)):
                sid, named, again = m.groups()
                if out.get((sid, named), {}).get("disposition") != "withdrawn":
                    out[sid, named] = {"tag": row["tag"], "disposition": "resealed", "as": again}
                    out.setdefault((sid, again.split(":", 1)[1]), {"tag": row["tag"], "disposition": "public"})
    if changed and not read_only:
        try:
            save(s, path, index)
        except OSError:
            pass
    return out


_PUBLISHED: dict = {}


def published_urls(s: Services) -> dict[tuple[str, str], str]:
    """(session, log) -> URL for every log on record as public: the reader for what a session's manifest does not
    say. Until 2026-12-02 a promotion wrote each log's URL into its manifest in a commit of its own; the writer that
    moves `main` to the commit itself writes none, and the URL of a log is read from a publication fact of this
    machine or from a release tag this repository has (the address follows from the log's own name). A withdrawal
    on record stands over either. Read once a command, and again when a publication is recorded."""
    facts = facts_dir(s) / "publications.jsonl"
    try:
        st = facts.stat()
        stamp = (st.st_size, st.st_mtime_ns)
    except OSError:
        stamp = None
    key = (str(s.state.STATE), str(s.repo.REPO))
    kept = _PUBLISHED.get(key)
    if kept and kept[0] == stamp:
        return kept[1]
    tagged = kept[2] if kept else released(s)
    import trace_publication
    out, again = trace_publication.public_locations(publications(s), tagged, s.traces.log_url)
    _PUBLISHED[key] = (stamp, out, tagged, again)
    return out


def resealed(s: Services) -> dict[tuple[str, str], str]:
    """(session, log) -> the log it was sealed again as before its upload, for every log on record as such: a
    publication fact of this machine or a release tag's receipt. The log a commit names is then public under that
    other name alone (published_urls gives its URL), and is itself in the private archive."""
    published_urls(s)
    return _PUBLISHED[str(s.state.STATE), str(s.repo.REPO)][3]


def latest(s: Services, rev: str | None = None) -> dict | None:
    """The record of the promotion that made REV `main` (default: the remote's `main` as this repository last saw
    it), from wherever that promotion left it: the release tag on the commit, or, for a promotion of the earlier
    writer, the newest summary under llm-dlc/artifacts in the commit's own tree. None when there is neither."""
    commit = git(s, "rev-parse", "-q", "--verify", f"{rev or f'refs/remotes/{REMOTE}/{MAIN}'}^{{commit}}").stdout.decode().strip()
    if not commit:
        return None
    for row in release_tags(s):
        if row["commit"] == commit:
            return {"commit": commit, "by": "release tag", "where": row["tag"], "record": row["receipt"]}
    names = git(s, "ls-tree", "-r", "--name-only", commit, "--", promotion_records.ARTIFACTS + "/").stdout.decode().splitlines()
    summaries = sorted((n for n in names if n.rsplit("/", 1)[-1].startswith("promotion-") and n.endswith(".json")),
                       key=lambda n: n.rsplit("/", 1)[-1])
    if not summaries:
        return None
    raw = git_objects.read(partial(git, s), "blob", f"{commit}:{summaries[-1]}").stdout
    try:
        return {"commit": commit, "by": "summary in the tree", "where": summaries[-1], "record": json.loads(raw)}
    except ValueError:
        return None


def cmd_show(s: Services, args: list[str]) -> int:
    """`sync.py release show [REV] [--json]`: the record of the promotion that made REV `main`."""
    as_json = "--json" in args
    args = [a for a in args if a != "--json"]
    if len(args) > 1:
        return usage()
    found = latest(s, args[0] if args else None)
    if found is None:
        print(f"no promotion is recorded for {args[0] if args else f'{REMOTE}/{MAIN}'} in this repository: neither a release tag on "
              f"the commit nor a summary under {promotion_records.ARTIFACTS} in its tree (a tag is fetched with `jj git fetch --remote {REMOTE}`)", file=sys.stderr)
        return 1
    if as_json:
        print(json.dumps(found, indent=1))
        return 0
    doc = found["record"]
    print(f"{found['commit'][:12]}: recorded by a {found['by']}, {found['where']}")
    if found["by"] == "release tag":
        test = doc["test"]
        print(f"  {doc['stage']} promotion {doc['id']}: {REMOTE}/{MAIN} {doc['base'][:12]} -> {doc['commit'][:12]}, {doc['expected']['commits']} commit(s), "
              f"tree {doc['tree'][:12]}")
        print(f"  trace logs: {doc['held']['trace_logs']}; originals: {doc['held']['originals']}; job gaps: {doc['held']['job_gaps']}; "
              f"withdrawn: {len(doc['withdrawn'])}")
        for line in doc.get("resealed") or []:  # SESSION/sha256:AS-NAMED=sha256:AS-PUBLISHED
            name, _, public = line.partition("=")
            print(f"  sealed again before its upload: {name.split('/')[0][:8]}/{name.split(':')[-1][:12]} is published as {public.split(':')[-1][:12]} "
                  "(approved values put back, values of review kinds nobody approved redacted)")
        print("  default run: " + (f"tree {test['covering_run']['tree'][:12]}, {test['covering_run']['when']} ({test['covering_run']['tally']})"
                                   if test["covering_run"] else f"skipped: {test['skipped']}"))
        print(f"  inventory: {doc['inventory']['digest']} (occurrence {doc['inventory']['occurrence']})")
    else:
        source, evidence = doc.get("source") or {}, doc.get("evidence") or {}
        print(f"  promotion {doc.get('id')} of the earlier writer: {source.get('commits')} commit(s) up to {str(source.get('frozen'))[:12]}, "
              f"with a record commit on top; trace logs {evidence.get('trace_logs')}")
    return 0


def pilot(s: Services, days: float = 7) -> dict:
    """The pilot's measurements in one place: custody, redaction decisions, the cuts made by this writer, and what a
    person or an agent had to do by hand."""
    import transfers
    cuts = [d for p in sorted(releases(s).glob("*.json")) if p.name != "index.json" and (d := _load(p)) and d.get("schema") == STATE_SCHEMA]
    done = [d for d in cuts if d.get("stage") == "promoted"]
    took = sorted(d["timing_seconds"]["eligible_cut_to_main"] for d in done if "eligible_cut_to_main" in (d.get("timing_seconds") or {}))
    pick = lambda q: took[min(len(took) - 1, int(q * len(took)))] if took else None
    interventions = transfers.interventions(days)
    rehearsed = [d for p in sorted((s.state.STATE / "rehearsals").glob("*.json")) if (d := _load(p)) and d.get("result") == "promoted on the stand-ins"]
    return {"days": days, "custody": transfers.custody(days), "redaction": decision_lag(s, days), "transfers": transfers.report(days),
            "rehearsals": [{"id": d["id"], "commits": (d.get("expected") or {}).get("commits"), "published": (d.get("work") or {}).get("published"),
                            "scans": (d.get("work") or {}).get("scans"),
                            "eligible_cut_to_main_seconds": (d.get("timing_seconds") or {}).get("eligible_cut_to_main")} for d in rehearsed],
            "cuts": {"promoted": len(done), "open": len(cuts) - len(done), "eligible_cut_to_main_seconds_p50": pick(0.5),
                     "eligible_cut_to_main_seconds_p95": pick(0.95),
                     "work": [{"id": d["id"], **(d.get("work") or {}), "gate_seconds": (d.get("timing_seconds") or {}).get("gate"),
                               "tests": "skipped" if (d.get("gate") or {}).get("skipped") else "ran here" if (d.get("gate") or {}).get("ran_here") else "covered"}
                              for d in done]},
            "interventions": {"count": len(interventions), "per_promotion": round(len(interventions) / len(done), 2) if done else None,
                              "attention_now": len(transfers.attention())}}


def cmd_pilot(s: Services, args: list[str]) -> int:
    as_json = "--json" in args
    args = [a for a in args if a != "--json"]
    days = float(args[1]) if len(args) == 2 and args[0] == "--days" else 7.0
    if args and not (len(args) == 2 and args[0] == "--days"):
        return usage()
    doc = pilot(s, days)
    if as_json:
        print(json.dumps(doc, indent=1, default=str))
        return 0
    c, r, cuts = doc["custody"] or {}, doc["redaction"] or {}, doc["cuts"]
    print(f"the last {days:g} day(s) on this machine")
    print(f"  seal to verified custody: p50 {c.get('seal_to_verified_seconds_p50')} s, p95 {c.get('seal_to_verified_seconds_p95')} s "
          f"over {c.get('verified_objects', 0):,} object(s); {c.get('pending_objects', 0):,} pending, by age {c.get('pending_bytes_by_age')}")
    print(f"  seal to redaction decision: p50 {r.get('seal_to_decision_seconds_p50')} s, p95 {r.get('seal_to_decision_seconds_p95')} s over "
          f"{r.get('decided', 0):,} of {r.get('sealed', 0):,} sealed log(s); within a minute: {r.get('within_a_minute')}; now {r.get('now')}")
    print(f"  eligible cut to main: p50 {cuts['eligible_cut_to_main_seconds_p50']} s, p95 {cuts['eligible_cut_to_main_seconds_p95']} s over "
          f"{cuts['promoted']} promotion(s) of this writer ({cuts['open']} not finished), apart from the time a test run took")
    for r in doc["rehearsals"]:
        print(f"  rehearsed on stand-ins, {r['id']}: {r['commits']} commit(s), {r['published']} log(s) published, {r['scans']} read by the "
              f"scanner, eligible cut to main {r['eligible_cut_to_main_seconds']} s")
    print(f"  interventions by hand: {doc['interventions']['count']} ({doc['interventions']['per_promotion']} a promotion); "
          f"{doc['interventions']['attention_now']} case(s) need judgment now")
    print("  requests, retries by cause and the peak in flight: python3 llm-dlc/tools/transfers.py report")
    return 0


def cmd_facts(s: Services, args: list[str]) -> int:
    """`sync.py release facts [--restore] [--json]`: what this machine's fact files hold beside what the archive's
    sealed batches hold. Without `--restore` it reads and says what a restore would add. With it, the records the
    files lack are added: recovery, for a person or a run's watcher, after the state folder was lost or on a machine
    that takes over."""
    if set(args) - {"--restore", "--json"}:
        return usage()
    try:
        doc = restore_facts(s, "--restore" in args)
    except Exception as e:
        print(f"the archive's facts could not be read: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    doc["here"] = {"bindings": len(bindings(s)), "publications": len(_read(s, "publications.jsonl"))}
    if "--json" in args:
        print(json.dumps(doc, indent=1, sort_keys=True))
    else:
        print(f"facts in the private archive: {doc['batches']} sealed batch(es) read, {doc['sealed']['bindings']:,} binding(s) and "
              f"{doc['sealed']['publications']:,} publication record(s)"
              + (f"; {doc['pending']} batch(es) of this machine are not verified in the store yet" if doc["pending"] else ""))
        for line in doc["unreadable"][:20]:
            print(f"  not read: {line}")
        if doc["store"]:
            print(f"  the store could not be listed ({doc['store']}): this is what the journal and the cache know of")
        verb = "added" if doc["written"] else "lacking here"
        print(f"{verb}: {doc['lacking']['bindings']:,} binding(s), {doc['lacking']['publications']:,} publication record(s), "
              f"{doc['withdrawals_lacking']} of them withdrawals. This machine now holds {doc['here']['bindings']:,} binding(s) and "
              f"{doc['here']['publications']:,} publication record(s)"
              + ("" if doc["written"] or not sum(doc["lacking"].values()) or not doc["whole"] else ". `sync.py release facts --restore` adds them"))
        if not doc["whole"]:
            print("  not everything the archive holds could be read"
                  + (f" ({doc['pending']} batch(es) sealed on this machine wait for the store: `python3 llm-dlc/tools/artifacts.py upload --drain` "
                     "sends them)" if doc["pending"] else "")
                  + ": a restore adds all of it or nothing, since a record of a publication without the take-down after it would say the log "
                  "is public" + (". Nothing was added" if "--restore" in args else ""))
        if doc["of_unknown_sessions"]:
            print(f"  left where they are: {doc['of_unknown_sessions']:,} record(s) of a publication or a take-down, of sessions this checkout "
                  "has no manifest of")
    return 1 if doc["unreadable"] or doc["store"] or ("--restore" in args and not doc["whole"]) else 0


def cmd_render(s: Services, args: list[str]) -> int:
    """`sync.py release render`: bring this checkout's generated pages up to what is on record, as an ordinary
    change. Each session's manifest takes the URL of every log a publication fact or a release tag says is public,
    each release tag gets its public summary under llm-dlc/artifacts, and the summaries, the metrics, the index and
    the overview are rendered from them (`sync.py sync`). It is never part of a promotion: a page that is behind is
    a rendering job, and the release it would describe is already verified. Commit what it changed like any change."""
    from factory.landing.writer_workspace import configured
    authority = configured(s.repo.REPO)
    if args:
        if not authority or args[0] != "--sessions" or not all(re.fullmatch(r"[a-zA-Z0-9_-]+", sid) for sid in args[1:]):
            return usage()
        import trace_publisher
        trace_publisher.render_sessions(s, set(args[1:]), authority.page_check()[0])
        return 0
    urls, manifests, touched = published_urls(s), s.traces.all_manifests(), 0
    for sid, m in manifests.items():
        on_disk = json.loads(s.traces.manifest_path(sid).read_text())
        if not authority and on_disk != m:
            s.traces.save_manifest(sid, m)
            touched += 1
    written = 0
    for row in release_tags(s):
        doc, ident = row["receipt"], row["receipt"]["id"]
        rel = f"{promotion_records.ARTIFACTS}/{ident[:4]}/{ident[4:6]}/{ident[6:8]}/release-{ident}.json"
        summary = {"schema": promotion_records.SUMMARY_SCHEMA, "kind": "release", "id": ident,
                   "source": {"base": doc["base"], "frozen": doc["commit"], "frozen_tree": doc["tree"], "commits": doc["expected"]["commits"],
                              "jobs": doc["expected"]["jobs"], "tag": row["tag"]},
                   "evidence": {"availability": "verified", "trace_logs": doc["held"]["trace_logs"],
                                "originals": doc["held"]["originals"], "gaps": doc["held"]["job_gaps"]},
                   "archive": {"occurrence": doc["inventory"]["occurrence"], "digest": doc["inventory"]["digest"], "read": doc["inventory"]["read"]},
                   "disposition": "published", "policy": doc["policy"], "stage": doc["stage"]}
        text = json.dumps(summary, indent=1, sort_keys=True) + "\n"
        if problems := promotion_records.summary_problems(summary, len(text.encode())):
            print(f"not rendered: the summary of {row['tag']} is not one that may be published: " + "; ".join(problems), file=sys.stderr)
            return 1
        path = s.repo.REPO / rel
        if not path.exists() or path.read_text() != text:
            path.parent.mkdir(parents=True, exist_ok=True)
            s.state.atomic_write(path, text)
            written += 1
    if authority:
        import trace_publisher
        redact = s.state.Redactor()
        states = s.state.sync_cache(redact)
        trace_publisher.refresh_metrics(s, set(), redact, states, complete=True)
        trace_publisher.render_elsewhere(s, set(), redact, states, complete=True, refused=authority.page_check()[0])
        s.traces.write_index()
        states.save()
    else:
        s.operations.cmd_sync([])
    print(f"rendered: {touched} manifest(s) took the URLs on record ({len(urls):,} log(s) are on record as public), {written} release "
          "summary file(s) written, and the summaries, the metrics, the index and the overview were rendered. Commit it like any change")
    return 0


# --------------------------------------------------------------------------- beside the receipt of an earlier writer

def compare(new: dict, old: dict) -> dict:
    """What the release inventory says beside what a promotion of the earlier writer recorded
    (`itl-promotion-inventory/v1`), member by member. A v1 trace is `SESSION/<12 hex>`: it is resolved to a full
    digest only when exactly one trailer of that session in the range begins with it, and an ambiguous or
    unmatched one is listed, never guessed."""
    out = {"schema": "itl-release-shadow/v1", "old": old.get("promotion"), "old_schema": old.get("schema")}
    mine, theirs = {m["commit"] for m in new["members"]["commits"]}, {c["commit"] for c in old["commits"]}
    out["commits"] = {"same": len(mine & theirs), "only_new": sorted(mine - theirs), "only_old": sorted(theirs - mine)}
    jobs_new = {j for m in new["members"]["commits"] for j in m["jobs"]}
    jobs_old = {j for c in old["commits"] for j in c["jobs"]}
    out["jobs"] = {"same": len(jobs_new & jobs_old), "only_new": sorted(jobs_new - jobs_old), "only_old": sorted(jobs_old - jobs_new)}
    by_session: dict[str, list[dict]] = {}
    for t in (t for t in new["members"]["traces"] if t["kind"] not in LISTED):  # an earlier inventory was of trace lines alone
        by_session.setdefault(t["session"], []).append(t)
    matched, ambiguous, unmatched, differs = set(), [], [], []
    for disposition in ("public", "withdrawn"):
        for name in old["trace_logs"].get(disposition, []):
            sid, _, prefix = name.rpartition("/")
            found = [t for t in by_session.get(sid, []) if t["digest"].split(":", 1)[1].startswith(prefix)]
            if len(found) > 1:
                ambiguous.append(name)
            elif not found:
                unmatched.append(name)
            else:
                matched.add((sid, found[0]["digest"]))
                if found[0]["disposition"] != disposition:
                    differs.append(f"{sid}/{found[0]['digest']}: {disposition} then, {found[0]['disposition']} now")
    extra = sorted(f"{t['session']}/{t['digest']}" for t in new["members"]["traces"]
                   if t["kind"] not in LISTED and (t["session"], t["digest"]) not in matched)
    out["traces"] = {"same": len(matched), "only_new": extra, "only_old": sorted(unmatched), "ambiguous_prefixes": sorted(ambiguous),
                     "disposition_differs": differs}
    occ_new = {o["occurrence"]: o for o in new["members"]["originals"]}
    occ_old = {o["id"]: o for o in old["originals"]["occurrences"]}
    later = sorted(i for i in occ_new if i not in occ_old and i[:16] > (old.get("promotion") or "")[:16])
    out["originals"] = {"same": len(set(occ_new) & set(occ_old)), "only_old": sorted(set(occ_old) - set(occ_new)),
                        "only_new_sealed_since": len(later), "only_new_other": sorted(set(occ_new) - set(occ_old) - set(later)),
                        "state_differs": sorted(f"{i}: {occ_old[i]['state']} then, {occ_new[i]['custody']} now" for i in set(occ_new) & set(occ_old)
                                                if occ_old[i]["state"] != occ_new[i]["custody"])}
    gaps_new, gaps_old = {g["job"] for g in new["members"]["job_gaps"]}, set(old["originals"].get("gaps") or [])
    out["job_gaps"] = {"same": len(gaps_new & gaps_old), "only_new": sorted(gaps_new - gaps_old), "only_old": sorted(gaps_old - gaps_new)}
    out["unaccounted"] = (len(out["commits"]["only_new"]) + len(out["commits"]["only_old"]) + len(out["jobs"]["only_new"]) + len(out["jobs"]["only_old"])
                          + len(extra) + len(unmatched) + len(ambiguous) + len(differs) + len(out["originals"]["only_old"])
                          + len(out["originals"]["only_new_other"]) + len(out["job_gaps"]["only_new"]) + len(out["job_gaps"]["only_old"]))
    return out


def summary(doc: dict, shadow: dict | None = None) -> str:
    e, h = doc["expected"], doc["held"]
    test = doc["test"]["covering_run"]
    lines = [f"# Release inventory {doc['frozen'][:12]}", "",
             f"`{doc['repository']}`: {doc['base'][:12]} -> {doc['frozen'][:12]}, tree {doc['tree'][:12]}. Inventory {doc['digest'][:19]}…, {doc['schema']}.",
             "", "## Expected, from Git", "",
             f"{e['commits']} commit(s) ({e['merges']} merge(s)), {e['trailers']} trace line(s) naming {e['trace_snapshots']} snapshot(s) of {e['sessions']} "
             f"session(s), {e['legacy_trailers']} trace line(s) from before logs were named by their hash, {e['jobs']} job result(s).",
             "", "## Held", "",
             f"Traces by disposition: {h['traces'] or 'none'}; their bytes: {h['trace_bytes'] or 'none'}.",
             f"Originals by state of their bytes: {h['originals'] or 'none'}; {h['job_gaps']} job(s) are disclosed gaps. "
             + (f"Note: {doc['archive_note']}." if doc.get("archive_note") else ""),
             f"Commit bindings: {h['bindings']}.",
             "Default run: " + (f"a passed run covers the tree (tree {test['tree'][:12]}, {test['when']})." if test else "no passed run covers the tree."),
             "", f"## Open: {len(doc['open'])}", ""]
    lines += [f"- {item}" for item in doc["open"][:40]] + ([f"- ... and {len(doc['open']) - 40} more"] if len(doc["open"]) > 40 else [])
    lines.append(f"\n{'CLOSED: every expected member has a receipt, and a run covers the tree.' if doc['closed'] else 'NOT CLOSED.'}")
    if shadow:
        lines += ["", f"## Beside promotion {shadow['old']} ({shadow['old_schema']})", ""]
        for part in ("commits", "jobs", "traces", "originals", "job_gaps"):
            row = shadow[part]
            lines.append(f"- {part}: {row['same']} the same; " + "; ".join(
                f"{key.replace('_', ' ')}: {len(value) if isinstance(value, list) else value}" for key, value in row.items() if key != "same"))
            for key, value in row.items():
                if isinstance(value, list) and value:
                    lines += [f"    - {key.replace('_', ' ')}: {v}" for v in value[:10]] + ([f"    - ... and {len(value) - 10} more"] if len(value) > 10 else [])
        lines.append(f"\n{shadow['unaccounted']} difference(s) not accounted for.")
    return "\n".join(lines) + "\n"


def cmd_inventory(s: Services, args: list[str]) -> int:
    """`sync.py release inventory ...`: read-only, and it reads no working copy."""
    as_json = "--json" in args
    args = [a for a in args if a != "--json"]
    options = dict(zip(args[::2], args[1::2]))
    if len(args) % 2 or set(options) - {"--rev", "--base", "--of"} or not ({"--rev", "--of"} & set(options)):
        print("usage: sync.py release inventory (--rev REV [--base REV] | --of PROMOTION) [--json]", file=sys.stderr)
        return 2
    with s.repo.read_only_jj():
        try:
            shadow = old = None
            if "--of" in options:
                receipt, old = promotion_records.old_promotion(s, options["--of"])
                base, head, manifests_at = receipt["base"], receipt["frozen"], receipt.get("candidate")
            else:
                import checkpoint
                head = checkpoint.resolve(s, options["--rev"])["commit"]
                base = checkpoint.resolve(s, options["--base"])["commit"] if "--base" in options else remote_ref(s, MAIN)
                manifests_at = None
                if base is None or not have(s, base) or not is_ancestor(s, base, head):
                    print(f"no inventory: {(base or 'no ' + MAIN)[:12]} is not an ancestor of {head[:12]} in this repository", file=sys.stderr)
                    return 1
            doc = inventory(s, base, head, manifests_at)
            if old is not None:
                shadow = compare(doc, old)
        except (RuntimeError, ValueError) as e:
            print(f"no inventory: {e}", file=sys.stderr)
            return 1
    print(json.dumps({"inventory": doc, **({"shadow": shadow} if shadow else {})}, indent=1) if as_json else summary(doc, shadow))
    return 0
