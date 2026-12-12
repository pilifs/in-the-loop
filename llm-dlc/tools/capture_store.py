"""Durable redacted segments and immutable SHA-256 cuts in the host's local archive."""

from __future__ import annotations

import contextlib
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time

import agy_transcript
import artifacts
import codex_rollout
from commit_writer import WriterError, key
import trace_cut
import cache_files
from writer_ledger import encoded

FORMAT = "itl-redacted-cut/v1"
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
    def __init__(self, directory=None):
        self.root = Path(directory) if directory is not None else artifacts.home() / "trace-cuts"

    def object(self, sha):
        if not isinstance(sha, str) or len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
            raise WriterError("invalid capture object digest")
        return self.root / "segments" / sha[:2] / sha

    def read_object(self, sha):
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

    def capture(self, source, session, stream, redact, *, full=False):
        if artifacts.off():
            raise WriterError("required local capture storage is disabled")
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        directory = self.stream(stream)
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self.boundary(), (directory / "capture.lock").open("ab") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            return self._capture(Path(source), session, stream, directory, redact, full)

    def _capture(self, source, session, stream, directory, redact, full):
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
        generation = old.get("generation", 0) + (0 if same_source else 1)
        rows, offsets = trace_cut.complete(raw)
        unknown: dict[str, set[str]] = {}
        normalized, safe = trace_cut.normalize(rows, unknown=unknown)
        for warning in trace_cut.format_unknown_warnings(unknown):
            print(warning, file=sys.stderr)
        safe_at = time.time()
        scanner = redact.fingerprint()
        decisions = sorted(set(redact.approved_ids()) | set(redact.reviewed))
        allowed = set(decisions)
        chunks, parts, chain, hashed, rescanned, previous_end = [], [], None, 0, 0, 0
        running = hashlib.sha256()
        # The source is private and provider-dependent. Replay the verified prefix to restore provider state.
        # Cached normalized records avoid re-redacting it and the concatenated digest is rebuilt outside admission.
        for index, row in enumerate(normalized):
            end = offsets[index]
            if row is None:
                previous_end = end
                continue
            text = trace_cut.serialize(row)
            normalized_sha = digest(text.encode())
            path = directory / "records" / key([NORMALIZER, scanner, normalized_sha])
            cached = load(path, {})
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
                variants = cached.get("variants", {})
                if variants.get(key(affected), segment) != segment:
                    raise WriterError("cached redaction disagrees with a fresh scan")
                variants[key(affected)] = segment
                obj = self.object(segment)
                if not obj.exists():
                    free = shutil.disk_usage(self.root).free
                    if free - len(data) < int(os.environ.get("ITL_ORIGINALS_RESERVE", artifacts.RESERVE)):
                        raise WriterError("local segment custody lacks headroom. The producer retains its source")
                    artifacts.write_durably(obj, data, replace=False)
                if self.read_object(segment) != data:
                    raise WriterError("segment readback differs from the normalized record")
                save(path, {"findings": findings, "variants": variants})
                rescanned += 1
            else:
                data = self.read_object(segment)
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
            observation = directory / "observations" / chain
            if not observation.exists():
                save(observation, {"safeAt": safe_at, "sealedAt": time.time(), "segment": segment}, replace=False)
            parts.append(item)
            running.update(data)
            hashed += len(data)
            chunks.append(data)
            previous_end = end
        sha = running.hexdigest()
        cut = {
            "schema": FORMAT,
            "session": session,
            "stream": stream,
            "generation": generation,
            "normalizer": NORMALIZER,
            "scanner": scanner,
            "policySelection": key(decisions),
            "sha256": sha,
            "bytes": hashed,
            "lines": sum(data.count(b"\n") for data in chunks),
            "head": chain,
            "sourceEnd": offsets[safe - 1] if safe else 0,
            "segments": parts,
        }
        cut_id = key(cut)
        save(directory / "cuts" / cut_id, cut, replace=False)
        # One byte digest can have several qualified versions. A binding names the exact cutId it used.
        save(self.root / "bindings" / key([session, sha]) / cut_id, {"stream": stream, "cutId": cut_id}, replace=False)
        prior = load(directory / "cuts" / old["cutId"]) if same_source else None
        if prior and (prior["policySelection"], prior["scanner"]) != (cut["policySelection"], cut["scanner"]):
            self.record_renditions(directory, cut, chunks)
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
            "bytesHashed": hashed,
            "pendingSourceBytes": len(raw) - cut["sourceEnd"],
            **(
                {"unknownRecordTypes": {provider: sorted(names) for provider, names in sorted(unknown.items())}}
                if unknown
                else {}
            ),
        }
        save(directory / "state.json", state)
        return cut, state, b"".join(chunks)

    def record_renditions(self, directory, new, chunks):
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
            cut_id = key(corrected)
            ref = {"stream": new["stream"], "cutId": cut_id}
            save(directory / "cuts" / cut_id, corrected, replace=False)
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

    def restore(self, session, sha, cut_id=None):
        where = self.root / "bindings" / key([session, sha])
        if cut_id is not None:
            self.object(cut_id)  # validate before using it as a filename
        names = [where / cut_id] if cut_id is not None else sorted(where.glob("*"))
        if not names or not names[0].is_file():
            return None
        ref = load(names[0])
        cut = load(self.stream(ref["stream"]) / "cuts" / ref["cutId"])
        if key(cut) != ref["cutId"] or (cut["session"], cut["sha256"]) != (session, sha):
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
            part = self.read_object(item["sha256"])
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


def capture_session(services, authority, sid):
    from commit_writer import identifier
    import re

    if not re.fullmatch(r"[A-Za-z0-9_-]+", identifier(sid)):
        raise WriterError("invalid capture session")
    source = services.traces.transcript_of(sid)
    if not source.is_file() or services.traces.sid_of(source) != sid:
        raise WriterError("capture source is unavailable for " + sid)
    register_activity(authority, sid, source)
    redact = services.state.Redactor(at=authority.ref("refs/itl/writer/v1/line"))
    services.traces.seal_transcripts([source])
    outputs = []
    for stream, path in services.traces.transcripts_of(source):
        cut, state, _ = CaptureStore().capture(path, sid, stream, redact, full=services.state.full_audit([]))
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
