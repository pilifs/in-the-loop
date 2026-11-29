"""Preservation accounting on committed inputs and a known four-method control."""
import copy
import json
from pathlib import Path
import shutil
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
        self.assertNotIn("unexaminedBodyInstructions", mc)
        text = review.render(result)
        for name in mc["uncertainClasses"]:
            self.assertIn(f"- `{name}`", text)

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
        inv.update(methodSizeUnit="decoded JVM instructions")
        inv["changedDefinitions"][0].update(old=[], new=[])
        for method, old, new in zip(methods, (90, 5, 60, 2), (90, 7, 60, 4)):
            method["sides"] = {"old":{"instructions":old}, "new":{"instructions":new}}
        def totals():
            return review.method_inventory({}, inv, "deployment pair", claims, ties, {})["unexaminedBodyInstructions"]
        self.assertEqual(totals(), {"old":7,"new":11})
        del methods[1]["sides"]["old"]["instructions"]
        self.assertEqual(totals(), {"old":None,"new":11})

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
        registration["firstBlocker"] = "a caller must retain the receiver"
        blocked = review.project(plan)["claims"][0]
        self.assertEqual((blocked["id"], blocked["status"]), (view["claims"][0]["id"], "blocked"))
        registration["domain"] = [0,1,2]
        self.assertNotEqual(review.project(plan)["claims"][0]["id"], blocked["id"])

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

    def test_field_decision_keeps_the_source_plan_and_rechecks_its_receipts(self):
        from targets import change_plan, preservation_scope
        original = ROOT / "verification/preservation/cases/324"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "original" / "plan.json"
            shutil.copytree(original / "receipts", source.parent / "receipts")
            plan = json.loads((original / "plan.json").read_bytes())
            plan["claims"].append({"id":"ordinary control", "cohort":"control", "status":"open"})
            source.write_text(json.dumps(plan))
            before = review.project(plan, source.parent)
            decision = {"measurement":plan["claims"][0]["executionKey"], "fieldChanges":[{
                "inputEquals":0, "field":"callback count", "expectedNew":1, "decision":"fixture review"}]}
            decisions = root / "decision.json"
            decisions.write_text(json.dumps(decision))
            out = root / "reviewed" / "assessment.json"
            change_plan.main(["assess-fields", "--report",str(source), "--decisions",str(decisions), "--output",str(out)])
            assessment = json.loads(out.read_bytes())
            view = review.project(assessment, out.parent)
            self.assertEqual(view["pair"], before["pair"])
            self.assertEqual(view["bytecode"]["unexamined"], before["bytecode"]["unexamined"])
            self.assertEqual([c["id"] for c in view["claims"][:-1]], [c["id"] for c in before["claims"]])
            self.assertEqual([c["cohort"] for c in view["claims"]], ["registered","additional","control","reviewed"])
            revised = view["claims"][-1]
            self.assertEqual(revised["originalClaim"], before["claims"][1]["id"])
            self.assertEqual([w["arguments"] for w in revised["observations"]], [1,2])
            self.assertTrue((out.parent / revised["evidence"]["path"]).is_file())
            self.assertIn("Reviewed checks [1 refuted]", review.render(view, details=False))

            altered = copy.deepcopy(assessment)
            altered["claims"][1].update(status="established", witnesses=[])
            reread = review.project(altered, out.parent)
            self.assertEqual([r["status"] for r in reread["claims"]], ["established","refuted","open","blocked"])
            self.assertIn("rescoring", reread["assessmentBlocker"])
            stale = copy.deepcopy(plan)
            stale["launches"]["new"]["production"]["jdk"] = "another JDK"
            with self.assertRaisesRegex(ValueError, "another effective deployment"):
                preservation_scope.assess_plan(stale, source.parent, decision["measurement"], decision["fieldChanges"])
            raw = source.parent / plan["claims"][0]["receipt"]["path"]
            raw.write_text("{}")
            lost = review.project(assessment, out.parent)
            self.assertEqual(lost["bytecode"]["unexamined"], 1)
            self.assertEqual(lost["claims"][-1]["status"], "blocked")
            self.assertIn("evidence", lost["assessmentBlocker"])
            source.write_text("{}")
            absent = review.project(assessment, out.parent)
            self.assertIsNone(absent["bytecode"]["localized"])
            self.assertTrue(all(c["status"] == "blocked" for c in absent["claims"]))


if __name__ == "__main__":
    unittest.main()
