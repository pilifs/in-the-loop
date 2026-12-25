"""`sync.py checkpoint`: put a committed revision on the remote `develop`, fast, from wherever work stands.

A checkpoint is a planning snapshot of the code: a remote commit another agent can read while this machine is
still at work. It is not a promotion (`sync.py push --bookmark main`): no default test run, no proof job, no trace
rendering, no log upload and no wait for the private uploader happen here, and nothing in the working copy is read
or written, so another session's uncommitted files stay exactly as they are.

What it does, in order:

  1. resolves REV once, to one committed revision, and reads the remote's `develop` and `main`;
  2. refuses unless `develop` can move forward to it (never a force, never another ref or remote);
  3. reads the git objects and commit messages the push would expose for the first time, through every outgoing
     commit and merge parent (a file deleted at the tip still travels in the parent that held it), and refuses on:
     an unresolved conflict; a raw payload path; an unsafe file name; a blob over the size limit; a credential, or
     this machine's own secrets or account identifiers, in any blob or message; anything the redactor would still
     change in a file the trace tools publish; a redaction decision no person or delegated watcher is recorded as
     having taken; a container that could not be opened to be read. A compressed file is read as what it opens to
     (gzip, zip, xz, zstd and bzip2, one inside another too) and UTF-16 or UTF-32 text as its text. The redaction
     decisions applied are the ones the pushed commit itself holds, never the asking checkout's files. A replace
     ref or a graft, under which git would show this command one object and send another, stops it at once. A blob's verdict is kept by its git id and the policy, so the work grows with the new bytes
     (git names each new blob once, by the first path it has: content already on the remote is not new). A path
     is judged wherever an outgoing commit puts a file, whether or not its bytes are new: content the remote
     already holds as code is read again by the trace files' rules when a commit places it among them, and a
     raw payload path is refused whatever it holds. A value the same file already holds on the remote is not
     new either: an edit to a test that carries a made-up credential does not expose it a second time. Every
     outgoing commit's message is read, however many there are;
  4. pushes exactly `SHA:refs/heads/develop` to `origin`, and if the answer is lost reads the remote before saying
     anything;
  5. writes a receipt outside the tree: the commits, the scan, and which evidence is public, which is pending
     (sealed on this machine only, or queued for upload) and which is verified in the private archive. What the
     receipt will say is written down before the push (an intent beside it), so a command killed between the
     remote's answer and the receipt is finished by the next one: it finds the remote at the commit, and writes
     the receipt the first would have.

`sync.py checkpoint --bootstrap` creates `develop` where the remote `main` is, once.

The command boundary declares the services this workflow consumes in Services.
"""
from __future__ import annotations

from sync_interfaces import Services
from measure import perf

import bz2
import fcntl
from functools import partial
import git_objects
import held_results
from promotion_records import DEVELOP, MAIN, REMOTE, git, have, jq
import hashlib
import io
import json
import lzma
import os
import re
import subprocess
import sys
import time
import zipfile
import zlib
from datetime import datetime, timezone
from pathlib import Path

LOCK_WAIT = 900      # seconds a checkpoint waits for another one on this machine: longer than a push may take
POLICY = 6           # bump when a rule below changes what is refused: every kept verdict is then worked out again
# 5 (2026-12-02): a damaged gzip is read up to the byte that is wrong, a member after zero padding is opened, and
# nothing is kept from a part. The verdicts kept under 4 include "clean" for a gzip that was read in its compressed
# form alone, and they were still answers until this number changed.
# 6 (2026-12-03): zip, xz, zstd and bzip2 are opened as gzip is, one inside another too, UTF-16 and UTF-32 text is
# read as text, and a container that cannot be opened is refused. The verdicts kept under 5 include "clean" for each
# of those read in its stored form alone.
PAGE = 1000          # commits whose messages one `git log` is asked for: every outgoing commit is read, page by page

MAX_BLOB = 16 << 20  # a larger blob is refused: GitHub warns at 50 MiB and refuses at 100, and none here is meant to be near
RECEIPT_SCHEMA = "itl-checkpoint/v1"
# Publication summaries (llm-dlc/artifacts/) are written for the public: each gets the redactor's whole rule set, as
# a trace file does, and a size limit, so that an unbounded inventory cannot come back into git by this door.
SUMMARIES = "llm-dlc/artifacts/"
SUMMARY_MAX, CATALOG_MAX = 64 << 10, 256 << 10
# A gzip blob is read as what it opens to: a pack of per-case records (examples/tools/targets/case_pack.py) publishes
# every byte inside it, and the rules see none of them in the compressed form. One that opens to more than this is
# refused, since nothing read it. 512 MiB since 2026-11-23: the JBMC fast-follow's packaged-JBMC rows archive opens
# to 267 MiB of JSON (50-64 MiB per file), which is read in full in a few seconds within the watcher's memory cap.
OPENED_MAX = 512 << 20
OPENED_STEP = 1 << 16  # compressed bytes opened at a time: a member that breaks off loses nothing before its last step
OPENED_DEPTH = 4       # containers one inside another that are opened: a jar in a zip in a gzip, and one more
UNREAD = "compressed-beyond-scan"   # it opens to more than OPENED_MAX
CLOSED = "container-not-opened"     # it could not be opened: encrypted, damaged, nested too deep, or of a kind with no reader here
NOT_READ = (UNREAD, CLOSED)         # refused whatever anyone accepted: nothing read it
NOT_READ_WHY = {UNREAD: f"it opens to more than the {OPENED_MAX >> 20} MiB that are read",
                CLOSED: "a compressed container that could not be opened to be read (encrypted, damaged, nested more than "
                        f"{OPENED_DEPTH} deep, or of a kind this command has no reader for)"}
# Compressed containers that are recognised and have no reader here: refused, since nothing would read what they hold.
NO_READER = ((b"7z\xbc\xaf\x27\x1c", "7z"), (b"Rar!\x1a\x07", "rar"), (b"\x04\x22\x4d\x18", "lz4"), (b"LZIP", "lzip"), (b"\x1f\x9d", "compress"))
# Paths that hold raw payloads or private records and are never committed on purpose: each is gitignored, so one
# among the outgoing objects was forced in or came from a broken ignore file.
RAW_PATHS = [(re.compile(p), why) for p, why in (
    (r"^llm-dlc/traces/[^/]+/logs/", "a session's log snapshot (published through the CDN, never through git)"),
    (r"^llm-dlc/loop-summaries/", "a loop's private run record"),
    (r"^verification/\.state/", "the runner's state"),
    (r"(^|/)\.env(\.[^/]*)?$", "an environment file"),
    (r"(^|/)(r2-credentials|r2-originals-[^/]*|cloudflare-token)$", "a credential file"),
    (r"(^|/)originals/(spool|intake|tmp)/|(^|/)journal\.sqlite(-wal|-shm)?$", "the private archive's spool"),
    (r"(^|/)\.claude\.json$|(^|/)\.claude/projects/|(^|/)\.codex/(sessions|auth\.json)", "a client's own session store"),
)]
ENV_EXAMPLES = re.compile(r"(^|/)\.env\.(example|sample|template)$")
# Credential formats that are recognisable on sight and kinds that are real by construction (this machine's own
# secrets and account identifiers): refused in every outgoing blob and message. The redactor's other kinds are
# shaped by their context (KEY=value, user:password@host, a home directory) and match ordinary code and test
# fixtures, so they are refused only where the redactor's output is what is published: the trace files.
STRICT_KINDS = frozenset({
    "local-secret", "account-id", "anthropic-key", "langfuse-key", "api-key", "github-token", "gitlab-token", "aws-key",
    "google-key", "google-oauth", "slack-token", "slack-webhook", "discord-webhook", "npm-token", "huggingface-token",
    "stripe-key", "sendgrid-key", "private-key", "signed-url",
})
REFUSED_ARGS = ("--all", "--bookmark", "-b", "--remote", "--force", "-f", "--allow-backwards", "--tracked", "--deleted",
                "--mirror", "--tags", "--change", "-c", "--revisions", "-r", "--named", "--allow-new")


def remote_ref(s: Services, name: str) -> str | None:
    """What the remote's branch points at now, asked of the remote. None when it has no such branch."""
    r = git(s, "ls-remote", REMOTE, f"refs/heads/{name}", timeout=60)
    if r.returncode:
        raise RuntimeError(f"cannot read {REMOTE}: {r.stderr.decode(errors='replace').strip()[:300]}")
    for line in r.stdout.decode().splitlines():
        sha, _, ref = line.partition("\t")
        if ref == f"refs/heads/{name}":
            return sha
    return None


def is_ancestor(s: Services, old: str, new: str) -> bool:
    return git(s, "merge-base", "--is-ancestor", old, new).returncode == 0


def resolve(s: Services, rev: str) -> dict:
    """REV as one committed revision, or a ValueError saying why it is not one."""
    template = 'commit_id ++ "\\t" ++ change_id ++ "\\t" ++ empty ++ "\\t" ++ conflict ++ "\\t" ++ json(description) ++ "\\n"'
    r = jq(s, "log", "--no-graph", "-r", rev, "-T", template)
    rows = r.stdout.splitlines()
    if r.returncode or len(rows) != 1:
        raise ValueError(f"--rev {rev!r} must name exactly one revision" + (f": {r.stderr.strip()[:200]}" if r.returncode else f", and names {len(rows)}"))
    commit, change, empty, conflict, desc = rows[0].split("\t", 4)
    desc = json.loads(desc)
    if not desc.strip():
        raise ValueError(f"{rev} ({change[:12]}) has no description: it is uncommitted work, which stays local. Name a committed "
                         "revision, such as @- (its owner can commit it first with `sync.py commit --only PATH ...`)")
    return {"commit": commit, "change": change, "description": desc, "conflict": conflict == "true"}


def unsafe_name(path: str) -> str | None:
    if any(ord(c) < 32 or ord(c) == 127 for c in path):
        return "a control character in its name"
    if "\\" in path:
        return "a backslash in its name"
    try:
        path.encode("utf-8")
    except UnicodeEncodeError:
        return "a name that is not UTF-8"
    parts = path.split("/")
    if any(p in ("", ".", "..") or p.lower() == ".git" for p in parts):
        return "an empty, dot or .git component in its path"
    if any(len(p.encode()) > 255 for p in parts) or len(path.encode()) > 4096:
        return "a name longer than a file system takes"
    if any(p != p.rstrip(" .") for p in parts):
        return "a component ending in a space or a dot"
    return None


def path_problems(path: str) -> list[str]:
    problems = [f"is {why}" for pattern, why in RAW_PATHS if pattern.search(path) and not ENV_EXAMPLES.search(path)]
    if (bad := unsafe_name(path)):
        problems.append(f"has {bad}")
    if path.startswith(".jjconflict-") or path == "JJ-CONFLICT-README":
        # How jj writes a commit with an unresolved conflict for git. Read from the paths themselves, whatever jj
        # answers when it is asked for conflicts: it knows nothing of a commit it has not imported.
        problems.append("is part of an unresolved conflict, as jj writes one into a git commit")
    return problems


class Verdicts:
    """What scanning a blob found, kept by its git id in the machine's detection store (detections.py): a blob
    never changes, so neither does what the same rules and literals find in it. The store holds the finding ids
    and counts, never a value and never a decision: whether a finding is waived is read from the decisions as they
    are now (`verdict`), so an acceptance or an approval changes the answer for the blobs that hold that finding
    and no other blob is read again. Until 2026-12-02 the decisions were part of the key, and each one emptied it."""

    def __init__(self, s, redact) -> None:
        import detections  # llm-dlc/tools/detections.py
        self.s, self.redact = s, redact
        self.scope = f"git-blob/{POLICY}/{OPENED_MAX}"  # an unread blob is read again when the room grows
        # A full audit (`LLM_TRACES_FULL=1`) reads nothing kept, here as in `check`: every blob is read again.
        self.store = detections.Detections.beside(redact, s.state.STATE, trusted=not s.state.full_audit([]))
        self.entries: dict[str, dict] = {}

    def load(self, oids: list[str]) -> None:
        self.entries |= {oid: e["found"] for oid, e in self.store.many(oids, self.scope).items() if isinstance(e.get("found"), dict)}

    def keep(self, rows: dict[str, dict]) -> None:
        self.entries |= rows
        self.store.put_many([(oid, {"found": found}, None, None) for oid, found in rows.items()], self.scope)

    def verdict(self, oid: str, strict: bool) -> dict[str, int]:
        """The kinds a blob is refused for under the decisions in force, with how often each occurs."""
        return refused_kinds(self.s, self.redact, self.entries[oid], strict)


def detect(s: Services, redact, data: bytes) -> dict[str, dict[str, int]]:
    """What the rules find in the content, before anyone's decision: kind -> {finding id: count}."""
    data, why = opened_or_why(data)
    if data is None:
        return {why: {"": 1}}
    try:
        text = data.decode()
    except UnicodeDecodeError:
        text = data.decode(errors="replace")
    leaks = redact.raw_hits(text)[0]
    return {kind: {s.state.finding_id(kind, value): n for value, n in found.items()} for kind, found in sorted(leaks.items())}


def refused_kinds(s, redact, found: dict[str, dict[str, int]], strict: bool) -> dict[str, int]:
    """content_kinds, from a detection: the findings no decision in force waives, of the kinds this path is held to."""
    out = {}
    for kind, ids in sorted(found.items()):
        if kind in NOT_READ:
            out[kind] = 1
        elif not strict or kind in STRICT_KINDS:
            if n := sum(count for fid, count in ids.items() if not redact.decided(kind, fid)):
                out[kind] = n
    return out


class _NotRead(Exception):
    """A blob that was not read, and which of NOT_READ says why."""

    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind


def opened(data: bytes) -> bytes | None:
    """The bytes to scan for a blob, or None when it was not read (opened_or_why says which way)."""
    return opened_or_why(data)[0]


def opened_or_why(data: bytes) -> tuple[bytes | None, str | None]:
    """(the bytes to scan for a blob, None), or (None, why it was not read: one of NOT_READ).

    A blob is scanned as itself, or as what it opens to: a gzip, zip, xz, zstd or bzip2 container gives every member
    it holds, each opened in turn when it is a container too (a jar in a zip, a tar's members after its gzip), with
    a zip's member names and its own stored bytes beside them; UTF-16 and UTF-32 text is given as the text it is
    (_as_text).
    Until 2026-12-03 gzip alone was opened, so a credential in a zip, an xz or a UTF-16 file went out read only in
    a form the rules see nothing in. What cannot be read is refused, never passed: more than OPENED_MAX in all
    (UNREAD), and a container that is encrypted, damaged, nested more than OPENED_DEPTH deep or of a kind with no
    reader here (CLOSED). A gzip keeps what it had before that day: a blob that only begins like one is scanned as
    it is, after whatever of it did open, since a member that breaks off (a wrong check sum, a damaged block) gives
    what it held up to the byte that is wrong, as `zcat` prints it."""
    try:
        return _opened(data, [OPENED_MAX], 0), None
    except _NotRead as e:
        return None, e.kind


def _kind_of(data: bytes) -> str | None:
    """Which container a blob is, by how it begins (a zip also by how it ends: one with bytes before its first
    member is still opened by every reader of zips)."""
    if data[:2] == b"\x1f\x8b":
        return "gzip"
    if data[:4] in (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08") or (b"PK\x05\x06" in data[-65557:] and zipfile.is_zipfile(io.BytesIO(data))):
        return "zip"
    if data[:6] == b"\xfd7zXZ\x00":
        return "xz"
    if data[:4] == b"\x28\xb5\x2f\xfd" or (data[1:4] == b"\x2a\x4d\x18" and 0x50 <= data[0] <= 0x5f):
        return "zstd"
    if data[:3] == b"BZh" and data[3:4] in b"123456789" and data[4:10] in (b"1AY&SY", b"\x17rE8P\x90"):
        return "bzip2"
    return next((name for magic, name in NO_READER if data.startswith(magic)), None)


def _opened(data: bytes, room: list[int], depth: int) -> bytes:
    kind = _kind_of(data)
    if kind is None:
        return _as_text(data)
    if depth >= OPENED_DEPTH or kind not in _OPENERS:
        raise _NotRead(CLOSED)
    out = []
    for name, member, again in _OPENERS[kind](data, room):
        if name:
            out.append(name.encode(errors="replace"))
        out.append(_opened(member, room, depth + 1) if again else member)
    return b"\n".join(out)


WIDE_RUN = re.compile(rb"(?:[\x20-\x7e\t\r\n]\x00{1,3}){8,}")  # eight characters of ASCII, each two or four bytes wide


def _as_text(data: bytes) -> bytes:
    """A blob that is no container, as the bytes the rules read: itself, or for text in two or four bytes a
    character the blob and that text after it. With a byte-order mark it is decoded as UTF-16 or UTF-32. Without
    one, wherever it holds a run of ASCII characters each followed by zero bytes (UTF-16 or UTF-32 text in a Latin
    script, and such strings inside a binary), the blob is given again with its zero bytes taken out, which is that
    text whichever end the bytes are ordered from."""
    if data[:4] in (b"\xff\xfe\x00\x00", b"\x00\x00\xfe\xff"):
        return data + b"\n" + data.decode("utf-32", errors="replace").encode("utf-8", errors="replace")
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data + b"\n" + data.decode("utf-16", errors="replace").encode("utf-8", errors="replace")
    if WIDE_RUN.search(data):
        return data + b"\n" + data.replace(b"\x00", b"")
    return data


def _open_gzip(data: bytes, room: list[int]) -> list[tuple[str, bytes, bool]]:
    """Every member of a gzip blob, and whatever follows the last. A member that breaks off gives what it held up to
    the byte that is wrong and then the blob as it is; zero bytes between members are padding to Python's gzip
    reader, which the repository's own tools read with, so a member after them is opened too (`zcat` stops there)."""
    parts, rest = [], data
    while rest[:2] == b"\x1f\x8b":
        stream, got, at, broken = zlib.decompressobj(16 + zlib.MAX_WBITS), [], 0, False
        while at < len(rest) and not stream.eof:
            before, piece = stream.copy(), rest[at:at + OPENED_STEP]
            try:
                out = stream.decompress(piece, room[0] + 1)
            except zlib.error:
                # Again from where the last whole step ended, a byte at a time, up to the one that is wrong.
                stream, held, broken = before, [], True
                try:
                    for i in range(len(piece)):
                        held.append(stream.decompress(piece[i:i + 1]))
                except zlib.error:
                    pass
                out = b"".join(held)
            room[0] -= len(out)
            if room[0] < 0 or (not broken and stream.unconsumed_tail):
                raise _NotRead(UNREAD)
            got.append(out)
            if broken:
                break
            at += len(piece)
        parts.append(("", b"".join(got), True))
        if broken:
            return [*parts, ("", data, False)]
        if not stream.eof:
            return parts  # cut short: what there is of it
        rest = stream.unused_data + rest[at:]
        if (after := rest.lstrip(b"\0"))[:2] == b"\x1f\x8b":
            rest = after
    return [*parts, ("", rest, False)]


def _open_stream(make, errors: tuple, magic) -> "callable":
    """A reader for a format of streams one after another (xz, zstd, bzip2): each is opened whole or the blob is
    refused, and what follows the last stream, when it is no stream, is scanned as it is."""
    def reader(data: bytes, room: list[int]) -> list[tuple[str, bytes, bool]]:
        parts, rest = [], data
        while magic(rest):
            stream, got, piece = make(), [], rest
            try:
                while not stream.eof:
                    out = stream.decompress(piece, room[0] + 1)
                    piece = b""
                    room[0] -= len(out)
                    if room[0] < 0:
                        raise _NotRead(UNREAD)
                    got.append(out)
                    if not out and stream.needs_input and not stream.eof:
                        raise _NotRead(CLOSED)  # it breaks off: what there is of it is no reading of the whole
            except errors:
                raise _NotRead(CLOSED)
            parts.append(("", b"".join(got), True))
            rest = stream.unused_data.lstrip(b"\0")  # padding between streams
        return [*parts, ("", rest, False)] if rest else parts
    return reader


def _open_zip(data: bytes, room: list[int]) -> list[tuple[str, bytes, bool]]:
    """Every member of a zip (a jar, an office document, a wheel), with its name, and the blob as it is stored
    after them: a member kept without compression, a comment, and bytes outside every member are read there."""
    parts = []
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for info in archive.infolist():
                if info.flag_bits & 0x1:
                    raise _NotRead(CLOSED)  # encrypted: nothing here can read it
                if info.is_dir():
                    parts.append((info.filename, b"", False))
                    continue
                with archive.open(info) as member:
                    got = member.read(room[0] + 1)  # what it opens to, whatever size its header claims
                room[0] -= len(got)
                if room[0] < 0:
                    raise _NotRead(UNREAD)
                parts.append((info.filename, got, True))
    except _NotRead:
        raise
    except (zipfile.BadZipFile, zlib.error, lzma.LZMAError, EOFError, OSError, ValueError, NotImplementedError, RuntimeError):
        raise _NotRead(CLOSED)
    return [*parts, ("", data, False)]


def _zstd():
    try:
        from compression import zstd  # Python 3.14
    except ImportError:
        return None
    return zstd


_OPENERS = {
    "gzip": _open_gzip,
    "zip": _open_zip,
    "xz": _open_stream(lambda: lzma.LZMADecompressor(format=lzma.FORMAT_XZ), (lzma.LZMAError, EOFError), lambda d: d[:6] == b"\xfd7zXZ\x00"),
    "bzip2": _open_stream(bz2.BZ2Decompressor, (OSError, ValueError, EOFError), lambda d: d[:3] == b"BZh"),
}
if _zstd() is not None:
    _OPENERS["zstd"] = _open_stream(_zstd().ZstdDecompressor, (_zstd().ZstdError, EOFError),
                                    lambda d: d[:4] == b"\x28\xb5\x2f\xfd" or (d[1:4] == b"\x2a\x4d\x18" and 0x50 <= d[0] <= 0x5f))


def content_kinds(s, redact, data: bytes, strict: bool) -> dict[str, int]:
    """The kinds the content is refused for, with how often each occurs."""
    data, why = opened_or_why(data)
    if data is None:
        return {why: 1}
    try:
        text = data.decode()
    except UnicodeDecodeError:
        text = data.decode(errors="replace")
    hits = redact.leak_hits(text)
    return {kind: sum(found.values()) for kind, found in sorted(hits.items()) if not strict or kind in STRICT_KINDS}


def findings(s, redact, data: bytes, strict: bool) -> set[tuple[str, str]]:
    """The (kind, value) pairs the content is refused for. Values stay in this process. Content that was not read is
    one pair of its own, by its bytes: only the very same unread content at a base carries it (until 2026-12-02 any
    unread content at the same path did)."""
    raw = data
    data, why = opened_or_why(data)
    if data is None:
        return {(why, hashlib.sha256(raw).hexdigest())}
    hits = redact.leak_hits(data.decode(errors="replace"))
    return {(kind, value) for kind, found in hits.items() if not strict or kind in STRICT_KINDS for value in found}


def known_at_bases(s: Services, redact, path: str, bases: list[str], strict: bool) -> set[tuple[str, str]]:
    """The (kind, value) pairs the same file already holds at a base (the remote's `develop` or `main`)."""
    known: set[tuple[str, str]] = set()
    for base in bases:
        if base:
            r = git_objects.read(partial(git, s), "blob", f"{base}:{path}")
            if r.returncode == 0:
                known |= findings(s, redact, r.stdout, strict)
    return known


def carried(s: Services, redact, oid: str, path: str, bases: list[str], strict: bool) -> bool:
    """Whether everything a blob is refused for is already in the same file at a base (the remote's `develop` or
    `main`): an edit elsewhere in a file that holds a made-up credential, as the redaction tests do, re-issues the
    file whole and exposes nothing that was not public before. A value the base's copy does not hold is new."""
    new = findings(s, redact, git_objects.read(partial(git, s), "blob", oid).stdout, strict)
    return bool(new) and new <= known_at_bases(s, redact, path, bases, strict)


def outgoing_commits(s, target, bases, *, first_parent=False):
    """The checkpoint range. With first_parent, list the steps on the line from newest to oldest."""
    r = git(s, "rev-list", *(["--first-parent"] if first_parent else []), target, "--not", *(b for b in bases if b))
    if r.returncode:
        raise RuntimeError(f"git rev-list: {r.stderr.decode(errors='replace').strip()[:300]}")
    return r.stdout.decode().split()


def outgoing(s: Services, target: str, bases: list[str]) -> tuple[list[str], list[tuple[str, int, str]]]:
    """(commits, blobs as (id, size, path)) that a push of `target` would expose and `bases` do not already hold.
    Every outgoing commit's tree is walked, merge parents included."""
    exclude = [b for b in bases if b]
    commits = outgoing_commits(s, target, bases)
    listed = git(s, "rev-list", "--objects", target, "--not", *exclude, timeout=600)
    sized = git_objects.batch_check(partial(git, s), "%(objecttype) %(objectname) %(objectsize) %(rest)", listed.stdout)
    for r in (listed, sized):  # a list cut short would be scanned as the whole
        if r.returncode:
            raise RuntimeError(f"git could not list what the push would expose: {r.stderr.decode(errors='replace').strip()[:300]}")
    blobs = []
    for line in sized.stdout.decode(errors="surrogateescape").splitlines():
        kind, oid, size, *path = line.split(" ", 3)
        if kind == "blob":
            blobs.append((oid, int(size), path[0] if path else ""))
    return commits, blobs


def commit_objects(s: Services, commits: list[str]):
    return git_objects.commit_objects(partial(git, s), commits, PAGE)


def messages(s: Services, commits: list[str]):
    """(commit, message) of every commit named: the whole message, as the object holds it."""
    for sha, _, message in commit_objects(s, commits):
        yield sha, message


def summary_max(path: str) -> int:
    """How large a file under SUMMARIES may be."""
    return CATALOG_MAX if path.rsplit("/", 1)[-1].startswith("catalog-") else SUMMARY_MAX


def placements(s: Services, target: str, bases: list[str], *, strict=False) -> list[tuple[str, str]]:
    """(blob id, path) wherever an outgoing commit adds or changes a file, each pair once. `git rev-list --objects`
    names a new blob once and a blob the remote already holds never, so a path is not judged there when its content
    is not new: these are the paths themselves, read from every outgoing commit against each of its parents."""
    exclude = [b for b in bases if b]
    r = git(s, "log", "--format=", "--raw", "--no-abbrev", "--no-renames", "-m", "--root", "--diff-filter=AMT", "-z",
            target, "--not", *exclude, timeout=600)
    if r.returncode:
        raise RuntimeError(f"git log --raw: {r.stderr.decode(errors='replace').strip()[:300]}")
    found, fields, at = {}, r.stdout.split(b"\0"), 0
    while at + 1 < len(fields):
        meta = fields[at].lstrip(b"\n").split(b" ")
        if strict and (len(meta) != 5 or not meta[0].startswith(b":") or not fields[at + 1]
                       or not re.fullmatch(rb"[0-9a-f]{40}|[0-9a-f]{64}", meta[3])):
            raise RuntimeError("incomplete placement record")
        if len(meta) != 5 or not meta[0].startswith(b":"):
            at += 1
            continue
        if meta[1] not in (b"160000", b"040000"):  # a submodule's commit and a tree are not blobs
            found[meta[3].decode(), fields[at + 1].decode(errors="surrogateescape")] = None
        at += 2  # the path is read with its line, so a name that begins like one is never taken for one
    if strict and (at != len(fields) - 1 or fields[-1]):
        raise RuntimeError("incomplete placement list")
    return list(found)


def scan(s: Services, redact, commits: list[str], blobs: list[tuple[str, int, str]], target: str, bases: list[str],
         refused: list[tuple[str, str, bool, str]] | None = None, *, landing_root: Path | None = None) -> tuple[list[str], dict]:
    """(problems, counts) for what a push would expose. `refused`, when given, gets (blob, path, strict, problem)
    for each blob refused for what it holds, as `reviewable` reads it."""
    problems: list[str] = []
    verdicts = Verdicts(s, redact)
    stats = {"commits": len(commits), "blobs": len(blobs), "bytes": sum(b[1] for b in blobs), "scanned_blobs": 0,
             "scanned_bytes": 0, "kept_verdicts": 0, "carried": 0, "placed": 0}
    todo, flagged, judged_blobs, waiting, asked = [], [], [], [], {}
    # A file an outgoing commit places where the remote already holds its bytes elsewhere: its path is judged, and
    # among the trace files its content is read by their rules, which the place it came from was not held to.
    first = {(oid, path) for oid, _, path in blobs}
    published = lambda path: s.repo.trace_owned(path) or path.startswith(SUMMARIES)
    by_rule = {(oid, published(path)) for oid, _, path in blobs}
    places = placements(s, target, bases) if commits else []
    placed = [(oid, path) for oid, path in places if (oid, path) not in first]
    again = {}
    for oid, path in placed:  # one reading a blob under the trace files' rules, by the first such path it has
        if published(path) and (oid, True) not in by_rule:
            again.setdefault(oid, path)
    if again:
        sized = git_objects.batch_check(partial(git, s), "%(objectname) %(objectsize)", "".join(oid + "\n" for oid in again).encode())
        sizes = dict(line.split(" ")[:2] for line in sized.stdout.decode().splitlines() if not line.endswith("missing"))
        if sized.returncode or set(again) - set(sizes):
            # No answer is not "nothing to read": the blob would be judged by its path alone, and pushed.
            raise RuntimeError(f"git could not say what {len(set(again) - set(sizes)) or len(again)} file(s) placed among the trace files hold "
                               f"(cat-file ended with {sized.returncode})")
        again = [(oid, int(sizes[oid]), path) for oid, path in again.items()]
        stats["placed"] = len(again)
    again = list(again)
    judged = {path for _, _, path in [*blobs, *again]}
    for path in dict.fromkeys(path for _, path in placed if path not in judged):
        problems += [f"{path}: {problem}" for problem in path_problems(path)]
    blobs = [*blobs, *again]
    # A summary's size limit is of the path, and a blob is listed under one path only (the first `git rev-list` names
    # it by, or the first placement read again): every other place among the summaries is measured here. Until
    # 2026-12-03 a file over the limit passed when the same bytes were also committed under another name.
    sized = {oid: size for oid, size, _ in blobs}
    for oid, path in placed:
        if path not in judged and path.startswith(SUMMARIES) and sized.get(oid, 0) > summary_max(path):
            problems.append(f"{path}: is {sized[oid]:,} bytes, over what a publication summary may be: its detail belongs in the private archive")
    for oid, size, path in blobs:
        for problem in path_problems(path):
            problems.append(f"{path}: {problem}")
        if size > MAX_BLOB:
            problems.append(f"{path}: is {size:,} bytes, over the {MAX_BLOB:,} a blob may be (blob {oid[:12]})")
            continue
        if path.startswith(SUMMARIES) and size > summary_max(path):
            problems.append(f"{path}: is {size:,} bytes, over what a publication summary may be: its detail belongs in the private archive")
        judged_blobs.append((oid, size, path, not published(path)))
    verdicts.load([oid for oid, *_ in judged_blobs])
    for oid, size, path, strict in judged_blobs:
        if oid in verdicts.entries:
            stats["kept_verdicts"] += 1
            if verdicts.verdict(oid, strict):
                flagged.append((oid, path, strict))
            continue
        if oid not in asked:  # read once, whichever rules its paths are held to
            asked[oid] = None
            todo.append((oid, size))
        waiting.append((oid, path, strict))
    if todo:
        with perf.phase("scan outgoing blobs"):
            fresh = {}
            for oid, size, data in git_objects.blobs(s.repo.REPO, todo):
                fresh[oid] = detect(s, redact, data)
                stats["scanned_blobs"] += 1
                stats["scanned_bytes"] += size
        verdicts.keep(fresh)
        flagged += [(oid, path, strict) for oid, path, strict in waiting if verdicts.verdict(oid, strict)]
    for oid, path, strict in flagged:
        if carried(s, redact, oid, path, bases, strict=strict):
            stats["carried"] += 1
        else:
            found = verdicts.verdict(oid, strict)
            problems.append(f"{path}: holds {_kinds(found)} (blob {oid[:12]})"
                            + "".join(f": {NOT_READ_WHY[kind]}" for kind in NOT_READ if kind in found))
            if refused is not None:
                refused.append((oid, path, strict, problems[-1]))
    if commits:
        for sha, header, message in commit_objects(s, commits):
            if any(ord(c) < 32 and c != "\n" for c in header):
                problems.append(f"commit {sha[:12]}: has a control character in its header")
            if found := content_kinds(s, redact, header.encode(), strict=True):
                problems.append(f"commit {sha[:12]}: its header (author, committer or another field) holds {_kinds(found)}")
            if not message.strip():
                problems.append(f"commit {sha[:12]}: has no message")
            elif message.startswith("wip: another session's files"):
                problems.append(f"commit {sha[:12]}: is files `sync.py commit --only` set aside, not a commit of anyone's work")
            if any(ord(c) < 32 and c not in "\n\t" for c in message):
                problems.append(f"commit {sha[:12]}: has a control character in its message")
            if found := content_kinds(s, redact, message.encode(), strict=True):
                problems.append(f"commit {sha[:12]}: its message holds {_kinds(found)}")
        exclude = " | ".join(f"::{b}" for b in bases if b) or "none()"
        conflicted = jq(s, "log", "--no-graph", "-r", f"(::{target} ~ ({exclude})) & conflicts()", "-T", 'change_id.short(12) ++ "\\n"')
        if conflicted.returncode:
            # No answer is not "none": jj fails on a commit git holds and jj was never told of (`main` moved by
            # another machine and fetched with git), and that read as no conflict.
            problems.append(f"jj could not say which outgoing commits hold a conflict ({conflicted.stderr.strip()[:200]}): tell it "
                            f"what git holds (`jj git import`, or `jj git fetch --remote {REMOTE}`) and ask again")
        for change in conflicted.stdout.split():
            problems.append(f"change {change}: holds an unresolved conflict")
    # Ask after the long scan. A hold follows each path in history, even if Git already has the bytes.
    blocked = (held_results.before_landing(landing_root, [path for _, path in places]) if landing_root is not None
               else held_back(s, places, target, bases[0] if bases else None))
    if blocked:
        # Other diagnostics and proposals could identify a case that must stay private.
        if refused is not None:
            refused.clear()
        return blocked, stats
    return problems, stats


def _kinds(found: dict[str, int]) -> str:
    return ", ".join(f"{kind} ×{n}" for kind, n in found.items())


def evidence(s: Services, commits: list[str], target: str) -> dict:
    """Which evidence of the outgoing commits is public, which is pending, and what the private archive holds:
    ids and counts only. A pending log is one its session's manifest in the target's tree gives no URL for."""
    pointed = {}
    for _, message in messages(s, commits):
        for sid, sha in s.repo.TRAILER_RE.findall(message):
            if sha:
                pointed[sid, sha] = None
    manifests = s.repo.tree_files([(target, f"llm-dlc/traces/{sid}/manifest.json") for sid, _ in pointed]) if pointed else {}
    public, pending, withdrawn = [], [], []
    for sid, sha in pointed:
        raw = manifests.get((target, f"llm-dlc/traces/{sid}/manifest.json"))
        info = ((json.loads(raw).get("logs") or {}).get(sha) if raw else None) or {}
        (withdrawn if info.get("withdrawn") else public if info.get("url") else pending).append(f"{sid}/{sha[:12]}")
    out = {"trace_logs": {"public": len(public), "pending": len(pending), "withdrawn": len(withdrawn),
                          "pending_ids": sorted(pending)[:100]}}
    try:
        import artifacts
        if (artifacts.home() / "journal.sqlite").exists():
            archive = artifacts.Archive()
            try:
                status = archive.status()
            finally:
                archive.close()
            out["originals"] = {"by_state": {k: v["occurrences"] for k, v in status["occurrences"].items()},
                                "oldest_unverified": status["oldest_unverified"], "exposure": status["exposure"]}
        else:
            out["originals"] = {"note": "this machine has no private archive journal"}
    except Exception as e:  # the receipt says so; the archive never stops a checkpoint
        out["originals"] = {"note": f"the private archive could not be read: {type(e).__name__}"}
    return out


def altered_view(s: Services) -> list[str]:
    """What makes git show this repository other objects than a push sends: a replace ref (`git replace`), under
    which every reading here is of the replacement while the push sends the object replaced, and a graft file,
    under which the commits a range holds are not the ones the remote will see. Either stops a checkpoint, since
    what was scanned would not be what leaves. Raises RuntimeError when git cannot say."""
    found = []
    r = git(s, "for-each-ref", "--format=%(refname)", "refs/replace/")
    if r.returncode:
        raise RuntimeError(f"git could not list this repository's replace refs: {r.stderr.decode(errors='replace').strip()[:200]}")
    names = r.stdout.decode().split()
    if names:
        found.append(f"{len(names)} replace ref(s) are in effect ({names[0]}{', ...' if len(names) > 1 else ''}): what is scanned "
                     "here would be the replacement and what is pushed the object replaced. Remove them (`git replace -d`), or "
                     "rewrite the history they stand for")
    r = git(s, "rev-parse", "--git-common-dir")
    if r.returncode:
        raise RuntimeError(f"git could not say where this repository is kept: {r.stderr.decode(errors='replace').strip()[:200]}")
    common = Path(r.stdout.decode().strip())
    grafts = [(common if common.is_absolute() else s.repo.REPO / common) / "info" / "grafts"]
    if os.environ.get("GIT_GRAFT_FILE"):
        grafts.append(Path(os.environ["GIT_GRAFT_FILE"]))
    for path in grafts:
        try:
            lines = [line for line in path.read_text(errors="replace").splitlines() if line.strip() and not line.startswith("#")]
        except FileNotFoundError:
            continue
        except OSError as e:
            raise RuntimeError(f"the graft file {path} could not be read ({e.strerror})")
        if lines:
            found.append(f"a graft file is in effect ({path}, {len(lines)} line(s)): the commits read here have parents the "
                         "remote will not see. Remove it")
    return found


def ensure_immutable(s: Services) -> None:
    """A commit that is on the remote `develop` is published: jj must treat it as immutable, so that no later
    `sync.py commit` stamps a trailer on it and rewrites what others have fetched."""
    wanted = f"builtin_immutable_heads() | present({DEVELOP}@{REMOTE})"
    name = 'revset-aliases."immutable_heads()"'
    if jq(s, "config", "get", name).stdout.strip() != wanted:
        jq(s, "config", "set", "--repo", name, wanted)


def push(s: Services, sha: str, branch: str, expected: str | None) -> tuple[bool | None, str]:
    """Push exactly SHA to the remote's branch, forward only, and only if the branch is where `expected` says (None:
    not there yet). A push whose answer is lost or refused is settled by reading the remote: True when it holds the
    commit, False when it does not, None when it could not be read either, and nothing is known."""
    from publication_guard.gates import send
    return send(s.repo.REPO, sha, expected, lambda: _send(s, sha, branch, expected), branch=branch)


def _send(s, sha, branch, expected):
    lease = f"--force-with-lease=refs/heads/{branch}:{expected or ''}"  # with a forward-only target this forces nothing
    try:
        r = git(s, "push", "--no-follow-tags", "--no-verify", lease, REMOTE, f"{sha}:refs/heads/{branch}", timeout=600)
        said = r.stderr.decode(errors="replace").strip()
    except subprocess.TimeoutExpired:
        r, said = None, "git push did not answer in time"
    try:
        there = remote_ref(s, branch)
    except RuntimeError as e:  # None: it is not known whether the remote took it
        return None, f"{said or 'git push failed'}; and the remote could not be read to see what it holds: {e}"
    if there == sha:
        if r is None or r.returncode:
            seen_on_remote(s, branch, sha)
        return True, "pushed" if r is not None and r.returncode == 0 else "the push's answer was lost or an error, and the remote holds the commit"
    if r is None:
        # Given up on, not refused: the remote may take it a moment after it was read. Nothing is known yet.
        return None, f"git push did not answer in time, and the remote's {branch} is at {(there or 'nothing')[:12]} for now"
    return False, f"the remote's {branch} is at {(there or 'nothing')[:12]}, not {sha[:12]}: {said[-300:] or 'git push failed'}"


def seen_on_remote(s: Services, branch: str, sha: str) -> None:
    """Set this repository's view of the remote's branch to the commit the remote was just read to hold, as a fetch
    would. git moves that view only when a push's answer arrives, and jj counts a commit as published by it: after
    a push whose answer was lost, the commit others can fetch stayed one jj would rewrite (until 2026-12-02)."""
    if have(s, sha):
        git(s, "update-ref", f"refs/remotes/{REMOTE}/{branch}", sha)


def reviewable(s: Services, redact, rev: str) -> tuple[dict[str, dict], list[str]]:
    """What a person may accept as a false positive so that a checkpoint of REV is not refused for it, and what no
    acceptance clears. `redact` None: the redactor a checkpoint of REV uses, with the decisions REV itself holds. The first is each value that an outgoing blob holds and the same file at the remote's
    `develop` and `main` does not, the comparison `carried` makes: finding id -> {kind, value, masked, count, where},
    with `where` the paths and blob ids it is in. The value never leaves this process but at a person's terminal.
    The second is every other refusal: a conflict, a raw payload, a name, a size, a message, a decision, and a blob
    holding a kind that is never waived (this machine's own secrets and account identifiers) or that was not read.
    Those are fixed, not accepted."""
    with s.repo.read_only_jj():
        from publication_guard.gates import selected
        sha = (selected(s, rev) or resolve(s, rev))["commit"]
        if altered := altered_view(s):
            raise ValueError("; ".join(altered))
        develop, main = remote_ref(s, DEVELOP), remote_ref(s, MAIN)
        if develop is None or not have(s, develop) or not is_ancestor(s, develop, sha):
            raise ValueError(f"{rev} is not a revision a checkpoint can move {REMOTE}'s {DEVELOP} forward to: "
                             f"`sync.py checkpoint --rev {rev} --dry-run` says why")
        redact = redact or s.state.Redactor(at=sha)  # the decisions a checkpoint of it applies: the commit's own
        bases = [develop, main if main and have(s, main) else None]
        commits, blobs = outgoing(s, sha, bases)
        refused: list[tuple[str, str, bool, str]] = []
        problems, _ = scan(s, redact, commits, blobs, sha, bases, refused)
        problems += s.decisions.decision_problems(sha)
    rows: dict[str, dict] = {}
    waivable: set[str] = set()
    for oid, path, strict, problem in refused:
        new = findings(s, redact, git_objects.read(partial(git, s), "blob", oid).stdout, strict) - known_at_bases(s, redact, path, bases, strict)
        if any(kind in s.decisions.NEVER_REVIEWED or kind in NOT_READ for kind, _ in new):
            continue  # the blob stays refused whatever is accepted: none of its values is offered
        waivable.add(problem)
        for kind, value in new:
            row = rows.setdefault(s.state.finding_id(kind, value), {"kind": kind, "value": value, "masked": s.state.mask(value),
                                                              "count": 0, "where": set()})
            row["count"] += 1
            row["where"].add(f"{path} (blob {oid[:12]})")
    return rows, [p for p in problems if p not in waivable]


def held_back(s: Services, places: list[tuple[str, str]], sha: str, develop: str | None) -> list[str]:
    """What waits for a person because it might be a security problem, and new findings nobody has answered for."""
    from factory.landing.writer_workspace import configured
    try:
        if writer := configured(s.repo.REPO):
            writer.guard_candidate(sha, base=develop)
    except (ValueError, RuntimeError, OSError):
        return ["the writer could not clear this history against its retained collections"]

    def at(rev):
        def read(path):
            if rev is not None:
                shown = git(s, "show", f"{rev}:{path}")
                if not shown.returncode:
                    return shown.stdout
        return read

    def contents(rows):
        if rows:
            # The batch reader checks the size from each Git object header.
            for _, _, data in git_objects.blobs(s.repo.REPO, [(oid, None) for oid, _ in rows]):
                yield data

    return held_results.before_a_push(s.repo.REPO, places, contents, at(sha), at(develop))


def usage() -> int:
    print("usage: sync.py checkpoint --rev REV [--dry-run]\n       sync.py checkpoint --bootstrap", file=sys.stderr)
    return 2


def cmd_checkpoint(s: Services, args: list[str], *, expected_remote=None) -> int:
    queue_only = "--queue" in args
    args = [a for a in args if a != "--queue"]
    for i, a in enumerate(args):
        revision = i > 0 and args[i - 1] == "--rev"  # a revset may hold a colon; a refspec is never an argument here
        if a.split("=", 1)[0] in REFUSED_ARGS or "*" in a or (":" in a and not revision and not a.startswith("--")):
            print(f"sync.py checkpoint: {a!r} is not for this command. It pushes one committed revision to {REMOTE}'s "
                  f"{DEVELOP}, forward only: no other ref or remote, no pattern, no force", file=sys.stderr)
            return 2
    # Every jj call of this command, the ones sync.py's own helpers make included, leaves the working copy alone.
    with s.repo.read_only_jj():
        if expected_remote is None and "--dry-run" not in args and args != ["--bootstrap"] and len(args) == 2 and args[0] == "--rev":
            from factory.landing.writer_workspace import configured
            if authority := configured(s.repo.REPO):
                from factory.landing import writer_publication
                try:
                    return writer_publication.request_checkpoint(s, authority, args[1], queue_only)
                except (OSError, ValueError, RuntimeError) as exc:
                    print(f"checkpoint: {exc}", file=sys.stderr)
                    return 1
        if queue_only:
            return usage()
        if "--dry-run" in args or "--bootstrap" in args:
            return _checkpoint(s, args, expected_remote=expected_remote)
        # One checkpoint at a time on this machine, from before the remote is read: a second one of the same commit
        # used to find the first one's intent, between the remote's answer and its receipt, and write a receipt too.
        folder = s.state.STATE / "checkpoints"
        folder.mkdir(parents=True, exist_ok=True)
        with open(folder / "lock", "w") as lock:
            began, said = time.monotonic(), False
            while True:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if not said:
                        print(f"another checkpoint is at work on this machine: waiting for it, {LOCK_WAIT // 60} min at most", file=sys.stderr, flush=True)
                        said = True
                    if time.monotonic() - began > LOCK_WAIT:
                        print(f"not checkpointed: another checkpoint has held this machine's lock for {LOCK_WAIT // 60} min ({folder / 'lock'}): "
                              "it is stopped or hung, and is the user's or the watcher's to end. Nothing left this machine", file=sys.stderr)
                        return 1
                    time.sleep(0.2)
            if expected_remote is None:
                from factory.landing.writer_workspace import configured
                if configured(s.repo.REPO):
                    print("the writer changed before the checkpoint lock. Retry the same selected revision", file=sys.stderr)
                    return 1
            return _checkpoint(s, args, expected_remote=expected_remote)


def _checkpoint(s: Services, args: list[str], *, expected_remote=None) -> int:
    dry = "--dry-run" in args
    rest = [a for a in args if a != "--dry-run"]
    started, timing = time.perf_counter(), {}
    try:
        if rest == ["--bootstrap"]:
            return bootstrap(s)
        if len(rest) != 2 or rest[0] != "--rev":
            return usage()
        from publication_guard.gates import selected
        target = selected(s, rest[1]) or resolve(s, rest[1])
        t = time.perf_counter()
        develop, main = remote_ref(s, DEVELOP), remote_ref(s, MAIN)
        timing["remote"] = time.perf_counter() - t
    except (ValueError, RuntimeError) as e:
        print(f"not checkpointed: {e}", file=sys.stderr)
        return 1
    sha = target["commit"]
    if expected_remote and develop != expected_remote and develop != sha:
        print(f"checkpoint request is stale. Expected {expected_remote}, observed {develop}", file=sys.stderr)
        return 1
    try:  # before anything is concluded from this repository's commits: under a graft, which commit descends from which is not what the remote will see
        if altered := altered_view(s):
            raise RuntimeError("; ".join(altered))
    except RuntimeError as e:
        print(f"not checkpointed: {e}; nothing left this machine", file=sys.stderr)
        return 1
    if develop is None:
        print(f"not checkpointed: {REMOTE} has no {DEVELOP} yet. Create it where {MAIN} is with `sync.py checkpoint --bootstrap`", file=sys.stderr)
        return 1
    finished = finish_interrupted(s, develop, dry)
    if develop == sha:
        if sha not in finished:
            print(f"{DEVELOP} is already at {sha[:12]} ({target['change'][:12]}): nothing to push")
        return 0
    if not have(s, develop):
        print(f"not checkpointed: {REMOTE}'s {DEVELOP} is at {develop[:12]}, which this repository does not have: someone else "
              f"pushed. Fetch it (`jj git fetch --remote {REMOTE}`) and bring this line onto it; a checkpoint never forces", file=sys.stderr)
        return 1
    if not is_ancestor(s, develop, sha):
        print(f"not checkpointed: {sha[:12]} does not descend from {REMOTE}'s {DEVELOP} ({develop[:12]}). A checkpoint moves "
              f"{DEVELOP} forward only: merge or rebase onto it first", file=sys.stderr)
        return 1
    bases = [develop, main if main and have(s, main) else None]
    t = time.perf_counter()
    try:
        # The decisions in force are the ones the pushed commit holds, as a promotion's are the promoted commit's
        # (2026-12-03). Until then they were the asking checkout's files, so a decision its commit did not carry,
        # or an edit nobody had committed, could waive a finding in what the remote then held.
        redact = s.state.Redactor(at=sha)
        commits, blobs = outgoing(s, sha, bases)
        problems, stats = scan(s, redact, commits, blobs, sha, bases)
    except RuntimeError as e:  # what the push would expose could not be read whole: nothing is judged from a part
        print(f"not checkpointed: {e}; nothing left this machine", file=sys.stderr)
        return 1
    if target["conflict"] and not any(p.endswith("holds an unresolved conflict") for p in problems):
        problems.append(f"change {target['change'][:12]}: holds an unresolved conflict")  # the revision itself, whatever the range's query said
    problems += s.decisions.decision_problems(sha)
    timing["scan"] = time.perf_counter() - t
    if problems:
        for p in problems[:200]:
            print("ERROR", p)
        if len(problems) > 200:
            print(f"... and {len(problems) - 200} more")
        print(f"not checkpointed: {len(problems)} problem(s) in what the push would expose ({stats['commits']} commit(s), "
              f"{stats['blobs']:,} new blob(s)); nothing left this machine", file=sys.stderr)
        try:  # a decision that is in this checkout's files and not in the commit: said, since it used to count
            here = set(s.state.Redactor().reviewed) - set(redact.reviewed)
        except Exception:
            here = set()
        if here:
            print(f"{len(here)} redaction decision(s) in this checkout's files are not in {sha[:12]}: a checkpoint applies the "
                  "decisions of the commit it pushes. Commit them on this line and checkpoint that commit", file=sys.stderr)
        return 1
    receipt = {"schema": RECEIPT_SCHEMA, "remote": REMOTE, "bookmark": DEVELOP, "before": develop, "after": sha,
               "change": target["change"], "summary": target["description"].split("\n", 1)[0],
               "tree": git(s, "rev-parse", f"{sha}^{{tree}}").stdout.decode().strip(), "main": main,
               "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "policy": POLICY, "scan": stats,
               "evidence": evidence(s, commits, sha),
               "tests": "none run by the checkpoint: a checkpoint confers no test, proof or release status"}
    if dry:
        print(json.dumps(receipt, indent=1))
        print(f"dry run: {sha[:12]} would move {DEVELOP} from {develop[:12]}; nothing was pushed")
        return 0
    # What the receipt will say, on disk before the push: a command killed between the remote's answer and the
    # receipt leaves this, and the next one finishes from it (finish_interrupted).
    intent = intent_path(s, sha)
    intent.parent.mkdir(parents=True, exist_ok=True)
    s.state.atomic_write(intent, json.dumps(receipt, indent=1) + "\n")
    t = time.perf_counter()
    done, how = push(s, sha, DEVELOP, develop)
    timing["push"] = time.perf_counter() - t
    if done is None:
        # The remote may hold the commit: what the receipt would say stays, and the next checkpoint finishes from it
        # if it does. Until 2026-12-02 it was removed here, and a push that had landed then had no receipt, no
        # bindings, and a commit jj still counted as one it may rewrite.
        print(f"not known whether {REMOTE} took the push: {how}\nWhat this checkpoint would record is kept ({intent}): the "
              "same command finishes it if the remote holds the commit, and pushes again if it does not", file=sys.stderr)
        return 1
    if not done:
        intent.unlink(missing_ok=True)
        print(f"not checkpointed: {how}", file=sys.stderr)
        return 1
    jq(s, "git", "import")
    ensure_immutable(s)
    timing["total"] = time.perf_counter() - started
    receipt["timing_seconds"] = {k: round(v, 2) for k, v in timing.items()}
    receipt["pushed"] = how
    receipt["bindings"] = bind(s, commits, sha)
    save_receipt(s, receipt)
    intent.unlink(missing_ok=True)
    # What an earlier checkpoint here meant to record of a commit this push published: its own push never landed (the
    # remote did not hold the commit when this one began), and this receipt covers the commit. Left where it was, a
    # later checkpoint found the commit under `develop` and wrote a receipt of a push that never happened.
    for other in (s.state.STATE / "checkpoints").glob("*.intent.json"):
        if other.name.removesuffix(".intent.json") in set(commits):
            other.unlink(missing_ok=True)
    e = receipt["evidence"]["trace_logs"]
    print(f"checkpoint: {REMOTE}/{DEVELOP} {develop[:12]} -> {sha[:12]} ({stats['commits']} commit(s), {stats['blobs']:,} new blob(s), "
          f"{stats['scanned_blobs']:,} scanned now) in {timing['total']:.1f} s")
    print(f"  evidence: trace logs {e['public']} public, {e['pending']} pending; originals: "
          f"{(receipt['evidence'].get('originals') or {}).get('exposure') or (receipt['evidence'].get('originals') or {}).get('note')}")
    print(f"  receipt: {receipt_path(s, sha)}")
    return 0


def bootstrap(s: Services) -> int:
    main = remote_ref(s, MAIN)
    develop = remote_ref(s, DEVELOP)
    if develop is not None:
        print(f"{REMOTE} already has {DEVELOP}, at {develop[:12]}: nothing to bootstrap")
        return 0
    if main is None:
        print(f"not bootstrapped: {REMOTE} has no {MAIN} to start {DEVELOP} from", file=sys.stderr)
        return 1
    done, how = push(s, main, DEVELOP, None)  # a commit the remote already has: no object is sent
    if not done:
        print(f"not bootstrapped: {how}", file=sys.stderr)
        return 1
    jq(s, "git", "import")
    ensure_immutable(s)
    print(f"bootstrapped: {REMOTE}/{DEVELOP} created at {MAIN}'s commit {main[:12]}; checkpoints go forward from there")
    return 0


def bind(s: Services, commits: list[str], tip: str) -> dict:
    """Record, for each commit this checkpoint published, the trace lines it carries and the jobs whose results it
    added (promotion.py): the commit now exists for others and will not change, so this is when its binding is a
    fact. It never stops a checkpoint: what could not be recorded is said in the receipt."""
    try:
        return {"recorded": s.operations.record_bindings(commits, tip)}
    except Exception as e:
        return {"recorded": 0, "note": f"not recorded ({type(e).__name__}): the release inventory infers them from the commits"}


def receipt_path(s: Services, sha: str) -> Path:
    return s.state.STATE / "checkpoints" / f"{sha}.json"


def intent_path(s: Services, sha: str) -> Path:
    return s.state.STATE / "checkpoints" / f"{sha}.intent.json"


def finish_interrupted(s: Services, develop: str, dry: bool = False) -> list[str]:
    """Every checkpoint begun on this machine that wrote what its receipt would say and never the receipt, and whose
    commit the remote's `develop` now holds (it is at that commit, or at a later one of its line): the command was
    killed after the remote took the push, or could not learn whether it had. Do what each had left, once: tell jj,
    keep the commit immutable, bind its commits, write the receipt and seal it. Whichever commit is asked for next
    finishes them (until 2026-12-02 only a checkpoint of the very same commit did, and a watcher's next is of a
    later one). A dry run finishes nothing and says what waits. An intent whose commit the remote does not hold is
    left: its push did not go out, and a later checkpoint of the commit writes over it. Returns the commits finished."""
    finished = []
    for intent in sorted((s.state.STATE / "checkpoints").glob("*.intent.json")):
        sha = intent.name.removesuffix(".intent.json")
        try:
            receipt = json.loads(intent.read_text())
        except (OSError, ValueError):
            continue
        if receipt.get("after") != sha or receipt_path(s, sha).exists():
            if not dry:
                intent.unlink(missing_ok=True)
            continue
        if not have(s, sha) or not have(s, develop) or not (sha == develop or is_ancestor(s, sha, develop)):
            continue
        if sha != develop:
            from factory.landing.writer_workspace import configured
            if configured(s.repo.REPO):
                if not dry:
                    s.state.atomic_write(intent.with_suffix(".subsumed.json"), json.dumps(
                        {"selected": sha, "observed": develop, "before": receipt.get("before"),
                         "state": "subsumed", "individualTransition": "unconfirmed"}, sort_keys=True) + "\n")
                    intent.unlink(missing_ok=True)
                continue
        if dry:
            print(f"note: a checkpoint of {sha[:12]} ended before its receipt was written, and {REMOTE}/{DEVELOP} holds the commit: "
                  "the next checkpoint that is not a dry run writes the receipt")
            continue
        seen_on_remote(s, DEVELOP, develop)
        jq(s, "git", "import")
        ensure_immutable(s)
        receipt["pushed"] = ("a checkpoint of this commit ended before its receipt was written, and the remote holds the commit: "
                             "this receipt was written by a later command, and nothing was pushed again")
        receipt["acknowledged"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        try:  # from the bases this repository has: the remote's `main` may have been at a commit never fetched here
            bases = [b if b and have(s, b) else None for b in (receipt.get("before"), receipt.get("main"))]
            receipt["bindings"] = bind(s, outgoing(s, sha, bases)[0], sha)
        except RuntimeError as e:
            receipt["bindings"] = {"recorded": 0, "note": f"not recorded ({str(e)[:160]}): the release inventory infers them from the commits"}
        save_receipt(s, receipt)
        intent.unlink(missing_ok=True)
        finished.append(sha)
        print(f"checkpoint: {REMOTE}/{DEVELOP} holds {sha[:12]}, and a checkpoint of it here ended before its receipt: the "
              f"receipt is written now, nothing was pushed again\n  receipt: {receipt_path(s, sha)}")
    return finished


def save_receipt(s: Services, receipt: dict) -> None:
    """The receipt, on this machine, and as an ordinary occurrence in the private archive, so that a reader on
    another machine can ask for the checkpoint of a given commit (artifacts.py list --source SHA)."""
    path = receipt_path(s, receipt["after"])
    path.parent.mkdir(parents=True, exist_ok=True)
    s.state.atomic_write(path, json.dumps(receipt, indent=1) + "\n")
    try:
        import artifacts
        if not artifacts.off() and (artifacts.home() / "journal.sqlite").exists():
            archive = artifacts.Archive()
            try:
                archive.capture(path, "checkpoint-receipt", f"checkpoints/{receipt['after']}.json",
                                source={"commit": receipt["after"], "tree": receipt["tree"], "before": receipt["before"]})
            finally:
                archive.close()
            artifacts.kick()
    except Exception as e:
        print(f"note: the receipt was not sealed into the private archive ({type(e).__name__}); it is at {path}", file=sys.stderr)
