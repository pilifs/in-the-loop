"""The areas of the code, and what crosses their borders the wrong way.

An area may use the ones before it in `AREAS`, never the ones after it. Then each can be read, tested and changed without
the rest, and a program loads only what it needs. The folder says the area. Part of the code still lies in one flat folder, so
the area of each of its files is written here. Files that have moved leave a short one behind where their old name is still used.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FLAT = "llm-dlc/tools"
FOLDERS = {"factory/base": "base", "factory/clients": "clients", "factory/landing": "landing", "factory/briefs": "briefs",
           "factory/rules": "proof", "factory/operational": "commands", "factory/contracts/pairs_board_v1": "tests",
           "factory/contracts/pairs_board_v2": "tests", "factory/contracts/pairs_briefing_v1": "tests", "factory/campaign_rehearsal": "tests",
           "factory": "commands", "factory/commands": "commands", "factory/older": "commands", "factory/older/sync_commands": "commands",
           "factory/services": "commands", "jobs": "jobs", "jobs/workloads": "jobs", "verification": "jobs", "lib/tools": "tests",
           f"{FLAT}/publication_guard": "publish", f"{FLAT}/viewer_export": "viewer", f"{FLAT}/viewer_snapshot": "viewer"}
AREAS = {
    "base": """
        cache_files decisions doctor git_objects immutable jdk local_tree managed_recording measure operation_events
        queue_lock replay_inputs repo_context run_common unstale verified_bytes""",
    "publish": """
        agy_transcript artifacts capture_index capture_store checkpoint codex_rollout decisions_store delegation detections
        disclosure experiment_results held_policy held_results hold_impact metrics policy_client profile_rules promotion promotion_records redaction_rules redactor release_delivery
        review_attention review_index served_logs session_table sync_interfaces trace_cut trace_literals trace_publication trace_publisher trace_store
        trace_uploader transfer_budget transfers""",
    "clients": "agy_guard opencode_transcript pi_transcript",  # The offline readers use the clients' native checks.
    "landing": "",
    "jobs": """
        raw_logs_until_itl vm_inventory""",
    "proof": """
        assessment_evidence backlog_campaigns backlog_links backlog_observations backlog_projects backlog_targets
        case_helpers certificate_details finding_confirmation finding_decisions finding_disclosure finding_reports
        finding_workflow finite_review frame_evidence frame_qualifiers merge_discovery merge_provider pinned_first_evidence
        project_assessment project_call_path project_callback_entry project_caller_qualification project_cold_qualification
        project_consumer project_environment project_evidence project_exchange_entry project_first_evidence
        project_formal_predicate project_frame_transfer project_lean project_observations project_permission_history
        project_plan project_pr project_protocol project_qualifiers project_registration project_remote_source project_reuse
        project_review project_routing project_schedule_cover project_selector_domain project_startup_qualification
        project_worker proof_backlog qualifier_registry receipt_observers release_check judged_results upstream_results review_candidates review_conditions
        review_findings review_preparation writer_projections writer_reviews writer_staging""",
    "briefs": "",
    "tests": "",
    "viewer": """
        brief_lifecycle viewer_export viewer_invalidations""",
    "recording": """
        attempt_events brief_evidence claim_events claude_events client_events discovery_events evidence_coverage
        evidence_follow evidence_match evidence_projection evidence_tags execution_observer factory_events intake_events
        java_readback job_evidence loop_events native_events native_session observation_roster plan_attempts queue_events
        reassessment_events recording_archive review_observer run_events writer_details writer_events writer_observe""",
    "commands": "",
}


MOVED = re.compile(r'"""Moved to (factory/[\w/]+)\.py\.')


def moved(root: Path = ROOT) -> dict[str, str]:
    """The old names that still work, with the module that each one stands for."""
    found = {}
    tools = root / FLAT
    for path in tools.rglob("*.py"):
        if path.name.startswith("test_"):
            continue
        with path.open() as source:
            header = source.readline()
            if header.startswith("#!"):
                header = source.readline()
        if target := MOVED.match(header):
            name = ".".join(path.relative_to(tools).with_suffix("").parts)
            found[name] = target[1].replace("/", ".")
    return found


def _names(root: Path):
    """Every module that is not a test: the name it is imported by, its folder and its file."""
    old = moved(root)
    for folder in (*FOLDERS, FLAT):
        package = next((folder[len(top):].strip("/") for top in (FLAT, "jobs") if folder.startswith(top + "/")), folder if folder.startswith("factory") else "")
        for path in (root / folder).glob("*.py"):
            if path.name.startswith("test_") and path.name != "test_costs.py" or folder == FLAT and path.stem in old:
                continue
            own = "" if path.stem == "__init__" else path.stem
            name = ".".join(part for part in (*package.split("/"), own) if part)
            if name and not (folder == "verification" and path.stem == "pipeline"):    # a forward to the one in jobs
                yield name, folder, path


IMPORT = re.compile(r"^[ \t]*(?:from[ \t]+([\w.]+)[ \t]+import[ \t]+(\([^)]*\)|[^\n#;]+)|import[ \t]+([^\n#;]+))", re.M)
WORD = re.compile(r"([\w.]+)(?:[ \t]+as[ \t]+\w+)?")


def used(text: str, home: str = "") -> set[str]:
    """Every name that a file may import a module by. HOME is its package. Read by pattern: parsing all files takes seconds,
    and this runs with every commit."""
    found = set()
    for source, names, plain in IMPORT.findall(text):
        if source.startswith("."):
            up = len(source) - len(source.lstrip("."))
            source = ".".join([*home.split(".")[:len(home.split(".")) - up + 1], *filter(None, [source.lstrip(".")])])
        found |= {source, *(f"{source}.{name}" for name in WORD.findall(names))} if source else set(WORD.findall(plain))
    return found


def modules(root: Path = ROOT) -> dict[str, tuple[str | None, Path]]:
    """Each module with its area, or None for one that nobody has given one."""
    listed = {name: area for area, names in AREAS.items() for name in names.split()}
    return {name: (listed.get(name, FOLDERS.get(folder)), path) for name, folder, path in _names(root)}


def links(root: Path = ROOT) -> set[tuple[str, str]]:
    """Who uses whom."""
    # A launcher and a package can share an import name (viewer_export).
    # Keep every source file until we have read its imports.
    files = list(_names(root))
    known, old, found = {name for name, _, _ in files}, moved(root), set()
    for name, _, path in files:
        home = name if path.stem == "__init__" else name.rpartition(".")[0]
        targets = {old.get(word, word) for word in used(path.read_text(), home)} & known
        # A named submodule already identifies its area. Keep the package itself for direct imports.
        parents = {other.rpartition(".")[0] for other in targets if other.startswith("factory.")}
        found |= {(name, other) for other in targets - parents - {name}}
    return found


def wrong(root: Path = ROOT) -> set[tuple[str, str]]:
    """The links to an area that comes later. A module that nobody has given an area is left out: the test names it."""
    rank = {area: n for n, area in enumerate(AREAS)}
    place = {name: rank[area] for name, (area, _) in modules(root).items() if area}
    return {(a, b) for a, b in links(root) if a in place and b in place and place[a] < place[b]}


# The links that still break the rule. A cut one leaves this list, and none may join it.
KNOWN = {(user, name) for line in """
    checkpoint: factory.landing.writer_publication factory.landing.writer_workspace
    factory.briefs.brief_intake: brief_lifecycle factory_events intake_events
    factory.briefs.early_dispatch: recording_archive
    factory.briefs.intake_delivery: intake_events
    factory.briefs.preparation_upgrade: recording_archive
    factory.briefs.single_run: factory.older.sync recording_archive run_events
    factory.briefs.upcoming_work: queue_events
    factory.briefs.writer_upcoming: factory.services.writer_backlog
    factory.clients.agent_client: client_events factory.briefs.tool_time loop_events
    factory.landing.commit_writer: writer_events
    factory.landing.landing: factory.briefs.queue_state
    factory.landing.merge_resolution: factory.briefs.queue_state
    factory.landing.prune_workspaces: recording_archive
    factory.landing.writer_commit: factory.briefs.keeper_receipts factory.older.sync factory.older.sync_commands.writer
    factory.landing.writer_effects: factory.briefs.writer_attention factory.briefs.writer_polls factory.briefs.writer_runs
    factory.landing.writer_effects: finding_disclosure writer_projections writer_reviews
    factory.landing.writer_maintenance: factory.briefs.queue_keeping
    factory.landing.writer_shadow: factory.briefs.queue_state
    factory.landing.writer_workspace: factory.briefs.durable_brief factory.briefs.early_setup factory.briefs.queue_order
    factory.landing.writer_workspace: factory.briefs.queue_state factory.briefs.run_record factory.older.sync
    factory.landing.writer_workspace: factory.older.sync_commands.writer
    finding_workflow: factory.older.sync
    job_events: project_evidence
    lean: project_lean project_pr
    merge_discovery: discovery_events
    project_evidence: factory.briefs.run_record
    project_plan: claim_events observation_roster plan_attempts
    project_review: factory.older.sync
    promotion: factory.landing.writer_publication factory.landing.writer_workspace
    promotion_records: default_run
    publication_guard: factory.landing.commit_writer
    publication_guard.gates: factory.landing.writer_publication
    publication_guard.projection: finding_disclosure
    result_inputs: writer_staging
    review_candidates: factory.briefs.queue_state
    trace_uploader: factory.landing.writer_workspace
    viewer_export.disclosure: factory.older.sync
    viewer_export.readers: factory.older.sync
    viewer_snapshot.snapshot_cut: factory.older.sync
    viewer_snapshot.traces: factory.older.sync
""".strip().splitlines() for user, _, names in [line.strip().partition(": ")] for name in names.split()}
