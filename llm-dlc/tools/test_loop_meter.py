"""Reservation boundaries, exact planner evidence and unavailable measurements."""
from copy import deepcopy
import json
import unittest

from loop_review import digest, encode, meter


class PlannerLedger(unittest.TestCase):
    def test_every_range_matches_both_ends_and_preserves_all_v1_pins(self):
        review = meter.Review(*meter.load())
        report = review.ranges()
        self.assertEqual(report["baselineSha256"], "29c931ce1c9eaa7a7a7c725873efe562cab50d12013809beb850a848e81ec986")
        self.assertEqual(digest(encode(review.compare(252237))),
                         "d27a470d0ad34af1e61fc3c1bb6d59a71044d56c9a495b3f04f23ddb992457ec")
        self.assertEqual(digest(encode(review.compare(250000, meter.EXAMPLE_EDIT))),
                         "24af195d542293823f13e2f4fc4661d55aa9bf6ae221ddfb093d05b69c1f0b1b")
        self.assertEqual(len(report["ranges"]), 17)
        start, previous = 0, None
        for item in report["ranges"]:
            self.assertEqual(item["start"], start)
            self.assertLessEqual(start, item["end"])
            self.assertNotEqual(previous, item["cases"])
            for limit in (start, item["end"]):
                for case in review.compare(limit)["cases"]:
                    first = case["first"]
                    outcome = "kept" if case["rows"] else "unmetered"
                    if first is not None:
                        outcome = case["rows"][first - 1]["outcome"]
                    self.assertEqual(item["cases"][case["key"]],
                                     dict(first=first, outcome=outcome, retained=case["retained"]))
            start, previous = item["end"] + 1, item["cases"]
        self.assertEqual(start, 1 << 53)

    def test_input_edit_precedes_a_stop_at_the_same_request_only(self):
        original, cases = meter.load()
        review = meter.Review(original, cases)
        same = dict(meter.EXAMPLE_EDIT, prompt=cases[0]["rows"][1]["prompt"])
        self.assertEqual(review.compare(21873, same)["cases"][0]["rows"][1]["outcome"], "stopped")
        result = review.compare(21873, meter.EXAMPLE_EDIT)
        self.assertEqual(result["cases"][0]["rows"][1]["outcome"], "unmeasured")
        self.assertEqual(result["cases"][1]["rows"][1]["outcome"], "stopped")
        for edit in (same, meter.EXAMPLE_EDIT):
            with self.assertRaisesRegex(ValueError, "earlier change"):
                review.compare(21872, edit)
        for n in (True, 2.0, 0, 15, 16):
            with self.assertRaises(ValueError):
                review.compare(252237, dict(same, number=n))
        self.assertEqual(review.compare(252237)["cases"][0]["retained"], 66253)

    def test_operator_reports_require_exact_counts_identity_and_tool_catalogue(self):
        docs = {path: json.loads(raw) for path, raw in meter.inputs()}
        profile = docs[next(iter(meter.PROFILES))]
        folder, case, _ = meter.REPORTS["verified"]
        source = docs[meter.location(folder, case)]
        request = source["measured_completed_requests"][0]
        for field, value in (("shadowWireBytes", float(request["shadowWireBytes"])),
                             ("reservation", float(request["reservation"])), ("priorAssistantMessages", False),
                             ("assistantMessageCount", True), ("nativeSessionSha256", None), ("promptSha256", "")):
            report = deepcopy(source)
            report["measured_completed_requests"][0][field] = value
            with self.assertRaises(ValueError):
                meter.baseline(profile, report)
        with self.assertRaises(ValueError):
            meter.baseline(profile, dict(source, unsettled_reservation=False))
        shadow = source["terminal_shadow"]
        for field, value in (("tools", []), ("next_request", 15.0), ("wireBytes", float(shadow["wireBytes"]))):
            with self.assertRaises(ValueError):
                meter.baseline(profile, dict(source, terminal_shadow=dict(shadow, **{field: value})))

    def test_merged_ranges_cannot_hide_a_duplicate_or_overdrawn_history(self):
        original, cases = meter.load()
        with self.assertRaisesRegex(ValueError, "distinct"):
            meter.Review(original, [cases[0], cases[0]])
        first = cases[0]["rows"][0]
        for change in (dict(charge=first["reservation"] + 1), dict(minimum=0), dict(spent=False),
                       dict(baseline="refuse"), dict(number=True), dict(charge=None)):
            altered = deepcopy(cases)
            altered[0]["rows"][0].update(change)
            with self.assertRaises(ValueError):
                meter.Review(original, altered)
