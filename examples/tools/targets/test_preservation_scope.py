"""Qualification and approval change only the exact statement they name."""
import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from targets import change_inventory, preservation_candidates, preservation_routes, preservation_scope

ROOT=Path(__file__).resolve().parents[3]


class PreservationScope(unittest.TestCase):
    def test_scoped_tuple_keeps_siblings_and_unapproved_inputs_equal(self):
        wrap=lambda v:{"return":json.dumps(v)}
        spec={"predictionEncoding":"typed-public-fields/v1","generatedObserver":{"sha256":"observer"},
              "cases":[{"expected":wrap([1,1])},{"expected":wrap([2,1])}]}
        rule={"input":0,"path":[0],"expectedNew":2,"decision":"review-01"}
        allowed=preservation_scope.changes(spec,{"fieldChanges":[rule]})
        self.assertTrue(preservation_scope.field_outcome(wrap([1,1]),wrap([2,1]),allowed[0]))
        self.assertFalse(preservation_scope.field_outcome(wrap([1,1]),wrap([2,2]),allowed[0]))
        self.assertFalse(preservation_scope.field_outcome(wrap([2,1]),wrap([2,2]),allowed.get(1,[])))
        with self.assertRaisesRegex(ValueError,"overlapping"):
            preservation_scope.changes(spec,{"fieldChanges":[rule,rule]})
        with self.assertRaisesRegex(ValueError,"outside"):
            preservation_scope.changes(spec,{"fieldChanges":[{**rule,"path":[5]}]})

    def test_weaker_domain_vacuity_and_unmeasured_effects_get_no_credit(self):
        req={field:field for field in preservation_scope.DIMENSIONS}
        def check(actual,status="established",**overrides):
            args={"evidence":"checked record","vacuity":"non-vacuous",**overrides}
            return preservation_scope.qualify(req,actual,status,**args)
        proved=check(req)
        self.assertEqual(proved["status"],"established")
        for k in ("observable","environment","depth","identity","domain","exit","gaps","bounds","allowed"):
            self.assertEqual(check({**req,k:"different"})["status"],"open")
        self.assertEqual(check(req,vacuity="vacuous")["status"],"open")
        self.assertEqual(check(req,status="refuted")["status"],"open")
        refuted=check(req,status="refuted",witness={"input":0})
        self.assertEqual(preservation_scope.reconcile([proved,refuted]),"disputed")

    def test_actual_jbmc_root_statement_rejects_a_stronger_projection_or_a_changed_model(self):
        before=ROOT/"verification/qualified-array-projections/nullable-shared-binary-length-2-right-root-alternative.stdout"
        example=next((ROOT/"examples").glob("197-*"))
        actual=json.loads(before.read_bytes())
        target="arrays.Update#apply([I[I)I"
        def qualify(claim):
            dispatch=preservation_routes.dispatch(claim,target,"explicit array roots","jbmc")
            return preservation_routes.import_proof(dispatch,claim,actual,{"sha256":change_inventory.file_digest(before)})
        requested=json.loads((example/"claims/right-root.json").read_bytes())
        self.assertEqual(qualify(requested)["status"],"refuted")
        native = preservation_routes.dispatch(requested,target,"explicit array roots","native")
        jbmc = preservation_routes.dispatch(requested,target,"explicit array roots","jbmc")
        self.assertNotEqual(native["id"],jbmc["id"])
        self.assertEqual(native["semanticId"],jbmc["semanticId"])
        stronger=json.loads((example/"claims/both-roots.json").read_bytes())
        self.assertEqual(qualify(stronger)["status"],"open")
        self.assertEqual(qualify({**requested,"bounds":{**requested["bounds"], "maxArrayLength":3}})["status"],"open")
        self.assertEqual(qualify({**requested,"admittedWitnesses":[]})["status"],"open")
        self.assertEqual(qualify({**requested,"boundEnvironment":{"modelDigest":"different"}})["status"],"open")
        self.assertEqual(qualify({**requested,"allowedChange":"left != null"})["status"],"unsupported")
        self.assertEqual(qualify({**requested,"historyDepth":2})["status"],"open")

    def test_original_decision_survives_a_new_field_assessment_and_empty_complement(self):
        from targets.preservation_experiment import assess
        basis={"deployment":"pair"}
        data={}
        for s,rows in (("old",[[1,1,1]]),("new",[[1,2,2]])):
            data[s]={"rows":rows,"replayDigest":change_inventory.digest(rows),"domainSize":1}
        rec={"identity":change_inventory.digest(basis),"basis":basis,"measurements":data,"sha256":change_inventory.digest(data),
             "columns":["input","return","callback"]}
        specs=[{"fields":[f]} for f in ("return","callback")]
        prior=[r["id"] for r in assess(rec["columns"],data,specs,rec["identity"])]
        dec={"inputEquals":1,"field":"return","expectedNew":2,"decision":"return review"}
        post=preservation_scope.reassess(rec,specs,[dec],prior=prior)
        self.assertEqual([r["status"] for r in post["prior"]],["refuted","refuted"])
        self.assertEqual([r["status"] for r in post["claims"]],["vacuous","refuted"])
        region={k:v for k,v in dec.items() if k!="inputEquals"}
        region["where"]={"op":"ge","path":[],"value":1}
        scoped=preservation_scope.reassess(rec,specs,[region],prior=prior)
        self.assertEqual([r["status"] for r in scoped["claims"]],["vacuous","refuted"])
        with self.assertRaisesRegex(ValueError,"out-of-domain"):
            preservation_scope.reassess(rec,specs,[{**dec,"inputEquals":3}],prior=prior)
        stale=copy.deepcopy(rec)
        stale["measurements"]["new"]["rows"][0][1]=9
        with self.assertRaisesRegex(ValueError,"stale"):
            preservation_scope.reassess(stale,specs,[dec],prior=prior)

    def test_trigger_policy_uses_real_instructions_and_budget(self):
        old={"call":[(2,"java.util.Optional#orElseGet(Ljava/util/function/Supplier;)Ljava/lang/Object;")]}
        new={"call":[(4,"p.Fallback#get()I"),(7,"java.util.Optional#orElse(Ljava/lang/Object;)Ljava/lang/Object;")]}
        self.assertIn("callback count and order",preservation_candidates.classify(old,new))
        self.assertIn("callback count and order",preservation_candidates.classify(
            {"call":[(1,"p.F#get()I")],"guarded call":[(1,"p.F#get()I")]},{"call":[(5,"p.F#get()I")]}))
        from targets import preservation_boundaries
        from unittest.mock import patch
        writes=[{"pc":2,"entry":"java.sql.Statement#executeUpdate(Ljava/lang/String;)I"}]
        def measured(view,_):
            return {"p.Writer#write()V":{"methodDigest":view,"classSha256":view,"calls":writes,"handlers":0}}
        with patch.object(preservation_boundaries,"reachable",measured):
            self.assertEqual(preservation_boundaries.nominate({"old":"A","new":"B"},["p.Writer#write()V"]),[])
            writes.append({"pc":5,"entry":"java.sql.Connection#commit()V"})
            named,=preservation_boundaries.nominate({"old":"A","new":"B"},["p.Writer#write()V"])
            self.assertEqual(named["status"],"candidate")
            self.assertIn("separate physical connection",named["oracle"])
        with self.assertRaisesRegex(ValueError,"three"):
            preservation_candidates.nominate({}, {}, budget=4)


if __name__ == "__main__":
    unittest.main()
