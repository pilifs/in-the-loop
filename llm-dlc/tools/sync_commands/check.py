"""The `sync.py check` command."""
from __future__ import annotations

from sync_interfaces import Services

from measure import perf
from redactor import WORKSPACE_INFLATED, WORKSPACE_VERIFICATIONS
import redaction_rules
from pathlib import Path
import json
import subprocess

ALLOWED_ROOT_DIRS = frozenset({"briefs", "docs", "engine", "examples", "itl", "jobs", "lib", "llm-dlc", "loops", "verification"})


def stray_root_folders(repo: Path) -> list[str]:
    """Warn on unignored non-dot top-level directories outside the repository's declared layout (VF-125)."""
    if not repo.is_dir():
        return []
    candidates = sorted(p.name for p in repo.iterdir()
                        if p.is_dir() and not p.name.startswith(".") and p.name not in ALLOWED_ROOT_DIRS)
    if not candidates:
        return []
    ignored: set[str] = set()
    if (repo / ".git").exists():
        proc = subprocess.run(["git", "-C", str(repo), "check-ignore", "--stdin"],
                              input="\n".join(f"{name}/" for name in candidates) + "\n",
                              text=True, capture_output=True)
        if proc.returncode in (0, 1):
            ignored = {line.rstrip("/") for line in proc.stdout.splitlines() if line.strip()}
    allowed = ", ".join(sorted(ALLOWED_ROOT_DIRS))
    return [f"unexpected top-level directory `{name}/`: the repository root holds only {allowed} "
            f"(keep job or campaign outputs under `verification/` and scratch outside the checkout; VF-125)"
            for name in candidates if name not in ignored]


def run(services: Services, args: list[str]=(), redact=None, notes_listed: bool=True) -> int:
    if "--trace-inputs" in args and "--json" in args:
        at = "@-"
        if "--at" in args:
            idx = args.index("--at")
            if idx + 1 < len(args):
                at = args[idx + 1]
        tip, = services.repo.jj_commits(at, must=True)
        revision = tip["commit_id"]
        view = services.traces.session_files(revision)
        manifests = view.manifests(services.traces.with_publications)
        redact = redact or services.state.Redactor(at=revision)
        trusted = not services.state.full_audit(args)
        checks, scans = services.state.CheckCache(redact, trusted=trusted), services.state.ScanCache(redact, trusted=trusted)
        errors, warnings, _, _ = services.operations.check_sessions(manifests, redact, False, scans, checks, rendered=False, view=view, bound=services, inputs_only=True)
        bindings, _ = services.operations.check_trailers(manifests, full=not trusted, revision=revision, strict_elsewhere=True)
        checks.save()
        scans.save()
        problems = errors + bindings
        print(json.dumps({"revision": revision, "counts": {"sessions": len(manifests)}, "problems": problems,
                          "warnings": warnings, "counters": perf.counters}))
        return int(bool(problems))
    remote, full, rendered = "--remote" in args, services.state.full_audit(args), "--rendered" in args
    redact, errors, notes, warnings = redact or services.state.Redactor(), [], [], []
    scans, checks = services.state.ScanCache(redact, trusted=not full), services.state.CheckCache(redact, trusted=not full)
    errors += services.decisions.reviewed_problems()
    found_errors, found_notes = services.decisions.allowlist_problems(redact)
    errors += found_errors + services.decisions.decision_problems()
    notes += found_notes  # a proposal waits for no one since policy 10: it asks for a value back, for readability
    manifests = services.traces.all_manifests()
    with perf.phase("sessions"):
        found_errors, found_warnings, found_notes, left_out = services.operations.check_sessions(manifests, redact, remote, scans, checks, rendered, bound=services)
    scans.save()
    checks.save()
    try:  # what was made of each log not yet public, as a fact with its time (promotion.py): it authorizes nothing
        services.decisions.record_scan_decisions(scans.decided, scans.store.scanner[:16] if scans.store else scans.fingerprint[:16])
    except Exception as e:
        services.state.log(f"redaction decisions not recorded: {type(e).__name__}: {e}")
    errors += found_errors
    warnings += found_warnings
    notes += found_notes
    with perf.phase("trailers"):
        found_errors, found_notes = services.operations.check_trailers(manifests, full, strict_elsewhere=rendered or full)
        found_warnings, unbound_notes = services.repo.unbound_commits()
    errors += found_errors
    warnings += found_warnings
    notes += found_notes + unbound_notes
    with perf.phase("global files"):
        errors += services.operations.check_global_files(manifests, redact, rendered)
        warnings += services.traces.loops_warnings()
        if not rendered:
            notes.append("the summaries, the metrics, the index and the overview are rendered at a promotion or by "
                         "`sync.py sync`, not at each commit: `check --rendered` compares them with the manifests and logs")
    with perf.phase("run records"):
        notes += services.traces.run_notes(redact)
    if unsent := services.traces.hook_unsent(older_than=services.state.HOOK_GRACE):
        # One warning and one command for them all: `sync.py langfuse` takes several sessions.
        since = ", ".join(f"{sid} since {when}" for sid, when in unsent)
        warnings.append(f"Langfuse may be missing turns of {len(unsent)} session(s) whose end-of-turn hook has not "
                        f"finished a send ({since}); with Langfuse up, run: python3 llm-dlc/tools/sync.py langfuse "
                        + " ".join(sid for sid, _ in unsent))
    warnings += services.decisions.open_escalations()
    over, large = services.operations.records_budget()
    errors += over
    warnings += large + services.repo.unpublished_commits()
    with perf.phase("check: result receipts"):  # a new result whose receipt lists thousands of files (verification/layout.py)
        if (services.repo.REPO / "verification").is_dir():
            warnings += services.operations.verification_layout().heavy_receipts(services.repo.REPO)
            notes += services.operations.verification_layout().reviewed_heavy_receipts(services.repo.REPO)
    with perf.phase("check: root layout"):
        warnings += stray_root_folders(services.repo.REPO)
    with perf.phase("check: sources outside the list"):  # fetched with a warning, and proposed for the list (jobs/pipeline.py)
        for row in services.operations.proposed_sources():
            warnings.append(f"source {row['folder']} is outside the sources this machine allows, and its jobs fetched from it "
                            f"({row['requests']} request(s), last {row['last']}; first {row['first']}): a person adds it with "
                            f"`python3 jobs/pipeline.py sources allow {row['folder']}`, or says why not")
    if redact.skipped:
        notes.append(f"left out as reviewed false positives: {services.state.skipped(redact)}")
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
    byte_work = ""
    if not notes_listed:  # the post-commit summary covers both sealing and checking
        counters = ("archive snapshot byte verifications", WORKSPACE_VERIFICATIONS, WORKSPACE_INFLATED)
        byte_work = "".join(f", {counter}: {perf.counters[counter]}" for counter in counters)
    print(f"{len(manifests)} session(s): {len(errors)} error(s), {len(warnings)} warning(s) for a person to judge, "
          f"{len(notes)} note(s) needing no action{'' if notes_listed or not notes else ' (sync.py check lists them)'}{byte_work}")
    return 1 if errors else 0
