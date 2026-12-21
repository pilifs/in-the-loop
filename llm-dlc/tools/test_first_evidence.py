"""Controls on the original collected bytes for the first-attempt publisher."""
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import project_first_evidence as qualification
from project_evidence import JobOutput, load
from receipt_observers import contrast

ROOT = Path(__file__).resolve().parents[2]


def registered(number, profile):
    path, = ROOT.glob(f"verification/projects/*/*/{number}/*/assessments/first-evidence-v1/plan.json")
    plan = load(path)
    rule = next(r for r in plan["firstEvidence"]["rules"] if r["profile"] == profile)
    binding = rule["collector"]
    reader = JobOutput(ROOT,binding["job"])
    return path, plan, rule, json.loads(reader.output(binding["output"])), reader.receipt


class FirstEvidence(unittest.TestCase):
    def test_a_guard_and_both_observed_populations_are_required(self):
        _,_,rule,raw,receipt = registered(2595,"finite-selector/v1")
        correct = qualification.finite(ROOT,rule,raw,receipt)
        self.assertEqual([correct[s]["count"] for s in qualification.SIDES], [4,4])
        for fault in ("missing", "duplicate", "no-side", "deployment"):
            data = copy.deepcopy(raw)
            if fault == "no-side":
                del data["sides"]["parent"]
            elif fault == "deployment":
                data["sides"]["parent"]["orderedArchives"] = data["sides"]["fix"]["orderedArchives"]
            else:
                call = data["sides"]["parent"]["calls"][0]
                rows = [s for s in call["stdout"].splitlines() if s.startswith("scenario=")]
                call["stdout"] = "\n".join(rows[:-1]+([rows[0]] if fault=="duplicate" else []))
            result = qualification.finite(ROOT,rule,data,receipt)
            self.assertEqual((result["parent"]["status"],result["fix"]["status"]), ("incomplete","complete"),fault)
        for keys, rows in (([],[]),(["a","a"],[("a",True),("a",True)]),(["a","b"],[("a",True),("a",True)])):
            with self.assertRaises(ValueError):
                qualification.census(keys,rows)

    def test_every_selector_leaves_a_registered_schedule_obligation_open(self):
        path,plan,rule,_,_ = registered(2595,"finite-selector/v1")
        pair, report = load(path.with_name("comparison.json")),load(path.with_name("review.json"))
        rule["remaining"]["schedules"] = ["a second requester can interleave"]
        # Only the declaration changes. The actual collector and eight observations are reopened.
        plan["firstEvidence"]["rules"] = [rule]
        by_job = {"jobs":[{"id":rule["collector"]["job"],"result":{"where":"collected"}}]}
        with patch.object(qualification,"load",return_value=plan):
            qualification.attach(ROOT,pair,report,by_job)
        got = next(r for r in report["qualifiedQuestions"] if r["id"] == rule["claim"])
        self.assertEqual(got["verdict"],"open")
        self.assertIn("schedules",got["firstOperation"])
        self.assertEqual(report["firstEvidence"]["results"][0]["sides"]["fix"]["count"],4)

    def test_swapped_method_revision_scalar_certificate_and_altered_loop_withhold_the_rule(self):
        for n, kind in ((1875,"signed-offset/v1"),(8850,"nested-search/v1")):
            _,_,rule,raw,receipt = registered(n,kind)
            self.assertEqual(qualification.bytecode(ROOT,rule,raw,receipt)["fix"]["status"],"checked")
            wrong = copy.deepcopy(rule)
            wrong["revisions"]["fix"] = rule["revisions"]["parent"]
            self.assertIn("revision",qualification.bytecode(ROOT,wrong,raw,receipt)["fix"]["firstOperation"])
            wrong = copy.deepcopy(rule)
            wrong["method"] = ("org/apache/commons/lang3/StringUtils.isEmpty(Ljava/lang/CharSequence;)Z" if n==1875
                               else rule["method"].replace("([I[III)I","([IIII)I"))
            self.assertEqual(qualification.bytecode(ROOT,wrong,raw,receipt)["fix"]["status"],"incomplete")
            if n == 8850:
                changed = copy.deepcopy(raw)
                changed["originals"]["fix"]["result"] = changed["seeds"][rule["variant"]]["result"]
                self.assertEqual(qualification.bytecode(ROOT,rule,changed,receipt)["fix"]["status"],"incomplete")

    def test_unknown_checker_keeps_the_historical_grade_until_a_matching_recheck(self):
        _,_,rule,raw,receipt = registered(2595,"finite-selector/v1")
        del raw["sides"]["parent"]["native"]["property"]["libTree"]
        held = qualification.finite(ROOT,rule,raw,receipt)["parent"]["strict"]
        self.assertEqual((held["nativeHistorical"]["status"],held["nativeCurrent"],held["soundness"]),
                         ("original JVM refutation","open","withheld"))
        self.assertIn("checker revision",held["reason"])
        rule["nativeRechecks"] = {"parent":rule["collector"]}
        view = {"jobs":[{"id":rule["collector"]["job"],"result":{"where":"collected"}}]}
        recovered = qualification.finite(ROOT,rule,raw,receipt,view=view)["parent"]["strict"]
        self.assertEqual((recovered["soundness"],recovered["nativeCurrent"]), ("rechecked","original JVM refutation"))
        self.assertEqual(recovered["recheck"]["receiptSha256"],rule["collector"]["receiptSha256"])

    def test_limits_and_write_order_distinguish_alternatives_that_share_the_weak_readback(self):
        for n in (1698,4572):
            path, = ROOT.glob(f"verification/projects/*/*/{n}/*/assessments/first-evidence-v1/plan.json")
            challenge = load(path)["observerChallenge"]
            observed = contrast(challenge)
            self.assertEqual(qualification.challenge(challenge,observed)["status"],"distinguished")
            left,right = observed.values()
            left[challenge["distinguishing"]] = right[challenge["distinguishing"]]
            with self.assertRaisesRegex(ValueError,"did not distinguish"):
                qualification.challenge(challenge,observed)

    def test_formal_predicate_registration_rejects_self_confirmation_and_incomplete_selectors(self):
        import hashlib
        import tempfile
        import project_formal_predicate
        from project_pr import Problem

        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            asset = root / "case/public"
            (asset / "caller").mkdir(parents=True)
            (asset / "controls").mkdir(parents=True)
            caller_src = b"public final class FieldLaw { public static boolean reciprocal(int q) { return q == 5; } }\n"
            ctrl_src = (
                b"public final class FieldControl { public static void main(String[] a) { "
                b"System.out.println(\"{\\\"selector\\\":1,\\\"predicate\\\":false,\\\"lookupAgree\\\":false,\\\"control\\\":true}\"); } }\n"
            )
            (asset / "caller/FieldLaw.java").write_bytes(caller_src)
            (asset / "controls/FieldControl.java").write_bytes(ctrl_src)
            ctrl_sha = hashlib.sha256(ctrl_src).hexdigest()
            plan = {
                "claims": [{"id": "C.law", "role": "Formal obligation"}],
                "route": {
                    "kind": "public-comparison",
                    "asset": "case/public",
                    "formalAttempt": {
                        "claim": "C.law",
                        "entry": "FieldLaw#reciprocal(int)",
                        "parameter": "q",
                        "assume": "q == 1 || q == 5",
                        "assert": "result",
                        "selectors": [1, 5],
                        "expected": {"parent": [False, True], "fix": [True, True]},
                        "unwind": 32,
                        "maxArrayLength": 96,
                        "providers": [
                            {"role": "caller", "class": "FieldLaw"},
                            {"role": "control", "class": "FieldControl"},
                            {"role": "module", "class": "org.example.Field"},
                        ],
                        "independentControl": {
                            "class": "FieldControl",
                            "source": "controls/FieldControl.java",
                            "sourceSha256": ctrl_sha,
                            "agreeField": "lookupAgree",
                            "summary": "Independent map lookup check.",
                        },
                    },
                },
            }
            valid = project_formal_predicate.validate_registration(root, plan)
            self.assertEqual((valid["selectors"], valid["envelope"]), ([1, 5], [1, 5]))

            # 1. Partial/sampled selector list rejected.
            partial = copy.deepcopy(plan)
            partial["route"]["formalAttempt"]["selectors"] = [1]
            partial["route"]["formalAttempt"]["expected"] = {"parent": [False], "fix": [True]}
            with self.assertRaisesRegex(Problem, "admitted guard set"):
                project_formal_predicate.validate_registration(root, partial)

            # 2. Self-confirming control class rejected.
            same_cls = copy.deepcopy(plan)
            same_cls["route"]["formalAttempt"]["independentControl"]["class"] = "FieldLaw"
            with self.assertRaisesRegex(Problem, "never the predicate"):
                project_formal_predicate.validate_registration(root, same_cls)

            # 3. `agreeField == 'predicate'` self-agreement rejected.
            self_field = copy.deepcopy(plan)
            self_field["route"]["formalAttempt"]["independentControl"]["agreeField"] = "predicate"
            with self.assertRaisesRegex(Problem, "agreeField"):
                project_formal_predicate.validate_registration(root, self_field)

            # Supplying a separate display field cannot make predicate its own oracle.
            self_field["route"]["formalAttempt"]["independentControl"]["field"] = "property"
            with self.assertRaisesRegex(Problem, "agreeField"):
                project_formal_predicate.validate_registration(root, self_field)

            # 4. Control source referencing generated `verificationselectors` wrapper rejected.
            wrapper_bytes = b"public final class FieldControl { Object x = verificationselectors.Calls.class; }\n"
            (asset / "controls/WrapperControl.java").write_bytes(wrapper_bytes)
            wrapper_plan = copy.deepcopy(plan)
            wrapper_plan["route"]["formalAttempt"]["independentControl"].update(
                source="controls/WrapperControl.java",
                sourceSha256=hashlib.sha256(wrapper_bytes).hexdigest(),
            )
            with self.assertRaisesRegex(Problem, "generated specialization"):
                project_formal_predicate.validate_registration(root, wrapper_plan)

    def test_predicate_control_and_replay_must_load_the_registered_module(self):
        from project_formal_predicate import _check_provider_origins
        from project_pr import Problem

        spec = {"providers": [{"role": "module", "class": "Field"}]}
        pins = [{"file": "parent/app.jar", "sha256": "a" * 64}, {"file": "dep.jar", "sha256": "b" * 64}]
        archives = [{**pin, "file": "/work/" + pin["file"]} for pin in pins]
        argv = ["prove", "--classes", "/caller", "--classpath", "/work/parent/app.jar", "--classpath", "/work/dep.jar"]
        formal = {"classpath": pins, "native": {"argv": argv}}
        replay = {"orderedArchives": archives, "calls": [
            {"loadedClassOrigin": "/caller", "loadedOrigins": {"Field": ["/work/parent/app.jar"]}},
        ]}
        ctrl = {"providerOrigins": {"Field": [{"kind": "archive", **pins[0]}]}}

        def check():
            _check_provider_origins(spec, formal, ctrl, replay, {"Field": 0}, {"app.jar"})

        check()
        # Both files and both digests exist, but only one pairing and position is correct.
        for pin in (pins[1], {**pins[0], "sha256": pins[1]["sha256"]}):
            ctrl["providerOrigins"]["Field"] = [{"kind": "archive", **pin}]
            with self.assertRaisesRegex(Problem, "wrong archive"):
                check()
        ctrl["providerOrigins"]["Field"] = [{"kind": "archive", **pins[0]}]
        for loaded in ({}, {"Field": ["/work/dep.jar"]}, {"Field": ["/work/parent/app.jar", "/work/dep.jar"]}):
            replay["calls"][0]["loadedOrigins"] = loaded
            with self.assertRaisesRegex(Problem, "direct replay"):
                check()

    def test_predicate_statement_binds_the_declared_int_and_admitted_witness(self):
        from project_formal_predicate import _strict_statement_ok

        spec = {"entry": "Law#holds(int)", "assume": "q == -1", "parameter": "q", "selectors": [-1],
                "bounds": {"unwind": 32, "maxArrayLength": 96}}
        value = {"name": "q", "type": "int", "value": -1}
        row = {
            "target": spec["entry"], "assert": "false", "assume": spec["assume"], "verdict": "violation",
            "stated": {"gap_mode": "strict", "checker": {"engine": "native"}, "bounds": {"unwind": 32},
                       "domain": {"parameters": [{"name": "q", "type": "int", "kind": "primitive", "null": False}]},
                       "observations": {"exceptions": "none may be thrown"}},
            "search": {"properties": 1, "max_array_length": 96}, "counterexample": {"inputs": [value]},
        }
        self.assertTrue(_strict_statement_ok(row, spec, "false"))
        for change in ({"name": "other"}, {"type": "long"}, {"value": "-1"}, {"value": 1}):
            bad = {**row, "counterexample": {"inputs": [{**value, **change}]}}
            self.assertFalse(_strict_statement_ok(bad, spec, "false"))
        row["stated"]["domain"]["parameters"] = []
        self.assertFalse(_strict_statement_ok(row, spec, "false"))


if __name__ == "__main__":
    unittest.main()
