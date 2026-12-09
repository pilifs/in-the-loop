"""What decides a result that sync.py keeps between commands: the redactor, the local caches and
the helpers they use. Redactor.fingerprint covers the files in FINGERPRINTED, this one and the
rules. Redacted logs and scans depend on it. Verified gzip bytes have their own format version.
That holds only while this file imports nothing from sync.py or metrics.py: everything it runs is
then here, in the rules, in the standard library (the Python version is fingerprinted too) or in
measure.py, which only measures. test_performance.Fingerprints keeps it so. What sync.py hands in
is either part of the fingerprint (this machine's literals), applied when a result is read rather
than stored (reviewed findings), or verified here against a SHA-256 (a stored log, a file's bytes)."""
from __future__ import annotations

import fcntl
import gzip
import hashlib
import io
import json
import multiprocessing
import os
import re
import sys
import threading
import time
import weakref
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import BinaryIO, Callable

import redaction_rules  # llm-dlc/tools/redaction_rules.py
from measure import perf  # llm-dlc/tools/measure.py
from redaction_rules import MARKER_ID, NEVER_REVIEWED, REVIEW_KINDS, finding_id, markers_in, unkeyed_id  # noqa: F401 (callers read them here)

FINGERPRINTED = (Path(redaction_rules.__file__), Path(__file__))


def _mask(s: str) -> str:
    """Enough of a finding to recognise it, not enough to repeat it: scan output lands in transcripts, and the mask
    is kept in the caches and the published review lists. A value of four characters or fewer shows none of itself:
    until 2026-12-03 it was its own mask, so those files held the value."""
    return f"… ({len(s)} chars)" if len(s) <= 4 else s[:3] + "…" + s[-2:] + f" ({len(s)} chars)" if len(s) > 12 else s[:2] + "…" + s[-1]


def atomic_write(path: Path, data: str | bytes, private: bool = False) -> None:
    """Replace path with data in one step, as write_text or write_bytes would write it: into a
    temporary file of its own beside path, created exclusively under a name with this process,
    thread and a random part (two writers never share one, and none is left by a failed write),
    then renamed over path. private: readable by its owner only, from the first byte."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.{os.urandom(4).hex()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600 if private else 0o666)
    try:
        with open(fd, "w" if isinstance(data, str) else "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


CACHE_VERSION = 3              # bump when what an entry means changes (2: a scan also counts the markers of review kinds)
LEGACY_GZ_FORMAT = "workspace-gzip-sha256/v1"  # the two fields that historical gz: rows attest
BYTE_FORMAT = LEGACY_GZ_FORMAT  # bump independently when byte-verification semantics change
SHA256_HEX = re.compile("[0-9a-f]{64}")
WORKSPACE_VERIFICATIONS = "workspace snapshot byte verifications"
WORKSPACE_INFLATED = "workspace bytes inflated for identification"


def sha256(data) -> str:
    return hashlib.sha256(data).hexdigest()


def decoded(raw: bytes) -> str:
    """raw as Path.read_text(errors="replace") reads it: the default encoding, universal newlines."""
    return io.TextIOWrapper(io.BytesIO(raw), encoding=io.text_encoding(None), errors="replace").read()


def gz_digest(path: Path | BinaryIO) -> tuple[str, int]:
    """(SHA-256, length) of what a .gz file decompresses to, read and hashed a piece at a time: a log of hundreds of
    megabytes is never whole in memory for the sake of its name. Raises what gzip raises for a file that is not one
    or breaks off (EOFError, gzip.BadGzipFile, zlib.error), and OSError for one that cannot be read."""
    h, n = hashlib.sha256(), 0
    with perf.phase("hash"), gzip.open(path, "rb") as f:
        perf.count(WORKSPACE_VERIFICATIONS)
        try:
            while piece := f.read(1 << 20):
                h.update(piece)
                n += len(piece)
        finally:
            perf.count(WORKSPACE_INFLATED, n)
    perf.count("logs hashed in pieces")
    return h.hexdigest(), n


def stat_key(path: Path, st: os.stat_result) -> str:
    """What a file is recognised by without reading it: path, device, inode, size, modification and change times.
    The change time is the system's own record of the last write or attribute change, which no `touch` sets: bytes
    rewritten in place and given their old time back are a new key. Until 2026-12-03 the key had no change time,
    and such a file kept the digest of what it held before."""
    return f"stat:{path}:{st.st_dev}:{st.st_ino}:{st.st_size}:{st.st_mtime_ns}:{st.st_ctime_ns}"


def decompress(gz: bytes) -> bytes:
    with perf.phase("decompress"):
        data = gzip.decompress(gz)
    perf.count("log loads")
    perf.count("log bytes decompressed", len(data))
    return data


def prefix_digests(data: bytes, lengths: set[int]) -> dict[int, str]:
    """sha256 of data[:n] for each length n that data has, in one pass over data."""
    hasher, at, out, view = hashlib.sha256(), 0, {}, memoryview(data)
    for n in sorted(lengths):
        if n > len(data):
            break
        hasher.update(view[at:n])
        at = n
        out[n] = hasher.copy().hexdigest()
    return out


# A cold scan or redaction (after a rules edit, `stamp`, a new machine or a new session) is split
# across processes: lines are independent, so each worker builds the same rules from the same
# inputs and gives exactly what this process would. They are started for text of at least
# POOL_MIN_CHARS not yet scanned or redacted: below that, starting them costs more than they save,
# and a commit's new lines stay well below it. Once started, they also take text of POOL_MORE_CHARS
# or more, such as a snapshot scanned past the end of an earlier one. LLM_TRACES_PROCESSES=1 does
# everything in this process.
POOL_MIN_CHARS = 4_000_000
POOL_MORE_CHARS = 250_000


def pool_processes() -> int:
    """How many processes a cold scan or redaction uses: LLM_TRACES_PROCESSES, or the CPUs this
    process may run on."""
    try:
        n = int(os.environ.get("LLM_TRACES_PROCESSES") or 0)
    except ValueError:
        n = 0
    return n if n > 0 else len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1


def _chunks(lines: list[str], processes: int) -> list[list[str]]:
    """lines in order, in about four chunks per process of similar length, for balance."""
    size = max(sum(map(len, lines)) // (4 * processes), 1 << 18)
    chunks, chunk, n = [], [], 0
    for line in lines:
        chunk.append(line)
        n += len(line)
        if n >= size:
            chunks.append(chunk)
            chunk, n = [], 0
    return chunks + [chunk] if chunk else chunks


_worker: redaction_rules.Rules | None = None  # in a pool's worker: the rules it applies


def _worker_init(inputs: tuple, fingerprint: str, marking: tuple | None = None) -> None:
    """Build the rules the parent uses, unless they are not those: the rules or this file edited
    after the parent read them. Then every task fails, and the parent does the work itself."""
    global _worker
    _worker = redaction_rules.Rules(*inputs, marking) if Redactor(inputs, {}).fingerprint() == fingerprint else None


def _rules() -> redaction_rules.Rules:
    if _worker is None:
        raise RuntimeError("this worker read other rules than the parent process")
    return _worker


def _worker_scan(lines: list[str]) -> tuple[list, float]:
    """hits_of_line of each line, and the CPU time it took."""
    start, rules = time.process_time(), _rules()
    return [rules.hits_of_line(line) for line in lines], time.process_time() - start


def _worker_redact(lines: list[str]) -> tuple[tuple[bytes, dict, int], float]:
    """Rules.__call__ of the lines joined: line by line, each followed by a newline. A line without
    line breaks is redacted to one line; an empty one gives an empty line, which Rules.__call__
    of it alone would drop. With it, what the rules marked in these lines (Rules.marked, Rules.marks)."""
    start, rules = time.process_time(), _rules()
    rules.marked, rules.marks = {}, 0
    data = b"".join(rules(line) if line else b"\n" for line in lines)
    return (data, rules.marked, rules.marks), time.process_time() - start


def _line_key(line: str) -> bytes:
    """The key Rules.hits_of_text keeps a scanned line under in Rules._seen."""
    return hashlib.blake2b(line.encode(errors="replace"), digest_size=16).digest()


class Redactor(redaction_rules.Rules):
    """The rules with this machine's literals, less the false positives a person has reviewed."""

    def __init__(self, inputs: tuple, reviewed: dict[str, dict], marking: tuple | None = None) -> None:
        """inputs: Rules' arguments, this machine's literals and user name; reviewed: the ids of
        findings a person reviewed or allowed, left out of what is reported; marking: Rules' third
        argument (the key of the review kinds' ids, the approved values, the reviewed ids), with
        which a value of a review kind is marked where a log is made. The approved values are no
        part of the fingerprint: they decide what a log made from now on holds, never what scanning
        some bytes finds, and a log already made is kept as it was made (redacted_incrementally)."""
        self.inputs, self.marking = inputs, marking
        super().__init__(*self.inputs, marking)
        self.reviewed = reviewed
        self._approved_markers: frozenset | None = None
        self._approved_ids: frozenset | None = None
        self.skipped: Counter = Counter()  # kinds of finding left out because a person reviewed them
        self._latest: tuple[str, tuple] | None = None  # callers ask about one text twice
        self._pool: ProcessPoolExecutor | None = None  # started on the first cold text (POOL_MIN_CHARS)
        self._pool_usable, self._processes = True, 1
        self._loaded = self.fingerprint()  # of the rules as read when this was made: what a worker must apply
        self._pool_lock = threading.Lock()

    def _start_pool(self) -> ProcessPoolExecutor | None:
        with self._pool_lock:
            if not self._pool_usable:
                return None
            if self._pool is None:
                self._processes = processes = pool_processes()
                if processes < 2:
                    self._pool_usable = False
                    return None
                # spawn, not fork: push scans from threads, and a forked child can inherit a lock
                # another thread held. Shut down when this redactor goes, or at exit.
                self._pool = ProcessPoolExecutor(processes, mp_context=multiprocessing.get_context("spawn"),
                                                 initializer=_worker_init, initargs=(self.inputs, self._loaded, self.marking))
                weakref.finalize(self, self._pool.shutdown, cancel_futures=True)
                perf.count("pool processes started", processes)
            return self._pool

    def _pooled(self, chars: int) -> bool:
        """Whether this much text not yet done goes to the pool."""
        return chars >= (POOL_MORE_CHARS if self._pool is not None and self._pool_usable else POOL_MIN_CHARS)

    def _in_pool(self, work, lines: list[str]) -> list | None:
        """work over chunks of lines in the pool, results in order; None when the pool cannot
        (no second CPU, a worker gone or refusing): the caller then does the work itself, with
        the same result."""
        pool = self._start_pool()
        if pool is None:
            return None
        try:
            with perf.phase("pool"):
                done = list(pool.map(work, _chunks(lines, self._processes)))
        except Exception:  # BrokenProcessPool, a worker's error: nothing is taken from it
            perf.count("pool failures")
            with self._pool_lock:
                self._pool_usable = False
                pool.shutdown(wait=False, cancel_futures=True)
            return None
        perf.count("pool chunks", len(done))
        perf.count("pool worker cpu seconds", round(sum(cpu for _, cpu in done), 3))
        return [result for result, _ in done]

    def _prescan(self, text: str) -> None:
        """Scan in the pool the lines of text not scanned before, when there are enough of them,
        into _seen, where hits_of_text then finds them: as if it had scanned them itself, the
        first line under each key standing for the others, as there."""
        if not self._pooled(len(text)):
            return
        todo: dict[bytes, str] = {}
        for line in text.splitlines():
            if (key := _line_key(line)) not in self._seen and key not in todo:
                todo[key] = line
        if not self._pooled(sum(map(len, todo.values()))):
            return
        done = self._in_pool(_worker_scan, list(todo.values()))
        if done is not None:
            self._seen.update(zip(todo, (hits for chunk in done for hits in chunk)))

    def id_of(self, kind: str, value: str) -> str:
        """The finding's id as these rules give it: keyed for a review kind (redaction_rules.finding_id)."""
        return finding_id(kind, value, self.key)

    def _unreviewed(self, kind: str, value: str) -> bool:
        if kind in NEVER_REVIEWED:
            return True
        if kind in REVIEW_KINDS and value in self.approved_values:
            return False  # an approval is of the value, whichever rule finds it (Rules._approved)
        # A reviewed finding of a review kind is named as it was when a person accepted it: by the plain hash.
        return self.id_of(kind, value) not in self.reviewed and (self.key is None or unkeyed_id(kind, value) not in self.reviewed)

    def _without_reviewed(self, hits: dict[str, Counter]) -> dict[str, Counter]:
        kept: dict[str, Counter] = {}
        for kind, values in hits.items():
            for value, n in values.items():
                if self._unreviewed(kind, value):
                    kept.setdefault(kind, Counter())[value] = n
                else:
                    self.skipped[kind] += n
        return kept

    def fingerprint(self) -> str:
        """Everything besides the content that decides what redacting or scanning gives: the
        rules, this module, the Python version and this machine's literals. Holds no literal."""
        h = hashlib.sha256(f"{CACHE_VERSION}\0{sys.version}\0".encode())
        for source in FINGERPRINTED:
            h.update(source.read_bytes() + b"\0")
        h.update(json.dumps(self.inputs, ensure_ascii=False).encode())
        return h.hexdigest()

    def raw_hits(self, text: str) -> tuple:
        """hits_of_text, measured; no judgement applied."""
        before = len(self._seen)
        with perf.phase("scan"):
            self._prescan(text)
            hits = self.hits_of_text(text)
        perf.count("scan texts")
        perf.count("scan chars", len(text))
        perf.count("scan lines scanned (not cached)", len(self._seen) - before)
        return hits

    def _hits(self, text: str) -> tuple:
        if self._latest is None or self._latest[0] is not text:
            self._latest = (text, self.raw_hits(text))
        return self._latest[1]

    def decided(self, kind: str, fid: str, plain: dict | None = None) -> bool:
        """Whether a decision covers a finding that a scan kept by its id (ScanCache), as _unreviewed says it of a
        value: the id is among the reviewed and approved ones, or, for a review kind, the plain hash the same value
        had before policy 10 is (`plain`, which the scan kept beside the keyed id: a finding a person accepted then
        is named by it). Sealing decides by the value itself (Rules._approved); this is the same answer for a
        reader that has only ids, so that a log is not sealed again, or said to hold an open value, for a value
        sealing leaves as it is."""
        if kind in NEVER_REVIEWED:
            return False
        return fid in self.reviewed or fid in self.approved_ids() or bool(plain) and plain.get(fid) in self.reviewed

    def _counted_without_reviewed(self, found: dict[str, dict[str, list]], plain: dict | None = None) -> dict[str, list]:
        """_without_reviewed for findings kept by finding id (ScanCache): kind -> [[masked, count]]."""
        kept: dict[str, list] = {}
        for kind, rows in found.items():
            for fid, (masked, n) in rows.items():
                if not self.decided(kind, fid, plain):
                    kept.setdefault(kind, []).append([masked, n])
                else:
                    self.skipped[kind] += n
        return kept

    def cached_leaks(self, entry: dict) -> list[str]:
        """leaks() of the text a ScanCache entry was made from."""
        return sorted(self._counted_without_reviewed(entry["leaks"]))

    def cached_review(self, entry: dict) -> list[str]:
        """review() of the text a ScanCache entry was made from."""
        return [_review_line(kind, rows) for kind, rows in sorted(self._counted_without_reviewed(entry["review"], entry.get("plain")).items())]

    def __call__(self, jsonl: str) -> bytes:
        with perf.phase("redact"):
            perf.count("redact chars", len(jsonl))
            if self._pooled(len(jsonl)) and (done := self._in_pool(_worker_redact, jsonl.splitlines())) is not None:
                for _data, marked, marks in done:  # what the workers marked is this redactor's to remember
                    self.marked.update(marked)
                    self.marks += marks
                return b"".join(data for data, _marked, _marks in done)
            return super().__call__(jsonl)

    def approved_ids(self) -> frozenset:
        """The id of every approved value under every review kind: an approval is of the value, and the rule that
        finds it in a text may be another than the one its entry names (a MAC address is found as `ipv6` too)."""
        if self._approved_ids is None:
            self._approved_ids = frozenset(self.id_of(kind, value) for _kind, value in self.approved for kind in REVIEW_KINDS) if self.key else frozenset()
        return self._approved_ids

    def approved_markers(self) -> frozenset:
        """(kind, marker id) of every approved value, as these rules would have marked it."""
        if self._approved_markers is None:
            # Under every review kind, as Rules.markers_of_approved: an approval is of the value, whichever rule finds it.
            self._approved_markers = frozenset((kind, self.id_of(kind, value)[:MARKER_ID])
                                               for _kind, value in self.approved for kind in REVIEW_KINDS) if self.key else frozenset()
        return self._approved_markers

    def marked_ids(self, entry: dict) -> tuple[set, set]:
        """The markers a ScanCache entry counts, as (kind, marker id): (those of a value nobody approved, those of a
        value a person has approved since the log was made, which sealing the log again puts back)."""
        approved = self.approved_markers()
        found = {(kind, mid) for kind, rows in (entry.get("marked") or {}).items() for mid in rows}
        return found - approved, found & approved

    def open_review_ids(self, entry: dict) -> set:
        """The values of review kinds a ScanCache entry found standing in the text as they were, that no decision
        covers, as (kind, finding id): a log made before policy 10 holds them, and sealing it again marks them.
        Nothing is counted as left out: cached_review does that, for whoever reports the findings."""
        plain = entry.get("plain")
        return {(kind, fid) for kind, rows in (entry.get("review") or {}).items() for fid in rows if not self.decided(kind, fid, plain)}

    def reseals(self, entry: dict) -> bool:
        """Whether sealing the log of a ScanCache entry again would change it: it holds a marker of a value approved
        since, or a value of a review kind that nobody approved."""
        return bool(entry.get("queryHashes") or self.key and (self.marked_ids(entry)[1] or self.open_review_ids(entry)))

    def leak_hits(self, text: str) -> dict[str, Counter]:
        """What the redactor would still change in this text, by kind, without reviewed false
        positives. Empty for its own output."""
        return self._without_reviewed(self._hits(text)[0])

    def leaks(self, text: str) -> list[str]:
        """Kinds of thing the redactor would still change in this text."""
        return sorted(self.leak_hits(text))

    def review_hits(self, text: str) -> dict[str, Counter]:
        """Things that may identify someone or something and that no rule removes, by kind, without
        reviewed false positives. Public IPs, foreign home directories, unknown token formats."""
        return self._without_reviewed(self._hits(text)[1])

    def review(self, text: str) -> list[str]:
        """The same, as masked warning lines with counts."""
        return [_review_line(kind, [[_mask(v), n] for v, n in c.items()]) for kind, c in sorted(self.review_hits(text).items())]


def _review_line(kind: str, rows: list[list]) -> str:
    """One kind of finding as a warning: [masked value, count] rows in the order they were found,
    the three most frequent shown (Counter.most_common: by count, ties in that order)."""
    top = sorted(rows, key=lambda r: r[1], reverse=True)[:3]
    return (f"{kind} ×{sum(n for _, n in rows)}: " + ", ".join(masked for masked, _ in top)
            + (f", +{len(rows) - 3} more" if len(rows) > 3 else ""))


class LocalCache:
    """A JSON object of entries under a fingerprint of their inputs; one with another fingerprint
    is empty. Saved whole and atomically; when two commands save at once, the later one wins,
    and what the other found is worked out again next time."""

    @staticmethod
    def read(path: Path | None) -> tuple[str | None, dict]:
        if path:
            try:
                stored = json.loads(path.read_text())
                if isinstance(stored["fingerprint"], str) and isinstance(stored["entries"], dict):
                    return stored["fingerprint"], stored["entries"]
            except (OSError, ValueError, KeyError, TypeError):
                pass
        return None, {}

    def __init__(self, path: Path | None, fingerprint: str, trusted: bool = True) -> None:
        self.path, self.fingerprint = path, fingerprint
        version, entries = self.read(path if trusted else None)
        self.entries = entries if version == fingerprint else {}

    def save(self, keep: set[str] | None = None) -> None:
        if self.path is None:
            return
        entries = self.entries if keep is None else {k: v for k, v in self.entries.items() if k in keep}
        text = json.dumps({"fingerprint": self.fingerprint, "entries": entries})
        try:
            atomic_write(self.path, text, private=True)
        except OSError:
            pass  # a cache: the work is done again next time

    def save_merged(self, merge: Callable[[dict], dict]) -> dict:
        """Read the last writer's replacement under the lock, then publish the merged entries."""
        if self.path:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.with_name(self.path.name + ".lock").open("a") as lock:
                    fcntl.flock(lock, fcntl.LOCK_EX)
                    version, entries = self.read(self.path)
                    saved = merge(entries if version == self.fingerprint else {})
                    atomic_write(self.path, json.dumps({"fingerprint": self.fingerprint, "entries": saved}), private=True)
                    return saved
            except OSError:
                pass
        return {}


def redacted_incrementally(raw: bytes, key: str, redact: Redactor, cache: LocalCache | None,
                           load: Callable[[str], bytes | None]) -> bytes:
    """redact(decoded(raw)), reusing the log of an earlier, shorter version of the same transcript.
    The redactor works line by line, and a cut right after a newline byte splits the decoded text,
    its lines and so the log at the same place: the log of raw is the log of its first n bytes
    followed by the log of the rest. Reused only when those n bytes have the recorded SHA-256 and
    the stored log the cache names holds the content of its name. An unfinished last line is
    redacted on its own, so that the recorded cut always follows a newline. load(sha) gives the
    stored log named sha, or None; what it gives is used only when it holds that content."""
    start, head = 0, b""
    entry = cache.entries.get(key) if cache else None
    if entry and len(raw) >= entry["source_bytes"]:
        n = entry["source_bytes"]
        with perf.phase("verify cached"):
            same = sha256(memoryview(raw)[:n]) == entry["source_sha256"]
            log = load(entry["log_sha256"]) if same else None
            same = log is not None and len(log) >= entry["log_bytes"] and sha256(log) == entry["log_sha256"]
        if same:
            start, head = n, log[:entry["log_bytes"]]
            perf.count("transcript bytes not redacted again (cached)", n)
        del log
    end = max(start, raw.rfind(b"\n") + 1)
    body = redact(decoded(raw[start:end]))
    data = head + body + redact(decoded(raw[end:]))
    if cache is not None:
        cache.entries[key] = {"source_bytes": end, "source_sha256": sha256(memoryview(raw)[:end]),
                              "log_sha256": sha256(data), "log_bytes": len(head) + len(body)}
    return data


def _counted(hits: dict[str, Counter], key: bytes | None = None) -> dict[str, dict[str, list]]:
    """Findings without their values: kind -> finding id -> [masked value, count], in the order
    they were first found. key: of the redactor that scanned, for the ids of the review kinds."""
    return {kind: {finding_id(kind, value, key): [_mask(value), n] for value, n in values.items()}
            for kind, values in hits.items()}


def _add_counted(into: dict, more: dict) -> None:
    for kind, found in more.items():
        rows = into.setdefault(kind, {})
        for fid, (masked, n) in found.items():
            rows.setdefault(fid, [masked, 0])[1] += n


def _plain_ids(hits: dict[str, Counter], key: bytes | None) -> dict[str, str]:
    """keyed finding id -> the plain hash of the same kind and value, for what a scan found of the review kinds: a
    finding a person accepted before policy 10 is named by the plain hash, and a reader of a ScanCache entry has no
    value to compute it from (Redactor.decided). It stays on this machine, as the masked values do."""
    if not key:
        return {}
    return {finding_id(kind, value, key): unkeyed_id(kind, value) for kind, values in hits.items() if kind in REVIEW_KINDS for value in values}


def _add_marked(into: dict, more: dict) -> None:
    for kind, found in more.items():
        rows = into.setdefault(kind, {})
        for fid, n in found.items():
            rows[fid] = rows.get(fid, 0) + n


class ScanCache(LocalCache):
    """What scanning a stored log found, by the log's SHA-256: Redactor.hits_of_text, without the
    values. A log not scanned before is scanned from where the longest log scanned before ends,
    when that log is a prefix of it (same SHA-256 over its length, ending in a newline): logs are
    append-only, and the scan is line by line, so the findings of the whole are those of the
    prefix plus those of the rest."""

    def __init__(self, redact: Redactor, path: Path | None, trusted: bool = True) -> None:
        super().__init__(path, redact.fingerprint(), trusted)
        self.redact, self.used = redact, set()
        self.values: dict[str, tuple[str, str]] = {}  # finding id -> (kind, value), of what this run scanned

    def hits(self, sid: str | None, sha: str, data, size: int | None = None) -> dict:
        """{"leaks": ..., "review": ...} for data, whose SHA-256 the caller has computed as sha.
        data may be a function giving the bytes, called only when they are scanned; size is then
        their length. sid None: not a log, so not scanned from the end of an earlier one."""
        self.used.add(sha)
        size = len(data) if size is None else size
        if (entry := self.entries.get(sha)) and entry["bytes"] == size:
            perf.count("scan cache hits")
            return entry
        if callable(data):
            data = data()
        earlier = {e["bytes"]: s for s, e in self.entries.items()
                   if sid is not None and e.get("session") == sid and 0 < e["bytes"] < len(data)}
        with perf.phase("prefixes"):
            digests = prefix_digests(data, set(earlier))
        start = max((n for n, s in earlier.items() if digests.get(n) == s and data[n - 1] == 10), default=0)
        entry = {"session": sid, "bytes": len(data), "leaks": {}, "review": {}, "marked": {}, "plain": {}}
        if start:
            self.used.add(earlier[start])
            for part in ("leaks", "review"):
                _add_counted(entry[part], self.entries[earlier[start]][part])
            _add_marked(entry["marked"], self.entries[earlier[start]].get("marked") or {})
            entry["plain"].update(self.entries[earlier[start]].get("plain") or {})
            perf.count("scan bytes not scanned again (cached prefix)", start)
        key = getattr(self.redact, "key", None)
        tail = data[start:]
        prefix_has_hashes = start and self.entries[earlier[start]].get("queryHashes")
        entry["queryHashes"] = bool(prefix_has_hashes or redaction_rules.query_hashes_in_log(tail))
        leaks, review = self.redact.raw_hits(tail.decode(errors="replace"))
        for hits in (leaks, review):  # in memory only; remember_findings keeps them, never this cache
            self.values |= {finding_id(kind, value, key): (kind, value) for kind, values in hits.items() for value in values}
        _add_counted(entry["leaks"], _counted(leaks, key))
        _add_counted(entry["review"], _counted(review, key))
        entry["plain"].update(_plain_ids(review, key))
        _add_marked(entry["marked"], markers_in(data[start:]))  # the markers of review kinds: kind -> marker id -> count
        self.entries[sha] = entry
        return entry

    def save(self, keep: set[str] | None = None) -> None:
        super().save(self.used if keep is None else keep)


class SnapshotBytes(LocalCache):
    """File identity -> compressed SHA-256 -> verified uncompressed SHA-256 and length."""

    NAME = "snapshot-bytes.json"

    def __init__(self, path: Path | None, trusted: bool) -> None:
        super().__init__(path, BYTE_FORMAT, trusted)
        self.verified: dict = {}  # only facts established by this invocation are merged back
        self.used: set[str] = set()

    @staticmethod
    def valid_record(stored: str, row) -> bool:
        return (SHA256_HEX.fullmatch(stored) is not None and isinstance(row, dict) and row.keys() == {"sha256", "bytes"}
                and isinstance(row.get("sha256"), str) and SHA256_HEX.fullmatch(row["sha256"]) is not None
                and type(row.get("bytes")) is int and row["bytes"] >= 0)

    def import_legacy(self, entries: dict) -> None:
        # Old stat keys lack the device. Only an independently hashed encoding can use an old row.
        for key, row in entries.items():
            if key.startswith("gz:") and self.valid_record(key[3:], row):
                self.entries.setdefault(key, {"sha256": row["sha256"], "bytes": row["bytes"]})

    def content(self, stored: str) -> dict | None:
        key = "gz:" + stored
        row = self.entries.get(key)
        if self.valid_record(stored, row):
            self.used.add(key)
            return row
        return None

    def by_identity(self, mark: str) -> tuple[str, dict] | None:
        stored = self.entries.get(mark)
        if isinstance(stored, str) and (row := self.content(stored)) is not None:
            self.used.add(mark)
            return stored, row
        return None

    def remember(self, mark: str, stored: str, actual: str, size: int) -> None:
        fresh = {mark: stored, "gz:" + stored: {"sha256": actual, "bytes": size}}
        self.entries.update(fresh)
        self.verified.update(fresh)
        self.used.update(fresh)

    @staticmethod
    def live(mark: str) -> bool:
        path, *fields = mark[len("stat:"):].rsplit(":", 5)
        if len(fields) != 5 or not path:
            return False
        try:
            file = Path(path)
            return stat_key(file, file.stat()) == mark
        except (FileNotFoundError, NotADirectoryError, ValueError):
            return False
        except OSError:
            return True  # an unavailable mount does not establish that a file disappeared

    def save_verified(self, *, replace: bool = False) -> set[str]:
        """Merge stable observations, keeping the byte and prefix dependencies of every live file."""
        def merge(disk):
            entries = self.verified if replace else disk | self.verified
            saved = {}
            for mark, stored in entries.items():
                if not mark.startswith("stat:") or not isinstance(stored, str):
                    continue
                key = "gz:" + stored
                row = entries.get(key)
                if self.valid_record(stored, row) and self.live(mark):
                    saved[mark], saved[key] = stored, row
            perf.count("check cache entries kept from other runs", len(saved.keys() - self.used))
            perf.count("check cache entries pruned at save", len(disk.keys() | entries.keys()) - len(saved))
            return saved

        saved = self.save_merged(merge)
        return {row["sha256"] for key, row in saved.items() if key.startswith("gz:")}


class CheckCache(LocalCache):
    """Verified gzip bytes have a separate store. Prefixes and metrics keep their policy fingerprint."""

    def __init__(self, redact: Redactor, path: Path | None, trusted: bool = True) -> None:
        self.path, self.fingerprint, self.trusted = path, redact.fingerprint(), trusted
        self.byte_cache = SnapshotBytes(path.with_name(SnapshotBytes.NAME) if path else None, trusted)
        policy, entries = self.read(path if trusted else None)
        if BYTE_FORMAT == LEGACY_GZ_FORMAT and policy and SHA256_HEX.fullmatch(policy):
            self.byte_cache.import_legacy(entries)
        self.entries = {}
        if policy == self.fingerprint:
            self.entries = {k: v for k, v in entries.items() if k.startswith(("prefixes:", "metrics:"))}
        self.used: set[str] = set()

    def get(self, key: str):
        self.used.add(key)
        return self.entries.get(key)

    def put(self, key: str, value) -> None:
        self.used.add(key)
        self.entries[key] = value

    @staticmethod
    def _check_read(path: Path, stream: BinaryIO, mark: str) -> None:
        if stat_key(path, os.fstat(stream.fileno())) != mark or stat_key(path, path.stat()) != mark:
            raise OSError(f"log {path.name} changed during byte verification")

    def snapshot(self, path: Path, by_stat: bool = True) -> tuple[str, int, bytes | None, bytes] | None:
        """Digest, length, optional inflated content and the exact gzip read. An upload always hashes that gzip."""
        try:
            with path.open("rb") as stream:
                mark = stat_key(path, os.fstat(stream.fileno()))
                gz = stream.read()
                self._check_read(path, stream, mark)
        except FileNotFoundError:
            return None
        if by_stat and (known := self.byte_cache.by_identity(mark)):
            perf.count("snapshots found by stat, not hashed")
            row = known[1]
            return row["sha256"], row["bytes"], None, gz
        perf.count(WORKSPACE_VERIFICATIONS)
        with perf.phase("hash gz"):
            stored = sha256(gz)
        data = None
        if (row := self.byte_cache.content(stored)) is not None:
            perf.count("snapshot cache hits")
            actual, size = row["sha256"], row["bytes"]
        else:
            data = decompress(gz)
            size = len(data)
            perf.count(WORKSPACE_INFLATED, size)
            with perf.phase("hash"):
                actual = sha256(data)
        self.byte_cache.remember(mark, stored, actual, size)
        return actual, size, data, gz

    def digest(self, path: Path, *, by_stat: bool = True) -> tuple[str, int] | None:
        """Identify a gzip without loading it whole. Both passes read the same open descriptor."""
        try:
            if by_stat and (known := self.byte_cache.by_identity(stat_key(path, path.stat()))):
                perf.count("snapshots found by stat, not hashed")
                row = known[1]
                return row["sha256"], row["bytes"]
            with path.open("rb") as stream:
                mark = stat_key(path, os.fstat(stream.fileno()))
                with perf.phase("hash gz"):
                    stored = hashlib.file_digest(stream, "sha256").hexdigest()
                if (row := self.byte_cache.content(stored)) is not None:
                    perf.count(WORKSPACE_VERIFICATIONS)
                    actual, size = row["sha256"], row["bytes"]
                else:
                    stream.seek(0)
                    actual, size = gz_digest(stream)
                self._check_read(path, stream, mark)
        except FileNotFoundError:
            return None
        self.byte_cache.remember(mark, stored, actual, size)
        return actual, size

    def prefix_digests(self, sha: str, content, lengths: set[int]) -> dict[int, str]:
        """prefix_digests(content(), lengths) for the log whose content has SHA-256 sha."""
        key = "prefixes:" + sha
        known = {int(n): d for n, d in (self.get(key) or {}).items()}
        if not lengths <= known.keys():
            with perf.phase("prefixes"):
                known |= prefix_digests(content(), lengths)
            self.put(key, {str(n): d for n, d in sorted(known.items())})
        else:
            perf.count("prefix cache hits")
        return {n: known[n] for n in lengths if n in known}

    def save(self, keep: set[str] | None = None) -> None:
        live = self.byte_cache.save_verified(replace=not self.trusted and keep is None)
        selected = self.used if keep is None else keep

        def merge(disk):
            retain = selected | {"prefixes:" + sha for sha in live}
            saved = {}
            if self.trusted or keep is not None:
                saved = {k: v for k, v in disk.items() if k in retain and k.startswith(("prefixes:", "metrics:"))}
            for key in selected & self.entries.keys():
                if not key.startswith(("prefixes:", "metrics:")) or (key in saved and key not in self.used):
                    continue
                value = self.entries[key]
                if self.trusted and key.startswith("prefixes:") and isinstance(saved.get(key), dict):
                    value = saved[key] | value  # racing checks can learn different lengths for one log
                saved[key] = value
            perf.count("check cache entries kept from other runs", len(saved.keys() - self.used))
            perf.count("check cache entries pruned at save", len(disk.keys() - saved.keys()))
            return saved

        self.save_merged(merge)
