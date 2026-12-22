"""Tests for the live XXH32 Checksum view checker, 4 negative controls, and matrix join."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import checksum_view  # noqa: E402
import lean_application  # noqa: E402
import lean_kernel  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class ChecksumViewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg_path = ROOT / "verification/experiments/proof-follow-ups/registration.json"
        cls.reg = json.loads(cls.reg_path.read_bytes())
        cls.jdk = Path(cls.reg["jdk"]["path"]).expanduser()
        cls.jar_171 = Path(cls.reg["files"]["lz4-1.7.1"]["path"]).expanduser()
        cls.jar_180 = Path(cls.reg["files"]["lz4-1.8.0"]["path"]).expanduser()
        cls.matrix_path = (
            ROOT
            / "verification/projects/lz4/lz4-java/181"
            / "a9c1b3a7d51115694ecee0976884f91cf9053d5a-d0106013a0e28ad9b8b70216ff8939ffceddc904"
            / "compatibility/matrix.json"
        )
        cls.recipe_path = ROOT / "lib/benchmark/stripe-stream/xxh32-checksum-view.lean-recipe.json"

    def test_recipe_validates_and_catalog_discovers_it(self):
        recipe = json.loads(self.recipe_path.read_bytes())
        lean_kernel.validate(recipe)
        self.assertEqual(recipe["id"], "xxh32-checksum-view/v1")
        self.assertEqual(recipe["application"], "xxh32-checksum-view/v1")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / self.recipe_path.relative_to(ROOT)
            path.parent.mkdir(parents=True)
            path.write_bytes(self.recipe_path.read_bytes())
            self.assertEqual(lean_kernel.registry(root)[recipe["id"]], path)

    def test_checksum_refusal_keeps_the_application_open(self):
        recipe = json.loads(self.recipe_path.read_bytes())
        plan = self.matrix_path.parent.parent / "assessments/checksum-view-pr-181/plan.json"
        side = json.loads(plan.read_bytes())["route"]["lean"]["sides"]["parent"]
        with mock.patch.object(lean_application, "resolve_jar"), mock.patch.object(lean_application, "resolve_jdk"), \
                mock.patch.object(checksum_view, "check_archive", side_effect=checksum_view.Refuse("detached copy")) as check:
            for change, why in (({"member": "other#method()V"}, "member"), ({"expectedMask": None}, "mask")):
                result = lean_application.apply(ROOT, recipe, {}, {**side, **change})
                self.assertEqual(result["status"], "open")
                self.assertIn(why, result["firstBlocker"])
                check.assert_not_called()
            result = lean_application.apply(ROOT, recipe, {}, side)
            self.assertEqual(result["status"], "open")
            self.assertIn("detached copy", result["firstBlocker"])

    def test_other_recipes_do_not_import_the_checksum_machine(self):
        side = dict(side="parent", algorithm="other", revision="a", claim="claim", domain="test")
        with mock.patch.dict(sys.modules, {"checksum_view": None}):
            result = lean_application.apply(ROOT, {"algorithm": "other", "application": "other"}, {}, side)
        self.assertEqual(result["status"], "open")
        self.assertIn("correspondence procedure", result["firstBlocker"])

    def test_matrix_join_finds_five_archives_140_snapshots_and_42_high_nibble_losses(self):
        matrix_doc = json.loads(self.matrix_path.read_bytes())
        joined = checksum_view.join_compatibility_matrix(matrix_doc, self.reg)
        self.assertEqual(joined["matchedArchives"], 5)
        self.assertEqual(joined["totalSafeSnapshots"], 140)
        self.assertEqual(joined["totalScalarMatches"], 140)
        self.assertEqual(joined["totalHighNibbleLosses"], 42)
        self.assertEqual(
            set(joined["archives"]),
            {"lz4-1.7.1", "lz4-1.8.0", "lz4-base", "lz4-mask", "lz4-head"},
        )
        for mask28_key in ("lz4-1.7.1", "lz4-1.8.0", "lz4-base"):
            self.assertEqual(joined["archives"][mask28_key]["safeSnapshots"], 28)
            self.assertEqual(joined["archives"][mask28_key]["scalarMatches"], 28)
            self.assertEqual(joined["archives"][mask28_key]["highNibbleLosses"], 14)
        for mask32_key in ("lz4-mask", "lz4-head"):
            self.assertEqual(joined["archives"][mask32_key]["safeSnapshots"], 28)
            self.assertEqual(joined["archives"][mask32_key]["scalarMatches"], 28)
            self.assertEqual(joined["archives"][mask32_key]["highNibbleLosses"], 0)

        # Replacing one observation with another can preserve every headline total.
        rows = matrix_doc["sides"]["base-java"]["views"]
        resets = [v for v in rows if v["factory"] == "safe" and v["step"] == "view-reset"]
        resets[1].update(resets[0])
        with self.assertRaisesRegex(ValueError, "repeated safe view"):
            checksum_view.join_compatibility_matrix(matrix_doc, self.reg)

    @cost("tool")
    def test_releases_171_and_180_view_checks_and_four_negative_controls(self):
        if not (self.jdk / "lib/modules").is_file() or not self.jar_171.is_file() or not self.jar_180.is_file():
            self.skipTest("pinned JDK 21 or release archives unavailable outside prepared cache")

        # Verify Lean application binder wiring (`lean_application.apply`) with a completed model stub.
        recipe = json.loads(self.recipe_path.read_bytes())
        fake_model = {
            "modelId": "model-stub",
            "run": "completed",
            "control": {"status": "false proposition rejected"},
            "declarations": [
                {"name": d["name"], "status": "checked", "dependencies": {"propext": "foundational"}}
                for d in recipe["declarations"]
            ],
        }
        releases = ROOT / "verification/projects/lz4/lz4-java/releases"
        plan, = releases.glob("*/assessments/checksum-view-lz4-releases/plan.json")
        side = json.loads(plan.read_bytes())["route"]["lean"]["sides"]["parent"]
        self.assertEqual(lean_kernel.sha(self.jdk / "lib/modules"), self.reg["modules"])
        for key, jar in (("lz4-1.7.1", self.jar_171), ("lz4-1.8.0", self.jar_180)):
            self.assertEqual(lean_kernel.sha(jar), self.reg["files"][key]["sha256"])
            # An independent JVM read can falsify the interpreter's live alias and narrowing rules.
            with tempfile.TemporaryDirectory() as tmp:
                probe = Path(tmp) / "View.java"
                probe.write_text("""
import net.jpountz.xxhash.XXHashFactory;
class View {
    public static void main(String[] args) {
        var stream = XXHashFactory.safeInstance().newStreamingHash32(0);
        var view = stream.asChecksum();
        view.update(0x12345600);
        System.out.printf("%08x %08x%n", stream.getValue(), view.getValue());
        view.reset();
        stream.update(new byte[]{7}, 0, 1);
        System.out.printf("%08x %08x%n", stream.getValue(), view.getValue());
        stream.reset();
        System.out.printf("%08x %08x%n", stream.getValue(), view.getValue());
    }
}
""")
                readback = subprocess.check_output(
                    [self.jdk / "bin/java", "-Xmx128m", "-cp", jar, probe], text=True, timeout=8)
            if key == side["archiveKey"]:
                applied = lean_application.apply(ROOT, recipe, fake_model, side)
                self.assertEqual(applied["status"], "qualified", applied.get("firstBlocker"))
                evidence = applied["evidence"]
                self.assertIn("mathematicalEvidence", evidence)
                res = {**evidence["bytecodeEvidence"], "vectors": evidence["finiteEvidence"]["vectors"]}
            else:
                res = checksum_view.check_archive(jar, self.jdk, expected_mask="mask28", longest=17)
            vectors = res["vectors"]
            self.assertEqual(readback.splitlines(), [
                vectors[k]["stream"] + " " + vectors[k]["view"] for k in ("byte00", "byte07", "empty")
            ])
            self.assertEqual(res["maskKind"], "mask28", key)
            self.assertEqual(res["maskConstantHex"], "0x0fffffffL", key)
            self.assertFalse(res["highNibblePreserved"], key)
            self.assertEqual(res["warmPremise"]["status"], "qualified", key)
            self.assertEqual(res["wrapper"]["wrapperClass"], "net/jpountz/xxhash/StreamingXXHash32$1", key)
            self.assertEqual(res["wrapper"]["backingField"], "this$0", key)
            self.assertEqual(res["vectors"]["empty"], {"stream": "02cc5d05", "view": "02cc5d05"})
            self.assertEqual(
                res["vectors"]["byte00"],
                {"stream": "cf65b03e", "view": "0f65b03e", "highBitsIgnored": True},
            )
            self.assertEqual(res["vectors"]["byte07"], {"stream": "002e0d32", "view": "002e0d32"})
            self.assertEqual(res["viewChecks"]["reads"], 32)
            self.assertEqual(res["viewChecks"]["singleByteUpdates"], 16)
            self.assertEqual(res["viewChecks"]["viewResets"], 16)
            self.assertEqual(res["viewChecks"]["streamResets"], 16)

        # All four negative controls are rejected with their specific diagnoses.
        controls = checksum_view.run_negative_controls(self.jar_180, self.jdk)
        self.assertEqual(
            set(controls),
            {"stale-wrapper-bytes", "signed-widening", "detached-copy", "wrong-reset-receiver"},
        )
        for name, row in controls.items():
            self.assertTrue(row["rejected"], name)

        # Synthetic 32-bit unsigned-mask wrapper check (verifies mask32 classification before touching PR #181 jars).
        with tempfile.TemporaryDirectory(prefix="checksum-view-mask32-") as tmp:
            mask32_bytes = checksum_view._build_mutant_wrapper_class("valid-mask32")
            mask32_jar = Path(tmp) / "synthetic-mask32.jar"
            with zipfile.ZipFile(self.jar_180, "r") as src, zipfile.ZipFile(mask32_jar, "w") as dst:
                for item in src.infolist():
                    if item.filename == "net/jpountz/xxhash/StreamingXXHash32$1.class":
                        dst.writestr(item, mask32_bytes)
                    else:
                        dst.writestr(item, src.read(item.filename))
            res32 = checksum_view.check_archive(mask32_jar, self.jdk, expected_mask="mask32", longest=17)
            self.assertEqual(res32["maskKind"], "mask32")
            self.assertTrue(res32["highNibblePreserved"])
            self.assertEqual(
                res32["vectors"]["byte00"],
                {"stream": "cf65b03e", "view": "cf65b03e", "highBitsIgnored": True},
            )
            self.assertEqual(res32["vectors"]["byte07"], {"stream": "002e0d32", "view": "002e0d32"})


if __name__ == "__main__":
    unittest.main()
