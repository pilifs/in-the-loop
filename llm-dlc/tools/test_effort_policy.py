#!/usr/bin/env python3
"""Unit tests for configurable complexity-to-effort mapping, overrides, and merged-subject-effort/v2."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import earlier_work
import effort_policy
import merge_intake
import merge_project
import project_routing

REPO = Path(__file__).resolve().parents[2]
URL = "https://github.com/example/library/pull/42"
PAIR = {"parent": "a" * 40, "fix": "b" * 40}


def _java_subject(paths, *, module="jackson-core", subject_kind="shipped-runtime", method="original-jvm",
                  decision="build-proof", extra=None):
    files = []
    for p in paths:
        entry = {"side": "fix", "path": p, "blob": "1" * 40, "mode": "100644"}
        if module:
            entry["module"] = {"id": module, "type": "jar", "path": "pom.xml", "blob": "2" * 40}
        files.append(entry)
    return {
        "id": "subject-deadbeef1234",
        "subject": subject_kind,
        "consumer": "callers of the shipped API",
        "method": method,
        "decision": decision,
        "minimumInput": "original module, ordered dependencies and observation JVM",
        "rationale": ["The changed Java source belongs to the module's main implementation."],
        "files": files,
        **(extra or {}),
    }


def _prior_record(*, number=10, case="verification/projects/example/library/10/pins", pin=None,
                  state="reported", first_blocker=None, stopped=False, modules=None, components=None,
                  provider=None, entry=None, routing_files=None, families=None, branch="3.x",
                  route_kind="public-comparison", readback_qualified=True, open_claims=0, jdk_tree="jdk-sha"):
    return {
        "number": number,
        "assessment": None,
        "case": case,
        "pin": pin or ["c" * 40, "d" * 40],
        "state": state,
        "firstBlocker": first_blocker,
        "setupStopBlocker": None,
        "setupStopped": False,
        "stopped": stopped,
        "modules": modules if modules is not None else ["jackson-core"],
        "components": components if components is not None else [],
        "provider": provider,
        "entry": entry,
        "routeKind": route_kind,
        "routingFiles": routing_files if routing_files is not None else [],
        "branch": branch,
        "artifactReleaseFamilies": families if families is not None else ["3.x"],
        "setupRequest": "verification/setups/s/request.json",
        "setupRecord": "verification/setups/s/setup-record.json",
        "buildProfile": "package-version-template",
        "jdkTree": jdk_tree,
        "hasOriginalDeployment": readback_qualified,
        "handoffPassed": readback_qualified,
        "callerReadbacks": [{"path": f"{case}/runs/j/observations.json", "blob": "3" * 40, "sides": {"parent": 2, "fix": 2}}] if readback_qualified else [],
        "qualifiedClaims": 2 if readback_qualified else 0,
        "qualifiedControls": 1 if readback_qualified else 0,
        "openClaims": open_claims,
        "formalQualified": 0,
        "readbackQualified": readback_qualified,
        "sideEvidence": {"finite original JVM": 6} if readback_qualified else {},
        "jobs": ["job-1"] if readback_qualified else [],
        "evidenceBlobs": {},
    }


def _ctx(*, prior_records=None, pin=None, number=42, branch="3.x", profile=True, catalog=None, override=None):
    return {
        "repository": "example/library",
        "number": number,
        "branch": branch,
        "releaseFamily": merge_project.release_family(branch),
        "pin": pin or [PAIR["parent"], PAIR["fix"]],
        "imports": [],
        "priorRecords": prior_records or [],
        "catalogExamples": catalog or [],
        "profileAtCutoff": "profile-sha" if profile else None,
        "cutoffRevision": "e" * 40,
        "evidenceCutoff": "2026-12-11T00:00:00Z",
        "override": override,
    }


class EffortPolicyConfig(unittest.TestCase):
    def test_committed_project_config_loads_and_falls_back_to_brief_kinds(self):
        cfg = effort_policy.load_config(REPO)
        self.assertEqual(cfg["policy"], "merged-subject-effort/v2")
        self.assertEqual(cfg["configRef"]["path"], "llm-dlc/effort-policy.json")
        self.assertEqual(len(cfg["configRef"]["sha256"]), 64)
        routine = effort_policy.resolve_tier(REPO, cfg, "routine")
        self.assertEqual(routine["effort"], {"generate": "low", "setup": "high", "domain": "low"})
        self.assertEqual(routine["invocations"]["generate"], {"client": "codex", "model": "gpt-6.2-astra", "effort": "low"})
        self.assertEqual(routine["invocations"]["setup"], {"client": "claude", "model": "claude-opus-5-5", "effort": "high"})
        self.assertEqual(routine["invocations"]["domain"], {"client": "codex", "model": "gpt-6.2-astra", "effort": "low"})
        scope = effort_policy.resolve_tier(REPO, cfg, "scope")
        self.assertEqual(scope["effort"], {"generate": None, "setup": None, "domain": None})
        self.assertEqual(scope["invocations"], {"generate": None, "setup": None, "domain": None})

    def test_custom_config_optional_client_model_and_sha_pin_validation(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            custom = {
                "schema": effort_policy.SCHEMA,
                "policy": effort_policy.POLICY,
                "tiers": {
                    "scope": {"generate": None, "setup": None, "domain": None},
                    "routine": {
                        "generate": {"effort": "low", "client": "claude", "model": "claude-opus-5-5"},
                        "setup": "medium",
                        "domain": {"effort": "low", "session": "fresh"},
                    },
                    "transfer": {"generate": "medium", "setup": "high", "domain": "high"},
                    "novel": {"generate": "high", "setup": "high", "domain": "max"},
                },
            }
            path = root / "effort.json"
            raw = json.dumps(custom).encode()
            path.write_bytes(raw)
            sha = hashlib.sha256(raw).hexdigest()
            cfg = effort_policy.load_config(root, "effort.json", expected_sha256=sha)
            resolved = effort_policy.resolve_tier(root, cfg, "routine")
            self.assertEqual(resolved["invocations"]["generate"], {"client": "claude", "model": "claude-opus-5-5", "effort": "low"})
            self.assertEqual(resolved["invocations"]["setup"]["effort"], "medium")
            self.assertEqual(resolved["invocations"]["domain"]["session"], "fresh")
            with self.assertRaisesRegex(ValueError, "digest differs"):
                effort_policy.load_config(root, "effort.json", expected_sha256="0" * 64)
            # Unsupported client/effort pair (claude + ultra) is rejected on load.
            bad = json.loads(raw)
            bad["tiers"]["novel"]["generate"] = {"effort": "ultra", "client": "claude", "model": "claude-opus-5-5"}
            (root / "bad.json").write_text(json.dumps(bad))
            with self.assertRaisesRegex(ValueError, "unsupported invocation"):
                effort_policy.load_config(root, "bad.json")
            with self.assertRaisesRegex(ValueError, "traverse outside"):
                effort_policy.load_config(root, "../outside.json")

    def test_wave_level_and_per_work_override_precedence_and_cli_parsing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "llm-dlc").mkdir()
            (root / "llm-dlc/effort-policy.json").write_bytes((REPO / "llm-dlc/effort-policy.json").read_bytes())
            request = {
                "effortPolicy": {
                    "config": "llm-dlc/effort-policy.json",
                    "tiers": {"routine": {"generate": "high", "domain": "max"}},
                    "reason": "Fixed-effort control arm for 09-2",
                },
                "effortOverrides": {
                    "core#1847": {"tier": "routine", "reason": "Registration override"},
                },
                "positions": [
                    {
                        "position": "backport-readback",
                        "repository": "core",
                        "number": 1847,
                        "effortOverride": {"effort": {"domain": "high"}, "reason": "Position domain requalification"},
                    }
                ],
            }
            cfg = effort_policy.for_request(
                root, request,
                cli_overrides=["core#1847:generate=low:CLI adjustment", "github:3037907:1825:tier=novel,domain=max:Known race"],
            )
            self.assertEqual(cfg["tiers"]["routine"]["domain"]["effort"], "max")
            self.assertIn("waveOverride", cfg["configRef"])
            ov = effort_policy.match_override(cfg, repo_name="core", identity="github:3037907:1847", number=1847, position="backport-readback")
            resolved = effort_policy.resolve_tier(root, cfg, "transfer", override=ov)
            self.assertEqual(resolved["policyLevel"], "transfer")
            self.assertEqual(resolved["level"], "routine")
            self.assertEqual(resolved["effort"], {"generate": "low", "setup": "high", "domain": "high"})
            self.assertEqual(resolved["override"]["source"], "cli")
            self.assertIn("CLI adjustment", resolved["override"]["reason"])
            ov_gh = effort_policy.match_override(cfg, repo_name="core", identity="github:3037907:1825", number=1825)
            self.assertEqual(ov_gh["tier"], "novel")
            self.assertEqual(ov_gh["phases"]["domain"]["effort"], "max")
            # Missing reason on wave tier override is rejected.
            with self.assertRaisesRegex(ValueError, "reason"):
                effort_policy.for_request(root, {"effortPolicy": {"tiers": {"routine": {"domain": "max"}}}})


class MergedSubjectEffortV2(unittest.TestCase):
    def test_routine_is_assigned_for_exact_and_same_family_qualified_precedents(self):
        cfg = effort_policy.load_config(REPO)
        # 1) Exact indexed comparison with qualified readback -> routine.
        subj = _java_subject(["src/main/java/tools/jackson/core/Base64Variant.java"])
        exact = _prior_record(number=42, pin=[PAIR["parent"], PAIR["fix"]],
                              provider="tools.jackson.core.Base64Variant", components=["Base64Variant"])
        rated = merge_project.rating(subj, context=_ctx(prior_records=[exact]), policy_cfg=cfg, root=REPO)
        self.assertEqual(rated["policy"], "merged-subject-effort/v2")
        self.assertEqual(rated["level"], "routine")
        self.assertEqual(rated["confidence"], "high")
        self.assertEqual(rated["effort"], {"generate": "low", "setup": "high", "domain": "low"})
        self.assertEqual(rated["precedentBasis"]["exactQualified"], [exact["case"]])

        # 2) Fresh unseen PR on the same module, release family, and package+class -> routine.
        fresh = _prior_record(number=1674, pin=["1" * 40, "2" * 40],
                              provider="tools.jackson.core.Base64Variant", components=["Base64Variant"], families=["3.x"])
        rated_fresh = merge_project.rating(subj, context=_ctx(prior_records=[fresh], number=1845, branch="3.x"), policy_cfg=cfg, root=REPO)
        self.assertEqual(rated_fresh["level"], "routine")
        self.assertEqual(rated_fresh["confidence"], "high")
        self.assertEqual(rated_fresh["precedentBasis"]["componentQualified"], [fresh["case"]])

        # 3) Multi-file PR where only one class is covered -> stays transfer, naming uncovered class.
        multi = _java_subject([
            "src/main/java/tools/jackson/core/Base64Variant.java",
            "src/main/java/tools/jackson/core/ContentReference.java",
        ])
        rated_multi = merge_project.rating(multi, context=_ctx(prior_records=[fresh], number=1849, branch="3.x"), policy_cfg=cfg, root=REPO)
        self.assertEqual(rated_multi["level"], "transfer")
        self.assertIn("ContentReference", rated_multi["projectExperience"]["closestMismatch"])

        # 4) Cross-family / cross-namespace match (3.x precedent for 2.x PR like #1846 -> #1847) -> stays transfer.
        backport = _java_subject(["src/main/java/com/fasterxml/jackson/core/filter/FilteringParserDelegate.java"])
        prec_3x = _prior_record(number=1846, provider="tools.jackson.core.filter.FilteringParserDelegate",
                                components=["FilteringParserDelegate"], families=["3.x"], branch="3.1")
        rated_bp = merge_project.rating(backport, context=_ctx(prior_records=[prec_3x], number=1847, branch="2.x"), policy_cfg=cfg, root=REPO)
        self.assertEqual(rated_bp["level"], "transfer")
        self.assertEqual(rated_bp["confidence"], "medium")
        self.assertIn("1846", rated_bp["projectExperience"]["closestMismatch"])

        # 5) Earlier review without a qualified readback cannot yield routine.
        unqualified = _prior_record(number=1674, provider="tools.jackson.core.Base64Variant",
                                    components=["Base64Variant"], readback_qualified=False)
        rated_unqual = merge_project.rating(subj, context=_ctx(prior_records=[unqualified], number=1845), policy_cfg=cfg, root=REPO)
        self.assertEqual(rated_unqual["level"], "transfer")

    def test_earlier_stops_and_high_consequence_weak_evidence_raise_tier_to_novel(self):
        cfg = effort_policy.load_config(REPO)
        subj = _java_subject(["src/main/java/tools/jackson/core/util/BufferRecycler.java"])
        # 1) Earlier stopped attempt on exact comparison raises to novel without keywords.
        stopped = _prior_record(number=1825, pin=[PAIR["parent"], PAIR["fix"]], state="no published review at cutoff",
                                first_blocker="setup stopped", stopped=True, readback_qualified=False,
                                provider="tools.jackson.core.util.BufferRecycler", components=["BufferRecycler"])
        rated = merge_project.rating(subj, context=_ctx(prior_records=[stopped], number=1825), policy_cfg=cfg, root=REPO)
        self.assertEqual(rated["level"], "novel")
        self.assertEqual(rated["confidence"], "low")
        self.assertEqual(rated["effort"], {"generate": "high", "setup": "high", "domain": "max"})
        self.assertTrue(rated["unresolvedObligations"])

        # 2) Earlier stopped attempt on same component with no qualified readback raises to novel.
        comp_stop = _prior_record(number=1800, pin=["1" * 40, "2" * 40], state="reported",
                                  first_blocker="publisher refused readback", stopped=True, readback_qualified=False,
                                  provider="tools.jackson.core.util.BufferRecycler", components=["BufferRecycler"])
        rated_comp = merge_project.rating(subj, context=_ctx(prior_records=[comp_stop], number=1826), policy_cfg=cfg, root=REPO)
        self.assertEqual(rated_comp["level"], "novel")

        # 3) High-consequence subject on module with only stopped attempts and 0 qualified reviews raises to novel.
        other_stop = _prior_record(number=1700, pin=["1" * 40, "2" * 40], state="no published review at cutoff",
                                   stopped=True, readback_qualified=False, modules=["jackson-core"],
                                   provider="tools.jackson.core.OtherClass", components=["OtherClass"])
        rated_mod = merge_project.rating(subj, context=_ctx(prior_records=[other_stop], number=1830), policy_cfg=cfg, root=REPO)
        self.assertEqual(rated_mod["level"], "novel")
        self.assertEqual(rated_mod["consequenceLevel"], "high")

        # 4) Medium-consequence subject on unindexed repo without stops stays transfer; high-consequence runtime-deployment without baseline is novel.
        res_subj = _java_subject(["src/main/resources/config.properties"], module=None,
                                 subject_kind="shipped-resource", method="artifact-check", decision="focused")
        rated_res = merge_project.rating(res_subj, context=_ctx(prior_records=[], profile=False), policy_cfg=cfg, root=REPO)
        self.assertEqual(rated_res["level"], "transfer")
        self.assertEqual(rated_res["consequenceLevel"], "medium")

        dep_subj = _java_subject(["pom.xml"], module="jackson-core",
                                 subject_kind="runtime-deployment", method="artifact-check", decision="build-proof")
        rated_dep_cold = merge_project.rating(dep_subj, context=_ctx(prior_records=[], profile=False), policy_cfg=cfg, root=REPO)
        self.assertEqual(rated_dep_cold["level"], "novel")
        rated_dep_warm = merge_project.rating(dep_subj, context=_ctx(prior_records=[], profile=True), policy_cfg=cfg, root=REPO)
        self.assertEqual(rated_dep_warm["level"], "transfer")

    def test_keywords_in_changed_java_lines_do_not_trigger_novel_while_structural_subjects_do(self):
        cfg = effort_policy.load_config(REPO)
        before = "class POJONode { Number value; }\n"
        after = (
            "import java.util.concurrent.atomic.AtomicInteger;\n"
            "import java.util.concurrent.ConcurrentHashMap;\n"
            "// concurrent race condition atomically synchronized compareAndSet\n"
            "class POJONode { Number value; Object m = ConcurrentHashMap.class; }\n"
        )
        pkt = {
            "url": URL,
            "revisions": PAIR,
            "trees": {"parent": "1" * 40, "fix": "2" * 40},
            "files": [{
                "status": "M",
                "parent": {"path": "src/main/java/tools/jackson/databind/node/POJONode.java", "blob": "a" * 40, "mode": "100644", "text": before},
                "fix": {"path": "src/main/java/tools/jackson/databind/node/POJONode.java", "blob": "b" * 40, "mode": "100644", "text": after},
            }],
            "packaging": {},
        }
        routed = project_routing.classify(pkt)
        row, = routed["rows"]
        self.assertEqual(row["subject"], "shipped-runtime")
        self.assertEqual(row["method"], "original-jvm")
        rated = merge_project.rating(row, context=_ctx(prior_records=[]), policy_cfg=cfg, root=REPO)
        self.assertEqual(rated["level"], "transfer")

        # Structural unresolved and unparseable packaging still rate novel.
        unresolved = _java_subject(["mystery.bin"], module=None, subject_kind="unresolved", method="unknown", decision="open")
        self.assertEqual(merge_project.rating(unresolved, context=_ctx(), policy_cfg=cfg, root=REPO)["level"], "novel")
        bad_pom = _java_subject(["src/main/java/C.java"], module=None, extra={"packagingToInspect": {"path": "pom.xml", "blob": "9" * 40}})
        self.assertEqual(merge_project.rating(bad_pom, context=_ctx(), policy_cfg=cfg, root=REPO)["level"], "novel")
        bench = _java_subject(["jmh/src/main/java/Bench.java"], subject_kind="benchmark", method="benchmark", decision="focused")
        self.assertEqual(merge_project.rating(bench, context=_ctx(), policy_cfg=cfg, root=REPO)["level"], "novel")

    def test_earlier_work_file_matching_respects_package_namespace(self):
        rec = {"provider": "tools.jackson.core.filter.FilteringParserDelegate", "components": ["FilteringParserDelegate"], "routingFiles": []}
        self.assertEqual(earlier_work.matches_subject_file(rec, "src/main/java/tools/jackson/core/filter/FilteringParserDelegate.java"), "provider-class")
        self.assertEqual(earlier_work.matches_subject_file(rec, "src/main/java/com/fasterxml/jackson/core/filter/FilteringParserDelegate.java"), "component-name")

    def test_declaration_resolves_settings_from_tier_and_position_override(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "llm-dlc").mkdir()
            (root / "llm-dlc/effort-policy.json").write_bytes((REPO / "llm-dlc/effort-policy.json").read_bytes())
            cfg = effort_policy.for_request(root, {
                "positions": [{
                    "position": "p1", "repository": "core", "number": 1847, "tier": "routine",
                    "effortOverride": {"effort": {"domain": "high"}, "reason": "Requalify 2.x namespace"},
                }]
            })
            roster = {"currentName": "FasterXML/jackson-core"}
            origin = {"merge": "github:3037907:1847"}
            pos = {"position": "p1", "repository": "core", "number": 1847, "tier": "routine",
                   "effortOverride": {"effort": {"domain": "high"}, "reason": "Requalify 2.x namespace"}}
            resolved = merge_intake._position_settings(root, {"positions": [pos]}, pos, origin, roster, cfg)
            self.assertEqual(resolved["generate"]["effort"], "low")
            self.assertEqual(resolved["setup"]["effort"], "high")
            self.assertEqual(resolved["domain"]["effort"], "high")
            self.assertEqual(resolved["domain"]["session"], "fresh")
            # Contradictory explicit settings vs effortOverride is rejected.
            bad_pos = {**pos, "settings": {"domain": {"client": "codex", "model": "gpt-6.2-astra", "effort": "low"}}}
            with self.assertRaisesRegex(ValueError, "disagrees with effortOverride"):
                merge_intake._position_settings(root, {"positions": [bad_pos]}, bad_pos, origin, roster, cfg)


if __name__ == "__main__":
    unittest.main()
