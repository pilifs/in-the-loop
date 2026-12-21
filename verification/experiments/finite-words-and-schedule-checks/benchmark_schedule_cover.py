#!/usr/bin/env python3
"""Fresh-process benchmark and parity suite for lib/python/schedule_cover.py.

Compares the baseline 700fee8a4912 tuple-prefix checker against the exact
prefix-sharing checker in lib/python/schedule_cover.py on the archived
Commons Pool #452 and JUnit #6261 schedule-cover-2 compressed records
(10 searches, 1,523 explored runs, 13 replays, 1,112,062 transitions),
plus negative controls on independent copies.
"""
from __future__ import annotations

import argparse
import copy
import gc
import gzip
import hashlib
import importlib.util
import json
import resource
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASELINE_PATH = HERE / "baseline_schedule_cover_700fee8a4912.py"
BASELINE_SHA256 = "cc573cffe5899b5fa477a4bc60d2a5d61c24d93217c813bc5b88592ff574d590"
CURRENT_PATH = ROOT / "lib/python/schedule_cover.py"

POOL_DIR = (
    ROOT
    / "verification/projects/apache/commons-pool/452"
    / "baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97"
    / "assessments/schedule-cover-2"
)
POOL_RUN = POOL_DIR / "runs/20261215-045612-14b-transfer-10-sche-t1-commons-pool-1d4dd80f/schedule-cover"

JUNIT_DIR = (
    ROOT
    / "verification/projects/junit-team/junit-framework/6261"
    / "12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940"
    / "assessments/schedule-cover-2"
)
JUNIT_RUN = JUNIT_DIR / "runs/20261215-045612-14b-transfer-10-sche-t6-junit-5a4234f2/schedule-cover"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def proc_status_kib() -> dict[str, int]:
    out: dict[str, int] = {}
    status = Path("/proc/self/status")
    if status.is_file():
        for line in status.read_text().splitlines():
            if line.startswith(("VmRSS:", "VmHWM:")):
                key, rest = line.split(":", 1)
                parts = rest.strip().split()
                if parts and parts[0].isdigit():
                    out[key] = int(parts[0])
    return out


def load_checker(mode: str):
    if mode == "old":
        if sha256_file(BASELINE_PATH) != BASELINE_SHA256:
            raise RuntimeError("baseline_schedule_cover_700fee8a4912.py digest mismatch")
        target = BASELINE_PATH
        name = "baseline_schedule_cover"
    elif mode == "new":
        target = CURRENT_PATH
        name = "current_schedule_cover"
    else:
        raise ValueError(f"unknown mode {mode!r}")
    spec = importlib.util.spec_from_file_location(name, target)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def archived_cases() -> list[dict]:
    cases: list[dict] = []
    for case_label, assess_dir, run_dir in (
        ("commons-pool-452", POOL_DIR, POOL_RUN),
        ("junit-6261", JUNIT_DIR, JUNIT_RUN),
    ):
        question = json.loads((assess_dir / "schedule-cover.json").read_text())
        for entry in question["claims"]:
            claim = entry["claim"]
            for side in ("parent", "fix"):
                if side not in entry["expected"]:
                    continue
                folder = run_dir / claim / side
                cases.append(
                    {
                        "id": f"{claim}/{side}",
                        "project": case_label,
                        "claim": claim,
                        "side": side,
                        "folder": str(folder.relative_to(ROOT)),
                        "allowed": entry["allowed"],
                        "expected": entry["expected"][side],
                        "additionalAllowed": (
                            entry["additionalParentCheck"]["allowed"]
                            if side == "parent" and "additionalParentCheck" in entry
                            else None
                        ),
                    }
                )
    return cases


def structural_counts(records: list[dict]) -> dict:
    explored = [r for r in records if "replayOf" not in r]
    replays = [r for r in records if "replayOf" in r]
    lengths = [len(r["choices"]) for r in explored]
    transitions = sum(lengths)
    slice_refs = sum(n * (n - 1) // 2 for n in lengths)
    sequences = sorted(r["choices"] for r in explored if r["choices"])
    distinct_prefixes = 0
    prefix_slots = 0
    prev: list[int] = []
    for seq in sequences:
        common = 0
        limit = min(len(prev), len(seq))
        while common < limit and prev[common] == seq[common]:
            common += 1
        # Every new suffix position k in range(common + 1, len(seq) + 1) adds one distinct prefix of length k.
        added = len(seq) - common
        if added > 0:
            distinct_prefixes += added
            # Sum of lengths (common + 1) .. len(seq)
            prefix_slots += added * (common + 1 + len(seq)) // 2
        prev = seq
    return {
        "exploredRuns": len(explored),
        "replays": len(replays),
        "transitions": transitions,
        "quadraticSliceRefs": slice_refs,
        "distinctNonemptyPrefixes": distinct_prefixes,
        "distinctPrefixPointerSlots": prefix_slots,
        "distinctPrefixPointerBytes8": prefix_slots * 8,
    }


def worker_single(mode: str, folder_rel: str, allowed: list[str], additional: list[str] | None) -> dict:
    checker = load_checker(mode)
    folder = ROOT / folder_rel
    receipt = json.loads((folder / "receipt.json").read_text())
    gz_path = folder / receipt["records"]["file"]
    if sha256_file(gz_path) != receipt["records"]["sha256"]:
        raise RuntimeError(f"compressed records digest mismatch at {gz_path}")
    t_load0 = time.monotonic()
    with gzip.open(gz_path, "rt") as handle:
        records = [json.loads(line) for line in handle]
    load_wall = time.monotonic() - t_load0
    gc.collect()
    before_mem = proc_status_kib()
    u0 = resource.getrusage(resource.RUSAGE_SELF)
    t0 = time.monotonic()
    summary = checker.verify(receipt, records, allowed=allowed)
    extra_summary = checker.verify(receipt, records, allowed=additional) if additional else None
    wall = time.monotonic() - t0
    u1 = resource.getrusage(resource.RUSAGE_SELF)
    after_mem = proc_status_kib()
    cpu = (u1.ru_utime - u0.ru_utime) + (u1.ru_stime - u0.ru_stime)
    rss_before = before_mem.get("VmRSS", 0)
    hwm_after = after_mem.get("VmHWM", u1.ru_maxrss)
    return {
        "mode": mode,
        "folder": folder_rel,
        "loadWallSeconds": round(load_wall, 6),
        "verifyWallSeconds": round(wall, 6),
        "verifyCpuSeconds": round(cpu, 6),
        "rssBeforeVerifyKiB": rss_before,
        "peakRssKiB": u1.ru_maxrss,
        "vmHwmKiB": hwm_after,
        "verifyHwmDeltaKiB": max(0, hwm_after - rss_before),
        "summary": summary,
        "additionalSummary": extra_summary,
    }


def worker_all(mode: str) -> dict:
    checker = load_checker(mode)
    cases = archived_cases()
    u0 = resource.getrusage(resource.RUSAGE_SELF)
    t0 = time.monotonic()
    verdicts = {}
    verify_cpu = 0.0
    verify_wall = 0.0
    for item in cases:
        folder = ROOT / item["folder"]
        receipt = json.loads((folder / "receipt.json").read_text())
        gz_path = folder / receipt["records"]["file"]
        if sha256_file(gz_path) != receipt["records"]["sha256"]:
            raise RuntimeError(f"digest mismatch at {gz_path}")
        with gzip.open(gz_path, "rt") as handle:
            records = [json.loads(line) for line in handle]
        ru_a = resource.getrusage(resource.RUSAGE_SELF)
        tw_a = time.monotonic()
        summary = checker.verify(receipt, records, allowed=item["allowed"])
        verify_wall += time.monotonic() - tw_a
        ru_b = resource.getrusage(resource.RUSAGE_SELF)
        verify_cpu += (ru_b.ru_utime - ru_a.ru_utime) + (ru_b.ru_stime - ru_a.ru_stime)
        verdicts[item["id"]] = summary["verdict"]
    total_wall = time.monotonic() - t0
    u1 = resource.getrusage(resource.RUSAGE_SELF)
    total_cpu = (u1.ru_utime - u0.ru_utime) + (u1.ru_stime - u0.ru_stime)
    return {
        "mode": mode,
        "totalWallSeconds": round(total_wall, 6),
        "totalCpuSeconds": round(total_cpu, 6),
        "verifyOnlyWallSeconds": round(verify_wall, 6),
        "verifyOnlyCpuSeconds": round(verify_cpu, 6),
        "peakRssKiB": u1.ru_maxrss,
        "verdicts": verdicts,
    }


def worker_controls(mode: str) -> dict:
    checker = load_checker(mode)
    # Load T1.12/fix (complete 30-run cover with races and 2 terminals) and T6.8/parent (blocked terminal)
    t112_fix = POOL_RUN / "T1.12/fix"
    rec_112 = json.loads((t112_fix / "receipt.json").read_text())
    with gzip.open(t112_fix / rec_112["records"]["file"], "rt") as handle:
        rows_112 = [json.loads(line) for line in handle]
    allowed_112 = ["created=1 idle=1 fifo=[A]", "created=1 idle=1 fifo=[B]"]

    t68_parent = JUNIT_RUN / "T6.8/parent"
    rec_68 = json.loads((t68_parent / "receipt.json").read_text())
    with gzip.open(t68_parent / rec_68["records"]["file"], "rt") as handle:
        rows_68 = [json.loads(line) for line in handle]
    allowed_68 = ["inner=PVE outer=same fallback=0"]

    def outcome(receipt, records, allowed):
        try:
            res = checker.verify(receipt, records, allowed=allowed)
            return {"status": "returned", "verdict": res.get("verdict"), "complete": res.get("complete")}
        except ValueError as exc:
            return {"status": "rejected", "firstFailure": str(exc)}

    results = {}

    # Control 1: delete a required alternative on an independent copy of T1.12/fix.
    c1_rec = copy.deepcopy(rec_112)
    c1_rows = copy.deepcopy(rows_112)
    explored = [r for r in c1_rows if "replayOf" not in r]
    replays = [r for r in c1_rows if "replayOf" in r]
    dropped = explored.pop()  # remove last backtrack branch while adjusting counts/terminals
    term_counts: dict[str, dict] = {}
    for idx, r in enumerate(explored):
        end = r["terminal"]
        k = end["observation"] + " | " + end["ends"]
        term_counts.setdefault(
            k,
            {
                "kind": end["kind"],
                "observation": end["observation"],
                "ends": end["ends"],
                "runs": 0,
                "first": idx,
                "schedule": r["choices"],
                "waiting": end["waiting"],
            },
        )["runs"] += 1
    c1_rec["runs"] = len(explored)
    c1_rec["transitions"] = sum(len(r["events"]) for r in explored)
    c1_rec["terminals"] = list(term_counts.values())
    kept_replays = [r for r in replays if r["replayOf"] < len(explored)]
    results["deleted_required_alternative"] = outcome(c1_rec, explored + kept_replays, allowed_112)
    assert dropped is not None

    # Control 2: change an enabled set after a shared nonempty prefix on an independent copy of T1.12/fix.
    c2_rec = copy.deepcopy(rec_112)
    c2_rows = copy.deepcopy(rows_112)
    c2_explored = [r for r in c2_rows if "replayOf" not in r]
    shared = next(
        (j, pos)
        for j in range(1, len(c2_explored))
        for pos in range(5, len(c2_explored[j]["choices"]))
        if any(c2_explored[i]["choices"][: pos + 1] == c2_explored[j]["choices"][: pos + 1] for i in range(j))
    )
    run_j, pos_j = shared
    orig_en = c2_explored[run_j]["events"][pos_j]["en"]
    chosen_a = c2_explored[run_j]["events"][pos_j]["a"]
    c2_explored[run_j]["events"][pos_j]["en"] = [chosen_a] if len(orig_en) > 1 else sorted({*orig_en, 1 - chosen_a})
    results["changed_enabled_after_shared_prefix"] = outcome(c2_rec, c2_rows, allowed_112)

    # Control 3: alter replay choices/instructions on an independent copy of T1.12/fix.
    c3_rec = copy.deepcopy(rec_112)
    c3_rows = copy.deepcopy(rows_112)
    first_replay = next(r for r in c3_rows if "replayOf" in r)
    first_replay["events"][0]["at"] = "Tampered.method()V:0"
    results["altered_replay_instruction"] = outcome(c3_rec, c3_rows, allowed_112)

    # Control 4 (intentionally tightened damaged evidence): alter local tail on replay.
    c4_rec = copy.deepcopy(rec_112)
    c4_rows = copy.deepcopy(rows_112)
    next(r for r in c4_rows if "replayOf" in r)["events"][0]["tail"] = "00"
    results["altered_replay_local_tail"] = outcome(c4_rec, c4_rows, allowed_112)

    # Control 5 (intentionally tightened damaged evidence): conflicting duplicate replay where second masks first.
    c5_rec = copy.deepcopy(rec_112)
    c5_explored = [copy.deepcopy(r) for r in rows_112 if "replayOf" not in r]
    c5_replays = [copy.deepcopy(r) for r in rows_112 if "replayOf" in r]
    bad_first = copy.deepcopy(c5_replays[0])
    bad_first["terminal"]["observation"] = "tampered=1"
    results["conflicting_duplicate_replay"] = outcome(c5_rec, [*c5_explored, bad_first, *c5_replays], allowed_112)

    # Control 6 (intentionally tightened damaged evidence): blocked replay mislabeled as complete.
    c6_rec = copy.deepcopy(rec_68)
    c6_rows = copy.deepcopy(rows_68)
    rep_68 = next(r for r in c6_rows if "replayOf" in r)
    rep_68["terminal"]["kind"] = "complete"
    results["blocked_replay_mislabeled_complete"] = outcome(c6_rec, c6_rows, allowed_68)

    return results


def spawn_worker(args_list: list[str]) -> dict:
    proc = subprocess.run(
        [sys.executable, str( Path(__file__).resolve() ), *args_list],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def run_benchmark(output_path: Path | None, repeats: int = 3) -> dict:
    if sha256_file(BASELINE_PATH) != BASELINE_SHA256:
        raise RuntimeError("baseline checker SHA-256 does not match 700fee8a4912")
    cases = archived_cases()
    totals = {
        "searches": len(cases),
        "exploredRuns": 0,
        "replays": 0,
        "transitions": 0,
        "baselineQuadraticSliceRefs": 0,
        "newQuadraticSliceRefs": 0,
    }
    per_side = []
    for item in cases:
        folder = ROOT / item["folder"]
        receipt = json.loads((folder / "receipt.json").read_text())
        with gzip.open(folder / receipt["records"]["file"], "rt") as handle:
            records = [json.loads(line) for line in handle]
        counts = structural_counts(records)
        totals["exploredRuns"] += counts["exploredRuns"]
        totals["replays"] += counts["replays"]
        totals["transitions"] += counts["transitions"]
        totals["baselineQuadraticSliceRefs"] += counts["quadraticSliceRefs"]

        old_runs = []
        new_runs = []
        extra_args = ["--additional-json", json.dumps(item["additionalAllowed"])] if item["additionalAllowed"] else []
        for _ in range(repeats):
            old_runs.append(
                spawn_worker(
                    [
                        "--worker-single",
                        "old",
                        "--folder",
                        item["folder"],
                        "--allowed-json",
                        json.dumps(item["allowed"]),
                        *extra_args,
                    ]
                )
            )
            new_runs.append(
                spawn_worker(
                    [
                        "--worker-single",
                        "new",
                        "--folder",
                        item["folder"],
                        "--allowed-json",
                        json.dumps(item["allowed"]),
                        *extra_args,
                    ]
                )
            )
        old_rep = sorted(old_runs, key=lambda r: r["verifyCpuSeconds"])[repeats // 2]
        new_rep = sorted(new_runs, key=lambda r: r["verifyCpuSeconds"])[repeats // 2]
        if old_rep["summary"] != new_rep["summary"]:
            raise RuntimeError(f"summary parity failure on {item['id']}: {old_rep['summary']} != {new_rep['summary']}")
        if old_rep["additionalSummary"] != new_rep["additionalSummary"]:
            raise RuntimeError(f"additional summary parity failure on {item['id']}")
        per_side.append(
            {
                "id": item["id"],
                "project": item["project"],
                "claim": item["claim"],
                "side": item["side"],
                "folder": item["folder"],
                "structural": {
                    **counts,
                    "newPrefixTupleCopies": 0,
                    "newSharedTrieNodes": counts["distinctNonemptyPrefixes"],
                },
                "verdict": new_rep["summary"]["verdict"],
                "complete": new_rep["summary"]["complete"],
                "summaryParity": True,
                "additionalSummaryParity": True if item["additionalAllowed"] else None,
                "old": {k: v for k, v in old_rep.items() if k not in ("mode", "folder", "summary", "additionalSummary")},
                "new": {k: v for k, v in new_rep.items() if k not in ("mode", "folder", "summary", "additionalSummary")},
            }
        )

    if (
        totals["searches"] != 10
        or totals["exploredRuns"] != 1523
        or totals["replays"] != 13
        or totals["transitions"] != 1112062
        or totals["baselineQuadraticSliceRefs"] != 504687646
    ):
        raise RuntimeError(f"unexpected baseline corpus counts: {totals}")

    t615_fix = next(row for row in per_side if row["id"] == "T6.15/fix")
    if (
        t615_fix["structural"]["distinctNonemptyPrefixes"] != 41636
        or t615_fix["structural"]["distinctPrefixPointerSlots"] != 40772187
    ):
        raise RuntimeError(f"unexpected T6.15/fix prefix counts: {t615_fix['structural']}")
    if not (t615_fix["new"]["peakRssKiB"] < t615_fix["old"]["peakRssKiB"]):
        raise RuntimeError(
            f"expected measured peak RSS reduction on T6.15/fix: old={t615_fix['old']['peakRssKiB']} KiB, "
            f"new={t615_fix['new']['peakRssKiB']} KiB"
        )

    batch_old = spawn_worker(["--worker-all", "old"])
    batch_new = spawn_worker(["--worker-all", "new"])
    if batch_old["verdicts"] != batch_new["verdicts"]:
        raise RuntimeError("batch verdict parity failure")

    controls_old = spawn_worker(["--worker-controls", "old"])
    controls_new = spawn_worker(["--worker-controls", "new"])
    for key in (
        "deleted_required_alternative",
        "changed_enabled_after_shared_prefix",
        "altered_replay_instruction",
    ):
        if controls_old[key] != controls_new[key] or controls_new[key]["status"] != "rejected":
            raise RuntimeError(f"regression on negative control {key}: old={controls_old[key]}, new={controls_new[key]}")
    for key in (
        "altered_replay_local_tail",
        "conflicting_duplicate_replay",
        "blocked_replay_mislabeled_complete",
    ):
        if controls_new[key]["status"] != "rejected":
            raise RuntimeError(f"expected new checker to reject damaged evidence {key}: {controls_new[key]}")

    report = {
        "schema": "schedule-cover-prefix-benchmark/v1",
        "baselineChecker": {
            "revision": "700fee8a491240afe8bd20cc9a92f72f14fe7ca8",
            "path": str(BASELINE_PATH.relative_to(ROOT)),
            "sha256": BASELINE_SHA256,
        },
        "newChecker": {
            "path": str(CURRENT_PATH.relative_to(ROOT)),
            "sha256": sha256_file(CURRENT_PATH),
        },
        "repeatsPerSide": repeats,
        "corpusTotals": totals,
        "t615FixHighlight": {
            "oldPeakRssKiB": t615_fix["old"]["peakRssKiB"],
            "newPeakRssKiB": t615_fix["new"]["peakRssKiB"],
            "peakRssSavedKiB": t615_fix["old"]["peakRssKiB"] - t615_fix["new"]["peakRssKiB"],
            "oldVerifyHwmDeltaKiB": t615_fix["old"]["verifyHwmDeltaKiB"],
            "newVerifyHwmDeltaKiB": t615_fix["new"]["verifyHwmDeltaKiB"],
            "oldVerifyCpuSeconds": t615_fix["old"]["verifyCpuSeconds"],
            "newVerifyCpuSeconds": t615_fix["new"]["verifyCpuSeconds"],
            "oldVerifyWallSeconds": t615_fix["old"]["verifyWallSeconds"],
            "newVerifyWallSeconds": t615_fix["new"]["verifyWallSeconds"],
        },
        "batchFreshProcess": {"old": batch_old, "new": batch_new},
        "perSide": per_side,
        "negativeControls": {
            "parityControls": {
                k: {"old": controls_old[k], "new": controls_new[k]}
                for k in (
                    "deleted_required_alternative",
                    "changed_enabled_after_shared_prefix",
                    "altered_replay_instruction",
                )
            },
            "intentionallyTightenedDamagedEvidence": {
                k: {"old": controls_old[k], "new": controls_new[k]}
                for k in (
                    "altered_replay_local_tail",
                    "conflicting_duplicate_replay",
                    "blocked_replay_mislabeled_complete",
                )
            },
        },
    }
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, indent=2) + "\n")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker-single", choices=["old", "new"])
    parser.add_argument("--worker-all", choices=["old", "new"])
    parser.add_argument("--worker-controls", choices=["old", "new"])
    parser.add_argument("--folder")
    parser.add_argument("--allowed-json")
    parser.add_argument("--additional-json")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    if args.worker_single:
        res = worker_single(
            args.worker_single,
            args.folder,
            json.loads(args.allowed_json),
            json.loads(args.additional_json) if args.additional_json else None,
        )
        print(json.dumps(res))
        return 0
    if args.worker_all:
        print(json.dumps(worker_all(args.worker_all)))
        return 0
    if args.worker_controls:
        print(json.dumps(worker_controls(args.worker_controls)))
        return 0

    report = run_benchmark(args.output, repeats=args.repeats)
    print(
        json.dumps(
            {
                "corpusTotals": report["corpusTotals"],
                "t615FixHighlight": report["t615FixHighlight"],
                "batchOldPeakRssKiB": report["batchFreshProcess"]["old"]["peakRssKiB"],
                "batchNewPeakRssKiB": report["batchFreshProcess"]["new"]["peakRssKiB"],
                "batchOldVerifyCpuSeconds": report["batchFreshProcess"]["old"]["verifyOnlyCpuSeconds"],
                "batchNewVerifyCpuSeconds": report["batchFreshProcess"]["new"]["verifyOnlyCpuSeconds"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
