#!/usr/bin/env python3
"""The private archive of original outputs: capture, custody, and reads.

A producer (the verification runner, the collector, a loop, the trace tools) hands the bytes it made to
`capture` before it shortens, replaces or deletes them. The bytes are sealed once into a spool on this
machine's disk, outside the checkout, with a full private inventory; a restartable uploader then puts
them in a private R2 bucket, reads them back, and only then calls them `remote_verified`. Any project
agent can list and fetch them afterwards, from this machine or from a fresh one that has nothing but
the bucket. See llm-dlc/specification.md ("Original outputs") for the contract.

  occurrence   one capture of one logical output: a job attempt's logs, a run's records, a segment of a
               session transcript. Its id is made here (time and random bits), so two captures of the
               same path, or of identical bytes, are two occurrences.
  object       stored bytes, named by the SHA-256 of the original (uncompressed) bytes they hold: a
               whole file, a part of a large one, a pack of small ones, or a manifest. Never rewritten.
  manifest     the private inventory of an occurrence: every member's path, type, mode, length and
               SHA-256, and where its bytes are. Its own SHA-256 is the occurrence's inventory digest.
  receipt      the immutable remote record of a verified occurrence. Receipts and manifests are all a
               fresh machine needs to rebuild the catalog.

Custody states, per occurrence: expected -> locally_sealed -> transferring -> remote_verified, and
retryable_error, missing_input, integrity_failure. Nothing here deletes a stored byte, locally or
remotely: expiry and remote deletion are off for this rollout.

What nobody should read any more is marked, not deleted. A person withdraws named occurrences (`withdraw`,
refused from an agent's session): each is then out of the upload queue, out of `list`, and refused by `fetch`,
here at once and on every other machine once the uploader has published its mark (`withdrawn/DATE/ID.json`).
A redacted log is closed to readers when it is withdrawn from publication or when the rules in use would
still change it (`closures/DIGEST.gzip/1.json`, then `2.json` and so on: a reader asks for them by name,
with no listing); one closed by the rules is opened again when they pass it. A mark is a small immutable record like a receipt. The bytes a mark covers stay where they are until a
person removes them from the bucket: what a mark stops is every read through these tools.

Access classes are buckets, since a prefix cannot keep a bucket-wide reader out: `ordinary` (job logs,
outputs, diffs, records: every project agent reads it) and `restricted` (source transcripts, private
run records, backups of itl's journals, and anything not yet classified: the watcher's private analysis
only, except that a person at a terminal can fetch a backup). Neither is bound to the public Worker that
serves redacted traces.

Commands (python3 llm-dlc/tools/artifacts.py COMMAND ...):
  capture PATH --kind KIND --logical NAME [--run R] [--job J] [--attempt N] [--session S]
          [--source REV] [--stream KEY] [--partial] [--expect PATH ...]
                        seal a file, a folder, or (with --stream) what an append-only file gained
  missing --kind KIND --logical NAME --reason TEXT [...]
                        record an output that never materialized or was lost, with what is known of it
  upload [--drain [--stay] | --loop] [--limit N] [--workers N]
                        put sealed objects in the store, read them back, write receipts: one pass, or
                        (--drain) passes until nothing is left to do now, as the spool's one uploader;
                        with --stay it waits out retries, as the service a capture starts does. Every
                        request is admitted by the host's transfer budget (transfers.py)
  status [--json]       custody: bytes and counts by state, oldest unverified, disk headroom, retries
  list [--run R] [--job J] [--attempt N] [--session S] [--source REV] [--digest D] [--kind K]
       [--captured WHEN] [--include-attempts] [--remote-only] [--json]
  show ID [--json]      one occurrence: its receipt, state and where it can be read
  fetch ID --to DIR [--prefix]
                        fetch, verify and lay out an occurrence's members under DIR (offline when cached);
                        --prefix on a stream segment restores the file as it was at that capture
  analyze ID --purpose TEXT [--verify-snapshot SHA256]
                        safe derived facts about a restricted occurrence (lengths, counts, digests);
                        the id and the purpose are logged, and no content is printed
  withdraw [ID ...] [--run R] [--job J] [--session S] [--source REV] [--kind K] [--digest D]
           --reason TEXT [--dry-run] [--yes]
                        mark occurrences captured on this machine as withdrawn: out of the queue, out of
                        `list`, refused by `fetch`. A person's command, at a terminal: an agent's session
                        is refused, and may only look (--dry-run). Nothing is deleted
  recover               register what a crash left sealed on disk but not in the journal
  canary                exercise the real store on made-up bytes: custody, a restore from an empty cache,
                        and the access policy of each credential and of the public Worker
  verify [ID ...]       re-hash the spool's copies (and with --remote, read the store's again)

Environment: ITL_ORIGINALS_HOME (the spool and journal; default ~/.local/share/in-the-loop/originals),
ITL_ORIGINALS_CACHE (a reader's private cache; default reader-cache inside an alternate archive,
or ~/.cache/in-the-loop/originals-cache for the machine's own archive),
ITL_ORIGINALS_STORE (`dir:PATH` for a store on disk, as the tests use; default R2 with the tokens in
~/.config/in-the-loop/r2-originals-*), ITL_ORIGINALS_OFF=1 (capture does nothing: the rollback switch).

Under a test harness (a `test_*.py` file, `python -m unittest`, pytest, and whatever they start) capture does
nothing either, unless the test names an archive of its own with ITL_ORIGINALS_HOME: a test seals nothing into
this machine's archive, however it was started. ITL_DEFAULT_CHECKOUT names the checkout whose code the host's
uploader runs (default: the jj workspace named `default`).

Standard library only.
"""
from __future__ import annotations

import argparse
import contextlib
import gzip
import fcntl
import hashlib
import hmac
import http.client
import io
import json
import os
import re
import secrets
import shutil
import socket
import sqlite3
import stat as stat_
import sys
import time
import urllib.parse
import weakref
import zlib
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree

MANIFEST_SCHEMA = "itl-original-manifest/v1"
OCCURRENCE_SCHEMA = "itl-occurrence/v1"
BUCKETS = {"ordinary": "in-the-loop-originals", "restricted": "in-the-loop-originals-restricted"}
CREDENTIALS = Path.home() / ".config" / "in-the-loop"
# What each credential may do, and which class it reads: the writer is the uploader's alone.
CREDENTIAL_FILES = {"writer": "r2-originals-writer", "ordinary": "r2-originals-reader",
                    "restricted": "r2-originals-restricted-reader"}
# Kinds whose bytes every project agent may read. Any other kind is restricted until someone classifies it here:
# unclassified bytes are received into restricted custody, never into ordinary.
ORDINARY_KINDS = frozenset({
    "job-logs", "job-outputs", "job-diff", "job-result", "job-workdir", "job-run", "example-records",
    "selector-cases", "trace-log", "decisions", "checkpoint-receipt", "promotion-receipt", "promotion-inventory",
    "promotion-gate", "canary", "proof-replay-input",
    # The release inventory's records (promotion.py): commit ids, session ids, digests, URLs and counts, nothing a log holds.
    "release-facts", "release-inventory", "release-receipt",
})
RESTRICTED_KINDS = frozenset({"session-transcript", "run-record", "watcher-record", "canary-restricted", "itl-backup"})
PERSONS_KINDS = frozenset({"itl-backup"})  # of these, what a person at a terminal may fetch, to have it back on a new machine
STATES = ("expected", "locally_sealed", "transferring", "remote_verified", "retryable_error", "missing_input",
          "integrity_failure", "withdrawn")
WITHDRAWAL_SCHEMA = "itl-withdrawal/v1"
CLOSURE_SCHEMA = "itl-closure/v1"
MARKS_MAX = 64           # the closure marks one object may have: closed and opened again this often, and no more
SMALL_MAX = 1 << 20      # a file under this goes into a pack with its siblings
PACK_MAX = 32 << 20      # a pack is closed once it holds this much
PART_MAX = 256 << 20     # a larger file is stored as parts of at most this, each an object of its own
READ = 1 << 20
GZIP_LEVEL = 6           # as the trace logs: same input, same bytes (mtime=0)
RESERVE = 2 << 30        # free disk a capture leaves alone, so the machine's other work is not starved
LEASE_SECONDS = 900
STAY_SECONDS = 6 * 3600  # how long an uploader started on demand stays for work that is waiting out a retry
STAY_POLL = 60.0         # the longest it sleeps between looks at what is due: the place is free meanwhile
RECEIPT_RETRY = 300.0    # how often it tries again a receipt that failed after its objects were verified


def handover_due(loaded: str | None, installed: str | None) -> bool:
    """An unreadable checkout cannot supply a successor."""
    return installed is not None and installed != loaded


def drain_wait(now: float, until: float, due: float | None, pending: bool) -> float | None:
    """Seconds to the next look, or None to leave. The limit is checked between passes."""
    if now >= until:
        return None
    if due is None:
        if not pending:
            return None
        due = now + RECEIPT_RETRY  # a receipt or mark has no object clock of its own
    return max(1.0, min(due - now, STAY_POLL))


def home() -> Path:
    return Path(os.environ.get("ITL_ORIGINALS_HOME") or Path.home() / ".local/share/in-the-loop/originals")


def run_records_id(folder: Path) -> list | None:
    """A workspace's folder of run records: its real path, and the device and inode that tell it from a later one there."""
    try:
        st = folder.stat()
    except FileNotFoundError:
        return None
    return [str(folder.resolve()), st.st_dev, st.st_ino] if stat_.S_ISDIR(st.st_mode) else None


def run_records_there(which: list) -> bool:
    """Whether a noted folder can be read and is still that very one: not gone, replaced or a link since then."""
    try:
        return run_records_id(Path(which[0])) == which
    except OSError:
        return False


def note_run_records(which: list) -> Path:
    """Note that this archive waits for a folder's run records (sync.seal_run_records). Each commit has a note of its own."""
    text = json.dumps(which).encode()
    note = home() / "run-records-owed" / f"{hashlib.sha256(text).hexdigest()}-{secrets.token_hex(8)}.json"
    write_durably(note, text)
    return note


def run_records_notes(which: list) -> list[Path]:
    return list((home() / "run-records-owed").glob(hashlib.sha256(json.dumps(which).encode()).hexdigest() + "-*.json"))


def run_records_owed() -> list[list]:
    """The folders that are noted, each once. A note that can't be read, or that no longer has the content its name was made
    from, stands for its folder and is never `there`. So does the place of the notes itself."""
    place, owed = home() / "run-records-owed", {}
    try:
        notes = sorted(note for note in place.iterdir() if note.suffix == ".json")
    except FileNotFoundError:
        return []
    except OSError:
        return [[str(place), None, None]]
    for note in notes:
        try:
            text = note.read_bytes()
        except FileNotFoundError:
            continue  # settled meanwhile
        except OSError:
            text = b""
        digest = note.name.split("-")[0]
        if hashlib.sha256(text).hexdigest() == digest:
            owed[digest] = json.loads(text)
        else:
            owed[note.name] = [str(note), None, None]
    return list(owed.values())


def _reader_cache(cache: Path | None = None) -> tuple[Path, bool]:
    """Location and whether this is the new default for another archive.

    Existing explicit caches have their own history. The new default cannot assume that an empty
    catalogue means open: earlier readers kept even their refusals in the machine's cache.
    """
    ordinary = Path.home() / ".cache/in-the-loop/originals-cache"
    chosen = cache or os.environ.get("ITL_ORIGINALS_CACHE")
    if os.environ.get("ITL_ORIGINALS_HOME", "").isspace() or (chosen and str(chosen).isspace()):
        raise Unavailable("archive and cache locations cannot be blank")
    try:
        if not names_other_archive():
            return Path(chosen or ordinary), False
        # Compare names, including a link at the ordinary location, without opening its contents.
        reserved = ordinary.resolve()
        archive = home().resolve()
        default = archive / "reader-cache"
        path = Path(chosen) if chosen else default
        if path.is_relative_to(ordinary) or path.is_relative_to(reserved) or archive.is_relative_to(reserved):
            raise Unavailable("an alternate archive needs its own cache")
        if not chosen and path.is_symlink():
            raise Unavailable("an alternate archive's default cache cannot be a link")
        resolved = path.resolve()
        if resolved.is_relative_to(reserved) or reserved.is_relative_to(resolved):
            raise Unavailable("an alternate archive needs a separate, unambiguous cache")
        try:
            mode = resolved.stat().st_mode
        except FileNotFoundError:
            pass
        else:
            if not stat_.S_ISDIR(mode) or not os.access(resolved, os.R_OK | os.X_OK):
                raise Unavailable("the alternate archive cache is not a readable directory")
            for part in ("catalog", "catalog/ordinary", "catalog/ordinary/occurrences", "catalog/ordinary/restricted",
                         "catalog/ordinary/withdrawn", "catalog/ordinary/closures", "catalog/restricted",
                         "objects", "objects/ordinary", "objects/restricted", "checks", "raw", "facts-read"):
                if (resolved / part).is_symlink():
                    raise Unavailable("the alternate archive cache contains a redirected folder")
        return resolved, resolved == default
    except (OSError, RuntimeError, ValueError) as e:
        raise Unavailable("cannot locate the alternate archive cache") from e


def cache_home() -> Path:
    return _reader_cache()[0]


def _cache_path(root: Path, path: Path, isolated: bool) -> Path:
    """Check the item too, since a link below a private cache could redirect a single read or write."""
    if isolated and (not path.is_relative_to(root) or path.resolve() != path):
        raise Unavailable("the alternate archive cache redirects this item")
    return path


def machines_own() -> Path:
    """This machine's own archive, which no variable names."""
    return Path.home() / ".local/share/in-the-loop/originals"


def names_other_archive() -> bool:
    """Whether ITL_ORIGINALS_HOME names an archive that is not this machine's own: a test's, a rehearsal's."""
    named = os.environ.get("ITL_ORIGINALS_HOME")
    return bool(named) and Path(named).resolve() != machines_own().resolve()


from transfer_budget import under_test
import transfer_budget


def off() -> bool:
    """Capture does nothing: the rollback switch (ITL_ORIGINALS_OFF), and any test harness that did not name an
    archive of its own. Until 2026-12-02 a test file run by hand, outside the runner that sets the switch, sealed
    made-up records into this machine's archive; the sealing of logs was closed to it then (sync.seal_logs takes
    only a client's own session), and since 2026-12-03 nothing a test does reaches the machine's own archive."""
    return bool(os.environ.get("ITL_ORIGINALS_OFF")) or (under_test() and not names_other_archive())


# --------------------------------------------------------------------------- whose code the host's uploader runs

CODE_FILES = ("artifacts.py", "transfer_budget.py")


def code_digest(tools: Path | None = None) -> str | None:
    """The SHA-256 of the uploader's code in a tools folder (this file's by default); None when it cannot be read."""
    folder = Path(tools) if tools is not None else Path(__file__).resolve().parent
    h = hashlib.sha256()
    try:
        for name in CODE_FILES:
            data = (folder / name).read_bytes()
            # The old launcher must stay usable. Compare the code the new process would load,
            # under the same logical names as LOADED_CODE, even from another checkout.
            header = data.partition(b"\n")[2] if data.startswith(b"#!") else data
            if header.startswith(b'"""Moved to '):
                target = f"build/publication/archive/{name}"
                if folder.parts[-2:] != ("llm-dlc", "tools") or not header.startswith(f'"""Moved to {target}.'.encode()):
                    return None
                source = folder.resolve().parents[1] / target
                if not source.is_file() or source.resolve() != source:
                    return None
                data = source.read_bytes()
            h.update(name.encode() + b"\0" + data + b"\0")
    except (OSError, RuntimeError):
        return None
    return h.hexdigest()


LOADED_CODE = code_digest()  # what this process runs, read when it started: the files may change under it
_DEFAULT_CHECKOUT: list = []


def default_checkout() -> Path | None:
    """The checkout whose code the host's uploader runs: ITL_DEFAULT_CHECKOUT, else the jj workspace named
    `default` of the repository this file is in. None when neither says (a copy outside any repository)."""
    if os.environ.get("ITL_DEFAULT_CHECKOUT"):
        return Path(os.environ["ITL_DEFAULT_CHECKOUT"])
    if not _DEFAULT_CHECKOUT:
        import subprocess
        try:
            r = subprocess.run(["jj", "--ignore-working-copy", "workspace", "root", "--name", "default"], capture_output=True, text=True,
                               cwd=Path(__file__).resolve().parent, timeout=60)
            _DEFAULT_CHECKOUT.append(Path(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None)
        except (OSError, subprocess.SubprocessError):
            _DEFAULT_CHECKOUT.append(None)
    return _DEFAULT_CHECKOUT[0]


def hosts_code() -> tuple[Path, str] | None:
    """(artifacts.py, its code's digest) in the default checkout, when this process serves the archive the default
    checkout's code is for: the machine's own, or any archive once ITL_DEFAULT_CHECKOUT is named (a test, a
    rehearsal). None otherwise, and when that code cannot be read."""
    if names_other_archive() and not os.environ.get("ITL_DEFAULT_CHECKOUT"):
        return None
    root = default_checkout()
    tool = root / "llm-dlc" / "tools" / "artifacts.py" if root else None
    digest = code_digest(tool.parent) if tool is not None and tool.is_file() else None
    return (tool, digest) if digest else None


# What the host's uploader takes from whoever starts it: where things are on this host, and nothing of the
# starter's own (an agent's session marks, a budget of its own, a state folder of its own, a credential).
SERVICE_KEEPS = ("HOME", "PATH", "USER", "LOGNAME", "LANG", "TZ", "XDG_STATE_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_CONFIG_HOME",
                 "XDG_RUNTIME_DIR", "SSL_CERT_FILE", "SSL_CERT_DIR", "HTTPS_PROXY", "https_proxy", "NO_PROXY", "no_proxy")


def service_env() -> dict[str, str]:
    """The environment of an uploader started for this spool. For the machine's own archive it is the host's:
    the variables that say where things are, and none of the starter's (until 2026-12-03 the uploader kept the
    environment of whoever started it, so a session's ITL_TRANSFERS_HOME or ITL_TRANSFER_REQUESTS gave the host's
    uploader slots nobody else counted). An archive that was named (a test's, a rehearsal's) is served under the
    names it was given: its ITL_ variables go with it."""
    env = {k: v for k, v in os.environ.items() if k in SERVICE_KEEPS or k.startswith("LC_")}
    if names_other_archive():
        env.update({k: v for k, v in os.environ.items() if k.startswith("ITL_")})
    return env


def uploader_state() -> dict | None:
    """The uploader that stays on this spool, None when none does: what it recorded when it started (`pid`, `code`,
    `tool`, `started_at`; nothing, for one from before 2026-12-03), the default checkout's code (`default_code`),
    and `stale`, whether it runs other code than that."""
    import fcntl
    try:
        with open(home() / "stayer.lock", "rb") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return None  # the place is free: nobody stays
            except BlockingIOError:
                pass
        try:
            record = json.loads((home() / "uploader.json").read_text())
        except (OSError, ValueError):
            record = {}
    except OSError:
        return None
    theirs = hosts_code()
    return {**{k: record.get(k) for k in ("pid", "code", "tool", "started_at")}, "default_code": theirs[1] if theirs else None,
            "default_tool": str(theirs[0]) if theirs else None, "stale": bool(theirs) and record.get("code") != theirs[1]}


def now() -> datetime:
    return datetime.now(timezone.utc)


def iso(t: datetime | None = None) -> str:
    return (t or now()).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_id(t: datetime | None = None) -> str:
    """An occurrence id: when it was made, to the second and then to the microsecond, and 40 random bits, so ids
    sort in the order they were made. Neither a time nor a path names an occurrence."""
    t = t or now()
    return f"{t.strftime('%Y%m%dT%H%M%SZ')}-{t.microsecond:06d}{secrets.token_hex(5)}"


def id_date(occurrence: str) -> str:
    return f"{occurrence[:4]}/{occurrence[4:6]}/{occurrence[6:8]}"


def access_of(kind: str) -> str:
    return "ordinary" if kind in ORDINARY_KINDS else "restricted"


def transcript_key(path: Path) -> str | None:
    """The stream a client's transcript file is sealed under, or None for a file that is not in a client's own
    session store (a test's, a copy): Claude Code's by its place under ~/.claude/projects, a Codex rollout by name,
    and an Antigravity (agy) transcript by its place under ~/.gemini/antigravity-cli/brain."""
    path = Path(path).resolve()
    claude, codex = (Path.home() / ".claude" / "projects").resolve(), (Path.home() / ".codex").resolve()
    agy = (Path(os.environ.get("AGY_HOME") or Path.home() / ".gemini" / "antigravity-cli") / "brain").resolve()
    if claude in path.parents:
        return f"claude/{path.relative_to(claude).as_posix()}"
    if codex in path.parents:
        return f"codex/{path.name}"
    return f"agy/{path.relative_to(agy).as_posix()}" if agy in path.parents else None


def canonical(doc) -> bytes:
    return (json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode()


def sha256_file(path: Path, limit: int | None = None) -> tuple[str, int]:
    h, n = hashlib.sha256(), 0
    with open(path, "rb") as f:
        while limit is None or n < limit:
            data = f.read(READ if limit is None else min(READ, limit - n))
            if not data:
                break
            h.update(data)
            n += len(data)
    return h.hexdigest(), n


def fsync_dir(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def install(tmp: Path, dest: Path) -> bool:
    """Put a finished temporary file at dest, durably, unless dest is already there (then tmp is dropped).
    Whether it was installed. A name is the hash of its content, so a file already there is the same file."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(tmp, dest)
        made = True
    except FileExistsError:
        made = False
    os.unlink(tmp)
    fsync_dir(dest.parent)
    return made


def write_durably(path: Path, data: bytes, replace: bool = True) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{secrets.token_hex(4)}")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    if replace:
        os.replace(tmp, path)
        fsync_dir(path.parent)
    else:
        install(tmp, path)


# Already-compressed content gains nothing from gzip; told by its first bytes, so the same content always gets
# the same encoding and so the same object name.
_PACKED = (b"\x1f\x8b", b"PK\x03\x04", b"\x28\xb5\x2f\xfd", b"\xfd7zXZ", b"\x89PNG", b"\xff\xd8\xff", b"BZh")


def encoding_for(first: bytes) -> str:
    return "identity" if first.startswith(_PACKED) else "gzip"


def object_key(digest: str, encoding: str) -> str:
    return f"objects/sha256/{digest[:2]}/{digest}.{'gz' if encoding == 'gzip' else 'raw'}"


class ManifestError(Exception):
    """A manifest that cannot be laid out safely: an escaping path, an ambiguous member, bytes that do not match."""


class SpoolFull(OSError):
    """A capture that would take the disk under its reserve. Nothing was acknowledged; the source must be kept."""


class Unavailable(Exception):
    """Evidence that cannot be read now: missing, unverified, restricted, or damaged. Says which."""


# --------------------------------------------------------------------------- stores

class StoreError(Exception):
    """A request the store did not answer usefully: retried later. Never carries a key or a signature. `status` is
    the HTTP status when the store answered with one, `retry_after` the seconds a provider asked for, and
    `uncertain` says a write went out and its answer did not come back, so the store may hold the object."""

    def __init__(self, message: str, status: int | None = None, retry_after: float | None = None, uncertain: bool = False) -> None:
        super().__init__(message)
        self.status, self.retry_after, self.uncertain = status, retry_after, uncertain


class LeaseLost(Exception):
    """An object's lease was no longer its worker's when the budget admitted the request: another worker has the
    object, and nothing was sent."""


def _transfers():
    return transfer_budget


class Budgeted:
    """A store whose every request is admitted by the host's transfer budget and measured (transfers.py): a put
    holds a write slot, a read holds its slot until its body is closed, and each is one line of the measurements,
    with how it ended. Everything else is the store's own."""

    def __init__(self, store, endpoint: str | None = None) -> None:
        self.store = store
        self.endpoint = endpoint or f"{'r2' if isinstance(store, R2Store) else 'dir'}:{getattr(store, 'bucket', '?')}"

    def __getattr__(self, name):
        return getattr(self.store, name)

    def put_if_absent(self, key: str, path: Path, digest: str | None = None, attempt: int = 1, admitted=None) -> bool:
        """`admitted` is asked once the slot is held and before a byte moves: the caller starts its lease's clock
        there, and when it answers no (the lease ran out during the wait, and the object is another worker's) the
        put is not sent (LeaseLost)."""
        with _transfers().budget().admit(self.endpoint, "PUT", write=True, size=os.path.getsize(path), attempt=attempt) as slot:
            if admitted is not None and not admitted():
                slot.record["outcome"] = "not sent"
                raise LeaseLost(key)
            made = self.store.put_if_absent(key, path, digest)
            slot.record["outcome"] = "ok" if made else "exists"
            return made

    def open(self, key: str, size: int | None = None):
        """`size`, when the caller knows about how much it will read: a read over the budget's large size leaves a
        slot to the small requests, as a large write does (until 2026-12-02 only a write could be large, and four
        reads of large objects took every slot while a receipt waited)."""
        slot = _transfers().budget().admit(self.endpoint, "GET", size=size)
        try:
            body = self.store.open(key)
        except BaseException as e:
            slot.done(_transfers().classify(e), detail=str(e))
            raise
        if body is None:
            slot.done("absent")
            return None
        return _Counted(body, slot)

    def size(self, key: str) -> int | None:
        with _transfers().budget().admit(self.endpoint, "HEAD") as slot:
            n = self.store.size(key)
            slot.record["outcome"] = "absent" if n is None else "ok"
            return n

    def list(self, prefix: str):
        with _transfers().budget().admit(self.endpoint, "LIST"):
            return iter(list(self.store.list(prefix)))


class _Counted:
    """A body being read under the budget: its slot is given back, and its bytes counted, when it is closed."""

    def __init__(self, body, slot) -> None:
        self.body, self.slot, self.n = body, slot, 0

    def read(self, n: int = -1) -> bytes:
        try:
            data = self.body.read(n)
        except BaseException as e:
            self.slot.done(_transfers().classify(e), size=self.n, detail=type(e).__name__)
            raise
        self.n += len(data)
        return data

    def close(self) -> None:
        self.body.close()
        self.slot.done("ok", size=self.n)


def budgeted(store):
    return store if isinstance(store, Budgeted) else Budgeted(store)


class DirStore:
    """A store on disk, one folder per bucket: what the tests and the local rehearsals use. `faults` lets a test
    make it fail the way a network does."""

    def __init__(self, root: Path, bucket: str, readonly: bool = False) -> None:
        self.root, self.bucket, self.readonly = Path(root) / bucket, bucket, readonly
        self.faults: dict[str, object] = {}

    def _fault(self, op: str, key: str) -> None:
        fault = self.faults.get(op)
        if fault and (fault is True or (callable(fault) and fault(key))):
            raise StoreError(f"{op} failed (injected)", uncertain=op == "put-after")

    def put_if_absent(self, key: str, path: Path, digest: str | None = None) -> bool:
        if self.readonly:
            raise StoreError("PUT refused: read-only credential")
        self._fault("put", key)
        dest = self.root / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(f".{dest.name}.{secrets.token_hex(4)}")
        shutil.copyfile(path, tmp)
        try:
            os.link(tmp, dest)
            made = True
        except FileExistsError:
            made = False
        os.unlink(tmp)
        self._fault("put-after", key)  # the object is there, the answer is lost
        return made

    def open(self, key: str):
        self._fault("get", key)
        try:
            return open(self.root / key, "rb")
        except FileNotFoundError:
            return None

    def size(self, key: str) -> int | None:
        self._fault("head", key)
        try:
            return (self.root / key).stat().st_size
        except FileNotFoundError:
            return None

    def list(self, prefix: str):
        self._fault("list", prefix)
        base = self.root
        for path in sorted(base.rglob("*")) if base.exists() else []:
            key = path.relative_to(base).as_posix()
            if path.is_file() and key.startswith(prefix) and not path.name.startswith("."):
                yield key, path.stat().st_size


class R2Store:
    """One R2 bucket through its S3 API, signed with AWS Signature Version 4, streaming both ways. It can create
    an object if none is there, read, size and list: it has no way to overwrite or delete. Errors name the
    status and S3 error code only."""

    def __init__(self, credential: Path, bucket: str, probing: bool = False) -> None:
        """`probing`: a bucket the credential's file does not name, asked only to see the store refuse (canary)."""
        values = {}
        for line in credential.read_text().splitlines():
            key, eq, value = line.partition("=")
            if eq:
                values[key.strip()] = value.strip()
        if not re.fullmatch(r"[0-9a-f]{32}", values.get("account_id", "")):
            raise StoreError(f"{credential.name}: no Cloudflare account id")
        if not probing and bucket not in [b.strip() for b in values.get("buckets", bucket).split(",")]:
            raise StoreError(f"{credential.name} is not for bucket {bucket}")
        self.host, self.bucket = f"{values['account_id']}.r2.cloudflarestorage.com", bucket
        self._key, self._secret = values.get("access_key_id", ""), values.get("secret_access_key", "")

    def _signed(self, method: str, path: str, query: dict[str, str], headers: dict[str, str], payload: str) -> dict:
        at = now()
        amz, day = at.strftime("%Y%m%dT%H%M%SZ"), at.strftime("%Y%m%d")
        headers = {**headers, "host": self.host, "x-amz-date": amz, "x-amz-content-sha256": payload}
        canon = {k.lower(): " ".join(str(v).split()) for k, v in headers.items()}
        names = sorted(canon)
        q = "&".join(f"{urllib.parse.quote(k, safe='-_.~')}={urllib.parse.quote(v, safe='-_.~')}" for k, v in sorted(query.items()))
        request = "\n".join([method, path, q, *(f"{k}:{canon[k]}" for k in names), "", ";".join(names), payload])
        scope = f"{day}/auto/s3/aws4_request"
        to_sign = "\n".join(["AWS4-HMAC-SHA256", amz, scope, hashlib.sha256(request.encode()).hexdigest()])
        key = f"AWS4{self._secret}".encode()
        for part in (day, "auto", "s3", "aws4_request"):
            key = hmac.new(key, part.encode(), hashlib.sha256).digest()
        signature = hmac.new(key, to_sign.encode(), hashlib.sha256).hexdigest()
        return {**headers, "Authorization": f"AWS4-HMAC-SHA256 Credential={self._key}/{scope}, "
                                             f"SignedHeaders={';'.join(names)}, Signature={signature}"}, q

    def _request(self, method: str, key: str, query: dict[str, str] | None = None, headers: dict[str, str] | None = None,
                 body=None, payload: str = hashlib.sha256(b"").hexdigest(), timeout: float = 300):
        path = "/" + urllib.parse.quote(f"{self.bucket}/{key}" if key else self.bucket, safe="/-_.~")
        signed, q = self._signed(method, path, query or {}, headers or {}, payload)
        conn = http.client.HTTPSConnection(self.host, timeout=timeout)
        try:
            conn.request(method, path + (f"?{q}" if q else ""), body=body, headers=signed)
            return conn, conn.getresponse()
        except (OSError, http.client.HTTPException) as e:
            conn.close()
            # A write that went out and was not answered may have been stored: the origin is asked before it is sent again.
            raise StoreError(f"R2 {method}: {type(e).__name__}", uncertain=method == "PUT") from None

    @staticmethod
    def _failed(method: str, response) -> StoreError:
        code = re.search(rb"<Code>([A-Za-z]{1,64})</Code>", response.read(4096) or b"")
        try:
            after = float(response.getheader("Retry-After") or "")
        except ValueError:
            after = None
        return StoreError(f"R2 {method}: HTTP {response.status}" + (f" {code.group(1).decode()}" if code else ""),
                          status=response.status, retry_after=after)

    def put_if_absent(self, key: str, path: Path, digest: str | None = None) -> bool:
        digest = digest or sha256_file(path)[0]
        with open(path, "rb") as f:
            conn, r = self._request("PUT", key, body=f, payload=digest, headers={
                "content-length": str(os.fstat(f.fileno()).st_size), "content-type": "application/octet-stream",
                "if-none-match": "*"})
        with contextlib.closing(conn):
            if r.status in (200, 201):
                r.read()
                return True
            if r.status == 412:
                r.read()
                return False
            raise self._failed("PUT", r)

    def open(self, key: str):
        conn, r = self._request("GET", key)
        if r.status == 200:
            return _Body(conn, r)
        with contextlib.closing(conn):
            if r.status == 404:
                r.read()
                return None
            raise self._failed("GET", r)

    def size(self, key: str) -> int | None:
        conn, r = self._request("HEAD", key)
        with contextlib.closing(conn):
            r.read()
            if r.status == 200:
                return int(r.getheader("content-length") or 0)
            if r.status == 404:
                return None
            raise StoreError(f"R2 HEAD: HTTP {r.status}", status=r.status)

    def list(self, prefix: str):
        token = None
        while True:
            query = {"list-type": "2", "prefix": prefix, **({"continuation-token": token} if token else {})}
            conn, r = self._request("GET", "", query=query)
            with contextlib.closing(conn):
                if r.status != 200:
                    raise self._failed("LIST", r)
                root = ElementTree.fromstring(r.read())
            ns = root.tag.partition("}")[0] + "}" if root.tag.startswith("{") else ""
            for item in root.iter(f"{ns}Contents"):
                yield item.findtext(f"{ns}Key"), int(item.findtext(f"{ns}Size") or 0)
            token = root.findtext(f"{ns}NextContinuationToken")
            if not token:
                return


class _Body:
    """A response being read, and the connection it keeps open until it is closed."""

    def __init__(self, conn, response) -> None:
        self.conn, self.response = conn, response

    def read(self, n: int = -1) -> bytes:
        data = self.response.read(n) if n >= 0 else self.response.read()
        if len(data) < n and self.response.length:
            raise http.client.IncompleteRead(data, self.response.length)
        return data

    def close(self) -> None:
        self.response.close()
        self.conn.close()


def read_all(store, key: str) -> bytes | None:
    r = store.open(key)
    if r is None:
        return None
    with contextlib.closing(r):
        try:
            return r.read()
        except (OSError, http.client.HTTPException) as e:
            raise StoreError(f"read failed: {type(e).__name__}") from None


def store_for(access: str, role: str = "reader"):
    """The store of an access class, with the writer's credential (the uploader) or the class's reader. With
    ITL_ORIGINALS_STORE=dir:PATH, folders on disk stand in for the buckets."""
    bucket = BUCKETS[access]
    where = os.environ.get("ITL_ORIGINALS_STORE", "")
    if where.startswith("dir:"):
        # A folder stands in for the store only of an archive that was named with it. With this machine's own journal
        # an uploader would put its sealed objects in the folder and record each as verified in the store, with a
        # receipt that names the real bucket: a promotion would count them, and their local copies become releasable.
        if not names_other_archive():
            raise Unavailable("ITL_ORIGINALS_STORE names a folder that stands in for the store, and the archive is this machine's own "
                              "(ITL_ORIGINALS_HOME names no other): what it sealed would be recorded as verified in the store. "
                              "Nothing was read or sent")
        return Budgeted(DirStore(Path(where[4:]), bucket, readonly=role != "writer"))
    credential = CREDENTIALS / CREDENTIAL_FILES["writer" if role == "writer" else access]
    if not credential.exists():
        raise Unavailable(f"no credential here to {'write' if role == 'writer' else 'read'} the {access} archive "
                          f"({credential.name} is not in {CREDENTIALS})")
    return Budgeted(R2Store(credential, bucket))


def read_verified(store, key: str, digest: str, encoding: str, raw_bytes: int | None, to: Path | None = None, size: int | None = None) -> str:
    """Read an object back from the store and compare the original bytes it decodes to with their name and length:
    "ok", "absent", or "mismatch". The bytes are the store's own, read with a credential; a size or an ETag is not
    asked. With `to`, the stored bytes are kept there once they are shown to match. `size` (else the original
    length) tells the budget how large the read is."""
    r = store.open(key, size=size if size is not None else raw_bytes) if isinstance(store, Budgeted) else store.open(key)
    if r is None:
        return "absent"
    h, n = hashlib.sha256(), 0
    unpack = zlib.decompressobj(wbits=31) if encoding == "gzip" else None
    tmp = to.with_name(f".{to.name}.{secrets.token_hex(4)}") if to else None
    out = None
    try:
        # The body holds one of the host's request slots until it is closed: it is closed whatever fails after this,
        # the making of the file it is kept in included. A cache folder that could not be written left the slot taken
        # for the life of the process, and four such reads stopped every transfer on the host.
        with contextlib.closing(r):
            if tmp:
                tmp.parent.mkdir(parents=True, exist_ok=True)
                out = open(tmp, "wb")
            while True:
                try:
                    data = r.read(READ)
                except (OSError, http.client.HTTPException) as e:
                    raise StoreError(f"read failed: {type(e).__name__}") from None
                if not data:
                    break
                if out:
                    out.write(data)
                try:
                    raw = unpack.decompress(data) if unpack else data
                except zlib.error:
                    return "mismatch"
                h.update(raw)
                n += len(raw)
        if unpack:
            try:
                raw = unpack.flush()
            except zlib.error:
                return "mismatch"
            h.update(raw)
            n += len(raw)
            if not unpack.eof:
                return "mismatch"
        if h.hexdigest() != digest or (raw_bytes is not None and n != raw_bytes):
            return "mismatch"
        if out:
            out.flush()
            os.fsync(out.fileno())
            out.close()
            out = None
            os.replace(tmp, to)
            tmp = None
        return "ok"
    finally:
        if out:
            out.close()
        if tmp and tmp.exists():
            tmp.unlink()


# --------------------------------------------------------------------------- the spool and its journal

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS objects (
  access TEXT NOT NULL, digest TEXT NOT NULL, encoding TEXT NOT NULL, role TEXT NOT NULL,
  raw_bytes INTEGER NOT NULL, stored_bytes INTEGER NOT NULL, stored_sha256 TEXT NOT NULL,
  state TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, last_error TEXT, next_try REAL NOT NULL DEFAULT 0,
  lease_owner TEXT, lease_until REAL NOT NULL DEFAULT 0, sealed_at TEXT NOT NULL, verified_at TEXT,
  lease_gen INTEGER NOT NULL DEFAULT 0, priority INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (access, digest, encoding));
CREATE TABLE IF NOT EXISTS occurrences (
  id TEXT PRIMARY KEY, access TEXT NOT NULL, kind TEXT NOT NULL, state TEXT NOT NULL, status TEXT NOT NULL,
  run TEXT, session TEXT, job TEXT, attempt INTEGER, logical TEXT NOT NULL, source TEXT,
  manifest TEXT, raw_bytes INTEGER NOT NULL DEFAULT 0, members INTEGER NOT NULL DEFAULT 0,
  captured_at TEXT NOT NULL, verified_at TEXT, last_error TEXT, record TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS occurrences_job ON occurrences (job, attempt);
CREATE INDEX IF NOT EXISTS occurrences_state ON occurrences (state);
CREATE TABLE IF NOT EXISTS needs (occurrence TEXT NOT NULL, digest TEXT NOT NULL, encoding TEXT NOT NULL,
  PRIMARY KEY (occurrence, digest, encoding));
CREATE INDEX IF NOT EXISTS needs_object ON needs (digest, encoding);
CREATE TABLE IF NOT EXISTS streams (key TEXT PRIMARY KEY, generation INTEGER NOT NULL, offset INTEGER NOT NULL,
  prefix_sha256 TEXT NOT NULL, occurrence TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS attempts (job TEXT NOT NULL, attempt INTEGER NOT NULL, started_at TEXT NOT NULL,
  PRIMARY KEY (job, attempt));
CREATE TABLE IF NOT EXISTS events (n INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, subject TEXT NOT NULL,
  event TEXT NOT NULL, detail TEXT);
CREATE TABLE IF NOT EXISTS withdrawals (occurrence TEXT PRIMARY KEY, at TEXT NOT NULL, by TEXT NOT NULL,
  cause TEXT NOT NULL, reason TEXT NOT NULL, prior TEXT NOT NULL, published_at TEXT, lifted_at TEXT);
CREATE TABLE IF NOT EXISTS closures (n INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL UNIQUE, access TEXT NOT NULL,
  digest TEXT NOT NULL, encoding TEXT NOT NULL, state TEXT NOT NULL, cause TEXT NOT NULL, reason TEXT NOT NULL,
  by TEXT NOT NULL, at TEXT NOT NULL, published_at TEXT);
CREATE INDEX IF NOT EXISTS closures_object ON closures (digest, encoding);
"""


def person_at_terminal() -> bool:
    """Loaded when a person withdraws records. The uploader, which stays for hours, never asks (CODE_FILES)."""
    from factory.base import person
    return person.at_terminal()


def local_marks(occurrence: str | None = None, log: tuple[str, str] | None = None):
    """What this machine's journal says of an occurrence (its withdrawal in force, or None) or of an ordinary
    object named by (digest, encoding) (its closure marks, oldest first), read without opening the journal for
    writing: a reader asks before it takes bytes from the spool or the cache. A machine with no journal, or one
    from before there were marks, knows of none."""
    path = home() / "journal.sqlite"
    if not path.exists():
        return None if occurrence is not None else []
    try:
        db = sqlite3.connect(f"file:{urllib.parse.quote(str(path))}?mode=ro", uri=True, timeout=30)
        db.row_factory = sqlite3.Row
        try:
            if occurrence is not None:
                row = db.execute("SELECT * FROM withdrawals WHERE occurrence=? AND lifted_at IS NULL", (occurrence,)).fetchone()
                return dict(row) if row else None
            return [dict(r) for r in db.execute("SELECT * FROM closures WHERE access='ordinary' AND digest=? AND encoding=? ORDER BY n", log)]
        finally:
            db.close()
    except sqlite3.Error:
        return None if occurrence is not None else []


def last_verified(kind: str) -> str | None:
    """The logical name of the newest occurrence of a kind that the store gave back unchanged, as this machine's journal
    knows. Read without opening the journal for writing."""
    path = home() / "journal.sqlite"
    if not path.exists():
        return None
    with contextlib.closing(sqlite3.connect(f"file:{urllib.parse.quote(str(path))}?mode=ro", uri=True, timeout=30)) as db:
        row = db.execute("SELECT logical FROM occurrences WHERE kind=? AND state='remote_verified' ORDER BY id DESC LIMIT 1", (kind,)).fetchone()
    return row[0] if row else None


class TraceClosures:
    """Read current ordinary trace closures through one read-only journal connection per operation."""

    def __init__(self):
        self.db = None
        self.identity = None
        self.close = None

    def gzip_size(self, sha):
        """Measured length from ordinary archive ingress. This is metadata only, never proof of custody."""
        if self.closed(sha) or self.db is None:
            return None
        row = self.db.execute(
            "SELECT stored_bytes FROM objects WHERE digest=? AND access='ordinary' AND encoding='gzip'", (sha,)
        ).fetchone()
        return row[0] if row else None

    def closed(self, sha: str, *, refresh: bool = False, strict: bool = False) -> bool:
        # A reader may already have learned a closure from the remote store.
        marks = []
        cache, isolated = _reader_cache()
        if isolated and not re.fullmatch(r"[0-9a-f]{64}", sha):
            raise Unavailable("cannot check closure without the full object digest")
        catalog = _cache_path(cache, cache / "catalog/ordinary/closures" / f"{sha}.gzip", isolated)
        if catalog.is_dir():
            try:
                marks = [json.loads(_cache_path(cache, p, isolated).read_bytes()) for p in catalog.glob("*.json")]
            except (OSError, ValueError) as exc:
                raise Unavailable(f"cannot determine cached archive closure of {sha}") from exc
        path = home() / "journal.sqlite"
        try:
            st = path.stat()
        except FileNotFoundError:
            return self._closed(marks, sha, refresh, strict, isolated)
        try:
            if self.identity != (st.st_dev, st.st_ino):
                if self.close:
                    self.close()
                self.db = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True, timeout=30)
                self.db.row_factory = sqlite3.Row
                self.close = weakref.finalize(self, self.db.close)
                self.identity = (st.st_dev, st.st_ino)
            rows = self.db.execute("SELECT id,state,cause FROM closures WHERE access='ordinary' AND digest=? AND encoding='gzip'", (sha,))
            local = [dict(row) for row in rows]
            if closing(local):
                return True
            return self._closed(marks + local, sha, refresh, strict, isolated)
        except sqlite3.Error as exc:
            raise Unavailable(f"cannot determine archive closure of {sha}") from exc

    def encoding(self, sha):
        """The compressed digest and raw length bound by the ordinary seal."""
        if self.db is None:
            return None
        row = self.db.execute("SELECT stored_sha256,raw_bytes FROM objects WHERE access='ordinary' AND digest=? AND encoding='gzip'",
                              (sha,)).fetchone()
        return tuple(row) if row else None

    @staticmethod
    def _closed(marks, sha, refresh, strict, isolated):
        mark = closing(marks)
        if (mark is None and isolated) or (mark and refresh and mark["cause"] != "withdrawn"):
            # A remote refusal can be lifted. The reader checks subsequent marks
            # before handing out bytes. For an alternate archive even local copies
            # must wait for its own check, including when no marks are cached.
            try:
                return Reader(offline=not refresh).closed(sha) is not None
            except (Unavailable, StoreError, OSError, ValueError):
                if strict:
                    raise
                return True
        return mark is not None


def closing(marks) -> dict | None:
    """The mark that closes an object, from every mark known of it, None when it is open: a withdrawal closes for
    good whatever came after it, and otherwise the last mark made decides (ids sort by when they were made)."""
    marks = sorted((m for m in marks if m and m.get("id")), key=lambda m: m["id"])
    for m in marks:
        if m.get("state") == "closed" and m.get("cause") == "withdrawn":
            return m
    return marks[-1] if marks and marks[-1].get("state") == "closed" else None


class ObjectWriter:
    """One object being sealed into the spool: original bytes in, stored bytes on disk, both hashed as they pass."""

    def __init__(self, archive: "Archive", access: str, encoding: str, role: str) -> None:
        self.archive, self.access, self.encoding, self.role = archive, access, encoding, role
        self.tmp = archive.tmp / f"{os.getpid()}.{secrets.token_hex(6)}"
        self.file = open(self.tmp, "wb")
        self.stored, self.stored_bytes = hashlib.sha256(), 0
        self.raw, self.raw_bytes = hashlib.sha256(), 0
        self.gz = gzip.GzipFile(filename="", mode="wb", compresslevel=GZIP_LEVEL, fileobj=self, mtime=0) \
            if encoding == "gzip" else None

    def write(self, data: bytes) -> int:  # the stored side: what the gzip stream, or add(), writes to disk
        self.stored.update(data)
        self.stored_bytes += len(data)
        return self.file.write(data)

    def flush(self) -> None:
        self.file.flush()

    def add(self, data: bytes) -> None:
        self.raw.update(data)
        self.raw_bytes += len(data)
        (self.gz or self).write(data)

    def seal(self) -> dict:
        try:
            if self.gz:
                self.gz.close()
            self.file.flush()
            os.fsync(self.file.fileno())
        finally:
            self.file.close()
        info = {"digest": self.raw.hexdigest(), "encoding": self.encoding, "role": self.role,
                "raw_bytes": self.raw_bytes, "stored_bytes": self.stored_bytes, "stored_sha256": self.stored.hexdigest()}
        self.archive.install_object(self.tmp, self.access, info)
        return info

    def abort(self) -> None:
        with contextlib.suppress(OSError):
            self.file.close()
        with contextlib.suppress(OSError):
            self.tmp.unlink()


class Archive:
    """The spool on this machine and its journal. One per process or thread: each holds its own connection."""

    def __init__(self, root: Path | None = None, handed_over: bool = False) -> None:
        """`handed_over`: the connection is used by one thread and closed by another once that one has ended (a pass's
        workers, closed by the pass). SQLite refuses that close unless it is told the connection changes hands."""
        self.root = Path(root or home())
        self.tmp, self.intake = self.root / "tmp", self.root / "intake"
        for d in (self.root, self.tmp, self.intake, self.root / "spool"):
            d.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.db = sqlite3.connect(self.root / "journal.sqlite", timeout=60, isolation_level=None, check_same_thread=not handed_over)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")  # an acknowledged capture survives a power cut
        self.db.executescript(SCHEMA_SQL)
        # A journal made before 2026-12-02 lacks the lease's generation and the priority: added where missing. A
        # process of an earlier version beside this one reads and writes the columns it knows, and nothing else.
        have = {r[1] for r in self.db.execute("PRAGMA table_info(objects)")}
        for column in ("lease_gen", "priority"):
            if column not in have:
                with contextlib.suppress(sqlite3.OperationalError):  # another process added it meanwhile
                    self.db.execute(f"ALTER TABLE objects ADD COLUMN {column} INTEGER NOT NULL DEFAULT 0")
        self.worker = f"{socket.gethostname()}:{os.getpid()}:{secrets.token_hex(3)}"

    def close(self) -> None:
        self.db.close()

    @contextlib.contextmanager
    def transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        self.db.execute("COMMIT")

    def event(self, subject: str, event: str, detail: str | None = None) -> None:
        self.db.execute("INSERT INTO events (at, subject, event, detail) VALUES (?,?,?,?)", (iso(), subject, event, detail))

    def object_path(self, access: str, digest: str, encoding: str) -> Path:
        return self.root / "spool" / access / digest[:2] / f"{digest}.{'gz' if encoding == 'gzip' else 'raw'}"

    def install_object(self, tmp: Path, access: str, info: dict) -> None:
        install(tmp, self.object_path(access, info["digest"], info["encoding"]))

    # ----- capture

    def headroom(self, needed: int) -> None:
        # A landing preview can check a new archive before its first write.
        # Ask the filesystem that would hold it without creating the spool.
        directory = self.root
        while not directory.exists() and directory.parent != directory:
            directory = directory.parent
        free = shutil.disk_usage(directory).free
        reserve = int(os.environ.get("ITL_ORIGINALS_RESERVE", RESERVE))
        if free - needed < reserve:
            raise SpoolFull(f"the spool's disk has {free:,} bytes free; a capture of {needed:,} would leave less than "
                            f"the {reserve:,} reserve. Nothing was sealed: keep the source")

    def workdir_verified(self, job: str) -> bool:
        """Whether JOB's latest captured work directory (its job-workdir original, the files that differ from its
        source commit) is remote_verified: read back from the store, so the copy on disk can go."""
        row = self.db.execute("SELECT state FROM occurrences WHERE job=? AND kind='job-workdir' "
                              "ORDER BY attempt DESC, captured_at DESC LIMIT 1", (job,)).fetchone()
        return bool(row) and row[0] == "remote_verified"

    def begin_attempt(self, job: str, at_least: int = 0) -> int:
        """The number of a job's new attempt: one more than its last, whoever ran it on this machine, and no less
        than `at_least` (the pipeline numbers an attempt itself while this journal cannot be asked, and the next
        number given here must not fall behind it)."""
        with self.transaction():
            n = self.db.execute("SELECT COALESCE(MAX(attempt), 0) + 1 FROM attempts WHERE job=?", (job,)).fetchone()[0]
            n = max(n, int(at_least or 0))
            self.db.execute("INSERT INTO attempts VALUES (?,?,?)", (job, n, iso()))
        return n

    def record_attempt(self, job: str, number: int) -> None:
        """Take an attempt the pipeline numbered while this journal could not be asked (jobs/attempts.py): its
        originals are sealed later, under the number its folder and its receipt already carry."""
        with self.transaction():
            self.db.execute("INSERT OR IGNORE INTO attempts VALUES (?,?,?)", (job, int(number), iso()))

    def occurrence_states(self, ids) -> dict[str, dict]:
        """For each of these occurrence ids the journal knows: its custody state, kind, job and attempt. What a
        producer checks before it releases its own copy of exactly these bytes."""
        found = {}
        for occurrence in dict.fromkeys(ids):
            row = self.db.execute("SELECT state, kind, job, attempt, status FROM occurrences WHERE id=?", (occurrence,)).fetchone()
            if row:
                found[occurrence] = {"state": row["state"], "kind": row["kind"], "job": row["job"], "attempt": row["attempt"],
                                     "status": row["status"]}
        return found

    def _seal_file(self, access: str, path: Path, pack: list, objects: list, limit: int | None = None,
                   skip: int = 0, hasher=None) -> tuple[str, int, list[dict]]:
        """Seal one file's bytes (from `skip`, at most `limit`): into the open pack if it is small, else as objects
        of its own. Returns (sha256, length, parts). `hasher` is fed the same bytes (a stream's running digest)."""
        h, n, parts = hashlib.sha256(), 0, []
        with open(path, "rb") as f:
            if skip:
                f.seek(skip)
            size = os.fstat(f.fileno()).st_size - skip if limit is None else limit
            if size < SMALL_MAX:
                data = f.read(size) if limit is not None else f.read()
                h.update(data)
                if hasher:
                    hasher.update(data)
                if data:
                    if pack[0] is None:
                        pack[0] = ObjectWriter(self, access, "gzip", "pack")
                    parts.append({"pack": pack[0], "offset": pack[0].raw_bytes, "bytes": len(data)})
                    pack[0].add(data)
                    if pack[0].raw_bytes >= PACK_MAX:
                        self._close_pack(pack, objects)
                return h.hexdigest(), len(data), parts
            writer = None

            def close():
                nonlocal writer
                info, writer = writer.seal(), None
                objects.append(info)
                parts.append({"object": info["digest"], "encoding": info["encoding"], "offset": 0, "bytes": info["raw_bytes"]})
            try:
                while limit is None or n < limit:
                    data = f.read(READ if limit is None else min(READ, limit - n))
                    if not data:
                        break
                    h.update(data)
                    if hasher:
                        hasher.update(data)
                    n += len(data)
                    while data:
                        if writer is None:
                            writer = ObjectWriter(self, access, encoding_for(data), "part")
                        room = PART_MAX - writer.raw_bytes
                        writer.add(data[:room])
                        data = data[room:]
                        if writer.raw_bytes >= PART_MAX:
                            close()
                if writer is not None:
                    close()
            except BaseException:
                if writer is not None:
                    writer.abort()
                raise
        return h.hexdigest(), n, parts

    def _close_pack(self, pack: list, objects: list) -> None:
        if pack[0] is not None:
            writer, pack[0] = pack[0], None
            info = writer.seal()
            writer.info = info
            objects.append(info)

    @staticmethod
    def _settle(members: list[dict]) -> None:
        """Once every pack is sealed, a part that named its pack's writer names the pack's digest."""
        for m in members:
            for part in m.get("parts", []):
                writer = part.pop("pack", None)
                if writer is not None:
                    part["object"], part["encoding"] = writer.info["digest"], "gzip"

    def capture(self, path: Path, kind: str, logical: str, *, run: str | None = None, job: str | None = None,
                attempt: int | None = None, session: str | None = None, source: dict | None = None,
                status: str = "complete", expected: list[str] | None = None, exclude=None, notes: dict | None = None,
                access: str | None = None, deleted: list[str] | None = None, conflicts: list[str] | None = None,
                sparse: bool = False) -> dict | None:
        """Seal a file or a folder as one occurrence, and acknowledge only once it and its inventory are durable.
        `expected` names the members the producer meant to make: those not found are recorded, and the occurrence
        is partial. `exclude(relative path, is_dir)` leaves members out, by a rule the caller records in `notes`;
        with `sparse`, so are the folders that then hold no member.
        Returns the occurrence's record, or None when capture is switched off."""
        if off():
            return None
        path, access = Path(path), access or access_of(kind)
        if not path.exists() and not path.is_symlink():
            return self.missing(kind, logical, "the path was not there when its capture was asked for", run=run, job=job,
                                attempt=attempt, session=session, source=source, expected=expected, notes=notes)
        entries = []
        if path.is_dir() and not path.is_symlink():
            for base, dirs, files in os.walk(path):
                dirs.sort()
                rel_base, folders = Path(base).relative_to(path), set(dirs)
                for name in sorted(dirs + files):
                    full = Path(base) / name
                    rel = (rel_base / name).as_posix()
                    is_dir = name in folders and not full.is_symlink()
                    if exclude and exclude(rel, is_dir):
                        if is_dir:
                            dirs.remove(name)
                        continue
                    entries.append((rel, full))
            root_kind = "tree"
        else:
            entries.append((path.name, path))
            root_kind = "blob"
        self.headroom(sum(p.lstat().st_size for _, p in entries))
        members, objects, pack, total = [], [], [None], 0
        try:
            for rel, full in entries:
                st = full.lstat()
                if stat_.S_ISLNK(st.st_mode):
                    members.append({"path": rel, "type": "symlink", "target": os.readlink(full)})
                elif stat_.S_ISDIR(st.st_mode):
                    members.append({"path": rel, "type": "dir"})
                elif stat_.S_ISREG(st.st_mode):
                    digest, n, parts = self._seal_file(access, full, pack, objects)
                    total += n
                    members.append({"path": rel, "type": "file", "mode": f"{st.st_mode & 0o777:o}", "bytes": n,
                                    "sha256": digest, "parts": parts})
                else:  # a socket, a pipe, a device: no bytes to keep, and said so
                    members.append({"path": rel, "type": "other", "what": stat_.filemode(st.st_mode)[0]})
            self._close_pack(pack, objects)
        except BaseException:
            if pack[0] is not None:
                pack[0].abort()
            raise
        self._settle(members)
        if sparse:
            holding = {str(parent) for m in members if m["type"] != "dir" for parent in PurePosixPath(m["path"]).parents}
            members = [m for m in members if m["type"] != "dir" or m["path"] in holding]
        found = {m["path"] for m in members}
        absent = sorted(e for e in (expected or []) if e not in found and not any(f.startswith(e.rstrip("/") + "/") for f in found))
        record = {"raw": {"bytes": total, "sha256": members[0]["sha256"]} if root_kind == "blob" and members[0]["type"] == "file" else {"bytes": total}}
        return self._commit(kind, logical, access, root_kind, members, objects,
                            "partial" if absent or status == "partial" else "complete",
                            run=run, job=job, attempt=attempt, session=session, source=source,
                            extra={**record, "absent": absent, "deleted": sorted(deleted or []),
                                   "conflicts": sorted(conflicts or []), "notes": notes or {}})

    def capture_stream(self, path: Path, key: str, kind: str, logical: str, **meta) -> dict | None:
        """Seal what an append-only file gained since its last capture under `key`, as a segment with its offset,
        length, predecessor and the digest of the whole prefix it completes. A file that no longer starts with what
        was captured (rotated, replaced, truncated) starts a new generation, whole. None when nothing was gained."""
        if off():
            return None
        path, access = Path(path), meta.pop("access", None) or access_of(kind)
        size = path.stat().st_size
        row = self.db.execute("SELECT * FROM streams WHERE key=?", (key,)).fetchone()
        generation, offset, predecessor, reason = 1, 0, None, "first capture"
        running = hashlib.sha256()
        if row is not None:
            have, _ = sha256_file(path, row["offset"]) if size >= row["offset"] else (None, 0)
            if have == row["prefix_sha256"]:
                if size == row["offset"]:
                    return None
                generation, offset, predecessor, reason = row["generation"], row["offset"], row["occurrence"], "appended"
                with open(path, "rb") as f:  # the running digest of the prefix, to be carried through the segment
                    left = offset
                    while left:
                        data = f.read(min(READ, left))
                        running.update(data)
                        left -= len(data)
            else:
                generation = row["generation"] + 1
                reason = "truncated" if size < row["offset"] else "replaced: its first bytes are no longer those captured"
        self.headroom(size - offset)
        objects, pack = [], [None]
        try:
            digest, n, parts = self._seal_file(access, path, pack, objects, limit=size - offset, skip=offset, hasher=running)
            self._close_pack(pack, objects)
        except BaseException:
            if pack[0] is not None:
                pack[0].abort()
            raise
        members = [{"path": path.name, "type": "file", "mode": "600", "bytes": n, "sha256": digest, "parts": parts}]
        self._settle(members)
        stream = {"key": key, "generation": generation, "offset": offset, "bytes": n, "predecessor": predecessor,
                  "prefix_bytes": offset + n, "prefix_sha256": running.hexdigest(), "why": reason}
        return self._commit(kind, logical, access, "segment", members, objects, "complete", stream=stream,
                            extra={"raw": {"bytes": n, "sha256": digest}, "stream": stream, "notes": meta.pop("notes", None) or {}}, **meta)

    def seal_log(self, gz: Path, sha: str, logical: str, *, session: str | None = None, source: dict | None = None,
                 notes: dict | None = None) -> dict | None:
        """Seal a redacted trace log (a `<sha256>.jsonl.gz` snapshot) under the name its commits use: one object
        whose digest is the SHA-256 of the uncompressed log, which is what an `LLM-Trace` line carries. The store's
        key for it follows from the trailer alone (object_key(sha, "gzip")), so a reader needs no listing and no
        workspace to find the snapshot a commit names (log_from_archive). The snapshot's own gzip bytes are the
        stored form, copied into a read-only inode owned by the archive.
        Returns the occurrence's record (the one already sealed for this session and log, when there is one), or
        None when capture is switched off. A file that does not hold the content of its name is refused."""
        if off():
            return None
        if not re.fullmatch(r"[0-9a-f]{64}", sha):
            raise ManifestError(f"a trace log is named by a full SHA-256, not {sha!r}")
        # The first writer chooses the gzip encoding recorded by the journal.
        with trace_lock(self.root, sha):
            return self._seal_log(gz, sha, logical, session, source, notes)

    def _log_state(self, sha):
        """Read the closure, chosen encoding and availability for preview or sealing."""
        if (mark := self.closed("ordinary", sha, "gzip")) is not None:
            raise ManifestError(f"log {sha[:12]} is closed in the archive ({mark['cause']}, {mark['at']})")
        dest = self.object_path("ordinary", sha, "gzip")
        row = self.db.execute("SELECT * FROM objects WHERE access='ordinary' AND digest=? AND encoding='gzip'", (sha,)).fetchone()
        try:
            held = dest.stat()
            owned = held.st_nlink == 1 and not held.st_mode & 0o222
        except FileNotFoundError:
            owned = False
        reusable = owned and row is not None and sha256_file(dest)[0] == row["stored_sha256"]
        return dest, row, reusable

    def _seal_log(self, gz, sha, logical, session, source, notes):
        had = self.db.execute(
            "SELECT o.record FROM needs n JOIN occurrences o ON o.id=n.occurrence WHERE n.digest=? AND n.encoding='gzip' "
            "AND o.kind='trace-log' AND o.access='ordinary' AND o.session IS ? ORDER BY o.id LIMIT 1", (sha, session)).fetchone()
        dest, row, reusable = self._log_state(sha)
        if not reusable:
            self.headroom(Path(gz).stat().st_size)
            retain_log(Path(gz), dest, sha, row["stored_sha256"] if row else None, replace=dest.exists(), seal_root=self.root)
        if had:
            return json.loads(had["record"])
        if row is not None:
            info = {k: row[k] for k in ("digest", "encoding", "raw_bytes", "stored_bytes", "stored_sha256")} | {"role": "part"}
        else:
            stored, stored_bytes = sha256_file(dest)
            actual, raw_bytes = self._decode_hash(dest, "gzip")
            if actual != sha:
                raise ManifestError(f"the spool's copy of log {sha} does not hold the content of its name")
            info = {"digest": sha, "encoding": "gzip", "role": "part", "raw_bytes": raw_bytes, "stored_bytes": stored_bytes,
                    "stored_sha256": stored}
        raw_bytes = info["raw_bytes"]
        members = [{"path": f"{sha}.jsonl", "type": "file", "mode": "644", "bytes": raw_bytes, "sha256": sha,
                    "parts": [{"object": sha, "encoding": "gzip", "offset": 0, "bytes": raw_bytes}]}]
        return self._commit("trace-log", logical, "ordinary", "blob", members, [info], "complete", session=session, source=source,
                            extra={"raw": {"bytes": raw_bytes, "sha256": sha}, "absent": [], "deleted": [], "conflicts": [],
                                   "notes": notes or {}})

    def missing(self, kind: str, logical: str, reason: str, *, derivatives: list[dict] | None = None, lost: bool = False,
                expected: list[str] | None = None, notes: dict | None = None, **meta) -> dict | None:
        """Record an output with no bytes to keep: one that never materialized (a failed attempt's declared output)
        or, with `lost`, one known to have been produced and gone before capture. `derivatives` says what does
        survive of it (a shortened log in Git, a digest in a result) and where."""
        if off():
            return None
        return self._commit(kind, logical, meta.pop("access", None) or access_of(kind), "none", [], [], "missing",
                            extra={"raw": {"bytes": 0}, "gap": {"reason": reason, "lost": lost, "derivatives": derivatives or []},
                                   "absent": sorted(expected or []), "notes": notes or {}}, **meta)

    def _commit(self, kind, logical, access, root_kind, members, objects, status, *, run=None, job=None, attempt=None,
                session=None, source=None, extra=None, stream=None) -> dict:
        safe_member_path(logical)
        occurrence = new_id()
        manifest_info = None
        if root_kind != "none":
            listed = {(o["digest"], o["encoding"]): o for o in objects}
            manifest = canonical({"schema": MANIFEST_SCHEMA, "root": root_kind, "members": members,
                                  "objects": [{k: o[k] for k in ("digest", "encoding", "raw_bytes", "stored_bytes", "stored_sha256", "role")}
                                              for _, o in sorted(listed.items())]})
            writer = ObjectWriter(self, access, "gzip", "manifest")
            try:
                writer.add(manifest)
                manifest_info = writer.seal()
            except BaseException:
                writer.abort()
                raise
            objects = [*listed.values(), manifest_info]
        record = {"schema": OCCURRENCE_SCHEMA, "id": occurrence, "kind": kind, "access": access, "logical": logical,
                  "run": run, "session": session, "job": job, "attempt": attempt, "source": source or {},
                  "captured_at": iso(), "captured_on": socket.gethostname(), "status": status, "root": root_kind,
                  "inventory": {"sha256": manifest_info["digest"], "members": len(members),
                                "files": sum(m["type"] == "file" for m in members),
                                "encoding": "gzip", "stored_bytes": manifest_info["stored_bytes"],
                                "stored_sha256": manifest_info["stored_sha256"]} if manifest_info else None,
                  **(extra or {})}
        row = {"id": occurrence, "state": "missing_input" if status == "missing" else "locally_sealed", "record": record,
               "objects": objects, "stream": stream}
        # The intake record is on disk before the journal has it, so a crash between the two is found (recover).
        write_durably(self.intake / f"{occurrence}.json", canonical(row))
        self._journal(row)
        return record

    def _journal(self, row: dict) -> None:
        record = row["record"]
        with self.transaction():
            if self.db.execute("SELECT 1 FROM occurrences WHERE id=?", (record["id"],)).fetchone():
                return
            for o in row["objects"]:
                self.db.execute("INSERT OR IGNORE INTO objects (access, digest, encoding, role, raw_bytes, stored_bytes, "
                                "stored_sha256, state, sealed_at) VALUES (?,?,?,?,?,?,?,?,?)",
                                (record["access"], o["digest"], o["encoding"], o["role"], o["raw_bytes"], o["stored_bytes"],
                                 o["stored_sha256"], "locally_sealed", record["captured_at"]))
                if o.get("bulkVerifiedAt") and record["kind"] == "proof-replay-input":
                    self.db.execute("UPDATE objects SET state='remote_verified',verified_at=?,last_error=NULL "
                                    "WHERE access=? AND digest=? AND encoding=? AND state!='remote_verified'",
                                    (o["bulkVerifiedAt"], record["access"], o["digest"], o["encoding"]))
                self.db.execute("INSERT OR IGNORE INTO needs VALUES (?,?,?)", (record["id"], o["digest"], o["encoding"]))
                # Bytes that only withdrawn occurrences needed had left the queue: this occurrence needs them sent.
                self.db.execute("UPDATE objects SET state='locally_sealed', attempts=0, next_try=0, last_error=NULL "
                                "WHERE access=? AND digest=? AND encoding=? AND state='withdrawn'", (record["access"], o["digest"], o["encoding"]))
            self.db.execute("INSERT INTO occurrences (id, access, kind, state, status, run, session, job, attempt, logical, "
                            "source, manifest, raw_bytes, members, captured_at, record) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                            (record["id"], record["access"], record["kind"], row["state"], record["status"], record["run"],
                             record["session"], record["job"], record["attempt"], record["logical"],
                             (record["source"] or {}).get("commit"), (record["inventory"] or {}).get("sha256"),
                             record["raw"]["bytes"], (record["inventory"] or {}).get("members", 0), record["captured_at"],
                             json.dumps(record, sort_keys=True)))
            if stream := row.get("stream"):
                self.db.execute("INSERT OR REPLACE INTO streams VALUES (?,?,?,?,?)",
                                (stream["key"], stream["generation"], stream["prefix_bytes"], stream["prefix_sha256"], record["id"]))
            self.event(record["id"], row["state"], record["kind"])

    def recover(self) -> dict:
        """After a crash: journal every intake record the journal lacks, and register every sealed file in the spool
        that no record names (its capture died before its inventory was written; the producer still has the source,
        since nothing was acknowledged). A sealed file is decoded and hashed again before it is registered."""
        found = {"occurrences": 0, "orphans": 0, "damaged": []}
        for path in sorted(self.intake.glob("*.json")):
            row = json.loads(path.read_text())
            if not self.db.execute("SELECT 1 FROM occurrences WHERE id=?", (row["record"]["id"],)).fetchone():
                self._journal(row)
                found["occurrences"] += 1
        for path in sorted((self.root / "spool").glob("*/*/*")):
            access, (digest, _, ext) = path.parts[-3], path.name.partition(".")
            encoding = "gzip" if ext == "gz" else "identity"
            if self.db.execute("SELECT 1 FROM objects WHERE access=? AND digest=? AND encoding=?", (access, digest, encoding)).fetchone():
                continue
            actual, raw_bytes = self._decode_hash(path, encoding)
            if actual != digest:
                found["damaged"].append(str(path))
                continue
            stored, stored_bytes = sha256_file(path)
            with self.transaction():
                self.db.execute("INSERT OR IGNORE INTO objects (access, digest, encoding, role, raw_bytes, stored_bytes, "
                                "stored_sha256, state, sealed_at) VALUES (?,?,?,?,?,?,?,?,?)",
                                (access, digest, encoding, "orphan", raw_bytes, stored_bytes, stored, "locally_sealed", iso()))
                self.event(digest, "orphan registered", access)
            found["orphans"] += 1
        for path in self.tmp.iterdir():  # what a killed capture was writing: never acknowledged, never named
            if time.time() - path.stat().st_mtime > 3600:
                path.unlink(missing_ok=True)
        return found

    @staticmethod
    def _decode_hash(path: Path, encoding: str) -> tuple[str | None, int]:
        h, n = hashlib.sha256(), 0
        try:
            with (gzip.open(path, "rb") if encoding == "gzip" else open(path, "rb")) as f:
                while data := f.read(READ):
                    h.update(data)
                    n += len(data)
        except (OSError, EOFError, zlib.error):
            return None, n
        return h.hexdigest(), n

    # ----- upload

    DUE = "state IN ('locally_sealed','transferring','retryable_error') AND next_try<=? AND lease_until<=?"

    def _claim(self, small_first: bool = False, prioritized: bool = False) -> sqlite3.Row | None:
        """Take one object that is due, as its work starts: the attempt and the lease are committed before any byte
        moves, and the lease carries a generation, which the worker must still hold when it records the outcome
        (_settle_object). Prioritized objects first; then the oldest, or with `small_first` the smallest, which is
        how receipts-sized objects keep moving while large ones are in flight. With `prioritized`, only an object
        a caller asked for (prioritize): a caller that settles its own occurrences works those and leaves the
        backlog to the uploader. None when nothing is due."""
        at = time.time()
        order = "priority DESC, stored_bytes, sealed_at" if small_first else "priority DESC, sealed_at"
        due = self.DUE + (" AND priority>0" if prioritized else "")
        with self.transaction():
            r = self.db.execute(f"SELECT access, digest, encoding FROM objects WHERE {due} ORDER BY {order} LIMIT 1", (at, at)).fetchone()
            if r is None:
                return None
            key = (r["access"], r["digest"], r["encoding"])
            self.db.execute("UPDATE objects SET state='transferring', attempts=attempts+1, lease_owner=?, lease_until=?, "
                            "lease_gen=lease_gen+1 WHERE access=? AND digest=? AND encoding=?", (self.worker, at + LEASE_SECONDS, *key))
            return self.db.execute("SELECT * FROM objects WHERE access=? AND digest=? AND encoding=?", key).fetchone()

    def _renew(self, r) -> bool:
        """Start the lease's clock again, as the budget admits a request of this attempt: the lease then covers the
        transfer, not the wait for a slot before it (until 2026-12-02 it ran from the claim, and a wait longer
        than the lease had a second worker send the same object). False when the lease is no longer this
        attempt's: the object is another worker's, and the caller sends nothing. A row that was never claimed
        holds no lease to lose."""
        if not (r["lease_owner"] and "lease_gen" in r.keys()):
            return True
        with self.transaction():
            return self.db.execute("UPDATE objects SET lease_until=? WHERE access=? AND digest=? AND encoding=? AND lease_gen=? AND lease_owner=?",
                                   (time.time() + LEASE_SECONDS, r["access"], r["digest"], r["encoding"], r["lease_gen"], r["lease_owner"])).rowcount == 1

    def _lease(self, limit: int) -> list[sqlite3.Row]:
        """Up to `limit` due objects, each claimed. An upload claims one at a time, as a worker is free for it."""
        rows = []
        while len(rows) < limit and (r := self._claim()) is not None:
            rows.append(r)
        return rows

    def retry_now(self) -> int:
        """Forget the wait of every transfer that failed, so the next pass tries it at once. For a person who knows
        the cause is gone; a caller that waits for its own occurrences names them instead (`prioritize`)."""
        with self.transaction():
            return self.db.execute("UPDATE objects SET next_try=0 WHERE state='retryable_error'").rowcount

    def prioritize(self, occurrences) -> int:
        """Put the objects of these occurrences first in line, and try those of them that failed again now. This is
        how a caller that needs an answer (a promotion) asks for its own: no other transfer's wait is forgotten, and
        nothing is started but the spool's one uploader. Returns how many objects were moved up."""
        moved = 0
        with self.transaction():
            for occurrence in dict.fromkeys(occurrences):
                moved += self.db.execute(
                    "UPDATE objects SET priority=1, next_try=CASE WHEN state='retryable_error' THEN 0 ELSE next_try END "
                    "WHERE state!='remote_verified' AND access=(SELECT access FROM occurrences WHERE id=?) AND EXISTS "
                    "(SELECT 1 FROM needs n WHERE n.occurrence=? AND n.digest=objects.digest AND n.encoding=objects.encoding)",
                    (occurrence, occurrence)).rowcount
        return moved

    def settle(self, occurrences, timeout: float = 1800) -> dict:
        """Bring these occurrences to a final state and say what is left: {"pending": [(id, state)], "errors": [...]}.
        They are prioritized, and the spool's one uploader works them under the host's budget: this process, when
        no uploader is at work (it takes that place for as long as it has something of theirs to do), and otherwise
        the one that is, which this waits for. No second pool is ever started. In that place this process works
        what was asked for and nothing else: the intents, objects and receipts of these occurrences (and of any
        other a caller prioritized), not the backlog behind them, and it starts no object after `timeout`. Until
        2026-12-02 it made whole passes, so a promotion that asked for three occurrences uploaded every object
        that was due before it answered, and looked at its deadline only between passes."""
        ids = list(dict.fromkeys(occurrences))
        final, errors, deadline = ("remote_verified", "missing_input", "integrity_failure"), [], time.time() + timeout

        def pending():
            states = {i: (self.db.execute("SELECT state FROM occurrences WHERE id=?", (i,)).fetchone() or ["unknown"])[0] for i in ids}
            return [(i, s) for i, s in states.items() if s not in final]
        self.prioritize(ids)
        while pending() and time.time() < deadline:
            done = self.drain(only=ids, deadline=deadline)
            if done is None:  # another uploader is at work on this spool, and reads the same priorities
                time.sleep(1.0)
                continue
            errors = done["errors"]
            if errors or not (done["objects"] or done["receipts"] or done["intents"]) or not pending():
                break
        return {"pending": pending(), "errors": errors}

    def _settle_object(self, r, state: str, error: str | None = None, retry_after: float | None = None) -> bool:
        """Record how an attempt on an object ended. A worker that claimed the object must still hold that lease:
        when its generation has moved on (the lease ran out and another worker took the object), the outcome is
        the other worker's to record, and this one's is dropped. Whether it was recorded."""
        key = (r["access"], r["digest"], r["encoding"])
        with self.transaction():
            now = self.db.execute("SELECT attempts, lease_gen FROM objects WHERE access=? AND digest=? AND encoding=?", key).fetchone()
            if r["lease_owner"] and "lease_gen" in r.keys() and now["lease_gen"] != r["lease_gen"]:
                self.event(r["digest"], "lease lost", f"an outcome of {state} was not recorded: generation {r['lease_gen']} was no longer the lease")
                return False
            wait = 0.0
            if state == "retryable_error":
                transfers = _transfers()
                refused = error and ("HTTP 401" in error or "HTTP 403" in error)  # retrying cannot help: at the ceiling at once
                wait = transfers.BACKOFF_CEILING if refused else transfers.backoff(max(1, now["attempts"]), retry_after)
            self.db.execute("UPDATE objects SET state=?, last_error=?, next_try=?, lease_owner=NULL, lease_until=0, "
                            "priority=CASE WHEN ?='remote_verified' THEN 0 ELSE priority END, "
                            "verified_at=CASE WHEN ?='remote_verified' THEN ? ELSE verified_at END "
                            "WHERE access=? AND digest=? AND encoding=?",
                            (state, error, time.time() + wait, state, state, iso(), *key))
            self.event(r["digest"], state, error)
        return True

    def upload_object(self, r, store) -> str:
        """Put one object and prove the store returns its original bytes. An object already there, from an earlier
        attempt whose answer was lost or from another worker, is read and judged the same way, and is not sent
        again: on a retry the store is asked first, and when a put goes out and no answer comes back, what the
        store then holds decides, in the same attempt."""
        key, path = object_key(r["digest"], r["encoding"]), self.object_path(r["access"], r["digest"], r["encoding"])
        store = budgeted(store)
        check = lambda: read_verified(store, key, r["digest"], r["encoding"], r["raw_bytes"], size=r["stored_bytes"])
        try:
            if not path.exists():
                self._settle_object(r, "integrity_failure", "the sealed file is gone from the spool")
                return "integrity_failure"
            seen = check() if r["attempts"] > 1 else "absent"
            if seen == "absent":
                try:
                    store.put_if_absent(key, path, r["stored_sha256"], attempt=r["attempts"], admitted=lambda: self._renew(r))
                except StoreError as e:
                    if not e.uncertain:
                        raise
                    try:
                        seen = check()
                    except StoreError:
                        raise e from None
                    if seen == "absent":  # confirmed: the store did not take it
                        raise
                else:
                    seen = check()
        except StoreError as e:
            self._settle_object(r, "retryable_error", str(e), e.retry_after)
            return "retryable_error"
        except LeaseLost:
            with self.transaction():
                self.event(r["digest"], "lease lost", "the lease ran out while the put waited for a slot, and another worker has the object: nothing was sent")
            return "lease_lost"
        if seen == "ok":
            return "remote_verified" if self._settle_object(r, "remote_verified") else "lease_lost"
        if seen == "absent":
            self._settle_object(r, "retryable_error", "the store accepted the object but does not return it")
            return "retryable_error"
        self._settle_object(r, "integrity_failure", "the store holds other bytes under this object's name; the sealed "
                                                    "copy stays pinned in the spool")
        return "integrity_failure"

    def receipt_of(self, row) -> dict:
        record = json.loads(row["record"])
        objects = self.db.execute("SELECT o.* FROM needs n JOIN objects o ON o.digest=n.digest AND o.encoding=n.encoding "
                                  "AND o.access=? WHERE n.occurrence=?", (row["access"], row["id"])).fetchall()
        record["custody"] = {
            "state": "remote_verified", "bucket": BUCKETS[row["access"]],
            "manifest_key": object_key(row["manifest"], "gzip") if row["manifest"] else None,
            "objects": len(objects), "stored_bytes": sum(o["stored_bytes"] for o in objects),
            "verified_at": iso(), "verified_by": self.worker.rsplit(":", 2)[0],
            "verified_how": "each object was read back from the store with a credential and decoded; the original "
                            "bytes' SHA-256 and length matched its name and the inventory"}
        return record

    @staticmethod
    def stub_of(record: dict) -> dict:
        """What the ordinary archive says of a restricted occurrence: that it exists, and nothing a name could leak."""
        keep = ("schema", "id", "kind", "access", "run", "session", "job", "attempt", "captured_at", "status", "root")
        return {**{k: record.get(k) for k in keep}, "raw": {"bytes": (record.get("raw") or {}).get("bytes")},
                "custody": {"state": (record.get("custody") or {}).get("state", "pending")}}

    def _put_json(self, store, key: str, doc: dict, read_back: bool = True) -> None:
        """Create a small immutable document, or agree with the one already there. A receipt is read back whatever
        the store answered; an intent only when the store says one is there already."""
        data = canonical(doc)
        tmp = self.tmp / f"doc.{os.getpid()}.{secrets.token_hex(6)}"
        tmp.write_bytes(data)
        try:
            made = store.put_if_absent(key, tmp, hashlib.sha256(data).hexdigest())
        finally:
            tmp.unlink(missing_ok=True)
        if made and not read_back:
            return
        there = read_all(store, key)
        if there is None:
            raise StoreError("the store accepted a record but does not return it")
        if there != data and json.loads(there).get("id") != doc.get("id"):
            raise StoreError("the store holds another record under this id")

    def _finalize(self, store, row, receipt: dict) -> None:
        key = f"occurrences/{id_date(row['id'])}/{row['id']}.json"
        self._put_json(store(row["access"]), key, receipt)
        if row["access"] == "restricted":
            self._put_json(store("ordinary"), f"restricted/{key}", self.stub_of(receipt))

    def _fan(self, items: list, work, workers: int) -> list:
        """work(archive, item) for every item, on up to `workers` threads, each with a journal connection of its own."""
        if workers <= 1 or len(items) <= 1:
            return [work(self, item) for item in items]
        import threading
        from concurrent.futures import ThreadPoolExecutor
        local, opened = threading.local(), []

        def one(item):
            if not hasattr(local, "archive"):
                local.archive = Archive(self.root, handed_over=True)
                local.archive.worker = self.worker
                opened.append(local.archive)
            return work(local.archive, item)
        try:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                return list(pool.map(one, items))
        finally:
            # The workers have ended: their connections are closed here. Until 2026-12-02 each was opened for its own
            # thread alone, this close was refused and the refusal passed over, and every pass left its connections
            # to the collector.
            for archive in opened:
                with contextlib.suppress(sqlite3.Error):
                    archive.close()

    def upload(self, limit: int = 1000, stores: dict | None = None, workers: int | None = None, only=None,
               deadline: float | None = None) -> dict:
        """One pass: an intent for each new occurrence (so that it is discoverable while pending, whatever happens to
        this pass), then objects, then a receipt for each occurrence whose every object is verified. Safe to run
        from several workers at once and to kill at any point. Every request is admitted by the host's transfer
        budget (transfers.py), so `workers` only says how many threads wait for a slot: by default as many as the
        budget has requests, and never more. With `only`, occurrence ids, the pass is a caller's that waits for
        its own (settle): intents and receipts of those alone, and only objects someone prioritized. No object is
        started after `deadline`."""
        import threading
        stores, guard = dict(stores or {}), threading.Lock()
        mine = None if only is None else set(only)
        self._hold_withdrawals()
        allowed = _transfers().budget().settings["requests"]
        workers = max(1, min(workers or allowed, allowed))

        def store(access):
            with guard:
                if access not in stores:
                    stores[access] = store_for(access, "writer")
                stores[access] = budgeted(stores[access])
                return stores[access]
        done = {"objects": {}, "receipts": 0, "intents": 0, "errors": []}

        def intend(archive, row):
            if deadline is not None and time.time() >= deadline:
                return ""  # not tried: the caller's time is up, and a later pass writes it
            try:
                doc = json.loads(row["record"])
                archive._put_json(store(row["access"]), f"intents/{id_date(row['id'])}/{row['id']}.json", doc, read_back=False)
                if row["access"] == "restricted":
                    archive._put_json(store("ordinary"), f"restricted/intents/{id_date(row['id'])}/{row['id']}.json",
                                      archive.stub_of(doc), read_back=False)
                with archive.transaction():
                    archive.event(row["id"], "intent written")
                return None
            except (StoreError, Unavailable, OSError) as e:  # OSError: a full spool, a store on disk that refuses: a failure of this record, not the end of the pass
                return str(e)
        new = self.db.execute("SELECT * FROM occurrences WHERE state NOT IN ('remote_verified','expected','withdrawn') AND id NOT IN "
                              "(SELECT subject FROM events WHERE event IN ('intent written','gap recorded remotely'))").fetchall()
        new = [row for row in new if mine is None or row["id"] in mine]
        for error in self._fan(new, intend, workers):
            done["intents"] += error is None
            if error and error not in done["errors"]:
                done["errors"].append(error)

        left = [limit]

        def put(archive, lane):
            """One worker: claim an object as it is free for one, until nothing is due or the pass's limit is
            reached. The first lane takes the smallest first, so small objects are not kept behind large ones."""
            outcomes = []
            while True:
                if deadline is not None and time.time() >= deadline:
                    return outcomes
                with guard:
                    if left[0] <= 0:
                        return outcomes
                    left[0] -= 1
                r = archive._claim(small_first=lane == 0, prioritized=mine is not None)
                if r is None:
                    return outcomes
                try:
                    outcomes.append(archive.upload_object(r, store(r["access"])))
                except Unavailable as e:
                    archive._settle_object(r, "retryable_error", str(e))
                    outcomes.append("retryable_error")
                except Exception as e:
                    # Not a store's own failure (a full disk, a journal that would not answer, a defect): the attempt
                    # ends as one that failed, with what happened, so that it waits out a backoff and, still failing
                    # at the ceiling, is a case (transfers.py attention). Until 2026-12-02 it ended the lane and left
                    # the object `transferring`, taken again at each lease's end by attempts nobody counted.
                    said = f"{type(e).__name__}: {e}"[:300]
                    with contextlib.suppress(Exception):
                        archive._settle_object(r, "retryable_error", said)
                    with guard:
                        if said not in done["errors"]:
                            done["errors"].append(said)
                    outcomes.append("retryable_error")
        for outcomes in self._fan(list(range(workers)), put, workers):
            for outcome in outcomes:
                done["objects"][outcome] = done["objects"].get(outcome, 0) + 1

        def settle(archive, row):
            """One occurrence, from its objects' states: (receipts written, intents written, error)."""
            db = archive.db
            if deadline is not None and time.time() >= deadline:
                return 0, None
            if row["status"] == "missing":  # a gap: its record goes to the store, and there are no bytes to verify
                if db.execute("SELECT 1 FROM events WHERE subject=? AND event='gap recorded remotely'", (row["id"],)).fetchone():
                    return 0, None
                receipt = archive.receipt_of(row)
                receipt["custody"]["state"] = "missing_input"
                try:
                    archive._finalize(store, row, receipt)
                except (StoreError, Unavailable, OSError) as e:
                    return 0, str(e)
                with archive.transaction():
                    db.execute("UPDATE occurrences SET verified_at=?, record=? WHERE id=? AND state!='withdrawn'",
                               (iso(), json.dumps(receipt, sort_keys=True), row["id"]))
                    archive.event(row["id"], "gap recorded remotely")
                return 1, None
            states = [s[0] for s in db.execute(
                "SELECT o.state FROM needs n JOIN objects o ON o.digest=n.digest AND o.encoding=n.encoding AND o.access=? "
                "WHERE n.occurrence=?", (row["access"], row["id"]))]
            new, error, record, receipts = row["state"], None, row["record"], 0
            if "integrity_failure" in states:
                new = "integrity_failure"
            elif all(s == "remote_verified" for s in states):
                receipt = archive.receipt_of(row)
                try:  # the receipt is the last thing written: a store that has it has everything it names
                    archive._finalize(store, row, receipt)
                    new, record, receipts = "remote_verified", json.dumps(receipt, sort_keys=True), 1
                except (StoreError, Unavailable, OSError) as e:
                    new, error = "retryable_error", str(e)
            elif "retryable_error" in states:
                new = "retryable_error"
            elif "transferring" in states:
                new = "transferring"
            if new != row["state"] or (error and error != row["last_error"]):
                with archive.transaction():  # an occurrence withdrawn while this pass worked it stays withdrawn
                    db.execute("UPDATE occurrences SET state=?, last_error=?, verified_at=?, record=? WHERE id=? AND state!='withdrawn'",
                               (new, error, iso() if new == "remote_verified" else None, record, row["id"]))
                    archive.event(row["id"], new, error)
            return receipts, error
        rows = self.db.execute("SELECT * FROM occurrences WHERE state NOT IN ('remote_verified','expected','withdrawn')").fetchall()
        rows = [row for row in rows if mine is None or row["id"] in mine]
        for receipts, error in self._fan(rows, settle, workers):
            done["receipts"] += receipts
            if error and error not in done["errors"]:
                done["errors"].append(error)
        if mine is None and (deadline is None or time.time() < deadline):
            marks, error = self._publish_marks(store)
            if marks:
                done["marks"] = marks
            if error and error not in done["errors"]:
                done["errors"].append(error)
        return done

    # ----- what nobody should read any more: withdrawals and closed logs

    def withdraw(self, occurrences, reason: str, by: str, cause: str = "person") -> dict:
        """Mark these occurrences as withdrawn: {"withdrawn", "already", "unknown": ids, "objects", "stored_bytes"}.
        A withdrawn occurrence is in nobody's queue (no intent, no object of its own, no receipt is sent for it),
        is not listed, and is refused by every read through these tools. Bytes that only withdrawn occurrences
        need leave the queue too, unless the store already holds them; an attempt in flight on one loses its
        lease, so its outcome is not recorded. Nothing is deleted, in the spool or in the store: `objects` and
        `stored_bytes` say what was taken out of the queue. `cause` is `person` for the command, and `log-refused`
        or `log-withdrawn` when a log's closure withdraws the occurrences that hold it (close_log)."""
        done = {"withdrawn": [], "already": [], "unknown": [], "objects": 0, "stored_bytes": 0}
        with self.transaction():
            for occurrence in dict.fromkeys(occurrences):
                row = self.db.execute("SELECT access, state FROM occurrences WHERE id=?", (occurrence,)).fetchone()
                if row is None:
                    done["unknown"].append(occurrence)
                    continue
                if row["state"] == "withdrawn":
                    done["already"].append(occurrence)
                    continue
                self.db.execute("INSERT OR REPLACE INTO withdrawals (occurrence, at, by, cause, reason, prior, published_at, lifted_at) "
                                "VALUES (?,?,?,?,?,?,NULL,NULL)", (occurrence, iso(), by, cause, reason[:500], row["state"]))
                self.db.execute("UPDATE occurrences SET state='withdrawn' WHERE id=?", (occurrence,))
                self.event(occurrence, "withdrawn", f"{cause}: {reason}"[:500])
                done["withdrawn"].append(occurrence)
            for occurrence in done["withdrawn"]:
                access = self.db.execute("SELECT access FROM occurrences WHERE id=?", (occurrence,)).fetchone()[0]
                for digest, encoding in self.db.execute("SELECT digest, encoding FROM needs WHERE occurrence=?", (occurrence,)).fetchall():
                    if self.db.execute("SELECT 1 FROM needs n JOIN occurrences c ON c.id=n.occurrence WHERE n.digest=? AND n.encoding=? "
                                       "AND c.access=? AND c.state!='withdrawn' LIMIT 1", (digest, encoding, access)).fetchone():
                        continue  # an occurrence that stands needs these bytes
                    out = self.db.execute(
                        "UPDATE objects SET state='withdrawn', lease_gen=lease_gen+1, lease_owner=NULL, lease_until=0, priority=0 "
                        "WHERE access=? AND digest=? AND encoding=? AND state NOT IN ('remote_verified','withdrawn','integrity_failure') "
                        "RETURNING stored_bytes", (access, digest, encoding)).fetchall()
                    done["objects"] += len(out)
                    done["stored_bytes"] += sum(r[0] for r in out)
        return done

    def _hold_withdrawals(self) -> None:
        """A withdrawal in force is the `withdrawals` row. An uploader of code from before 2026-12-03 (another
        checkout's, started before this landed) knows no such state and sets an occurrence it settles to what its
        objects say: the state is put back before anything here acts on it."""
        with self.transaction():
            self.db.execute("UPDATE occurrences SET state='withdrawn' WHERE state!='withdrawn' AND id IN "
                            "(SELECT occurrence FROM withdrawals WHERE lifted_at IS NULL)")

    def _lift(self, occurrence: str) -> None:
        """Inside a transaction: an occurrence withdrawn by its log's closure stands again, as it was."""
        w = self.db.execute("SELECT prior FROM withdrawals WHERE occurrence=?", (occurrence,)).fetchone()
        access = self.db.execute("SELECT access FROM occurrences WHERE id=?", (occurrence,)).fetchone()[0]
        prior = w["prior"] if w and w["prior"] in ("remote_verified", "missing_input") else "locally_sealed"
        self.db.execute("UPDATE occurrences SET state=? WHERE id=? AND state='withdrawn'", (prior, occurrence))
        self.db.execute("UPDATE withdrawals SET lifted_at=? WHERE occurrence=?", (iso(), occurrence))
        self.db.execute("UPDATE objects SET state='locally_sealed', attempts=0, next_try=0, last_error=NULL WHERE access=? AND state='withdrawn' "
                        "AND EXISTS (SELECT 1 FROM needs n WHERE n.occurrence=? AND n.digest=objects.digest AND n.encoding=objects.encoding)",
                        (access, occurrence))
        self.event(occurrence, "withdrawal lifted")

    def closures(self, access: str, digest: str, encoding: str) -> list[dict]:
        return [dict(r) for r in self.db.execute("SELECT * FROM closures WHERE access=? AND digest=? AND encoding=? ORDER BY n",
                                                 (access, digest, encoding))]

    def closed(self, access: str, digest: str, encoding: str) -> dict | None:
        """The mark that closes this object to readers, as this machine's journal has it; None when it is open."""
        return closing(self.closures(access, digest, encoding))

    def _holders(self, sha: str, live: bool) -> list[str]:
        """The ordinary trace-log occurrences that hold log `sha`: those that stand, or those withdrawn."""
        return [r[0] for r in self.db.execute(
            "SELECT n.occurrence FROM needs n JOIN occurrences c ON c.id=n.occurrence WHERE n.digest=? AND n.encoding='gzip' "
            f"AND c.access='ordinary' AND c.kind='trace-log' AND c.state{'!=' if live else '='}'withdrawn' ORDER BY c.id", (sha,))]

    def close_log(self, sha: str, cause: str, reason: str, by: str) -> bool:
        """Close the redacted log `sha` to readers of the ordinary class: `cause` is `withdrawn` (a person, or a
        delegated watcher, withdrew it from publication: for good) or `refused` (the rules in use would still
        change it: until they pass it, reopen_log). Its occurrences are withdrawn with it, so it leaves the
        upload queue, and the mark is published by the uploader for readers elsewhere. A log refused by the
        rules that this machine never sealed is left alone: there is nothing of it here to close. Whether
        anything changed."""
        key = ("ordinary", sha, "gzip")
        with self.transaction():
            latest = self.closed(*key)
            sealed = self.db.execute("SELECT 1 FROM objects WHERE access=? AND digest=? AND encoding=?", key).fetchone()
            if cause == "refused" and not sealed and not ordinary_log_paths(sha)[1].is_file():
                return False
            wrote = latest is None or (cause == "withdrawn" and latest["cause"] != "withdrawn")
            if wrote:
                self.db.execute("INSERT INTO closures (id, access, digest, encoding, state, cause, reason, by, at) VALUES (?,?,?,?,?,?,?,?,?)",
                                (new_id(), *key, "closed", cause, reason[:500], by, iso()))
                self.event(sha, "log closed", f"{cause}: {reason}"[:500])
            if cause == "withdrawn":  # what the rules had closed is now closed for good
                self.db.execute("UPDATE withdrawals SET cause='log-withdrawn' WHERE cause='log-refused' AND occurrence IN "
                                "(SELECT occurrence FROM needs WHERE digest=? AND encoding='gzip')", (sha,))
            holders = self._holders(sha, live=True)
        final = cause == "withdrawn" or (latest is not None and latest["cause"] == "withdrawn")
        if holders:
            self.withdraw(holders, reason, by, cause="log-withdrawn" if final else "log-refused")
        return bool(wrote or holders)

    def reopen_log(self, sha: str, by: str) -> bool:
        """Open again a log the rules had closed, now that they pass it (a decision a person recorded, or a rule
        that changed): its occurrences stand again and its bytes are due. A log withdrawn from publication stays
        closed. Whether it was reopened."""
        key = ("ordinary", sha, "gzip")
        with self.transaction():
            latest = self.closed(*key)
            if latest is None or latest["cause"] != "refused":
                return False
            self.db.execute("INSERT INTO closures (id, access, digest, encoding, state, cause, reason, by, at) VALUES (?,?,?,?,?,?,?,?,?)",
                            (new_id(), *key, "open", "judged-eligible", "the rules and the decisions in force pass this log", by, iso()))
            for occurrence in self._holders(sha, live=False):
                if self.db.execute("SELECT 1 FROM withdrawals WHERE occurrence=? AND cause='log-refused' AND lifted_at IS NULL", (occurrence,)).fetchone():
                    self._lift(occurrence)
            self.event(sha, "log reopened")
        return True

    def follow_decisions(self, refused, eligible, scanner: str = "") -> tuple[int, int]:
        """Bring the ordinary class in line with what the rules made of these logs (sync's check and sealing record
        it): a log they refuse is closed, and one they had closed and now pass is opened. Asked at every check, and
        costs a lookup a log when nothing changed. Returns (closed, reopened)."""
        why = "the redaction rules in use" + (f" ({scanner})" if scanner else "") + " would still change this log"
        closed = sum(self.close_log(sha, "refused", why, "the rules") for sha in sorted(set(refused)))
        marked = {r[0] for r in self.db.execute("SELECT DISTINCT digest FROM closures WHERE access='ordinary'")} if eligible else set()
        return closed, sum(self.reopen_log(sha, "the rules") for sha in sorted(marked & set(eligible)))

    def marks_waiting(self) -> int:
        """Marks the store has not been given yet: a person's withdrawals, and every closure."""
        return self.db.execute("SELECT (SELECT COUNT(*) FROM withdrawals WHERE cause='person' AND published_at IS NULL AND lifted_at IS NULL) "
                               "+ (SELECT COUNT(*) FROM closures WHERE published_at IS NULL)").fetchone()[0]

    def _publish_marks(self, store) -> tuple[int, str | None]:
        """Give the store the marks it lacks, in the ordinary bucket, where every reader looks: (written, error).
        A withdrawal's mark says which occurrence, when and by whom, and why unless the occurrence is restricted.
        A mark is created once and never changed, like a receipt."""
        written = 0
        try:
            for w in self.db.execute("SELECT w.*, c.access, c.kind FROM withdrawals w JOIN occurrences c ON c.id=w.occurrence "
                                     "WHERE w.cause='person' AND w.published_at IS NULL AND w.lifted_at IS NULL ORDER BY w.occurrence").fetchall():
                doc = {"schema": WITHDRAWAL_SCHEMA, "id": w["occurrence"], "access": w["access"], "kind": w["kind"], "at": w["at"],
                       "by": w["by"], "reason": w["reason"] if w["access"] == "ordinary" else None}
                self._put_json(store("ordinary"), f"withdrawn/{id_date(w['occurrence'])}/{w['occurrence']}.json", doc, read_back=False)
                with self.transaction():
                    self.db.execute("UPDATE withdrawals SET published_at=? WHERE occurrence=?", (iso(), w["occurrence"]))
                written += 1
            for c in self.db.execute("SELECT * FROM closures WHERE published_at IS NULL ORDER BY n").fetchall():
                doc = {"schema": CLOSURE_SCHEMA, **{k: c[k] for k in ("id", "access", "digest", "encoding", "state", "cause", "reason", "by", "at")}}
                # An object's marks are numbered from 1 in the order they were made, so a reader finds them by name.
                # A number another machine's mark already has is passed over: this mark takes the next that is free.
                at = self.db.execute("SELECT COUNT(*) FROM closures WHERE access=? AND digest=? AND encoding=? AND n<=?",
                                     (c["access"], c["digest"], c["encoding"], c["n"])).fetchone()[0]
                for number in range(at, MARKS_MAX + 1):
                    try:
                        self._put_json(store("ordinary"), f"closures/{c['digest']}.{c['encoding']}/{number}.json", doc, read_back=False)
                        break
                    except StoreError as e:
                        if "another record" not in str(e):
                            raise
                else:
                    raise StoreError(f"object {c['digest'][:12]} has {MARKS_MAX} closure marks in the store, and takes no more")
                with self.transaction():
                    self.db.execute("UPDATE closures SET published_at=? WHERE n=?", (iso(), c["n"]))
                written += 1
        except (StoreError, Unavailable, OSError) as e:
            return written, str(e)
        return written, None

    def _next_due(self) -> float | None:
        """Both the retry and the lease must have ended for the same object."""
        return self.db.execute("SELECT MIN(MAX(next_try, lease_until)) FROM objects WHERE state IN "
                               "('locally_sealed','transferring','retryable_error')").fetchone()[0]

    def drain(self, workers: int | None = None, stay: bool = False, only=None, deadline: float | None = None,
              *, wait=None) -> dict | None:
        """Upload until a pass finds nothing it can do now, as the one uploader of this spool: None when another
        process holds that place already. What failed waits out its backoff: for the next drain, or, with `stay`,
        for this one, which then sleeps until the next transfer is due and goes on, for as long as something is
        waiting and at most STAY_SECONDS. That is the host's transfer service: started when something is sealed
        (kick), gone when nothing is owed. The place is held while passes are made and given back for each sleep:
        a log sealed meanwhile is sent by the uploader its seal starts, and a caller that settles its own
        occurrences takes the place instead of waiting for a sleeper to wake (until 2026-12-02 a staying uploader
        slept up to 300 s with the place held). One process at a time stays (`stayer.lock`); a second one asked to
        stay works what is due and leaves. `only` and `deadline` are a settling caller's (upload)."""
        import fcntl
        if wait is None:
            wait = time.sleep
        total = {"objects": {}, "receipts": 0, "intents": 0, "errors": [], "passes": 0}
        until, first, staying = time.time() + STAY_SECONDS, True, None
        try:
            if stay:
                staying = open(self.root / "stayer.lock", "a")
                try:
                    fcntl.flock(staying, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    stay = False  # another process waits out the retries: this one works what is due and leaves
            if stay:  # whose code stays here: `transfers.py attention` compares it with the default checkout's
                with contextlib.suppress(OSError):
                    write_durably(self.root / "uploader.json", canonical({
                        "pid": os.getpid(), "code": LOADED_CODE, "tool": str(Path(__file__).resolve()), "started_at": iso(),
                        "host": socket.gethostname()}))
            while True:
                with open(self.root / "uploader.lock", "a") as lock:
                    try:
                        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError:
                        if first:
                            return None
                        # Another uploader took the place while this one slept, and works the same journal.
                    else:
                        self._passes(total, workers, only, deadline)
                first = False
                if not stay:
                    return total
                # After a landing the default checkout holds other code than this process loaded: the place is given
                # to it, between two passes, with nothing in flight. The journal and the leases are what it goes on from.
                theirs = hosts_code()
                if handover_due(LOADED_CODE, theirs[1] if theirs else None):
                    with self.transaction():
                        self.event("uploader", "handed over", f"{(LOADED_CODE or 'unknown')[:12]} -> {theirs[1][:12]} ({theirs[0]})")
                    print(f"{iso()} handing over to {theirs[0]} (code {theirs[1][:12]}; this was {(LOADED_CODE or 'unknown')[:12]})", flush=True)
                    staying.close()
                    staying = None
                    self._hand_over(theirs[0])
                    return total  # only when the other code could not be started: this one's work is done for now
                due = self._next_due()
                pending = due is None and bool(self.receipts_waiting() or self.marks_waiting())
                delay = drain_wait(time.time(), until, due, pending)
                if delay is None:
                    return total
                wait(delay)
        finally:
            if staying is not None:
                staying.close()

    def _hand_over(self, tool: Path) -> None:
        """Become the default checkout's uploader: the same process, its code. Returns only if that cannot start."""
        with contextlib.suppress(OSError):
            sys.stdout.flush()
            os.execve(sys.executable, [sys.executable, str(tool), "upload", "--drain", "--stay"], service_env())

    def _passes(self, total: dict, workers: int | None, only, deadline: float | None) -> None:
        """Passes until one finds nothing it can do now, one fails, or the deadline has come; summed into `total`."""
        while True:
            done = self.upload(workers=workers, only=only, deadline=deadline)
            total["passes"] += 1
            for k, v in done["objects"].items():
                total["objects"][k] = total["objects"].get(k, 0) + v
            total["receipts"] += done["receipts"]
            total["intents"] += done["intents"]
            total["errors"] = (total["errors"] + [e for e in done["errors"] if e not in total["errors"]])[:10]
            if (done["objects"] or done["receipts"] or done["intents"]) and not done["errors"] and (deadline is None or time.time() < deadline):
                continue
            return

    def receipts_waiting(self) -> list[sqlite3.Row]:
        """The occurrences whose every object is verified in the store and whose receipt, the last thing written,
        failed: nothing of theirs is due as an object, so only a pass's last step tries them again."""
        return self.db.execute(
            "SELECT c.id, c.last_error, (SELECT MAX(o.verified_at) FROM needs n JOIN objects o ON o.digest=n.digest AND o.encoding=n.encoding "
            "AND o.access=c.access WHERE n.occurrence=c.id) AS verified_at FROM occurrences c WHERE c.state='retryable_error' AND NOT EXISTS "
            "(SELECT 1 FROM needs n JOIN objects o ON o.digest=n.digest AND o.encoding=n.encoding AND o.access=c.access "
            "WHERE n.occurrence=c.id AND o.state!='remote_verified')").fetchall()

    # ----- what custody looks like

    def status(self) -> dict:
        self._hold_withdrawals()
        by_state = {}
        for r in self.db.execute("SELECT state, COUNT(*) n, SUM(raw_bytes) b FROM occurrences GROUP BY state"):
            by_state[r["state"]] = {"occurrences": r["n"], "bytes": r["b"] or 0}
        objects = {r["state"]: {"objects": r["n"], "stored_bytes": r["b"] or 0, "retries": r["a"] or 0} for r in self.db.execute(
            "SELECT state, COUNT(*) n, SUM(stored_bytes) b, SUM(MAX(attempts - 1, 0)) a FROM objects GROUP BY state")}
        # A withdrawn occurrence is nobody's to verify: it is counted under its own state and waited for by nothing.
        oldest = self.db.execute("SELECT MIN(captured_at) FROM occurrences WHERE state NOT IN ('remote_verified','missing_input','withdrawn')").fetchone()[0]
        unverified = self.db.execute(
            "SELECT run, job, COUNT(*) n FROM occurrences WHERE state NOT IN ('remote_verified','missing_input','withdrawn') "
            "GROUP BY run, job ORDER BY n DESC LIMIT 20").fetchall()
        usage = shutil.disk_usage(self.root)
        local_only = sum(v["bytes"] for k, v in by_state.items() if k not in ("remote_verified", "missing_input", "withdrawn"))
        return {"home": str(self.root), "occurrences": by_state, "objects": objects,
                "oldest_unverified": oldest, "last_remote_verification": self.db.execute("SELECT MAX(verified_at) FROM objects").fetchone()[0],
                "disk": {"free_bytes": usage.free, "reserve_bytes": int(os.environ.get("ITL_ORIGINALS_RESERVE", RESERVE))},
                "unverified_runs": [{"run": r["run"], "job": r["job"], "occurrences": r["n"]} for r in unverified],
                "marks_waiting": self.marks_waiting(),
                "run_records_owed": [(which[0], run_records_there(which)) for which in run_records_owed()],
                # Until an occurrence is remote_verified its only copies are on this machine: the source and the spool.
                "exposure": f"{local_only:,} original bytes are on this machine only" if local_only else "none: every sealed original is remote_verified",
                "errors": [dict(r) for r in self.db.execute(
                    "SELECT digest, state, attempts, last_error FROM objects WHERE state IN ('retryable_error','integrity_failure') LIMIT 20")]}

    def releasable(self, occurrence: str) -> bool:
        """Whether a producer may release its last source copy of this occurrence: only once it is remote_verified."""
        row = self.db.execute("SELECT state FROM occurrences WHERE id=?", (occurrence,)).fetchone()
        return bool(row) and row["state"] == "remote_verified"

    def snapshot_for_withdrawal(self, path: Path, logical: str, session: str, sha: str) -> str:
        """Find or seal this exact snapshot. Only the watcher's successful remote restore releases it."""
        if off() or not re.fullmatch("[0-9a-f]{64}", sha) or path.name != sha + ".jsonl.gz":
            raise Unavailable("withdrawal needs archive capture and the full log digest")
        records = self.rows(kind="withheld-log", session=session, logical=logical, access="restricted", status="complete")
        for record in records:
            latest = self.db.execute(
                "SELECT event FROM events WHERE subject=? AND detail=? "
                "AND event IN ('checking snapshot restore','verified snapshot restore') ORDER BY n DESC LIMIT 1",
                (record["id"], sha)).fetchone()
            if latest and latest[0] == "verified snapshot restore" and self.releasable(record["id"]):
                return record["id"]
        if path.is_file() and not path.is_symlink():
            with gzip.open(path, "rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != sha:
                    raise Unavailable("the local snapshot differs from its historical digest")
            digest, size = sha256_file(path)
            records = [r for r in records if r["raw"] == {"sha256": digest, "bytes": size}]
            if not records:
                made = self.capture(path, "withheld-log", logical, session=session, notes={"snapshot_sha256": sha})
                if not made or made["status"] != "complete" or made["raw"] != {"sha256": digest, "bytes": size}:
                    raise Unavailable("could not seal the verified local snapshot")
                records = [made]
        if not records:
            raise Unavailable("no local snapshot or restricted archive occurrence for this log")
        record = records[-1]
        if not self.releasable(record["id"]):
            kick()
        raise Unavailable(f"preserved as {record['id']}; once remote_verified, the watcher runs "
                          f"artifacts.py analyze {record['id']} --purpose 'verify before withdrawal' --verify-snapshot {sha}, "
                          "then retries the withdrawal")

    def verify_spool(self, ids=()):
        """Check local custody. Streamed replay parts have verified remote custody and no retained spool object.
        Earlier pilot rows used the ordinary part role; the private intake records identify them exactly.
        """
        selected = None
        if ids:
            marks = ",".join("?" for _ in ids)
            selected = {tuple(row) for row in self.db.execute("SELECT DISTINCT o.access,n.digest,n.encoding FROM needs n "
                        f"JOIN occurrences o ON o.id=n.occurrence WHERE o.id IN ({marks})", tuple(ids))}
        intakes = {}
        checked, streamed, bad = 0, 0, []
        for row in self.db.execute("SELECT access,digest,encoding,state,role FROM objects"):
            identity = (row["access"], row["digest"], row["encoding"])
            if selected is not None and identity not in selected:
                continue
            path = self.object_path(*identity)
            if not path.exists() and row["access"] == "ordinary" and row["state"] == "remote_verified":
                holders = self.db.execute("SELECT o.id,o.kind FROM needs n JOIN occurrences o ON o.id=n.occurrence "
                                          "WHERE o.access=? AND n.digest=? AND n.encoding=?", identity).fetchall()
                if holders and all(holder["kind"] == "proof-replay-input" for holder in holders):
                    for holder in holders:
                        oid = holder["id"]
                        if oid not in intakes:
                            try:
                                intake = json.loads((self.intake / (oid + ".json")).read_bytes())
                                intakes[oid] = {(obj["digest"], obj["encoding"]) for obj in intake["objects"] if obj.get("bulkVerifiedAt")}
                            except (OSError, ValueError, KeyError):
                                intakes[oid] = set()
                    if all(identity[1:] in intakes[holder["id"]] for holder in holders):
                        streamed += 1
                        continue
                elif not holders and row["role"].startswith("streamed-"):
                    streamed += 1
                    continue
            checked += 1
            if self._decode_hash(path, row["encoding"])[0] != row["digest"]:
                bad.append(row["digest"])
        return checked, streamed, bad

    def verified_files(self) -> set[tuple[str, int]]:
        """(SHA-256, length) of every file that an occurrence verified in the store holds: what stays recoverable
        from the archive whatever happens to this machine. From the journal and the sealed inventories in the spool;
        an occurrence whose inventory is not here contributes nothing."""
        found: set[tuple[str, int]] = set()
        for row in self.db.execute("SELECT access, manifest, record FROM occurrences WHERE state='remote_verified'").fetchall():
            raw = json.loads(row["record"]).get("raw") or {}
            if raw.get("sha256") and raw.get("bytes") is not None:
                found.add((raw["sha256"], raw["bytes"]))
            if row["manifest"]:
                try:
                    members = json.loads(gzip.decompress(self.object_path(row["access"], row["manifest"], "gzip").read_bytes()))["members"]
                except (OSError, EOFError, ValueError, zlib.error):
                    continue
                found.update((m["sha256"], m["bytes"]) for m in members if m.get("type") == "file" and m.get("sha256"))
        return found

    def rows(self, **where) -> list[dict]:
        self._hold_withdrawals()
        clauses, values = [], []
        for column, value in where.items():
            if value is not None:
                clauses.append(f"{column}=?")
                values.append(value)
        sql = "SELECT * FROM occurrences" + (" WHERE " + " AND ".join(clauses) if clauses else "") + " ORDER BY rowid"
        out = []
        for r in self.db.execute(sql, values):
            record = json.loads(r["record"])
            record.setdefault("custody", {})["state"] = r["state"] if r["state"] != "locally_sealed" else "pending"
            if r["state"] == "withdrawn":
                w = self.db.execute("SELECT at, cause, reason FROM withdrawals WHERE occurrence=?", (r["id"],)).fetchone()
                record["custody"]["note"] = f"withdrawn on {w['at']} ({w['cause']}): {w['reason']}" if w else "withdrawn"
            elif r["state"] not in ("remote_verified", "missing_input"):
                record["custody"]["note"] = "local only: sealed on the capturing machine, not yet verified in the store"
            out.append(record)
        return out


# --------------------------------------------------------------------------- reading: the catalog, fetch, analysis

class LogPreview(Archive):
    """Inspect the local journal without initializing a spool or adding an occurrence."""

    def __init__(self):
        self.root = home()
        path = self.root / "journal.sqlite"
        if path.exists():
            self.db = sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True, timeout=60)
        else:
            self.db = sqlite3.connect(":memory:")
            self.db.executescript(SCHEMA_SQL)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA query_only=ON")

    def check_log(self, path: Path, digest: str) -> int:
        """Check a legacy log without retaining bytes, issuing a receipt or requesting transfer."""
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ManifestError("a trace log requires a full SHA-256")
        _, row, reusable = self._log_state(digest)
        if reusable:
            return row["raw_bytes"]
        self.headroom(path.stat().st_size)
        actual, size = self._decode_hash(path, "gzip")
        if actual != digest or (row and sha256_file(path)[0] != row["stored_sha256"]):
            raise ManifestError("log differs from its binding or sealed encoding")
        return size


class PinnedInputArchive(Archive):
    """Seal a leased replay tree using at most one large part and one small-file pack
    in temporary encoding space. Only the manifest enters the permanent originals spool.
    The caller retains the immutable tree through completion and verified receipt.
    """

    def headroom(self, needed: int) -> None:
        super().headroom(min(needed, PART_MAX + PACK_MAX + SMALL_MAX) + (1 << 20))

    def install_object(self, tmp: Path, access: str, info: dict) -> None:
        if info["role"] == "manifest":
            return super().install_object(tmp, access, info)
        if access != "ordinary":
            raise ManifestError("the replay input writer accepts classified ordinary inputs only")
        digest, encoding = info["digest"], info["encoding"]
        key = object_key(digest, encoding)
        store = budgeted(store_for(access, "writer"))
        # Redelivery after a crash asks the store for the exact bytes again. The ordinary
        # uploader never sees a new bulk object in its queue without a local spool file.
        try:
            for attempt in range(1, 4):
                try:
                    store.put_if_absent(key, tmp, info["stored_sha256"], attempt=attempt)
                    seen = read_verified(store, key, digest, encoding, info["raw_bytes"], size=info["stored_bytes"])
                    if seen != "ok":
                        raise Unavailable(f"bulk input {digest} readback: {seen}")
                    break
                except StoreError as exc:
                    if attempt == 3:
                        raise
                    time.sleep(_transfers().backoff(attempt, exc.retry_after))
            with self.transaction():
                self.db.execute("INSERT OR IGNORE INTO objects(access,digest,encoding,role,raw_bytes,stored_bytes,stored_sha256,"
                                "state,sealed_at,verified_at) VALUES(?,?,?,?,?,?,?,'remote_verified',?,?)",
                                (access, digest, encoding, "streamed-" + info["role"], info["raw_bytes"], info["stored_bytes"],
                                 info["stored_sha256"], iso(), iso()))
                self.event(digest, "bulk input verified", encoding)
            info["bulkVerifiedAt"] = iso()  # private intake preserves custody after loss of the sqlite index
        finally:
            tmp.unlink(missing_ok=True)


def safe_member_path(path: str) -> PurePosixPath:
    p = PurePosixPath(path)
    if not path or p.is_absolute() or "\0" in path or any(part in ("", ".", "..") for part in p.parts) or path != p.as_posix():
        raise ManifestError(f"a member's path escapes or is not plain: {path!r}")
    return p


def check_members(members: list[dict]) -> None:
    """Refuse a manifest whose members cannot all be laid out as they are named: a path that escapes, the same
    path twice, a file where another member needs a folder, a link that leaves the tree."""
    seen, kinds = set(), {}
    for m in members:
        safe_member_path(m["path"])
        if m["path"] in seen:
            raise ManifestError(f"two members are named {m['path']!r}")
        seen.add(m["path"])
        kinds[m["path"]] = m["type"]
    for path in seen:
        for parent in PurePosixPath(path).parents:
            if str(parent) != "." and kinds.get(str(parent), "dir") != "dir":
                raise ManifestError(f"{path!r} lies under {str(parent)!r}, which is not a folder")


def link_is_safe(path: str, target: str) -> bool:
    if os.path.isabs(target) or "\0" in target:
        return False
    return not os.path.normpath(os.path.join(os.path.dirname(path), target)).startswith("..")


class Reader:
    """Reads the archive as any project agent may: receipts and objects from the store, kept in a private cache
    once verified, so a second read needs no network. It never writes to the store, queues nothing, applies nothing."""

    def __init__(self, cache: Path | None = None, journal: Archive | None = None, offline: bool = False) -> None:
        self.cache, self.isolated = _reader_cache(cache)
        self.journal, self.offline = journal, offline
        try:
            if self.isolated and not self.cache.parent.exists():
                self.cache.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            self.cache.mkdir(parents=True, exist_ok=True, mode=0o700)
        except OSError as e:
            if not self.isolated and not names_other_archive():
                raise
            raise Unavailable("cannot open the archive reader's cache") from e
        self._stores: dict[str, object] = {}
        self.remote_error: str | None = None

    def _confirm_read(self, key: str, *subjects: str) -> None:
        """Remember an answered mark query for this store and item, never for the cache as a whole.

        An empty store can also answer 'no mark'. Require the subject to exist there. This checks
        the scope of the answer only. The normal inventory and byte verification still apply.
        """
        store = os.environ.get("ITL_ORIGINALS_STORE", "")
        where = str(Path(store[4:]).resolve()) if store.startswith("dir:") else BUCKETS["ordinary"]
        answer = hashlib.sha256(canonical([str(self.cache), where, key, subjects])).hexdigest()
        path = _cache_path(self.cache, self.cache / "checks" / answer[:2] / answer, self.isolated)
        if self.offline:
            try:
                if path.read_text() == answer:
                    return
            except (OSError, ValueError):
                pass
            raise Unavailable("offline: the alternate archive has not verified this read")
        try:
            if not any(self.store("ordinary").size(subject) is not None for subject in subjects):
                raise Unavailable("the alternate archive could not confirm the subject of this check")
            write_durably(path, answer.encode())
        except OSError as e:
            raise Unavailable("cannot confirm the read in this archive's cache") from e

    def withdrawal(self, occurrence: str) -> dict | None:
        """The mark that withdraws an occurrence, None when it stands: this machine's journal first, then the
        store's mark (kept in the cache once read, so an offline reader that saw it still refuses)."""
        mark = local_marks(occurrence=occurrence)
        if mark is not None:
            return mark
        if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z-[0-9a-f]+", occurrence):
            if self.isolated:
                raise Unavailable("cannot check a withdrawal without an occurrence id")
            return None
        suffix = f"{id_date(occurrence)}/{occurrence}.json"
        key = "withdrawn/" + suffix
        mark = self._get_json("ordinary", key)
        if self.isolated and mark is None:
            self._confirm_read(key, "occurrences/" + suffix, "restricted/occurrences/" + suffix)
        return mark

    def closed(self, digest: str, encoding: str = "gzip") -> dict | None:
        """The mark that closes an ordinary object to readers, None when it is open. This machine's journal
        answers first and without the network when it says closed; otherwise the store's marks are read by
        name, the first, then the next while there is one. The alternate default also checks the subject
        before accepting an empty answer. A mark once read is in the cache, so an offline reader that saw one still
        refuses. A store that cannot be asked raises, and the caller reads nothing."""
        if self.isolated and (not re.fullmatch(r"[0-9a-f]{64}", digest) or encoding not in ("gzip", "identity")):
            raise Unavailable("cannot check closure without the full object digest and encoding")
        marks = {m["id"]: m for m in local_marks(log=(digest, encoding))}
        if (mark := closing(marks.values())) is not None:
            return mark
        for n in range(1, MARKS_MAX + 1):
            key = f"closures/{digest}.{encoding}/{n}.json"
            doc = self._get_json("ordinary", key)
            if doc is None:
                break
            marks.setdefault(doc.get("id"), doc)
        mark = closing(marks.values())
        if self.isolated and mark is None:
            self._confirm_read(key, object_key(digest, encoding))
        return mark

    def store(self, access: str):
        if self.offline:
            raise Unavailable("offline: only what the cache holds can be read")
        if access not in self._stores:
            self._stores[access] = store_for(access, "reader")
        return self._stores[access]

    def _get_json(self, access: str, key: str, immutable: bool = True) -> dict | None:
        cached = _cache_path(self.cache, self.cache / "catalog" / access / key, self.isolated)
        if immutable and cached.exists():
            return json.loads(cached.read_text())
        if self.offline:
            return json.loads(cached.read_text()) if cached.exists() else None
        data = read_all(self.store(access), key)
        if data is None:
            return None
        write_durably(cached, data)
        return json.loads(data)

    def catalog(self, remote_only: bool = False, withdrawn: bool = False, captured: str = "") -> dict[str, dict]:
        """Every occurrence that can be known of from here, by id: the store's receipts (verified), its intents
        (pending), the ordinary archive's stubs of restricted ones, and, on the capturing machine, the journal.
        Not the withdrawn ones (this machine's journal, the store's marks), unless `withdrawn`: they are then
        listed with that state, for whoever looks at what was withdrawn. With `captured`, how their ids begin, only
        those are asked for: a fresh machine would otherwise read one document for each occurrence there ever was."""
        found: dict[str, dict] = {}
        local = {} if self.journal is None or remote_only else {r["id"]: r for r in self.journal.rows() if r["id"].startswith(captured)}
        within = f"{id_date(captured)}/{captured}" if captured else ""
        gone: set[str] = {i for i, r in local.items() if (r.get("custody") or {}).get("state") == "withdrawn"}
        catalog = self.cache / "catalog" / "ordinary"
        cached_withdrawals = self.isolated
        try:
            if self.offline:
                raise Unavailable("offline")
            store, keys = self.store("ordinary"), {}
            for prefix in ("intents/", "restricted/intents/", "occurrences/", "restricted/occurrences/", "withdrawn/"):
                for key, _ in store.list(prefix + within):
                    keys.setdefault(key.rsplit("/", 1)[1].removesuffix(".json"), {})[prefix] = key
            wanted = []
            for occurrence, by in keys.items():
                if withdrawal := by.pop("withdrawn/", None):
                    gone.add(occurrence)
                    if self.isolated:
                        self._get_json("ordinary", withdrawal)
                    if not (withdrawn and by):
                        continue
                final = by.get("occurrences/") or by.get("restricted/occurrences/")
                mine = local.get(occurrence)
                if not self.isolated and mine is not None and (mine.get("custody") or {}).get("state") in ("remote_verified", "missing_input"):
                    continue  # this machine wrote that receipt: its journal holds the same record
                wanted.append((occurrence, final or by.get("intents/") or by["restricted/intents/"], bool(final)))

            def get(item):
                occurrence, key, final = item
                return occurrence, final, self._get_json("ordinary", key, immutable=final)
            if len(wanted) > 4:  # a first read on a fresh machine: many small documents, fetched side by side
                from concurrent.futures import ThreadPoolExecutor
                with ThreadPoolExecutor(max_workers=16) as pool:
                    docs = list(pool.map(get, wanted))
            else:
                docs = [get(item) for item in wanted]
            for occurrence, final, doc in docs:
                if doc:
                    if not final:
                        doc.setdefault("custody", {})["state"] = "pending" if doc.get("status") != "missing" else "missing_input"
                    found[occurrence] = doc
        except (StoreError, Unavailable) as e:  # the receipts already read are in the cache
            self.remote_error = None if self.offline else str(e)
            for path in sorted(catalog.glob(f"**/occurrences/*/*/*/{captured}*.json")):
                doc = json.loads(_cache_path(self.cache, path, self.isolated).read_text())
                found.setdefault(doc["id"], doc)
            cached_withdrawals = True
        if cached_withdrawals:
            gone.update(path.stem for path in (catalog / "withdrawn").glob("*/*/*/*.json"))
        for record in local.values():
            # Old journal entries may have a withdrawal known only to the former cache.
            # Let the alternate archive's own receipts establish what can be listed.
            if self.isolated and record["id"] not in gone:
                continue
            if record["id"] not in found or found[record["id"]].get("custody", {}).get("state") == "pending" or record["id"] in gone:
                found[record["id"]] = record if record["access"] == "ordinary" else {**Archive.stub_of(record), "custody": record["custody"]}
        for occurrence in gone & set(found):
            if withdrawn:
                found[occurrence].setdefault("custody", {})["state"] = "withdrawn"
            else:
                del found[occurrence]
        return found

    def find(self, remote_only: bool = False, withdrawn: bool = False, captured: str = "", **where) -> list[dict]:
        out = []
        for doc in self.catalog(remote_only, withdrawn=withdrawn, captured=captured).values():
            source = doc.get("source") or {}
            checks = {
                "run": doc.get("run"), "job": doc.get("job"), "session": doc.get("session"), "kind": doc.get("kind"),
                "attempt": doc.get("attempt")}
            if any(where.get(k) is not None and str(checks[k]) != str(where[k]) for k in checks):
                continue
            if where.get("source") and not any(str(v).startswith(where["source"]) for v in source.values() if v):
                continue
            if where.get("digest") and where["digest"] not in ((doc.get("raw") or {}).get("sha256"), (doc.get("inventory") or {}).get("sha256")):
                continue
            out.append(doc)
        return sorted(out, key=lambda d: d["id"])

    def receipt(self, occurrence: str) -> dict:
        """A verified occurrence's receipt, or Unavailable saying why there is none to read."""
        if (mark := self.withdrawal(occurrence)) is not None:
            raise Unavailable(f"{occurrence} was withdrawn on {mark.get('at')}" + (f" ({mark['reason']})" if mark.get("reason") else "")
                              + ": it is not read through these tools")
        key = f"occurrences/{id_date(occurrence)}/{occurrence}.json"
        doc = self._get_json("ordinary", key)
        if doc is None:
            pending = Unavailable(f"{occurrence} is pending: captured, but not yet verified in the store")
            stub = self._get_json("ordinary", f"restricted/{key}") or self._get_json("ordinary", f"restricted/intents/{id_date(occurrence)}/{occurrence}.json", immutable=False)
            if stub is None:
                if self._get_json("ordinary", f"intents/{id_date(occurrence)}/{occurrence}.json", immutable=False) is not None:
                    raise pending
                raise Unavailable(f"{occurrence} is not in the archive" + (" (as far as the cache says: offline)" if self.offline else ""))
            if stub.get("kind") not in PERSONS_KINDS:
                raise Unavailable(f"{occurrence} is restricted: its bytes are in the restricted archive, read only by the "
                                  "watcher's private analysis (artifacts.py analyze)")
            if not person_at_terminal():
                raise Unavailable(f"{occurrence} is restricted: only a person can fetch it, in a terminal of their own")
            if (doc := self._get_json("restricted", key)) is None:
                raise pending
        if (doc.get("custody") or {}).get("state") == "missing_input":
            gap = doc.get("gap") or {}
            raise Unavailable(f"{occurrence} has no bytes: {gap.get('reason', 'its output never materialized')}")
        return doc

    def _object(self, access: str, digest: str, encoding: str, raw_bytes: int | None) -> Path:
        """A verified object's stored bytes in the cache, fetched if they are not there."""
        path = _cache_path(self.cache, self.cache / "objects" / access / digest[:2] / f"{digest}.{'gz' if encoding == 'gzip' else 'raw'}", self.isolated)
        if path.exists():
            return path
        seen = read_verified(self.store(access), object_key(digest, encoding), digest, encoding, raw_bytes, to=path)
        if seen != "ok":
            raise Unavailable(f"object {digest[:12]} is {'missing from the store' if seen == 'absent' else 'damaged in the store: its bytes do not match its name'}")
        return path

    def manifest(self, receipt: dict) -> dict:
        inventory = receipt["inventory"]
        path = self._object(receipt["access"], inventory["sha256"], "gzip", None)
        try:
            data = gzip.decompress(path.read_bytes())
        except (OSError, EOFError, zlib.error):
            data = b""
        if hashlib.sha256(data).hexdigest() != inventory["sha256"]:
            path.unlink(missing_ok=True)
            raise Unavailable(f"the cached inventory of {receipt['id']} is damaged; fetch it again")
        doc = json.loads(data)
        check_members(doc["members"])
        if len(doc["members"]) != inventory["members"]:
            raise Unavailable(f"the inventory of {receipt['id']} lists {len(doc['members'])} members, its receipt {inventory['members']}")
        return doc

    def fetch(self, occurrence: str, to: Path, prefix: bool = False, flat: bool = False) -> dict:
        """Lay an occurrence's members out under `to`, at its logical path (or directly, with `flat`), every byte
        checked against the inventory. With `prefix`, a stream segment's whole file as it was at that capture."""
        receipt = self.receipt(occurrence)
        if receipt.get("kind") == "trace-log" and (mark := self.closed((receipt.get("raw") or {}).get("sha256") or "")) is not None:
            raise Unavailable(f"the log {occurrence} holds is closed to readers ({mark.get('cause')}, {mark.get('at')}): {mark.get('reason')}")
        chain = [receipt]
        if prefix:
            if receipt.get("root") != "segment":
                raise Unavailable(f"{occurrence} is not a segment of a stream")
            while chain[0]["stream"]["predecessor"]:
                chain.insert(0, self.receipt(chain[0]["stream"]["predecessor"]))
        base = Path(to) if flat else Path(to) / safe_member_path(receipt["logical"])
        done = {"id": occurrence, "to": str(base), "members": 0, "files": 0, "bytes": 0, "unsafe_links": [], "other": []}
        scratch = self.cache / "raw" / f"{os.getpid()}.{secrets.token_hex(4)}"
        scratch.mkdir(parents=True)
        try:
            if prefix:
                self._lay_prefix(chain, base, done, scratch)
            else:
                self._lay(receipt, self.manifest(receipt), base, done, scratch)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
        return done

    def sample_input(self, occurrence: str, directory: Path, index: int, limit: int = PACK_MAX + SMALL_MAX) -> dict:
        """Read one ordinary replay member with its original manifest and withdrawal checks.
        Limit the decoded objects needed, including a small member's shared pack.
        """
        receipt = self.receipt(occurrence)
        if receipt["access"] != "ordinary" or receipt["kind"] != "proof-replay-input" or receipt["status"] != "complete":
            raise Unavailable("no verified ordinary replay input for this drill")
        manifest = self.manifest(receipt)
        sizes = {(obj["digest"], obj["encoding"]): obj["raw_bytes"] for obj in manifest["objects"]}
        choices = [m for m in manifest["members"] if m["type"] == "file" and m["bytes"] > 0 and
                   sum(sizes[p] for p in {(part["object"], part["encoding"]) for part in m["parts"]}) <= limit]
        if not choices:
            raise Unavailable("no member within the drill budget")
        member = choices[index % len(choices)]
        with (directory / "sample").open("xb") as dest:
            self._write_member("ordinary", member, dest, sizes, directory)
        return {"bytes": member["bytes"], "sha256": member["sha256"], "candidates": len(choices),
                "manifest": receipt["inventory"]["sha256"]}

    def _raw(self, access: str, part: dict, sizes: dict, scratch: Path) -> Path:
        """An object's original bytes as a file, decoded once for the fetch and hashed as they are written."""
        raw = scratch / f"{part['object']}.{part['encoding']}"
        if not raw.exists():
            stored = self._object(access, part["object"], part["encoding"], sizes.get((part["object"], part["encoding"])))
            h = hashlib.sha256()
            try:
                with (gzip.open(stored, "rb") if part["encoding"] == "gzip" else open(stored, "rb")) as f, open(raw, "wb") as out:
                    while data := f.read(READ):
                        h.update(data)
                        out.write(data)
            except (OSError, EOFError, zlib.error):
                h.update(b"damaged")  # it cannot be decoded: not the object its name says
            if h.hexdigest() != part["object"]:
                stored.unlink(missing_ok=True)
                raw.unlink(missing_ok=True)
                raise Unavailable(f"the cached copy of object {part['object'][:12]} is damaged; fetch it again")
        return raw

    def _write_member(self, access: str, m: dict, dest, sizes: dict, scratch: Path) -> None:
        h, n = hashlib.sha256(), 0
        for part in m.get("parts", []):
            with open(self._raw(access, part, sizes, scratch), "rb") as f:
                f.seek(part["offset"])
                left = part["bytes"]
                while left:
                    data = f.read(min(READ, left))
                    if not data:
                        break
                    h.update(data)
                    dest.write(data)
                    left -= len(data)
                    n += len(data)
        if n != m["bytes"] or h.hexdigest() != m["sha256"]:
            raise Unavailable(f"member {m['path']!r} does not match its inventory: {n} bytes where {m['bytes']} were sealed"
                              if n != m["bytes"] else f"member {m['path']!r} does not match its inventory's SHA-256")

    def _lay(self, receipt: dict, manifest: dict, base: Path, done: dict, scratch: Path) -> None:
        access = receipt["access"]
        sizes = {(o["digest"], o["encoding"]): o["raw_bytes"] for o in manifest["objects"]}
        blob = manifest["root"] in ("blob", "segment")
        (base.parent if blob else base).mkdir(parents=True, exist_ok=True)
        for m in manifest["members"]:
            dest = base if blob else base / m["path"]
            done["members"] += 1
            if m["type"] == "dir":
                dest.mkdir(parents=True, exist_ok=True)
            elif m["type"] == "symlink":
                if link_is_safe(m["path"], m["target"]):
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    if dest.is_symlink() or dest.exists():
                        dest.unlink()
                    os.symlink(m["target"], dest)
                else:  # recorded, never made: it would point outside what was fetched
                    done["unsafe_links"].append(m["path"])
            elif m["type"] == "file":
                dest.parent.mkdir(parents=True, exist_ok=True)
                tmp = dest.with_name(f".{dest.name}.{secrets.token_hex(4)}")
                try:
                    with open(tmp, "wb", opener=lambda path, flags: os.open(path, flags, 0o600)) as f:
                        self._write_member(access, m, f, sizes, scratch)
                    os.chmod(tmp, int(m.get("mode", "644"), 8) & (0o700 if access == "restricted" else 0o755) | 0o600)
                    os.replace(tmp, dest)
                finally:
                    tmp.unlink(missing_ok=True)
                done["files"] += 1
                done["bytes"] += m["bytes"]
            else:
                done["other"].append(m["path"])

    def _lay_prefix(self, chain: list[dict], base: Path, done: dict, scratch: Path) -> None:
        last = chain[-1]["stream"]
        base.parent.mkdir(parents=True, exist_ok=True)
        tmp = base.with_name(f".{base.name}.{secrets.token_hex(4)}")
        h = hashlib.sha256()

        class Tee:
            def __init__(self, f):
                self.f = f

            def write(self, data):
                h.update(data)
                return self.f.write(data)
        try:
            with open(tmp, "wb") as f:
                at = 0
                for receipt in chain:
                    if receipt["stream"]["offset"] != at or receipt["stream"]["generation"] != last["generation"]:
                        raise Unavailable(f"the segments before {chain[-1]['id']} do not join: {receipt['id']} starts at "
                                          f"{receipt['stream']['offset']}, after {at} bytes")
                    manifest = self.manifest(receipt)
                    sizes = {(o["digest"], o["encoding"]): o["raw_bytes"] for o in manifest["objects"]}
                    self._write_member(receipt["access"], manifest["members"][0], Tee(f), sizes, scratch)
                    at += receipt["stream"]["bytes"]
            if at != last["prefix_bytes"] or h.hexdigest() != last["prefix_sha256"]:
                raise Unavailable(f"the restored prefix of {chain[-1]['id']} does not match the digest sealed with it")
            os.replace(tmp, base)
        finally:
            tmp.unlink(missing_ok=True)
        done.update(members=1, files=1, bytes=at, segments=len(chain))


@contextlib.contextmanager
def trace_lock(root, sha):
    lock = root / "trace-locks" / sha[:2] / sha
    lock.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with lock.open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        yield


def trace_identity(st):
    return [st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def sealed_inode(root, sha, st):
    """Only a spool inode installed by the isolated writer may serve directly.
    An old spool's current link count cannot tell whether a legacy consumer will
    link it next. A later link or write invalidates a modern seal's identity too.
    """
    try:
        owner = root / "trace-owners" / sha[:2] / (sha + ".json")
        return st.st_nlink == 1 and not st.st_mode & 0o222 and json.loads(owner.read_bytes()) == trace_identity(st)
    except (OSError, ValueError):
        return False


def _trace_receipt(sha):
    # Older writers replace a single identity. Keep their file readable during
    # migration without letting them overwrite a receipt holding several copies.
    root = home() / "trace-verification"
    key = root / sha[:2] / (sha + ".identities.json")
    try:
        try:
            saved = json.loads(key.read_bytes())
            identities = saved["identities"]
        except FileNotFoundError:
            saved = json.loads(key.with_name(sha + ".json").read_bytes())
            identities = [saved["identity"]]
        length = saved["bytes"]
        if saved["sha256"] == sha and type(length) is int and length >= 0 and isinstance(identities, list):
            if all(isinstance(row, list) and len(row) == 5 and all(type(n) is int for n in row)
                   for row in identities):
                return key, length, identities
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return key, None, []


def _remember_trace(sha, length, identity):
    # Installation may already hold the object lock. Serialize just the receipt
    # merge under a separate lock, after the expensive verification.
    with trace_lock(home() / "trace-verification", sha):
        key, previous_length, identities = _trace_receipt(sha)
        if previous_length != length:
            identities = []
        if identity in identities and key.is_file():
            return
        # A later timestamp on the same inode replaces its obsolete identity.
        identities = [i for i in identities if i[:2] != identity[:2]]
        write_durably(key, json.dumps({"sha256": sha, "bytes": length, "identities": identities + [identity]}).encode())


def verified_trace(path: Path, sha: str, *, trust=True, meter=None):
    """Recognize exactly the retained read-only inode, independently of redaction policy."""
    st = path.lstat()
    if st.st_nlink != 1 or st.st_mode & 0o222 or not stat_.S_ISREG(st.st_mode):
        return None
    identity = trace_identity(st)
    if trust:
        _, length, identities = _trace_receipt(sha)
        if identity in identities:
            if meter is not None:
                meter.count("archive snapshot byte verifications", 0)
            return length
    actual, length = Archive._decode_hash(path, "gzip")
    if meter is not None:
        meter.count("archive snapshot byte verifications", 1)
        meter.count("trace compressed bytes read", st.st_size)
        meter.count("trace verification bytes inflated", length)
    if actual != sha or trace_identity(path.lstat()) != identity:
        return None
    with contextlib.suppress(OSError):
        _remember_trace(sha, length, identity)
    return length


def retain_log(source: Path, dest: Path, sha: str, stored_sha: str | None = None, *, replace: bool = True, meter=None, admit=None, encoding=None,
               seal_root=None) -> int | None:
    """Install a private inode after checking the exact bytes that will be retained."""
    dest.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = dest.with_name(f".{dest.name}.{os.getpid()}.{secrets.token_hex(6)}")
    try:
        shutil.copy2(source, tmp)
        if encoding and sha256_file(tmp)[0] == encoding[0]:
            # The exact stored encoding was verified at seal. Hash the private
            # copy before trusting that relationship, even if its size is right.
            digest, length = sha, encoding[1]
        else:
            digest, length = Archive._decode_hash(tmp, "gzip")
            if meter:
                meter.count("trace verification bytes inflated", length)
        if meter:
            size = tmp.stat().st_size
            meter.count("trace compressed bytes read", size * 2)
            meter.count("trace bytes copied", size)
        if digest != sha or (stored_sha and sha256_file(tmp)[0] != stored_sha):
            raise ManifestError(f"log {sha} does not hold the content of its name or its sealed encoding")
        if admit is not None:
            admit(tmp, length)
        tmp.chmod(0o400)
        with tmp.open("rb") as stream:
            os.fsync(stream.fileno())
            if replace:
                os.replace(tmp, dest)
                fsync_dir(dest.parent)
            elif not install(tmp, dest):
                return None
            if seal_root is not None:
                owner = seal_root / "trace-owners" / sha[:2] / (sha + ".json")
                write_durably(owner, json.dumps(trace_identity(os.fstat(stream.fileno()))).encode())
            if dest in ordinary_log_paths(sha):
                # Bind the receipt to the verified inode even if another process
                # replaces the name immediately after installation.
                identity = trace_identity(os.fstat(stream.fileno()))
                _remember_trace(sha, length, identity)
        return length
    finally:
        tmp.unlink(missing_ok=True)


def ordinary_log_paths(sha: str) -> tuple[Path, Path]:
    """The sealed spool and the host's retained copy of a peer-only ordinary trace."""
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise ValueError("a trace object requires a full SHA-256")
    name = Path("ordinary") / sha[:2] / f"{sha}.gz"
    return home() / "spool" / name, home() / "retained" / name


def log_from_archive(sha: str, dest: Path, remote: bool = True, *, strict: bool = False) -> str | None:
    """Put the redacted trace log named SHA (the SHA-256 of its uncompressed content, as an `LLM-Trace` line gives it)
    at DEST as a `.jsonl.gz` file, from the private archive: this machine's spool or retained object,
    else the ordinary store, read by the key the digest gives and with no listing.
    Whatever is taken is decoded and hashed first, and nothing is put at DEST that does not hold the content of
    its name. Returns where it came from ("spool" or "store"), or None when the archive has no such log that
    verifies. With strict=True a publisher may try another copy only on absence. Closure, failed verification
    and failures to contact the store raise so that publication can distinguish them."""
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        return None
    dest = Path(dest)

    def place(source: Path) -> bool:
        try:
            retain_log(source, dest, sha)
        except (ManifestError, OSError, EOFError, zlib.error):
            if strict:
                raise
            return False
        return True
    # A log that was withdrawn, or that the rules in use refuse, is closed: nothing of it is handed out, from the
    # spool, the cache or the store (until 2026-12-03 it stayed readable for good once it was sealed).
    if TraceClosures().closed(sha, refresh=remote, strict=strict):
        if strict:
            raise ManifestError("trace is closed in the private archive")
        return None
    for source in ordinary_log_paths(sha):
        if source.exists() and place(source):
            return "spool"
    if not remote:
        return None
    try:
        reader = Reader()
        if reader.closed(sha) is not None:
            if strict:
                raise ManifestError("trace is closed in the private archive")
            return None
        cached = _cache_path(reader.cache, reader.cache / "objects" / "ordinary" / sha[:2] / f"{sha}.gz", reader.isolated)
        if cached.exists() and place(cached):
            return "store"
        # Stream to a private staging file. Recovery creates only the requested
        # destination, without retaining another encoding in the download cache.
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(f".{dest.name}.fetch.{secrets.token_hex(6)}")
        try:
            status = read_verified(reader.store("ordinary"), object_key(sha, "gzip"), sha, "gzip", None, to=tmp)
            if status == "ok" and place(tmp):
                return "store"
            if strict and status != "absent":
                raise ManifestError("private trace failed verification")
        finally:
            tmp.unlink(missing_ok=True)
    except (Unavailable, StoreError, OSError, ValueError):
        if strict:
            raise
    return None


def kick(own_unit: bool = False) -> bool:
    """Start an uploader for this spool in the background, unless one is at work or uploads are left to a person
    (ITL_ORIGINALS_UPLOAD=manual): transfer starts when a capture seals, not at the next push. Whether one was
    started. Its output goes to upload.log in the spool. The machine's own archive is served by the default
    checkout's code under the host's environment (service_env), whichever checkout sealed: until 2026-12-03 the
    uploader was the code and the environment of whoever sealed first, an unlanded line's included, for hours.
    With `own_unit` it becomes a systemd service of its own, where there is systemd. A service asks for that, since
    everything it starts itself counts towards its limits and is stopped when it ends."""
    import subprocess
    if off() or os.environ.get("ITL_ORIGINALS_UPLOAD") == "manual":
        return False
    theirs = hosts_code()
    tool = theirs[0] if theirs else Path(__file__).resolve()
    words, env, log = [sys.executable, str(tool), "upload", "--drain", "--stay"], service_env(), home() / "upload.log"
    if own_unit:
        unit = ["systemd-run", "--user", "--quiet", "--collect", "--description=Upload to the private archive", f"--working-directory={home()}",
                f"--property=StandardOutput=append:{log}", *(f"--setenv={name}" for name in sorted(env)), "--"]
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            if subprocess.run([*unit, *words], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, timeout=30).returncode == 0:
                return True
    try:
        with open(log, "ab") as out:
            subprocess.Popen(words, stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True, cwd=str(home()), env=env)
        return True
    except OSError:
        return False


class _ChunkReader(io.RawIOBase):
    """Expose sequential archive parts to gzip without caching a restricted object on disk."""

    def __init__(self, chunks):
        self.chunks = chunks
        self.pending = memoryview(b"")

    def readable(self):
        return True

    def readinto(self, dest):
        if not self.pending:
            self.pending = memoryview(next(self.chunks, b""))
        n = min(len(dest), len(self.pending))
        dest[:n] = self.pending[:n]
        self.pending = self.pending[n:]
        return n


def _snapshot_bytes(member, store):
    """A separately captured file owns every byte of its part objects, including its one-file small pack."""
    whole, size = hashlib.sha256(), 0
    for part in member["parts"]:
        encoding = part["encoding"]
        if part["offset"] != 0 or encoding not in ("gzip", "identity"):
            raise Unavailable("unexpected layout for a separately captured snapshot")
        part_hash, n = hashlib.sha256(), 0
        with contextlib.ExitStack() as stack:
            obj = store.open(object_key(part["object"], encoding))
            if obj is None:
                raise Unavailable("a snapshot object is missing from the store")
            stack.callback(obj.close)
            src = stack.enter_context(gzip.GzipFile(fileobj=obj)) if encoding == "gzip" else obj
            while data := src.read(READ):
                part_hash.update(data)
                whole.update(data)
                n += len(data)
                yield data
        if (n, part_hash.hexdigest()) != (part["bytes"], part["object"]):
            raise Unavailable("a restored snapshot part differs from the inventory")
        size += n
    if (size, whole.hexdigest()) != (member["bytes"], member["sha256"]):
        raise Unavailable("the restored gzip differs from the inventory")


def analyze(occurrence: str, purpose: str, archive: Archive, verify_snapshot: str | None = None) -> dict:
    """Safe derived facts about an occurrence in restricted custody, for the watcher's private analysis: lengths,
    counts and digests. Read from the journal and the sealed inventory on this machine when they are here, and
    otherwise from the store, with the restricted class's own reader: the verified receipt and the inventory it
    names, held in memory and kept nowhere. No member's bytes and no member's name are returned. The id and the
    purpose are logged before anything is read."""
    if not purpose.strip():
        raise Unavailable("a private analysis states its purpose")
    with archive.transaction():
        archive.event(occurrence, "private analysis", purpose.strip()[:500])
    if verify_snapshot is not None:
        if not re.fullmatch("[0-9a-f]{64}", verify_snapshot):
            raise Unavailable("snapshot verification requires the full historical SHA-256")
        with archive.transaction():
            archive.event(occurrence, "checking snapshot restore", verify_snapshot)
        facts, members = _analyze_remote(occurrence)
        if (facts["access"], facts["kind"], facts["status"], facts["state"]) != (
                "restricted", "withheld-log", "complete", "remote_verified") or len(members or []) != 1:
            raise Unavailable("verification requires one complete, remotely verified restricted log")
        member = members[0]
        if (member["type"], member["path"], member.get("sha256"), member.get("bytes")) != (
                "file", verify_snapshot + ".jsonl.gz", facts["raw_sha256"], facts["bytes"]):
            raise Unavailable("the receipt and inventory do not identify the requested snapshot")
        try:
            with contextlib.closing(_snapshot_bytes(member, store_for("restricted"))) as chunks:
                with io.BufferedReader(_ChunkReader(chunks)) as restored, gzip.GzipFile(fileobj=restored) as log:
                    actual = hashlib.file_digest(log, "sha256").hexdigest()
        except (OSError, EOFError, zlib.error) as e:
            raise Unavailable("the archived snapshot could not be decoded") from e
        if actual != verify_snapshot:
            raise Unavailable("the restored JSONL differs from the historical SHA-256")
        with archive.transaction():
            archive.event(occurrence, "verified snapshot restore", actual)
        return {**facts, "snapshot_sha256": actual}
    row = archive.db.execute("SELECT * FROM occurrences WHERE id=?", (occurrence,)).fetchone()
    members = None
    if row is not None:
        record = json.loads(row["record"])
        facts = {"id": occurrence, "kind": row["kind"], "access": row["access"], "state": row["state"], "status": row["status"],
                 "bytes": row["raw_bytes"], "members": row["members"], "inventory_sha256": row["manifest"],
                 "raw_sha256": (record.get("raw") or {}).get("sha256"), "stream": record.get("stream"), "read_from": "this machine"}
        path = archive.object_path(row["access"], row["manifest"], "gzip") if row["manifest"] else None
        if path is not None and path.exists():
            members = json.loads(gzip.decompress(path.read_bytes()))["members"]
    else:
        facts, members = _analyze_remote(occurrence)
    if members is not None:
        files = [m for m in members if m["type"] == "file"]
        facts["files"] = len(files)
        facts["largest_file_bytes"] = max((m["bytes"] for m in files), default=0)
        facts["suffixes"] = dict(sorted(((s, sum(1 for m in files if PurePosixPath(m["path"]).suffix == s))
                                         for s in {PurePosixPath(m["path"]).suffix for m in files}), key=lambda kv: -kv[1])[:12])
    return facts


def _analyze_remote(occurrence: str) -> tuple[dict, list | None]:
    """An occurrence this machine's journal does not hold, from the store alone: (facts, members). Its class is told
    from where its verified receipt is, the restricted bucket first."""
    key = f"occurrences/{id_date(occurrence)}/{occurrence}.json"
    for access in ("restricted", "ordinary"):
        store = store_for(access)
        data = read_all(store, key)
        if data is None:
            continue
        doc = json.loads(data)
        if doc.get("id") != occurrence or doc.get("access") != access:
            raise Unavailable(f"the receipt of {occurrence} in the {access} archive is not that occurrence's")
        inventory = doc.get("inventory") or {}
        facts = {"id": occurrence, "kind": doc.get("kind"), "access": access, "state": (doc.get("custody") or {}).get("state"),
                 "status": doc.get("status"), "bytes": (doc.get("raw") or {}).get("bytes"), "members": inventory.get("members"),
                 "inventory_sha256": inventory.get("sha256"), "raw_sha256": (doc.get("raw") or {}).get("sha256"),
                 "stream": doc.get("stream"), "read_from": "the store"}
        if not inventory.get("sha256"):
            return facts, None
        packed = read_all(store, object_key(inventory["sha256"], "gzip"))
        try:
            plain = gzip.decompress(packed) if packed is not None else None
        except (OSError, EOFError, zlib.error):
            plain = b""
        if plain is None or hashlib.sha256(plain).hexdigest() != inventory["sha256"]:
            raise Unavailable(f"the inventory of {occurrence} is {'missing from' if plain is None else 'damaged in'} the store")
        return facts, json.loads(plain)["members"]
    raise Unavailable(f"{occurrence} is neither in this machine's journal nor verified in the store")


def canary() -> list[tuple[str, bool, str]]:
    """The real store, exercised on bytes made up here: (check, passed, detail) for custody, a restore from an
    empty cache, and the access policy (who can read which class, that readers cannot write or delete, that the
    public Worker serves neither class, that the public traces' token reads neither). The canary objects stay in
    the buckets, a few kilobytes each run, since nothing here can delete; the one DELETE sent is a reader's, on a
    canary key, to see it refused. Prints no credential and no key."""
    from factory.base.places import scratch
    import urllib.error
    import urllib.request
    out: list[tuple[str, bool, str]] = []

    def check(name: str, test) -> None:
        try:
            passed, detail = test()
        except (StoreError, Unavailable, ManifestError, OSError) as e:
            passed, detail = False, f"{type(e).__name__}: {e}"
        out.append((name, bool(passed), detail))

    def refused(fn) -> tuple[bool, str]:
        try:
            got = fn()
        except StoreError as e:
            return "HTTP 403" in str(e) or "refused" in str(e), str(e)
        return False, f"answered {got!r}"

    with scratch("archive-canary-") as tmp:
        tmp = Path(tmp)
        archive = Archive(tmp / "home")
        tree = tmp / "canary"
        files = {"logs/1-run.log": b"canary line\n" * 50000, "cases/p0/native.json": b'{"canary": true}\n',
                 "cases/p0/empty": b"", "bin/blob": secrets.token_bytes(4096)}
        for rel, data in files.items():
            (tree / rel).parent.mkdir(parents=True, exist_ok=True)
            (tree / rel).write_bytes(data)
        run = f"canary-{new_id()}"
        ordinary = archive.capture(tree, "canary", f"canary/{run}", run=run, job=run, attempt=1)
        (tmp / "restricted.bin").write_bytes(secrets.token_bytes(2048))
        restricted = archive.capture(tmp / "restricted.bin", "canary-restricted", f"canary/{run}.bin", run=run)
        done = archive.upload()
        states = {r["id"]: r["state"] for r in archive.db.execute("SELECT id, state FROM occurrences")}
        check("writer: both classes sealed, put, read back and receipted",
              lambda: (set(states.values()) == {"remote_verified"} and not done["errors"], json.dumps(done["objects"])))
        reader = Reader(cache=tmp / "fresh-cache")

        def restore():
            listed = reader.find(remote_only=True, run=run)
            got = reader.fetch(ordinary["id"], tmp / "restored", flat=True)
            same = all((tmp / "restored" / rel).read_bytes() == data for rel, data in files.items())
            return same and len(listed) == 2, f"{got['files']} files, {got['bytes']} bytes from an empty cache; {len(listed)} listed"
        check("reader: lists by run and restores every member from the store alone", restore)

        def offline():
            got = Reader(cache=tmp / "fresh-cache", offline=True).fetch(ordinary["id"], tmp / "again", flat=True)
            return got["bytes"] == sum(map(len, files.values())), "the same fetch repeated with no network"
        check("reader: a verified cache hit reads offline", offline)

        def restricted_listed():
            doc = next(d for d in reader.find(remote_only=True, run=run) if d["id"] == restricted["id"])
            try:
                reader.fetch(restricted["id"], tmp / "no")
            except Unavailable as e:
                return doc.get("logical") is None and "restricted" in str(e), "listed as restricted, with no name and no bytes"
            return False, "an ordinary reader fetched a restricted occurrence"
        check("reader: a restricted occurrence is discoverable, not readable", restricted_listed)
        if not os.environ.get("ITL_ORIGINALS_STORE"):
            key = object_key(restricted["raw"]["sha256"], "gzip")
            okey = f"occurrences/{id_date(ordinary['id'])}/{ordinary['id']}.json"
            # Every probe is admitted by the host's budget and measured, under an endpoint of its own (`canary:...`):
            # until 2026-12-03 they went out beside it, one at a time and uncounted.
            budget = _transfers().budget()
            probe = lambda credential, bucket, probing=True: Budgeted(R2Store(credential, bucket, probing=probing), f"canary:r2:{bucket}")
            ordinary_reader = lambda bucket: probe(CREDENTIALS / CREDENTIAL_FILES["ordinary"], bucket)
            check("ordinary token: GET of a known restricted key is refused",
                  lambda: refused(lambda: read_all(ordinary_reader(BUCKETS["restricted"]), key)))
            check("ordinary token: PUT is refused",
                  lambda: refused(lambda: ordinary_reader(BUCKETS["ordinary"]).put_if_absent(f"canary/forged-{run}", tmp / "restricted.bin")))

            def delete():
                with budget.admit(f"canary:r2:{BUCKETS['ordinary']}", "DELETE", write=True) as slot:
                    conn, r = ordinary_reader(BUCKETS["ordinary"])._request("DELETE", okey)
                    with contextlib.closing(conn):
                        r.read()
                    slot.record["outcome"] = _transfers().classify(status=r.status)
                return r.status == 403 and read_all(reader.store("ordinary"), okey) is not None, f"HTTP {r.status}; the receipt is still there"
            check("ordinary token: DELETE is refused", delete)
            check("restricted token: reads its class",
                  lambda: (read_verified(probe(CREDENTIALS / CREDENTIAL_FILES["restricted"], BUCKETS["restricted"], probing=False), key,
                                         restricted["raw"]["sha256"], "gzip", 2048) == "ok", "the restricted canary, read back whole"))
            check("restricted token: the ordinary class and writes are refused", lambda: (
                refused(lambda: read_all(probe(CREDENTIALS / CREDENTIAL_FILES["restricted"], BUCKETS["ordinary"]), okey))[0]
                and refused(lambda: probe(CREDENTIALS / CREDENTIAL_FILES["restricted"], BUCKETS["restricted"], probing=False).put_if_absent(
                    f"canary/forged-{run}", tmp / "restricted.bin"))[0], "GET of the ordinary receipt and PUT both HTTP 403"))
            traces = Path.home() / ".config/llm-traces/r2-credentials"
            if traces.exists():
                check("public traces' token: reads neither class", lambda: (
                    all(refused(lambda b=b, k=k: read_all(probe(traces, b), k))[0]
                        for b, k in ((BUCKETS["ordinary"], okey), (BUCKETS["restricted"], key))), "both HTTP 403"))

            def worker():
                seen = []
                for k in (okey, key, f"{BUCKETS['ordinary']}/{okey}"):
                    with budget.admit("canary:worker", "GET") as slot:
                        try:
                            with urllib.request.urlopen(urllib.request.Request(
                                    f"https://terminalvalue.net/raw-traces/{k}", headers={"User-Agent": "in-the-loop-artifacts-canary"}), timeout=30) as r:
                                seen.append(r.status)
                        except urllib.error.HTTPError as e:
                            seen.append(e.code)
                        slot.record["outcome"] = _transfers().classify(status=seen[-1])
                    time.sleep(1)
                return all(code == 404 for code in seen), f"HTTP {seen} for the canary's keys"
            check("public Worker: serves neither class", worker)
        archive.close()
    return out


# --------------------------------------------------------------------------- command line

def _source(rev: str | None) -> dict | None:
    return {"commit": rev} if rev else None


def _line(doc: dict) -> str:
    custody = doc.get("custody") or {}
    where = doc.get("logical") or "(restricted)"
    size = (doc.get("raw") or {}).get("bytes")
    return (f"{doc['id']}  {custody.get('state', '?'):16} {doc.get('access', '?'):10} {doc.get('kind', '?'):18} "
            f"{(str(size) if size is not None else '-'):>12}  {doc.get('job') or doc.get('session') or doc.get('run') or '-'}"
            f"{'#' + str(doc['attempt']) if doc.get('attempt') else ''}  {where}")


def cmd_withdraw(args) -> int:
    """`withdraw`: name occurrences captured on this machine, by id or by what `list` selects by, and mark them
    withdrawn. The decision is a person's, as allowing a source is: from an agent's session, or without a terminal,
    nothing is changed and the command says who may. `--dry-run` shows what would be withdrawn, to anyone."""
    selectors = {k: getattr(args, k) for k in ("run", "job", "session", "kind", "attempt")}
    if not args.ids and not any(v is not None for v in selectors.values()) and not args.source and not args.digest:
        print("error: name what to withdraw: occurrence ids, or --run, --job, --session, --kind, --source, --digest", file=sys.stderr)
        return 2
    if not (home() / "journal.sqlite").exists():
        raise Unavailable("this machine has no archive journal: an occurrence is withdrawn on the machine that captured it")
    archive = Archive()
    try:
        chosen = {}
        if any(v is not None for v in selectors.values()) or args.source or args.digest:
            for r in archive.rows(**selectors):
                if args.source and not any(str(v).startswith(args.source) for v in (r.get("source") or {}).values() if v):
                    continue
                if args.digest and args.digest not in ((r.get("raw") or {}).get("sha256"), (r.get("inventory") or {}).get("sha256")):
                    continue
                if not args.ids or r["id"] in args.ids:
                    chosen[r["id"]] = r
        else:
            known = {r["id"]: r for r in archive.rows()}
            chosen = {i: known[i] for i in args.ids if i in known}
        unknown = [i for i in args.ids if i not in chosen]
        standing = [r for r in chosen.values() if r["custody"]["state"] != "withdrawn"]
        for r in chosen.values():
            print(_line(r))
        size = sum((r.get("raw") or {}).get("bytes") or 0 for r in standing)
        print(f"{len(standing)} occurrence(s) to withdraw, {size:,} original bytes"
              + (f"; {len(chosen) - len(standing)} already withdrawn" if len(chosen) != len(standing) else "")
              + (f"; not captured on this machine, or not matching: {', '.join(unknown)}" if unknown else ""))
        if args.dry_run:
            print("dry run: nothing was changed")
            return 0
        if not person_at_terminal():
            print("refused: withdrawing archive records is a person's decision. Run this in your own terminal; from an agent's "
                  "session, and without a terminal, only --dry-run looks. Nothing was changed.", file=sys.stderr)
            return 2
        if not standing:
            return 0
        if not args.yes and input(f"Type {len(standing)} to withdraw them: ").strip() != str(len(standing)):
            print("nothing was changed")
            return 1
        done = archive.withdraw([r["id"] for r in standing], args.reason, f"a person at a terminal on {socket.gethostname()}")
        print(f"withdrawn: {len(done['withdrawn'])} occurrence(s); {done['objects']} object(s), {done['stored_bytes']:,} stored bytes, "
              "left the upload queue. Nothing was deleted: readers on this machine refuse them from now on, and readers "
              "elsewhere once the uploader has published the marks (artifacts.py status says how many wait).")
    finally:
        archive.close()
    kick()
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="artifacts.py", description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def identity(c):
        for flag in ("--run", "--job", "--session", "--source"):
            c.add_argument(flag)
        c.add_argument("--attempt", type=int)

    c = sub.add_parser("capture")
    c.add_argument("path")
    c.add_argument("--kind", required=True)
    c.add_argument("--logical", required=True)
    c.add_argument("--stream")
    c.add_argument("--partial", action="store_true")
    c.add_argument("--expect", nargs="*", default=[])
    identity(c)
    c = sub.add_parser("missing")
    c.add_argument("--kind", required=True)
    c.add_argument("--logical", required=True)
    c.add_argument("--reason", required=True)
    c.add_argument("--lost", action="store_true")
    identity(c)
    c = sub.add_parser("upload")
    c.add_argument("--loop", action="store_true")
    c.add_argument("--drain", action="store_true")
    c.add_argument("--stay", action="store_true", help="with --drain: wait out retries instead of leaving them for the next drain")
    c.add_argument("--workers", type=int, help="threads waiting for a slot of the host's budget (default and most: its requests)")
    c.add_argument("--limit", type=int, default=1000)
    c.add_argument("--interval", type=int, default=60)
    c = sub.add_parser("status")
    c.add_argument("--json", action="store_true")
    c = sub.add_parser("list")
    identity(c)
    for flag in ("--digest", "--kind"):
        c.add_argument(flag)
    c.add_argument("--captured", metavar="WHEN", default="", help="only ids that begin with this time in UTC, such as 20261225 for a day or 20261225T00 for its first hour")
    c.add_argument("--include-attempts", action="store_true")
    c.add_argument("--remote-only", action="store_true")
    c.add_argument("--withdrawn", action="store_true", help="list the withdrawn occurrences too, with that state")
    c.add_argument("--offline", action="store_true")
    c.add_argument("--json", action="store_true")
    c = sub.add_parser("show")
    c.add_argument("id")
    c.add_argument("--offline", action="store_true")
    c = sub.add_parser("fetch")
    c.add_argument("id")
    c.add_argument("--to", required=True)
    c.add_argument("--prefix", action="store_true")
    c.add_argument("--flat", action="store_true")
    c.add_argument("--offline", action="store_true")
    c = sub.add_parser("analyze")
    c.add_argument("id")
    c.add_argument("--purpose", required=True)
    c.add_argument("--verify-snapshot", metavar="SHA256", help="restore a withheld log from the store to a digest only")
    c = sub.add_parser("withdraw")
    c.add_argument("ids", nargs="*")
    identity(c)
    for flag in ("--digest", "--kind"):
        c.add_argument(flag)
    c.add_argument("--reason", required=True)
    c.add_argument("--dry-run", action="store_true", help="say what would be withdrawn, and change nothing (anyone may)")
    c.add_argument("--yes", action="store_true", help="do not ask for the count to be typed back")
    sub.add_parser("recover")
    sub.add_parser("canary")
    c = sub.add_parser("verify")
    c.add_argument("ids", nargs="*")
    args = p.parse_args(argv)
    if args.cmd == "list" and not re.fullmatch(r"(\d{8}(T[0-9a-fZ-]*)?)?", args.captured):
        p.error("--captured takes the beginning of an id, at least its day, such as 20261225")

    def listing_reader():
        reader = Reader(offline=args.offline)
        if (home() / "journal.sqlite").exists():
            reader.journal = Archive()
        return reader

    try:
        if args.cmd == "capture":
            archive, meta = Archive(), dict(run=args.run, job=args.job, attempt=args.attempt, session=args.session, source=_source(args.source))
            record = archive.capture_stream(Path(args.path), args.stream, args.kind, args.logical, **meta) if args.stream else \
                archive.capture(Path(args.path), args.kind, args.logical, status="partial" if args.partial else "complete",
                                expected=args.expect, **meta)
            print(json.dumps({k: record[k] for k in ("id", "kind", "access", "status", "raw", "inventory")}, indent=1) if record
                  else "nothing captured (nothing new, or capture is switched off)")
        elif args.cmd == "missing":
            record = Archive().missing(args.kind, args.logical, args.reason, lost=args.lost, run=args.run, job=args.job,
                                       attempt=args.attempt, session=args.session, source=_source(args.source))
            print(record["id"] if record else "capture is switched off")
        elif args.cmd == "upload":
            archive = Archive()
            if args.drain:
                done = archive.drain(args.workers, stay=args.stay)
                print(f"{iso()} " + (json.dumps(done) if done else "another uploader is at work on this spool"), flush=True)
                return 1 if done and (done["errors"] or done["objects"].get("integrity_failure")) else 0
            while True:
                done = archive.upload(args.limit, workers=args.workers)
                print(json.dumps(done), flush=True)
                if not args.loop:
                    return 1 if done["errors"] or done["objects"].get("integrity_failure") else 0
                time.sleep(args.interval)
        elif args.cmd == "status":
            status = Archive().status()
            if args.json:
                print(json.dumps(status, indent=1))
            else:
                print(f"spool {status['home']}: {status['disk']['free_bytes']:,} bytes free (reserve {status['disk']['reserve_bytes']:,})")
                for state in STATES:
                    if state in status["occurrences"]:
                        o = status["occurrences"][state]
                        print(f"  {state:18} {o['occurrences']:6} occurrence(s)  {o['bytes']:>15,} original bytes")
                for state, o in sorted(status["objects"].items()):
                    print(f"  objects {state:18} {o['objects']:6}  {o['stored_bytes']:>15,} stored bytes  {o['retries']} retries")
                print(f"  oldest unverified: {status['oldest_unverified'] or 'none'}; last remote verification: {status['last_remote_verification'] or 'none'}")
                print(f"  exposure to the loss of this machine: {status['exposure']}")
                if status["marks_waiting"]:
                    print(f"  {status['marks_waiting']} mark(s) of a withdrawal or a closed log wait to be published to the store")
                for folder, there in status["run_records_owed"]:
                    print(f"  run records not archived yet: {folder}, " + (
                        "a retry is noted for the next commit or sync" if there else "gone, replaced or not readable: a retry can't be confirmed"))
                if status["run_records_owed"]:
                    print("    Keep these files unchanged in place until their archiving is verified. A retry reads only what remains. Whether an "
                          "earlier version was archived stays unknown, also when its folder is no longer named here")
                for e in status["errors"]:
                    print(f"  {e['state']}: object {e['digest'][:12]} after {e['attempts']} attempt(s): {e['last_error']}")
        elif args.cmd == "list":
            reader = listing_reader()
            found = reader.find(remote_only=args.remote_only, withdrawn=args.withdrawn, captured=args.captured, run=args.run, job=args.job, session=args.session,
                                kind=args.kind, attempt=args.attempt, source=args.source, digest=args.digest)
            if not args.include_attempts and args.attempt is None:  # each job's last attempt only
                last = {}
                for doc in found:
                    if doc.get("job"):
                        last[doc["job"]] = max(last.get(doc["job"], 0), doc.get("attempt") or 0)
                found = [d for d in found if not d.get("job") or (d.get("attempt") or 0) == last[d["job"]]]
            if reader.remote_error:
                print(f"warn: the store was not read ({reader.remote_error}); this is what this machine knows", file=sys.stderr)
            print(json.dumps(found, indent=1) if args.json else "\n".join(_line(d) for d in found) or "no occurrence matches")
        elif args.cmd == "show":
            reader = listing_reader()
            doc = next((d for d in reader.catalog(withdrawn=True).values() if d["id"] == args.id), None)
            if doc is None:
                raise Unavailable(f"{args.id} is not in the archive")
            print(json.dumps(doc, indent=1, sort_keys=True))
        elif args.cmd == "fetch":
            print(json.dumps(Reader(offline=args.offline).fetch(args.id, Path(args.to), prefix=args.prefix, flat=args.flat), indent=1))
        elif args.cmd == "analyze":
            print(json.dumps(analyze(args.id, args.purpose, Archive(), args.verify_snapshot), indent=1))
        elif args.cmd == "withdraw":
            return cmd_withdraw(args)
        elif args.cmd == "recover":
            print(json.dumps(Archive().recover(), indent=1))
        elif args.cmd == "canary":
            results = canary()
            for name, passed, detail in results:
                print(f"{'pass' if passed else 'FAIL'}  {name}: {detail}")
            print(f"{sum(p for _, p, _ in results)} of {len(results)} checks passed")
            return 0 if all(p for _, p, _ in results) else 1
        elif args.cmd == "verify":
            with contextlib.closing(Archive()) as archive:
                n, streamed, bad = archive.verify_spool(args.ids)
            print(f"{n} local sealed object(s) re-hashed, {streamed} streamed object(s) in verified remote custody, "
                  f"{len(bad)} damaged or gone" + "".join(f"\n  {d}" for d in bad))
            return 1 if bad else 0
    except (Unavailable, ManifestError, SpoolFull, StoreError) as e:
        print(f"unavailable: {e}" if isinstance(e, Unavailable) else f"error: {e}", file=sys.stderr)
        return 3 if isinstance(e, Unavailable) else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
