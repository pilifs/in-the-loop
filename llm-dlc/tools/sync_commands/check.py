"""The `sync.py check` command."""
from __future__ import annotations

from measure import perf
import redaction_rules


def run(args: list[str] = (), redact=None, notes_listed: bool = True, *, CheckCache, HOOK_GRACE, REPO, Redactor,
        ScanCache, _skipped, all_manifests, allowlist_problems, check_global_files, check_sessions, check_trailers,
        decision_problems, full_audit, hook_unsent, log, loops_warnings, open_escalations, proposed_sources,
        record_home_lines, record_scan_decisions, records_budget, reviewed_problems, run_notes, unbound_commits,
        unpublished_commits, verification_layout) -> int:
    remote, full, rendered = "--remote" in args, full_audit(args), "--rendered" in args
    redact, errors, notes, warnings = redact or Redactor(), [], [], []
    scans, checks = ScanCache(redact, trusted=not full), CheckCache(redact, trusted=not full)
    errors += reviewed_problems()
    found_errors, found_notes = allowlist_problems(redact)
    errors += found_errors + decision_problems()
    notes += found_notes  # a proposal waits for no one since policy 10: it asks for a value back, for readability
    manifests = all_manifests()
    with perf.phase("sessions"):
        found_errors, found_warnings, found_notes, left_out = check_sessions(manifests, redact, remote, scans, checks, rendered)
    scans.save()
    checks.save()
    try:  # what was made of each log not yet public, as a fact with its time (promotion.py): it authorizes nothing
        record_scan_decisions(scans.decided, scans.store.scanner[:16] if scans.store else scans.fingerprint[:16])
    except Exception as e:
        log(f"redaction decisions not recorded: {type(e).__name__}: {e}")
    errors += found_errors
    warnings += found_warnings
    notes += found_notes
    with perf.phase("trailers"):
        found_errors, found_notes = check_trailers(manifests, full)
        found_warnings, unbound_notes = unbound_commits()
    errors += found_errors
    warnings += found_warnings
    notes += found_notes + unbound_notes
    with perf.phase("global files"):
        errors += check_global_files(manifests, redact, rendered)
        warnings += loops_warnings()
        if not rendered:
            notes.append("the summaries, the metrics, the index and the overview are rendered at a promotion or by "
                         "`sync.py sync`, not at each commit: `check --rendered` compares them with the manifests and logs")
    with perf.phase("run records"):
        notes += run_notes(redact)
    if unsent := hook_unsent(older_than=HOOK_GRACE):
        # One warning and one command for them all: `sync.py langfuse` takes several sessions.
        since = ", ".join(f"{sid} since {when}" for sid, when in unsent)
        warnings.append(f"Langfuse may be missing turns of {len(unsent)} session(s) whose end-of-turn hook has not "
                        f"finished a send ({since}); with Langfuse up, run: python3 llm-dlc/tools/sync.py langfuse "
                        + " ".join(sid for sid, _ in unsent))
    warnings += open_escalations()
    with perf.phase("check: the queue's records"):
        found_errors, found_notes = record_home_lines()
    errors += found_errors
    notes += found_notes
    over, large = records_budget()
    errors += over
    warnings += large + unpublished_commits()
    with perf.phase("check: result receipts"):  # a new result whose receipt lists thousands of files (verification/layout.py)
        if (REPO / "verification").is_dir():
            warnings += verification_layout().heavy_receipts(REPO)
            notes += verification_layout().reviewed_heavy_receipts(REPO)
    with perf.phase("check: sources outside the list"):  # fetched with a warning, and proposed for the list (jobs/pipeline.py)
        for row in proposed_sources():
            warnings.append(f"source {row['folder']} is outside the sources this machine allows, and its jobs fetched from it "
                            f"({row['requests']} request(s), last {row['last']}; first {row['first']}): a person adds it with "
                            f"`python3 jobs/pipeline.py sources allow {row['folder']}`, or says why not")
    if redact.skipped:
        notes.append(f"left out as reviewed false positives: {_skipped(redact)}")
    if redaction_rules.RULES_HASH != redaction_rules.source_hash():
        notes.append("the redaction rules changed since their stamp, so every file was scanned; "
                     "run: python3 llm-dlc/tools/sync.py stamp")
    elif left_out:
        notes.append(f"{left_out} log(s) older than the rules' stamp of {redaction_rules.RULES_GENERATED} were not "
                     f"scanned: they count as checked, and any findings in them are not reported")
    for n in notes if notes_listed else ():
        print("note ", n)
    for w in warnings:
        print("warn ", w)
    for e in errors:
        print("ERROR", e)
    print(f"{len(manifests)} session(s): {len(errors)} error(s), {len(warnings)} warning(s) for a person to judge, "
          f"{len(notes)} note(s) needing no action{'' if notes_listed or not notes else ' (sync.py check lists them)'}")
    return 1 if errors else 0
