"""Run the small operations regression selection and reopen its historical and collected evidence."""
import json
import io
import hashlib
from contextlib import redirect_stdout
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TOOLS = ROOT / "llm-dlc/tools"
SELECTION = {
    "test_run_operations": ["Operations"],
    "test_forked_proving": ["OwnedPullRequests.test_a_waiting_pr_hands_the_fork_to_a_second_pr_then_continues_its_own_run"],
    "test_performance": ["WorkspaceBytes", "Checks.test_an_older_verifier_finishing_late_keeps_both_versions_warm",
                         "Fingerprints.test_two_running_scanners_keep_the_identity_they_loaded",
                         "PublicationGate.test_push_usage_precedes_every_external_effect",
                         "PublicationGate.test_what_a_push_publishes"],
    "test_detections": ["Store.test_a_result_is_kept_under_the_rules_that_made_it_though_the_files_changed_while_the_command_ran"],
    "test_review_preparation": ["ReviewPreparation"],
    "test_review": ["DecisionPaths.test_manifest_copy_and_commit_refusal_use_the_same_home_boundary"],
    "test_redact_by_default": ["Markers.test_configured_home_and_dashed_project_end_at_the_username"],
    "test_checkpoint": ["Checkpoint.test_home_paths_in_commit_and_repository_prose_pass_while_trace_files_require_redaction"],
    "test_agy": ["AgySafetyAndHooksTests.test_configured_guard_qualifies_private_state_and_reports_broken_setup"],
}


def output(args, cwd):
    run = subprocess.run(args, cwd=cwd, text=True, capture_output=True)
    if run.returncode:
        raise RuntimeError(f"{Path(str(args[0])).name} exited {run.returncode}\n{run.stderr[-2400:]}")
    return run.stdout


def json_run(script, *args):
    return json.loads(output([sys.executable, script, *args], ROOT))


def main():
    start = time.monotonic()
    count = 0
    for module, names in SELECTION.items():
        run = subprocess.run([sys.executable, "-m", "unittest", *(module + "." + n for n in names)],
                             cwd=TOOLS, text=True, capture_output=True)
        total = re.search(r"Ran (\d+) tests? in", run.stderr)
        if run.returncode or not total or "skipped=" in run.stderr:
            raise RuntimeError(run.stderr[-2400:])
        count += int(total[1])
    baseline = json.loads((HERE / "baseline.json").read_bytes())
    incidents = json_run(HERE / "incidents.py")
    assert incidents == json.loads((HERE / "incidents.json").read_bytes())
    waits = json_run(TOOLS / "test_run_operations.py", "--observations")
    sys.path.insert(0, str(TOOLS))
    import brief_queue
    import queue_state
    historical = baseline["jackson"]
    # Reopen the excerpt in a separate queue, even if the host journals have rotated.
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        log = root / queue_state.JOURNAL
        log.parent.mkdir(parents=True)
        case_name = historical["run"].removesuffix("-generate")
        excerpt = [{"action": kind, "time": facts["time"], "id": facts["event"],
                    **({"name": case_name} if kind == "brief" else {"name": historical["family"], "round": historical["round"]}),
                    **({"entry": case_name} if kind == "member" else {}),
                    **({"byOutcome": {"reported": historical["completedCases"]}} if kind == "settled" else {})}
                   for kind, facts in historical["journalEvents"].items()]
        log.write_text("".join(json.dumps(r) + "\n" for r in excerpt))
        with redirect_stdout(io.StringIO()) as out:
            assert brief_queue.main(["report", "--interventions", "--client-outcomes", str(HERE / "client-outcomes.json"),
                                     "--since", historical["caseWindow"][0], "--until", historical["caseWindow"][1]], root=root) == 0
        counts = json.loads(out.getvalue())
    assert counts["counts"] == baseline["jackson"]["counts"]
    assert counts["completedCases"] == counts["completedCasesWithIdentifiedClientTelemetry"] == 1
    proof = {}
    for case, file in (("junit", "junit-retry.json"), ("resilience", "resilience-derivation.json")):
        applied = json_run(HERE / "reviews.py", case)
        assert applied == json.loads((HERE / file).read_bytes()), case
        proof[case] = {k: applied[k] for k in ("job", "receiptSha256", "proofSubmissions", "proofExecutions")}
    comparison = json_run(HERE / "baseline.py", "--compare")
    assert comparison == json.loads((HERE / "receipt-comparison.json").read_bytes())
    search_path = HERE / "search-result.json"
    search_bytes = search_path.read_bytes()
    search = json.loads(search_bytes)
    ledger = json.loads((HERE / "search-jobs.json").read_bytes())
    search_digest = hashlib.sha256(search_bytes).hexdigest()
    assert search_digest == ledger["searchResultSha256"]
    collected_search = []
    for job in ledger["jobs"]:
        receipt = ROOT / job["result"]
        frozen = HERE / "search-receipts" / (job["job"] + ".json")
        data = frozen.read_bytes()
        if receipt.is_file():
            assert data == receipt.read_bytes(), job["job"]
        assert hashlib.sha256(data).hexdigest() == job["resultSha256"], job["job"]
        result = json.loads(data)
        assert (result["status"], result["sourceCommit"]) == (job["status"], job["source"])
        if result["status"] == "passed":
            collected_search.extend((item["sha256"], item["bytes"]) for item in result["outputs"]
                                    if item["path"] == search_path.relative_to(ROOT).as_posix())
    assert collected_search == [(search_digest, len(search_bytes))]
    assert (search["present"]["exit"], search["present"]["line"], search["present"]["homeEntries"]) == (0, "proof search ready", 0)
    assert (search["missing"]["missing"], search["missing"]["executedSteps"]) == ("rg", 0)
    expected = {"waitingPolls": 2, "falseWaitAlerts": 0, "firstBlockerAlerts": 1, "alertsAfterReopen": 0,
                "resolutionAlerts": 0, "newBlockerAlerts": 1, "presentationCases": 2,
                "proofSubmissions": 0, "proofExecutions": 0}
    observed = {key: waits[key] for key in expected if key in waits}
    observed["presentationCases"] = len(proof)
    for key in ("proofSubmissions", "proofExecutions"):
        observed[key] = sum(case[key] for case in proof.values())
    assert observed == expected
    if (ROOT / ".jj").exists():
        revision, change = output(["jj", "--ignore-working-copy", "log", "-r", "@-", "--no-graph",
                                   "-T", 'commit_id ++ " " ++ change_id'], ROOT).split()
        source = {"sourceRevision": revision, "sourceChange": change}
    else:
        revision = output(["git", "rev-parse", "HEAD"], ROOT).strip()
        source = {"sourceRevision": revision}
    source["sourceTree"] = output(["git", "rev-parse", revision + "^{tree}"], ROOT).strip()
    return {**source, "seconds": round(time.monotonic() - start, 3), "tests": count,
            "expectedCounts": expected, "observedCounts": observed,
            "watcher": waits, "handover": incidents["jackson"], "historicalCounts": counts["counts"],
            "completedCases": counts["completedCases"], "observableCases": counts["completedCasesWithIdentifiedClientTelemetry"],
            "receipts": {k: comparison[k] for k in ("receiptCount", "oldSelected", "passedSelected", "newSelected", "newPassedSelected")},
            "reviews": proof, "search": search}


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
