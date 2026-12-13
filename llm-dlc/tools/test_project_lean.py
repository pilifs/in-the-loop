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
from pinned_first_evidence import replay
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


class LeanReview(unittest.TestCase):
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
