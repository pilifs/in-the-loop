#!/usr/bin/env python3
"""Rehearse producer loss and promotion using disposable jj, archive, CDN and Git installations."""
from __future__ import annotations

import argparse
import contextlib
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "lib/tools")]
import default_run
import promotion
import promotion_records
import sync
from test_writer_workflows import Outage
from writer_workspace import jj


def suite():
    tools = ("test_costs", "cost_observations", "run_evidence", "rust_test_run", "unittest_evidence", "default_run", "cost_tier")
    files = {"lib/tools/" + t + ".py": (ROOT / "lib/tools" / (t + ".py")).read_bytes() for t in tools}
    files.update({
        "jobs/immutable.py": (ROOT / "jobs/immutable.py").read_bytes(),
        ".gitignore": "llm-dlc/traces/*/logs/\nllm-dlc/loop-summaries/\n__pycache__/\n/lib/target/\n/lib/Cargo.lock\n",
        "lib/Cargo.toml": '[package]\nname="writer-rehearsal"\nversion="0.1.0"\nedition="2021"\n[profile.test-fast]\ninherits="dev"\n',
        "lib/src/lib.rs": '#[test]\nfn first_slice() { assert_eq!(include_str!("../../first.txt").trim(), "first"); }\n',
        "checks/test_slice.py": 'import unittest\nfrom pathlib import Path\nclass Slice(unittest.TestCase):\n'
                                '    def test_first(self):\n        self.assertEqual(Path("first.txt").read_text().strip(), "first")\n',
        "lib/tests/costs.json": json.dumps({"rust": [], "python": [{"file": "checks/test_slice.py",
                                            "name": "Slice.test_first", "tier": "unit", "cost": {}}]}),
    })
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
        with (mock.patch.object(promotion_records, "covering", real_covering),
              mock.patch.object(default_run, "records", lambda: real_records(records)),
              mock.patch.object(promotion, "run_default", return_value=1)):
            prior_main = fixture.remote_ref("main")
            code, out, err = fixture.run_release("--rev", first["after"])
            case.assertEqual(code, 1, out + err)
            case.assertEqual(fixture.remote_ref("main"), prior_main)
            case.assertIsNone(fixture.remote_tag(first["after"])[0])
            # Run the complete test inventory of the first cut in its own exact workspace. Cargo and Python both
            # execute assertions against files in that tree. The ordinary repository runner issues the receipt.
            checkout = run.root.parent / "tested"
            jj(run.root, "workspace", "add", "--name", "coverage", "-r", first["after"], str(checkout), snapshot=True)
            env = {**os.environ, "XDG_CACHE_HOME": str(records.parents[1]), "CARGO_TARGET_DIR": str(run.root.parent / "target"),
                   "CARGO_NET_OFFLINE": "true",
                   "ITL_TEST_RUNS": str(run.root.parent / "test-runs"), "PYTHONDONTWRITEBYTECODE": "1"}
            result = subprocess.run([sys.executable, "lib/tools/test_costs.py", "run"], cwd=checkout, env=env,
                                    capture_output=True, text=True, timeout=120)
            if result.returncode or not records.exists():
                raise ValueError("default run did not cover the rehearsal candidate: " + (result.stderr + result.stdout)[-1500:])
            receipt, = real_records(records)
            case.assertEqual(receipt["tree"], first["tree"])
            case.assertEqual(receipt["outcome"], "clean-pass")
            code, out, err = fixture.run_release("--rev", first["after"])
            case.assertEqual(code, 0, out + err)
        remote_main, remote_develop = fixture.remote_ref("main"), fixture.remote_ref("develop")
        tag_target, message = fixture.remote_tag(first["after"])
        case.assertEqual((remote_main, tag_target, remote_develop), (first["after"], first["after"], second["after"]))
        promoted = promotion.read_receipt(message)
        case.assertEqual(promoted["test"]["covering_run"]["tree"], first["tree"])
        public = []
        for record, before in cuts:
            binding, = record["evidence"]["bindings"]
            path = Path("raw-traces") / binding["session"] / (binding["sha256"] + ".jsonl.gz")
            public_path = fixture.cdn / path
            if record is first:
                served = gzip.decompress(public_path.read_bytes())
                case.assertEqual(served, before)
                case.assertEqual(hashlib.sha256(served).hexdigest(), binding["sha256"])
            else:
                case.assertFalse(public_path.exists())
            public.append({"commit": record["after"], "submission": record["submission"], "descriptor": record["descriptor"],
                           "binding": binding, "servedBytes": len(before) if public_path.exists() else None})
        source = os.environ.get("VERIFY_SOURCE_COMMIT") or subprocess.check_output(
            ["jj", "--ignore-working-copy", "log", "-r", "@-", "--no-graph", "-T", "commit_id"], cwd=ROOT, text=True)
        return {"schema": "itl-writer-rehearsal/v1", "source": source,
                "checkedBase": run.base, "beforeMain": prior_main, "main": remote_main, "develop": remote_develop,
                "tagTarget": tag_target, "missingGate": "blocked", "coveringTest": {k: receipt[k] for k in ("tree", "run", "tally", "outcome")},
                "cursor": indexed["cursor"], "cuts": public, "seconds": run.timings}
    finally:
        case.doCleanups()


def stock(base, head):
    """The existing release rehearsal needs the actual jj store and its ordinary custody receipts."""
    root = Path(os.environ.get("VERIFY_RUNNER_ROOT", ROOT))
    cmd = [sys.executable, "llm-dlc/tools/sync.py", "release", "rehearse", "--base", base, "--rev", head, "--keep"]
    result = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
    line = next((v.strip() for v in reversed(result.stdout.splitlines()) if v.strip().startswith("record: ")), None)
    if not line:
        raise RuntimeError("release rehearsal produced no receipt: " + (result.stderr or result.stdout)[-500:])
    record = json.loads(Path(line.removeprefix("record: ").split("; ", 1)[0]).read_bytes())
    return {k: record.get(k) for k in ("schema", "id", "result", "base", "commit", "checks", "reason", "timing_seconds")} | {
        "exit": result.returncode, "tools": record["stand_ins"]["tools"], "sourceOnDevelop": record["stand_ins"]["commit_is_on_the_remote_develop"]}


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--output", type=Path)
    args.add_argument("--stock", nargs=2, metavar=("BASE", "CANDIDATE"))
    options = args.parse_args()
    target = options.output
    receipt = stock(*options.stock) if options.stock else verify()
    result = json.dumps(receipt, sort_keys=True, indent=2) + "\n"
    if target:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(result)
    else:
        print(result, end="")
    return receipt.get("exit", 0)


if __name__ == "__main__":
    raise SystemExit(main())
