"""Service contracts for the release, checkpoint and delegated review workflows.

The CLI binds checkout-specific readers and writers at the point of use. Shared helper functions
accept structural subsets so a facts lookup or a served-log upload need not depend on a CLI dispatcher.
"""
from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
import subprocess
from pathlib import Path
import re
from typing import Protocol

from measure import Perf


class Repository(Protocol):
    REPO: Path


class AtomicWrites(Protocol):
    atomic_write: Callable[..., None]


class Jujutsu(Protocol):
    jj: Callable[..., subprocess.CompletedProcess]


class TreeReader(Protocol):
    tree_files: Callable


class LogPath(Protocol):
    log_path: Callable[[str, str], Path]


class GitRepository(Repository, Protocol):
    perf: Perf


class State(Protocol):
    STATE: Path


class PolicyState(State, Protocol):
    REDACTION_POLICY: int


class WritableState(AtomicWrites, State, Protocol):
    pass


class WritablePolicyState(PolicyState, AtomicWrites, Protocol):
    pass


class AuditScope(State, Protocol):
    full_audit: Callable[[list[str]], bool]


class FindingIdentity(Protocol):
    finding_id: Callable[[str, str], str]


class CheckpointScan(GitRepository, AuditScope, Jujutsu, FindingIdentity, Protocol):
    trace_owned: Callable[[str], bool]


class PromotionReview(GitRepository, Protocol):
    decision_problems: Callable
    load_allowlist: Callable[[], dict[str, dict]]


class StoredManifests(State, Protocol):
    all_manifests: Callable[[], dict]


class RepositoryJj(Repository, Jujutsu, Protocol):
    JJ: str


class RevisionReader(GitRepository, Jujutsu, Protocol):
    pass


class TraceHistory(GitRepository, State, Protocol):
    TRAILER_RE: re.Pattern


class TracedCommits(RevisionReader, Protocol):
    TRAILER_RE: re.Pattern


class PublishedLogs(TraceHistory, AtomicWrites, Protocol):
    log_url: Callable[[str, str], str]


class WorkspaceTraces(Repository, Protocol):
    CheckCache: Callable
    Redactor: Callable
    TRACES: Path
    workspace_roots: Callable[[], list[Path]]


class InventoryReader(PublishedLogs, Jujutsu, TreeReader, Protocol):
    REDACTION_POLICY: int
    TRACES: Path
    decision_problems: Callable


class Inventory(InventoryReader, Protocol):
    read_only_jj: Callable[[], AbstractContextManager]


class CheckpointReview(CheckpointScan, Protocol):
    NEVER_REVIEWED: frozenset[str]
    Redactor: Callable
    _mask: Callable[[str], str]
    decision_problems: Callable
    read_only_jj: Callable[[], AbstractContextManager]


class Checkpoint(CheckpointScan, AtomicWrites, TreeReader, Protocol):
    Redactor: Callable
    TRAILER_RE: re.Pattern
    decision_problems: Callable
    read_only_jj: Callable[[], AbstractContextManager]


class DelegatedReview(WritablePolicyState, LogPath, Protocol):
    EXTRA_REDACTIONS: Path
    UploadRecord: Callable
    _cmd: Callable
    _mask: Callable[[str], str]
    _resolve: Callable[[list[str], dict[str, dict]], tuple[dict[str, str], list[str]]]
    all_manifests: Callable[[], dict]
    in_agent_session: Callable[[], bool]
    load_findings_cache: Callable[[], dict[str, dict]]
    load_manifest: Callable[[str], dict]
    person_at_terminal: Callable[[], bool]
    save_manifest: Callable[[str, dict], None]
    withdrawal_occurrence: Callable
    without_home: Callable[[str], str]


class Delegation(DelegatedReview, Repository, Protocol):
    approve_delegated: Callable[[dict, list[str]], int]
    running_session: Callable[[], str | None]


class Rehearsal(InventoryReader, LogPath, Protocol):
    read_only_jj: Callable[[], AbstractContextManager]
    CheckCache: Callable
    JJ: str
    REHEARSAL_CHECKOUT: str
    REHEARSAL_MARK: str
    Redactor: Callable
    workspace_roots: Callable[[], list[Path]]


class LegacyPromotionCommands(Protocol):
    inside_promotion: Callable[[Path, str | None], int]
    prepare_promotion: Callable[[list[str], str | None], int]
    read_only_jj: Callable[[], AbstractContextManager]
    without_skip_tests: Callable[[list[str]], tuple[list[str], str | None]]


class ReleaseCommands(Protocol):
    pilot_release: Callable[[list[str]], int]
    read_only_jj: Callable[[], AbstractContextManager]
    rehearse_release: Callable[[list[str]], int]
    release_facts: Callable[[list[str]], int]
    release_revision: Callable[[str, bool, str | None], int]
    render_release: Callable[[list[str]], int]
    show_release: Callable[[list[str]], int]
    without_skip_tests: Callable[[list[str]], tuple[list[str], str | None]]


class Release(PublishedLogs, Jujutsu, TreeReader, LogPath, Protocol):
    ALLOWLIST: Path
    CheckCache: Callable
    JJ: str
    REDACTION_POLICY: int
    REVIEWED: Path
    Redactor: Callable
    SCAN_CACHE: Path
    ScanCache: Callable
    TRACES: Path
    cdn_folder: Callable[[], Path | None]
    decision_problems: Callable
    decisions_at: Callable
    load_allowlist: Callable[[], dict[str, dict]]
    person_at_terminal: Callable[[], bool]
    publish_pending_logs: Callable[[dict, dict, Path], dict]
    rehearsal_checkout: Callable[[], str | None]
    rehearsal_state: Callable[[], str | None]
    workspace_roots: Callable[[], list[Path]]


class PublishLogs(WorkspaceTraces, WritablePolicyState, LogPath, Protocol):
    CHECK_CACHE: Path
    GZIP_LEVEL: int
    SCAN_CACHE: Path
    ScanCache: Callable
    UPLOADS: Path
    UploadRecord: Callable
    Uploader: Callable
    full_audit: Callable[[list[str]], bool]
    perf: Perf
    save_previewed: Callable
    upload_jobs: Callable[[], tuple[int, int]]
    withdrawn_logs: Callable[[], set[tuple[str, str]]]


class RenderRelease(PublishedLogs, Protocol):
    all_manifests: Callable[[], dict]
    cmd_sync: Callable
    manifest_path: Callable[[str], Path]
    save_manifest: Callable[[str, dict], None]


class PreparePromotion(WorkspaceTraces, WritableState, Jujutsu, TreeReader, Protocol):
    JJ: str
    TRAILER_RE: re.Pattern
    decision_problems: Callable
    load_allowlist: Callable[[], dict[str, dict]]
    perf: Perf


class CandidatePromotion(CheckpointScan, AtomicWrites, TreeReader, LogPath, Protocol):
    Operation: Callable
    REDACTION_POLICY: int
    Redactor: Callable
    TRAILER_RE: re.Pattern
    adopt_logs: Callable
    all_manifests: Callable[[], dict]
    checkpoint_revision: Callable[[list[str]], int]
    cmd_check: Callable
    cmd_regenerate: Callable
    cmd_sync: Callable
    cmd_upload: Callable
    decision_problems: Callable
    jj_commits: Callable
    publication_gate: Callable
    write_index: Callable


class ApproveDelegated(WritablePolicyState, Repository, Jujutsu, FindingIdentity, Protocol):
    ALLOWLIST: Path
    Redactor: Callable
    _decision_digest: Callable[[dict], str]
    _resolve: Callable[[list[str], dict[str, dict]], tuple[dict[str, str], list[str]]]
    _value_problem: Callable
    all_manifests: Callable[[], dict]
    commit_allowlist: Callable
    finding_key_kept: Callable
    has_jj: Callable[[], bool]
    load_allowlist: Callable[[], dict[str, dict]]
    load_findings_cache: Callable[[], dict[str, dict]]
    open_findings: Callable
    save_allowlist: Callable
    unkeyed_id: Callable


class ManifestHistory(GitRepository, Protocol):
    TRACES: Path


class ManifestTrees(Repository, TreeReader, Protocol):
    TRACES: Path
