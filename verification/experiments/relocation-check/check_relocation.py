#!/usr/bin/env python3
"""Fast isolated verification suite for the Q204 relocation-check validator.

Runs offline in < 4 seconds with zero Cargo invocations and zero writes inside the
repository checkout. Temporary directories for physical-JVM differential checks and
second-tree filesystem replay are created strictly under `~/.cache/in-the-loop/`
(or a non-`/tmp`, non-checkout `TMPDIR`) and deleted on exit.
"""
from __future__ import annotations

import ast
import copy
import hashlib
import io
import json
from pathlib import Path
import shutil
import sys
import unittest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import extract_relocations  # noqa: E402
import validate_relocation  # noqa: E402


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class RelocationValidatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.requests_dir = HERE / "requests"
        cls.artifacts_dir = HERE / "artifacts"
        cls.summary_path = HERE / "results" / "relocation-summary.json"
        cls.saved_summary = json.loads(cls.summary_path.read_text())
        cls.loaded_cases: dict[
            str,
            tuple[
                dict,
                validate_relocation.ProviderUnit,
                list[validate_relocation.ProviderUnit],
                list[validate_relocation.ProviderUnit],
                dict[str, bytes],
            ],
        ] = {}
        for req_path in sorted(cls.requests_dir.glob("*.json")):
            req = json.loads(req_path.read_text())
            old_b, old_libs, new_cp, reloc_map = validate_relocation.load_units_from_request(req_path, req)
            cls.loaded_cases[req["requestId"]] = (req, old_b, old_libs, new_cp, reloc_map)

    def test_validator_is_pure_python_stdlib_with_zero_external_imports(self) -> None:
        src = (HERE / "validate_relocation.py").read_text()
        tree = ast.parse(src, filename="validate_relocation.py")
        imported_roots: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported_roots.add(alias.name.split(".", 1)[0])
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0)
                assert node.module is not None
                imported_roots.add(node.module.split(".", 1)[0])
        non_stdlib = imported_roots - set(sys.stdlib_module_names) - {"__future__"}
        self.assertEqual(non_stdlib, set())
        self.assertNotIn("extract_relocations", imported_roots)
        self.assertNotIn("validate_lift", imported_roots)

    def test_genuine_provider_order_closures_shared_utf8_and_extra_copies(self) -> None:
        self.assertEqual(set(self.loaded_cases.keys()), {"order-alpha-first", "order-beta-first"})

        expected_winner = {
            "order-alpha-first": ("old_lib_alpha", "old_lib_beta"),
            "order-beta-first": ("old_lib_beta", "old_lib_alpha"),
        }

        for cid, (win_pid, shad_pid) in expected_winner.items():
            req, old_b, old_libs, new_cp, reloc_map = self.loaded_cases[cid]
            res = validate_relocation.validate_relocation(
                old_build=old_b,
                old_libraries=old_libs,
                new_classpath=new_cp,
                relocated_classes=reloc_map,
                request=req,
                verify_pins=True,
            )
            self.assertEqual(res["verdict"], "accepted", f"{cid}: {res}")
            self.assertEqual(res["exitCode"], 0)
            self.assertTrue(res["artifacts"]["classBytePinsVerified"])
            self.assertTrue(res["artifacts"]["provenanceMetadataRecorded"])

            csum = res["closureSummary"]
            self.assertEqual(
                csum["entryReachableClasses"],
                ["app/OrderScorer", "dep/Hop1", "dep/OldOnlyLeaf", "dep/PolicyAbort", "dep/ProviderCodec", "dep/Token"],
            )
            self.assertEqual(csum["intentionallyExtraFromOldBuild"], ["app/ExtraBuildHelper"])
            self.assertEqual(csum["intentionallyExtraFromUtf8Mention"], ["dep/MentionedOnlyByLiteral"])
            self.assertEqual(csum["uncopiedUnreferencedOldLibraryClasses"], ["dep/UnreferencedLib"])
            self.assertEqual(csum["newOnlyAbsentClasses"], ["newonly/FutureGate"])
            self.assertEqual(csum["newOnlyReferencedByCopiedClasses"], ["newonly/FutureGate"])

            inv = res["inventoryTotals"]
            self.assertEqual(inv["classesChecked"], 8)
            self.assertEqual(inv["unaccountedEmittedClasses"], 0)
            self.assertEqual(inv["unaccountedInstructions"], 0)
            self.assertEqual(inv["catchTypesChecked"], 1)

            codec_bind = next(b for b in res["providerBindings"] if b["internalName"] == "dep/ProviderCodec")
            self.assertEqual(codec_bind["selectedProvider"], win_pid)
            self.assertEqual([s["provider"] for s in codec_bind["shadowedOldProviders"]], [shad_pid])

            leaf_bind = next(b for b in res["providerBindings"] if b["internalName"] == "dep/OldOnlyLeaf")
            self.assertTrue(leaf_bind["oldOnlyClass"])

            # Verify genuine shared CONSTANT_Utf8 entries in input `app/OrderScorer` (`dep/ProviderCodec` & `Ldep/Token;`).
            shared_texts = {row["originalText"]: row for row in res["sharedUtf8ClassAndStringEntries"]}
            self.assertIn("dep/ProviderCodec", shared_texts)
            self.assertTrue(shared_texts["dep/ProviderCodec"]["sharedWith"]["classEntries"])
            self.assertIn("Ldep/Token;", shared_texts)
            self.assertEqual(shared_texts["Ldep/Token;"]["sharedWith"]["memberDescriptors"], ["field:lastToken"])

    def test_caller_owned_provider_order_duplicate_keys_and_saved_verification(self) -> None:
        self.assertEqual(extract_relocations.verify_saved_evidence(HERE), 2)
        req_path = self.requests_dir / "order-alpha-first.json"
        base_req = json.loads(req_path.read_text())

        # 1. Reversing caller-owned `oldLibraryOrder` in the request (without changing the bundle!) flips expected provider
        #    to `old_lib_beta` and catches `order-alpha-first`'s relocated `ProviderCodec` as wrong provider!
        flipped_req = copy.deepcopy(base_req)
        flipped_req["oldLibraryOrder"] = ["old_lib_core", "old_lib_beta", "old_lib_alpha"]
        ob, olibs, ncp, rmap = validate_relocation.load_units_from_request(req_path, flipped_req)
        self.assertEqual([u.provider_id for u in olibs], ["old_lib_core", "old_lib_beta", "old_lib_alpha"])
        fres = validate_relocation.validate_relocation(
            old_build=ob,
            old_libraries=olibs,
            new_classpath=ncp,
            relocated_classes=rmap,
            request=flipped_req,
            verify_pins=True,
        )
        self.assertEqual((fres["verdict"], fres["exitCode"], fres["category"]), ("mismatch", 1, "operation_mismatch"))

        # 2. Missing pins or missing explicit provider order rejected when verify_pins=True.
        no_order_req = copy.deepcopy(base_req)
        del no_order_req["oldLibraryOrder"]
        nres = validate_relocation.validate_relocation(
            old_build=ob,
            old_libraries=olibs,
            new_classpath=ncp,
            relocated_classes=rmap,
            request=no_order_req,
            verify_pins=True,
        )
        self.assertEqual((nres["verdict"], nres["category"]), ("mismatch", "missing_pin"))

        # 3. Duplicate providerId rejected (`duplicate_provider_id`).
        dup_res = validate_relocation.validate_relocation(
            old_build=ob,
            old_libraries=[olibs[0], validate_relocation.ProviderUnit(olibs[0].provider_id, {})],
            new_classpath=ncp,
            relocated_classes=rmap,
            request=base_req,
            verify_pins=False,
        )
        self.assertEqual((dup_res["verdict"], dup_res["category"]), ("mismatch", "duplicate_provider_id"))

        # 4. Duplicate class key inside an artifact bundle rejected before dict conversion; duplicate saved case rejected.
        scratch = extract_relocations.create_scratch_dir("lc-5-q204-bundle-check-")
        try:
            for sub in ("requests", "artifacts", "results"):
                shutil.copytree(HERE / sub, scratch / sub)
            self.assertEqual(extract_relocations.verify_saved_evidence(scratch), 2)

            bpath = scratch / "artifacts" / "order-alpha-first.artifact.json"
            bdata = json.loads(bpath.read_text())
            bdata["relocatedClasses"].append(copy.deepcopy(bdata["relocatedClasses"][0]))
            bpath.write_text(json.dumps(bdata))
            with self.assertRaisesRegex(validate_relocation.InvalidClassFileError, "duplicate class key"):
                validate_relocation.load_units_from_request(
                    scratch / "requests" / "order-alpha-first.json",
                    json.loads((scratch / "requests" / "order-alpha-first.json").read_text()),
                )

            # Restore bundle, then overwrite beta with alpha (fixing IDs) -> caught by provider order & distinct digest checks.
            shutil.copy2(HERE / "artifacts" / "order-alpha-first.artifact.json", bpath)
            dup_req = json.loads((scratch / "requests" / "order-alpha-first.json").read_text())
            dup_req["requestId"] = "order-beta-first"
            dup_req["artifactBundle"] = "../artifacts/order-beta-first.artifact.json"
            (scratch / "requests" / "order-beta-first.json").write_text(json.dumps(dup_req))
            with self.assertRaisesRegex(ValueError, "oldLibraryOrder|ProviderCodec"):
                extract_relocations.verify_saved_evidence(scratch)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_harmless_cp_renumbering_and_debug_strip_accepted(self) -> None:
        req, ob, olibs, ncp, rmap = self.loaded_cases["order-alpha-first"]
        hmap = dict(rmap)
        hmap["before/dep/ProviderCodec"] = extract_relocations.shift_and_renumber_constant_pool(
            rmap["before/dep/ProviderCodec"], pad_count=7
        )
        hmap["before/app/OrderScorer"] = extract_relocations.shift_and_renumber_constant_pool(
            rmap["before/app/OrderScorer"], pad_count=5
        )
        hreq = copy.deepcopy(req)
        hreq["pins"]["relocatedClassSha256"] = {k: sha256_bytes(v) for k, v in sorted(hmap.items())}
        res = validate_relocation.validate_relocation(
            old_build=ob,
            old_libraries=olibs,
            new_classpath=ncp,
            relocated_classes=hmap,
            request=hreq,
            verify_pins=True,
        )
        self.assertEqual((res["verdict"], res["exitCode"]), ("accepted", 0))
        self.assertGreaterEqual(res["inventoryTotals"]["harmlessEncodingOrPoolDiffs"], 20)

    def test_all_seven_behavioral_mismatches_with_fresh_digests_and_jvm_corroboration(self) -> None:
        alpha_req, ob, olibs, ncp, alpha_rmap = self.loaded_cases["order-alpha-first"]
        _, _, _, _, beta_rmap = self.loaded_cases["order-beta-first"]

        m1 = dict(alpha_rmap)
        m1["before/dep/ProviderCodec"] = beta_rmap["before/dep/ProviderCodec"]

        m2 = dict(alpha_rmap)
        del m2["before/dep/OldOnlyLeaf"]

        m3 = dict(alpha_rmap)
        m3["before/app/OrderScorer"] = extract_relocations.redirect_string_literal_to_renamed_utf8(
            alpha_rmap["before/app/OrderScorer"], "dep/ProviderCodec", "before/dep/ProviderCodec"
        )

        m4 = dict(alpha_rmap)
        m4["before/dep/Hop1"] = extract_relocations.replace_utf8_text_in_class_pool(
            alpha_rmap["before/dep/Hop1"], "before/dep/ProviderCodec", "dep/ProviderCodec"
        )

        m5 = dict(alpha_rmap)
        m5["before/app/OrderScorer"] = extract_relocations.replace_utf8_text_in_class_pool(
            alpha_rmap["before/app/OrderScorer"], "before/newonly/FutureGate", "newonly/FutureGate"
        )

        m6 = dict(alpha_rmap)
        m6["before/app/OrderScorer"] = extract_relocations.replace_utf8_text_in_class_pool(
            alpha_rmap["before/app/OrderScorer"], "before/dep/PolicyAbort", "dep/PolicyAbort"
        )

        # Reviewer lc-r-5's independent transitive method-edge perturbation (`adjust -> bonus_` on `before/dep/OldOnlyLeaf`):
        m7 = dict(alpha_rmap)
        m7["before/dep/Hop1"] = extract_relocations.replace_utf8_text_in_class_pool(
            alpha_rmap["before/dep/Hop1"], "adjust", "bonus_"
        )

        # M8: emitting a `.class` file for absent new-only `before/newonly/FutureGate`.
        m8 = dict(alpha_rmap)
        new_lib_unit = next(u for u in ncp if u.provider_id == "new_lib")
        m8["before/newonly/FutureGate"] = extract_relocations.replace_utf8_text_in_class_pool(
            new_lib_unit.classes["newonly/FutureGate"], "newonly/FutureGate", "before/newonly/FutureGate"
        )

        specs = [
            ("M1", m1, "operation_mismatch"),
            ("M2", m2, "missing_relocated_class"),
            ("M3", m3, "altered_string_literal"),
            ("M4", m4, "wrong_rewritten_reference"),
            ("M5", m5, "wrong_rewritten_reference"),
            ("M6", m6, "wrong_catch_type"),
            ("M7-reviewer-edge", m7, "wrong_rewritten_reference"),
            ("M8-absent-emitted", m8, "absent_new_only_class_emitted"),
        ]
        for label, mut_map, exp_cat in specs:
            with self.subTest(control=label):
                mreq = copy.deepcopy(alpha_req)
                mreq["pins"]["relocatedClassSha256"] = {k: sha256_bytes(v) for k, v in sorted(mut_map.items())}
                res = validate_relocation.validate_relocation(
                    old_build=ob,
                    old_libraries=olibs,
                    new_classpath=ncp,
                    relocated_classes=mut_map,
                    request=mreq,
                    verify_pins=True,
                )
                self.assertEqual((res["verdict"], res["exitCode"], res["category"]), ("mismatch", 1, exp_cat), f"{label}: {res}")

        # Physical JVM check in scratch comparing genuine alpha, genuine beta, M4 (cross-version leak), and M7 (reviewer edge):
        scratch = extract_relocations.create_scratch_dir("lc-5-q204-jvm-unit-")
        try:
            drv_dir, _ = extract_relocations.compile_java_unit(
                scratch, "drv", {"drv/RelocationCorroborator.java": extract_relocations.JVM_CORROBORATOR_JAVA}
            )
            nb_dir = extract_relocations.write_classes_to_dir(scratch / "new_build", ncp[0].classes)
            nl_dir = extract_relocations.write_classes_to_dir(scratch / "new_lib", ncp[1].classes)

            a_dir = extract_relocations.write_classes_to_dir(scratch / "reloc_alpha", alpha_rmap)
            b_dir = extract_relocations.write_classes_to_dir(scratch / "reloc_beta", beta_rmap)
            m4_dir = extract_relocations.write_classes_to_dir(scratch / "reloc_m4", m4)
            m7_dir = extract_relocations.write_classes_to_dir(scratch / "reloc_m7", m7)

            ja = extract_relocations.run_jvm_probe([a_dir, nb_dir, nl_dir, drv_dir], "side_by_side")["observations"]
            jb = extract_relocations.run_jvm_probe([b_dir, nb_dir, nl_dir, drv_dir], "side_by_side")["observations"]
            jm4 = extract_relocations.run_jvm_probe([m4_dir, nb_dir, nl_dir, drv_dir], "side_by_side")["observations"]
            jm7 = extract_relocations.run_jvm_probe([m7_dir, nb_dir, nl_dir, drv_dir], "side_by_side")["observations"]

            self.assertEqual(ja["SCORE_5"], "RET:1239")
            self.assertEqual(ja["PROBE_NEW_5"], "EXC:java.lang.NoClassDefFoundError")
            self.assertEqual(ja["CODEC_LIT"], "RET:dep/ProviderCodec")
            self.assertEqual(ja["SHA_dep.ProviderCodec"], sha256_bytes(alpha_rmap["before/dep/ProviderCodec"]))
            self.assertEqual(ja["NEW_SCORE_5"], "RET:24679")
            self.assertEqual(ja["NEW_PROBE_5"], "RET:5560")
            self.assertEqual(ja["NEW_SHA_app.OrderScorer"], sha256_bytes(ncp[0].classes["app/OrderScorer"]))
            self.assertEqual(ja["NEW_SHA_dep.Hop1"], sha256_bytes(ncp[1].classes["dep/Hop1"]))
            self.assertEqual(ja["NEW_SHA_dep.ProviderCodec"], sha256_bytes(ncp[1].classes["dep/ProviderCodec"]))
            self.assertEqual(ja["NEW_SHA_newonly.FutureGate"], sha256_bytes(ncp[1].classes["newonly/FutureGate"]))

            self.assertEqual(jb["SCORE_5"], "RET:2350")
            self.assertEqual(jb["SHA_dep.ProviderCodec"], sha256_bytes(beta_rmap["before/dep/ProviderCodec"]))

            self.assertEqual(jm4["SCORE_5"], "RET:10039")
            self.assertEqual(jm7["SCORE_5"], "RET:1253")
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_invalid_classfile_unsupported_scope_and_unresolved_linkage_separated(self) -> None:
        alpha_req, ob, olibs, ncp, alpha_rmap = self.loaded_cases["order-alpha-first"]

        # 1. Invalid classfile (exit 2)
        bad_rmap = dict(alpha_rmap)
        bad_rmap["before/dep/Hop1"] = alpha_rmap["before/dep/Hop1"][:-4]
        ires = validate_relocation.validate_relocation(
            old_build=ob,
            old_libraries=olibs,
            new_classpath=ncp,
            relocated_classes=bad_rmap,
            request=alpha_req,
            verify_pins=False,
        )
        self.assertEqual((ires["verdict"], ires["exitCode"]), ("invalid_classfile", 2))

        # 2. Unresolved linkage (exit 4): missing entry point OR missing class from both old and new class paths.
        miss_ep_req = copy.deepcopy(alpha_req)
        miss_ep_req["entryPoints"] = [{"owner": "app/OrderScorer", "name": "noSuchMethod", "descriptor": "(I)I"}]
        l1 = validate_relocation.validate_relocation(
            old_build=ob,
            old_libraries=olibs,
            new_classpath=ncp,
            relocated_classes=alpha_rmap,
            request=miss_ep_req,
            verify_pins=False,
        )
        self.assertEqual((l1["verdict"], l1["exitCode"]), ("unresolved_linkage", 4))

        l2_req = copy.deepcopy(alpha_req)
        l2_req["newClasspathOrder"] = []
        l2 = validate_relocation.validate_relocation(
            old_build=ob,
            old_libraries=olibs,
            new_classpath=[],
            relocated_classes=alpha_rmap,
            request=l2_req,
            verify_pins=False,
        )
        self.assertEqual((l2["verdict"], l2["exitCode"], l2["symbol"]), ("unresolved_linkage", 4, "newonly/FutureGate"))

        # 3. Unsupported scope (exit 3): unnamed package, runtime annotations, reflective Class.forName.
        scratch = extract_relocations.create_scratch_dir("lc-5-q204-scope-")
        try:
            _, u1 = extract_relocations.compile_java_unit(
                scratch, "u1", {"Root.java": "public class Root { public static int f() { return 1; } }"}
            )
            _, u2 = extract_relocations.compile_java_unit(
                scratch, "u2", {"u/Ann.java": "package u; @Deprecated public class Ann { public static int f() { return 1; } }"}
            )
            _, u3 = extract_relocations.compile_java_unit(
                scratch,
                "u3",
                {"u/Refl.java": "package u; public class Refl { public static String f() { return Refl.class.getName(); } }"},
            )
            for umap, owner, desc in [(u1, "Root", "()I"), (u2, "u/Ann", "()I"), (u3, "u/Refl", "()Ljava/lang/String;")]:
                ures = validate_relocation.validate_relocation(
                    old_build=validate_relocation.ProviderUnit("ub", umap),
                    old_libraries=[],
                    new_classpath=[],
                    relocated_classes={},
                    request={"prefix": "before", "entryPoints": [{"owner": owner, "name": "f", "descriptor": desc}]},
                    verify_pins=False,
                )
                self.assertEqual((ures["verdict"], ures["exitCode"]), ("unsupported_scope", 3), f"{owner}: {ures}")
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_second_input_tree_filesystem_directory_mode_replay(self) -> None:
        """Demonstrate replaying `validate_relocation.py` CLI directly on a second filesystem directory tree."""
        scratch = extract_relocations.create_scratch_dir("lc-5-q204-second-tree-")
        try:
            _, old_lib = extract_relocations.compile_java_unit(
                scratch, "old_lib", extract_relocations.SECOND_TREE_SOURCES["old_lib"]
            )
            _, old_bld = extract_relocations.compile_java_unit(
                scratch,
                "old_build",
                extract_relocations.SECOND_TREE_SOURCES["old_build"],
                [scratch / "java-classes" / "old_lib"],
            )
            _, new_lib = extract_relocations.compile_java_unit(
                scratch, "new_lib", extract_relocations.SECOND_TREE_SOURCES["new_lib"]
            )
            _, new_bld = extract_relocations.compile_java_unit(
                scratch,
                "new_build",
                extract_relocations.SECOND_TREE_SOURCES["new_build"],
                [scratch / "java-classes" / "new_lib"],
            )

            # Relocate the 3 old classes (`billing/InvoiceCalc`, `tax/RateLookup`, `tax/LegacySchedule`) under `prev/`
            # in scratch (including preserving shared-UTF8 String literal `"tax/RateLookup"` via appended UTF-8!).
            reloc_dir = scratch / "relocated-prev"
            for iname, blob in {**old_bld, **old_lib}.items():
                # First rename `billing/InvoiceCalc`, `tax/RateLookup`, `tax/LegacySchedule` in UTF-8 entries;
                # for `InvoiceCalc`, restore `CONSTANT_String("tax/RateLookup")` on an appended UTF-8 entry.
                rblob = blob
                for target in ("billing/InvoiceCalc", "tax/RateLookup", "tax/LegacySchedule"):
                    if target.encode() in rblob:
                        rblob = extract_relocations.replace_utf8_text_in_class_pool(rblob, target, f"prev/{target}")
                if iname == "billing/InvoiceCalc":
                    # Append original `"tax/RateLookup"` UTF-8 entry and point CONSTANT_String to it.
                    pcls = validate_relocation.parse_class_bytes(rblob, "tmp")
                    old_cp_count = len(pcls.pool)
                    lit_bytes = b"tax/RateLookup"
                    appended_u = b"\x01" + io.BytesIO(len(lit_bytes).to_bytes(2, "big") + lit_bytes).getvalue()
                    cur = validate_relocation._ByteCursor(rblob, "split")
                    hdr = cur.take(8)
                    cnt = cur.u16()
                    assert cnt == old_cp_count
                    cp_out = bytearray()
                    idx = 1
                    while idx < cnt:
                        t = cur.u8()
                        cp_out.append(t)
                        if t == 1:
                            ln = cur.u16()
                            cp_out.extend(len(b := cur.take(ln)).to_bytes(2, "big") + b)
                            idx += 1
                        elif t == 8:
                            u_i = cur.u16()
                            if pcls.cp_utf8(u_i) == "prev/tax/RateLookup":
                                cp_out.extend(old_cp_count.to_bytes(2, "big"))
                            else:
                                cp_out.extend(u_i.to_bytes(2, "big"))
                            idx += 1
                        elif t in (3, 4, 9, 10, 11, 12, 17, 18):
                            cp_out.extend(cur.take(4))
                            idx += 1
                        elif t in (5, 6):
                            cp_out.extend(cur.take(8))
                            idx += 2
                        elif t in (7, 16, 19, 20):
                            cp_out.extend(cur.take(2))
                            idx += 1
                        elif t == 15:
                            cp_out.extend(cur.take(3))
                            idx += 1
                    rblob = hdr + (cnt + 1).to_bytes(2, "big") + bytes(cp_out) + appended_u + rblob[cur.pos :]

                out_p = reloc_dir / f"prev/{iname}.class"
                out_p.parent.mkdir(parents=True, exist_ok=True)
                out_p.write_bytes(rblob)

            reloc_loaded = validate_relocation._load_dir_classes(reloc_dir)
            req_obj = {
                "requestId": "second-tree-fs-replay",
                "prefix": "prev",
                "oldBuildProvider": "s2_old_build",
                "oldLibraryOrder": ["s2_old_lib"],
                "newClasspathOrder": ["s2_new_build", "s2_new_lib"],
                "oldBuildDir": {"providerId": "s2_old_build", "path": "java-classes/old_build"},
                "oldLibraryDirs": [{"providerId": "s2_old_lib", "path": "java-classes/old_lib"}],
                "newClasspathDirs": [
                    {"providerId": "s2_new_build", "path": "java-classes/new_build"},
                    {"providerId": "s2_new_lib", "path": "java-classes/new_lib"},
                ],
                "relocatedOutputDir": "relocated-prev",
                "entryPoints": [{"owner": "billing/InvoiceCalc", "name": "total", "descriptor": "(I)I"}],
                "pins": {
                    "providerClassSha256": {
                        "s2_old_build": {k: sha256_bytes(v) for k, v in sorted(old_bld.items())},
                        "s2_old_lib": {k: sha256_bytes(v) for k, v in sorted(old_lib.items())},
                        "s2_new_build": {k: sha256_bytes(v) for k, v in sorted(new_bld.items())},
                        "s2_new_lib": {k: sha256_bytes(v) for k, v in sorted(new_lib.items())},
                    },
                    "relocatedClassSha256": {k: sha256_bytes(v) for k, v in sorted(reloc_loaded.items())},
                    "producerRustFiles": {"syntheticSecondTree": "verified"},
                    "toolIdentities": {"python": sys.version.split()[0]},
                },
            }
            req_file = scratch / "second-tree-request.json"
            req_file.write_text(json.dumps(req_obj, indent=2))

            buf = io.StringIO()
            old_out = sys.stdout
            try:
                sys.stdout = buf
                rc = validate_relocation.main(["--request", str(req_file), "--json"])
            finally:
                sys.stdout = old_out
            self.assertEqual(rc, 0, buf.getvalue())
            parsed = json.loads(buf.getvalue())
            self.assertEqual(parsed["verdict"], "accepted")
            self.assertEqual(parsed["closureSummary"]["entryReachableClasses"], ["billing/InvoiceCalc", "tax/LegacySchedule", "tax/RateLookup"])
        finally:
            shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
