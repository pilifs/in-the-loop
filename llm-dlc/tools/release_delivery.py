"""One bounded preparation context per frozen promotion, shared across its serial deliveries."""

from __future__ import annotations

from dataclasses import replace
import gzip
import hashlib
import time

import artifacts
from factory.base.refs import WriterError
import promotion
import served_logs
import trace_uploader
from measure import perf


class Publisher:
    """Reuse policy and cache inputs. Keep all mutable delivery results scoped to one call."""

    def __init__(self, s, request):
        self.s, self.request = s, request
        self.folder = promotion.releases(s) / request["promotion"]
        self.redact = s.state.Redactor(at=request["target"])
        trusted = not s.state.full_audit([])
        self.scans = s.state.ScanCache(self.redact, s.state.STATE / s.state.SCAN_CACHE.name, trusted=trusted)
        self.checks = s.state.CheckCache(self.redact, s.state.STATE / s.state.CHECK_CACHE.name, trusted=trusted)
        self.record = s.traces.UploadRecord(s.state.STATE / s.traces.UPLOADS.name)
        self.closures = artifacts.TraceClosures()
        self.locations = None
        self.deadline = self.remaining = 0
        self.completed = 0

    def authorize(self, authority):
        """Authorize a short burst against the same remote observation. Never reuse after an error."""
        now = time.monotonic()
        if self.remaining > 0 and now < self.deadline:
            self.remaining -= 1
            return
        self.remaining = 0
        req = self.request
        try:
            remote = promotion.observed(self.s, promotion.tag_name(req["target"]))
        except RuntimeError as exc:
            raise served_logs.RetryableRead("remote refs unavailable") from exc
        if remote["main"] != req["base"] and remote["tag_commit"] != req["target"]:
            raise WriterError("remote main moved beyond the authorized selection")
        if remote["develop"] is None or not authority.ancestor(req["target"], remote["develop"]):
            raise WriterError("the authorized revision is no longer on remote develop")
        self.deadline, self.remaining = now + 15, 15

    def source(self, sid, sha):
        try:
            return self._source(sid, sha)
        except artifacts.Unavailable as exc:
            raise served_logs.RetryableRead("private archive unavailable") from exc
        except artifacts.StoreError as exc:
            if exc.status is not None and exc.status not in (408, 429) and exc.status < 500:
                raise WriterError(f"private archive HTTP {exc.status}") from exc
            raise served_logs.RetryableRead("private archive request failed", retry_after=exc.retry_after) from exc

    def _source(self, sid, sha):
        if self.closures.closed(sha, refresh=True, strict=True):
            raise WriterError("trace is closed in the private archive")
        path = self.s.traces.log_path(sid, sha)
        if path.exists():
            self.origin = "this checkout"
            return path
        # The uploader verifies the compressed snapshot again and stages its own private PUT copy.
        for path in artifacts.ordinary_log_paths(sha):
            if path.is_file():
                self.origin = "the private archive"
                return path
        if self.locations is None:
            self.locations = promotion.promotion_records.WorkspaceLogs(self.s)
        path, where = promotion.log_source(self.s, sid, sha, self.folder, self.locations, strict_archive=True)
        if not path:
            raise WriterError(f"missing sealed trace {sid}/{sha}")
        self.origin = where.split(" (")[0]
        return path

    def place(self, sid, data):
        path = self.folder / "logs" / sid / (hashlib.sha256(data).hexdigest() + ".jsonl.gz")
        if not path.exists():
            self.s.state.atomic_write(path, gzip.compress(data, compresslevel=self.s.traces.GZIP_LEVEL, mtime=0))
        return path

    def flush(self):
        if self.completed:
            self.s.state.save_previewed(self.scans, self.checks)
            self.completed = 0

    def transfer(self, sid, selected, guard):
        seen, puts = {}, []
        self.attempted = []
        self.origin = "already served"

        def matches(url, digest):
            length = served_logs.verified_length(url, digest, cdn_folder=self.s.traces.cdn_folder)
            if length is None:
                if puts:
                    raise served_logs.RetryableRead("created object is not served yet")
                return False
            seen[digest] = length
            return True

        def put(key, path):
            digest = key.rsplit("/", 1)[1].split(".", 1)[0]
            guard(digest)
            self.attempted.append(digest)
            puts.append(path.stat().st_size)
            token = trace_uploader.before_send.set(lambda: guard(digest))
            try:
                self.s.traces.put_log(key, path)
            finally:
                trace_uploader.before_send.reset(token)

        bound = replace(self.s, traces=replace(self.s.traces, remote_matches=matches, put_log=put))
        uploader = trace_uploader.Uploader(bound, self.redact, self.scans, self.checks, self.record,
                                           where=self.source, place=self.place, require_seal=True)
        before = perf.counters.get("scan texts", 0)
        url = uploader(sid, selected)
        again = uploader.resealed.get((sid, selected)) or {}
        sha = again.get("sha256", selected)
        if sha not in seen or url != self.s.traces.log_url(sid, sha):
            raise WriterError("missing verified public representation")
        self.completed += 1
        if self.completed >= 32:
            self.flush()
        return {"sha256": sha, "bytes": seen[sha], "url": url, "readback": "verified",
                "scans": int(perf.counters.get("scan texts", 0) - before), "origin": self.origin,
                "putBytes": sum(puts), "puts": len(puts),
                **{k: again[k] for k in ("marked", "restored") if k in again}}
