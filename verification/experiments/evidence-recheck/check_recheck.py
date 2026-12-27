#!/usr/bin/env python3
"""Repeatable offline worked comparison and isolated fixture controls for Q143.

Exercises `recheck_evidence.py` against:
  1. The actual landed Q114 (`3a400fa58ec8`) and Q118 (`ba5139737f9b`) artifacts on the checkout.
  2. Physical isolated filesystem fixtures under `~/.cache/in-the-loop/evidence-recheck-q143/`
     (never `/tmp`, never modifying repository files), restoring and re-verifying inputs after
     every edit.
  3. Declared change sets (`complete_against_prior`, directory entries, dirty priors, `partial`
     completeness limit) and receipt-pin omission / strict-pin controls.
  4. A runtime zero-subprocess guard forbidding `subprocess.Popen`, `subprocess.run`,
     `subprocess.check_output`, and `os.system` throughout the entire evaluation.

Modes:
  python3 verification/experiments/evidence-recheck/check_recheck.py --check
  python3 verification/experiments/evidence-recheck/check_recheck.py --generate
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import recheck_evidence as recheck  # noqa: E402

BASELINE_TOOLS_PATH = HERE / "fixtures/baseline-tools.json"
WORKED_RESULTS_PATH = HERE / "results/worked-comparison.json"

FIXTURE_DIRS_TO_COPY = (
    "lib/src",
    "lib/models",
    "lib/solvers",
    "lib/lean",
    "lib/python",
    "lib/tools",
    "lib/.config",
    "verification/experiments/lean-trial-lean",
    "verification/experiments/lean-trial-jvm",
)
FIXTURE_FILES_TO_COPY = (
    "lib/Cargo.toml",
    "lib/Cargo.lock",
    "lib/README.md",
    "lib/tests/costs.json",
    "lib/tests/lrat_wire.rs",
    "lib/tests/fixtures/arithmetic/Whole.java",
    "lib/tests/fixtures/arithmetic/Cycles.java",
    "verification/setups/formal-verification-opportunities/input-lock.json",
    "docs/architecture.md",
    "factory/commands/now.py",
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def scratch_base() -> Path:
    env_tmp = os.environ.get("TMPDIR")
    if env_tmp:
        resolved = Path(env_tmp).resolve()
        if not resolved.is_relative_to(Path("/tmp")) and not resolved.is_relative_to(REPO_ROOT):
            base = resolved / "evidence-recheck-q143"
            base.mkdir(parents=True, exist_ok=True)
            return base
    base = Path.home() / ".cache/in-the-loop/evidence-recheck-q143"
    base.mkdir(parents=True, exist_ok=True)
    return base


@contextmanager
def forbid_subprocess_execution():
    """Prove at runtime that `recheck_evidence` executes zero external commands, drivers, compilers, or solvers."""
    orig_popen = subprocess.Popen
    orig_run = subprocess.run
    orig_check_output = subprocess.check_output
    orig_system = os.system

    def blocked(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError(f"forbidden external execution attempted during offline recheck: {args!r}")

    subprocess.Popen = blocked  # type: ignore[misc]
    subprocess.run = blocked  # type: ignore[assignment]
    subprocess.check_output = blocked  # type: ignore[assignment]
    os.system = blocked  # type: ignore[assignment]
    try:
        yield
    finally:
        subprocess.Popen = orig_popen  # type: ignore[misc]
        subprocess.run = orig_run  # type: ignore[assignment]
        subprocess.check_output = orig_check_output  # type: ignore[assignment]
        os.system = orig_system  # type: ignore[assignment]


def snapshot_checkout_digests() -> dict[str, str]:
    digests: dict[str, str] = {}
    for rel_dir in FIXTURE_DIRS_TO_COPY:
        for p in sorted((REPO_ROOT / rel_dir).rglob("*")):
            if p.is_file():
                rel = p.relative_to(REPO_ROOT).as_posix()
                digests[rel] = recheck.sha256_file(p)
    for rel_file in FIXTURE_FILES_TO_COPY:
        p = REPO_ROOT / rel_file
        digests[rel_file] = recheck.sha256_file(p)
    return digests


def stage_isolated_fixture(dest: Path) -> None:
    """Create a complete isolated physical fixture directory outside the checkout."""
    for rel_dir in FIXTURE_DIRS_TO_COPY:
        shutil.copytree(REPO_ROOT / rel_dir, dest / rel_dir, dirs_exist_ok=True)
    for rel_file in FIXTURE_FILES_TO_COPY:
        target = dest / rel_file
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / rel_file, target)


@contextmanager
def temporary_fixture_edits(
    fixture_root: Path,
    *,
    modify_text: dict[str, str] | None = None,
    modify_bytes: dict[str, bytes] | None = None,
    remove_files: list[str] | None = None,
):
    """Apply disposable edits inside `fixture_root` and restore exact prior bytes on exit."""
    saved_bytes: dict[str, bytes | None] = {}
    touched = set(modify_text or {}) | set(modify_bytes or {}) | set(remove_files or [])
    for rel in sorted(touched):
        p = fixture_root / rel
        saved_bytes[rel] = p.read_bytes() if p.is_file() else None

    try:
        for rel in remove_files or []:
            p = fixture_root / rel
            if p.exists():
                p.unlink()
        for rel, text in (modify_text or {}).items():
            p = fixture_root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        for rel, raw in (modify_bytes or {}).items():
            p = fixture_root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(raw)
        yield
    finally:
        for rel, orig in saved_bytes.items():
            p = fixture_root / rel
            if orig is None:
                p.unlink(missing_ok=True)
            else:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(orig)


def compact_case_record(label: str, category: str, res: dict[str, Any]) -> dict[str, Any]:
    """Extract a stable, human-readable and machine-testable summary row for one worked case."""
    if res.get("status") == "invalid_saved_evidence_record":
        return {
            "label": label,
            "category": category,
            "status": res["status"],
            "historicalEvidence": res["historicalEvidence"],
            "error": res["error"],
        }
    return {
        "label": label,
        "category": category,
        "inputMode": res["inputMode"],
        "strictReceiptPins": res["strictReceiptPins"],
        "completeness": res["completeness"],
        "observedDiff": {
            "changedPaths": res["observedDiff"]["changedPaths"],
            "addedPaths": res["observedDiff"]["addedPaths"],
            "removedPaths": res["observedDiff"]["removedPaths"],
            "crossReceiptPinConflicts": res["observedDiff"]["crossReceiptPinConflicts"],
            "nonAgreedTools": {
                t: info
                for t, info in res["observedDiff"]["toolEvaluations"].items()
                if info["state"] != "agreed"
            },
        },
        "existingFreshnessChecks": {
            "q114VerifyTrialRevision": res["existingFreshnessChecks"]["q114VerifyTrialRevision"]["status"],
            "q114LeanKernelPins": res["existingFreshnessChecks"]["q114LeanKernelPins"]["status"],
            "q118VerifyEvidenceFreshness": res["existingFreshnessChecks"]["q118VerifyEvidenceFreshness"]["status"],
            "q118UncheckedLibTreeMatched": res["existingFreshnessChecks"]["q118VerifyEvidenceFreshness"][
                "uncheckedCheckoutLibTreeSha256Matched"
            ],
        },
        "existingFreshnessFindings": [
            {"check": d["check"], "finding": d["finding"], "affectedSlices": d["affectedSlices"]}
            for d in res["existingFreshnessDiagnostics"]
        ],
        "summary": res["summary"],
        "slices": {
            s_id: {
                "retainableAsHistoricalEvidence": res["slices"][s_id]["retainableAsHistoricalEvidence"],
                "candidateJustification": res["slices"][s_id]["candidateJustification"],
                "conservative": res["slices"][s_id]["conservative"],
                "pinAgreement": res["slices"][s_id]["pinAgreement"],
                "propagatedFrom": res["slices"][s_id]["propagatedFrom"],
                "knownBaselineGapsCount": res["slices"][s_id]["inventoryCoverage"]["knownBaselineGapsCount"],
                "newReceiptInventoryOmissions": res["slices"][s_id]["inventoryCoverage"][
                    "newReceiptInventoryOmissions"
                ],
                "authenticPriorRequiredForUnpinnedInputs": res["slices"][s_id]["inventoryCoverage"][
                    "authenticPriorRequiredForUnpinnedInputs"
                ],
                "primaryReason": res["slices"][s_id]["reasons"][0],
                "evidenceReferences": res["slices"][s_id]["evidenceReferences"],
                "settlingCommand": (
                    res["slices"][s_id]["settlingCheck"]["command"]
                    if res["slices"][s_id]["settlingCheck"]
                    else None
                ),
            }
            for s_id in recheck.SLICE_ORDER
        },
    }


def run_cli_in_process(argv: list[str], out_json_path: Path) -> tuple[int, dict[str, Any]]:
    rc = recheck.main([*argv, "--out", str(out_json_path)])
    return rc, json.loads(out_json_path.read_text(encoding="utf-8"))


def verify_path_component_sort_order(tmp_dir: Path) -> dict[str, Any]:
    """Minimal control (`x/a` vs `x.json`) proving `VirtualTree.lib_tree_manifest_sha256` matches Q118 `Path` sort."""
    mini_root = tmp_dir / "sort-order-control"
    (mini_root / "lib/x").mkdir(parents=True, exist_ok=True)
    file_xa = mini_root / "lib/x/a"
    file_xjson = mini_root / "lib/x.json"
    file_xa.write_bytes(b"alpha\n")
    file_xjson.write_bytes(b"{}\n")

    # Exact Q118 `sorted((mini_root / 'lib').rglob('*'))` algorithm:
    h_q118 = hashlib.sha256()
    for p in sorted((mini_root / "lib").rglob("*")):
        rel = p.relative_to(mini_root / "lib")
        if p.is_file():
            h_q118.update(rel.as_posix().encode("utf-8") + b"\0")
            h_q118.update(recheck.sha256_file(p).encode("ascii") + b"\n")
    expected_q118_hex = h_q118.hexdigest()

    # Naive POSIX string sort (`'x.json' < 'x/a'`) would produce a different digest:
    h_posix = hashlib.sha256()
    for rel_str, path_obj in sorted([("x/a", file_xa), ("x.json", file_xjson)], key=lambda item: item[0]):
        h_posix.update(rel_str.encode("utf-8") + b"\0")
        h_posix.update(recheck.sha256_file(path_obj).encode("ascii") + b"\n")
    wrong_posix_hex = h_posix.hexdigest()

    vt_hex = recheck.VirtualTree(mini_root).lib_tree_manifest_sha256()
    require(expected_q118_hex != wrong_posix_hex, "x/a vs x.json must distinguish Path vs POSIX string sorting")
    require(
        vt_hex == expected_q118_hex,
        f"VirtualTree.lib_tree_manifest_sha256 ({vt_hex}) != Q118 Path-sorted digest ({expected_q118_hex})",
    )
    return {
        "files": ["x/a", "x.json"],
        "pathComponentSortedSha256": vt_hex,
        "naivePosixStringSortedSha256": wrong_posix_hex,
        "matchesQ118RglobOrder": True,
    }


def run_suite() -> dict[str, Any]:
    checkout_before = snapshot_checkout_digests()
    baseline_tools = json.loads(BASELINE_TOOLS_PATH.read_text(encoding="utf-8"))
    cases: list[dict[str, Any]] = []

    with forbid_subprocess_execution(), tempfile.TemporaryDirectory(
        dir=scratch_base(), prefix="q143-fixtures-"
    ) as tmp_str:
        tmp_dir = Path(tmp_str)
        sort_order_proof = verify_path_component_sort_order(tmp_dir)
        fixture_dir = tmp_dir / "candidate-checkout"
        stage_isolated_fixture(fixture_dir)
        out_file = tmp_dir / "cli-out.json"

        def verify_restored(tag: str) -> None:
            rc_r, doc_r = run_cli_in_process(
                [
                    "--prior-root",
                    str(REPO_ROOT),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    f"restored-after-{tag}",
                ],
                out_file,
            )
            require(rc_r == 0, f"{tag}: restored check returned non-zero {rc_r}")
            require(
                doc_r["summary"]["justifiedOnNewInputs"] == list(recheck.SLICE_ORDER),
                f"{tag}: fixture restoration failed to recover 5/5 justified slices: {doc_r['summary']}",
            )

        # ------------------------------------------------------------------
        # 1. Actual checkout comparison with explicit same-input tool manifest
        # ------------------------------------------------------------------
        rc1, res1 = run_cli_in_process(
            [
                "--prior-root",
                str(REPO_ROOT),
                "--prior-tools",
                str(BASELINE_TOOLS_PATH),
                "--candidate-root",
                str(REPO_ROOT),
                "--candidate-tools",
                str(BASELINE_TOOLS_PATH),
                "--label",
                "01_actual_checkout_same_input",
            ],
            out_file,
        )
        require(rc1 == 0, "case 01 failed")
        require(res1["summary"]["justifiedOnNewInputs"] == list(recheck.SLICE_ORDER), "case 01 expected 5/5 justified")
        require(
            res1["slices"]["q114.math_model"]["inventoryCoverage"]["authenticPriorRequiredForUnpinnedInputs"] is False
            and res1["slices"]["q114.export_binding"]["inventoryCoverage"]["authenticPriorRequiredForUnpinnedInputs"]
            is True,
            "case 01 expected math_model alone to have zero unpinned baseline inputs",
        )
        require(
            res1["existingFreshnessChecks"]["q118VerifyEvidenceFreshness"]["uncheckedCheckoutLibTreeSha256Matched"]
            is False,
            "case 01 expected actual base checkout_lib_tree_sha256 drift detection",
        )
        cases.append(compact_case_record("01_actual_checkout_same_input", "baseline", res1))

        # Verify Markdown CLI mode renders cleanly
        md_path = tmp_dir / "case01.md"
        rc_md = recheck.main(
            [
                "--prior-root",
                str(REPO_ROOT),
                "--prior-tools",
                str(BASELINE_TOOLS_PATH),
                "--candidate-root",
                str(REPO_ROOT),
                "--candidate-tools",
                str(BASELINE_TOOLS_PATH),
                "--label",
                "01_markdown_smoke",
                "--markdown",
                "--out",
                str(md_path),
            ]
        )
        require(rc_md == 0 and "## Slice Decisions" in md_path.read_text(encoding="utf-8"), "markdown mode failed")

        # ------------------------------------------------------------------
        # 2. Isolated physical fixture same-input baseline
        # ------------------------------------------------------------------
        rc2, res2 = run_cli_in_process(
            [
                "--prior-root",
                str(REPO_ROOT),
                "--prior-tools",
                str(BASELINE_TOOLS_PATH),
                "--candidate-root",
                str(fixture_dir),
                "--candidate-tools",
                str(BASELINE_TOOLS_PATH),
                "--label",
                "02_isolated_fixture_same_input",
            ],
            out_file,
        )
        require(rc2 == 0 and res2["summary"]["justifiedOnNewInputs"] == list(recheck.SLICE_ORDER), "case 02 failed")
        cases.append(compact_case_record("02_isolated_fixture_same_input", "baseline", res2))

        # ------------------------------------------------------------------
        # 3. Required: Changed listed cycle file (`lib/src/bmc/bits/cycles.rs`)
        # ------------------------------------------------------------------
        orig_cycles = (fixture_dir / "lib/src/bmc/bits/cycles.rs").read_text(encoding="utf-8")
        guard_orig = (
            "if !within((first, last), all(width)) || !within((origin, origin), all(width)) "
            "|| terms > super::super::sums::TERMS {"
        )
        guard_mut = "if !within((first, last), all(width)) || terms > super::super::sums::TERMS {"
        require(guard_orig in orig_cycles, "expected scaled-origin guard in cycles.rs")
        with temporary_fixture_edits(
            fixture_dir,
            modify_text={"lib/src/bmc/bits/cycles.rs": orig_cycles.replace(guard_orig, guard_mut, 1)},
        ):
            _, res3 = run_cli_in_process(
                [
                    "--prior-root",
                    str(REPO_ROOT),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    "03_changed_listed_cycle_file",
                ],
                out_file,
            )
            require(
                res3["summary"]["justifiedOnNewInputs"] == ["q114.math_model"]
                and res3["summary"]["revalidationRequired"]
                == ["q114.export_binding", "q114.sampled_gates", "q118.direct_samples", "q118.whole_caller"]
                and res3["summary"]["conservativeRevalidationSlices"] == [],
                f"case 03 unexpected summary: {res3['summary']}",
            )
            cases.append(compact_case_record("03_changed_listed_cycle_file", "required_control", res3))
        verify_restored("03_changed_listed_cycle_file")

        # ------------------------------------------------------------------
        # 4. Required: Omitted consequential caller-route source (`lib/src/property.rs`)
        # ------------------------------------------------------------------
        orig_prop = (fixture_dir / "lib/src/property.rs").read_text(encoding="utf-8")
        with temporary_fixture_edits(
            fixture_dir,
            modify_text={
                "lib/src/property.rs": orig_prop
                + "\n// Disposable Q143 caller-route edit in lib/src/property.rs\n"
            },
        ):
            _, res4 = run_cli_in_process(
                [
                    "--prior-root",
                    str(REPO_ROOT),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    "04_omitted_caller_route_property_rs",
                ],
                out_file,
            )
            require(
                res4["summary"]["justifiedOnNewInputs"] == ["q114.math_model"]
                and res4["slices"]["q118.whole_caller"]["candidateJustification"] == "revalidation_required"
                and res4["slices"]["q118.whole_caller"]["conservative"] is False
                and res4["slices"]["q118.whole_caller"]["pinAgreement"] == "unpinned_route_change"
                and res4["summary"]["conservativeRevalidationSlices"]
                == ["q114.export_binding", "q114.sampled_gates", "q118.direct_samples"],
                f"case 04 unexpected summary: {res4['summary']}",
            )
            require(
                res4["existingFreshnessChecks"]["q118VerifyEvidenceFreshness"]["status"] == "FRESH"
                and any(
                    d["finding"] == "LACKS_INFORMATION_FALSE_FRESH"
                    for d in res4["existingFreshnessDiagnostics"]
                ),
                "case 04 expected Q118 verify_evidence_freshness false-FRESH blind spot",
            )
            cases.append(compact_case_record("04_omitted_caller_route_property_rs", "required_control", res4))
        verify_restored("04_omitted_caller_route_property_rs")

        # ------------------------------------------------------------------
        # 5. Required: Removal of a recorded Rust dependency (`lib/src/bmc/sums.rs`)
        # ------------------------------------------------------------------
        with temporary_fixture_edits(fixture_dir, remove_files=["lib/src/bmc/sums.rs"]):
            _, res5 = run_cli_in_process(
                [
                    "--prior-root",
                    str(REPO_ROOT),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    "05_removed_recorded_rust_dependency",
                ],
                out_file,
            )
            require(
                res5["summary"]["justifiedOnNewInputs"] == ["q114.math_model"]
                and res5["summary"]["missingInputBlocksReuse"]
                == ["q114.export_binding", "q114.sampled_gates", "q118.direct_samples", "q118.whole_caller"],
                f"case 05 unexpected summary: {res5['summary']}",
            )
            cases.append(compact_case_record("05_removed_recorded_rust_dependency", "required_control", res5))
        verify_restored("05_removed_recorded_rust_dependency")

        # ------------------------------------------------------------------
        # 6. Required (Lean variant): Removal of recorded Lean inspector (`lib/lean/Inspect.lean`)
        # ------------------------------------------------------------------
        with temporary_fixture_edits(fixture_dir, remove_files=["lib/lean/Inspect.lean"]):
            _, res6 = run_cli_in_process(
                [
                    "--prior-root",
                    str(REPO_ROOT),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    "06_removed_recorded_lean_inspector",
                ],
                out_file,
            )
            require(
                res6["summary"]["missingInputBlocksReuse"]
                == ["q114.math_model", "q114.export_binding", "q114.sampled_gates"]
                and res6["summary"]["justifiedOnNewInputs"] == ["q118.direct_samples", "q118.whole_caller"],
                f"case 06 unexpected summary: {res6['summary']}",
            )
            cases.append(compact_case_record("06_removed_recorded_lean_inspector", "required_control", res6))
        verify_restored("06_removed_recorded_lean_inspector")

        # ------------------------------------------------------------------
        # 7. Required: Changed Lean trust policy (`lib/lean/foundational-v1.json`)
        # ------------------------------------------------------------------
        relaxed_policy = {
            "schema": "lean-trust-policy/v1",
            "id": "foundational-v1",
            "allowed": ["Classical.choice", "Quot.sound", "propext", "Lean.ofReduceBool"],
        }
        with temporary_fixture_edits(
            fixture_dir,
            modify_text={
                "lib/lean/foundational-v1.json": json.dumps(relaxed_policy, indent=2) + "\n"
            },
        ):
            _, res7 = run_cli_in_process(
                [
                    "--prior-root",
                    str(REPO_ROOT),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    "07_changed_lean_trust_policy",
                ],
                out_file,
            )
            require(
                res7["summary"]["revalidationRequired"]
                == ["q114.math_model", "q114.export_binding", "q114.sampled_gates"]
                and res7["slices"]["q114.math_model"]["conservative"] is False
                and res7["slices"]["q114.export_binding"]["conservative"] is True
                and res7["slices"]["q114.export_binding"]["propagatedFrom"] == ["q114.math_model"]
                and res7["summary"]["justifiedOnNewInputs"] == ["q118.direct_samples", "q118.whole_caller"],
                f"case 07 unexpected summary: {res7['summary']}",
            )
            cases.append(compact_case_record("07_changed_lean_trust_policy", "required_control", res7))
        verify_restored("07_changed_lean_trust_policy")

        # ------------------------------------------------------------------
        # 8. Required: Changed Lean import boundary (`control.imports` in recipe)
        # ------------------------------------------------------------------
        orig_recipe = json.loads((fixture_dir / recheck.Q114_RECIPE_REL).read_text(encoding="utf-8"))
        import_edited_recipe = copy.deepcopy(orig_recipe)
        import_edited_recipe["control"]["imports"] = ["ExportedBridge"]
        with temporary_fixture_edits(
            fixture_dir,
            modify_text={
                recheck.Q114_RECIPE_REL: json.dumps(import_edited_recipe, indent=2, ensure_ascii=False) + "\n"
            },
        ):
            _, res8 = run_cli_in_process(
                [
                    "--prior-root",
                    str(REPO_ROOT),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    "08_changed_lean_import_boundary",
                ],
                out_file,
            )
            require(
                res8["summary"]["revalidationRequired"]
                == ["q114.math_model", "q114.export_binding", "q114.sampled_gates"]
                and res8["summary"]["justifiedOnNewInputs"] == ["q118.direct_samples", "q118.whole_caller"],
                f"case 08 unexpected summary: {res8['summary']}",
            )
            cases.append(compact_case_record("08_changed_lean_import_boundary", "required_control", res8))
        verify_restored("08_changed_lean_import_boundary")

        # ------------------------------------------------------------------
        # 9. Required: Changed JVM identity (JDK 25.0.5+8-LTS -> JDK 21.0.13+9-LTS)
        # ------------------------------------------------------------------
        jdk21_tools = copy.deepcopy(baseline_tools)
        jdk21_tools["javac"] = {"version": "javac 21.0.13"}
        jdk21_tools["jdk"] = {
            "lockId": "tool:jdk-21.0.13-9",
            "javaVersion": "21.0.13",
            "javaRuntimeVersion": "21.0.13+9-LTS",
            "javaVmName": "OpenJDK 64-Bit Server VM",
            "javaVmVersion": "21.0.13+9-LTS",
            "javaVendor": "Eclipse Adoptium",
            "treeSha256": "254e8d049c5183ee5e7c2c32a550e3d5dd65000f3a977bad7bababeedc8b7867",
        }
        jdk21_tools_path = tmp_dir / "jdk21-tools.json"
        jdk21_tools_path.write_text(json.dumps(jdk21_tools, indent=2) + "\n", encoding="utf-8")
        _, res9 = run_cli_in_process(
            [
                "--prior-root",
                str(REPO_ROOT),
                "--prior-tools",
                str(BASELINE_TOOLS_PATH),
                "--candidate-root",
                str(fixture_dir),
                "--candidate-tools",
                str(jdk21_tools_path),
                "--label",
                "09_changed_jvm_identity_jdk21",
            ],
            out_file,
        )
        require(
            res9["summary"]["justifiedOnNewInputs"]
            == ["q114.math_model", "q114.export_binding", "q114.sampled_gates"]
            and res9["summary"]["revalidationRequired"] == ["q118.direct_samples", "q118.whole_caller"],
            f"case 09 unexpected summary: {res9['summary']}",
        )
        cases.append(compact_case_record("09_changed_jvm_identity_jdk21", "required_control", res9))

        # ------------------------------------------------------------------
        # 10. Required: Missing / ambiguous JVM identity (exposes Q118 `if actual_jdk:` bug!)
        # ------------------------------------------------------------------
        empty_jdk_tools = copy.deepcopy(baseline_tools)
        empty_jdk_tools["jdk"]["javaRuntimeVersion"] = ""
        empty_jdk_path = tmp_dir / "empty-jdk-tools.json"
        empty_jdk_path.write_text(json.dumps(empty_jdk_tools, indent=2) + "\n", encoding="utf-8")
        _, res10 = run_cli_in_process(
            [
                "--prior-root",
                str(REPO_ROOT),
                "--prior-tools",
                str(BASELINE_TOOLS_PATH),
                "--candidate-root",
                str(fixture_dir),
                "--candidate-tools",
                str(empty_jdk_path),
                "--label",
                "10_missing_or_ambiguous_jvm_identity",
            ],
            out_file,
        )
        require(
            res10["summary"]["justifiedOnNewInputs"]
            == ["q114.math_model", "q114.export_binding", "q114.sampled_gates"]
            and res10["summary"]["missingInputBlocksReuse"] == ["q118.direct_samples", "q118.whole_caller"]
            and res10["existingFreshnessChecks"]["q118VerifyEvidenceFreshness"]["status"] == "FRESH"
            and any(
                d["finding"] == "LACKS_INFORMATION_FALSE_FRESH"
                for d in res10["existingFreshnessDiagnostics"]
            ),
            f"case 10 unexpected result: {res10['summary']}",
        )
        cases.append(compact_case_record("10_missing_or_ambiguous_jvm_identity", "required_control", res10))

        # Sub-check 10b: Omitting `--candidate-tools` altogether refuses positive reuse on all 5 slices!
        _, res10b = run_cli_in_process(
            [
                "--prior-root",
                str(REPO_ROOT),
                "--candidate-root",
                str(fixture_dir),
                "--label",
                "10b_omitted_all_candidate_tool_identities",
            ],
            out_file,
        )
        require(
            res10b["summary"]["missingInputBlocksReuse"] == list(recheck.SLICE_ORDER)
            and res10b["summary"]["justifiedOnNewInputs"] == [],
            f"case 10b: omitted tool identities must never yield a positive decision: {res10b['summary']}",
        )

        # ------------------------------------------------------------------
        # 11. Required: Demonstrably unrelated documentation edit
        # ------------------------------------------------------------------
        orig_doc = (fixture_dir / "docs/architecture.md").read_text(encoding="utf-8")
        orig_q118_readme = (fixture_dir / "verification/experiments/lean-trial-jvm/README.md").read_text(
            encoding="utf-8"
        )
        with temporary_fixture_edits(
            fixture_dir,
            modify_text={
                "docs/architecture.md": orig_doc + "\n<!-- Disposable Q143 documentation control -->\n",
                "verification/experiments/lean-trial-jvm/README.md": orig_q118_readme
                + "\n<!-- Disposable Q143 README note -->\n",
            },
        ):
            _, res11 = run_cli_in_process(
                [
                    "--prior-root",
                    str(REPO_ROOT),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    "11_unrelated_documentation_edit",
                ],
                out_file,
            )
            require(
                res11["summary"]["justifiedOnNewInputs"] == list(recheck.SLICE_ORDER),
                f"case 11 expected 5/5 justified on doc edit: {res11['summary']}",
            )
            cases.append(compact_case_record("11_unrelated_documentation_edit", "required_control", res11))
        verify_restored("11_unrelated_documentation_edit")

        # ------------------------------------------------------------------
        # 12. Required: Independently chosen change A — embedded model `.class`
        #     (`lib/models/classes/java/lang/Long$LongCache.class`, embedded via `include_bytes!`)
        # ------------------------------------------------------------------
        model_rel = "lib/models/classes/java/lang/Long$LongCache.class"
        orig_model_bytes = (fixture_dir / model_rel).read_bytes()
        with temporary_fixture_edits(
            fixture_dir,
            modify_bytes={model_rel: orig_model_bytes + b"\x00"},
        ):
            _, res12 = run_cli_in_process(
                [
                    "--prior-root",
                    str(REPO_ROOT),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    "12_independent_embedded_model_class_edit",
                ],
                out_file,
            )
            findings12 = {d["finding"] for d in res12["existingFreshnessDiagnostics"]}
            require(
                res12["summary"]["justifiedOnNewInputs"] == ["q114.math_model"]
                and res12["slices"]["q118.whole_caller"]["conservative"] is False
                and res12["summary"]["conservativeRevalidationSlices"]
                == ["q114.export_binding", "q114.sampled_gates", "q118.direct_samples"]
                and "LACKS_INFORMATION_FALSE_FRESH" in findings12
                and "LACKS_INFORMATION_UNPINNED_PRODUCER_OR_TOOL_INPUT" in findings12,
                f"case 12 unexpected result: {res12['summary']} / {findings12}",
            )
            cases.append(
                compact_case_record("12_independent_embedded_model_class_edit", "independent_change", res12)
            )
        verify_restored("12_independent_embedded_model_class_edit")

        # ------------------------------------------------------------------
        # 13. Independently chosen change B — `Whole.java` caller fixture edit
        # ------------------------------------------------------------------
        orig_whole = (fixture_dir / recheck.WHOLE_JAVA_REL).read_text(encoding="utf-8")
        with temporary_fixture_edits(
            fixture_dir,
            modify_text={recheck.WHOLE_JAVA_REL: orig_whole + "\n// Disposable Q143 Whole.java edit\n"},
        ):
            _, res13 = run_cli_in_process(
                [
                    "--prior-root",
                    str(REPO_ROOT),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    "13_independent_whole_java_caller_fixture_edit",
                ],
                out_file,
            )
            findings13 = {d["finding"] for d in res13["existingFreshnessDiagnostics"]}
            require(
                res13["summary"]["justifiedOnNewInputs"]
                == ["q114.math_model", "q114.export_binding", "q114.sampled_gates", "q118.direct_samples"]
                and res13["summary"]["revalidationRequired"] == ["q118.whole_caller"]
                and "OVERBROAD_NON_ROUTE_PIN_TRIGGER" in findings13
                and "COARSE_WHOLE_RECEIPT_INVALIDATION" in findings13,
                f"case 13 unexpected result: {res13['summary']} / {findings13}",
            )
            cases.append(
                compact_case_record("13_independent_whole_java_caller_fixture_edit", "independent_change", res13)
            )
        verify_restored("13_independent_whole_java_caller_fixture_edit")

        # ------------------------------------------------------------------
        # 14. Independently chosen change C — `ExportedBridge.rust_dag_five_points_offsetMax` recipe edit
        # ------------------------------------------------------------------
        dag_edited_recipe = copy.deepcopy(orig_recipe)
        for decl in dag_edited_recipe["declarations"]:
            if decl["name"] == "ExportedBridge.rust_dag_five_points_offsetMax":
                decl["type"] = "rustDagOffsetMaxDefs = rustDagOffset0Defs"
        with temporary_fixture_edits(
            fixture_dir,
            modify_text={
                recheck.Q114_RECIPE_REL: json.dumps(dag_edited_recipe, indent=2, ensure_ascii=False) + "\n"
            },
        ):
            _, res14 = run_cli_in_process(
                [
                    "--prior-root",
                    str(REPO_ROOT),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    "14_independent_sampled_gates_recipe_edit",
                ],
                out_file,
            )
            require(
                res14["summary"]["justifiedOnNewInputs"]
                == ["q114.math_model", "q118.direct_samples", "q118.whole_caller"]
                and res14["slices"]["q114.sampled_gates"]["conservative"] is False
                and res14["slices"]["q114.export_binding"]["conservative"] is True,
                f"case 14 unexpected summary: {res14['summary']}",
            )
            cases.append(
                compact_case_record("14_independent_sampled_gates_recipe_edit", "independent_change", res14)
            )
        verify_restored("14_independent_sampled_gates_recipe_edit")

        # ------------------------------------------------------------------
        # 15. Required: Held-out unaffected code case (`WordLemmas.lean`, `lrat_wire.rs`, `factory/commands/now.py`)
        # ------------------------------------------------------------------
        orig_word_lemmas = (fixture_dir / "lib/lean/WordLemmas.lean").read_text(encoding="utf-8")
        orig_lrat_test = (fixture_dir / "lib/tests/lrat_wire.rs").read_text(encoding="utf-8")
        orig_factory_now = (fixture_dir / "factory/commands/now.py").read_text(encoding="utf-8")
        with temporary_fixture_edits(
            fixture_dir,
            modify_text={
                "lib/lean/WordLemmas.lean": orig_word_lemmas + "\n-- Held-out unimported Lean file edit\n",
                "lib/tests/lrat_wire.rs": orig_lrat_test + "\n// Held-out integration test edit outside lib/src\n",
                "factory/commands/now.py": orig_factory_now + "\n# Held-out factory command edit\n",
            },
        ):
            _, res15 = run_cli_in_process(
                [
                    "--prior-root",
                    str(REPO_ROOT),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    "15_held_out_unaffected_code_files",
                ],
                out_file,
            )
            require(
                res15["summary"]["justifiedOnNewInputs"] == list(recheck.SLICE_ORDER),
                f"case 15 expected 5/5 justified on held-out non-route code edits: {res15['summary']}",
            )
            cases.append(compact_case_record("15_held_out_unaffected_code_files", "held_out_unaffected", res15))
        verify_restored("15_held_out_unaffected_code_files")

        # ------------------------------------------------------------------
        # 16. Adversarial control: Single dirty tree (`--prior-root` == `--candidate-root`)
        # ------------------------------------------------------------------
        with temporary_fixture_edits(
            fixture_dir,
            modify_text={"lib/src/property.rs": orig_prop + "\n// Single-tree dirty invocation\n"},
        ):
            _, res16 = run_cli_in_process(
                [
                    "--prior-root",
                    str(fixture_dir),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    "16_single_dirty_tree_self_comparison",
                ],
                out_file,
            )
            require(
                res16["summary"]["justifiedOnNewInputs"] == ["q114.math_model"]
                and res16["summary"]["revalidationRequired"]
                == ["q114.export_binding", "q114.sampled_gates", "q118.direct_samples", "q118.whole_caller"],
                f"case 16 unexpected summary: {res16['summary']}",
            )
            cases.append(compact_case_record("16_single_dirty_tree_self_comparison", "soundness_control", res16))
        verify_restored("16_single_dirty_tree_self_comparison")

        # ------------------------------------------------------------------
        # 17. Declared change-set mode (`complete_against_prior` vs `partial` completeness limit)
        # ------------------------------------------------------------------
        cs_complete_path = tmp_dir / "cs-complete.json"
        cs_complete_path.write_text(
            json.dumps(
                {
                    "schema": "evidence-recheck-change-set/v1",
                    "completeness": "complete_against_prior",
                    "changedPaths": ["lib/src/property.rs"],
                    "addedPaths": [],
                    "removedPaths": [],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        _, res17a = run_cli_in_process(
            [
                "--prior-root",
                str(REPO_ROOT),
                "--prior-tools",
                str(BASELINE_TOOLS_PATH),
                "--change-set",
                str(cs_complete_path),
                "--label",
                "17a_declared_change_set_complete_property_rs",
            ],
            out_file,
        )
        require(res17a["summary"] == res4["summary"], "case 17a disagreed with case 04")
        cases.append(
            compact_case_record("17a_declared_change_set_complete_property_rs", "declared_change_set", res17a)
        )

        cs_partial_path = tmp_dir / "cs-partial.json"
        cs_partial_path.write_text(
            json.dumps(
                {
                    "schema": "evidence-recheck-change-set/v1",
                    "completeness": "partial",
                    "changedPaths": ["docs/architecture.md"],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        _, res17b = run_cli_in_process(
            [
                "--prior-root",
                str(REPO_ROOT),
                "--prior-tools",
                str(BASELINE_TOOLS_PATH),
                "--change-set",
                str(cs_partial_path),
                "--label",
                "17b_declared_change_set_partial_completeness_limit",
            ],
            out_file,
        )
        require(
            res17b["summary"]["unknownDependencyCoverage"] == list(recheck.SLICE_ORDER)
            and res17b["summary"]["justifiedOnNewInputs"] == [],
            f"case 17b partial change set must withhold positive reuse: {res17b['summary']}",
        )
        cases.append(
            compact_case_record(
                "17b_declared_change_set_partial_completeness_limit", "declared_change_set", res17b
            )
        )

        # ------------------------------------------------------------------
        # 18. Soundness control: Corrupted historical receipt (`sorryAx`) refused (`exit 1`)
        # ------------------------------------------------------------------
        orig_q114_res = json.loads((fixture_dir / recheck.Q114_RESULTS_REL).read_text(encoding="utf-8"))
        corrupted_q114 = copy.deepcopy(orig_q114_res)
        corrupted_q114["lean"]["declarations"][0]["dependencies"] = {"sorryAx": "proof hole"}
        with temporary_fixture_edits(
            fixture_dir,
            modify_text={recheck.Q114_RESULTS_REL: json.dumps(corrupted_q114, indent=2) + "\n"},
        ):
            rc18, res18 = run_cli_in_process(
                [
                    "--prior-root",
                    str(fixture_dir),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    "18_corrupted_historical_receipt_refused",
                ],
                out_file,
            )
            require(
                rc18 == 1
                and res18.get("status") == "invalid_saved_evidence_record"
                and res18["historicalEvidence"]["q114"]["retainableAsHistoricalEvidence"] is False,
                f"case 18 expected exit 1 and invalid_saved_evidence_record: rc={rc18}",
            )
            cases.append(compact_case_record("18_corrupted_historical_receipt_refused", "soundness_control", res18))
        verify_restored("18_corrupted_historical_receipt_refused")

        # ------------------------------------------------------------------
        # 19. Reviewer control (`q143-identity`): Contradiction between Q118 outer
        #     `tools.java_runtime_version` and nested `tools.jdk.java_runtime_version`
        # ------------------------------------------------------------------
        orig_q118_res = json.loads((fixture_dir / recheck.Q118_RESULTS_REL).read_text(encoding="utf-8"))
        contradict_q118 = copy.deepcopy(orig_q118_res)
        contradict_q118["evidence_lock"]["tools"]["jdk"]["java_runtime_version"] = "25.0.5+9-LTS"
        with temporary_fixture_edits(
            fixture_dir,
            modify_text={recheck.Q118_RESULTS_REL: json.dumps(contradict_q118, indent=2) + "\n"},
        ):
            _, res19 = run_cli_in_process(
                [
                    "--prior-root",
                    str(fixture_dir),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    "19_q118_nested_vs_outer_jdk_contradiction",
                ],
                out_file,
            )
            require(
                res19["summary"]["justifiedOnNewInputs"]
                == ["q114.math_model", "q114.export_binding", "q114.sampled_gates"]
                and res19["summary"]["missingInputBlocksReuse"] == ["q118.direct_samples", "q118.whole_caller"]
                and res19["existingFreshnessChecks"]["q118VerifyEvidenceFreshness"]["status"] == "FRESH"
                and any(
                    d["finding"] == "LACKS_INFORMATION_FALSE_FRESH"
                    for d in res19["existingFreshnessDiagnostics"]
                ),
                f"case 19 expected ambiguous Q118 JDK contradiction to block JVM slices: {res19['summary']}",
            )
            cases.append(
                compact_case_record("19_q118_nested_vs_outer_jdk_contradiction", "reviewer_control", res19)
            )
        verify_restored("19_q118_nested_vs_outer_jdk_contradiction")

        # ------------------------------------------------------------------
        # 20. Reviewer control (`q143-identity`): Candidate `jdk.javaVendor` change
        #     (and sub-check on conflicting `jdk.javaVmVersion`)
        # ------------------------------------------------------------------
        vendor_tools = copy.deepcopy(baseline_tools)
        vendor_tools["jdk"]["javaVendor"] = "Azul Systems, Inc."
        vendor_tools_path = tmp_dir / "vendor-jdk-tools.json"
        vendor_tools_path.write_text(json.dumps(vendor_tools, indent=2) + "\n", encoding="utf-8")
        _, res20 = run_cli_in_process(
            [
                "--prior-root",
                str(REPO_ROOT),
                "--prior-tools",
                str(BASELINE_TOOLS_PATH),
                "--candidate-root",
                str(fixture_dir),
                "--candidate-tools",
                str(vendor_tools_path),
                "--label",
                "20_candidate_jdk_vendor_changed",
            ],
            out_file,
        )
        require(
            res20["summary"]["justifiedOnNewInputs"]
            == ["q114.math_model", "q114.export_binding", "q114.sampled_gates"]
            and res20["summary"]["revalidationRequired"] == ["q118.direct_samples", "q118.whole_caller"]
            and res20["existingFreshnessChecks"]["q118VerifyEvidenceFreshness"]["status"] == "FRESH",
            f"case 20 expected candidate javaVendor change to trigger Q118 revalidation: {res20['summary']}",
        )
        cases.append(compact_case_record("20_candidate_jdk_vendor_changed", "reviewer_control", res20))

        vm_conflict_tools = copy.deepcopy(baseline_tools)
        vm_conflict_tools["jdk"]["javaVmVersion"] = "25.0.5+9-LTS"
        vm_conflict_path = tmp_dir / "vm-conflict-tools.json"
        vm_conflict_path.write_text(json.dumps(vm_conflict_tools, indent=2) + "\n", encoding="utf-8")
        _, res20b = run_cli_in_process(
            [
                "--prior-root",
                str(REPO_ROOT),
                "--prior-tools",
                str(BASELINE_TOOLS_PATH),
                "--candidate-root",
                str(fixture_dir),
                "--candidate-tools",
                str(vm_conflict_path),
                "--label",
                "20b_candidate_jdk_vm_version_conflict",
            ],
            out_file,
        )
        require(
            res20b["summary"]["missingInputBlocksReuse"] == ["q118.direct_samples", "q118.whole_caller"],
            f"case 20b expected conflicting javaVmVersion vs javaRuntimeVersion to block Q118: {res20b['summary']}",
        )

        # ------------------------------------------------------------------
        # 21. Reviewer control (`q143-receipt-coverage`): Duplicate declaration replacing
        #     `offsetMax` gate declaration & `null` dependencies map refused
        # ------------------------------------------------------------------
        dup_decl_q114 = copy.deepcopy(orig_q114_res)
        dup_decl_q114["lean"]["declarations"][-1] = copy.deepcopy(dup_decl_q114["lean"]["declarations"][-2])
        with temporary_fixture_edits(
            fixture_dir,
            modify_text={recheck.Q114_RESULTS_REL: json.dumps(dup_decl_q114, indent=2) + "\n"},
        ):
            rc21a, res21a = run_cli_in_process(
                [
                    "--prior-root",
                    str(fixture_dir),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    "21_q114_duplicate_declaration_replacing_offset_max_refused",
                ],
                out_file,
            )
            require(
                rc21a == 1 and res21a.get("status") == "invalid_saved_evidence_record",
                f"case 21a expected exit 1 on duplicate declaration: rc={rc21a}, res={res21a}",
            )
            cases.append(
                compact_case_record(
                    "21_q114_duplicate_declaration_replacing_offset_max_refused", "reviewer_control", res21a
                )
            )
        verify_restored("21a_q114_duplicate_declaration")

        null_deps_q114 = copy.deepcopy(orig_q114_res)
        null_deps_q114["lean"]["declarations"][0]["dependencies"] = None
        with temporary_fixture_edits(
            fixture_dir,
            modify_text={recheck.Q114_RESULTS_REL: json.dumps(null_deps_q114, indent=2) + "\n"},
        ):
            rc21b, res21b = run_cli_in_process(
                [
                    "--prior-root",
                    str(fixture_dir),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    "21b_q114_null_dependencies_refused",
                ],
                out_file,
            )
            require(
                rc21b == 1 and res21b.get("status") == "invalid_saved_evidence_record",
                f"case 21b expected exit 1 on null dependencies map: rc={rc21b}",
            )
        verify_restored("21b_q114_null_dependencies")

        # ------------------------------------------------------------------
        # 22. Reviewer control (`q143-receipt-coverage`): Deleting `cycles.rs` from
        #     Q118 `evidence_lock.source_sha256` propagates `unknown_dependency_coverage`
        #     in BOTH snapshot and declared modes (plus `--strict-receipt-pins` check)
        # ------------------------------------------------------------------
        omitted_pin_q118 = copy.deepcopy(orig_q118_res)
        del omitted_pin_q118["evidence_lock"]["source_sha256"]["lib/src/bmc/bits/cycles.rs"]
        noop_cs_path = tmp_dir / "cs-noop.json"
        noop_cs_path.write_text(
            json.dumps(
                {
                    "schema": "evidence-recheck-change-set/v1",
                    "completeness": "complete_against_prior",
                    "changedPaths": [],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        with temporary_fixture_edits(
            fixture_dir,
            modify_text={recheck.Q118_RESULTS_REL: json.dumps(omitted_pin_q118, indent=2) + "\n"},
        ):
            _, res22_snap = run_cli_in_process(
                [
                    "--prior-root",
                    str(fixture_dir),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    "22_q118_deleted_cycles_rs_pin_unknown_coverage",
                ],
                out_file,
            )
            _, res22_decl = run_cli_in_process(
                [
                    "--prior-root",
                    str(fixture_dir),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--change-set",
                    str(noop_cs_path),
                    "--label",
                    "22b_q118_deleted_cycles_rs_pin_declared_mode",
                ],
                out_file,
            )
            for tag22, r22 in (("snapshot", res22_snap), ("declared", res22_decl)):
                require(
                    r22["summary"]["justifiedOnNewInputs"]
                    == ["q114.math_model", "q114.export_binding", "q114.sampled_gates"]
                    and r22["summary"]["unknownDependencyCoverage"] == ["q118.direct_samples", "q118.whole_caller"],
                    f"case 22 ({tag22}) expected deleted cycles.rs pin to withhold Q118 justification: {r22['summary']}",
                )
            cases.append(
                compact_case_record("22_q118_deleted_cycles_rs_pin_unknown_coverage", "reviewer_control", res22_snap)
            )
        verify_restored("22_q118_deleted_cycles_rs_pin")

        # Sub-check 22c: `--strict-receipt-pins` withholds positive reuse on the 4 slices with known baseline gaps,
        # while `q114.math_model` (0 unpinned inputs!) STILL stands `justified_on_new_inputs`!
        _, res22_strict = run_cli_in_process(
            [
                "--prior-root",
                str(REPO_ROOT),
                "--prior-tools",
                str(BASELINE_TOOLS_PATH),
                "--candidate-root",
                str(fixture_dir),
                "--candidate-tools",
                str(BASELINE_TOOLS_PATH),
                "--strict-receipt-pins",
                "--label",
                "22c_strict_receipt_pins_baseline_gaps",
            ],
            out_file,
        )
        require(
            res22_strict["summary"]["justifiedOnNewInputs"] == ["q114.math_model"]
            and res22_strict["summary"]["unknownDependencyCoverage"]
            == ["q114.export_binding", "q114.sampled_gates", "q118.direct_samples", "q118.whole_caller"],
            f"case 22c (--strict-receipt-pins) unexpected summary: {res22_strict['summary']}",
        )
        cases.append(
            compact_case_record("22c_strict_receipt_pins_baseline_gaps", "reviewer_control", res22_strict)
        )

        # ------------------------------------------------------------------
        # 23. Reviewer control (`q143-declared-coverage`): Declared `removedPaths=["lib/src/bmc/bits"]`
        #     directory entry expands against route inventory and blocks all 4 Rust-dependent slices
        # ------------------------------------------------------------------
        cs_rm_dir_path = tmp_dir / "cs-rm-bmc-bits-dir.json"
        cs_rm_dir_path.write_text(
            json.dumps(
                {
                    "schema": "evidence-recheck-change-set/v1",
                    "completeness": "complete_against_prior",
                    "removedPaths": ["lib/src/bmc/bits"],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        _, res23 = run_cli_in_process(
            [
                "--prior-root",
                str(REPO_ROOT),
                "--prior-tools",
                str(BASELINE_TOOLS_PATH),
                "--change-set",
                str(cs_rm_dir_path),
                "--label",
                "23_declared_removed_directory_bmc_bits",
            ],
            out_file,
        )
        require(
            res23["summary"]["justifiedOnNewInputs"] == ["q114.math_model"]
            and res23["summary"]["missingInputBlocksReuse"]
            == ["q114.export_binding", "q114.sampled_gates", "q118.direct_samples", "q118.whole_caller"],
            f"case 23 expected directory removal lib/src/bmc/bits to block 4 Rust slices: {res23['summary']}",
        )
        cases.append(compact_case_record("23_declared_removed_directory_bmc_bits", "reviewer_control", res23))

        # ------------------------------------------------------------------
        # 24. Reviewer control (`q143-declared-coverage`): Dirty `prior_tree` (`Inspect.lean` comment)
        #     with complete declared doc change caught via `modelId` pin cross-check in declared mode
        # ------------------------------------------------------------------
        orig_inspect = (fixture_dir / recheck.LEAN_INSPECT_REL).read_text(encoding="utf-8")
        cs_doc_only_path = tmp_dir / "cs-doc-only.json"
        cs_doc_only_path.write_text(
            json.dumps(
                {
                    "schema": "evidence-recheck-change-set/v1",
                    "completeness": "complete_against_prior",
                    "changedPaths": ["examples/README.md"],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        with temporary_fixture_edits(
            fixture_dir,
            modify_text={recheck.LEAN_INSPECT_REL: orig_inspect + "\n-- dirty prior Inspect.lean\n"},
        ):
            _, res24 = run_cli_in_process(
                [
                    "--prior-root",
                    str(fixture_dir),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--change-set",
                    str(cs_doc_only_path),
                    "--label",
                    "24_declared_mode_dirty_prior_inspect_lean_caught",
                ],
                out_file,
            )
            require(
                res24["summary"]["revalidationRequired"]
                == ["q114.math_model", "q114.export_binding", "q114.sampled_gates"]
                and res24["summary"]["justifiedOnNewInputs"] == ["q118.direct_samples", "q118.whole_caller"],
                f"case 24 expected dirty prior Inspect.lean in declared mode to invalidate Q114 slices: {res24['summary']}",
            )
            cases.append(
                compact_case_record("24_declared_mode_dirty_prior_inspect_lean_caught", "reviewer_control", res24)
            )
        verify_restored("24_declared_mode_dirty_prior_inspect_lean")

        # ------------------------------------------------------------------
        # 25. Reviewer control (`q143-declared-coverage`): Candidate changing
        #     `recipe.parameters.cycleSize` (3 -> 4) requires revalidation on `q114.math_model`
        #     while preserving historical `cycleSize = 3` retention
        # ------------------------------------------------------------------
        param_edited_recipe = copy.deepcopy(orig_recipe)
        param_edited_recipe["parameters"]["cycleSize"] = 4
        with temporary_fixture_edits(
            fixture_dir,
            modify_text={
                recheck.Q114_RECIPE_REL: json.dumps(param_edited_recipe, indent=2, ensure_ascii=False) + "\n"
            },
        ):
            _, res25 = run_cli_in_process(
                [
                    "--prior-root",
                    str(REPO_ROOT),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    "25_recipe_parameter_cycle_size_changed",
                ],
                out_file,
            )
            require(
                res25["summary"]["revalidationRequired"]
                == ["q114.math_model", "q114.export_binding", "q114.sampled_gates"]
                and res25["slices"]["q114.math_model"]["retainableAsHistoricalEvidence"] is True
                and res25["summary"]["justifiedOnNewInputs"] == ["q118.direct_samples", "q118.whole_caller"],
                f"case 25 expected recipe.parameters.cycleSize=4 to require Q114 revalidation: {res25['summary']}",
            )
            cases.append(compact_case_record("25_recipe_parameter_cycle_size_changed", "reviewer_control", res25))
        verify_restored("25_recipe_parameter_cycle_size_changed")

        # ------------------------------------------------------------------
        # 26. Reviewer control (`q143-missing-both`): Unpinned route input missing in BOTH
        #     `prior_tree` and `candidate_tree` (`check_trial.py` and `Character.class`)
        # ------------------------------------------------------------------
        vt_no_driver = recheck.VirtualTree(REPO_ROOT, removed={recheck.Q114_DRIVER_REL})
        res26a = recheck.evaluate_recheck(
            prior_tree=vt_no_driver,
            prior_tools=baseline_tools,
            candidate_tree=vt_no_driver,
            candidate_tools=baseline_tools,
            label="26a_missing_in_both_q114_exporter_driver",
        )
        require(
            res26a["summary"]["missingInputBlocksReuse"] == ["q114.export_binding", "q114.sampled_gates"]
            and res26a["summary"]["justifiedOnNewInputs"]
            == ["q114.math_model", "q118.direct_samples", "q118.whole_caller"],
            f"case 26a expected missing check_trial.py in both trees to block Q114 bridge slices: {res26a['summary']}",
        )
        cases.append(
            compact_case_record("26a_missing_in_both_q114_exporter_driver", "reviewer_control", res26a)
        )

        vt_no_char_model = recheck.VirtualTree(
            REPO_ROOT, removed={"lib/models/classes/java/lang/Character.class"}
        )
        res26b = recheck.evaluate_recheck(
            prior_tree=vt_no_char_model,
            prior_tools=baseline_tools,
            candidate_tree=vt_no_char_model,
            candidate_tools=baseline_tools,
            label="26b_missing_in_both_embedded_character_class",
        )
        require(
            res26b["summary"]["justifiedOnNewInputs"] == ["q114.math_model"]
            and res26b["summary"]["missingInputBlocksReuse"]
            == ["q114.export_binding", "q114.sampled_gates", "q118.direct_samples", "q118.whole_caller"],
            f"case 26b expected missing Character.class in both trees to block all 4 Rust slices: {res26b['summary']}",
        )
        cases.append(
            compact_case_record("26b_missing_in_both_embedded_character_class", "reviewer_control", res26b)
        )

        # ------------------------------------------------------------------
        # 27. Reviewer control (`q143-pin-disagreement`): Competing pins across Q114 & Q118
        #     (never masked by dict.update / setdefault)
        # ------------------------------------------------------------------
        zero_q114_cycles = copy.deepcopy(orig_q114_res)
        zero_q114_cycles["revision"]["sourceSha256"]["lib/src/bmc/bits/cycles.rs"] = "0" * 64
        with temporary_fixture_edits(
            fixture_dir,
            modify_text={recheck.Q114_RESULTS_REL: json.dumps(zero_q114_cycles, indent=2) + "\n"},
        ):
            _, res27a = run_cli_in_process(
                [
                    "--prior-root",
                    str(fixture_dir),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    "27a_q114_only_cycles_rs_zero_pin_disagreement",
                ],
                out_file,
            )
            require(
                res27a["summary"]["justifiedOnNewInputs"]
                == ["q114.math_model", "q118.direct_samples", "q118.whole_caller"]
                and res27a["summary"]["revalidationRequired"] == ["q114.export_binding", "q114.sampled_gates"]
                and any(
                    c["path"] == "lib/src/bmc/bits/cycles.rs"
                    for c in res27a["observedDiff"]["crossReceiptPinConflicts"]
                ),
                f"case 27a expected Q114-only cycles.rs zero pin to invalidate Q114 bridge slices: {res27a['summary']}",
            )
            cases.append(
                compact_case_record("27a_q114_only_cycles_rs_zero_pin_disagreement", "reviewer_control", res27a)
            )
        verify_restored("27a_q114_only_cycles_rs_zero_pin_disagreement")

        zero_q118_lib_src = copy.deepcopy(orig_q118_res)
        zero_q118_lib_src["revision_equivalence"]["git_objects_at_head"]["lib/src"] = "0" * 40
        with temporary_fixture_edits(
            fixture_dir,
            modify_text={recheck.Q118_RESULTS_REL: json.dumps(zero_q118_lib_src, indent=2) + "\n"},
        ):
            _, res27b = run_cli_in_process(
                [
                    "--prior-root",
                    str(fixture_dir),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    "27b_q118_only_lib_src_zero_git_tree_disagreement",
                ],
                out_file,
            )
            require(
                res27b["summary"]["justifiedOnNewInputs"]
                == ["q114.math_model", "q114.export_binding", "q114.sampled_gates"]
                and res27b["summary"]["revalidationRequired"] == ["q118.direct_samples", "q118.whole_caller"]
                and any(
                    c["path"] == "lib/src"
                    for c in res27b["observedDiff"]["crossReceiptPinConflicts"]
                ),
                f"case 27b expected Q118-only lib/src zero pin to invalidate Q118 slices: {res27b['summary']}",
            )
            cases.append(
                compact_case_record(
                    "27b_q118_only_lib_src_zero_git_tree_disagreement", "reviewer_control", res27b
                )
            )
        verify_restored("27b_q118_only_lib_src_zero_git_tree_disagreement")

        # ------------------------------------------------------------------
        # 28. Reviewer controls (`q143-pin-disagreement` & `q143-retained-output`):
        #     missing `lean.tool` (no KeyError), `rustc.version=null` (no AttributeError),
        #     dropped/modified `disposableRust.uninstrumented`, and scratch-preserving `--out`
        # ------------------------------------------------------------------
        no_lean_tool_q114 = copy.deepcopy(orig_q114_res)
        del no_lean_tool_q114["lean"]["tool"]
        with temporary_fixture_edits(
            fixture_dir,
            modify_text={recheck.Q114_RESULTS_REL: json.dumps(no_lean_tool_q114, indent=2) + "\n"},
        ):
            rc28a, res28a = run_cli_in_process(
                [
                    "--prior-root",
                    str(fixture_dir),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    "28a_missing_q114_lean_tool_refused_cleanly",
                ],
                out_file,
            )
            require(
                rc28a == 1 and res28a.get("status") == "invalid_saved_evidence_record",
                f"case 28a expected exit 1 without KeyError when lean.tool is missing: rc={rc28a}",
            )
            cases.append(
                compact_case_record("28a_missing_q114_lean_tool_refused_cleanly", "reviewer_control", res28a)
            )
        verify_restored("28a_missing_q114_lean_tool")

        null_rustc_tools = copy.deepcopy(baseline_tools)
        null_rustc_tools["rustc"] = {"version": None}
        null_rustc_path = tmp_dir / "null-rustc-tools.json"
        null_rustc_path.write_text(json.dumps(null_rustc_tools, indent=2) + "\n", encoding="utf-8")
        _, res28b = run_cli_in_process(
            [
                "--prior-root",
                str(REPO_ROOT),
                "--prior-tools",
                str(BASELINE_TOOLS_PATH),
                "--candidate-root",
                str(fixture_dir),
                "--candidate-tools",
                str(null_rustc_path),
                "--label",
                "28b_candidate_rustc_version_null_blocks_rust_slices",
            ],
            out_file,
        )
        require(
            res28b["summary"]["justifiedOnNewInputs"] == ["q114.math_model"]
            and res28b["summary"]["missingInputBlocksReuse"]
            == ["q114.export_binding", "q114.sampled_gates", "q118.direct_samples", "q118.whole_caller"],
            f"case 28b expected rustc.version=null to block 4 Rust slices cleanly: {res28b['summary']}",
        )
        cases.append(
            compact_case_record(
                "28b_candidate_rustc_version_null_blocks_rust_slices", "reviewer_control", res28b
            )
        )

        no_uninst_q114 = copy.deepcopy(orig_q114_res)
        del no_uninst_q114["disposableRust"]["uninstrumented"]
        with temporary_fixture_edits(
            fixture_dir,
            modify_text={recheck.Q114_RESULTS_REL: json.dumps(no_uninst_q114, indent=2) + "\n"},
        ):
            _, res28c = run_cli_in_process(
                [
                    "--prior-root",
                    str(fixture_dir),
                    "--prior-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--candidate-root",
                    str(fixture_dir),
                    "--candidate-tools",
                    str(BASELINE_TOOLS_PATH),
                    "--label",
                    "28c_dropped_disposable_rust_uninstrumented_blocks_bridge",
                ],
                out_file,
            )
            require(
                res28c["summary"]["justifiedOnNewInputs"]
                == ["q114.math_model", "q118.direct_samples", "q118.whole_caller"]
                and res28c["summary"]["missingInputBlocksReuse"] == ["q114.export_binding", "q114.sampled_gates"]
                and res28c["slices"]["q114.math_model"]["retainableAsHistoricalEvidence"] is True
                and res28c["slices"]["q114.export_binding"]["retainableAsHistoricalEvidence"] is False,
                f"case 28c expected dropped disposableRust.uninstrumented to block Q114 bridge slices: {res28c['summary']}",
            )
            cases.append(
                compact_case_record(
                    "28c_dropped_disposable_rust_uninstrumented_blocks_bridge", "reviewer_control", res28c
                )
            )
        verify_restored("28c_dropped_disposable_rust_uninstrumented")

        # Verify settlingCheck specs preserve retained receipts (`--out` to scratch for Q118, scratch `lean_kernel` / disposable copy for Q114)
        for q118_sl in ("q118.direct_samples", "q118.whole_caller"):
            q118_cmd = res3["slices"][q118_sl]["settlingCheck"]["command"]
            require(
                "--out " in q118_cmd and "q143-new-results.json" in q118_cmd,
                f"{q118_sl} settlingCheck command must pass scratch --out to preserve landed results.json: {q118_cmd}",
            )
        for q114_sl in ("q114.math_model", "q114.export_binding", "q114.sampled_gates"):
            chk_spec = (res7 if q114_sl == "q114.math_model" else res3)["slices"][q114_sl]["settlingCheck"]
            require(
                "registeredFalseProposition.status" not in chk_spec["expectedObservation"],
                f"{q114_sl} expectedObservation must not claim registeredFalseProposition.status is in --verify stdout JSON",
            )

        # ------------------------------------------------------------------
        # 29. Reviewer control (`q143-rust-lock`): Contradictory candidate `rustc.treeSha256`
        #     against `rustc.lockId='tool:rust-stable'` in `input-lock.json` blocks all 4 Rust slices
        #     (plus sub-check on contradictory `jdk.treeSha256`)
        # ------------------------------------------------------------------
        bad_rust_tree_tools = copy.deepcopy(baseline_tools)
        bad_rust_tree_tools["rustc"]["treeSha256"] = "0" * 64
        bad_rust_tree_path = tmp_dir / "bad-rust-tree-tools.json"
        bad_rust_tree_path.write_text(json.dumps(bad_rust_tree_tools, indent=2) + "\n", encoding="utf-8")
        _, res29 = run_cli_in_process(
            [
                "--prior-root",
                str(REPO_ROOT),
                "--prior-tools",
                str(BASELINE_TOOLS_PATH),
                "--candidate-root",
                str(fixture_dir),
                "--candidate-tools",
                str(bad_rust_tree_path),
                "--label",
                "29_contradictory_rustc_lock_tree_blocks_rust_slices",
            ],
            out_file,
        )
        require(
            res29["summary"]["justifiedOnNewInputs"] == ["q114.math_model"]
            and res29["summary"]["missingInputBlocksReuse"]
            == ["q114.export_binding", "q114.sampled_gates", "q118.direct_samples", "q118.whole_caller"],
            f"case 29 expected contradictory rustc.treeSha256 vs tool:rust-stable lock to block 4 Rust slices: {res29['summary']}",
        )
        cases.append(
            compact_case_record(
                "29_contradictory_rustc_lock_tree_blocks_rust_slices", "reviewer_control", res29
            )
        )

        bad_jdk_tree_tools = copy.deepcopy(baseline_tools)
        bad_jdk_tree_tools["jdk"]["treeSha256"] = "0" * 64
        bad_jdk_tree_path = tmp_dir / "bad-jdk-tree-tools.json"
        bad_jdk_tree_path.write_text(json.dumps(bad_jdk_tree_tools, indent=2) + "\n", encoding="utf-8")
        _, res29b = run_cli_in_process(
            [
                "--prior-root",
                str(REPO_ROOT),
                "--prior-tools",
                str(BASELINE_TOOLS_PATH),
                "--candidate-root",
                str(fixture_dir),
                "--candidate-tools",
                str(bad_jdk_tree_path),
                "--label",
                "29b_contradictory_jdk_lock_tree_blocks_jvm_slices",
            ],
            out_file,
        )
        require(
            res29b["summary"]["justifiedOnNewInputs"]
            == ["q114.math_model", "q114.export_binding", "q114.sampled_gates"]
            and res29b["summary"]["missingInputBlocksReuse"] == ["q118.direct_samples", "q118.whole_caller"],
            f"case 29b expected contradictory jdk.treeSha256 vs tool:jdk-25.0.5-8 lock to block 2 JVM slices: {res29b['summary']}",
        )

    checkout_after = snapshot_checkout_digests()
    require(
        checkout_before == checkout_after,
        "repository checkout files changed during control suite!",
    )

    return {
        "schema": "q143-worked-comparison-and-controls/v1",
        "question": "Q143",
        "handoff": "java/evidence-recheck · Edition 1",
        "landedEvidence": {
            "q114Commit": recheck.Q114_LANDED_COMMIT,
            "q118Commit": recheck.Q118_LANDED_COMMIT,
            "commonTrialRevision": recheck.COMMON_TRIAL_REVISION,
        },
        "zeroExternalExecutionVerified": True,
        "checkoutImmutabilityVerified": True,
        "pathComponentTreeOrderControl": sort_order_proof,
        "derivedRouteSummary": res1["derivedRouteSummary"],
        "inventoryAudit": res1["inventoryAudit"],
        "recommendedMinimalEvidenceAdditions": res1["recommendedMinimalEvidenceAdditions"],
        "casesCount": len(cases),
        "cases": cases,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generate", action="store_true", help="Write results/worked-comparison.json")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Run all controls and verify results/worked-comparison.json matches byte-for-byte",
    )
    args = parser.parse_args(argv)
    if not args.generate and not args.check:
        args.check = True

    report = run_suite()
    rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n"

    if args.generate:
        WORKED_RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
        WORKED_RESULTS_PATH.write_text(rendered, encoding="utf-8")
        print(
            json.dumps(
                {
                    "status": "generated",
                    "output": str(WORKED_RESULTS_PATH.relative_to(REPO_ROOT)),
                    "casesCount": report["casesCount"],
                    "zeroExternalExecutionVerified": report["zeroExternalExecutionVerified"],
                    "checkoutImmutabilityVerified": report["checkoutImmutabilityVerified"],
                },
                indent=2,
            )
        )
        return 0

    require(
        WORKED_RESULTS_PATH.is_file(),
        f"missing {WORKED_RESULTS_PATH}; run with --generate first",
    )
    stored = WORKED_RESULTS_PATH.read_text(encoding="utf-8")
    require(
        stored == rendered,
        f"{WORKED_RESULTS_PATH} is out of date with fresh control run; re-run with --generate",
    )
    print(
        json.dumps(
            {
                "status": "ok",
                "verifiedOutput": str(WORKED_RESULTS_PATH.relative_to(REPO_ROOT)),
                "casesCount": report["casesCount"],
                "zeroExternalExecutionVerified": report["zeroExternalExecutionVerified"],
                "checkoutImmutabilityVerified": report["checkoutImmutabilityVerified"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
