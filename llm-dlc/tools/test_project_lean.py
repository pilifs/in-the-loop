"""Cheap controls for receipt binding and release admission. Real Lean controls run as jobs."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

import project_lean
import project_pr
from qualifier_registry import compatible_first_evidence

ROOT = Path(__file__).resolve().parents[2]


class LeanReview(unittest.TestCase):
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
        self.assertFalse(compatible_first_evidence("changed","other"))
        self.assertTrue(compatible_first_evidence("identical","identical"))
        registration = {"run":"interrupted","control":{"status":"unreached"},"declarations":[{"status":"unresolved proof"}]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"model.json"
            path.write_text(json.dumps(registration))
            with self.assertRaisesRegex(ValueError,"recover model.json"):
                project_lean.kernel.checked(path,"0"*64)
