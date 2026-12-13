"""Offline runner controls for Brief 11 H1 (J11/J12 tests.min, Lean gates, reverse-order collection) and H2 (relocated checkout/home/ITL_LEAN_ROOT/no-elan-on-PATH)."""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "jobs"))
sys.path.insert(0, str(ROOT / "lib/python"))
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha_file(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def historical_bridge(job_id: str, expected_math: str) -> dict:
    from lean_application import archive

    folder = ROOT / "verification/experiments/formal-verification-opportunities/receipts" / job_id
    res = json.loads((folder / "result.json").read_bytes())
    ref = {"job": job_id, "receiptSha256": sha_file(folder / "result.json"),
           "archiveSha256": sha_file(folder / "evidence.tar.gz")}
    attempt, _ = archive(ROOT, ref)
    observed = attempt["observation"]["status"]
    if observed != expected_math:
        raise ValueError(f"{job_id}: expected {expected_math}, got {observed}")
    return {**ref, "work": res["job"]["spec"]["batch"]["work"], "runnerStatus": res["status"],
            "archivedMathOutcome": observed}


def run_h1_controls(out_path: Path) -> dict:
    import evidence
    import lean_kernel as kernel
    import project_lean
    import setup as setup_mod

    # 1. Replay old tests.min=40 rule vs J12 consumer per-step rules on private copies of the real setup request & real Dec 5 logs.
    fvo_dir = ROOT / "verification/setups/formal-verification-opportunities"
    req = json.loads((fvo_dir / "request.json").read_bytes())
    lock = json.loads((fvo_dir / "input-lock.json").read_bytes())
    codec_case = next(c for c in req["cases"] if c["case"] == "codec-stream")
    codec_task = codec_case["tasks"][0]

    # Build step lists under OLD rule (without consumer overrides: tests.min=40 copied to every step) vs J12 rule (with consumer.steps).
    old_req = copy.deepcopy(req)
    old_case = next(c for c in old_req["cases"] if c["case"] == "codec-stream")
    old_case["tasks"][0].pop("consumer", None)

    def build_steps(r):
        c = next(x for x in r["cases"] if x["case"] == "codec-stream")
        t = c["tasks"][0]
        if t.get("consumer", {}).get("steps"):
            return t["consumer"]["steps"]
        return [
            {
                "name": s["name"],
                "run": s["run"],
                "phase": "test",
                "promises": {"tests": copy.deepcopy(t["tests"])},
            }
            for s in t["steps"]
        ]

    old_steps = build_steps(old_req)
    j12_steps = build_steps(req)

    # Confirm the readiness operation key stays identical because readiness keeps task-level tests.min=40!
    op_old = setup_mod.operation_of(old_req, old_case, old_case["tasks"][0], lock)
    op_j12 = setup_mod.operation_of(req, codec_case, codec_task, lock)
    if op_old != op_j12:
        raise ValueError("J12 consumer steps unexpectedly mutated the readiness operation")

    logs_dir = ROOT / "verification/results/2026/12/05/20261205-100000-formal-verification-codec-stream-codec-s-15aa41ba/logs"
    step_logs = {
        "side-1.14": logs_dir / "1-side-1-14.log",
        "side-1.15": logs_dir / "2-side-1-15.log",
        "lean": logs_dir / "3-lean.log",
    }

    with tempfile.TemporaryDirectory(prefix="h1-min-replay-") as tmp:
        empty_work = Path(tmp)
        old_eval = {}
        for st in old_steps:
            rec = evidence.tests(st["promises"]["tests"], empty_work, step_logs[st["name"]], 0.0)
            old_eval[st["name"]] = {"executed": rec["executed"], "promisedMin": rec["promised"]["min"], "unmet": rec["unmet"]}

        j12_eval = {}
        for st in j12_steps:
            if st.get("promises", {}).get("tests"):
                rec = evidence.tests(st["promises"]["tests"], empty_work, step_logs[st["name"]], 0.0)
                j12_eval[st["name"]] = {"phase": st["phase"], "executed": rec["executed"], "promisedMin": rec["promised"]["min"], "unmet": rec["unmet"]}
            else:
                # Lean step is phase=build with its own 5/5 output check instead of JUnit promises.
                lean_log_text = step_logs["lean"].read_text()
                checks = [ln for ln in lean_log_text.splitlines() if ln.startswith("PASS ")]
                j12_eval[st["name"]] = {"phase": st["phase"], "junitPromise": None, "leanChecksPassed": len(checks), "checks": [ln.split()[1].rstrip(":") for ln in checks]}

        # Enforce Java minima still fail when count drops below 25 (side-1.14) or 26 (side-1.15).
        short_14_log = empty_work / "short-1.14.log"
        short_14_log.write_text("[INFO] Tests run: 25, Failures: 0, Errors: 0, Skipped: 1\n")
        short_15_log = empty_work / "short-1.15.log"
        short_15_log.write_text("[INFO] Tests run: 26, Failures: 0, Errors: 0, Skipped: 1\n")
        java_minima_enforced = {
            "side-1.14-with-24-executed": evidence.tests(j12_steps[0]["promises"]["tests"], empty_work, short_14_log, 0.0)["unmet"],
            "side-1.15-with-25-executed": evidence.tests(j12_steps[1]["promises"]["tests"], empty_work, short_15_log, 0.0)["unmet"],
        }

    # Verify old rule rejected all 3 steps while J12 passes all 3, and Java minima still fail when lowered by 1.
    if not all(old_eval[k]["unmet"] for k in ("side-1.14", "side-1.15", "lean")):
        raise ValueError(f"old tests.min=40 rule did not reject all 3 steps: {old_eval}")
    if j12_eval["side-1.14"]["unmet"] or j12_eval["side-1.15"]["unmet"] or j12_eval["lean"]["leanChecksPassed"] != 5:
        raise ValueError(f"J12 rule did not pass cleanly: {j12_eval}")
    if not java_minima_enforced["side-1.14-with-24-executed"] or not java_minima_enforced["side-1.15-with-25-executed"]:
        raise ValueError(f"Java minima failed to enforce 25/26 thresholds: {java_minima_enforced}")

    # 2. Verify J11/J12 source commit resolution from actual Dec 5 job & resolution receipts (no .git required offline).
    res_dir = ROOT / "verification/results/2026/12/05"
    r_first = json.loads((res_dir / "20261205-054839-resolve-aa0973f61cbb-codec-stream-both-s/result.json").read_bytes())
    r_stale = json.loads((res_dir / "20261205-060609-resolve-aa0973f61cbb-codec-stream-both-s/result.json").read_bytes())
    r_j11 = json.loads((res_dir / "20261205-061634-resolve-aa0973f61cbb-codec-stream-both-s/result.json").read_bytes())
    j11_old = json.loads((res_dir / "20261205-061531-codec-stream-codec-stream-on-the-prepare/result.json").read_bytes())
    j12_succ = json.loads((res_dir / "20261205-100000-formal-verification-codec-stream-codec-s-15aa41ba/result.json").read_bytes())
    j11_resolution = {
        "firstResolve": {"job": r_first["id"], "status": r_first["status"], "sourceCommit": r_first["sourceCommit"]},
        "staleAskingJobResolve": {"job": r_stale["id"], "status": r_stale["status"], "sourceCommit": r_stale["sourceCommit"]},
        "j11FixedSourceResolve": {"job": r_j11["id"], "status": r_j11["status"], "sourceCommit": r_j11["sourceCommit"]},
        "preJ12TaskJob": {
            "job": j11_old["id"],
            "status": j11_old["status"],
            "sourceCommit": j11_old["sourceCommit"],
            "stepPromises": [(s["name"], s.get("phase"), (s.get("promises") or {}).get("tests", {}).get("min")) for s in j11_old["job"]["spec"]["steps"]],
            "summary": j11_old["summary"],
        },
        "j12SuccessorTaskJob": {
            "job": j12_succ["id"],
            "status": j12_succ["status"],
            "sourceCommit": j12_succ["sourceCommit"],
            "stepPromises": [(s["name"], s.get("phase"), (s.get("promises") or {}).get("tests", {}).get("min")) for s in j12_succ["job"]["spec"]["steps"]],
            "summary": j12_succ["summary"],
        },
    }
    if not (
        r_j11["status"] == "passed"
        and r_j11["sourceCommit"] == j11_old["sourceCommit"]
        and r_j11["sourceCommit"] != r_first["sourceCommit"]
        and j11_old["status"] == "failed"
        and "promised at least 40" in j11_old["summary"]
        and j12_succ["status"] == "passed"
        and j12_succ["sourceCommit"] != j11_old["sourceCommit"]
    ):
        raise ValueError(f"J11/J12 source-commit verification failed: {j11_resolution}")

    # 3. Verify missing Lean artifact and missing theorem declaration still fail their own gates!
    base_recipe = kernel.load(ROOT / "lib/benchmark/beyond-jbmc/extended/murmur-stream.lean-recipe.json")
    floor_recipe = kernel.load(ROOT / "lib/benchmark/organic-composition/threeten/floor-mod.lean-recipe.json")
    with tempfile.TemporaryDirectory(prefix="h1-lean-gates-") as tmp:
        tmp_path = Path(tmp)
        # Missing artifact gate (wrong source SHA / missing file)
        missing_art = copy.deepcopy(base_recipe)
        missing_art["modules"][0]["source"] = "lib/benchmark/beyond-jbmc/extended/MissingStreamHash.lean"
        rec_missing_art = kernel.check(missing_art, tmp_path / "missing-art", root=ROOT)
        # Missing declaration gate (register a non-existent declaration on Codec AND on single-decl ThreeTen)
        missing_decl = copy.deepcopy(base_recipe)
        missing_decl["declarations"].append({
            "name": "StreamHash.nonexistent_theorem",
            "module": "StreamHash",
            "type": "True",
        })
        rec_missing_decl = kernel.check(missing_decl, tmp_path / "missing-decl", root=ROOT)
        missing_floor = copy.deepcopy(floor_recipe)
        missing_floor["declarations"] = [{
            "name": "ThreeTen.nonexistent_theorem",
            "module": "FloorMod",
            "type": "True",
        }]
        rec_missing_floor = kernel.check(missing_floor, tmp_path / "missing-floor", root=ROOT)

    missing_decl_row = next(d for d in rec_missing_decl["declarations"] if d["name"] == "StreamHash.nonexistent_theorem")
    lean_gates = {
        "missingArtifact": {"run": rec_missing_art["run"], "firstBlocker": rec_missing_art["firstBlocker"], "checked": sum(d["status"] == "checked" for d in rec_missing_art["declarations"])},
        "missingDeclarationCodec": {
            "run": rec_missing_decl["run"],
            "missingRowStatus": missing_decl_row["status"],
            "firstBlocker": rec_missing_decl["firstBlocker"],
            "checked": sum(d["status"] == "checked" for d in rec_missing_decl["declarations"]),
        },
        "missingDeclarationSingleDecl": {
            "run": rec_missing_floor["run"],
            "firstBlocker": rec_missing_floor["firstBlocker"],
            "checked": sum(d["status"] == "checked" for d in rec_missing_floor["declarations"]),
        },
    }
    if lean_gates["missingArtifact"]["run"] != "missing inputs" or lean_gates["missingArtifact"]["checked"] != 0:
        raise ValueError(f"missing artifact gate failed to stop: {lean_gates['missingArtifact']}")
    if missing_decl_row["status"] != "missing statement" or lean_gates["missingDeclarationSingleDecl"]["checked"] != 0 or "missing statement" not in (lean_gates["missingDeclarationSingleDecl"]["firstBlocker"] or ""):
        raise ValueError(f"missing declaration gate failed to stop: {lean_gates}")

    # 4. Verify the 3 Dec 5 historical bridge receipts retain status=passed and archived mathematical outcomes open, open, established.
    dec5_jobs = [
        ("20261205-071653-formal-stream-clean-kernel-chunks-1-15-5565e9fd", "open"),
        ("20261205-074448-formal-stream-kernel-kernel-chunks-1-15-22aca63e", "open"),
        ("20261205-081430-formal-stream-kernel-kernel-chunks-1-15-af3f598a", "established"),
    ]
    dec5_records = [historical_bridge(job, expected) for job, expected in dec5_jobs]

    # 5. Exercise reverse-arrival-order collection and duplicate-receipt redelivery on Brief-10-format batch receipts through project_lean.prepare!
    b10_codec = ROOT / "verification/projects/apache/commons-codec/releases/af7b94750e2178b8437d9812b28e36ac87a455f2-c89d2af770f05457fbefa5fb4713c888bf177fb2/assessments/lean-codec-first-use"
    pair = project_lean.load(b10_codec / "comparison.json")
    plan = project_lean.load(b10_codec / "plan.json")
    b10_review = project_lean.load(b10_codec / "review.json")
    b10_job = b10_review["attempts"][0]["job"]
    b10_coll_sha = b10_review["attempts"][0]["collectorSha256"]
    b10_model = project_lean.load(b10_codec / b10_review["model"]["path"])
    b10_sides = {k: project_lean.load(b10_codec / v["path"]) for k, v in b10_review["sides"].items()}
    older_job = "20261210-150000-lean-codec-earlier-00000001"

    def run_arrival_scenario(collected_views):
        with tempfile.TemporaryDirectory(prefix="h1-order-") as tmp:
            stage = Path(tmp)
            recipe_rel = Path(plan["route"]["lean"]["recipe"])
            (stage / recipe_rel).parent.mkdir(parents=True)
            (stage / recipe_rel).write_bytes((ROOT / recipe_rel).read_bytes())
            bdir = stage / "verification/batches"
            bdir.mkdir(parents=True)
            (bdir / (plan["verificationBatch"]["name"] + ".json")).write_text(json.dumps({
                "rows": {plan["verificationBatch"]["row"]: {"history": [{"job": older_job}, {"job": b10_job}]}}
            }))

            def fake_reader(root, job, location):
                if location is None:
                    raise project_lean.Problem("not yet collected")
                if job == older_job:
                    return type("R", (), {
                        "receipt": {"status": "failed", "sourceCommit": "earlier", "startedAt": "2026-12-10T15:00:00Z",
                                    "finishedAt": "2026-12-10T15:01:00Z", "attempt": {"id": older_job + ".001.aaa"},
                                    "summary": "earlier interrupted attempt"},
                        "raw": b'{"job":"earlier"}',
                        "directory": Path("verification/results/2026/12/10/" + older_job),
                    })()
                return type("R", (), {
                    "receipt": {"status": "passed", "sourceCommit": b10_review["attempts"][0]["source"],
                                "startedAt": b10_review["attempts"][0]["startedAt"],
                                "finishedAt": b10_review["attempts"][0]["finishedAt"],
                                "attempt": {"id": b10_review["attempts"][0]["attempt"]}, "summary": "passed"},
                    "raw": (b10_codec / "runs" / b10_job / "collector.json").read_bytes(),
                    "directory": Path(b10_review["attempts"][0]["collector"]).parent,
                })()

            snapshots = []
            with patch.object(project_lean, "JobOutput", side_effect=fake_reader), \
                 patch.object(project_lean, "validate_attempt", return_value=(b10_model, {"sides": b10_sides}, {})):
                for view in collected_views:
                    rendered = project_lean.prepare(stage, pair, plan, {"jobs": view})
                    snapshots.append({
                        "state": rendered["state"],
                        "run": rendered["run"],
                        "modelSha256": rendered.get("model", {}).get("sha256"),
                        "checked": rendered["metrics"]["checked"],
                        "qualifiedSides": rendered["metrics"]["qualifiedSides"],
                        "attemptJobs": [a["job"] for a in rendered["attempts"]],
                        "attemptRuns": [a["run"] for a in rendered["attempts"]],
                        "reviewSha256": sha_bytes(json.dumps(rendered, sort_keys=True).encode()),
                    })
            return snapshots

    row_old = {"id": older_job, "case": pair["entry"], "state": "collected", "result": {"where": "collected"}}
    row_new = {"id": b10_job, "case": pair["entry"], "state": "collected", "result": {"where": "collected", "receiptSha256": b10_coll_sha}}
    forward = run_arrival_scenario([[row_old], [row_old, row_new]])
    reverse = run_arrival_scenario([[row_new], [row_new, row_old]])
    redelivered = run_arrival_scenario([[row_new, row_old], [row_new, row_old]])

    if forward[-1] != reverse[-1] or reverse[-1] != redelivered[-1]:
        raise ValueError(f"arrival order or redelivery changed final review state: {forward[-1]} vs {reverse[-1]} vs {redelivered[-1]}")
    if reverse[0]["modelSha256"] != reverse[-1]["modelSha256"]:
        raise ValueError("late arrival of older receipt overwrote newer registered generation")

    result = {
        "schema": "h1-controls-receipt/v1",
        "job": os.environ.get("VERIFY_JOB_ID"),
        "attempt": os.environ.get("VERIFY_ATTEMPT_ID"),
        "sourceCommit": os.environ.get("VERIFY_SOURCE_COMMIT"),
        "testsMinReplay": {
            "oldMin40PerStep": old_eval,
            "j12PerStep": j12_eval,
            "readinessOperationUnchanged": True,
            "javaMinimaEnforced": java_minima_enforced,
        },
        "j11SourceCommitResolution": j11_resolution,
        "leanFailureGates": lean_gates,
        "dec5HistoricalBridges": dec5_records,
        "brief10FormatArrivalOrderAndRedelivery": {
            "forwardFinal": forward[-1],
            "reverseFirst": reverse[0],
            "reverseFinal": reverse[-1],
            "redeliveredFinal": redelivered[-1],
            "orderIndependent": True,
            "redeliveryIdempotent": True,
        },
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    return result


def run_h2_relocated_control(out_path: Path) -> dict:
    import lean_application as app
    import lean_kernel as kernel

    with tempfile.TemporaryDirectory(prefix="h2-relocated-") as tmp:
        base = Path(tmp)
        alt_checkout = base / "alt-checkout"
        private_home = base / "private-home"
        relocated_lean = base / "external-toolchains/lean-4.36.0"
        private_home.mkdir(parents=True)
        relocated_lean.parent.mkdir(parents=True)

        # Build an alternate checkout containing ONLY the needed files for ThreeTen floorMod86400.
        for rel in (
            "lib/lean/toolchain.json",
            "lib/lean/Inspect.lean",
            "lib/lean/foundational-v1.json",
            "verification/setups/formal-verification-opportunities/input-lock.json",
            "verification/organic-composition/threeten/all-long-remainder.json",
            "lib/benchmark/organic-composition/threeten/FloorMod.lean",
            "lib/benchmark/organic-composition/threeten/floor-mod.lean-recipe.json",
            "lib/benchmark/organic-composition/threeten/old/prepared.json",
            "lib/benchmark/organic-composition/threeten/new/prepared.json",
        ):
            dst = alt_checkout / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dst)

        # Resolve the approved Lean installation on the host read-only mount, then expose it OUTSIDE private_home via ITL_LEAN_ROOT.
        real_lean_bin, _ = kernel.resolve()
        real_lean_tree = real_lean_bin.parents[1]

        # Verify real_lean_tree lies outside private_home.
        if real_lean_tree.resolve().is_relative_to(private_home.resolve()):
            raise ValueError("approved Lean root must lie outside private job HOME")

        before_home = sorted(str(p.relative_to(private_home)) for p in private_home.rglob("*"))
        lean_mtime_before = real_lean_bin.stat().st_mtime_ns

        # Strip PATH to /usr/bin:/bin (no host elan, no host lean on PATH!).
        clean_env = {
            "HOME": str(private_home),
            "ITL_LEAN_ROOT": str(real_lean_tree),
            "PATH": "/usr/bin:/bin",
            "LC_ALL": "C.UTF-8",
            "VERIFY_JOB_ID": os.environ.get("VERIFY_JOB_ID", "h2-relocated"),
            "VERIFY_ATTEMPT_ID": os.environ.get("VERIFY_ATTEMPT_ID", "h2-relocated.001"),
        }
        with patch.dict(os.environ, clean_env, clear=True):
            elan_on_path = shutil.which("elan")
            lean_on_path = shutil.which("lean")
            if elan_on_path is not None or lean_on_path is not None:
                raise ValueError(f"stripped PATH still exposed elan={elan_on_path} lean={lean_on_path}")
            resolved_bin, resolved_tool = kernel.resolve()
            recipe = kernel.load(alt_checkout / "lib/benchmark/organic-composition/threeten/floor-mod.lean-recipe.json")
            dest = base / "run-out"
            model = kernel.check(recipe, dest, root=alt_checkout, installation=(resolved_bin, resolved_tool))
            plan = kernel.load(ROOT / "verification/projects/threeten/threetenbp/releases/cc6cbd71d14e44633d3afdcd89afa096a8f1d145-f0865ac1e3f5d06822560f09bc9c59f5138fa16f/assessments/h2-threeten-relocated/plan.json")
            sides = {name: app.apply(alt_checkout, recipe, model, s) for name, s in plan["route"]["lean"]["sides"].items()}

        after_home = sorted(str(p.relative_to(private_home)) for p in private_home.rglob("*"))
        lean_mtime_after = real_lean_bin.stat().st_mtime_ns

    if model["run"] != "completed" or model["control"]["status"] != "false proposition rejected":
        raise ValueError(f"relocated ThreeTen model check failed: {model['run']} / {model['firstBlocker']}")
    if any(s["status"] != "qualified" for s in sides.values()):
        raise ValueError(f"relocated ThreeTen sides did not both qualify: {sides}")
    if before_home != [] or after_home != [] or lean_mtime_before != lean_mtime_after:
        raise ValueError(f"relocated offline run mutated private home or toolchain: home={after_home}")

    result = {
        "schema": "h2-relocated-control/v1",
        "job": os.environ.get("VERIFY_JOB_ID"),
        "attempt": os.environ.get("VERIFY_ATTEMPT_ID"),
        "sourceCommit": os.environ.get("VERIFY_SOURCE_COMMIT"),
        "alternateCheckout": True,
        "privateHomeEmptyBeforeAndAfter": True,
        "elanOnPath": elan_on_path,
        "leanOnPath": lean_on_path,
        "leanResolvedVia": "ITL_LEAN_ROOT outside $HOME",
        "toolchainUnmodified": True,
        "modelId": model["modelId"],
        "run": model["run"],
        "control": model["control"],
        "declarations": model["declarations"],
        "sides": {
            k: {
                "revision": v["revision"],
                "status": v["status"],
                "applicationId": v["applicationId"],
                "jarSha256": v["evidence"]["jarSha256"],
                "classSha256": v["evidence"]["classSha256"],
                "methodSha256": v["evidence"]["methodSha256"],
                "flags": v["evidence"]["flags"],
                "handlers": v["evidence"]["handlers"],
                "frame": v["evidence"]["frame"],
                "semantics": v["evidence"]["semantics"],
            }
            for k, v in sides.items()
        },
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    return result


def main() -> None:
    mode, out_arg = sys.argv[1], Path(sys.argv[2])
    if mode == "h1":
        res = run_h1_controls(out_arg)
        print(json.dumps({"mode": "h1", "orderIndependent": res["brief10FormatArrivalOrderAndRedelivery"]["orderIndependent"], "dec5": len(res["dec5HistoricalBridges"])}))
    elif mode == "h2":
        res = run_h2_relocated_control(out_arg)
        print(json.dumps({"mode": "h2", "modelId": res["modelId"], "qualifiedSides": sum(v["status"] == "qualified" for v in res["sides"].values())}))
    else:
        raise SystemExit(f"unknown mode: {mode}")


if __name__ == "__main__":
    main()
