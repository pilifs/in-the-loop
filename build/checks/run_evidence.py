"""Private, attempt-scoped records and compact summaries for ordinary test runs."""

from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import fcntl
import functools
import json
import math
import os
from pathlib import Path
import re
import resource
import subprocess
import sys
import tempfile
import time
import threading
import uuid


TEST_USES = Path(__file__).resolve().with_name("test_uses")  # on a test's PYTHONPATH, it notes what the test uses
# Evidence keeps the spelling at the tested revision. The standalone test runner also
# reads these records in sparse copies without Factory's layout table.
ENGINE_PREFIXES = ("engine/", "core/engine/")
# Everything that moves whole and that a test, a guard or a claim can name, today's place first (factory/base/layout.py).
MOVES = (ENGINE_PREFIXES, ("lib/tools/", "build/checks/"), ("factory/base/", "build/libs/"), ("factory/clients/", "build/orchestration/clients/"),
         *((f"llm-dlc/tools/{name}.py/", f"build/publication/archive/{name}.py/") for name in (
             "agy_transcript", "artifacts", "capture_index", "capture_store", "codex_rollout", "metrics",
             "opencode_transcript", "pi_transcript", "served_logs", "session_table", "trace_cut", "trace_publication",
             "trace_publisher", "trace_store", "trace_uploader", "transfer_budget", "transfers")),
         *((f"llm-dlc/tools/{item}/", f"build/publication/viewer/{item}/") for item in (
             "brief_lifecycle.py", "viewer_export.py", "viewer_export", "viewer_invalidations.py", "viewer_snapshot")),
         *((f"llm-dlc/tools/{name}.py/", f"build/observability/recording/{name}.py/") for name in (
             "claude_events", "client_events", "discovery_events", "evidence_follow", "evidence_tags", "intake_events", "loop_events",
             "native_events", "native_session", "observation_roster", "plan_attempts", "queue_events", "run_events", "writer_details")),
         *((f"llm-dlc/tools/{name}.py/", f"build/libs/{name}.py/") for name in (
             "cache_files", "decisions", "doctor", "git_objects", "local_tree", "managed_recording", "measure", "operation_events",
             "repo_context", "unstale", "verified_bytes")),
         ("factory/commands/", "build/commands/"), ("factory/deprecations/", "build/checks/deprecations/"), ("factory/landing/", "build/landing/"),
         ("factory/operational/", "build/observability/"), ("loops/discovery/", "projects/discovery/"),
         ("loops/pelican-swarm-benchmark/", "projects/pelican-swarm-benchmark/"), *((f"factory/{name}.py/", f"build/commands/{name}.py/") for name in ("areas", "calls", "run", "words")),
         *((f"factory/briefs/{name}.py/", f"planning/briefs/{name}.py/") for name in ("brief_artifacts", "brief_authoring", "brief_read", "durable_brief")),
         *((f"factory/briefs/{name}.py/", f"planning/intake/{name}.py/") for name in ("brief_inbox", "brief_intake", "intake_delivery")),
         ("jobs/", "build/jobs/"),    # the runner. Its tests, schemas and guides are still at the old place, which a reader finds too
         *((f"verification/{name}.py/", f"build/jobs/{name}.py/") for name in ("capture", "layout")),    # these two don't come from jobs/
         # The split folders factory/briefs, rules, services and older, and the files beside them, file by file as in the table.
         *((f"factory/{name}/", f"build/orchestration/campaigns/{name}/") for name in (
             "campaign-pilot", "campaign-return", "campaign_evidence", "campaign_pilot.py", "campaign_rehearsal")),
         *((f"factory/{name}.py/", f"build/orchestration/clients/trials/{name}.py/") for name in ("harness_fixture", "harness_roles", "harness_trial")),
         ("factory/dispatch_bundle.py/", "build/orchestration/pairs/dispatch_bundle.py/"),
         *((f"factory/{name}.py/", f"build/landing/service/{name}.py/") for name in (
             "watcher_checkpoint_fixture", "watcher_exception_fixture", "watcher_runner_fixture")),
         *((f"factory/{name}.py/", f"build/observability/{name}.py/") for name in (
             "script_dark_example", "script_observations_example", "script_sample_example")),
         *((f"factory/{name}.py/", f"build/publication/sessions/{name}.py/") for name in (
             "session_archive_bursts", "session_archive_fixture", "session_archive_work", "session_commit_fixture", "session_cutover_inventory",
             "session_cutover_owner", "session_cutover_release", "session_cutover_retirement", "session_cutover_trial", "session_effects_cases",
             "session_effects_example", "session_effects_lab", "session_occurrence_fixture", "session_owner_fixture", "session_pages_fixture",
             "session_parity_fixture", "session_preflight_example", "session_r2_fixture", "session_release_fixture", "session_release_scale_example",
             "session_store_fixture", "session_stream_repair_example", "session_stream_repair_lab")),
         *((f"factory/{name}/", f"build/publication/sessions/{name}/") for name in (
             "session_release_stage.mjs", "session_release_worker.mjs")),
         ("factory/briefs/regression_record.py/", "build/libs/regression_record.py/"),
         *((f"factory/briefs/{name}.py/", f"build/orchestration/queue/{name}.py/") for name in (
             "brief_queue", "dead_letter", "earlier_work", "early_dispatch", "early_setup", "handover_policy", "keeper_receipts", "machine_budget",
             "planned_hold", "preparation_upgrade", "preparation_withheld", "project_register", "queue_dispatch", "queue_history", "queue_keeping",
             "queue_order", "queue_settings", "queue_state", "upcoming_work", "writer_attention", "writer_polls", "writer_upcoming")),
         *((f"factory/briefs/{name}/", f"build/orchestration/queue/{name}/") for name in (
             "queue.schema.json", "viewer-queue-regressions.json")),
         *((f"factory/briefs/{name}.py/", f"build/orchestration/runs/{name}.py/") for name in (
             "brief_records", "compaction_watch", "conductor", "cycle_decision", "final_review", "launch_look", "phase_rules", "run_record",
             "scratch_copy", "scratch_newer", "session_costs", "session_record", "single_run", "tool_time", "writer_runs")),
         *((f"factory/older/{name}.py/", f"build/commands/{name}.py/") for name in (
             "case_material", "doc_links", "event_demo", "evidence_demo", "retired")),
         *((f"factory/rules/{name}.py/", f"build/landing/rules/{name}.py/") for name in (
             "files", "findings", "landings", "watcher_gate_holds", "watcher_gates")),
         *((f"factory/rules/{name}.py/", f"build/orchestration/campaigns/rules/{name}.py/") for name in (
             "campaign_admission", "campaign_branches", "campaign_dispatch", "campaign_integration", "campaign_preview", "campaign_queue",
             "campaign_receipts", "campaign_restore", "campaign_roster", "campaigns")),
         *((f"factory/rules/{name}.py/", f"build/orchestration/pairs/rules/{name}.py/") for name in (
             "blanket", "desk_changes", "desk_snapshot", "dispatch_settings", "pair_briefing", "pair_briefing_script", "pair_briefing_sources",
             "pair_dispatch", "pair_inbox", "pair_mailbox", "pair_receive", "pair_updates", "pair_verdicts", "pair_watch", "pairs",
             "planning_dispatch", "planning_selection", "queue_scope", "review_continuity", "standing", "watcher_collector")),
         *((f"factory/services/{name}.py/", f"build/checks/{name}.py/") for name in (
             "file_checks", "interfaces", "rehearse_checks", "rehearse_commands", "rehearse_consumers", "rehearse_loaders", "rehearse_engine", "rehearse_engine_host", "rehearse_move",
             "rehearse_planning", "rehearse_projects", "rehearse_readers", "rehearse_review", "rehearse_rules", "rehearse_workloads")),
         *((f"factory/services/{name}.py/", f"build/landing/service/{name}.py/") for name in (
             "checkpoint_scripts", "claim_review", "watcher_checkpoint", "watcher_gate_fixture", "watcher_gate_git", "watcher_gate_lab",
             "watcher_gate_paths", "watcher_gates", "watcher_repair", "watcher_runner", "watcher_runner_checks", "watcher_runner_evidence",
             "watcher_runner_lab", "writer_backlog", "writer_gc", "writer_migration", "writer_recovery", "writer_service")),
         *((f"factory/services/{name}.py/", f"build/observability/{name}.py/") for name in (
             "backup", "dark_box", "dark_jobs", "dark_queue", "dark_run", "effects", "inventory_snapshot", "inventory_snapshot_lab", "script_dark",
             "script_dark_fixture", "script_dark_render", "script_observation_lab", "script_observations", "script_sample", "script_windows")),
         *((f"factory/services/{name}/", f"build/observability/{name}/") for name in (
             "dark-jobs.toml", "dark-run.toml", "inventory-snapshot.toml", "itl-backup.service", "itl-backup.timer", "itl-dark-run.service", "itl-dark-run.timer", "itl-operational-store.service")),
         *((f"factory/services/{name}.py/", f"build/orchestration/campaigns/{name}.py/") for name in (
             "campaign_admission", "campaign_fixture", "campaign_integration", "campaign_preview", "campaign_queue", "campaign_receipts",
             "campaign_rehearsal_lab", "campaign_rehearsal_runs", "campaign_restore", "campaign_restore_lab", "campaign_restore_read",
             "campaign_retention", "campaign_return_card", "campaign_return_example", "campaign_return_lab", "campaign_roster", "campaign_trials",
             "campaign_workspaces", "campaigns", "dispatch_campaign", "dispatch_campaign_evidence", "dispatch_campaign_lab")),
         *((f"factory/services/{name}/", f"build/orchestration/campaigns/{name}/") for name in (
             "campaign-dispatch-events.toml", "campaign-events.toml", "campaign-integration-events.toml", "campaign-queue-events.toml")),
         *((f"factory/services/{name}.py/", f"build/orchestration/clients/{name}.py/") for name in (
             "python_limit", "python_limit_measure", "python_limit_start", "rehearse_python_limit")),
         *((f"factory/services/{name}.py/", f"build/orchestration/pairs/{name}.py/") for name in (
             "desk_changes", "dispatch_approval", "dispatch_blanket", "dispatch_blanket_audit", "dispatch_blanket_limits", "dispatch_clients",
             "dispatch_close", "dispatch_codex", "dispatch_compact", "dispatch_decisions", "dispatch_delivery", "dispatch_entry", "dispatch_files",
             "dispatch_groups", "dispatch_history", "dispatch_impact", "dispatch_installation", "dispatch_lab", "dispatch_line", "dispatch_list",
             "dispatch_pages", "dispatch_pane", "dispatch_permission", "dispatch_prompt", "dispatch_queue", "dispatch_ready", "dispatch_recipient",
             "dispatch_routes", "dispatch_settings", "dispatch_signing", "dispatch_sources", "dispatch_standing", "dispatch_terminal",
             "dispatch_trial_signer", "dispatch_unattended", "dispatch_wait", "dispatch_walkthrough", "dispatch_window", "pair_briefing", "pair_briefing_auth",
             "pair_briefing_journal", "pair_briefing_provider", "pair_briefing_rehearsal", "pair_briefing_requests", "pair_briefing_source",
             "pair_briefing_store", "pair_dispatch", "pair_evidence", "pair_finish", "pair_inbox", "pair_merges", "pair_moves", "pair_receive",
             "pair_review", "pair_updates", "pair_verdicts", "pairs", "pairs_provider", "pairs_unit", "planning_dispatch", "planning_dispatch_lab",
             "planning_selection", "queue_authority", "queue_example", "queue_installation", "queue_trial", "rehearse_collector", "selection_fixture",
             "selection_ledger", "selection_review", "selection_sources", "watcher_collector", "watcher_collector_fixture")),
         *((f"factory/services/{name}/", f"build/orchestration/pairs/{name}/") for name in (
             "itl-pairs@.service", "pair-briefing-events.toml", "pair-verdicts.toml", "selection-events.toml")),
         *((f"factory/services/{name}.py/", f"build/orchestration/queue/{name}.py/") for name in (
             "rehearse_keeper",)),
         *((f"factory/services/{name}.py/", f"build/publication/sessions/{name}.py/") for name in (
             "reviewer_fallback_lab", "session_archive", "session_archive_r2", "session_archive_source", "session_archive_store", "session_capture",
             "session_commits", "session_comparison", "session_cutover", "session_effects", "session_events", "session_history", "session_journal",
             "session_occurrences", "session_other_stores", "session_owner", "session_page_index", "session_pages", "session_parts",
             "session_preflight", "session_preflight_checks", "session_records", "session_redaction", "session_release", "session_release_custody",
             "session_release_delivery", "session_release_git", "session_release_scale", "session_scale", "session_scale_index", "session_segments",
             "session_sources", "session_store_parity", "session_store_plan", "session_stream_repair", "session_views")),
         *((f"factory/services/{name}/", f"build/publication/sessions/{name}/") for name in (
             "session-events.toml", "session-parts.toml")),
         # The Java side of jobs/ (layout.JAVA_JOBS). Two of them are still at the old place, which a reader finds too.
         *((f"jobs/{name}.py/", f"projects/java-proof-workflow/workloads/{name.rpartition('/')[2]}.py/") for name in (
             "case_task", "catalog_inputs", "classpath", "jdk", "lean", "project_inputs", "rebuild", "setup", "setup_prepare", "template", "workloads/verification")))


def engine_prefix(path):
    """The workspace prefix recorded in a selector, independent of today's checkout."""
    return next((prefix for prefix in ENGINE_PREFIXES if path.startswith(prefix)), "")


@functools.cache
def move_of(file):
    """The longest place that holds FILE, and the two places of its move. build/checks/deprecations/ lies in the folder that lib/tools/ gets."""
    at = file + "/"
    return max(((prefix, pair) for pair in MOVES for prefix in pair if at.startswith(prefix)), key=lambda found: len(found[0]), default=("", ()))


def recorded_places(path):
    """A path or selector at each place it can have, as it is spelled first. One that doesn't move stays alone.
    A record keeps the spelling of its time, so a reader that looks for a path asks for all of them."""
    file, separator, name = path.partition("::")
    prefix, pair = move_of(file)
    return (path, *((other + (file + "/")[len(prefix):])[:-1] + separator + name for other in pair if other != prefix))


def earlier_place(path):
    """Where the content of a path or selector lay before the move that brought it there, or None."""
    prefix, pair = move_of(path.partition("::")[0])
    return recorded_places(path)[1] if pair and prefix == pair[1] else None


def recorded_path(root, path):
    """Where the content of a recorded path lies in ROOT. Once the new place has the file, the old one is a forward."""
    places = recorded_places(path)
    new = [pair[1][:-1] for pair in MOVES]
    places = sorted(places, key=lambda place: not any(place == to or place.startswith(to + "/") for to in new))
    return next((place for place in places if (Path(root) / place).is_file()), path)


PREFIX = "ITL test evidence "
BEGIN = "ITL test run "
CRITICAL = re.compile(
    r"jbmc|checker|soundness|conformance|evidence|proof_cache|test_costs|default_run|cost_observation|test_feedback|qualification|test_promotion|test_rehearsal",
    re.I,
)
RUST_CASE = re.compile(r"^test (.+?) \.\.\. (ok|FAILED|ignored)\b", re.M)
RUST_TOTAL = re.compile(r"^test result: (?:ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored", re.M)


def home():
    if os.environ.get("ITL_TEST_RUNS"):
        return Path(os.environ["ITL_TEST_RUNS"])
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "in-the-loop/test-runs"


def keeps_uses(scope, workload, environ=os.environ):
    """Whether a run notes what each test uses, for case_selection.py: a person's or an agent's own run of what changed or of
    everything, not a job and not a test of the runner. ITL_TEST_USES=0 turns it off."""
    return (workload == "ordinary" and scope.startswith(("changed", "full")) and environ.get("ITL_TEST_USES") != "0"
            and not environ.get("ITL_UNDER_TEST") and not environ.get("VERIFY_ATTEMPT_ID"))


def learn_later(folder, environ=os.environ):
    """Take in what a finished run noted, on its own, so that nobody waits for it."""
    try:
        with (folder / "learn.log").open("wb") as log:
            subprocess.Popen(["nice", "-n", "19", sys.executable, str(TEST_USES.parents[2] / "build/checks/case_selection.py"), "learn"],
                             stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
                             env={k: v for k, v in environ.items() if k not in ("ITL_TEST_USES", "ITL_TEST_CASE")})
    except OSError as exc:
        print(f"Could not start the optional test comparison: {exc}", file=sys.stderr)


def save(path, doc):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
        try:
            json.dump(doc, tmp, separators=(",", ":"))
            tmp.write("\n")
            tmp.flush()
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def filter_digest(groups):
    return hashlib.sha256(json.dumps(groups, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def timings(path):
    try:
        old = json.loads(path.read_bytes()) if path else {}
    except (OSError, ValueError):
        return {}
    if not isinstance(old, dict):
        return {}
    return {
        name: value
        for name, value in old.items()
        if type(value) in (int, float) and value >= 0 and math.isfinite(value)
    }


def save_timings(path, measured):
    """A subset or a concurrent workspace can update its own scheduling hints without evicting the others."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(path.suffix + ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        save(path, {**timings(path), **measured})


def rust_result(output):
    cases = [
        # libtest appends this display annotation to result lines but never to the --list or --exact identity.
        {
            "name": name.removesuffix(" - should panic"),
            "status": {"ok": "passed", "FAILED": "failed", "ignored": "skipped"}[status],
        }
        for name, status in RUST_CASE.findall(output.partition("\nfailures:\n")[0])
    ]
    sections = re.split(r"^---- (.+?) stdout ----$", output, flags=re.M)
    diagnostics = dict(zip(sections[1::2], sections[2::2]))
    for case in cases:
        if case["status"] == "failed":
            body = diagnostics.get(case["name"], "")
            panic = re.search(r"panicked at ([^\n]+?:\d+:\d+)", body)
            site = panic[1] if panic else "no recorded panic site"
            case["signatures"] = [hashlib.sha256((case["name"] + " " + site).encode()).hexdigest()[:16]]
    totals = RUST_TOTAL.findall(output)
    counts = Counter(c["status"] for c in cases)
    complete = bool(totals) and tuple(sum(int(n) for n in col) for col in zip(*totals)) == tuple(
        counts[k] for k in ("passed", "failed", "skipped")
    )
    return cases, complete


def counts(cases):
    by = Counter(c["status"] for c in cases)
    return dict(
        executed=sum(by.values()) - by["skipped"], failed=by["failed"], errors=by["error"], skipped=by["skipped"]
    )


def failure_names(row):
    return {c["name"] for c in row["cases"] if c["status"] in ("failed", "error")}


def tree_rss():
    """Sample only the runner's descendants. RSS includes each process's shared pages."""
    pending, seen, total = [os.getpid()], set(), 0
    while pending:
        pid = pending.pop()
        if pid in seen:
            continue
        seen.add(pid)
        try:
            node = Path("/proc") / str(pid)
            total += int((node / "statm").read_text().split()[1])
            for children in node.glob("task/*/children"):
                pending.extend(map(int, children.read_text().split()))
        except (OSError, ValueError, IndexError):
            continue
    return total * os.sysconf("SC_PAGE_SIZE") / 2**20


def wall_seconds(rows):
    """Wall time covered by at least one interval. Parallel workers overlap."""
    previous = total = 0.0
    for start, end in sorted((r["start"], r["start"] + r["seconds"]) for r in rows):
        total += max(0, end - max(previous, start))
        previous = max(previous, end)
    return round(total, 6)


def fixture_outcomes(plan, rows):
    """Keep every attempt of each required identity, including a failed first attempt."""
    for case in plan["cases"]:
        for member in case["members"]:
            if member["status"] == "deferred":
                continue
            attempts = member["attempts"] = []
            for row in rows:
                name = member["name"]
                if row["target"] != member["file"] or name not in row.get("planned", []):
                    continue
                hits = [c for c in row["cases"] if c["name"] == name]
                hit = hits[0] if len(hits) == 1 else None
                status = hit["status"] if hit else "missing"
                attempt = dict(number=row["number"], status=status, fileSeconds=row["seconds"],
                               bodySeconds=hit.get("seconds") if hit else None,
                               setupShare=row.get("setup", {}).get(name.rpartition(".")[0]) if hit else None)
                if hit and hit.get("partialClass"):
                    attempt["partialClass"] = True
                if status == "passed" and (row.get("fixtureErrors") or row.get("complete") is False):
                    attempt.update(status="incomplete", bodyStatus=status)
                attempts.append(attempt)
            member["status"] = attempts[-1]["status"] if attempts else "missing"


class Run:
    def __init__(self, root, scope, targets, tree, workers, lock_wait=0, *, workload="ordinary", quick_selection=None,
                 fixture_selection=None):
        self.id = uuid.uuid4().hex
        self.folder = home() / self.id
        self.folder.mkdir(parents=True, mode=0o700)
        self.begin = time.monotonic()
        self.rows = []
        self.uses = keeps_uses(scope, workload)
        self.peak = 0
        self.stopped = threading.Event()
        self.lock = threading.Lock()

        def sample():
            while not self.stopped.is_set():
                self.peak = max(self.peak, tree_rss())
                self.stopped.wait(0.5)

        self.sampler = threading.Thread(target=sample, daemon=True)
        self.sampler.start()
        self.doc = dict(
            schema="test-run/v1",
            id=self.id,
            tree=tree,
            scope=scope,
            selected=targets,
            root=str(root),
            host=os.uname().nodename,
            workers=workers,
            workload=workload,
            lockWaitSeconds=lock_wait,
            job=os.environ.get("VERIFY_ATTEMPT_ID"),
            started=datetime.now(timezone.utc).isoformat(),
            limits={k: os.environ.get(k) for k in ("VERIFY_CPUS", "VERIFY_MEMORY_LIMIT_MB")},
            seed={key: os.environ.get(key) for key in ("PYTHONHASHSEED", "RUST_TEST_SHUFFLE_SEED")},
            availableCpus=len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count(),
            result="incomplete",
        )
        if fixture_selection is not None:
            self.doc["fixtureSelection"] = fixture_selection
        if quick_selection is not None:
            # An interrupted invocation can still tell us its selection. This is never a launch receipt.
            selection = dict(quick_selection, run=self.id, tree=tree, scope=scope)
            if groups := selection.pop("omissions", None):
                # Unmatched timing names must stay out of the registered selection and compact evidence.
                selection["omissionCounts"] = {kind: len(pairs) for kind, pairs in groups.items()}
                if any(groups.values()):
                    save(self.folder / "quick-filter.json", groups)
                    selection["filterDigest"] = filter_digest(groups)
            self.doc["quickSelection"] = selection
        save(self.folder / "run.json", self.doc)
        print(BEGIN + self.id, flush=True)

    def attempt(self, *args, **kinds):
        """Run a target in one process: the record and what it printed."""
        whole = Attempt(self, *args, **kinds)
        whole.execute()
        return whole.end()

    def rust_targets(self, names):
        """Two workspaces may add theirs at the same time, and the record is written while others add to it."""
        with self.lock:
            self.doc.setdefault("rustTargets", []).extend(names)
            save(self.folder / "run.json", dict(self.doc))

    def saved_replays(self, path, code):
        """Only structured results from this run can describe a saved case. Keep console summaries for old readers."""
        try:
            data = json.loads(path.read_bytes())
            if data["schema"] != "saved-replays/v1" or not isinstance(data["cases"], list):
                raise ValueError
            counts = dict(Counter(c["status"] for c in data["cases"]))
            # Status 3 is an incomplete history (replay.py), which says nothing against the saved cases.
            data["complete"] = data["complete"] is True and (code == 0 or code == 3 and data["history"] == "incomplete")
            self.doc["replaySummary"] = dict(complete=data["complete"], history=data["history"], counts=counts)
            self.doc["replayEvidence"] = data
        except (KeyError, OSError, TypeError, ValueError):
            self.doc.pop("replayEvidence", None)
            self.doc["replaySummary"] = dict(complete=False, history="unknown", counts={})

    def finish(self, suites, failed, flaky, guards=None, *, remeasurement=None):
        """Close the record and print its summary. GUARDS reports each linked guard.

        REMEASUREMENT contains the actual quick draw for this answer, including an empty draw when applicable.
        """
        for result in suites:
            if result["state"] != "clean-pass":
                attempts = [r for r in self.rows if not r["build"] and r["target"] == result["target"]]
                keys = (
                    "number",
                    "case",
                    "executed",
                    "skipped",
                    "failed",
                    "errors",
                    "exit",
                    "termination",
                    "log",
                    "seconds",
                )
                result["attempts"] = [{k: r.get(k) for k in keys} for r in attempts]
        self.stopped.set()
        self.sampler.join()
        self.doc["sampledPeakTreeRssMiB"] = round(self.peak, 1)
        self.doc.update(
            result="failed/incomplete"
            if failed or self.doc.get("treeVerified") is False
            else "verified-retry"
            if flaky
            else "clean-pass",
            elapsedSeconds=time.monotonic() - self.begin,
            suites=suites,
            failed=failed,
            recovered=flaky,
            retrySeconds=wall_seconds(r for r in self.rows if r["number"] == 2),
            buildSeconds=wall_seconds(r for r in self.rows if r["build"]),
            peakChildRssKiB=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        )
        self.doc["executionSeconds"] = wall_seconds(r for r in self.rows if not r["build"] and r["number"] == 1)
        self.doc["attempts"] = [
            {
                "target": r["target"],
                "number": r["number"],
                "log": r["log"],
                "overlap": sorted(
                    {
                        t["target"]
                        for t in self.rows
                        if t is not r
                        and t["start"] < r["start"] + r["seconds"]
                        and r["start"] < t["start"] + t["seconds"]
                    }
                ),
            }
            for r in self.rows
        ]
        if "fixtureSelection" in self.doc:
            fixture_outcomes(self.doc["fixtureSelection"], self.rows)
        if guards and (rows := guards(self)) is not None:
            self.doc["guardSelection"] = rows
        issues = [
            r
            for r in self.rows
            if r["number"] == 1
            and r["exit"]
            and failure_names(r)
            and (
                r["target"].startswith(
                    ("lib/src/", "lib/tests/", *ENGINE_PREFIXES, "lib/python/", "examples/tools/targets/", "verification/projects/")
                )
                or any(CRITICAL.search(name) for name in (r["target"], *failure_names(r)))
            )
        ]
        self.doc["investigate"] = [
            dict(target=r["target"], names=sorted(failure_names(r)), log=r["log"], profile=r.get("profile"))
            for r in issues
        ]
        if issues and self.doc["tree"] and self.doc["workload"] == "ordinary":
            issues_dir = home() / "investigations"
            issues_dir.mkdir(exist_ok=True)
            save(issues_dir / (self.id + ".json"), {k: self.doc[k] for k in ("tree", "started", "seed", "investigate")})
        save(self.folder / "run.json", self.doc)
        # The ordinary terminal already has a line per target. The private run record keeps every identity.
        # A step log still carries exact qualifying counts even when read away from its private archive.
        clean = [s for s in suites if s["state"] == "clean-pass"]
        summary = dict(
            schema="test-evidence/v2",
            run=self.id,
            outcome=self.doc["result"],
            clean={
                "targets": len(clean),
                "executed": sum(s["executed"] for s in clean),
                "skipped": sum(s["skipped"] for s in clean),
            },
            suites=[s for s in suites if s["state"] != "clean-pass"],
        )
        summary.update({key: self.doc[key] for key in ("replaySummary", "guardSelection", "fixtureSelection") if key in self.doc})
        # This invocation's choice belongs in the answer. Only the attempt evidence can establish execution.
        if remeasurement is not None:
            summary["selectedForRemeasurement"] = remeasurement
            counts = self.doc.get("quickSelection", {}).get("omissionCounts")
            if counts is not None:
                summary["quickOmissions"] = counts
        print(PREFIX + json.dumps(summary, separators=(",", ":")), flush=True)
        if self.uses and any(self.folder.glob("*/uses")):
            learn_later(self.folder)


class Attempt:
    """One run of a target. A long Python test file can run in PARTS side by side: what each changes in ENV says which tests it
    takes (quick_tests.parts). It has one record and one log all the same."""

    def __init__(self, run, target, command, env, cwd, number=1, *, python=False, case=None, build=False, planned=None, parts=({},)):
        self.run, self.command, self.env, self.cwd, self.python = run, list(command), env, cwd, python
        self.build, self.planned, self.parts = build, planned, parts
        self.exact = python and "--exact" in command
        if self.exact:
            requested = env["ITL_TESTS_ONLY"].splitlines()
            partitions = [{**env, **part}["ITL_TESTS_ONLY"].splitlines() for part in parts]
            if (not requested or not all(partitions) or not all(requested)
                    or Counter(requested) != Counter(key for group in partitions for key in group)):
                raise ValueError("invalid or empty fixture partition")
            self.planned = [command[3] + "." + key for key in requested]
        self.slot, self.ended, self.lock = run.folder / uuid.uuid4().hex, [None] * len(parts), threading.Lock()
        self.row = dict(
            run=run.id,
            target=target,
            number=number,
            case=case,
            start=None,
            order=self.argv(0)[3:] if python else self.command[1:],
            cases=[],
            complete=False,
            exit=None,
            build=build,
            log=str((self.slot / "output.log").relative_to(run.folder)),
        )
        if self.exact:
            self.row["planned"] = self.planned
        self.row["profile"] = {key: env.get(key) for key in ("TEST_COST", "JVMCONTRACT_TEST_TIER")}

    def folder(self, part):
        return self.slot / f"part-{part + 1}" if part else self.slot

    def argv(self, part):
        if not self.python:
            return self.command
        return [self.command[0], str(Path(__file__).with_name("unittest_evidence.py")), str(self.folder(part) / "cases.json"), *self.command[3:]]

    def execute(self, part=0):
        """Run one part, and say whether it was the last to end."""
        start = time.monotonic()
        with self.lock:
            if self.row["start"] is None:
                self.row["start"] = start - self.run.begin
                self.slot.mkdir()
                save(self.slot / "attempt.json", self.row)
                if self.python and self.run.uses:
                    (self.slot / "uses").mkdir()
        self.folder(part).mkdir(exist_ok=True)
        code = None
        with (self.folder(part) / "output.log").open("wb") as out:
            try:
                # Only the selector for this attempt can leave tests out. The caller may itself be a quick run.
                child = {**os.environ, "ITL_TESTS_LEFT_OUT": "", "ITL_TESTS_ONLY": "", **self.env, **self.parts[part]}
                for name in ("CODEX_THREAD_ID", "CODEX_SESSION_ID", "CLAUDE_CODE_SESSION_ID", "CLAUDECODE",
                             "ANTIGRAVITY_AGENT", "ANTIGRAVITY_CONVERSATION_ID"):
                    child.pop(name, None)
                if self.python and self.run.uses:
                    path = filter(None, (str(TEST_USES), child.get("PYTHONPATH")))
                    child.update(ITL_TEST_USES=str(self.slot / "uses"), PYTHONPATH=os.pathsep.join(path))
                    child.pop("ITL_TEST_CASE", None)  # of a run around this one, which keeps records of its own
                code = subprocess.run(self.argv(part), env=child, cwd=self.cwd, stdout=out, stderr=subprocess.STDOUT).returncode
            except OSError as e:
                out.write(str(e).encode(errors="replace"))
        with self.lock:
            self.ended[part] = start, time.monotonic(), code
            return None not in self.ended

    def end(self):
        """The record of all parts together, and what they printed."""
        row, run = self.row, self.run
        starts, ends, codes = zip(*self.ended)
        row["exit"] = code = None if None in codes else min(codes) if min(codes) < 0 else max(codes)
        row["command"] = list(map(str, self.argv(0)))
        row["cwd"] = str(self.cwd)
        row["termination"] = {"signal": -code} if code is not None and code < 0 else {"exit": code}
        row["start"], row["seconds"] = min(starts) - run.begin, max(ends) - min(starts)
        if self.python:
            wrote = [python_result(self.folder(part)) for part in range(len(self.parts))]
            finished = [doc for doc in wrote if "setup" in doc]
            row.update(cases=[case for doc in wrote for case in doc["cases"]], complete=all(doc["complete"] for doc in wrote))
            if finished:
                errors = [error for doc in finished for error in doc["fixtureErrors"]]
                row["fixtureErrors"] = [error for n, error in enumerate(errors) if error not in errors[:n]]
            if len(finished) == len(wrote):
                row["setup"] = {of: max(doc["setup"].get(of, 0) for doc in wrote) for doc in wrote for of in doc["setup"]}
                row["leftOut"] = bool(self.env.get("ITL_TESTS_LEFT_OUT") or self.env.get("ITL_TESTS_ONLY"))
            if plans := [doc["planned"] for doc in wrote if "planned" in doc]:
                row["planned"] = [name for plan in plans for name in plan]
                row["unexecuted"] = list((Counter(row["planned"]) - Counter(c["name"] for c in row["cases"])).elements())
                if row["unexecuted"]:
                    row["complete"] = False
        output = self.printed()
        if not self.python and not self.build:
            row["cases"], row["complete"] = rust_result(output)
        if self.planned is not None:
            actual = Counter(c["name"] for c in row["cases"])
            row["planned"] = self.planned
            row["unexecuted"] = list((Counter(self.planned) - actual).elements())
            row["complete"] = row["complete"] and Counter(self.planned) == actual
        if self.exact and any(c["status"] == "skipped" for c in row["cases"]):
            row["complete"] = False
        row["order"] = [c["name"] for c in row["cases"]]
        row["orderKind"] = "observed completion"
        row.update(counts(row["cases"]))
        if row.get("fixtureErrors"):
            row["errors"] += len(row["fixtureErrors"])
        if row["exit"] != 0 or not row["complete"] and not self.build:
            names = sorted(failure_names(row))
            row["failureKind"] = (
                "signal"
                if (row["exit"] or 0) < 0
                else "timeout"
                if row["exit"] == 124
                else "test-error"
                if row["errors"]
                else "assertion"
                if names and row["complete"]
                else "incomplete"
            )
            cause = next(
                (
                    line
                    for line in reversed(output.splitlines())
                    if re.match(r"(\w*Error|\w*Exception):|assertion .*failed", line)
                ),
                "",
            )
            row["signature"] = hashlib.sha256(
                json.dumps([row["target"], names, row["failureKind"], re.sub(r"0x[0-9a-f]+", "ADDR", cause)]).encode()
            ).hexdigest()[:16]
        run.rows.append(row)
        save(self.slot / "attempt.json", row)
        return row, output

    def printed(self):
        """What the process printed. For parts, one log with all of them, which ends as unittest ends its own."""
        logs = [(self.folder(part) / "output.log").read_text(errors="replace") for part in range(len(self.parts))]
        if len(logs) == 1:
            return logs[0]
        row, by = self.row, counts(self.row["cases"])
        row["parts"] = len(logs)
        said = {"failures": by["failed"], "errors": by["errors"] + len(row.get("fixtureErrors", ())), "skipped": by["skipped"]}
        notes = ", ".join(f"{what}={n}" for what, n in said.items() if n)
        text = "".join(f"=== part {n} of {len(logs)}\n{log.rstrip()}\n\n" for n, log in enumerate(logs, 1))
        text += (f"=== all {len(logs)} parts, side by side\nRan {len(row['cases'])} tests in {row['seconds']:.3f}s\n\n"
                 + ("OK" if row["exit"] == 0 else "FAILED") + (f" ({notes})" if notes else "") + "\n")
        (self.slot / "output.log").write_text(text)
        return text


def python_result(folder):
    """What a process of a test file noted, also if it was killed."""
    try:
        data = json.loads((folder / "cases.json").read_bytes())
        found = {key: data[key] for key in ("cases", "fixtureErrors", "setup")}
        found["complete"] = not found["fixtureErrors"]
    except (OSError, ValueError, KeyError, TypeError):
        found = {"cases": [], "complete": False}
        events = folder / "events.jsonl"
        if events.is_file():
            for line in events.read_text(errors="replace").splitlines():
                try:
                    event = json.loads(line)
                except ValueError:
                    break
                if "end" in event:
                    found["cases"].append(event["end"])
    if (folder / "plan.json").is_file():
        try:
            found["planned"] = list(json.loads((folder / "plan.json").read_bytes()))
        except (ValueError, TypeError):
            found["complete"] = False
    return found


def suite(target, row, state, first=None):
    result = dict(target=target, state=state, **{k: row[k] for k in ("executed", "skipped", "failed", "errors")})
    if first:
        result["firstFailure"] = {
            "names": sorted(failure_names(first)),
            **{k: first[k] for k in ("log", "exit", "executed", "failed", "errors", "skipped")},
        }
    return result


def reports():
    for f in sorted(home().glob("*/run.json")):
        yield json.loads(f.read_bytes()), f.parent


def percentiles(values):
    ordered = sorted(values)
    return {
        name: round(ordered[math.ceil(len(ordered) * q) - 1], 3) if ordered else None
        for name, q in (("p50", 0.5), ("p95", 0.95))
    }


def exclusive_seconds(rows):
    """Time a single target was the only work running. Overlapping suite times cannot be added as wait."""
    events = []
    for row in rows:
        if "seconds" in row:
            events.extend(((row["start"], 1, row["target"]), (row["start"] + row["seconds"], -1, row["target"])))
    previous, active, result = 0, Counter(), Counter()
    for clock, delta, target in sorted(events):
        if len(active) == 1:
            result[next(iter(active))] += clock - previous
        active[target] += delta
        if active[target] == 0:
            del active[target]
        previous = clock
    return result


def report():
    groups = defaultdict(list)
    for run, folder in reports():
        config = json.dumps([run.get("host"), run["workers"], run.get("limits")], sort_keys=True)
        groups[(run.get("context", "command"), run["scope"], run["workload"], config)].append((run, folder))
    for (context, scope, workload, config), runs in sorted(groups.items()):
        totals = Counter()
        waits = []
        signatures = Counter()
        suites = Counter()
        exclusive = Counter()
        changes = defaultdict(set)
        for run, folder in runs:
            if "elapsedSeconds" in run:
                waits.append(run["elapsedSeconds"] + run["lockWaitSeconds"] + run.get("selectionSeconds", 0))
            totals["runs"] += 1
            totals["runsWithRetry"] += bool(run.get("retrySeconds"))
            totals["unresolvedRuns"] += run["result"] in ("incomplete", "failed/incomplete")
            for key in ("retrySeconds", "buildSeconds", "executionSeconds", "lockWaitSeconds"):
                totals[key] += round(run.get(key, 0), 3)
            attempts = [json.loads(path.read_bytes()) for path in folder.glob("*/attempt.json")]
            exclusive.update(exclusive_seconds(attempts))
            for row in attempts:
                if row["build"] or row["number"] != 1:
                    continue
                totals["firstExecutions"] += row.get("executed", 0)
                totals["firstCaseFailures"] += len(failure_names(row))
                totals["skipped"] += row.get("skipped", 0)
                totals["unexecutedCases"] += len(row.get("unexecuted", []))
                suites[row["target"]] += row.get("seconds", 0)
                if run["tree"]:
                    changes[row["target"]].add(run["tree"])
                if row.get("signature"):
                    failed_cases = [c for c in row["cases"] if c["status"] in ("error", "failed")]
                    if not failed_cases:
                        signatures[(row["target"], None, row["signature"], row["failureKind"])] += 1
                    for case in failed_cases:
                        for signature in set(case.get("signatures", [row["signature"]])):
                            signatures[(row["target"], case["name"], signature, row["failureKind"])] += 1
            for suite in run.get("suites", []):
                totals["unresolvedSuites"] += suite["state"] == "failed/incomplete"
                totals["unexecutedTargets"] += len(suite.get("unexecutedTargets", []))
                totals["recoveredCases"] += (
                    len(suite["firstFailure"]["names"])
                    if suite["state"] == "verified-retry"
                    else len(suite.get("recoveredCases", []))
                )
        print(
            json.dumps(
                dict(
                    context=context,
                    scope=scope,
                    workload=workload,
                    **totals,
                    waitSeconds=percentiles(waits),
                    failureRate=totals["firstCaseFailures"] / totals["firstExecutions"]
                    if totals["firstExecutions"]
                    else None,
                    selectedSuites=sorted(suites),
                    host=json.loads(config)[0],
                    resourceLimits=json.loads(config)[2],
                    byExclusiveMinutes=[
                        {
                            "target": name,
                            "minutes": round(secs / 60, 3),
                            "knownTrees": len(changes[name]),
                            "suiteSeconds": round(suites[name], 3),
                        }
                        for name, secs in exclusive.most_common()
                    ],
                    workerLimits=[
                        dict(t) for t in sorted({tuple(sorted(r["workers"].items())) for r, _ in runs}, key=str)
                    ],
                    peakTreeRssMiB=max((r.get("sampledPeakTreeRssMiB", 0) for r, _ in runs), default=0),
                )
            )
        )
        for (target, case, signature, kind), n in signatures.most_common():
            print(json.dumps(dict(target=target, case=case, signature=signature, kind=kind, occurrences=n)))
    # Gate decisions include covered runs that never invoked the suite. Older gates lack elapsed time.
    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "llm-traces/releases"
    gates = [json.loads(p.read_bytes()) for p in state.glob("*/gate/gate.json")]
    real = [g for g in gates if not g.get("skipped")]
    print(
        json.dumps(
            dict(
                scope="promotion-gate",
                runs=len(real),
                coveringReceiptHits=sum(bool(g.get("covering_run")) and not g.get("ran_here") for g in real),
                knownWaits=sum("waitSeconds" in g for g in real),
                waitSeconds=percentiles([g["waitSeconds"] for g in real if "waitSeconds" in g]),
            )
        )
    )


def pending(matches):
    folder = home() / "investigations"
    return [
        p.stem
        for p in folder.glob("*.json")
        if not (home() / p.stem / "investigated.json").exists() and matches(json.loads(p.read_bytes())["tree"])
    ]


def investigate(original, replay, reason):
    if not all(re.fullmatch("[0-9a-f]{32}", i) for i in (original, replay)) or not reason.strip() or original == replay:
        raise ValueError("name the original run, an independent clean replay, and what you investigated")
    issue = json.loads((home() / "investigations" / (original + ".json")).read_bytes())
    check = json.loads((home() / replay / "run.json").read_bytes())
    if (
        check.get("treeVerified") is not True
        or check["tree"] != issue["tree"]
        or check["result"] != "clean-pass"
        or check["started"] <= issue["started"]
        or check.get("seed") != issue.get("seed")
    ):
        raise ValueError("the replay must be a later clean pass on the original input tree")
    observed = defaultdict(set)
    for f in (home() / replay).glob("*/attempt.json"):
        r = json.loads(f.read_bytes())
        if r["complete"] and r["exit"] == 0:
            observed[r["target"], json.dumps(r.get("profile"), sort_keys=True)].update(
                c["name"] for c in r["cases"] if c["status"] == "passed"
            )
    for problem in issue["investigate"]:
        if (
            not problem["names"]
            or not set(problem["names"])
            <= observed[problem["target"], json.dumps(problem.get("profile"), sort_keys=True)]
        ):
            raise ValueError("the replay did not pass the original failed cases in their original target")
    save(home() / original / "investigated.json", dict(original=original, replay=replay, reason=reason.strip()))
