"""The `sync.py check` command."""
from __future__ import annotations


def run(sync, args: list[str] = (), redact=None, notes_listed: bool = True) -> int:
    """Everything published or about to be, checked. Logs already scanned with these rules and
    tools are not scanned again (ScanCache), and .gz bytes already verified are not decompressed
    again (CheckCache); --full does all of it again, trusting no earlier result. `commit` runs it
    with notes_listed off: the notes are only counted, since they need no action."""
    remote, full, rendered = "--remote" in args, sync.full_audit(args), "--rendered" in args
    redact, errors, notes, warnings = redact or sync.Redactor(), [], [], []
    scans, checks = sync.ScanCache(redact, trusted=not full), sync.CheckCache(redact, trusted=not full)
    errors += sync.reviewed_problems()
    found_errors, found_notes = sync.allowlist_problems(redact)
    errors += found_errors + sync.decision_problems()
    notes += found_notes  # a proposal waits for no one since policy 10: it asks for a value back, for readability
    manifests = sync.all_manifests()
    with sync.perf.phase("sessions"):
        found_errors, found_warnings, found_notes, left_out = sync.check_sessions(manifests, redact, remote, scans, checks, rendered)
    scans.save()
    checks.save()
    try:  # what was made of each log not yet public, as a fact with its time (promotion.py): it authorizes nothing
        import promotion
        promotion.record_decisions(sync, scans.decided, scans.store.scanner[:16] if scans.store else scans.fingerprint[:16])
    except Exception as e:
        sync.log(f"redaction decisions not recorded: {type(e).__name__}: {e}")
    errors += found_errors
    warnings += found_warnings
    notes += found_notes
    with sync.perf.phase("trailers"):
        found_errors, found_notes = sync.check_trailers(manifests, full)
        found_warnings, unbound_notes = sync.unbound_commits()
    errors += found_errors
    warnings += found_warnings
    notes += found_notes + unbound_notes
    with sync.perf.phase("global files"):
        errors += sync.check_global_files(manifests, redact, rendered)
        warnings += sync.loops_warnings()
        if not rendered:
            notes.append("the summaries, the metrics, the index and the overview are rendered at a promotion or by "
                         "`sync.py sync`, not at each commit: `check --rendered` compares them with the manifests and logs")
    with sync.perf.phase("run records"):
        notes += sync.run_notes(redact)
    if unsent := sync.hook_unsent(older_than=sync.HOOK_GRACE):
        # One warning and one command for them all: `sync.py langfuse` takes several sessions.
        since = ", ".join(f"{sid} since {when}" for sid, when in unsent)
        warnings.append(f"Langfuse may be missing turns of {len(unsent)} session(s) whose end-of-turn hook has not "
                        f"finished a send ({since}); with Langfuse up, run: python3 llm-dlc/tools/sync.py langfuse "
                        + " ".join(sid for sid, _ in unsent))
    import delegation
    warnings += delegation.open_escalations(sync)
    with sync.perf.phase("check: the queue's records"):
        found_errors, found_notes = sync.record_home_lines()
    errors += found_errors
    notes += found_notes
    over, large = sync.records_budget()
    errors += over
    warnings += large + sync.unpublished_commits()
    with sync.perf.phase("check: result receipts"):  # a new result whose receipt lists thousands of files (verification/layout.py)
        if (sync.REPO / "verification").is_dir():
            warnings += sync.verification_layout().heavy_receipts(sync.REPO)
            notes += sync.verification_layout().reviewed_heavy_receipts(sync.REPO)
    with sync.perf.phase("check: sources outside the list"):  # fetched with a warning, and proposed for the list (jobs/pipeline.py)
        for row in sync.proposed_sources():
            warnings.append(f"source {row['folder']} is outside the sources this machine allows, and its jobs fetched from it "
                            f"({row['requests']} request(s), last {row['last']}; first {row['first']}): a person adds it with "
                            f"`python3 jobs/pipeline.py sources allow {row['folder']}`, or says why not")
    if redact.skipped:
        notes.append(f"left out as reviewed false positives: {sync._skipped(redact)}")
    if sync.redaction_rules.RULES_HASH != sync.redaction_rules.source_hash():
        notes.append("the redaction rules changed since their stamp, so every file was scanned; "
                     "run: python3 llm-dlc/tools/sync.py stamp")
    elif left_out:
        notes.append(f"{left_out} log(s) older than the rules' stamp of {sync.redaction_rules.RULES_GENERATED} were not "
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
