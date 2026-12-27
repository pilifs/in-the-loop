"""Compact unit-tier named regression for Q207 (`java/decoder-slices`).

Runs in-process (< 0.15 s, zero subprocesses) and is selected automatically whenever
`lib/src/bmc/decode.rs`, `lib/src/bmc/bits.rs`, or `verification/experiments/decoder-slices/`
changes. Checks live source/crate pins, reviewer boundary predictions across `UTF_8`, `US_ASCII`,
and `ISO_8859_1`, 4-byte malformed/truncated/supplementary/surrogate cases, `StandardCharsets.UTF_16`
refusal, both planted-fault counterexamples (`C280/0/1` vs `4180/0/1`, and `0080/0/2`), and
duplicate-replacing-missing refusal at constant `393,216` domain count.

For the full 1,179,648-comparison exhaustive sweep, run:
  python3 -B verification/experiments/decoder-slices/check_decoder_slices.py --check
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import verify_decoder_slices as vds  # noqa: E402


class DecoderSlicesRegressionTest(unittest.TestCase):
    spec: dict
    spec_sha: str
    cap2: dict
    cap4: dict
    fault_overread: dict
    fault_ascii: dict
    graphs2: dict[str, vds.SymbolicDecodeGraph]
    graph4: vds.SymbolicDecodeGraph

    @classmethod
    def setUpClass(cls) -> None:
        spec_bytes = (HERE / "specs" / "decoder-slices-spec.json").read_bytes()
        cls.spec_sha = vds.sha256_bytes(spec_bytes)
        cls.spec = json.loads(spec_bytes.decode("utf-8"))
        cls.cap2 = json.loads((HERE / "captures" / "production-2byte.capture.json").read_text(encoding="utf-8"))
        cls.cap4 = json.loads((HERE / "captures" / "targeted-4byte-and-boundary.capture.json").read_text(encoding="utf-8"))
        cls.fault_overread = json.loads(
            (HERE / "captures" / "fault-overread-continuation.capture.json").read_text(encoding="utf-8")
        )
        cls.fault_ascii = json.loads((HERE / "captures" / "fault-ascii-latin1.capture.json").read_text(encoding="utf-8"))
        cls.graphs2 = {
            cs: vds.SymbolicDecodeGraph(cls.cap2["charsets"][cs], expected_param_names=("b0", "b1", "off", "len"))
            for cs in vds.EXPECTED_CHARSETS
        }
        cls.graph4 = vds.SymbolicDecodeGraph(
            cls.cap4["fourByteUtf8Symbolic"], expected_param_names=("b0", "b1", "b2", "b3", "off", "len")
        )

    def test_workspace_pins_and_jvm_oracle_identity_are_fresh(self) -> None:
        pin_res = vds.verify_provenance_and_pins(self.cap2, repo_root=REPO_ROOT, verify_workspace_pins=True)
        self.assertTrue(pin_res["workspacePinsVerified"])
        self.assertEqual(self.cap2["provenance"], self.cap4["provenance"])
        jvm_raw = vds.load_and_verify_jvm_2byte_table(self.cap2, repo_root=REPO_ROOT)
        self.assertEqual(len(jvm_raw), 1179648 * 8)

        # Splicing a different 4-byte oracleClassSha256 is rejected:
        spliced4 = json.loads(json.dumps(self.cap4))
        oc = spliced4["provenance"]["pinnedPhysicalJvm"]["oracleClassSha256"]
        spliced4["provenance"]["pinnedPhysicalJvm"]["oracleClassSha256"] = ("0" if oc[0] != "0" else "1") + oc[1:]
        with self.assertRaises(vds.DecoderSliceRejection) as ctx:
            vds.verify_production_captures(
                self.spec, self.cap2, spliced4, repo_root=REPO_ROOT, verify_workspace_pins=False, spec_file_sha256=self.spec_sha
            )
        self.assertEqual(ctx.exception.check, "cross-capture-provenance-mismatch")

    def test_distinguishing_two_byte_boundaries_and_inactive_storage_exclusion(self) -> None:
        for pred in self.spec["reviewerPredictions"]["twoByteBoundaryExpectations"]:
            g = self.graphs2[pred["charset"]]
            obs = g.eval_single_point(
                {
                    "b0": pred["buffer"][0],
                    "b1": pred["buffer"][1],
                    "off": pred["offset"],
                    "len": pred["length"],
                }
            )
            self.assertTrue(obs["validSlice"], pred["id"])
            self.assertEqual(obs["activeUnits"], pred["expectedUnits"], pred["id"])

        # Inactive backing cell `[0x41, 0x42]` at `(off=0, len=1)` holds `0x0042` in raw cell 1, excluded from active units:
        latin1_obs = self.graphs2["ISO_8859_1"].eval_single_point({"b0": 0x41, "b1": 0x42, "off": 0, "len": 1})
        self.assertEqual(latin1_obs["length"], 1)
        self.assertEqual(latin1_obs["activeUnits"], [0x0041])
        self.assertEqual(latin1_obs["rawBackingCells"][1], 0x0042)

        # Illegal bounds `(2, 1)` and `(-1, 0)` trigger `StringIndexOutOfBoundsException` branch:
        for bad_off, bad_len in ((2, 1), (-1, 0), (0, 3)):
            bad_obs = self.graphs2["UTF_8"].eval_single_point({"b0": 0x41, "b1": 0x42, "off": bad_off, "len": bad_len})
            self.assertFalse(bad_obs["validSlice"])
            self.assertTrue(bad_obs["sioobe"])

    def test_four_byte_supplementary_surrogate_truncated_and_utf16_refusal(self) -> None:
        self.assertTrue(self.cap4["excludedFromTwoByteExhaustiveCount"])
        for sc in self.spec["targetedLongerFourByteCases"]:
            b = sc["buffer"]
            obs = self.graph4.eval_single_point(
                {"b0": b[0], "b1": b[1], "b2": b[2], "b3": b[3], "off": sc["offset"], "len": sc["length"]}
            )
            self.assertTrue(obs["validSlice"], sc["caseId"])
            self.assertEqual(obs["activeUnits"], sc["expectedUnits"], sc["caseId"])

        utf16 = self.cap4["utf16BoundaryRefusal"]
        self.assertEqual(utf16["publicBmcCheckVerdict"], "Unverifiable")
        self.assertIn("String with StandardCharsets.UTF_16 requires a UTF-16 decoder", utf16["directStepRefusal"])

    def test_planted_fault_counterexamples_and_constant_count_duplicate_rejection(self) -> None:
        g_over = vds.SymbolicDecodeGraph(
            self.fault_overread["symbolicCapture"], expected_param_names=("b0", "b1", "off", "len")
        )
        # First continuation-overread counterexample `[0xC2, 0x80]` at `(0, 1)` gives `0x0080` instead of `0xFFFD`,
        # while same-outside-suffix `[0x41, 0x80]` at `(0, 1)` stays `0x0041`:
        self.assertEqual(
            self.graphs2["UTF_8"].eval_single_point({"b0": 0xC2, "b1": 0x80, "off": 0, "len": 1})["activeUnits"],
            [0xFFFD],
        )
        self.assertEqual(
            g_over.eval_single_point({"b0": 0xC2, "b1": 0x80, "off": 0, "len": 1})["activeUnits"],
            [0x0080],
        )
        self.assertEqual(
            g_over.eval_single_point({"b0": 0x41, "b1": 0x80, "off": 0, "len": 1})["activeUnits"],
            [0x0041],
        )

        # First US_ASCII Latin-1 counterexample `[0x00, 0x80]` at `(0, 2)` gives `[0x0000, 0x0080]` instead of `[0x0000, 0xFFFD]`:
        g_ascii_f = vds.SymbolicDecodeGraph(
            self.fault_ascii["symbolicCapture"], expected_param_names=("b0", "b1", "off", "len")
        )
        self.assertEqual(
            self.graphs2["US_ASCII"].eval_single_point({"b0": 0x00, "b1": 0x80, "off": 0, "len": 2})["activeUnits"],
            [0x0000, 0xFFFD],
        )
        self.assertEqual(
            g_ascii_f.eval_single_point({"b0": 0x00, "b1": 0x80, "off": 0, "len": 2})["activeUnits"],
            [0x0000, 0x0080],
        )

        # Duplicated input replacing another at constant total count `393,216` is rejected:
        inv = [(b, s) for b in range(65536) for s in range(6)]
        inv[0xC280 * 6 + 1] = (0x4180, 1)
        self.assertEqual(len(inv), 393216)
        with self.assertRaises(vds.DecoderSliceRejection) as ctx:
            vds.verify_domain_inventory_multiplicity(inv)
        self.assertEqual(ctx.exception.check, "duplicate-and-missing-domain-coverage")


if __name__ == "__main__":
    unittest.main()
