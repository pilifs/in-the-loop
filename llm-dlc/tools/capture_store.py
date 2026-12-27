"""Durable redacted segments and immutable SHA-256 cuts in the host's local archive."""

from __future__ import annotations

import contextlib
import copy
from dataclasses import dataclass
import fcntl
import gzip
import hashlib
import hmac
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
from typing import Callable

import agy_transcript
import artifacts
import codex_rollout
from factory.base.refs import WriterError, encoded, identifier, key
from capture_index import CaptureIndex
from redactor import Redactor, unkeyed_id
import trace_cut
import cache_files
from verified_bytes import SHA256_HEX

FORMAT = "itl-redacted-cut/v1"
DECISIONS = "capture-decisions/v2"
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


def _reuse_scope(redact):
    """Unknown decision inputs require a fresh render, even on a matching source checkpoint."""
    if type(redact)._approved is not Redactor._approved or "_approved" in vars(redact):
        return None
    if type(redact).__call__ is Redactor.__call__:
        return "observed" if redact.key else "unmarked"
    # The session owner has its own renderer and fingerprints its complete policy.
    if type(redact).fingerprint is not Redactor.fingerprint:
        return "renderer"
    return None


def policy_selection(redact, marker):
    """Older checkpoints and renditions did not cover every marking decision."""
    return key([DECISIONS, _reuse_scope(redact), marker, sorted(redact.approved_ids()),
                sorted(redact.waived), sorted(redact.reviewed)])


class _RecordDecisions:
    """A variant depends on the questions asked while making that particular rendering.

    Marking a match can expose another one. If every answer on that path is unchanged,
    the same passes will ask the same questions. A scan of the original text cannot say that.
    """

    def __init__(self, redact, selection):
        self.redact = redact
        self.selection = selection
        self.scope = _reuse_scope(redact)
        self.allowed = None
        self.rules = None

    def token(self, fid):
        # Keep even the legacy, guessable finding ID out of the durable index.
        return hmac.digest(self.redact.key, b"capture-review\0" + fid.encode(), "sha256").hex()

    def approved(self, kind, value):
        self.questions.add(self.token(self.redact.id_of(kind, value)))
        self.questions.add(self.token(unkeyed_id(kind, value)))
        return self.redact._approved(kind, value)

    def variant(self, identity, questions):
        if self.scope != "observed":
            if questions is not None:
                raise WriterError("unexpected marking decisions for this renderer")
            return key([identity, self.selection])
        if (not isinstance(questions, list) or not all(isinstance(q, str) and SHA256_HEX.fullmatch(q) for q in questions)
                or questions != sorted(set(questions))):
            raise WriterError("invalid capture decision references")
        if not questions:
            return key([identity, []])
        if self.allowed is None:
            self.allowed = {self.token(fid) for fid in self.redact.approved_ids() | self.redact.waived}
        return key([identity, questions, sorted(self.allowed.intersection(questions))])

    def lookup(self, store, identity):
        if self.scope is None:
            return {}, None
        try:
            variants = store.record(identity)
        except (TypeError, ValueError, RecursionError):
            raise WriterError("unreadable capture variants") from None
        if variants is None:
            return {}, None
        if not isinstance(variants, dict):
            raise WriterError("invalid capture variants")
        segment = None
        for name, row in variants.items():
            if (not isinstance(name, str) or not SHA256_HEX.fullmatch(name)
                    or not isinstance(row, dict) or "questions" not in row
                    or not isinstance(row.get("sha256"), str) or not SHA256_HEX.fullmatch(row["sha256"])):
                raise WriterError("invalid capture variant")
            if self.variant(identity, row["questions"]) == name:
                if segment is not None and segment != row["sha256"]:
                    raise WriterError("conflicting capture variants")
                segment = row["sha256"]
        return variants, segment

    def render(self, text):
        if self.scope != "observed":
            return self.redact(text), None
        if self.rules is None:
            # Keep the caller's compiled rules and marked dictionary. Observe every
            # pass locally, since pool workers cannot report the questions.
            self.questions = set()
            self.rules = copy.copy(self.redact)
            self.rules._approved = self.approved
            self.rules._pool_usable = False
        self.questions.clear()
        self.rules.marks = 0
        data = self.rules(text)
        self.redact.marks += self.rules.marks
        return data, sorted(self.questions)


def load(path, default=None):
    try:
        return json.loads(path.read_bytes())
    except FileNotFoundError:
        return default


def save(path, doc, *, replace=True):
    artifacts.write_durably(path, (encoded(doc) + "\n").encode(), replace=replace)


def checkpoint_digest(state):
    """Reject a damaged or transplanted parser checkpoint independently of the v1 cut."""
    return key([state.get(k) for k in (
        "sourceIdentity", "sourceBytes", "sourceSha256", "generation", "cutId", "sha256",
        "unknownRecordTypes", "parser", "marker",
    )])


def normalize_suffix(raw, start=0, state=None, *, prefix=None):
    rows, offsets = trace_cut.complete(raw[start:])
    if start:
        offsets = [offset + start for offset in offsets]
    unknown = {provider: set(names) for provider, names in (state or {}).get("unknownRecordTypes", {}).items()}
    cursor = trace_cut.Cursor(raw, offsets, (state or {}).get("parser"))
    if prefix is not None:
        if not offsets or offsets[-1] != len(raw):
            raise WriterError("incomplete provider checkpoint")
        rows = prefix.project(rows, cursor)
        if len(rows) != len(offsets):
            raise WriterError("provider checkpoint lost record alignment")
        # Preserve native coordinates for the header and omitted private entries.
        rows = [r if r is not None else {"type": "system", "visibility": "private"} for r in rows]
        cursor.state["provider"] = prefix.client
    normalized, safe = trace_cut.normalize(rows, unknown=unknown, cursor=cursor)
    if prefix is not None:
        if safe != len(rows):
            raise WriterError("unfinished provider checkpoint")
        prefix.private_fields(rows, normalized)
    return normalized, offsets, safe, cursor.checkpoint(safe), unknown


@dataclass(frozen=True)
class ProviderPrefix:
    """One explicit provider boundary. Its reader supplies rows, never redacted bytes or segments."""

    source: Path
    session: str
    stream: str
    client: str
    end: int
    sha256: str
    checkpoint: str
    number: int
    reader: str
    project: Callable
    validate: Callable

    def descriptor(self):
        return dict(client=self.client, checkpoint=self.checkpoint, number=self.number, sourceSha256=self.sha256)

    @staticmethod
    def private_fields(rows, normalized):
        # Keep private summaries and diagnostics on their own record. They
        # still go through serialize, the scanner, and redaction below.
        for row, item in zip(rows, normalized):
            if row is None or item is None:
                continue
            if row.get("type") == "system":
                # The ordinary system boundary has no UUID, but later worker
                # messages can name this summary as their parent.
                item.update({k: row[k] for k in ("sessionId", "uuid", "parentUuid") if k in row})
            if row.get("type") == "system" and row.get("subtype") in ("compact_boundary", "branch_summary"):
                item["subtype"] = row["subtype"]
                if isinstance(row.get("summary"), str):
                    item["summary"] = row["summary"]
            if row.get("type") == "system" and row.get("subtype") == "context_edit":
                item.update(subtype="context_edit", targetUuid=row["targetUuid"],
                            replacement=trace_cut.visible(row["replacement"]))
            if isinstance(row.get("error"), str):
                item["error"] = row["error"]
            if row.get("subtype") in ("failure", "cancelled"):
                item["subtype"] = row["subtype"]
            if "usageKind" in row:
                item.update({k: row[k] for k in ("usageKind", "usageModel", "usageFor", "usage") if k in row})
                if row.get("subtype") == "usage":
                    item["subtype"] = "usage"


class CaptureStore:
    def __init__(self, directory=None, *, progress=False):
        self.progress = progress
        self.root = Path(directory) if directory is not None else artifacts.home() / "trace-cuts"

    @classmethod
    def producer(cls, authority):
        return cls(progress=True)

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

    def capture(self, source, session, stream, redact, *, full=False, return_plain=True, prefix=None):
        if artifacts.off():
            raise WriterError("required local capture storage is disabled")
        if prefix is not None and (Path(source), session, stream) != (prefix.source, prefix.session, prefix.stream):
            raise WriterError("wrong provider checkpoint source")
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        directory = self.stream(stream)
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self.boundary(), (directory / "capture.lock").open("ab") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with contextlib.closing(CaptureIndex(directory)) as index:
                return self._capture(
                    Path(source), session, stream, directory, redact, full, index, return_plain=return_plain,
                    prefix=prefix,
                )

    def save_cut(self, directory, cut):
        identity = key(cut)
        stored = cut.copy()
        stored["segmentCount"] = len(stored.pop("segments"))
        save(directory / "cuts" / identity, stored, replace=False)
        return identity

    def _capture(self, source, session, stream, directory, redact, full, store, *, return_plain=True, prefix=None):
        started = time.monotonic()
        report_at = started + 5
        if prefix is not None and (source.resolve() != source or not source.is_file()):
            raise WriterError("missing or moved provider checkpoint")
        with source.open("rb") as f:
            st = os.fstat(f.fileno())
            end = st.st_size if prefix is None else prefix.end
            if not 0 <= end <= st.st_size:
                raise WriterError("missing provider checkpoint bytes")
            raw = f.read(end)
            after = os.fstat(f.fileno())
        read = time.monotonic()
        if (len(raw) != end or not os.path.samestat(st, source.stat())
                or (st.st_size == after.st_size and
                    (st.st_mtime_ns, st.st_ctime_ns) != (after.st_mtime_ns, after.st_ctime_ns))):
            raise WriterError("capture source changed while it was frozen")
        old = load(directory / "state.json", {})
        prior_end = old.get("sourceBytes", 0)
        # Hash *all* of the previous source, including pending bytes, then extend the same digest.
        # The provider may rewrite an arbitrary interior byte without changing size or mtime.
        before_hash = time.monotonic()
        source_hash = hashlib.sha256(memoryview(raw)[:prior_end])
        same_source = bool(
            old
            and old["sourceIdentity"] == [st.st_dev, st.st_ino]
            and len(raw) >= prior_end
            and source_hash.hexdigest() == old["sourceSha256"]
        )
        source_hash.update(memoryview(raw)[prior_end:])
        normalizer = NORMALIZER
        historical = False
        if prefix is not None:
            if source.resolve() != source or source_hash.hexdigest() != prefix.sha256:
                raise WriterError("changed provider checkpoint bytes")
            prefix.validate()
            normalizer = key([NORMALIZER, prefix.client, prefix.reader,
                              digest(cache_files.loaded_code(normalize_suffix.__code__)),
                              digest(cache_files.loaded_code(ProviderPrefix.private_fields.__code__))])
            # An old verified checkpoint can be requested after a newer one.
            # Keep the head and its parser cursor pointing at the longer source.
            historical = end < prior_end and old["sourceIdentity"] == [st.st_dev, st.st_ino]
        timing = {"sourceRead": read - started, "sourceHash": time.monotonic() - before_hash,
                  "normalize": 0.0, "redact": 0.0, "verifyPrefix": 0.0}
        safe_at = time.time()
        scanner = redact.fingerprint()
        # The scanner fingerprint excludes marking choices. Detect a different marker namespace
        # even when the two policies both have an empty decision list.
        marker = key(redact.id_of("public-ip", "capture-marker-namespace"))
        selection = policy_selection(redact, marker)
        decisions = _RecordDecisions(redact, selection)
        prior = load(directory / "cuts" / old["cutId"]) if decisions.scope and same_source and old.get("cutId") else None
        generation = old.get("generation", 0) + (0 if same_source or historical else 1)
        reusable = (
            not full and prior and prior.get("generation") == generation and old.get("marker") == marker
            and old.get("checkpointSha256") == checkpoint_digest(old)
            and (prior["session"], prior["stream"], prior["normalizer"], prior["scanner"], prior["policySelection"])
            == (session, stream, normalizer, scanner, selection)
            and (prefix is None or len(raw) != prior_end or prior.get("provider") == prefix.descriptor())
            and load(self.root / "bindings" / key([session, prior["sha256"]]) / old["cutId"])
            == {"stream": stream, "cutId": old["cutId"]}
        )
        running = hashlib.sha256()
        verified = None
        if reusable and (len(raw) == prior_end or old.get("parser")):
            tick = time.monotonic()
            verified, plain = self.verify(prior, old["cutId"], session, old["sha256"], store,
                                          running=running, return_plain=return_plain)
            timing["verifyPrefix"] = time.monotonic() - tick
            if len(raw) == prior_end:
                for warning in trace_cut.format_unknown_warnings(old.get("unknownRecordTypes", {})):
                    print(warning, file=sys.stderr)
                return verified, {
                    **old, "safeAt": safe_at, "sealedAt": time.time(), "recordsRedacted": 0,
                    "recordsNormalized": 0, "segmentsReused": len(verified["segments"]), "batches": 0,
                    "bytesHashed": verified["bytes"], "seconds": timing,
                }, plain
        tick = time.monotonic()
        options = {} if prefix is None else {"prefix": prefix}
        try:
            batch = normalize_suffix(raw, verified["sourceEnd"], old, **options) if verified else normalize_suffix(raw, **options)
        except trace_cut.ReplayRequired:
            # A later Codex usage record can change the rendering of a previous response.
            verified = None
            batch = normalize_suffix(raw, **options)
        if verified:
            parts = verified["segments"]
            chain, previous_end = verified["head"], verified["sourceEnd"]
            hashed, line_count = verified["bytes"], verified["lines"]
            chunks = [plain] if return_plain else []
        else:
            running = hashlib.sha256()
            parts, chunks, chain, hashed, line_count, previous_end = [], [], None, 0, 0, 0
        reused = len(parts)
        normalized, offsets, safe, parser, unknown = batch
        timing["normalize"] = time.monotonic() - tick
        for warning in trace_cut.format_unknown_warnings(unknown):
            print(warning, file=sys.stderr)
        need_renditions = bool(prior and (prior["policySelection"], prior["scanner"]) != (selection, scanner))
        keep_chunks = return_plain or need_renditions
        rescanned = 0
        for index, row in enumerate(normalized):
            if self.progress and time.monotonic() >= report_at:
                print(f"capture {stream}: {index}/{len(normalized)} records, {rescanned} redacted, "
                      f"{time.monotonic() - started:.1f}s elapsed", file=sys.stderr, flush=True)
                report_at = time.monotonic() + 5
            end = offsets[index]
            if row is None:
                previous_end = end
                continue
            tick = time.monotonic()
            text = trace_cut.serialize(row)
            timing["normalize"] += time.monotonic() - tick
            normalized_sha = digest(text.encode())
            # Leave v1 records (loose or packed) and original bindings intact. Only a fresh
            # rendering can qualify one of those records for reuse under another decision.
            identity = key([DECISIONS, decisions.scope, normalizer, scanner, marker, normalized_sha])
            variants, segment = decisions.lookup(store, identity)
            if full or not segment:
                tick = time.monotonic()
                data, questions = decisions.render(text)
                timing["redact"] += time.monotonic() - tick
                fresh = digest(data)
                if segment and segment != fresh:
                    raise WriterError("cached redaction disagrees with a fresh scan")
                segment = fresh
                if decisions.scope:
                    name = decisions.variant(identity, questions)
                    entry = {"questions": questions, "sha256": segment}
                    if name in variants and variants[name] != entry:
                        raise WriterError("capture variant disagrees with a fresh scan")
                    variants[name] = entry
                store.remember(identity, variants, segment, data)
                rescanned += 1
            else:
                data = self.read_object(segment, store)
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
                "normalizer": normalizer,
            }
            chain = key(item)
            store.observe(chain, item, safe_at, time.time())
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
            "normalizer": normalizer,
            "scanner": scanner,
            "policySelection": selection,
            "sha256": sha,
            "bytes": hashed,
            "lines": line_count,
            "head": chain,
            "sourceEnd": offsets[safe - 1] if safe else previous_end,
            "segments": parts,
        }
        if prefix is not None:
            cut["provider"] = prefix.descriptor()
        cut_id = self.save_cut(directory, cut)
        # One byte digest can have several qualified versions. A binding names the exact cutId it used.
        save(self.root / "bindings" / key([session, sha]) / cut_id, {"stream": stream, "cutId": cut_id}, replace=False)
        if need_renditions:
            self.record_renditions(directory, cut, chunks, store)
        state = {
            "sourceIdentity": [st.st_dev, st.st_ino],
            "sourceBytes": len(raw),
            "sourceSha256": source_hash.hexdigest(),
            "parser": parser,
            "marker": marker,
            "recordsNormalized": len(normalized),
            "segmentsReused": reused,
            "seconds": timing,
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
        state["checkpointSha256"] = checkpoint_digest(state)
        if not historical:
            save(directory / "state.json", state)
        if self.progress and time.monotonic() - started >= 1:
            print(f"sealed {stream}: {len(parts)} records, {rescanned} redacted, {store.batches} batches, "
                  f"{time.monotonic() - started:.1f}s, {reused} reused, "
                  + ", ".join(f"{name} {value:.3f}s" for name, value in timing.items()),
                  file=sys.stderr, flush=True)
        return cut, state, b"".join(chunks) if return_plain else b""

    def record_renditions(self, directory, new, chunks, store):
        """Qualify earlier frozen prefixes of this same source generation under the newly selected policy.

        They are all prefixes of one text, so a single pass over the new one gives the digest of each. Until
        2026-12-23 each was put together again from its first record. That took 51 minutes for a log with 1,732
        earlier cuts, and every hand-over, commit and landing that needed the log waited."""
        policy = [new["scanner"], new["policySelection"]]
        earlier = []
        for path in (directory / "cuts").iterdir():
            old = load(path)
            if (
                old["generation"] != new["generation"]
                or old["normalizer"] != new["normalizer"]
                or old["session"] != new["session"]
                or old["stream"] != new["stream"]
                or old["sourceEnd"] > new["sourceEnd"]
                or [old["scanner"], old["policySelection"]] == policy
            ):
                continue
            count = len(old["segments"]) if "segments" in old else old["segmentCount"]
            # A cached prefix skips CaptureIndex.expand, including its type check.
            if type(count) is not int or count < 0:
                raise WriterError("invalid capture segment count")
            if not count or count > len(new["segments"]):
                continue
            # A loose v1 cut carries its own boundaries. A matching head in the
            # index cannot verify those copies. Release each list as we go.
            if "segments" in old:
                if any((part["sourceStart"], part["sourceEnd"]) != (fresh["sourceStart"], fresh["sourceEnd"])
                       for part, fresh in zip(old["segments"], new["segments"])):
                    continue
                del old["segments"]
            earlier.append((count, path.name, old))
        if not earlier:
            return
        wanted = {count for count, _, _ in earlier}
        prefixes, running, size, lines = {}, hashlib.sha256(), 0, 0
        for count, data in enumerate(chunks, 1):
            running.update(data)
            size += len(data)
            lines += data.count(b"\n")
            if count in wanted:
                prefixes[count] = {"sha256": running.hexdigest(), "bytes": size, "lines": lines}
                if len(prefixes) == len(wanted):
                    break
        # A cut whose digest stays the same needs no successor.
        changed = [row for row in earlier if row[0] in prefixes and row[2]["sha256"] != prefixes[row[0]]["sha256"]]
        heads = {old["head"] for _, _, old in changed if "segmentCount" in old}
        chains, saved = {}, {}
        for count, name, old in sorted(changed, key=lambda row: row[0], reverse=True):
            if "segmentCount" in old:
                # The longest packed cut of a policy comes first. Its verified chain holds the shorter ones.
                identity = old["scanner"], old["head"]
                if chains.get(identity, (None,))[0] != count:
                    chains.update(self._prefix_boundaries(store.expand(old), new, heads))
                if not chains[identity][1]:
                    continue
            coordinate = (count, old["sourceEnd"], key(old.get("provider")))
            if coordinate not in saved:
                parts = new["segments"][:count]
                corrected = {**new, **prefixes[count], "segments": parts, "sourceEnd": old["sourceEnd"],
                             "head": key(parts[-1])}
                if "provider" in old:
                    corrected["provider"] = old["provider"]
                cut_id = self.save_cut(directory, corrected)
                ref = {"stream": new["stream"], "cutId": cut_id}
                binding = self.root / "bindings" / key([new["session"], corrected["sha256"]]) / cut_id
                save(binding, ref, replace=False)
                saved[coordinate] = ref
            lookup = key([new["session"], old["sha256"], *policy])
            target = self.root / "renditions" / lookup
            if not target.exists():
                save(
                    target,
                    {
                        **saved[coordinate],
                        "named": old["sha256"],
                        "sha256": prefixes[count]["sha256"],
                        "bytes": prefixes[count]["bytes"],
                        "namedCut": name,
                        "availableAt": time.time(),
                    },
                    replace=False,
                )

    @staticmethod
    def _prefix_boundaries(old, new, heads):
        """For each of HEADS on OLD's chain: its record count, and whether NEW's records end in the same places."""
        found, alike, parts = {}, True, old["segments"]
        for i, (part, fresh) in enumerate(zip(parts, new["segments"]), 1):
            alike = alike and (part["sourceStart"], part["sourceEnd"]) == (fresh["sourceStart"], fresh["sourceEnd"])
            head = parts[i]["predecessor"] if i < len(parts) else old["head"]
            if head in heads:
                found[old["scanner"], head] = (i, alike)
        return found

    def rendition(self, session, named, redact):
        if _reuse_scope(redact) is None:
            return None
        marker = key(redact.id_of("public-ip", "capture-marker-namespace"))
        policy = policy_selection(redact, marker)
        row = load(self.root / "renditions" / key([session, named, redact.fingerprint(), policy]))
        if row:
            held = self.restore(session, row["sha256"], row["cutId"], return_plain=False)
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

    def restore(self, session, sha, cut_id=None, *, return_plain=True):
        """Verify the whole cut even when a caller only needs its descriptor."""
        where = self.root / "bindings" / key([session, sha])
        if cut_id is not None:
            self.object(cut_id)  # validate before using it as a filename
        names = [where / cut_id] if cut_id is not None else sorted(where.glob("*"))
        if not names or not names[0].is_file():
            return None
        ref = load(names[0])
        if not isinstance(ref, dict) or ref.get("cutId") != names[0].name or not isinstance(ref.get("stream"), str):
            raise WriterError("capture binding differs from the requested cut")
        self.object(ref["cutId"])
        directory = self.stream(ref["stream"])
        try:
            with self._read_lock(directory), contextlib.closing(CaptureIndex(directory, readonly=True)) as index:
                raw_cut = load(directory / "cuts" / ref["cutId"])
                if raw_cut is None:
                    raise WriterError("missing capture cut descriptor " + ref["cutId"])
                return self.verify(raw_cut, ref["cutId"], session, sha, index, return_plain=return_plain)
        except sqlite3.Error as exc:
            raise WriterError(f"capture index unavailable for {session} {sha}: {exc}") from exc

    def verify(self, descriptor, cut_id, session, sha, index, *, running=None, return_plain=True):
        # Use a single read transaction for immutable segments. expand verifies every link of a
        # packed chain. Loose v1 descriptors carry their own links, so check those here.
        if index.db is not None and not index.db.in_transaction:
            index.db.execute("BEGIN")
        cut = index.expand(descriptor)
        if key(cut) != cut_id or (cut["session"], cut["sha256"]) != (session, sha):
            raise WriterError("immutable cut descriptor failed verification")
        if "segments" in descriptor:
            previous = None
            for seq, item in enumerate(cut["segments"]):
                if (item["sequence"], item["predecessor"], item["stream"], item["generation"]) != (
                    seq, previous, cut["stream"], cut["generation"]
                ):
                    raise WriterError("segment order or predecessor differs from the sealed cut")
                previous = key(item)
            if previous != cut["head"]:
                raise WriterError("segment head differs from the sealed cut")
        if running is None:
            running = hashlib.sha256()
        chunks, length = [], 0
        for item in cut["segments"]:
            part = self.read_object(item["sha256"], index)
            if len(part) != item["bytes"]:
                raise WriterError("segment length differs from the sealed cut")
            running.update(part)
            length += len(part)
            if return_plain:
                chunks.append(part)
        if length != cut["bytes"] or running.hexdigest() != sha:
            raise WriterError("restored bytes differ from the sealed cut")
        return cut, b"".join(chunks)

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


def capture_session(services, authority, sid, *, register=True, prefix=None):
    import re

    if not re.fullmatch(r"[A-Za-z0-9_-]+", identifier(sid)):
        raise WriterError("invalid capture session")
    if prefix is None:
        source = services.traces.transcript_of(sid)
        if not source.is_file() or services.traces.sid_of(source) != sid:
            raise WriterError("capture source is unavailable for " + sid)
        if register:
            register_activity(authority, sid, source)
    elif register or prefix.session != sid:
        raise WriterError("a private provider checkpoint requires its own unregistered session")
    line = authority.ref("refs/itl/writer/v1/line")
    if prefix is not None and not line:
        raise WriterError("missing writer line for private capture")
    redact = services.state.Redactor(at=line)
    if prefix is None:
        services.traces.seal_transcripts([source])
        streams = services.traces.transcripts_of(source)
    else:
        # The native file can contain bytes past this cut. Never archive it,
        # discover siblings or enroll the session for a future commit.
        streams = [(prefix.stream, prefix.source)]
    outputs = []
    store = CaptureStore.producer(authority)
    for stream, path in streams:
        options = {} if prefix is None else {"prefix": prefix}
        cut, state, _ = store.capture(path, sid, stream, redact, full=services.state.full_audit([]),
                                      return_plain=False, **options)
        verified = {}
        if prefix is not None:
            held = store.restore(sid, cut["sha256"], state["cutId"], return_plain=False)
            if not held or held[0] != cut or cut.get("provider") != prefix.descriptor() or cut["sourceEnd"] != prefix.end:
                raise WriterError("private provider cut failed readback")
            verified = dict(provider=cut["provider"], sourceEnd=cut["sourceEnd"], lines=cut["lines"], verified=True)
        outputs.append(
            {
                k: state[k]
                for k in (
                    "cutId",
                    "sha256",
                    "safeAt",
                    "sealedAt",
                    "recordsRedacted",
                    "recordsNormalized",
                    "segmentsReused",
                    "seconds",
                    "bytesHashed",
                    "pendingSourceBytes",
                )
            }
            | {"stream": stream, "bytes": cut["bytes"]}
            | verified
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
