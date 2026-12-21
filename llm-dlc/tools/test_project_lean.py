"""Cheap controls for receipt binding and release admission. Real Lean controls run as jobs."""
import copy
import json
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import project_lean
import project_pr
import case_helpers
from pinned_first_evidence import replay
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
HARDENING = ROOT / "verification/experiments/lean-live-hardening-5"


class LeanReview(unittest.TestCase):
    def test_historical_bridge_grades_come_from_the_archives(self):
        controls = case_helpers.load(HARDENING / "h1_h2_controls.py")
        rows = project_lean.load(HARDENING / "records/h1-controls.json")["dec5HistoricalBridges"]
        for row, expected in zip(rows, ("open", "open", "established"), strict=True):
            self.assertEqual(controls.historical_bridge(row["job"], expected), row)
        with self.assertRaisesRegex(ValueError, "expected established, got open"):
            controls.historical_bridge(rows[0]["job"], "established")

    def test_xxh32_replay_requires_the_registered_history_count(self):
        replay = case_helpers.load(HARDENING / "h5_jvm_replay.py")
        for version in replay.RELEASES:
            recorded = project_lean.load(HARDENING / f"records/h5-jvm-{version}.json")
            self.assertEqual(replay.historical_grid(version), recorded["retainedHistoricalFullGrid"])
        short = SimpleNamespace(stdout="selection net.jpountz.xxhash.StreamingXXHash32JavaSafe\nhistories 0 failures 0\n")
        with tempfile.TemporaryDirectory() as tmp, patch.object(replay, "locate_bundle_jar", return_value=Path("release.jar")), \
                patch.object(replay.app, "resolve_jdk", return_value=Path("jdk")), \
                patch.object(replay.subprocess, "run", return_value=short):
            with self.assertRaisesRegex(ValueError, "unexpected result"):
                replay.replay_release("1.7.1", Path(tmp) / "readback.json")

    def test_second_workspace_requires_each_requested_assessment_once(self):
        reader = case_helpers.load(HARDENING / "readback.py")
        cases = project_lean.load(HARDENING / "records/second-workspace-readback.json")["cases"]
        tracked = [row["review"] for row in cases.values()]
        self.assertEqual(len(reader.selected_cases(tracked, reader.DEFAULT_CASES)), 11)
        with self.assertRaisesRegex(ValueError, "missing assessments"):
            reader.selected_cases(tracked[:-1], reader.DEFAULT_CASES)
        with self.assertRaisesRegex(ValueError, "ambiguous assessment"):
            reader.selected_cases([*tracked, "other/" + tracked[0]], reader.DEFAULT_CASES)

    @cost("tool")
    def test_catalog_excludes_an_attempt_copy_but_keeps_owned_recipes(self):
        import lean
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            subprocess.run(["git","init","-q",root],check=True)
            (root/".gitignore").write_text(".state/\n")
            source = root/"lib/owner/model.lean-recipe.json"
            old = root/"verification/.state/attempts/old/work/lib/model.lean-recipe.json"
            for path in (source,old):
                path.parent.mkdir(parents=True)
                path.write_text('{"id":"owned/v1"}')
            self.assertEqual(lean.catalog(root),{"owned/v1":source})
            subprocess.run(["git","-C",root,"add","lib"],check=True)
            self.assertEqual(lean.catalog(root),{"owned/v1":source})
            other = root/"examples/other/model.lean-recipe.json"
            other.parent.mkdir(parents=True)
            other.write_bytes(source.read_bytes())
            with self.assertRaisesRegex(ValueError,"ambiguous Lean recipe"):
                lean.catalog(root)

    def test_release_url_must_identify_both_revisions(self):
        directory, = ROOT.glob("verification/projects/apache/commons-codec/releases/*/assessments/lean-codec-first-use")
        original = json.loads((directory / "comparison.json").read_bytes())
        self.assertEqual(project_pr.lookup(ROOT,original["url"],original["after"][:8],original["assessment"]),original)
        with self.assertRaisesRegex(project_pr.Problem,"two full original revisions"):
            project_pr.folder({**original,"after":original["before"]})

    def test_published_attempt_never_becomes_a_new_job_input(self):
        from review_preparation import referenced_jobs
        job = "20261201-120000-kernel-control"
        attempts = [{"job":job, "attempt":job + ".001.abcdef"}, {"job":job, "attempt":job + ".002.123456"}]
        self.assertEqual(referenced_jobs(json.dumps(attempts)), {job})
        different = job + ".001.999999"
        self.assertEqual(referenced_jobs(json.dumps([{"job":different}, *attempts])), {job, different})

    def test_java_binding_key_survives_relocated_and_redelivered_evidence(self):
        from lean_application import application_key
        source = {"job":"first","receiptSha256":"first-collector","archiveSha256":"same-packet"}
        fact = {"modelId":"model","side":"fix","revision":"fix-revision","claim":"chunks","domain":"eight",
                "correspondence":"original-bytecode","binderSha256":"binder", "binding":{"transition":source},
                "evidence":{"transition":source,"setupReceipt":"collector-one",
                            "classpath":[{"role":"original","path":"/first/a.jar","sha256":"same-jar"}]}}
        relocated = copy.deepcopy(fact)
        relocated["binding"]["transition"].update(job="second",receiptSha256="second-collector")
        relocated["evidence"].update(setupReceipt="collector-two")
        relocated["evidence"]["classpath"][0]["path"] = "/second/a.jar"
        self.assertEqual(application_key(fact), application_key(relocated))
        relocated["evidence"]["classpath"][0]["sha256"] = "different-jar"
        self.assertNotEqual(application_key(fact), application_key(relocated))

    def test_receipt_names_and_dependency_classes_are_explicit(self):
        kernel = project_lean.kernel
        policy = kernel.load(kernel.POLICY)
        self.assertEqual([kernel.dependency(n,policy) for n in ("propext","sorryAx","XYZ._native.bv_decide.ax_2","Other.assumption")],
                         ["foundational","proof hole","native evaluation","unregistered axiom"])
        pin = kernel.load(kernel.PIN)
        recipe = kernel.load(ROOT / "lib/benchmark/organic-composition/threeten/floor-mod.lean-recipe.json")
        relocated = copy.deepcopy(recipe)
        relocated["modules"][0]["source"] = "another-workspace/FloorMod.lean"
        self.assertEqual(kernel.ident_inputs(recipe,pin),kernel.ident_inputs(relocated,pin))
        relocated["control"]["proposition"] = "0 = 1"
        self.assertNotEqual(kernel.key(kernel.ident_inputs(recipe,pin)),kernel.key(kernel.ident_inputs(relocated,pin)))

    def test_missing_worker_and_unknown_previous_qualifier_cannot_give_credit(self):
        with self.assertRaisesRegex(project_pr.Problem,"another qualifier"):
            replay("changed",ROOT,{}, {}, {}, {})
        side = {"revision":"same-revision","domain":"all signed longs"}
        prior = {"model":{"id":"earlier model"},"sides":{"parent":{"status":"qualified"}}}
        history = {"job":"retry","run":"interrupted","firstBlocker":"worker exceeded its memory limit"}
        project_lean.incomplete_view(prior,{"sides":{"parent":side,"fix":side}},{"declarations":[{"name":"Old.result"}]},history)
        self.assertNotIn("model",prior)
        self.assertEqual(prior["declarations"][0]["status"],"unresolved proof")
        self.assertEqual([s["status"] for s in prior["sides"].values()],["open","open"])
        self.assertEqual(project_lean.stopped_run({"execution":{"status":"out-of-memory","stopped":{"reason":"memory-limit"}}}),"interrupted")
        self.assertEqual(project_lean.stopped_run({"execution":{"status":"failed","stopped":{"reason":"ceiling"}}}),"timeout")
        # Exercise the same projection the normal publisher calls with two collected generations.
        original, = ROOT.glob("verification/projects/threeten/threetenbp/releases/*/assessments/lean-threeten-first-use")
        pair = project_lean.load(original/"comparison.json")
        plan = project_lean.load(original/"plan.json")
        prior = project_lean.load(original/"review.json")
        valid = project_lean.load(original/prior["model"]["path"])
        sides = {name:project_lean.load(original/s["path"]) for name,s in prior["sides"].items()}
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            recipe = Path(plan["route"]["lean"]["recipe"])
            (stage/recipe).parent.mkdir(parents=True)
            (stage/recipe).write_bytes((ROOT/recipe).read_bytes())
            bucket = stage/"verification/batches"
            bucket.mkdir(parents=True)
            (bucket/(plan["verificationBatch"]["name"]+".json")).write_text(json.dumps(
                {"rows":{"first":{"history":[{"job":"original"},{"job":"interrupted"}]}}}))
            def reader(root, job, location):
                receipt = {"status":"passed" if job == "original" else "out-of-memory","sourceCommit":"source",
                           "startedAt":"start","finishedAt":"end","attempt":{"id":job},"summary":"memory limit"}
                return SimpleNamespace(receipt=receipt, raw=b"{}", directory=Path(job))
            with patch.object(project_lean,"JobOutput",side_effect=reader), patch.object(
                    project_lean,"validate_attempt",return_value=(valid,{"sides":sides},{})):
                rendered = project_lean.prepare(stage,pair,plan,{"jobs":[]})
            self.assertEqual(rendered["run"],"interrupted")
            self.assertEqual(rendered["metrics"]["qualifiedSides"],0)
            self.assertIn("model",rendered["attempts"][0]["receipts"])
            self.assertEqual(rendered["firstBlocker"],"memory limit")
            self.assertIn("memory limit",project_lean.render(rendered))
        registration = {"run":"interrupted","control":{"status":"unreached"},"declarations":[{"status":"unresolved proof"}]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"model.json"
            path.write_text(json.dumps(registration))
            with self.assertRaisesRegex(ValueError,"recover model.json"):
                project_lean.kernel.checked(path,"0"*64)

    def test_locked_paths_and_jdk_jar_resolution_survive_private_home(self):
        import hashlib, os
        import lean_application as app
        import lean_kernel as kernel
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            empty_home = base / "empty-home"
            empty_home.mkdir()
            jdk_dir = base / "jdk21"
            (jdk_dir / "lib").mkdir(parents=True)
            mod_bytes = b"fake-jdk-modules"
            (jdk_dir / "lib/modules").write_bytes(mod_bytes)
            mod_sha = hashlib.sha256(mod_bytes).hexdigest()
            jar_dir = base / "readiness-cache"
            jar_dir.mkdir()
            jar_bytes = b"fake-threeten-jar"
            jar_file = jar_dir / "A-threetenbp-parent.jar"
            jar_file.write_bytes(jar_bytes)
            jar_sha = hashlib.sha256(jar_bytes).hexdigest()
            lock = {"entries": [{"id": "tool:jdk-21.0.13-9", "path": "~/.sdkman/candidates/java/nonexistent"}]}

            with patch.dict(os.environ, {"HOME": str(empty_home), "ITL_JDK_ROOT": str(jdk_dir)}, clear=False):
                self.assertEqual(app.resolve_jdk(lock, "tool:jdk-21.0.13-9", mod_sha), jdk_dir)
                cands = kernel.locked_paths("~/.elan/toolchains/test")
                self.assertEqual(cands[0], empty_home / ".elan/toolchains/test")
                self.assertGreaterEqual(len(cands), 2)

            with patch.dict(os.environ, {"HOME": str(empty_home), "JAVA_HOME": str(jdk_dir)}, clear=False):
                os.environ.pop("ITL_JDK_ROOT", None)
                self.assertEqual(app.resolve_jdk(lock, "tool:jdk-21.0.13-9", mod_sha), jdk_dir)

            with patch.dict(os.environ, {"HOME": str(empty_home), "ITL_READINESS_CACHE": str(jar_dir)}, clear=False):
                found = app.resolve_jar("/nonexistent/.cache/in-the-loop/artifacts/A-threetenbp-parent.jar", jar_sha)
                self.assertEqual(found, jar_file)

    @cost("tool")
    def test_wire_frame_and_seed_recipes_register_with_distinct_same_basename_generators(self):
        import lean_kernel as kernel
        catalog = json.loads(subprocess.check_output([sys.executable, ROOT / "jobs/lean.py", "find"]))
        cat = {r["id"]: ROOT / r["path"] for r in catalog["recipes"]}
        expected = {
            "lucene-wire-records/v1": ROOT / "lib/benchmark/beyond-jbmc/wire/wire-records.lean-recipe.json",
            "lucene-frame-induction/v1": ROOT / "lib/benchmark/beyond-jbmc/wire/frame-induction.lean-recipe.json",
            "codec-seed-128/v1": ROOT / "lib/benchmark/beyond-jbmc/extended/seed-128.lean-recipe.json",
        }
        for rid, path in expected.items():
            self.assertEqual(cat[rid], path)
            recipe = kernel.load(path)
            kernel.validate(recipe)
            for mod in recipe["modules"]:
                raw = kernel.module_bytes(ROOT, mod)
                self.assertEqual(kernel.immutable.digest(raw), mod["sha256"])

        frame = kernel.load(expected["lucene-frame-induction/v1"])
        seed = kernel.load(expected["codec-seed-128/v1"])
        frame_gen = frame["modules"][1]
        seed_gen = seed["modules"][1]
        self.assertEqual(frame_gen["name"], "Check")
        self.assertEqual(seed_gen["name"], "Check")
        self.assertNotEqual(frame_gen["sha256"], seed_gen["sha256"])
        self.assertNotEqual(kernel.module_bytes(ROOT, frame_gen), kernel.module_bytes(ROOT, seed_gen))

        bad_univ = copy.deepcopy(kernel.load(expected["lucene-wire-records/v1"]))
        bad_univ["modules"][0]["universes"] = ["bad universe!"]
        with self.assertRaisesRegex(ValueError, "module universes"):
            kernel.validate(bad_univ)
        bad_ctrl_imp = copy.deepcopy(kernel.load(expected["lucene-wire-records/v1"]))
        bad_ctrl_imp["control"]["imports"] = ["bad import!"]
        with self.assertRaisesRegex(ValueError, "control imports"):
            kernel.validate(bad_ctrl_imp)

    def test_wrong_consumer_xxh32_refused_at_plan_and_worker_application(self):
        import lean
        import lean_application as app
        import lean_kernel as kernel
        # A future XXH32 registration cannot make the MurmurHash3 recipe applicable here.
        murmur = kernel.load(ROOT / "lib/benchmark/beyond-jbmc/extended/murmur-stream.lean-recipe.json")
        fake_model = {
            "modelId": "1" * 64,
            "run": "completed",
            "control": {"status": "false proposition rejected"},
            "declarations": [{**d, "status": "checked", "dependencies": {"propext": "foundational"}} for d in murmur["declarations"]],
            "firstBlocker": None,
        }
        side = {
            "side": "parent",
            "revision": "45639f68a3c46df4ddb17ec28ce05738272e3349",
            "algorithm": "xxh32",
            "member": "net/jpountz/xxhash/StreamingXXHash32#update([BII)V",
            "claim": "xxh32-stream",
            "domain": "lz4-java 1.7.1 streaming XXH32 updates",
            "required": [d["name"] for d in murmur["declarations"]],
        }
        res = app.apply(ROOT, murmur, fake_model, side)
        self.assertEqual(res["status"], "inapplicable")
        self.assertIn("xxh32", res["firstBlocker"])
        self.assertIn("murmur3-x86-32", res["firstBlocker"])
        self.assertEqual(res["modelId"], "1" * 64)

        # Submission-time refusal when plan algorithm disagrees with recipe algorithm.
        codec_dir, = ROOT.glob("verification/projects/apache/commons-codec/releases/*/assessments/lean-codec-first-use")
        plan_path = codec_dir / "plan.json"
        plan = kernel.load(plan_path)
        plan["route"]["lean"]["algorithm"] = "xxh32"
        real_load = kernel.load
        with patch.object(kernel, "load", side_effect=lambda p: plan if Path(p) == plan_path else real_load(p)):
            with self.assertRaisesRegex(ValueError, r"inapplicable: xxh32 requires its own registered model"):
                lean.plan_at(plan_path)

    def test_correspondence_blocker_keeps_java_open_while_retaining_verified_binding(self):
        import lean_application as app
        import lean_kernel as kernel
        recipe = kernel.load(ROOT / "lib/benchmark/beyond-jbmc/wire/frame-induction.lean-recipe.json")
        fake_model = {
            "modelId": "2" * 64,
            "run": "completed",
            "control": {"status": "false proposition rejected"},
            "declarations": [{**d, "status": "checked", "dependencies": {"propext": "foundational"}} for d in recipe["declarations"]],
            "firstBlocker": None,
        }
        side = {
            "side": "parent",
            "revision": "e912fdd5b632267a9088507a2a6bcbc75108f381",
            "algorithm": recipe["algorithm"],
            "claim": "frame-seq",
            "domain": "arbitrary valid frame sequences",
            "required": [d["name"] for d in recipe["declarations"]],
        }
        verified = {"bindingVerified": True, "correspondenceBlocker": "arbitrary-sequence Java loop correspondence remains open"}
        with patch.object(app, "wire_frame_binding", return_value=verified):
            res = app.apply(ROOT, recipe, fake_model, side)
        self.assertEqual(res["status"], "open")
        self.assertEqual(res["firstBlocker"], verified["correspondenceBlocker"])
        self.assertTrue(res["evidence"]["bindingVerified"])

    def test_lucene_binds_only_registered_members_and_counts_original_jvm_observations(self):
        import lean_application as app
        case, = ROOT.glob("verification/projects/apache/lucene/releases/*/assessments/h3-lucene-frame-induction")
        reg = project_lean.load(case / "plan.json")["route"]["lean"]
        recipe = project_lean.load(ROOT / reg["recipe"])
        side = reg["sides"]["parent"]
        with patch.object(app, "resolve_jar") as resolve:
            with self.assertRaisesRegex(ValueError, "wire member binding differs"):
                app.wire_frame_binding(ROOT, {**side, "member": "DataInput#readLong()J"}, recipe)
            resolve.assert_not_called()
        with patch.object(app, "_verify_lucene_release", return_value=("lucene-core-8.11.0.jar", {})):
            evidence = app.wire_frame_binding(ROOT, side, recipe)
        self.assertEqual(evidence["physicalObservations"], 4)
        self.assertIn("correspondence remains open", evidence["correspondenceBlocker"])

    def test_publisher_rejects_a_verified_wrapper_with_an_open_java_correspondence(self):
        case, = ROOT.glob("verification/projects/apache/commons-codec/releases/*/assessments/h4-codec-seed-113-114")
        reg = project_lean.load(case / "plan.json")["route"]["lean"]
        recipe = project_lean.load(ROOT / reg["recipe"])
        review = project_lean.load(case / "review.json")
        model = project_lean.load(case / review["model"]["path"])
        app = project_lean.load(case / review["sides"]["fix"]["path"])
        self.assertTrue(app["evidence"]["bindingVerified"])
        self.assertTrue(app["evidence"]["correspondenceBlocker"])
        app.update(status="qualified", firstBlocker=None)
        with self.assertRaisesRegex(project_pr.Problem, "qualification lost a premise"):
            project_lean.validate_qualification(app, reg["sides"]["fix"], recipe, model)

    def test_readback_requires_the_collected_control_grades_and_both_sides(self):
        case, = ROOT.glob("verification/projects/apache/lucene/releases/*/assessments/h3-lucene-broken-import-control")
        review = project_lean.reopen(ROOT, case)
        self.assertEqual(review["control"]["status"], "missing import")
        load = project_lean.load
        for field, changed in (
            ("control", {**review["control"], "status": "false proposition rejected"}),
            ("metrics", {**review["metrics"], "checked": 5}),
            ("primaryOutcome", "covered"),
            ("sides", {"parent": review["sides"]["parent"]}),
        ):
            with self.subTest(field=field), patch.object(
                project_lean, "load", side_effect=lambda p: {**review, field: changed} if p == case / "review.json" else load(p)
            ), self.assertRaisesRegex(project_pr.Problem, "visible"):
                project_lean.reopen(ROOT, case)

    def test_stale_threeten_class_digest_refuses_affected_side(self):
        import lean_application as app
        import lean_kernel as kernel
        floor_dir, = ROOT.glob("verification/projects/threeten/threetenbp/releases/*/assessments/lean-threeten-first-use")
        plan = kernel.load(floor_dir / "plan.json")
        recipe = kernel.load(ROOT / plan["route"]["lean"]["recipe"])
        side = copy.deepcopy(plan["route"]["lean"]["sides"]["parent"])
        side["classSha256"] = "0" * 64
        fake_model = {
            "modelId": "3" * 64,
            "run": "completed",
            "control": {"status": "false proposition rejected"},
            "declarations": [{**d, "status": "checked", "dependencies": {"propext": "foundational"}} for d in recipe["declarations"]],
            "firstBlocker": None,
        }
        fake_decls = (None, {("floorMod", "(JI)I"): (9, bytes.fromhex("1e1c85711c85611c857188ac"), 0)})
        with patch.object(app, "resolve_jar", return_value=Path("fake.jar")), \
             patch.object(app.runtime_jar, "read_class", return_value=b"synthetic-class-bytes"), \
             patch.object(app.runtime_jar, "_declarations", return_value=fake_decls):
            res = app.apply(ROOT, recipe, fake_model, side)
        self.assertEqual(res["status"], "open")
        self.assertIn("stale member digest", res["firstBlocker"])

    def test_seed_substituted_wrapper_refused_in_memory(self):
        import jvm_disassembly
        import lean_application as app
        import lean_kernel as kernel
        recipe = kernel.load(ROOT / "lib/benchmark/beyond-jbmc/extended/seed-128.lean-recipe.json")
        seq = kernel.load(ROOT / app.SEED_SEQUENCE)
        entry15 = [r for r in seq["originalClasses"] if r["artifact"] == "commons-codec-1.15.jar"][0]
        fake_model = {
            "modelId": "4" * 64,
            "run": "completed",
            "control": {"status": "false proposition rejected"},
            "declarations": [{**d, "status": "checked", "dependencies": {"propext": "foundational"}} for d in recipe["declarations"]],
            "firstBlocker": None,
        }
        side = {
            "side": "fix",
            "revision": "c89d2af770f05457fbefa5fb4713c888bf177fb2",
            "release": "1.15",
            "observedRelease": "1.14",
            "wrapperKind": "1.15-signed-wrapper",
            "algorithm": recipe["algorithm"],
            "member": "org/apache/commons/codec/digest/MurmurHash3#hash128([BIII)[J",
            "claim": "seed-128",
            "domain": "Codec 1.15 signed seed wrapper",
            "jarSha256": entry15["sha256"],
            "observedJarSha256": "a128e4f93fabe5381ded64cf2873019e06030b718eb43ceeae0b0e5d17ad33e9",
            "archiveSha256": kernel.sha(ROOT / app.SEED_SEQUENCE),
            "jdkLockPath": "verification/setups/formal-verification-opportunities/input-lock.json",
            "jdkLockSha256": kernel.sha(ROOT / "verification/setups/formal-verification-opportunities/input-lock.json"),
            "jdkModulesSha256": "a5fd7c311fbd96adcbd43757dbb94461e14df353b6ae9f5c029c45805a39782c",
            "required": [d["name"] for d in recipe["declarations"]],
        }
        # Simulate Codec 1.14's 6-instruction hash128 wrapper delegating to hash128x64([BIII)[J.
        ins = lambda pc, op, arg="", member="": SimpleNamespace(pc=pc, op=op, arg=arg, member=member)
        fake_listing = {
            ("hash128", "([BIII)[J"): {
                "code": [
                    ins(0, "aload_0"), ins(1, "iload_1"), ins(2, "iload_2"), ins(3, "iload_3"),
                    ins(4, "invokestatic", "#1", "Method hash128x64:([BIII)[J"), ins(7, "areturn"),
                ]
            }
        }
        class FakeZip:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self, name): return b"fake-1.14-class"
        with patch.object(app, "resolve_jar", return_value=Path("fake-1.14.jar")), \
             patch.object(app, "resolve_jdk", return_value=Path("/fake/jdk")), \
             patch.object(app.zipfile, "ZipFile", return_value=FakeZip()), \
             patch.object(jvm_disassembly, "methods", return_value=(fake_listing, {})):
            res = app.apply(ROOT, recipe, fake_model, side)
            wrong = app.apply(ROOT, recipe, fake_model, {**side, "member": "MurmurHash3#hash32([B)I"})
            outside = app.apply(ROOT, recipe, fake_model, {**side, "jdkLockPath": "../lock.json"})
        self.assertIn("wrapper member binding differs", wrong["firstBlocker"])
        self.assertIn("invalid registered source path", outside["firstBlocker"])
        self.assertEqual(res["status"], "open")
        self.assertIn("substituted wrapper mismatch", res["firstBlocker"])
        self.assertIn("1.15-signed-wrapper", res["firstBlocker"])
        self.assertIn("1.14-unsigned-delegate", res["firstBlocker"])

    def test_application_key_ignores_local_jar_paths(self):
        from lean_application import application_key
        base = {"modelId": "m", "side": "fix", "revision": "r", "claim": "c", "domain": "d",
                "correspondence": "codec-seed-128/v1", "binderSha256": "b",
                "binding": {"release": "1.15", "jarSha256": "j"}, "evidence": {"jarSha256": "j"}}
        with_path = copy.deepcopy(base)
        with_path["binding"]["jarPath"] = "/tmp/other/commons-codec-1.15.jar"
        self.assertEqual(application_key(base), application_key(with_path))

    def test_validate_attempt_retains_module_source_when_control_has_missing_import(self):
        import hashlib
        import lean_kernel as kernel
        from project_evidence import load
        case_dir, = ROOT.glob("verification/projects/apache/lucene/releases/*/assessments/h3-lucene-broken-import-control")
        pair = load(case_dir / "comparison.json")
        plan = load(case_dir / "plan.json")
        reg = plan["route"]["lean"]
        recipe = load(ROOT / reg["recipe"])
        job = "20261213-070000-h3-lucene-broken-imp-first-895b3b95"
        rel_case = case_dir.relative_to(ROOT)
        prefix = str(rel_case / "runs" / job) + "/"
        pin = load(ROOT / "lib/lean/toolchain.json")
        tool, = [e for e in load(ROOT / pin["lock"])["entries"] if e["id"] == pin["id"]]
        policy = load(ROOT / "lib/lean/foundational-v1.json")
        inputs = kernel.ident_inputs(recipe, {"id": pin["id"], "version": pin["version"], "tree": tool["tree"],
                                              "executableSha256": pin["executableSha256"]})
        inputs.update(validatorSha256=kernel.sha(ROOT / "lib/python/lean_kernel.py"),
                      inspectorSha256=kernel.sha(ROOT / "lib/lean/Inspect.lean"), policy=policy)
        model_id = kernel.key(inputs)
        empty_sha = hashlib.sha256(b"").hexdigest()
        wire_bytes = (ROOT / recipe["modules"][0]["source"]).read_bytes()
        ctrl_out = b"Control.lean:1:0: error: unknown module prefix 'MissingWireImport'\n"
        model = {
            "schema": "lean-model-attempt/v1", "recipe": recipe["id"], "run": "completed",
            "declarations": [{**d, "status": "unresolved proof", "dependencies": {"propext": "foundational"},
                              "diagnosis": "negative control failed on missing import, not falsification; see control.stdout"}
                             for d in recipe["declarations"]],
            "control": {**recipe["control"], "status": "missing import"},
            "logs": {"control": {"exit": 1, "stdout": {"file": "control.stdout", "sha256": hashlib.sha256(ctrl_out).hexdigest()},
                                 "stderr": {"file": "control.stderr", "sha256": empty_sha}}},
            "job": job, "attempt": job + ".001.test00", "registrationSha256": kernel.key(recipe),
            "firstBlocker": "negative control failed on missing import, not falsification; see control.stdout",
            "inputs": inputs, "modelId": model_id,
        }
        model_bytes = json.dumps(model).encode()
        work_files = ["jobs/lean.py", "lib/python/lean_kernel.py", "lib/python/lean_application.py",
                      "lib/lean/Inspect.lean", "lib/lean/toolchain.json", "lib/lean/foundational-v1.json"]
        work = kernel.key([kernel.sha(case_dir / "plan.json"), *(kernel.sha(ROOT / p) for p in work_files)])
        from lean_application import application_key
        sides = {}
        for name, side in reg["sides"].items():
            doc = {"schema": "lean-java-application/v2", "modelId": model_id, "side": name,
                   "revision": side["revision"], "claim": side["claim"], "domain": side["domain"],
                   "correspondence": recipe["application"], "binderSha256": kernel.sha(ROOT / "lib/python/lean_application.py"),
                   "binding": {k: v for k, v in side.items() if k != "prepared"}, "status": "open",
                   "firstBlocker": model["firstBlocker"], "evidence": {"bindingVerified": True}}
            doc["applicationId"] = application_key(doc)
            sides[name] = doc
        apps_bytes = json.dumps({"schema": "lean-application-attempt/v1", "planSha256": kernel.sha(case_dir / "plan.json"),
                                 "work": work, "job": job, "attempt": job + ".001.test00",
                                 "modelSha256": hashlib.sha256(model_bytes).hexdigest(), "sides": sides}).encode()
        blobs = {
            prefix + "model.json": model_bytes, prefix + "applications.json": apps_bytes,
            prefix + "WireRecords.lean": wire_bytes, prefix + "query-WireRecords.lean": b"-- q\n",
            prefix + "control.stdout": ctrl_out, prefix + "control.stderr": b"",
        }
        reader = SimpleNamespace(
            receipt={"id": job, "status": "passed", "fulfillment": {"state": "fulfilled"},
                     "sourceCommit": "0" * 40, "attempt": {"id": job + ".001.test00"},
                     "job": {"spec": {"case": pair["entry"]}}, "steps": [{"network": {"enforced": True}}]},
            outputs=set(blobs),
            output=lambda p: blobs[p],
        )
        with patch.object(project_lean, "source_blob", side_effect=lambda r, rev, p: (ROOT / p).read_bytes()):
            _, _, retained = project_lean.validate_attempt(ROOT, pair, plan, reader)
            with patch.dict(blobs, {prefix + "WireRecords.lean": b"-- different module\n"}):
                with self.assertRaisesRegex(project_pr.Problem, "compiled source differs"):
                    project_lean.validate_attempt(ROOT, pair, plan, reader)
            wrong = b"Control.lean:2:1: error: unexpected identifier\n"
            model["logs"]["control"]["stdout"]["sha256"] = hashlib.sha256(wrong).hexdigest()
            model_bytes = json.dumps(model).encode()
            changed = {**json.loads(apps_bytes), "modelSha256": hashlib.sha256(model_bytes).hexdigest()}
            with patch.dict(blobs, {prefix + "control.stdout": wrong, prefix + "model.json": model_bytes,
                                    prefix + "applications.json": json.dumps(changed).encode()}):
                with self.assertRaisesRegex(project_pr.Problem, "missing import diagnostic differs"):
                    project_lean.validate_attempt(ROOT, pair, plan, reader)
        self.assertIn("WireRecords.lean", retained)
        self.assertEqual(retained["WireRecords.lean"], wire_bytes)

    def test_word_lemmas_murmur_v2_and_stale_wire_calculus_refusals(self):
        import hashlib
        import re
        import lean
        import lean_application as app
        import lean_kernel as kernel

        v1 = kernel.load(ROOT / "lib/benchmark/beyond-jbmc/extended/murmur-stream.lean-recipe.json")
        v2 = kernel.load(ROOT / "lib/benchmark/beyond-jbmc/extended/murmur-stream-v2.lean-recipe.json")
        kernel.validate(v2)
        # StreamHash.lean remains byte-identical in modules[0].
        self.assertEqual(v2["modules"][0], v1["modules"][0])
        self.assertEqual(v2["modules"][1]["name"], "WordLemmas")
        self.assertEqual(v2["modules"][1]["source"], "lib/lean/WordLemmas.lean")
        self.assertEqual(v2["declarations"], v1["declarations"])
        self.assertEqual(v2["control"], v1["control"])
        for mod in v2["modules"]:
            raw = kernel.module_bytes(ROOT, mod)
            self.assertEqual(kernel.immutable.digest(raw), mod["sha256"])
        bridge_text = kernel.module_bytes(ROOT, v2["modules"][2]).decode()
        self.assertNotIn("bv_decide", bridge_text)
        wl_code = re.sub(r"/-.*?-/", "", (ROOT / "lib/lean/WordLemmas.lean").read_text(), flags=re.S)
        wl_code = re.sub(r"--[^\n]*", "", wl_code)
        self.assertNotIn("bv_decide", wl_code)
        self.assertNotIn("BVDecide", wl_code)
        self.assertNotIn("ofReduceBool", wl_code)

        # H5 wrong-consumer XXH32 refusal against murmur3-x86-32-chunks/v2 at submission and worker.
        fake_v2_model = {
            "modelId": "7" * 64,
            "run": "completed",
            "control": {"status": "false proposition rejected"},
            "declarations": [{**d, "status": "checked", "dependencies": {"propext": "foundational"}} for d in v2["declarations"]],
            "firstBlocker": None,
        }
        xxh_side = {
            "side": "parent",
            "revision": "45639f68a3c46df4ddb17ec28ce05738272e3349",
            "algorithm": "xxh32",
            "member": "net/jpountz/xxhash/StreamingXXHash32#update([BII)V",
            "claim": "xxh32-stream",
            "domain": "lz4-java 1.7.1 streaming XXH32 updates",
            "required": [d["name"] for d in v2["declarations"]],
        }
        res_xxh = app.apply(ROOT, v2, fake_v2_model, xxh_side)
        self.assertEqual(res_xxh["status"], "inapplicable")
        self.assertIn("murmur3-x86-32", res_xxh["firstBlocker"])

        codec_v2 = ROOT / "verification/projects/apache/commons-codec/releases/af7b94750e2178b8437d9812b28e36ac87a455f2-c89d2af770f05457fbefa5fb4713c888bf177fb2/assessments/lean-codec-word-lemmas/plan.json"
        lean.plan_at(codec_v2)
        bad_plan = kernel.load(codec_v2)
        bad_plan["route"]["lean"]["algorithm"] = "xxh32"
        real_load = kernel.load
        with patch.object(kernel, "load", side_effect=lambda p: bad_plan if Path(p) == codec_v2 else real_load(p)):
            with self.assertRaisesRegex(ValueError, r"inapplicable: xxh32 requires its own registered model"):
                lean.plan_at(codec_v2)

        # Multi-module WireRecords recipe [WordLemmas, WireRecords] rejects stale wire-calculus.json archive
        # and keeps Java correspondence open when offered matching calculusPath evidence.
        lucene_v1_case, = ROOT.glob("verification/projects/apache/lucene/releases/*/assessments/h3-lucene-wire-records")
        lucene_plan = kernel.load(lucene_v1_case / "plan.json")
        wire_v1 = kernel.load(ROOT / lucene_plan["route"]["lean"]["recipe"])
        multi_wire = copy.deepcopy(wire_v1)
        multi_wire["id"] = "lucene-wire-records/v2"
        multi_wire["modules"] = [
            v2["modules"][1],
            {**wire_v1["modules"][0], "sha256": "9" * 64, "imports": ["WordLemmas"]},
        ]
        stale_side = copy.deepcopy(lucene_plan["route"]["lean"]["sides"]["parent"])
        fake_wire_model = {
            "modelId": "8" * 64,
            "run": "completed",
            "control": {"status": "false proposition rejected"},
            "declarations": [{**d, "status": "checked", "dependencies": {"propext": "foundational"}} for d in multi_wire["declarations"]],
            "firstBlocker": None,
        }
        stale_out = app.apply(ROOT, multi_wire, fake_wire_model, stale_side)
        self.assertEqual(stale_out["status"], "open")
        self.assertIn("WireRecords source digest differs from archive", stale_out["firstBlocker"])

        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            seq_rel = app.WIRE_SEQUENCE
            (stage / seq_rel).parent.mkdir(parents=True, exist_ok=True)
            (stage / seq_rel).write_bytes((ROOT / seq_rel).read_bytes())
            calc_rel = Path("verification/experiments/test-wire-calc-v2.json")
            calc_bytes = json.dumps({"sourceSha256": "9" * 64, "scope": "fixed-width bit-vector algebra"}).encode()
            (stage / calc_rel).parent.mkdir(parents=True, exist_ok=True)
            (stage / calc_rel).write_bytes(calc_bytes)
            fresh_side = {
                **stale_side,
                "calculusPath": str(calc_rel),
                "archiveSha256": hashlib.sha256(calc_bytes).hexdigest(),
            }
            with patch.object(app, "_verify_lucene_release", return_value=("lucene-core-8.11.0.jar", {})):
                fresh_out = app.apply(stage, multi_wire, fake_wire_model, fresh_side)
            self.assertEqual(fresh_out["status"], "open")
            self.assertTrue(fresh_out["evidence"]["bindingVerified"])
            self.assertIn("single-record suffix premise and arbitrary-sequence Java correspondence remain open", fresh_out["firstBlocker"])
