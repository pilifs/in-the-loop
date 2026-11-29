"""Preservation accounting on committed inputs and a known four-method control."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from targets import preservation_review as review

ROOT = Path(__file__).resolve().parents[3]


class PreservationReview(unittest.TestCase):
    def saved(self, name):
        path = ROOT / "verification" / name
        return review.project(json.loads(path.read_bytes()), path.parent)

    def test_petclinic_declarations_are_open_and_binary_startup_blocks_only_its_workflows(self):
        result = self.saved("change-verification/petclinic-plan.json")
        self.assertEqual((sum(e["selected"] for e in result["entries"]), len(result["entries"])), (4, 17))
        self.assertEqual(review.groups(result["frameworkObligations"], "declaration"), "51 preserved, 10 unresolved")
        self.assertEqual(review.groups(result["frameworkObligations"], "status"), "61 open")
        self.assertEqual(review.groups(result["claims"], "status"), "2 blocked, 6 established, 1 refuted")
        self.assertIsNone(result["bytecode"]["unexamined"])
        self.assertIn("oldBinaryNewRuntime", review.render(result, details=False))

    def test_wire_additional_regression_and_provider_order_control_keep_the_selected_question(self):
        result = self.saved("change-verification/wire/summary.json")
        cold = {c["name"]: c for c in result["claims"] if c["profile"] == "cold"}
        self.assertEqual(cold["response"]["status"], "established")
        self.assertEqual(cold["request"]["witness"]["new"], {"throws": "java.lang.NoSuchMethodError"})
        self.assertEqual(sum(not e["selected"] for e in result["entries"]), 3)
        self.assertIn("new provider first control", review.render(result, details=False))
        ref = cold["request"]["evidence"]
        with tempfile.TemporaryDirectory() as work:
            (Path(work) / "request.json").write_text("{}")
            self.assertIsNone(review.read_receipt(Path(work), ref))

    def test_log4j_units_count_independently(self):
        result = self.saved("classpath-entry-discovery/log4j-first-ranking.json")
        mc = result["bytecode"]
        self.assertEqual([len(mc["changedClasses"]), mc["localized"], len(mc["uncertainClasses"]),
                          len(mc["changedResources"]), result["rankedEntries"]], [8, 6, 4, 0, 22])
        self.assertEqual(len({r["id"] for r in mc["methods"]}), 6)

    def test_two_of_four_methods_without_tied_observation_even_with_repeated_claims(self):
        methods = [{"entry": x, "change": "changed", "sides": {}} for x in "ABCD"]
        inv = {"changedDefinitions": [{"owner": "Sample", "selectors": methods}], "changedClasses": ["Sample"]}
        claims = [{"id": k, "entry": "A", "profile": "supplied deployments", "cohort": "registered"} for k in ("a1","a2")]
        ties = {"A": [{"claim": c["id"], "observation": "return", "status": "established"} for c in claims],
                "C": [{"claim": "c1", "observation": "callback count", "status": "refuted"}]}
        for _ in range(2):
            result = review.method_inventory({}, inv, "deployment pair", claims, ties, {"B": {"old": ["body hit"]}})
            self.assertEqual((result["unexamined"], result["localized"], result["onlyStaticOrExecuted"],
                              result["noEvidence"]), (2, 4, 1, 1))
            self.assertEqual([r["entry"] for r in result["methods"] if not r["checks"]], ["B", "D"])
            self.assertTrue(result["methods"][0]["remaining"])
            claims.append({**claims[0], "id": "a3"})
            ties["A"].append({**ties["A"][0], "claim": "a3"})

    def test_reviewed_stage_two_keeps_the_original_source_and_exposes_unavailable_inventory(self):
        registration = {"id":"write","source":{"kind":"inferred default","record":"changed writer"},
                        "entry":"p.Write#apply(I)V","revisions":{"old":"a","new":"b"},
                        "domain":[0,1],"history":["write","read"],"observation":"same receiver state","comparison":"equal"}
        plan = {"schema":"prove-plan/v1","request":"Compare the writer","examples":[
            {"id":"001","boundary":"allow one return difference","preservationObligations":[registration]}]}
        from jsonschema import Draft202012Validator
        plan["order"] = ["001"]
        plan["examples"][0].update(review="reviewed", entry={"target":registration["entry"],"invocation":"route"},
                                   controls={"positive":["ordinary input"],"negative":["changed value"],"mutation":["changed writer"]},
                                   validation=[],done=[])
        Draft202012Validator(json.loads((ROOT/"llm-dlc/prove-plan.schema.json").read_bytes())).validate(plan)
        view = review.project(plan)
        self.assertEqual(view["claims"][0]["source"],registration["source"])
        self.assertEqual(view["claims"][0]["domain"]["history"],["write","read"])
        self.assertEqual(view["claims"][0]["status"],"pending")
        self.assertIsNone(view["bytecode"]["localized"])
        self.assertIn("allow one return difference",review.render(view,details=False))

    def test_no_inventory_differs_from_an_empty_complete_inventory(self):
        plan = {"schema":"java-change-plan/v1", "launches": {s:{"production":{"key":s}} for s in review.SIDES}}
        unknown = review.project(plan)
        self.assertIsNone(unknown["bytecode"]["localized"])
        empty = review.project({**plan, "inventory":{"changedDefinitions":[]}})
        self.assertEqual((empty["bytecode"]["status"],empty["bytecode"]["localized"]), ("complete",0))
        ambiguous = copy.deepcopy(plan)
        ambiguous["launches"]["new"]["production"]["manifestClassPath"] = {"unresolved":[{"reason":"provider order is unknown"}]}
        guessed = review.project({**ambiguous,"inventory":{"changedDefinitions":[]}})
        self.assertIsNone(guessed["bytecode"]["localized"])
        self.assertEqual(guessed["bytecode"]["unknown"]["underAssumedOrder"]["localizedCandidates"],0)
        reordered = copy.deepcopy(plan)
        reordered["launches"]["new"]["production"]["key"] = "reordered graph"
        self.assertNotEqual(review.project(reordered)["pair"], unknown["pair"])


if __name__ == "__main__":
    unittest.main()
