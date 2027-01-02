"""One area order for borders and deprecation. Keep both tables literal for pinned readers."""
import re

FLAT = "llm-dlc/tools"
FOLDERS = {"factory/base": "base", "factory/clients": "clients", "factory/landing": "landing", "factory/briefs": "briefs",
           "factory/rules": "proof", "factory/operational": "commands", "factory/contracts/pairs_board_v1": "tests",
           "factory/contracts/pairs_board_v2": "tests", "factory/contracts/pairs_briefing_v1": "tests", "factory/campaign_rehearsal": "tests",
           "factory/campaign_evidence": "commands", "llm-dlc/tools/factory": "base",
           "factory": "commands", "factory/commands": "commands", "factory/older": "commands", "factory/older/sync_commands": "commands",
           "factory/services": "commands", "jobs": "jobs", "jobs/workloads": "jobs", "verification": "jobs", "lib/tools": "tests",
           "llm-dlc/tools/publication_guard": "publish", "llm-dlc/tools/viewer_export": "viewer", "llm-dlc/tools/viewer_snapshot": "viewer",
           # The planned places (layout.py), so that a file keeps its area when it moves. The project folders, where two
           # areas meet, get theirs from the change that splits them. Pairs and campaigns keep their rules in a folder of its own.
           "build": "commands", "build/libs": "base", "build/orchestration/clients": "clients", "build/landing": "landing", "build/orchestration/queue": "briefs",
           "build/orchestration/clients/trials": "commands",
           "build/orchestration": "commands", "build/orchestration/pairs": "commands", "build/orchestration/pairs/rules": "proof",
           "build/orchestration/campaigns": "commands", "build/orchestration/campaigns/rules": "proof",
           "build/orchestration/campaigns/campaign_evidence": "commands", "build/orchestration/campaigns/campaign_rehearsal": "tests",
           "build/landing/rules": "proof", "build/landing/service": "commands", "build/observability/recording": "recording",
           "build/publication/archive": "publish", "build/publication/sessions": "commands", "build/publication/viewer": "viewer",
           "build/publication/viewer/viewer_export": "viewer", "build/publication/viewer/viewer_snapshot": "viewer",
           "build/orchestration/runs": "briefs", "planning/briefs": "briefs", "planning/intake": "briefs", "build/jobs": "jobs",
           "build/jobs/workloads": "jobs", "build/checks": "tests", "build/publication": "publish", "build/observability": "commands",
           "build/commands": "commands"}
AREAS = {
    "base": "checker_source immutable jdk queue_lock replay_inputs run_common",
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
    "viewer": "",
    "recording": """
        attempt_events brief_evidence claim_events claude_events client_events discovery_events evidence_coverage
        evidence_follow evidence_match evidence_projection evidence_tags execution_observer factory_events intake_events
        java_readback job_evidence loop_events native_events native_session observation_roster plan_attempts queue_events
        reassessment_events recording_archive review_observer run_events writer_details writer_events writer_observe""",
    "commands": "",
}


MOVED = re.compile(r'"""Moved to ((?:build|core|factory|planning|projects)/[\w/-]+)\.py\.')
FORWARDS = ("engine/", "factory/", "jobs/", "lib/tools/", "llm-dlc/tools/", "loops/")    # a file that moved can leave its old name behind here
BARE = (FLAT, "jobs", "build/jobs", "lib/tools", "build/checks")
PACKAGES = ("factory", "build", "planning")
# A folder that a move of a split folder will fill, or that holds folders of several areas. Its area is for the files in it. A new folder
# below it needs an entry of its own.
ALONE = ("build/landing", "build/observability", "build/publication", "build/orchestration", "build/orchestration/pairs",
         "build/orchestration/pairs/rules", "build/orchestration/campaigns", "build/orchestration/campaigns/rules", "build/landing/rules",
         "build/landing/service", "build/observability/recording", "build/publication/archive", "build/publication/sessions",
         "build/publication/viewer", "build/publication/viewer/viewer_export", "build/publication/viewer/viewer_snapshot")
# Walk source roots only. In particular, verification/ also holds project records and job outputs.
RECURSIVE = ("factory", "build", "planning/briefs", "planning/intake", FLAT, "jobs", "lib/tools")
PREFIXES = tuple(root + "/" for root in RECURSIVE)


# These two trees contain test support. Unrelated folders named fixtures keep their ordinary owner.
TEST_SUPPORT = ("jobs/fixtures", "build/checks/fixtures")


UNOWNED = "no area yet"    # what the deprecation check calls production code in a folder without an entry


def test_support(folder):
    return any(folder == root or folder.startswith(root + "/") for root in TEST_SUPPORT)


def host_destination(path):
    """Only a move within the host replaces the old module in its dependency graph.

    A launcher into a project (for instance jobs/jdk.py) still belongs to the host.
    The deprecation reader also follows the destination beyond that boundary.
    """
    return path.partition("/")[0] in PACKAGES


def owner(folder, folders):
    """Test helpers have no production owner. Nested packages inherit the nearest
    declared area, except below ALONE folders or top-level host scripts.
    """
    if test_support(folder):
        return None
    if folder in folders:
        return folders[folder]
    if not folder.startswith(PREFIXES):
        return None
    while folder:
        folder = folder.rpartition("/")[0]
        if folder in ALONE:
            return None
        if folder in folders and folder not in PACKAGES:
            return folders[folder]
    return None


def module(folder, stem):
    """The package name used by both readers, including nested packages below bare import roots."""
    if stem == "__init__" and folder in ("jobs/factory", "llm-dlc/tools/factory", "build/jobs/factory"):
        # These __path__ shims must not hide the actual factory package in the inventory.
        return folder.replace("/", ".")
    package = next((folder[len(top):].strip("/") for top in BARE if folder == top or folder.startswith(top + "/")),
                   folder if folder.partition("/")[0] in PACKAGES else "")
    return ".".join(part for part in (*package.split("/"), "" if stem == "__init__" else stem) if part)
