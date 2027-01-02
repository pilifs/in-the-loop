#!/usr/bin/env python3
"""Rehearse producer loss and promotion using disposable jj, archive, CDN and Git installations."""

from __future__ import annotations

import argparse
import contextlib
import gzip
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "lib/tools")]
import default_run
import promotion
import promotion_records
from factory import copies
from factory.older import sync
from test_writer_workflows import Outage
from factory.landing.writer_workspace import jj
from build.libs.area_map import MOVED


WRITER_ENTRY = "llm-dlc/tools/sync.py"


def suite():
    tools = (
        "test_costs",
        "cost_observations",
        "quick_tests",
        "replay",
        "run_evidence",
        "rust_test_run",
        "javac_cache",
        "unittest_evidence",
        "default_run",
        "cost_tier",
    )
    # A name above is a start: a tool that the runner loads first, or one that a function imports later. What loads with them comes along.
    starts = (*(f"lib/tools/{name}.py" for name in tools), "jobs/factory/__init__.py")
    sources = (*copies.needed(ROOT, starts, ("lib/tools", "build/checks", "jobs", "llm-dlc/tools")),
               *(f"build/checks/test_guards/{path.name}" for path in (ROOT / "build/checks/test_guards").iterdir() if path.is_file()))
    files = {name: ROOT / name for name in sources}
    files.update(
        {
            ".gitignore": "llm-dlc/traces/*/logs/\nllm-dlc/loop-summaries/\n__pycache__/\n/lib/target/\n/lib/Cargo.lock\n",
            "lib/Cargo.toml": '[package]\nname="writer-rehearsal"\nversion="0.1.0"\nedition="2021"\n[profile.test-fast]\ninherits="dev"\n',
            "lib/src/lib.rs": '#[test]\nfn first_slice() { assert_eq!(include_str!("../../first.txt").trim(), "first"); }\n',
            "checks/test_slice.py": "import unittest\nfrom pathlib import Path\nclass Slice(unittest.TestCase):\n"
            '    def test_first(self):\n        self.assertEqual(Path("first.txt").read_text().strip(), "first")\n',
            "lib/tests/costs.json": json.dumps(
                {
                    "rust": [],
                    "python": [
                        {"file": "checks/test_slice.py", "name": "Slice.test_first", "tier": "unit", "cost": {}}
                    ],
                }
            ),
        }
    )
    return files


def verify():
    case = unittest.TestCase()
    real_covering, real_records = promotion_records.covering, default_run.records
    try:
        run = Outage(case, baseline_files=suite())
        fixture = run.fixture
        cuts = run.land_two()
        first, second = (r for r, _ in cuts)
        records = run.root.parent / "coverage-cache" / "in-the-loop" / "default-runs.jsonl"
        with run.authority.ledger() as ledger:
            indexed = run.authority.reconcile(ledger)
            case.assertEqual(run.authority.reconcile(ledger)["indexed"], 0)
        with (
            mock.patch.object(promotion_records, "covering", real_covering),
            mock.patch.object(default_run, "records", lambda: real_records(records)),
            mock.patch.object(promotion, "run_default", return_value=1),
        ):
            prior_main = fixture.remote_ref("main")
            code, out, err = run.stage("missing-covering-test", lambda: fixture.run_release("--rev", first["after"]))
            case.assertEqual(code, 1, out + err)
            case.assertEqual(fixture.remote_ref("main"), prior_main)
            case.assertIsNone(fixture.remote_tag(first["after"])[0])
            # Run the complete test inventory of the first cut in its own exact workspace. Cargo and Python both
            # execute assertions against files in that tree. The ordinary repository runner issues the receipt.
            checkout = run.root.parent / "tested"
            jj(run.root, "workspace", "add", "--name", "coverage", "-r", first["after"], str(checkout), snapshot=True)
            env = {
                **os.environ,
                "XDG_CACHE_HOME": str(records.parents[1]),
                "CARGO_TARGET_DIR": str(run.root.parent / "target"),
                "CARGO_NET_OFFLINE": "true",
                "ITL_TEST_RUNS": str(run.root.parent / "test-runs"),
                "PYTHONDONTWRITEBYTECODE": "1",
            }
            result = subprocess.run(
                [sys.executable, "lib/tools/test_costs.py", "run"],
                cwd=checkout,
                env=env,
                capture_output=True,
                text=True,
                timeout=120,
            )
            if result.returncode or not records.exists():
                raise ValueError(
                    "default run did not cover the rehearsal candidate: " + (result.stderr + result.stdout)[-1500:]
                )
            (receipt,) = real_records(records)
            case.assertEqual(receipt["tree"], first["tree"])
            case.assertEqual(receipt["outcome"], "clean-pass")
            code, out, err = run.stage("authorized-promotion", lambda: fixture.run_release("--rev", first["after"]))
            case.assertEqual(code, 0, out + err)
        remote_main, remote_develop = fixture.remote_ref("main"), fixture.remote_ref("develop")
        tag_target, message = fixture.remote_tag(first["after"])
        case.assertEqual((remote_main, tag_target, remote_develop), (first["after"], first["after"], second["after"]))
        promoted = promotion.read_receipt(message)
        case.assertEqual(promoted["test"]["covering_run"]["tree"], first["tree"])
        public = []
        for record, before in cuts:
            from capture_store import CaptureStore

            (binding,) = record["evidence"]["bindings"]
            local = json.loads((CaptureStore().stream(binding["stream"]) / "state.json").read_bytes())
            path = Path("raw-traces") / binding["session"] / (binding["sha256"] + ".jsonl.gz")
            public_path = fixture.cdn / path
            if record is first:
                served = gzip.decompress(public_path.read_bytes())
                case.assertEqual(served, before)
                case.assertEqual(hashlib.sha256(served).hexdigest(), binding["sha256"])
            else:
                case.assertFalse(public_path.exists())
            public.append(
                {
                    "commit": record["after"],
                    "submission": record["submission"],
                    "descriptor": record["descriptor"],
                    "binding": binding,
                    "servedBytes": len(before) if public_path.exists() else None,
                    "capture": {
                        k: local[k]
                        for k in ("safeAt", "sealedAt", "recordsRedacted", "bytesHashed", "pendingSourceBytes")
                    },
                }
            )
        source = os.environ.get("VERIFY_SOURCE_COMMIT") or subprocess.check_output(
            ["jj", "--ignore-working-copy", "log", "-r", "@-", "--no-graph", "-T", "commit_id"], cwd=ROOT, text=True
        )
        return {
            "schema": "itl-writer-rehearsal/v1",
            "source": source,
            "checkedBase": run.base,
            "beforeMain": prior_main,
            "main": remote_main,
            "develop": remote_develop,
            "tagTarget": tag_target,
            "missingGate": "blocked",
            "coveringTest": {k: receipt[k] for k in ("tree", "run", "tally", "outcome")},
            "cursor": indexed["cursor"],
            "cuts": public,
            "seconds": run.timings,
        }
    finally:
        case.doCleanups()


WRITER_TOOLS = ("factory/older/sync.py", *(f"factory/landing/{name}.py" for name in (
    "writer_publication", "rehearsal", "writer_effects", "writer_ledger")), *(f"llm-dlc/tools/{name}.py" for name in (
    "release_delivery", "promotion", "promotion_records", "redactor", "redaction_rules", "checkpoint")),
    *(f"build/publication/archive/{name}.py" for name in (
        "served_logs", "trace_store", "trace_uploader", "artifacts", "capture_store", "transfer_budget")))


def check_writer(root, revision, *, starting=False):
    """Compare the job's immutable source with the installed tools and the clone's actual revision."""
    source = os.environ.get("VERIFY_SOURCE_COMMIT")
    if not re.fullmatch("[0-9a-f]{40}", revision) or (source and not re.fullmatch("[0-9a-f]{40}", source)):
        raise RuntimeError("the rehearsal needs one committed writer revision")
    names = [WRITER_ENTRY, *WRITER_TOOLS]
    for relative in names:
        expected = (subprocess.check_output(["git", "show", source + ":" + relative], cwd=root)
                    if source else (ROOT / relative).read_bytes())
        tested = subprocess.check_output(["git", "show", revision + ":" + relative], cwd=root)
        if tested != expected or (starting and (root / relative).read_bytes() != expected):
            raise RuntimeError(f"rehearsal writer differs from job source in {relative} at {revision[:12]}")
        # A tool that has moved leaves a short file under its old name. Compare the code behind it as well.
        if (moved := MOVED.search(expected[:200].decode(errors="replace"))) and moved[1] + ".py" not in names:
            names.append(moved[1] + ".py")


def progress(line):
    """Forward counts and timings to the job log without repeating the promotion review."""
    if re.fullmatch(r"rehearsal progress (seeding|verifying) \d+/\d+", line):
        print(line, file=sys.stderr, flush=True)
    elif line.startswith("| {"):
        try:
            row = json.loads(line[2:])
        except ValueError:
            return
        fields = ("verified", "total", "expandedBytes", "remainingBytes", "retries", "expandedBytesPerSecond", "etaSeconds")
        if all(k in row and (row[k] is None or isinstance(row[k], (int, float))) for k in fields):
            print(json.dumps({k: row[k] for k in fields}), file=sys.stderr, flush=True)


def stock(base, head, initialized=False):
    """The existing release rehearsal needs the actual jj store and its ordinary custody receipts."""
    root = Path(os.environ.get("VERIFY_RUNNER_ROOT", ROOT))
    cmd = [sys.executable, "-u", WRITER_ENTRY, "release", "rehearse", "--base", base, "--rev", head]
    if initialized:
        check_writer(root, jj(root, "log", "-r", "@-", "--no-graph", "-T", 'commit_id ++ "\n"'), starting=True)
    else:
        cmd.append("--keep")
    # The pipeline limits CPU time. Affinity may still include every CPU on the host.
    workers = max(1, int(float(os.environ.get("VERIFY_CPUS") or 2)))
    env = dict(os.environ, LLM_TRACES_PROCESSES=str(workers))
    receipt, continuation = None, False
    with subprocess.Popen(cmd, cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, errors="replace") as result:
        for line in iter(lambda: result.stdout.readline(8192), ""):
            was_continuation, continuation = continuation, not line.endswith("\n")
            if was_continuation or continuation:
                continue
            line = line.strip()
            if line.startswith("record: "):
                candidate = root / line.removeprefix("record: ").split("; ", 1)[0]
                if candidate.resolve().parent == (sync.STATE / "rehearsals").resolve():
                    receipt = candidate
            else:
                progress(line)
    if not receipt:
        raise RuntimeError(f"release rehearsal ended without a receipt (exit {result.returncode})")
    record = json.loads(receipt.read_bytes())
    if initialized and result.returncode == 0:
        if (not record["stand_ins"].get("initialized_writer") or record["result"] != "promoted on the stand-ins" or not record["checks"]
                or not all(record["checks"].values()) or record["work"]["to_publish"] != record["seeded"]["pending"]
                or record["commit"] != head or record["base"] != base):
            raise RuntimeError("rehearsal did not cover the requested initialized promotion")
        check_writer(root, record["stand_ins"]["tools"])
    return {
        k: record.get(k) for k in ("schema", "id", "base", "commit", "checks", "timing_seconds")
    } | {
        "result": record["result"] if result.returncode == 0 else "failed, see the local rehearsal record",
        "exit": result.returncode,
        "tools": record["stand_ins"]["tools"],
        "sourceOnDevelop": record["stand_ins"]["commit_is_on_the_remote_develop"],
        "work": record.get("work"),
    }


def historical_reviews():
    import project_pr
    import project_review
    import review_preparation
    import writer_reviews

    legacy_path = ROOT / "verification/experiments/run-operations-recovery/reviews.py"
    spec = importlib.util.spec_from_file_location("operation_review_inputs", legacy_path)
    inputs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(inputs)
    inputs.ROOT = Path(os.environ.get("VERIFY_RUNNER_ROOT", ROOT))
    results = {}
    for sample in ("junit", "resilience"):
        test = unittest.TestCase()
        try:
            import project_evidence

            with (
                tempfile.TemporaryDirectory(prefix="proof-review-writer-") as tmp,
                mock.patch.object(project_evidence.job_setup, "ROOT", inputs.ROOT),
            ):
                source = Path(tmp) / "source"
                pair, case, job, raw, view = inputs.original(sample, source)
                rel = case.relative_to(source)
                files = {
                    str(p.relative_to(source)): p.read_bytes()
                    for p in case.rglob("*")
                    if p.is_file() and not p.is_symlink()
                }
                batch = Path("verification/batches") / (pair["entry"] + "-proof.json")
                files[str(batch)] = (source / batch).read_bytes()
                docs = [pair, inputs.load(case / "plan.json"), inputs.load(case / "handoff.json")]
                for p in set(review_preparation.input_paths(docs)):
                    if (source / p).is_file():
                        files[str(p)] = (source / p).read_bytes()
                files[str(raw.directory / "result.json")] = raw.raw
                for path in raw.outputs:
                    if path.startswith(str(rel / "runs" / job) + "/"):
                        files[str(raw.directory / "outputs" / path)] = raw.output(path)
                host = Outage(test, baseline_files=files, checkpoint_baseline=False)
                home = host.authority
                with mock.patch.object(project_review, "render", side_effect=RuntimeError("retained renderer failure")):
                    try:
                        project_review.publish(host.root, pair, view)
                    except project_pr.Problem:
                        pass
                    else:
                        raise AssertionError("injected failure installed a review")
                initial = home.ref("refs/itl/writer/v1/line")
                try:
                    review = project_review.publish(host.root, pair, view)
                except project_pr.Problem as error:
                    if sample != "resilience" or "successful attempts disagree" not in str(error):
                        raise
                    test.assertEqual(home.ref("refs/itl/writer/v1/line"), initial)
                    path = Path(tmp) / "derived"
                    path.mkdir()
                    derived = inputs.resilience(path)
                    results[sample] = {
                        "job": job,
                        "originalReceipt": hashlib.sha256(raw.raw).hexdigest(),
                        "previousGeneration": initial,
                        "conflictingRows": "refused",
                        "derivation": derived["derivation"],
                        "correctedPublisher": derived["historicalPositiveControl"],
                    }
                else:
                    test.assertEqual(sample, "junit")
                    test.assertEqual(review["attempts"][0]["receiptSha256"], hashlib.sha256(raw.raw).hexdigest())
                    test.assertIsInstance(review["priorWork"], dict)
                    cmd = writer_reviews.register(home, pair, view)
                    test.assertEqual(cmd["state"], "completed")
                    results[sample] = {
                        "job": job,
                        "originalReceipt": hashlib.sha256(raw.raw).hexdigest(),
                        "revision": cmd["answer"]["revision"],
                        "input": cmd["answer"]["input"],
                        "preparedFiles": len(cmd["answer"]["files"]),
                    }
        finally:
            test.doCleanups()
    return {"schema": "itl-writer-review-rehearsal/v1", "cases": results, "replacementProofJobs": 0}


def operations():
    import operation_events
    from factory.briefs import writer_attention

    prior = ROOT / "verification/experiments/run-operations-recovery"
    history = json.loads((prior / "baseline.json").read_bytes())["jackson"]
    client = json.loads((prior / "client-outcomes.json").read_bytes())
    case = client["case"]
    journal = [
        {
            "action": kind,
            "time": row["time"],
            "id": row["event"],
            **({"name": case} if kind == "brief" else {"name": history["family"], "round": history["round"]}),
            **({"entry": case} if kind == "member" else {}),
            **({"byOutcome": {"reported": history["completedCases"]}} if kind == "settled" else {}),
        }
        for kind, row in history["journalEvents"].items()
    ]
    expected = operation_events.report(journal, [client], *history["caseWindow"])
    assert expected["counts"] == history["counts"]
    test = unittest.TestCase()
    try:
        host = Outage(test)
        for _ in range(2):
            writer_attention.record_interventions(host.authority, expected)
        with host.authority.ledger() as ledger:
            before = ledger.status()
            ledger.rebuild()
            assert ledger.status() == before
        actual = writer_attention.recalled(host.authority, *history["caseWindow"])
        for field in ("counts", "window", "events", "completedCases", "completedCasesWithIdentifiedClientTelemetry"):
            assert actual[field] == expected[field], field
        assert actual["completedCases"] == actual["completedCasesWithIdentifiedClientTelemetry"] == 1
        return {
            "counts": actual["counts"],
            "completed": 1,
            "observable": 1,
            "manualHandoversPerCompletedCase": 1,
            "outsideWindow": "unknown",
            "rebuildExternalActions": 0,
        }
    finally:
        test.doCleanups()


def faults():
    names = [
        "test_commit_writer",
        "test_capture_store",
        "test_writer_workflows",
        "test_writer_publication",
        "test_writer_review",
        "test_writer_runs",
        "test_writer_recovery",
        "test_writer_cutover",
    ]
    harness = unittest.defaultTestLoader.loadTestsFromNames(names)
    original = harness.countTestCases()
    output = io.StringIO()
    start = time.perf_counter()
    with contextlib.redirect_stdout(io.StringIO()):
        result = unittest.TextTestRunner(stream=output, verbosity=1).run(harness)
    if not result.wasSuccessful() or result.skipped or result.testsRun != original:
        raise RuntimeError(output.getvalue()[-3500:])
    elapsed = time.perf_counter() - start
    from test_writer_publication import Transfers

    control = Transfers("test_scoped_policy_correction_publishes_its_own_content_address")
    try:
        control.test_scoped_policy_correction_publishes_its_own_content_address()
        correction = control.observation
    finally:
        control.doCleanups()
    return {"tests": original, "seconds": round(elapsed, 3), "operations": operations(), "correction": correction}


def shadow(base, head):
    from factory.landing import writer_shadow
    from test_promotion_records import paths

    root = Path(os.environ.get("VERIFY_RUNNER_ROOT", ROOT))
    with contextlib.ExitStack() as stack:
        for name, value in paths(root).items():
            stack.enter_context(mock.patch.object(sync, name, value))
        from factory.briefs import queue_state

        return writer_shadow.inventory(sync.services(), head, base, queue_root=queue_state.watcher_root(root))


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--output", type=Path)
    args.add_argument("--stock", nargs=2, metavar=("BASE", "CANDIDATE"))
    args.add_argument("--initialized", action="store_true", help="require the job's writer and discard disposable copies")
    args.add_argument("--reviews", action="store_true")
    args.add_argument(
        "--all", action="store_true", help="run the fault, operations, outage and historical review exercises"
    )
    args.add_argument("--shadow", nargs=2, metavar=("BASE", "REV"))
    options = args.parse_args()
    target = options.output
    if options.stock:
        receipt = stock(*options.stock, initialized=options.initialized)
    elif options.shadow:
        receipt = shadow(*options.shadow)
    elif options.all:
        receipt = {
            "schema": "itl-writer-functional/v1",
            "faults": faults(),
            "outage": verify(),
            "reviews": historical_reviews(),
        }
    elif options.reviews:
        receipt = historical_reviews()
    else:
        receipt = verify()
    result = json.dumps(receipt, sort_keys=True, indent=2) + "\n"
    if target:
        target.parent.mkdir(parents=True, exist_ok=True)
        if options.initialized:
            with target.open("x") as out:
                out.write(result)
        else:
            target.write_text(result)
    else:
        print(result, end="")
    return receipt.get("exit", 0)


if __name__ == "__main__":
    raise SystemExit(main())
