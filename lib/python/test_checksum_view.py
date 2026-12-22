"""Tests for the live XXH32 Checksum view checker, 4 negative controls, and matrix join."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import checksum_view  # noqa: E402
import lean_application  # noqa: E402
import lean_kernel  # noqa: E402


class ChecksumViewTest(unittest.TestCase):
    ITL_TEST_TIER = "tool"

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
        reg = lean_kernel.registry(ROOT)
        self.assertEqual(reg["xxh32-checksum-view/v1"], self.recipe_path)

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

    def test_releases_171_and_180_view_checks_and_four_negative_controls(self):
        if not (self.jdk / "lib/modules").is_file() or not self.jar_171.is_file() or not self.jar_180.is_file():
            self.skipTest("pinned JDK 21 or release archives unavailable outside prepared cache")

        for key, jar in (("lz4-1.7.1", self.jar_171), ("lz4-1.8.0", self.jar_180)):
            res = checksum_view.check_archive(jar, self.jdk, expected_mask="mask28", longest=17)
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
        side = {
            "side": "parent",
            "revision": "45639f68a3c46df4ddb17ec28ce05738272e3349",
            "algorithm": "xxh32",
            "claim": "checksum-view-28bit-mask",
            "domain": "StreamingXXHash32JavaSafe + asChecksum() live view on lz4-java 1.7.1",
            "member": "net/jpountz/xxhash/StreamingXXHash32#asChecksum()Ljava/util/zip/Checksum;",
            "archiveKey": "lz4-1.7.1",
            "jarSha256": self.reg["files"]["lz4-1.7.1"]["sha256"],
            "expectedMask": "mask28",
            "registrationPath": "verification/experiments/proof-follow-ups/registration.json",
            "registrationSha256": lean_kernel.sha(self.reg_path),
            "jdkLockPath": "verification/setups/formal-verification-opportunities/input-lock.json",
            "jdkLockSha256": lean_kernel.sha(
                ROOT / "verification/setups/formal-verification-opportunities/input-lock.json"
            ),
            "matrixPath": str(self.matrix_path.relative_to(ROOT)),
            "matrixSha256": lean_kernel.sha(self.matrix_path),
            "required": [d["name"] for d in recipe["declarations"]],
        }
        applied = lean_application.apply(ROOT, recipe, fake_model, side)
        self.assertEqual(applied["status"], "qualified", applied.get("firstBlocker"))
        self.assertIn("mathematicalEvidence", applied["evidence"])
        self.assertIn("bytecodeEvidence", applied["evidence"])
        self.assertIn("finiteEvidence", applied["evidence"])


if __name__ == "__main__":
    unittest.main()
