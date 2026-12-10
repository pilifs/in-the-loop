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


if __name__ == "__main__":
    unittest.main()
