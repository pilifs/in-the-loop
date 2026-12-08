"""The five services used by trace commands and publication workflows.

The CLI binds these records when it calls a command. Readers that use another checkout or
a stand-in can replace a service without importing the command dispatcher.
"""
from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path
import re
import subprocess


@dataclass(frozen=True)
class Repository:
    push_revisions: Callable
    repo_web_url: Callable
    COMMIT_TEMPLATE: str
    JJ: str
    REPO: Path
    TRAILER_RE: re.Pattern
    commit_index: Callable
    commit_message: Callable
    commit_summary: Callable
    conflicted_paths: Callable
    describe_count: Callable
    has_jj: Callable[[], bool]
    jj: Callable[..., subprocess.CompletedProcess]
    jj_commits: Callable
    only_paths: Callable
    read_only_jj: Callable[[], AbstractContextManager]
    session_trailers: Callable
    sha256: Callable
    trace_owned: Callable[[str], bool]
    tree_files: Callable
    unbound_commits: Callable
    uncommitted_work: Callable
    unpublished_commits: Callable
    workspace_roots: Callable[[], list[Path]]


@dataclass(frozen=True)
class LocalState:
    remember_marked: Callable
    tools_digest: Callable
    Ambiguous: type[Exception]
    Busy: type[Exception]
    CHECK_CACHE: Path
    CONFIRMATION: str
    CheckCache: Callable
    EXTRA_REDACTIONS: Path
    HOOK_GRACE: int
    HOOK_LOCK_WAIT: int
    LIVE_SECONDS: int
    Operation: Callable
    PERF_LOG: Path
    PLAIN_COMMIT: re.Pattern
    REDACTION_POLICY: int
    Redactor: Callable
    SCAN_CACHE: Path
    STANDING: Path
    STATE: Path
    ScanCache: Callable
    run_command: Callable
    kinds_of: Callable
    mask: Callable[[str], str]
    skipped: Callable
    who: Callable
    atomic_write: Callable[..., None]
    current_here: Callable
    finding_id: Callable[[str, str], str]
    finding_key_kept: Callable
    format_perf: Callable
    full_audit: Callable[[list[str]], bool]
    in_agent_session: Callable[[], bool]
    journaled: Callable
    literals_note: Callable
    log: Callable
    older_than_stamp: Callable
    person_at_terminal: Callable[[], bool]
    preview_caches: Callable
    running_session: Callable[[], str | None]
    save_previewed: Callable
    sync_cache: Callable
    transcript_cache: Callable
    unkeyed_id: Callable
    without_home: Callable[[str], str]
    write_if_changed: Callable


@dataclass(frozen=True)
class Decisions:
    ALLOWABLE_KINDS: frozenset[str]
    ALLOWLIST: Path
    NEVER_REVIEWED: frozenset[str]
    REVIEWED: Path
    decision_digest: Callable[[dict], str]
    resolve: Callable[[list[str], dict[str, dict]], tuple[dict[str, str], list[str]]]
    split_reason: Callable
    value_problem: Callable
    allowlist_problems: Callable
    approve_delegated: Callable[[dict, list[str]], int]
    checkpoint_review: Callable
    commit_allowlist: Callable
    decision_problems: Callable
    decisions_at: Callable
    delegated_review: Callable
    load_allowlist: Callable[[], dict[str, dict]]
    load_findings_cache: Callable[[], dict[str, dict]]
    load_reviewed: Callable
    open_escalations: Callable
    open_findings: Callable
    record_decisions: Callable
    record_scan_decisions: Callable
    rekey_allowlist: Callable
    reviewed_problems: Callable
    save_allowlist: Callable
    save_reviewed: Callable
    show_finding: Callable
    shown_mask: Callable
    stamp_equivalent: Callable
    unrecorded_decisions: Callable


@dataclass(frozen=True)
class Traces:
    trace_reader: Callable
    session_files: Callable
    with_publications: Callable
    regenerate_projections: Callable[[], int]
    delete_log: Callable[[str, str], None]
    CHANGES: Path
    DECISIONS: Path
    LOGS_PUBLISHED: str
    LOOP_SUMMARIES: Path
    PRICING: Path
    RECORD_MESSAGE: str
    SESSION_NOTES: Path
    SUMMARY_TEMPLATE: Path
    TRACES_README_TEMPLATE: Path
    blocks: Callable
    cmd_upload: Callable
    edited_paths: Callable
    metrics_files: Callable
    promotion_watermark: Callable
    publication_gate: Callable
    publishes_runs: Callable
    put_log: Callable
    remote_matches: Callable
    render_loops: Callable
    render_rollup: Callable
    render_traces_readme: Callable
    served: Callable
    session_dir: Callable
    session_metrics: Callable
    store_log: Callable
    text_of: Callable
    turns_of: Callable
    verification_jobs: Callable
    wrangler_get: Callable
    wrangler_holds: Callable
    wrangler_put: Callable
    CDN_BUCKET: str
    CDN_DIR: Path
    CHANGES_README: Path
    CONFLICT_MARKER_RE: re.Pattern
    GZIP_LEVEL: int
    INDEX: Path
    INDEX_BEGIN: str
    INDEX_END: str
    METRICS_ROLLUP: Path
    NODE: str
    REHEARSAL_CHECKOUT: str
    REHEARSAL_MARK: str
    SCHEMA: str
    TRACES: Path
    TRACES_README: Path
    UPLOADS: Path
    UploadRecord: Callable
    UploadStopped: type[Exception]
    Uploader: Callable
    WRANGLER: Path
    adoption: Callable
    adoption_problems: Callable
    all_manifests: Callable[[], dict]
    bound_metrics: Callable
    cdn_folder: Callable[[], Path | None]
    claude_project_dir: Callable
    commit_logs: Callable
    end_idle_elsewhere: Callable
    fetch_log: Callable
    hook_unsent: Callable
    langfuse_config: Callable
    langfuse_send: Callable
    langfuse_todo: Callable
    load_log: Callable
    load_manifest: Callable[[str], dict]
    log_entries: Callable
    log_path: Callable[[str, str], Path]
    log_url: Callable[[str, str], str]
    loops_data_path: Callable
    loops_page_path: Callable
    loops_warnings: Callable
    manifest_path: Callable[[str], Path]
    mark_hook_unsent: Callable
    metrics_path: Callable
    process: Callable
    publish: Callable
    publish_runs: Callable
    published_as: Callable
    purge_url: Callable
    real_cdn: Callable
    record_publication: Callable
    redacted_now: Callable
    refresh_metrics: Callable
    rehearsal_checkout: Callable[[], str | None]
    rehearsal_state: Callable[[], str | None]
    render_elsewhere: Callable
    rendered_again: Callable
    run_notes: Callable
    running_transcript: Callable
    save_manifest: Callable[[str, dict], None]
    seal_publications: Callable
    seal_run_records: Callable
    seal_transcripts: Callable
    sealed_again: Callable
    session_state: Callable
    session_transcripts: Callable
    sid_of: Callable
    splice_runs: Callable
    standing_sessions: Callable
    summary_path: Callable
    transcript_of: Callable
    transcripts_of: Callable
    upload_jobs: Callable[[], tuple[int, int]]
    whole_metrics: Callable
    withdrawal_occurrence: Callable
    withdrawn_logs: Callable[[], set[tuple[str, str]]]
    write_index: Callable


@dataclass(frozen=True)
class Operations:
    checked_files: Callable
    journal_update: Callable
    adopt_logs: Callable
    adopt_outside_view: Callable
    beside: Callable
    check_global_files: Callable
    check_sessions: Callable
    check_trailers: Callable
    cmd_check: Callable
    cmd_sync: Callable
    hook_commit: Callable
    hook_export: Callable
    listed: Callable
    note_commit_made: Callable
    nudge_queue: Callable
    only_report: Callable
    pilot_release: Callable[[list[str]], int]
    proposed_sources: Callable
    publish_pending_logs: Callable[[dict, dict, Path], dict]
    record_bindings: Callable
    records_budget: Callable
    rehearse_release: Callable[[list[str]], int]
    release_facts: Callable[[list[str]], int]
    release_inventory: Callable
    release_revision: Callable[[str, bool, str | None], int]
    render_release: Callable[[list[str]], int]
    show_release: Callable[[list[str]], int]
    sync_beside: Callable
    tests_gate: Callable
    traces_into: Callable
    usage_text: str
    verification_layout: Callable
    without_skip_tests: Callable[[list[str]], tuple[list[str], str | None]]


@dataclass(frozen=True)
class Services:
    repo: Repository
    state: LocalState
    traces: Traces
    decisions: Decisions
    operations: Operations
