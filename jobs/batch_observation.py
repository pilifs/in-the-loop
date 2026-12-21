"""Opt-in, in-memory evidence for one batch.submit call. No durable or public format.

The launcher supplies opaque private references. They are claims, never authority.
A completed row is a local decision and a returned map is a separate observation.
Neither establishes who first created a job or whether it was admitted.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Literal

import immutable


@dataclass(frozen=True)
class Invocation:
    request: str
    attempt: str
    launcher_ref: str | None = None
    binding_ref: str | None = None
    raw_manifest_sha256: str | None = None

    def __post_init__(self):
        for value in (self.request, self.attempt):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("expected a request and a physical attempt")
        if self.raw_manifest_sha256 is not None and not re.fullmatch("[0-9a-f]{64}", self.raw_manifest_sha256):
            raise ValueError("expected a SHA-256 pin for the raw manifest")


@dataclass(frozen=True)
class Work:
    job: str
    work: str


@dataclass(frozen=True)
class Outcome:
    row: str
    returned: Work
    did: Literal["written", "there", "superseded"]
    supersedes: str | None
    file_action: Literal["write", "repair", "reuse", "map-only"]
    spec_sha256: str | None


class Observation:
    """Keep one per physical invocation, including a retry of the same logical request."""

    def __init__(self, invocation: Invocation):
        self.invocation = invocation
        self.batch: str | None = None
        self.manifest: str | None = None
        self.declared_run: str | None = None
        self.requested: dict[str, Work] = {}
        self.before: str | None = None
        self.outcomes: list[Outcome] = []
        self.after: str | None = None
        self.map_action: Literal["saved", "unchanged"] | None = None

    def begin(self, manifest, digest, jobs):
        if self.batch is not None:
            raise ValueError("a batch observation belongs to a single invocation")
        self.batch = manifest["batch"]
        self.manifest = digest
        self.declared_run = (manifest.get("submitted") or {}).get("run")
        self.requested = {j["batch"]["row"]: Work(j["id"], j["batch"]["work"]) for j in jobs}

    def record(self, report, current, action="map-only", path: Path | None = None):
        # Read back only an actual job file used by this branch. A delayed duplicate
        # may name another job solely from a map, even with no local specification.
        pin = None
        if path is not None:
            try:
                pin = immutable.digest(path.read_bytes())
            except OSError:
                pin = None  # The decision stands even if the observation has a gap.
        self.outcomes.append(Outcome(report["row"], Work(report["job"], current["work"]),
                                     report["did"], report.get("supersedes"), action, pin))
