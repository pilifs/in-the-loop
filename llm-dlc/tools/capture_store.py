"""Durable redacted segments and immutable SHA-256 cuts in the host's local archive."""

from __future__ import annotations

import contextlib
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time

import agy_transcript
import artifacts
import codex_rollout
from commit_writer import LINE, WriterError, key
from capture_index import CaptureIndex
import trace_cut
import cache_files
from writer_ledger import encoded

FORMAT = "itl-redacted-cut/v1"
WORKER_LOG_LIMIT = 512 * 1024
NORMALIZER = key(
    [
        sys.version,
        *(
            hashlib.sha256(cache_files.loaded_code(f.__code__)).hexdigest()
            for f in (trace_cut.normalize, trace_cut.visible, codex_rollout.claude_view, agy_transcript.claude_view)
        ),
        *(
            hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest()
            for m in (trace_cut, codex_rollout, agy_transcript)
        ),
    ]
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load(path, default=None):
    try:
        return json.loads(path.read_bytes())
    except FileNotFoundError:
        return default


def save(path, doc, *, replace=True):
    artifacts.write_durably(path, (encoded(doc) + "\n").encode(), replace=replace)


class CaptureStore:
    def __init__(self, directory=None, *, legacy=False, progress=False):
        self.legacy = legacy
        self.progress = progress
        self.root = Path(directory) if directory is not None else artifacts.home() / "trace-cuts"

    @classmethod
    def producer(cls, authority):
        # The change introducing packed storage must itself be admissible by the
        # version currently reading the line. Keep v1 objects until that reader lands.
        tools = LINE + ":llm-dlc/tools/"
        legacy = (authority.command("cat-file", "-e", tools + "capture_index.py").returncode != 0
                  and authority.command("cat-file", "-e", tools + "capture_store.py").returncode == 0)
        return cls(legacy=legacy, progress=True)

    def object(self, sha):
        if not isinstance(sha, str) or len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
            raise WriterError("invalid capture object digest")
        return self.root / "segments" / sha[:2] / sha

    def read_object(self, sha, index):
        data = index.read(sha)
        if data is not None:
            return data
        data = self.object(sha).read_bytes()
        if digest(data) != sha:
            raise WriterError("altered segment " + sha)
        return data

    def stream(self, stream):
        return self.root / "streams" / key(stream)

    @contextlib.contextmanager
    def boundary(self, *, exclusive=False):
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (self.root / "capture-boundary.lock").open("ab") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
            yield

    def capture(self, source, session, stream, redact, *, full=False, return_plain=True):
        if artifacts.off():
            raise WriterError("required local capture storage is disabled")
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        directory = self.stream(stream)
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self.boundary(), (directory / "capture.lock").open("ab") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with contextlib.closing(CaptureIndex(directory)) as index:
                return self._capture(
                    Path(source), session, stream, directory, redact, full, index, return_plain=return_plain
                )

    def save_cut(self, directory, cut):
        identity = key(cut)
        stored = cut.copy()
        if not self.legacy:
            stored["segmentCount"] = len(stored.pop("segments"))
        save(directory / "cuts" / identity, stored, replace=False)
        return identity

    def _capture(self, source, session, stream, directory, redact, full, store, *, return_plain=True):
        started = time.monotonic()
        report_at = started + 5
        with source.open("rb") as f:
            st = os.fstat(f.fileno())
            raw = f.read(st.st_size)
            after = os.fstat(f.fileno())
        if len(raw) != st.st_size or (st.st_size == after.st_size and st.st_mtime_ns != after.st_mtime_ns):
            raise WriterError("capture source changed while it was frozen")
        old = load(directory / "state.json", {})
        prior_end = old.get("sourceBytes", 0)
        same_source = bool(
            old
            and old["sourceIdentity"] == [st.st_dev, st.st_ino]
            and len(raw) >= prior_end
            and digest(memoryview(raw)[:prior_end]) == old["sourceSha256"]
        )
        safe_at = time.time()
        scanner = redact.fingerprint()
        decisions = sorted(set(redact.approved_ids()) | set(redact.reviewed))
        allowed = set(decisions)
        policy_selection = key(decisions)
        prior = load(directory / "cuts" / old["cutId"]) if same_source and old.get("cutId") else None
        if (
            same_source
            and len(raw) == prior_end
            and not full
            and prior
            and not old.get("unknownRecordTypes")
            and (
                prior.get("session"),
                prior.get("stream"),
                prior.get("normalizer"),
                prior.get("scanner"),
                prior.get("policySelection"),
            )
            == (session, stream, NORMALIZER, scanner, policy_selection)
            and (not self.legacy or "segments" in prior)
            and (self.root / "bindings" / key([session, prior["sha256"]]) / old["cutId"]).is_file()
        ):
            cut = store.expand(prior)
            if return_plain:
                cut, plain = self.verify(cut, old["cutId"], session, cut["sha256"], store)
            else:
                if key(cut) != old["cutId"] or (cut["session"], cut["sha256"]) != (session, old.get("sha256")):
                    raise WriterError("immutable cut descriptor failed verification")
                plain = b""
            if not self.legacy or all(self.object(p["sha256"]).exists() for p in cut["segments"]):
                state = {
                    **old,
                    "safeAt": safe_at,
                    "sealedAt": time.time(),
                    "recordsRedacted": 0,
                    "batches": 0,
                    "bytesHashed": cut["bytes"],
                    "pendingSourceBytes": len(raw) - cut["sourceEnd"],
                }
                return cut, state, plain
        generation = old.get("generation", 0) + (0 if same_source else 1)
        rows, offsets = trace_cut.complete(raw)
        unknown: dict[str, set[str]] = {}
        normalized, safe = trace_cut.normalize(rows, unknown=unknown)
        for warning in trace_cut.format_unknown_warnings(unknown):
            print(warning, file=sys.stderr)
        need_renditions = bool(prior and (prior["policySelection"], prior["scanner"]) != (policy_selection, scanner))
        keep_chunks = return_plain or need_renditions
        chunks, parts, chain, hashed, line_count, rescanned, previous_end = [], [], None, 0, 0, 0, 0
        running = hashlib.sha256()
        # The source is private and provider-dependent. Replay the verified prefix to restore provider state.
        # Cached normalized records avoid re-redacting it and the concatenated digest is rebuilt outside admission.
        loose_cache = (directory / "records").is_dir()
        records_cache = store.all_records() if normalized else {}
        observed_heads = store.all_observation_heads() if normalized else set()
        for index, row in enumerate(normalized):
            if self.progress and time.monotonic() >= report_at:
                print(f"capture {stream}: {index}/{len(normalized)} records, {rescanned} redacted, "
                      f"{time.monotonic() - started:.1f}s elapsed", file=sys.stderr, flush=True)
                report_at = time.monotonic() + 5
            end = offsets[index]
            if row is None:
                previous_end = end
                continue
            text = trace_cut.serialize(row)
            normalized_sha = digest(text.encode())
            identity = key([NORMALIZER, scanner, normalized_sha])
            cached = records_cache.get(identity)
            if cached is None:
                cached = load(directory / "records" / identity, {}) if loose_cache else {}
            affected = sorted(set(cached.get("findings", ())) & allowed)
            variant = key(affected)
            segment = (cached.get("variants") or {}).get(variant)
            if full or not segment:
                data = redact(text)
                segment = digest(data)
                hits = redact.raw_hits(text)
                findings = sorted(
                    {
                        redact.id_of(kind, value)
                        for groups in hits
                        for kind, values in groups.items()
                        for value in values
                    }
                )
                affected = sorted(set(findings) & allowed)
                variants = dict(cached.get("variants", {}))
                if variants.get(key(affected), segment) != segment:
                    raise WriterError("cached redaction disagrees with a fresh scan")
                variants[key(affected)] = segment
                meta = {"findings": findings, "variants": variants}
                store.remember(identity, meta, segment, data)
                records_cache[identity] = meta
                rescanned += 1
            else:
                data = self.read_object(segment, store)
            if self.legacy and not self.object(segment).exists():
                store.check_space(len(data))
                artifacts.write_durably(self.object(segment), data, replace=False)
            item = {
                "stream": stream,
                "generation": generation,
                "sequence": len(parts),
                "sourceStart": previous_end,
                "sourceEnd": end,
                "predecessor": chain,
                "sha256": segment,
                "bytes": len(data),
                "scanner": scanner,
                "normalizer": NORMALIZER,
            }
            chain = key(item)
            if chain not in observed_heads:
                store.observe(chain, item, safe_at, time.time())
                observed_heads.add(chain)
            store.flush()
            parts.append(item)
            running.update(data)
            hashed += len(data)
            line_count += data.count(b"\n")
            if keep_chunks:
                chunks.append(data)
            previous_end = end
        store.flush(final=True)
        sha = running.hexdigest()
        cut = {
            "schema": FORMAT,
            "session": session,
            "stream": stream,
            "generation": generation,
            "normalizer": NORMALIZER,
            "scanner": scanner,
            "policySelection": policy_selection,
            "sha256": sha,
            "bytes": hashed,
            "lines": line_count,
            "head": chain,
            "sourceEnd": offsets[safe - 1] if safe else 0,
            "segments": parts,
        }
        cut_id = self.save_cut(directory, cut)
        # One byte digest can have several qualified versions. A binding names the exact cutId it used.
        save(self.root / "bindings" / key([session, sha]) / cut_id, {"stream": stream, "cutId": cut_id}, replace=False)
        if need_renditions:
            self.record_renditions(directory, cut, chunks, store)
        state = {
            "sourceIdentity": [st.st_dev, st.st_ino],
            "sourceBytes": len(raw),
            "sourceSha256": digest(raw),
            "generation": generation,
            "cutId": cut_id,
            "sha256": sha,
            "safeAt": safe_at,
            "sealedAt": time.time(),
            "recordsRedacted": rescanned,
            "batches": store.batches,
            "bytesHashed": hashed,
            "pendingSourceBytes": len(raw) - cut["sourceEnd"],
            **(
                {"unknownRecordTypes": {provider: sorted(names) for provider, names in sorted(unknown.items())}}
                if unknown
                else {}
            ),
        }
        save(directory / "state.json", state)
        if self.progress and time.monotonic() - started >= 1:
            print(f"sealed {stream}: {len(parts)} records, {rescanned} redacted, {store.batches} batches, "
                  f"{time.monotonic() - started:.1f}s", file=sys.stderr, flush=True)
        return cut, state, b"".join(chunks) if return_plain else b""

    def record_renditions(self, directory, new, chunks, store):
        """Qualify earlier frozen prefixes of this same source generation under the newly selected policy."""
        policy = [new["scanner"], new["policySelection"]]
        for path in list((directory / "cuts").iterdir()):
            old = load(path)
            if (
                old["generation"] != new["generation"]
                or old["normalizer"] != new["normalizer"]
                or old["session"] != new["session"]
                or old["sourceEnd"] > new["sourceEnd"]
                or [old["scanner"], old["policySelection"]] == policy
            ):
                continue
            old = store.expand(old)
            count = len(old["segments"])
            parts = new["segments"][:count]
            if [(p["sourceStart"], p["sourceEnd"]) for p in parts] != [
                (p["sourceStart"], p["sourceEnd"]) for p in old["segments"]
            ]:
                continue
            plain = b"".join(chunks[:count])
            sha = digest(plain)
            if old["sha256"] == sha:
                continue
            corrected = {
                **new,
                "segments": parts,
                "sourceEnd": old["sourceEnd"],
                "sha256": sha,
                "head": key(parts[-1]) if parts else None,
                "bytes": len(plain),
                "lines": plain.count(b"\n"),
            }
            cut_id = self.save_cut(directory, corrected)
            ref = {"stream": new["stream"], "cutId": cut_id}
            save(self.root / "bindings" / key([new["session"], sha]) / cut_id, ref, replace=False)
            lookup = key([new["session"], old["sha256"], *policy])
            target = self.root / "renditions" / lookup
            if not target.exists():
                save(
                    target,
                    {
                        **ref,
                        "named": old["sha256"],
                        "sha256": sha,
                        "bytes": len(plain),
                        "namedCut": path.name,
                        "availableAt": time.time(),
                    },
                    replace=False,
                )

    def rendition(self, session, named, redact):
        policy = key(sorted(set(redact.approved_ids()) | set(redact.reviewed)))
        row = load(self.root / "renditions" / key([session, named, redact.fingerprint(), policy]))
        if row:
            held = self.restore(session, row["sha256"], row["cutId"])
            if not held:
                raise WriterError("the qualified successor cut needs restoration")
            cut, _ = held
            if (row["named"], cut["scanner"], cut["policySelection"]) != (named, redact.fingerprint(), policy):
                raise WriterError("successor cut differs from the frozen policy selection")
        return row

    @contextlib.contextmanager
    def _read_lock(self, directory):
        if not directory.is_dir():
            yield
            return
        try:
            lock = (directory / "capture.lock").open("ab")
        except PermissionError:
            yield
            return
        with lock:
            if (directory / "index.sqlite-journal").exists():
                fcntl.flock(lock, fcntl.LOCK_EX)
                try:
                    CaptureIndex.recover_journal(directory)
                except (OSError, sqlite3.Error):
                    pass
                fcntl.flock(lock, fcntl.LOCK_SH)
            else:
                fcntl.flock(lock, fcntl.LOCK_SH)
            yield

    def restore(self, session, sha, cut_id=None):
        where = self.root / "bindings" / key([session, sha])
        if cut_id is not None:
            self.object(cut_id)  # validate before using it as a filename
        names = [where / cut_id] if cut_id is not None else sorted(where.glob("*"))
        if not names or not names[0].is_file():
            return None
        ref = load(names[0])
        directory = self.stream(ref["stream"])
        try:
            with self._read_lock(directory), contextlib.closing(CaptureIndex(directory, readonly=True)) as index:
                raw_cut = load(directory / "cuts" / ref["cutId"])
                if raw_cut is None:
                    raise WriterError("missing capture cut descriptor " + ref["cutId"])
                cut = index.expand(raw_cut)
                return self.verify(cut, ref["cutId"], session, sha, index)
        except sqlite3.Error as exc:
            raise WriterError(f"capture index unavailable for {session} {sha}: {exc}") from exc

    def verify(self, cut, cut_id, session, sha, index):
        if key(cut) != cut_id or (cut["session"], cut["sha256"]) != (session, sha):
            raise WriterError("immutable cut descriptor failed verification")
        data, previous = bytearray(), None
        for seq, item in enumerate(cut["segments"]):
            if (item["sequence"], item["predecessor"], item["stream"], item["generation"]) != (
                seq,
                previous,
                cut["stream"],
                cut["generation"],
            ):
                raise WriterError("segment order or predecessor differs from the sealed cut")
            part = self.read_object(item["sha256"], index)
            if len(part) != item["bytes"]:
                raise WriterError("segment length differs from the sealed cut")
            data.extend(part)
            previous = key(item)
        if previous != cut["head"] or len(data) != cut["bytes"] or digest(data) != sha:
            raise WriterError("restored bytes differ from the sealed cut")
        return cut, bytes(data)

    def assemble(self, session, sha, cut_id, archive):
        restored = self.restore(session, sha, cut_id)
        if restored is None:
            raise WriterError("missing sealed cut " + sha)
        cut, plain = restored
        with tempfile.NamedTemporaryFile(dir=archive.tmp, suffix=".jsonl.gz") as f:
            with gzip.GzipFile(fileobj=f, mode="wb", mtime=0) as zipped:
                zipped.write(plain)
            f.flush()
            return archive.seal_log(
                Path(f.name),
                sha,
                f"traces/{session}/{sha}.jsonl",
                session=session,
                notes={"cutId": cut_id, "segments": len(cut["segments"])},
            )

    def snapshot(self, source, session, stream, redact):
        cut, state, plain = self.capture(source, session, stream, redact, full=bool(os.environ.get("LLM_TRACES_FULL")))
        if not cut["segments"]:
            raise WriterError("the stream has no complete public record to bind")
        return plain, {
            "sha256": cut["sha256"],
            "bytes": cut["bytes"],
            "lines": cut["lines"],
            "gzip_bytes": None,
            "cutId": state["cutId"],
            "generation": cut["generation"],
            "stream": stream,
        }


def request_capture(authority, sid, source):
    """The hook returns after recording intent. One active worker drains all coalesced requests."""
    from commit_writer import identifier
    import run_common

    identifier(sid)
    register_activity(authority, sid, source)
    requests = authority.directory / "capture-requests"
    requests.mkdir(mode=0o700, exist_ok=True)
    pending = requests / key(sid)
    save(pending, {"session": sid, "requested": time.time_ns()})
    # Skip spawning a redundant waiting child if a worker is already holding this session's lock;
    # capture_pending rechecks pending after releasing the lock so no request is stranded.
    with pending.with_suffix(".lock").open("ab") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return None
    worker_log = requests / "worker.log"
    try:
        if worker_log.is_file() and worker_log.stat().st_size > WORKER_LOG_LIMIT:
            worker_log.replace(worker_log.with_suffix(".log.1"))
    except OSError:
        pass
    command = [sys.executable, str(authority.root / "llm-dlc/tools/sync.py"), "writer", "capture", sid, "--pending"]
    return run_common.detached(command, authority.root, worker_log)


def capture_pending(services, authority, sid):
    """Take a request atomically. A crash leaves the claimed marker for the next worker."""
    folder = authority.directory / "capture-requests"
    folder.mkdir(mode=0o700, exist_ok=True)
    pending = folder / key(sid)
    claimed = pending.with_suffix(".claimed")
    result = None
    with pending.with_suffix(".lock").open("ab") as lock:
        while True:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                while pending.exists() or claimed.exists():
                    if pending.exists():
                        pending.replace(claimed)
                    try:
                        result = capture_session(services, authority, sid, register=False)
                    except WriterError as exc:
                        if "capture source is unavailable" in str(exc):
                            claimed.unlink(missing_ok=True)
                            return {"session": sid, "state": "unavailable", "reason": str(exc)}
                        raise
                    claimed.unlink(missing_ok=True)
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)
            if not pending.exists() and not claimed.exists():
                break
    return result if result is not None else {"session": sid, "state": "covered"}


def capture_session(services, authority, sid, *, register=True):
    from commit_writer import identifier
    import re

    if not re.fullmatch(r"[A-Za-z0-9_-]+", identifier(sid)):
        raise WriterError("invalid capture session")
    source = services.traces.transcript_of(sid)
    if not source.is_file() or services.traces.sid_of(source) != sid:
        raise WriterError("capture source is unavailable for " + sid)
    if register:
        register_activity(authority, sid, source)
    redact = services.state.Redactor(at=authority.ref("refs/itl/writer/v1/line"))
    services.traces.seal_transcripts([source])
    outputs = []
    store = CaptureStore.producer(authority)
    for stream, path in services.traces.transcripts_of(source):
        cut, state, _ = store.capture(path, sid, stream, redact, full=services.state.full_audit([]), return_plain=False)
        outputs.append(
            {
                k: state[k]
                for k in (
                    "cutId",
                    "sha256",
                    "safeAt",
                    "sealedAt",
                    "recordsRedacted",
                    "bytesHashed",
                    "pendingSourceBytes",
                )
            }
            | {"stream": stream, "bytes": cut["bytes"]}
            | ({"unknownRecordTypes": state["unknownRecordTypes"]} if state.get("unknownRecordTypes") else {})
        )
    return {"session": sid, "cuts": outputs}


def register_activity(authority, sid, source):
    folder = authority.directory / "activity" / key(str(authority.root.resolve()))
    save(folder / key(sid), {"session": sid, "mtime": source.stat().st_mtime})


def active_sources(services, authority, producer):
    folder = authority.directory / "activity" / key(str(authority.root.resolve()))
    cutoff = time.time() - services.state.LIVE_SECONDS
    sessions = {}
    for p in folder.glob("*"):
        record = load(p)
        if record["mtime"] >= cutoff:
            source = services.traces.transcript_of(record["session"])
            if source.is_file() and source.stat().st_mtime >= cutoff:
                sessions[record["session"]] = source
    if producer:
        source = services.traces.transcript_of(producer)
        if not source.is_file() or services.traces.sid_of(source) != producer:
            raise WriterError(f"missing capture source for identified producer {producer}")
        register_activity(authority, producer, source)
        sessions[producer] = source
    return sessions
