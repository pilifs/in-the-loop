"""The `sync.py check` command."""
from __future__ import annotations

from sync_interfaces import Services

from factory.base import layout
from measure import perf
from redactor import WORKSPACE_INFLATED, WORKSPACE_VERIFICATIONS
import redaction_rules
from pathlib import Path
import json
import subprocess
import sys

ALLOWED_ROOT_DIRS = frozenset({"briefs", "docs", "engine", "examples", "factory", "itl", "jobs", "lib", "llm-dlc", "loops", "replays", "verification"}) | layout.ROOTS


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


def own(services: Services, base: str) -> int:
    """What the commits after BASE bring, and nothing else: that each trace line's log is in its session's manifest, and
    those logs themselves. A run asks this at its end. The full check reads every session there ever was, which took 21 to 39
    minutes when five runs ended together (2026-12-23), and it found nothing wrong with the work of any of them.

    It keeps nothing in the shared caches: saving drops every entry the saver did not use, so that a look at one session
    would cost everybody else theirs."""
    from factory.base.refs import WriterError
    import promotion
    try:
        commits = services.repo.jj_commits(f"({base})..@- & ~empty()", must=True)
        start, = services.repo.jj_commits(base, must=True)
    except (RuntimeError, ValueError) as error:
        print(f"check --from {base}: {error}", file=sys.stderr)
        return 2
    errors, warnings, brought = [], stray_root_folders(services.repo.REPO), {}
    lines = [(commit, sid, sha) for commit in commits for sid, sha in services.repo.session_trailers(commit["description"]) if sha]
    manifests = {sid: services.traces.load_manifest(sid) for sid in sorted({sid for _, sid, _ in lines})}
    for commit, sid, sha in lines:
        if sha in manifests[sid].get("logs", {}):
            brought.setdefault(sid, set()).add(sha)
        else:
            errors.append(f"commit {commit['change_id'][:12]}: its log {sha[:12]} is not in the manifest of {sid}")
    then, _ = promotion.manifests_in(services, start["commit_id"], sorted(brought))
    mine = {commit["change_id"] for commit in commits}
    for sid, named in list(brought.items()):
        whole = manifests[sid]
        logs = (set(whole["logs"]) - set(then.get(sid, {}).get("logs", {}))) | named | {whole["log"]["sha256"]}
        brought[sid] = {**whole, "logs": {sha: row for sha, row in whole["logs"].items() if sha in logs},
                        "subagents": [row for row in whole.get("subagents", []) if row["log"]["sha256"] in logs],
                        "commits": [row for row in whole.get("commits", []) if row.get("change_id") in mine]}
    redact = services.state.Redactor()
    try:
        found = services.operations.check_sessions(brought, redact, False, rendered=False, bound=services, inputs_only=True)
    except WriterError as error:
        found = [str(error)], [], [], 0
    errors, warnings = errors + found[0], warnings + found[1]
    for kind, lines in (("note ", found[2]), ("warn ", warnings), ("ERROR", errors)):
        for line in lines:
            print(kind, line)
    logs = sum(len(manifest["logs"]) for manifest in brought.values())
    print(f"{len(commits)} commit(s) since {base[:12]}, {len(brought)} session(s) and {logs} log(s) of theirs: {len(errors)} error(s), "
          f"{len(warnings)} warning(s) for a person to judge. Nothing older was looked at")
    return 1 if errors else 0


def run(services: Services, args: list[str]=(), redact=None, notes_listed: bool=True) -> int:
    if "--from" in args:
        return own(services, args[args.index("--from") + 1])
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
        if not rendered:
            notes.append("the summaries, the metrics, the index and the overview are rendered at a promotion or by "
                         "`sync.py sync`, not at each commit: `check --rendered` compares them with the manifests and logs")
    with perf.phase("run records"):
        notes += services.traces.run_notes(redact)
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
