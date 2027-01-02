"""Where the folders go in the restructure (restructure.md#folder-map). A reader accepts both places until a move is over.

A long-running program compares the code it loaded with the code on disk, and the code that takes over has to come to the
same answer. So its list names the new places before the first file moves (own_code.py, services/writer_service.py). A file
that goes to a place not named here needs its row in an earlier landing. This moves nothing and says nothing of whether a
move has happened.
"""
from __future__ import annotations

JAVA = "projects/java-proof-workflow"
# What of the flat folder jobs/ belongs to the Java project: how a case is set up and built, its class paths and its theorems.
# Every other module there is the runner's and goes to build/jobs. The runner works without these (jobs/test_runner_alone.py).
# lean and project_inputs are still in jobs/: their bytes at that path are in the work keys of registered proofs.
JAVA_JOBS = ("case_task", "catalog_inputs", "classpath", "jdk", "lean", "project_inputs", "rebuild", "setup", "setup_prepare", "template",
             "workloads/verification")
BUILD_ENTRIES = ("build/__init__.py", "build/__main__.py")
# What moves whole. The job records stay in verification/, and so does verification/schema: records of the first format name it
# by a relative path, and its two files have the names of the second format's in jobs/schema.
PLANNED = {
    "briefs": "planning",
    "engine": "core/engine",
    "examples": f"{JAVA}/examples",
    "factory/base": "build/libs",
    **{f"llm-dlc/tools/{name}.py": f"build/observability/recording/{name}.py" for name in (
        "claude_events", "client_events", "discovery_events", "evidence_follow", "evidence_tags", "intake_events", "loop_events",
        "native_events", "native_session", "observation_roster", "plan_attempts", "queue_events", "run_events", "writer_details")},
    **{f"llm-dlc/tools/{name}.py": f"build/publication/archive/{name}.py" for name in (
        "agy_transcript", "artifacts", "capture_index", "capture_store", "codex_rollout", "metrics",
        "opencode_transcript", "pi_transcript", "served_logs", "session_table", "trace_cut", "trace_publication",
        "trace_publisher", "trace_store", "trace_uploader", "transfer_budget", "transfers")},
    **{f"llm-dlc/tools/{item}": f"build/publication/viewer/{item}" for item in (
        "brief_lifecycle.py", "viewer_export.py", "viewer_export", "viewer_invalidations.py", "viewer_snapshot")},
    **{f"llm-dlc/tools/{name}.py": f"build/libs/{name}.py" for name in (
        "cache_files", "decisions", "doctor", "git_objects", "local_tree", "managed_recording", "measure", "operation_events",
        "repo_context", "unstale", "verified_bytes")},
    # What defines and admits a brief. The rest of factory/briefs runs it and is split below.
    **{f"factory/briefs/{name}.py": f"planning/briefs/{name}.py" for name in ("brief_artifacts", "brief_authoring", "brief_read", "durable_brief")},
    **{f"factory/briefs/{name}.py": f"planning/intake/{name}.py" for name in ("brief_inbox", "brief_intake", "intake_delivery")},
    "factory/clients": "build/orchestration/clients",
    # The offline trials use the queue and the recording, which the clients may not. So they have a folder and an area of their own.
    **{f"factory/{name}.py": f"build/orchestration/clients/trials/{name}.py" for name in ("harness_fixture", "harness_roles", "harness_trial")},
    "factory/dispatch_bundle.py": "build/orchestration/pairs/dispatch_bundle.py",
    **{f"factory/{name}.py": f"build/landing/service/{name}.py" for name in (
        "watcher_checkpoint_fixture", "watcher_exception_fixture", "watcher_runner_fixture")},
    **{f"factory/{name}.py": f"build/observability/{name}.py" for name in (
        "script_dark_example", "script_observations_example", "script_sample_example")},
    **{f"factory/{name}.py": f"build/publication/sessions/{name}.py" for name in (
        "session_archive_bursts", "session_archive_fixture", "session_archive_work", "session_commit_fixture", "session_cutover_inventory",
        "session_cutover_owner", "session_cutover_release", "session_cutover_retirement", "session_cutover_trial", "session_effects_cases",
        "session_effects_example", "session_effects_lab", "session_occurrence_fixture", "session_owner_fixture", "session_pages_fixture",
        "session_parity_fixture", "session_preflight_example", "session_r2_fixture", "session_release_fixture",
        "session_release_scale_example", "session_store_fixture", "session_stream_repair_example", "session_stream_repair_lab")},
    **{f"factory/{name}": f"build/publication/sessions/{name}" for name in (
        "session_release_stage.mjs", "session_release_worker.mjs")},
    "factory/briefs/regression_record.py": "build/libs/regression_record.py",    # the final review uses it, so it can't be among the checks
    **{f"factory/briefs/{name}.py": f"build/orchestration/queue/{name}.py" for name in (
        "brief_queue", "dead_letter", "earlier_work", "early_dispatch", "early_setup", "handover_policy", "keeper_receipts",
        "machine_budget", "planned_hold", "preparation_upgrade", "preparation_withheld", "project_register", "queue_dispatch",
        "queue_history", "queue_keeping", "queue_order", "queue_settings", "queue_state", "upcoming_work", "writer_attention",
        "writer_polls", "writer_upcoming")},
    **{f"factory/briefs/{name}": f"build/orchestration/queue/{name}" for name in (
        "queue.schema.json", "viewer-queue-regressions.json")},
    **{f"factory/briefs/{name}.py": f"build/orchestration/runs/{name}.py" for name in (
        "brief_records", "compaction_watch", "conductor", "cycle_decision", "final_review", "launch_look", "phase_rules", "run_record",
        "scratch_copy", "scratch_newer", "session_costs", "session_record", "single_run", "tool_time", "writer_runs")},
    **{f"factory/older/{name}.py": f"build/commands/{name}.py" for name in (
        "case_material", "doc_links", "event_demo", "evidence_demo", "retired")},
    **{f"factory/rules/{name}.py": f"build/landing/rules/{name}.py" for name in (
        "files", "findings", "landings", "watcher_gate_holds", "watcher_gates")},
    **{f"factory/rules/{name}.py": f"build/orchestration/campaigns/rules/{name}.py" for name in (
        "campaign_admission", "campaign_branches", "campaign_dispatch", "campaign_integration", "campaign_preview", "campaign_queue",
        "campaign_receipts", "campaign_restore", "campaign_roster", "campaigns")},
    **{f"factory/rules/{name}.py": f"build/orchestration/pairs/rules/{name}.py" for name in (
        "blanket", "desk_changes", "desk_snapshot", "dispatch_settings", "pair_briefing", "pair_briefing_script", "pair_briefing_sources",
        "pair_dispatch", "pair_inbox", "pair_mailbox", "pair_receive", "pair_updates", "pair_verdicts", "pair_watch", "pairs",
        "planning_dispatch", "planning_selection", "queue_scope", "review_continuity", "standing", "watcher_collector")},
    **{f"factory/services/{name}.py": f"build/commands/{name}.py" for name in (    # they use the board and the services, so they can't be among the checks
        "file_checks", "interfaces", "rehearse_checks", "rehearse_commands", "rehearse_consumers", "rehearse_engine", "rehearse_engine_host", "rehearse_keeper",
        "rehearse_loaders", "rehearse_move", "rehearse_planning", "rehearse_projects", "rehearse_readers", "rehearse_review", "rehearse_rules", "rehearse_runner",
        "rehearse_workloads")},
    **{f"factory/services/{name}.py": f"build/landing/service/{name}.py" for name in (
        "checkpoint_scripts", "claim_review", "watcher_checkpoint", "watcher_gate_fixture", "watcher_gate_git", "watcher_gate_lab",
        "watcher_gate_paths", "watcher_gates", "watcher_repair", "watcher_runner", "watcher_runner_checks", "watcher_runner_evidence",
        "watcher_runner_lab", "writer_backlog", "writer_gc", "writer_migration", "writer_recovery", "writer_service")},
    **{f"factory/services/{name}.py": f"build/observability/{name}.py" for name in (
        "backup", "dark_box", "dark_jobs", "dark_queue", "dark_run", "effects", "inventory_snapshot", "inventory_snapshot_lab",
        "script_dark", "script_dark_fixture", "script_dark_render", "script_observation_lab", "script_observations", "script_sample",
        "script_windows")},
    **{f"factory/services/{name}": f"build/observability/{name}" for name in (
        "dark-jobs.toml", "dark-run.toml", "inventory-snapshot.toml", "itl-backup.service", "itl-backup.timer", "itl-dark-run.service",
        "itl-dark-run.timer", "itl-operational-store.service")},
    **{f"factory/services/{name}.py": f"build/orchestration/campaigns/{name}.py" for name in (
        "campaign_admission", "campaign_fixture", "campaign_integration", "campaign_preview", "campaign_queue", "campaign_receipts",
        "campaign_rehearsal_lab", "campaign_rehearsal_runs", "campaign_restore", "campaign_restore_lab", "campaign_restore_read",
        "campaign_retention", "campaign_return_card", "campaign_return_example", "campaign_return_lab", "campaign_roster",
        "campaign_trials", "campaign_workspaces", "campaigns", "dispatch_campaign", "dispatch_campaign_evidence", "dispatch_campaign_lab")},
    **{f"factory/services/{name}": f"build/orchestration/campaigns/{name}" for name in (
        "campaign-dispatch-events.toml", "campaign-events.toml", "campaign-integration-events.toml", "campaign-queue-events.toml")},
    **{f"factory/services/{name}.py": f"build/orchestration/clients/{name}.py" for name in (
        "python_limit", "python_limit_measure", "python_limit_start", "rehearse_python_limit")},
    **{f"factory/services/{name}.py": f"build/orchestration/pairs/{name}.py" for name in (
        "desk_changes", "dispatch_approval", "dispatch_blanket", "dispatch_blanket_audit", "dispatch_blanket_limits", "dispatch_clients",
        "dispatch_close", "dispatch_codex", "dispatch_compact", "dispatch_decisions", "dispatch_delivery", "dispatch_entry",
        "dispatch_files", "dispatch_groups", "dispatch_history", "dispatch_impact", "dispatch_installation", "dispatch_lab",
        "dispatch_line", "dispatch_list", "dispatch_pages", "dispatch_pane", "dispatch_permission", "dispatch_prompt", "dispatch_queue",
        "dispatch_ready", "dispatch_recipient", "dispatch_routes", "dispatch_settings", "dispatch_signing", "dispatch_sources",
        "dispatch_standing", "dispatch_terminal", "dispatch_trial_signer", "dispatch_unattended", "dispatch_wait", "dispatch_walkthrough", "dispatch_window",
        "pair_briefing", "pair_briefing_auth", "pair_briefing_journal", "pair_briefing_provider", "pair_briefing_rehearsal",
        "pair_briefing_requests", "pair_briefing_source", "pair_briefing_store", "pair_dispatch", "pair_evidence", "pair_finish",
        "pair_inbox", "pair_merges", "pair_moves", "pair_receive", "pair_review", "pair_updates", "pair_verdicts", "pairs",
        "pairs_provider", "pairs_unit", "planning_dispatch", "planning_dispatch_lab", "planning_selection", "queue_authority",
        "queue_example", "queue_installation", "queue_trial", "rehearse_collector", "selection_fixture", "selection_ledger",
        "selection_review", "selection_sources", "watcher_collector", "watcher_collector_fixture")},
    **{f"factory/services/{name}": f"build/orchestration/pairs/{name}" for name in (
        "itl-pairs@.service", "pair-briefing-events.toml", "pair-verdicts.toml", "selection-events.toml")},
    **{f"factory/services/{name}.py": f"build/publication/sessions/{name}.py" for name in (
        "reviewer_fallback_lab", "session_archive", "session_archive_r2", "session_archive_source", "session_archive_store",
        "session_capture", "session_commits", "session_comparison", "session_cutover", "session_effects", "session_events",
        "session_history", "session_journal", "session_occurrences", "session_other_stores", "session_owner", "session_page_index",
        "session_pages", "session_parts", "session_preflight", "session_preflight_checks", "session_records", "session_redaction",
        "session_release", "session_release_custody", "session_release_delivery", "session_release_git", "session_release_scale",
        "session_scale", "session_scale_index", "session_segments", "session_sources", "session_store_parity", "session_store_plan",
        "session_stream_repair", "session_views")},
    **{f"factory/services/{name}": f"build/publication/sessions/{name}" for name in (
        "session-events.toml", "session-parts.toml")},
    # What the campaigns keep beside factory/services: the rehearsal, the check of its evidence, the pilot and one kept example.
    **{f"factory/{name}": f"build/orchestration/campaigns/{name}" for name in (
        "campaign-pilot", "campaign-return", "campaign_evidence", "campaign_pilot.py", "campaign_rehearsal")},
    "factory/commands": "build/commands",
    "factory/areas.py": "build/commands/areas.py",
    "factory/calls.py": "build/commands/calls.py",
    "factory/run.py": "build/commands/run.py",
    "factory/words.py": "build/commands/words.py",
    "factory/deprecations": "build/checks/deprecations",
    "factory/landing": "build/landing",
    "factory/operational": "build/observability",
    **{f"jobs/{name}.py": f"{JAVA}/workloads/{name.rpartition('/')[2]}.py" for name in JAVA_JOBS},
    "jobs/profiles": f"{JAVA}/workloads/profiles",
    "jobs/fixtures": "build/jobs/fixtures",
    "jobs/schema": "build/jobs/schema",
    "jobs/systemd": "build/jobs/systemd",
    "lib": f"{JAVA}/jvmcontract",
    "lib/tools": "build/checks",
    "loops/discovery": "projects/discovery",
    "loops/java-formal-verification": f"{JAVA}/workflow",
    "loops/pelican-swarm-benchmark": "projects/pelican-swarm-benchmark",
    "verification/capture.py": "build/jobs/capture.py",
    "verification/layout.py": "build/jobs/layout.py",
    "verification/projects": f"{JAVA}/verification/projects",
}
SPLIT = {    # folders whose files go to several places
    "factory/briefs": ("build/orchestration/queue", "build/orchestration/runs", "planning/briefs", "planning/intake", "build/libs"),
    "factory/older": ("build/publication", "build/commands"),
    "factory/rules": ("build/orchestration/campaigns/rules", "build/orchestration/pairs/rules", "build/landing/rules",
                      f"{JAVA}/workflow"),
    "factory/services": ("build/commands", "build/landing/service", "build/observability", "build/publication/sessions",
                         *(f"build/orchestration/{part}" for part in ("campaigns", "clients", "pairs", "queue"))),
    # The runner's modules, and the tests and guides of both sides. JAVA_JOBS names what goes to the project.
    "jobs": ("build/jobs", f"{JAVA}/workloads"),
    "jobs/workloads": ("build/jobs/workloads", f"{JAVA}/workloads"),
    "llm-dlc/tools": ("build/libs", "build/observability", "build/observability/recording", "build/publication", "build/publication/archive",
                      "build/publication/viewer", "build/commands", f"{JAVA}/verification"),
}
# Code of the running services that goes among the checks. They don't watch the rest of that folder, so they name these files.
CHECKS = tuple(old for old, new in PLANNED.items() if old.startswith(("factory/briefs/", "factory/older/", "factory/services/")) and new.startswith("build/checks/"))
ROOTS = frozenset(place.partition("/")[0] for place in PLANNED.values())


def places(path: str) -> tuple[str, ...]:
    """Where a file or folder of today's layout can be: here first, then each place the nearest row gives it."""
    folder = path
    while folder and folder not in PLANNED and folder not in SPLIT:
        folder = folder.rpartition("/")[0]
    if not folder:
        return (path,)
    rest = path[len(folder):]
    return (path, *(place + rest for place in ((PLANNED[folder],) if folder in PLANNED else SPLIT[folder])))


def earlier(path: str) -> tuple[str, ...]:
    """Every path that a file at PATH can have had before its move. Several old folders can lead to one place."""
    rows = [*PLANNED.items(), *((old, place) for old, all_places in SPLIT.items() for place in all_places)]
    return tuple(dict.fromkeys(old + path[len(place):] for old, place in rows if path == place or path.startswith(place + "/")))


def planned(path: str) -> str | None:
    """The one path that a file of today's layout gets, or None where it stays or its folder is split."""
    found = places(path)
    return found[1] if len(found) == 2 else None
