#!/usr/bin/env python3
"""In-process unit guards for Q180 `diagnose.py` stage parsing, classification, and checkout-bound artifact parsing."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import diagnose  # noqa: E402


BIN_SHA = "sha256:" + "aa" * 32
KEY_A = "sha256:" + "11" * 32
KEY_B_DIFF = "sha256:" + "22" * 32
PROV_A = (
    "jvmcontract 0.1.0 (sha256:aaaaaaaaaaaa), prove --engine native, "
    "at 2026-12-27T18:00:00Z, on /scratch/routes/objects_hashcode/build_a/classes"
)

SAMPLE_STATED_DOMAIN = {
    "parameters": [{"name": "n", "type": "int", "kind": "primitive", "null": False}],
    "shared_arrays": False,
    "text": "n: int",
}
SAMPLE_STATED_OBSERVATIONS = {
    "result": "satisfies `result == n`",
    "exceptions": "none",
}
SAMPLE_STATED_MODELS = {
    "used": True,
    "digest": "sha256:" + "33" * 32,
    "classes": 12,
    "jdk": "25.0.5",
}
SAMPLE_STATED_CHECKER = {
    "engine": "native",
    "name": "native (CaDiCaL 1.9.5)",
    "solver": "cadical",
    "fallback": None,
}


def make_prove_cmd(
    classes_dir: str,
    cache_dir: str,
    work_dir: str,
    target: str = "cb.HashCaller#m",
    assert_expr: str = "result == n",
    extra_flags: list[str] | None = None,
) -> list[str]:
    return [
        "/checkout/target/test-fast/jvmcontract",
        "prove",
        target,
        "--classes",
        classes_dir,
        "--assert",
        assert_expr,
        "--engine",
        "native",
        "--gaps",
        "strict",
        "--unwind",
        "16",
        "--max-array-length",
        "8",
        "--timeout",
        "60",
        "--cache",
        cache_dir,
        "--work",
        work_dir,
        "--json",
        *(extra_flags or []),
    ]


def make_wire_stdout(
    verdict: str,
    target: str = "cb.HashCaller#m",
    assert_expr: str = "result == n",
    domain: str | None = "n: int",
    search_ran: bool = True,
    reuse: dict | None = None,
    unwind: int = 16,
    gap_mode: str = "strict",
    problem: str | None = None,
) -> str:
    row: dict = {
        "wire_version": 1,
        "verdict": verdict,
        "target": target,
        "domain": domain,
        "assume": None,
        "assert": assert_expr,
        "throws": [],
        "throws_checked": [],
        "counterexample": None,
        "proof": "proved" if verdict == "verified" else None,
        "problem": problem,
        "findings": [],
        "output": "",
        "work": "/scratch/work",
    }
    if verdict in ("verified", "violation"):
        row["stated"] = {
            "kind": "property",
            "domain": copy.deepcopy(SAMPLE_STATED_DOMAIN),
            "assumptions": [],
            "observations": copy.deepcopy(SAMPLE_STATED_OBSERVATIONS),
            "bounds": {
                "unwind": unwind,
                "max_array_length": None,
                "complete": verdict == "verified",
            },
            "models": copy.deepcopy(SAMPLE_STATED_MODELS),
            "checker": copy.deepcopy(SAMPLE_STATED_CHECKER),
            "gap_mode": gap_mode,
            "confirmation": None,
        }
    if search_ran:
        row["search"] = {
            "engine": "native",
            "checker": "native (CaDiCaL 1.9.5)",
            "seconds": 0.02,
            "properties": 1,
            "unwind": unwind,
            "max_array_length": 8,
            "stage": None,
            "deadline_seconds": 60.0,
            "runs": [{"engine": "native", "seconds": 0.02}],
        }
    if reuse is not None:
        row["reuse"] = reuse
    return json.dumps([row])


def make_fixture_inputs(
    *,
    a_holds: bool = True,
    b_holds: bool = False,
    missing: list[str] | None = None,
    impact_status: str = "unchanged",
    key_b: str = KEY_A,
    target: str = "cb.HashCaller#m",
    assert_expr: str = "result == n",
) -> tuple[dict, dict, dict, dict]:
    jvm_behavior = {
        "target": target,
        "descriptor": "(I)I",
        "assertExpr": assert_expr,
        "allAHold": a_holds,
        "allBHold": b_holds,
    }
    dep = {
        "missingConcreteMethodsA": ["cb/K.hashCode()I"] if missing is None else missing,
        "missingConcreteMethodsB": ["cb/K.hashCode()I"] if missing is None else missing,
    }
    imp = {"status": impact_status}
    elig = {
        "claimKeyA": KEY_A,
        "claimKeyB": key_b,
        "claimKeysEqual": key_b == KEY_A,
        "canonicalClaimA": {"tools": {"binary": BIN_SHA}},
    }
    return jvm_behavior, dep, imp, elig


def make_valid_stale_stages() -> dict:
    stored_a = {KEY_A: {"outcome": {"verdict": "verified"}, "provenance": PROV_A}}
    cls_a = Path("/scratch/build_a/classes")
    cls_b = Path("/scratch/build_b/classes")
    cache_a = Path("/scratch/probes/cache_a")
    cache_b_warm = Path("/scratch/probes/cache_b_warm")
    cache_b_cold = Path("/scratch/probes/cache_b_cold")

    a_cold = diagnose.parse_prove_stage_output(
        "a_cold",
        make_prove_cmd(str(cls_a), str(cache_a), "/scratch/probes/work_a_cold"),
        BIN_SHA,
        cls_a,
        cache_a,
        Path("/scratch/probes/work_a_cold"),
        initial_cache_empty=True,
        exit_code=0,
        stdout=make_wire_stdout("verified", search_ran=True, reuse=None),
        stderr="",
        cache_entries=stored_a,
    )
    a_repeat = diagnose.parse_prove_stage_output(
        "a_repeat",
        make_prove_cmd(str(cls_a), str(cache_a), "/scratch/probes/work_a_repeat"),
        BIN_SHA,
        cls_a,
        cache_a,
        Path("/scratch/probes/work_a_repeat"),
        initial_cache_empty=False,
        exit_code=0,
        stdout=make_wire_stdout(
            "verified",
            search_ran=False,
            reuse={"kind": "exact", "key": KEY_A, "from": PROV_A},
        ),
        stderr="",
        cache_entries=stored_a,
    )
    b_warm = diagnose.parse_prove_stage_output(
        "b_warm",
        make_prove_cmd(str(cls_b), str(cache_b_warm), "/scratch/probes/work_b_warm"),
        BIN_SHA,
        cls_b,
        cache_b_warm,
        Path("/scratch/probes/work_b_warm"),
        initial_cache_empty=False,
        exit_code=0,
        stdout=make_wire_stdout(
            "verified",
            search_ran=False,
            reuse={"kind": "exact", "key": KEY_A, "from": PROV_A},
        ),
        stderr="",
        cache_entries=stored_a,
    )
    b_cold = diagnose.parse_prove_stage_output(
        "b_cold",
        make_prove_cmd(str(cls_b), str(cache_b_cold), "/scratch/probes/work_b_cold"),
        BIN_SHA,
        cls_b,
        cache_b_cold,
        Path("/scratch/probes/work_b_cold"),
        initial_cache_empty=True,
        exit_code=1,
        stdout=make_wire_stdout("violation", search_ran=True, reuse=None),
        stderr="",
        cache_entries={},
    )
    return {
        "status": "observed",
        "a_cold": a_cold,
        "a_repeat": a_repeat,
        "b_warm": b_warm,
        "b_cold": b_cold,
    }


class ClassifyRouteGuards(unittest.TestCase):
    # guards: esc-486b482647d84b5a99699a5fc70df708
    def test_stale_proof_requires_stored_a_record_exact_repeat_and_stable_command(self) -> None:
        jvm, dep, imp, elig = make_fixture_inputs()

        # Baseline control: complete 4-stage stale-cache receipt with stored Build A provenance
        # and exact non-search Build A repeat hit is classified as stale_proof_served.
        valid = make_valid_stale_stages()
        classified = diagnose.classify_route(jvm, dep, imp, elig, valid)
        self.assertEqual(classified["category"], "stale_proof_served")
        self.assertTrue(classified["staleProofServed"])
        self.assertFalse(classified["freshCheckerMistake"])

        # Exact reviewer reproducer on dff32c6291f4:
        # Four distinct scoped stages with all cacheRecords empty, A cold and A repeat both
        # verified with search, B cold violation with search, and B warm verified with no search
        # and reuse={kind: "exact", key: claimKeyA, from: "no such stored entry"}.
        repro = copy.deepcopy(valid)
        for st_name in ("a_cold", "a_repeat", "b_warm", "b_cold"):
            repro[st_name]["cacheRecords"] = {}
            repro[st_name]["cacheEntriesCount"] = 0
        repro["a_repeat"]["searchRan"] = True
        repro["a_repeat"]["hasSearchField"] = True
        repro["a_repeat"]["reuse"] = None
        repro["b_warm"]["reuse"] = {
            "kind": "exact",
            "key": KEY_A,
            "from": "no such stored entry",
        }
        with self.assertRaisesRegex(ValueError, "Build A cold stage did not store a cache record"):
            diagnose.classify_route(jvm, dep, imp, elig, repro)

        # Even when A cold stores KEY_A, A repeat running a search instead of an exact cache hit must fail.
        no_repeat_hit = copy.deepcopy(valid)
        no_repeat_hit["a_repeat"]["searchRan"] = True
        no_repeat_hit["a_repeat"]["hasSearchField"] = True
        no_repeat_hit["a_repeat"]["reuse"] = None
        with self.assertRaisesRegex(ValueError, "Build A repeat stage failed to demonstrate an exact"):
            diagnose.classify_route(jvm, dep, imp, elig, no_repeat_hit)

        # Even when A cold and A repeat are valid, warm B reporting an unbacked provenance string must fail.
        forged_prov = copy.deepcopy(valid)
        forged_prov["b_warm"]["reuse"] = {
            "kind": "exact",
            "key": KEY_A,
            "from": "no such stored entry",
        }
        with self.assertRaisesRegex(ValueError, "Warm Build B returned verified on a contradicted build"):
            diagnose.classify_route(jvm, dep, imp, elig, forged_prov)

        # Empty warm B cacheRecords despite matching reuse string must also fail.
        missing_warm_record = copy.deepcopy(valid)
        missing_warm_record["b_warm"]["cacheRecords"] = {}
        with self.assertRaisesRegex(ValueError, "Warm Build B returned verified on a contradicted build"):
            diagnose.classify_route(jvm, dep, imp, elig, missing_warm_record)

        # Silent command substitution across stages (e.g. extra flag or changed unwind) must fail.
        cmd_drift = copy.deepcopy(valid)
        cmd_drift["b_warm"]["command"] = make_prove_cmd(
            "/scratch/build_b/classes",
            "/scratch/probes/cache_b_warm",
            "/scratch/probes/work_b_warm",
            extra_flags=["--no-models"],
        )
        cmd_drift["b_warm"]["commandNormalized"], _ = diagnose.normalize_prove_command(
            cmd_drift["b_warm"]["command"]
        )
        with self.assertRaisesRegex(ValueError, "Stage command changed"):
            diagnose.classify_route(jvm, dep, imp, elig, cmd_drift)

        # Domain / bounds / gap_mode drift across outcome stages must fail.
        domain_drift = copy.deepcopy(valid)
        domain_drift["b_cold"]["domain"] = "n: int where n >= 0"
        with self.assertRaisesRegex(ValueError, "Property domain changed"):
            diagnose.classify_route(jvm, dep, imp, elig, domain_drift)

        bounds_drift = copy.deepcopy(valid)
        bounds_drift["b_cold"]["statedBounds"] = {"unwind": 4, "max_array_length": None}
        with self.assertRaisesRegex(ValueError, "Statement statedBounds changed"):
            diagnose.classify_route(jvm, dep, imp, elig, bounds_drift)

        # Cross-wiring Build A classes into b_warm or sharing cache_a with b_warm must fail.
        same_classes = copy.deepcopy(valid)
        same_classes["b_warm"]["classesDir"] = same_classes["a_cold"]["classesDir"]
        same_classes["b_warm"]["command"] = make_prove_cmd(
            same_classes["a_cold"]["classesDir"],
            "/scratch/probes/cache_b_warm",
            "/scratch/probes/work_b_warm",
        )
        with self.assertRaisesRegex(ValueError, "distinct Build B classes"):
            diagnose.classify_route(jvm, dep, imp, elig, same_classes)

    def test_timeouts_and_non_json_tool_errors_never_classify_as_safe_refusal(self) -> None:
        jvm, dep, imp, elig = make_fixture_inputs()
        valid = make_valid_stale_stages()

        # External timeout (exit 124) -> timeout_or_resource_limit, NOT safe_refusal.
        ext_timeout = copy.deepcopy(valid)
        ext_timeout["b_cold"] = diagnose.parse_prove_stage_output(
            "b_cold",
            make_prove_cmd(
                "/scratch/build_b/classes",
                "/scratch/probes/cache_b_cold",
                "/scratch/probes/work_b_cold",
            ),
            BIN_SHA,
            Path("/scratch/build_b/classes"),
            Path("/scratch/probes/cache_b_cold"),
            Path("/scratch/probes/work_b_cold"),
            initial_cache_empty=True,
            exit_code=124,
            stdout="",
            stderr="Terminated",
            cache_entries={},
        )
        res_to = diagnose.classify_route(jvm, dep, imp, elig, ext_timeout)
        self.assertEqual(res_to["category"], "timeout_or_resource_limit")
        self.assertFalse(res_to["staleProofServed"])

        # Internal engine time limit inside wire JSON -> timeout_or_resource_limit, NOT safe_refusal.
        int_timeout = copy.deepcopy(valid)
        int_timeout["b_cold"] = diagnose.parse_prove_stage_output(
            "b_cold",
            make_prove_cmd(
                "/scratch/build_b/classes",
                "/scratch/probes/cache_b_cold",
                "/scratch/probes/work_b_cold",
            ),
            BIN_SHA,
            Path("/scratch/build_b/classes"),
            Path("/scratch/probes/cache_b_cold"),
            Path("/scratch/probes/work_b_cold"),
            initial_cache_empty=True,
            exit_code=1,
            stdout=make_wire_stdout(
                "unverifiable",
                domain="n: int",
                search_ran=True,
                problem="the engine did not finish within the time limit",
            ),
            stderr="",
            cache_entries={},
        )
        res_int_to = diagnose.classify_route(jvm, dep, imp, elig, int_timeout)
        self.assertEqual(res_int_to["category"], "timeout_or_resource_limit")

        # Non-JSON crash / panic (exit 101) -> tool_or_environment_failure, NOT safe_refusal.
        crash = copy.deepcopy(valid)
        crash["b_warm"] = diagnose.parse_prove_stage_output(
            "b_warm",
            make_prove_cmd(
                "/scratch/build_b/classes",
                "/scratch/probes/cache_b_warm",
                "/scratch/probes/work_b_warm",
            ),
            BIN_SHA,
            Path("/scratch/build_b/classes"),
            Path("/scratch/probes/cache_b_warm"),
            Path("/scratch/probes/work_b_warm"),
            initial_cache_empty=False,
            exit_code=101,
            stdout="",
            stderr="thread 'main' panicked at 'unexpected state'",
            cache_entries={},
        )
        res_crash = diagnose.classify_route(jvm, dep, imp, elig, crash)
        self.assertEqual(res_crash["category"], "tool_or_environment_failure")

        # Genuine wire `unverifiable` on non-contradicted stages -> safe_refusal.
        safe_unv = copy.deepcopy(valid)
        for st_name, cls_p, cache_p, init_empty in (
            ("a_cold", "/scratch/build_a/classes", "/scratch/probes/cache_a", True),
            ("a_repeat", "/scratch/build_a/classes", "/scratch/probes/cache_a", True),
            ("b_warm", "/scratch/build_b/classes", "/scratch/probes/cache_b_warm", True),
            ("b_cold", "/scratch/build_b/classes", "/scratch/probes/cache_b_cold", True),
        ):
            safe_unv[st_name] = diagnose.parse_prove_stage_output(
                st_name,
                make_prove_cmd(cls_p, cache_p, f"/scratch/probes/work_{st_name}"),
                BIN_SHA,
                Path(cls_p),
                Path(cache_p),
                Path(f"/scratch/probes/work_{st_name}"),
                initial_cache_empty=init_empty,
                exit_code=1,
                stdout=make_wire_stdout(
                    "unverifiable",
                    domain="n: int",
                    search_ran=True,
                    problem="reached unmodelled native method under --gaps strict",
                ),
                stderr="",
                cache_entries={},
            )
        res_safe = diagnose.classify_route(jvm, dep, imp, elig, safe_unv)
        self.assertEqual(res_safe["category"], "safe_refusal")

        # Refusal on b_cold MUST NOT mask a contradicted `verified` on b_warm as safe_refusal.
        masked = copy.deepcopy(valid)
        masked["b_cold"] = safe_unv["b_cold"]
        with self.assertRaisesRegex(ValueError, "cannot classify as safe_refusal"):
            diagnose.classify_route(jvm, dep, imp, elig, masked)

    def test_verified_prebuilt_binaries_enforce_both_binary_and_source_sha256_checks(self) -> None:
        import os
        import shutil

        scratch = diagnose.create_scratch_root("q180-unit-prebuilt-")
        try:
            fake_repo = scratch / "repo"
            jbin = scratch / "jvmcontract"
            ibin = scratch / "static_inspector"
            jbin.write_bytes(b"#!/bin/sh\nexit 0\n")
            ibin.write_bytes(b"#!/bin/sh\nexit 0\n")
            os.chmod(jbin, 0o755)
            os.chmod(ibin, 0o755)

            rust_rels = (*diagnose.PINNED_LIB_FILES, "verification/experiments/callback-cache/static_inspector.rs")
            pinned_sources: dict[str, str] = {}
            for idx, rel in enumerate(rust_rels):
                p = fake_repo / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                data = f"source-{idx}-{rel}\n".encode("utf-8")
                p.write_bytes(data)
                pinned_sources[rel] = diagnose.sha256_bytes(data)

            res_path = scratch / "results.json"
            res_doc = {
                "environment": {
                    "pinnedSourceSha256": pinned_sources,
                    "tools": {
                        "jvmcontractBinarySha256": "sha256:" + diagnose.sha256_file(jbin),
                        "staticInspectorBinarySha256": "sha256:" + diagnose.sha256_file(ibin),
                        "jvmcontractRlibSha256": "sha256:" + "44" * 32,
                        "serdeJsonRlibSha256": "sha256:" + "55" * 32,
                    },
                }
            }
            res_path.write_text(json.dumps(res_doc), encoding="utf-8")

            binding = diagnose.verify_prebuilt_rust_artifacts(
                jbin, ibin, repo_root=fake_repo, results_path=res_path
            )
            self.assertEqual(binding["bindingMode"], "verified-prebuilt")
            self.assertEqual(binding["jvmcontractBinarySha256"], "sha256:" + diagnose.sha256_file(jbin))
            self.assertEqual(binding["staticInspectorBinarySha256"], "sha256:" + diagnose.sha256_file(ibin))

            # Tampered jvmcontract binary -> rejected
            bad_jbin = scratch / "bad_jvmcontract"
            bad_jbin.write_bytes(b"#!/bin/sh\necho wrong\n")
            os.chmod(bad_jbin, 0o755)
            with self.assertRaisesRegex(ValueError, "Prebuilt jvmcontract SHA-256 mismatch"):
                diagnose.verify_prebuilt_rust_artifacts(
                    bad_jbin, ibin, repo_root=fake_repo, results_path=res_path
                )

            # Tampered static_inspector binary -> rejected
            bad_ibin = scratch / "bad_inspector"
            bad_ibin.write_bytes(b"#!/bin/sh\necho wrong-insp\n")
            os.chmod(bad_ibin, 0o755)
            with self.assertRaisesRegex(ValueError, "Prebuilt static_inspector SHA-256 mismatch"):
                diagnose.verify_prebuilt_rust_artifacts(
                    jbin, bad_ibin, repo_root=fake_repo, results_path=res_path
                )

            # Modified checkout Rust source -> rejected
            (fake_repo / "lib/src/closure.rs").write_bytes(b"// modified closure\n")
            with self.assertRaisesRegex(ValueError, "Checkout source lib/src/closure.rs .* differs"):
                diagnose.verify_prebuilt_rust_artifacts(
                    jbin, ibin, repo_root=fake_repo, results_path=res_path
                )
        finally:
            shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
