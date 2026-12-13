"""Unit and history-pinning tests for brief 09's effort comparison scripts."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sys
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / "llm-dlc/tools"), str(ROOT / "lib/tools")]

import calibration
import cohort
import evaluate
import spend


def _plan():
    return json.loads((HERE / "protocol.json").read_bytes())


def _row(number, merged_at, *, pin=None, tier="transfer", exposure="no public hit, isolation pending",
         eligible=True, ambiguous=False, cheap=False):
    return {
        "number": number,
        "identity": f"github:3037907:{number}",
        "mergedAt": merged_at,
        "pin": pin if pin is not None else [f"a{number:039d}", f"b{number:039d}"],
        "tier": tier,
        "exposure": exposure,
        "eligible": eligible,
        "ambiguousOrMixedExclusion": ambiguous,
        "cheapOrExcluded": cheap,
    }


class CohortSamplingTests(unittest.TestCase):
    def test_window_bounds_compare_utc_instants_not_raw_strings(self):
        plan = _plan()
        at_start = _row(2001, "2026-12-13T04:03:49+00:00")
        result = cohort.sample(plan, [at_start])
        self.assertEqual(result["selected"], ["github:3037907:2001"])

        at_end = _row(2002, "2026-12-13T04:30:00+00:00")
        with self.assertRaises(ValueError):
            cohort.sample(plan, [at_end])

    def test_selection_prioritizes_routine_and_transfer_dedups_pins_and_orders_audits(self):
        plan = _plan()
        shared_pin = ["0" * 40, "1" * 40]
        rows = [
            _row(2010, "2026-12-13T04:05:00Z", tier="novel"),
            _row(2011, "2026-12-13T04:06:00Z", tier="transfer", pin=shared_pin),
            _row(2012, "2026-12-13T04:07:00Z", tier="transfer", pin=shared_pin),
            _row(2013, "2026-12-13T04:08:00Z", tier="routine", cheap=True),
            _row(2014, "2026-12-13T04:09:00Z", tier="transfer", ambiguous=True),
            _row(2015, "2026-12-13T04:10:00Z", tier="scope", eligible=False, cheap=True),
            _row(2016, "2026-12-13T04:11:00Z", tier="scope", eligible=False, cheap=True),
        ]
        result = cohort.sample(plan, rows)
        self.assertEqual(result["distinctEligible"], 4)
        self.assertEqual(result["selected"], [
            "github:3037907:2013",
            "github:3037907:2011",
            "github:3037907:2010",
            "github:3037907:2014",
        ])
        self.assertEqual(result["mandatoryAudit"], ["github:3037907:2014"])
        expected_other = sorted(
            (hashlib.sha256(f"{plan['seed']}|{ident}".encode()).hexdigest(), ident)
            for ident in ("github:3037907:2013", "github:3037907:2015", "github:3037907:2016")
        )
        self.assertEqual(result["additionalAudit"], [ident for _, ident in expected_other])

    def test_exposed_or_uncertain_row_cannot_be_marked_eligible(self):
        plan = _plan()
        for label in ("disclosed", "preseen", "assisted", "uncertain"):
            with self.subTest(exposure=label):
                with self.assertRaises(ValueError):
                    cohort.sample(plan, [_row(2020, "2026-12-13T04:10:00Z", exposure=label, eligible=True)])

    def test_scratch_directory_never_uses_tmp(self):
        with mock.patch.dict(os.environ, {"TMPDIR": "/tmp"}):
            chosen = cohort._scratch()
        self.assertFalse(chosen.resolve().is_relative_to(Path("/tmp").resolve()))


class FrameAndSpendTests(unittest.TestCase):
    def test_frame_for_separates_eligible_mixed_ambiguous_and_cheap_rows(self):
        project_view = {
            "rows": [
                {
                    "number": 2101, "identity": "github:3037907:2101", "mergedAt": "2026-12-13T04:10:00Z",
                    "pin": ["a" * 40, "b" * 40], "rating": "transfer", "disposition": "ready-for-assessment",
                    "behaviorCandidate": True, "assessment": {"complete": True},
                    "subjects": [{"disposition": "focused"}, {"disposition": "scope"}],
                },
                {
                    "number": 2102, "identity": "github:3037907:2102", "mergedAt": "2026-12-13T04:11:00Z",
                    "pin": ["c" * 40, "d" * 40], "rating": "routine", "disposition": "ready-for-assessment",
                    "behaviorCandidate": True, "assessment": {"complete": True},
                    "subjects": [{"disposition": "focused"}],
                },
                {
                    "number": 2103, "identity": "github:3037907:2103", "mergedAt": "2026-12-13T04:12:00Z",
                    "pin": None, "rating": None, "disposition": "ready-for-assessment",
                    "behaviorCandidate": False, "subjects": [],
                },
            ],
        }
        disclosures = {
            "exposures": {
                "github:3037907:2101": {"status": "no public hit, isolation pending"},
                "github:3037907:2102": {"status": "preseen"},
                "github:3037907:2103": {"status": "no public hit, isolation pending"},
            },
        }
        by_num = {row["number"]: row for row in evaluate.frame_for(project_view, disclosures)}
        self.assertTrue(by_num[2101]["eligible"])
        self.assertTrue(by_num[2101]["ambiguousOrMixedExclusion"])
        self.assertFalse(by_num[2102]["eligible"])
        self.assertTrue(by_num[2102]["cheapOrExcluded"])
        self.assertFalse(by_num[2103]["eligible"])
        self.assertTrue(by_num[2103]["ambiguousOrMixedExclusion"])

    def test_synthetic_controls_and_duplicate_run_rejection(self):
        plan = _plan()
        report = spend.synthetic(plan)
        self.assertEqual(report, json.loads((HERE / "synthetic.json").read_bytes()))
        audit_attempt = report["original"]["adaptive"]
        with self.assertRaises(ValueError):
            spend.compare(plan, [report["original"]], [audit_attempt])


class HistoryPinningTests(unittest.TestCase):
    def test_protocol_and_policy_config_read_frozen_history_not_working_tree(self):
        with mock.patch.object(cohort.merge_intake, "hashed_file", side_effect=AssertionError("read working tree")), \
                mock.patch.object(cohort.effort_policy, "load_config", wraps=cohort.effort_policy.load_config) as wrapped:
            plan = cohort.protocol()
            self.assertEqual(plan["historyRevision"], _plan()["historyRevision"])
            self.assertEqual(calibration.policy_config(plan, "adaptive")["configRef"]["sha256"],
                             plan["adaptive"]["effortPolicy"]["sha256"])
            for call in wrapped.call_args_list:
                self.assertNotEqual(Path(call.args[0]).resolve(), ROOT.resolve())


if __name__ == "__main__":
    unittest.main()
