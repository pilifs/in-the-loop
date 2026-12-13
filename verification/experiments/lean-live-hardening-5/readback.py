"""Reopen Brief 11 reviews in a second offline Git clone with empty HOME/XDG and replay a selected refusal."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]

DEFAULT_CASES = {
    "h1-codec-stream",
    "h2-threeten-relocated",
    "h2-threeten-stale-member",
    "h2-threeten-divisor-86399",
    "h3-lucene-wire-records",
    "h3-lucene-frame-induction",
    "h3-lucene-broken-import-control",
    "h4-codec-seed-113-114",
    "h4-codec-seed-114-115",
    "h4-codec-seed-substituted-wrapper",
    "h5-lz4-wrong-consumer",
}

RELEASE_ROOTS = [
    "verification/projects/apache/commons-codec/releases",
    "verification/projects/threeten/threetenbp/releases",
    "verification/projects/apache/lucene/releases",
    "verification/projects/lz4/lz4-java/releases",
]


def selected_cases(tracked: list[str], wanted: set[str]) -> list[Path]:
    cases = {}
    for name in tracked:
        path = Path(name)
        assessment = path.parent.name
        if path.name != "review.json" or assessment not in wanted:
            continue
        if assessment in cases:
            raise ValueError(f"ambiguous assessment: {assessment}")
        cases[assessment] = path.parent
    if missing := wanted - cases.keys():
        raise ValueError(f"missing assessments: {sorted(missing)}")
    return sorted(cases.values())


def inspect(revision: str, names: set[str] | None = None, *, replay_refusal: bool = True) -> dict:
    wanted = names or DEFAULT_CASES
    resolved = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "--verify", revision + "^{commit}"], text=True).strip()
    with tempfile.TemporaryDirectory(prefix="lean-h5-second-workspace-") as temp:
        scope = Path(temp)
        other, home = scope / "checkout", scope / "reader-home"
        home.mkdir()
        env = {
            **os.environ,
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home / "config"),
            "XDG_STATE_HOME": str(home / "state"),
            "XDG_CACHE_HOME": str(home / "cache"),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_TERMINAL_PROMPT": "0",
            "VERIFY_REPO": str(other),
            "VERIFY_RUNNER_ROOT": str(other),
        }

        def call(directory: Path, args: list[str]) -> bytes:
            return subprocess.run(args, cwd=directory, env=env, check=True, capture_output=True).stdout

        call(scope, ["git", "clone", "--shared", "--no-checkout", "--quiet", str(ROOT), str(other)])
        tracked = call(ROOT, ["git", "ls-tree", "-r", "--name-only", resolved, "--", *RELEASE_ROOTS]).decode().splitlines()
        cases = selected_cases(tracked, wanted)
        call(other, [
            "git", "sparse-checkout", "set", "--cone",
            "jobs", "llm-dlc/tools", "llm-dlc/loops/queue-journal",
            "examples/tools", "lib/tools", "lib/python", "lib/lean",
            "lib/benchmark/beyond-jbmc", "lib/benchmark/organic-composition/threeten",
            "verification/schema", "verification/experiments/lean-live-hardening-5",
            *map(str, cases),
        ])
        call(other, ["git", "checkout", "--detach", "--quiet", resolved])
        results = {}
        for path in cases:
            pair = json.loads((other / path / "comparison.json").read_bytes())
            short = ["python3", "jobs/lean.py", "show", str(path)]
            lookup = ["python3", "llm-dlc/tools/brief_queue.py", "report", pair["url"], "--assessment", pair["assessment"], "--json"]
            summary = call(other, short)
            report = json.loads(call(other, lookup))
            data = (other / path / "review.json").read_bytes()
            if json.loads(data) != report or report != json.loads(call(other, short + ["--json"])):
                raise ValueError(f"{pair['assessment']}: project lookup and receipt reader differ")
            latest = report["attempts"][-1]
            model = json.loads((other / path / latest["raw"]).read_bytes())
            streams = {entry[ch]["file"] for entry in model["logs"].values() for ch in ("stdout", "stderr")}
            row = {
                "review": str(path / "review.json"),
                "reviewSha256": hashlib.sha256(data).hexdigest(),
                "model": report.get("model"),
                "control": report.get("control"),
                "attempt": latest["attempt"],
                "kernelExecutions": latest.get("kernelExecutions"),
                "diagnosticFiles": len(streams),
                "sides": {k: {"status": v["status"], "firstBlocker": v.get("firstBlocker")} for k, v in report.get("sides", {}).items()},
                "lookup": lookup,
                "replay": short,
                "visibleBytes": len(summary),
                "summary": summary.decode().strip(),
                "metrics": report["metrics"],
            }
            check_file = other / path / Path(latest["raw"]).parent / "Check.lean"
            if check_file.is_file():
                row["checkModuleSha256"] = hashlib.sha256(check_file.read_bytes()).hexdigest()
            results[pair["assessment"]] = row

        replayed_refusal = None
        if replay_refusal and "h5-lz4-wrong-consumer" in results:
            probe = (
                "import copy, json, sys; from pathlib import Path; from unittest.mock import patch; "
                "sys.path.insert(0, 'jobs'); sys.path.insert(0, 'lib/python'); sys.path.insert(0, 'llm-dlc/tools'); "
                "import lean, lean_application as app, lean_kernel as kernel; "
                "h5 = Path(sys.argv[1]); "
                "plan_path = (h5 / 'plan.json').resolve(); plan = kernel.load(plan_path); "
                "bad = copy.deepcopy(plan); bad['route']['lean']['algorithm'] = 'xxh32'; "
                "real_load = kernel.load; "
                "err = None\n"
                "try:\n"
                "  with patch.object(kernel, 'load', side_effect=lambda p: bad if Path(p) == plan_path else real_load(p)):\n"
                "    lean.plan_at(plan_path)\n"
                "except ValueError as exc:\n"
                "  err = str(exc)\n"
                "recipe = kernel.load(Path(plan['route']['lean']['recipe'])); "
                "rev = json.loads((h5 / 'review.json').read_bytes()); "
                "model = json.loads((h5 / rev['model']['path']).read_bytes()); "
                "res = app.apply(Path.cwd(), recipe, model, plan['route']['lean']['sides']['parent']); "
                "print(json.dumps({'planAtError': err, 'workerStatus': res['status'], 'workerBlocker': res['firstBlocker'], 'modelId': res['modelId']}))"
            )
            h5_rel = str(Path(results["h5-lz4-wrong-consumer"]["review"]).parent)
            replayed_refusal = json.loads(call(other, [sys.executable, "-c", probe, h5_rel]))
            if "inapplicable: xxh32" not in (replayed_refusal.get("planAtError") or "") or replayed_refusal.get("workerStatus") != "inapplicable":
                raise ValueError(f"second-workspace refusal replay failed: {replayed_refusal}")

        return {
            "schema": "lean-live-hardening-5-second-workspace/v1",
            "revision": resolved,
            "at": datetime.now(timezone.utc).isoformat(),
            "workspace": "fresh local --shared --no-checkout Git clone with empty reader HOME/XDG",
            "caseCount": len(results),
            "cases": results,
            "replayedRefusal": replayed_refusal,
        }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("revision")
    ap.add_argument("--cases", nargs="*")
    ap.add_argument("--no-replay-refusal", action="store_true")
    ap.add_argument("--record", type=Path)
    args = ap.parse_args()
    result = inspect(args.revision, set(args.cases) if args.cases else None, replay_refusal=not args.no_replay_refusal)
    if args.record:
        args.record.parent.mkdir(parents=True, exist_ok=True)
        args.record.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({k: v["metrics"] for k, v in result["cases"].items()}, indent=2))


if __name__ == "__main__":
    main()
