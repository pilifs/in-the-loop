#!/usr/bin/env python3
"""A review's first lines say what it found wrong, and its own question is worded as the comparison it is.

    python3 llm-dlc/tools/test_review_findings.py

Until 2026-12-04 a review headed with "covered", "open" or "refuted". Jackson Core #1818's page said nothing in its
first lines of the two behaviours its merge changed, and Commons Codec #455's said "Primary intent — refuted" of a
fix that held (VF-113). The first lines are now generated from the claims and their observations
(review_findings.py). In process, on made-up reviews in the shapes the publisher writes.
"""
import copy
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "jobs"))
import project_assessment  # noqa: E402
import project_review  # noqa: E402
import review_findings as found  # noqa: E402

PARENT, FIX = "a" * 40, "b" * 40
RECEIPT = "runs/20261205-made-up/observations.json"


def side(observation=None, conclusion="matched", **more):
    if observation is None:
        return {"kind": "open", "conclusion": "open", "blocker": "prepare and run the registered claim", **more}
    return {"kind": "finite original JVM", "conclusion": conclusion, "observation": {"return": observation}, "receipt": RECEIPT, **more}


def claim(ident, role, parent, fix, expected=None, statement=None):
    """A claim as the publisher collects it. PARENT and FIX are (observed, conclusion) or None for a side nothing ran."""
    row = {"id": ident, "role": role, "statement": statement or f"What {ident} says.", "domain": f"The inputs of {ident}.",
           "basis": "An independent basis.", "sides": {"parent": side(*parent) if parent else side(), "fix": side(*fix) if fix else side()}}
    if expected:
        row["expected"] = {"parent": {"return": expected[0]}, "fix": {"return": expected[1]}}
    return row


def review(*claims, kind="landed", questions=(), **more):
    return {"schema": "project-pr-review/v1", "state": "reported", "url": "https://github.com/acme/widgets/pull/7", "kind": kind,
            "summary": "A made-up change to widget counting.", "revisions": {"parent": PARENT, "fix": FIX},
            "compare": "https://github.com/acme/widgets/compare/a...b", "claims": list(claims), "questions": list(questions),
            "attempts": [], "freshBuilds": [], "jarComparisons": {}, "setup": None, "priorWork": None,
            "preservation": {"controls": [], "unexpectedDifferences": [], "contradictedProperties": [], "changedMethodDenominator": None,
                             "inventory": None, "untiedChanges": None},
            "metrics": {"sideConclusions": {}, "timeToFirstUsefulSeconds": None, "maintainerQuestions": len(questions), "openFormalSides": 0},
            **more}


INTENT = claim("q1", "Intent", ("old", "matched"), ("new", "matched"), ("old", "new"))
CONTROL = claim("q3", "Control", ("same", "matched"), ("same", "matched"), ("same", "same"))
REGRESSED = claim("q6", "Remaining defect", ("9007199254740993", "matched"), ("9007199254740992", "matched"),
                  ("9007199254740993", "9007199254740992"), "The parent keeps the exact long. Predict the merge rounds it through a double.")
OVERFLOW = claim("q7", "Remaining defect", ("overflow", "matched"), ("9223372036854775807", "matched"), ("overflow", "9223372036854775807"))
LEFT = claim("q5", "Remaining defect", ("NumberFormatException", "matched"), ("NumberFormatException", "matched"),
             ("NumberFormatException", "NumberFormatException"))
UNSEEN = claim("q8", "Remaining defect", None, None)


class WhatAReviewFound(unittest.TestCase):
    def test_what_the_merge_changed_heads_the_page_with_its_values_on_both_revisions_then_what_the_pull_request_left(self):
        subject = review(INTENT, CONTROL, LEFT, REGRESSED, OVERFLOW, UNSEEN)
        lines = found.headline(subject)
        self.assertEqual(lines[0], "## What this review found")
        titles = [line for line in lines if line.startswith("**")]
        self.assertEqual([t.split("**")[1] for t in titles],
                         ["Changed by the merge, and registered as a defect — 2.", "Left in place by the pull request — 1."])
        items = [line for line in lines if line.startswith("- ")]
        self.assertEqual([i.split(" · ")[0] for i in items], ["- `q6`", "- `q7`", "- `q5`"])   # the unobserved prediction heads nothing
        self.assertIn("The parent keeps the exact long. Predict the merge rounds it through a double. "
                      "The parent `aaaaaaaaaaaa` returned `9007199254740993`. The merge `bbbbbbbbbbbb` returned `9007199254740992`. "
                      f"[Claim](#remaining-defect--q6) · [Evidence]({RECEIPT}) · candidate ", items[0])
        self.assertIn("Both revisions returned `NumberFormatException`.", items[2])
        page = project_review.render(subject)
        head = page.split("## Caller claims")[0]
        self.assertTrue(page.startswith("# Proof Workflow review\n\nA made-up change to widget counting.\n\n## What this review found\n\n"
                                        "**Changed by the merge, and registered as a defect — 2.**"))
        self.assertLess(head.index("`q7`"), head.index("**Left in place by the pull request"))
        self.assertLess(head.index("**Left in place by the pull request"), head.index("**Primary intent — the change was observed as predicted"))
        self.assertIn("### Remaining defect · q6", page)                                           # what the first lines point at

    def test_a_registered_defect_the_jvm_did_not_bear_out_or_saw_on_one_revision_is_not_headed_as_one_that_was_observed(self):
        gone = claim("q5", "Remaining defect", ("still wrong", "matched"), ("right", "unexpected difference"), ("still wrong", "still wrong"))
        never = claim("q6", "Remaining defect", ("right", "unexpected difference"), ("right", "unexpected difference"), ("wrong", "wrong"))
        half = claim("q7", "Remaining defect", ("wrong", "matched"), None, ("wrong", "wrong"))
        rows = found.findings(review(INTENT, gone, never, half, LEFT))
        self.assertEqual([(r["claim"], r["shape"]) for r in rows], [("q5", "both"), ("q7", "one-side"), ("q5", "not-as-predicted"), ("q6", "not-as-predicted")])
        lines = found.headline(review(INTENT, gone, never, half))
        titles = [line.split("**")[1] for line in lines if line.startswith("**")]
        self.assertEqual(titles, ["Registered as a defect, and observed on one revision only — 1.",
                                  "Registered as a defect, and not observed as predicted — 2."])       # neither "changed by" nor "left in place"
        text = "\n".join(lines)
        self.assertIn("- `q5` · What q5 says. The parent `aaaaaaaaaaaa` returned `still wrong`. The merge `bbbbbbbbbbbb` returned `right`, "
                      "where it was predicted to return `still wrong`.", text)
        self.assertIn("- `q7` · What q7 says. The parent `aaaaaaaaaaaa` returned `wrong`. The merge `bbbbbbbbbbbb` was not observed.", text)
        # A side the record says failed, with no value kept, is a prediction not borne out, and no "nothing says yet".
        silent = claim("q8", "Remaining defect", ("wrong", "matched"), None, ("wrong", "wrong"), "Predict both still give wrong")
        silent["sides"]["fix"] = {"kind": "open", "conclusion": "refuted", "receipt": "f.json"}
        row, = found.findings(review(INTENT, silent))
        self.assertEqual((row["shape"], row["observed"]), ("not-as-predicted", {"parent": {"return": "wrong"}}))
        self.assertIn("- `q8` · Predict both still give wrong. The parent `aaaaaaaaaaaa` returned `wrong`. "          # its own sentence
                      "The merge `bbbbbbbbbbbb` did not bear out its prediction (refuted).", "\n".join(found.headline(review(INTENT, silent))))
        unseen = claim("q9", "Remaining defect", None, None)
        unseen["sides"]["fix"] = {"kind": "open", "conclusion": "refuted"}
        self.assertEqual(found.findings(review(INTENT, unseen))[0]["shape"], "not-as-predicted")
        # A predicted regression that showed with another value than predicted is not headed as the one predicted.
        other = claim("q6", "Remaining defect", ("exact", "matched"), ("garbage", "unexpected difference"), ("exact", "rounded"))
        self.assertEqual(found.findings(review(INTENT, other))[0]["shape"], "not-as-predicted")

    def test_the_words_say_what_was_registered_and_observed_and_no_more(self):
        lines = found.headline(review(INTENT, REGRESSED))
        self.assertEqual(lines[2], "**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM "
                                   "observed a different result on the merge than on the parent. Read it as a candidate regression until someone has "
                                   "classified it: the difference may also be the change at work beside a defect it left.")
        self.assertNotIn("predicted before", "\n".join(lines))        # a plan revised after its results would make that false
        # A control that fails on the fix side alone is the change reaching it, not the harness.
        control = claim("q3", "Control", ("same", "matched"), ("other", "unexpected difference"), ("same", "same"))
        self.assertNotIn("A control is among them", "\n".join(found.headline(review(INTENT, control))))
        # Two values that differ only past where they are cut are not printed as if they were the same.
        long = claim("q6", "Remaining defect", ("x" * 300 + "a", "matched"), ("x" * 300 + "b", "matched"))
        said = found.headline(review(INTENT, long))[4]
        self.assertIn("The two revisions gave different values that read the same as far as they are shown here", said)
        # A statement of several lines stays one list item, and a question asked twice is one finding.
        broken = claim("q6", "Remaining defect", ("a", "matched"), ("b", "matched"), statement="First line.\n\n## Not a heading\nlast.")
        self.assertIn("- `q6` · First line. ## Not a heading last. The parent", found.headline(review(INTENT, broken))[4])
        self.assertEqual(len(found.findings(review(INTENT, questions=["Is it supported?", {"question": "Is it  supported?"}]))), 1)
        self.assertEqual(found.value({"return": "a``b"}), "returned ``` a``b ```")

    def test_a_review_that_found_nothing_beyond_its_question_has_no_such_section(self):
        self.assertEqual(found.headline(review(INTENT, CONTROL)), [])
        self.assertEqual(found.headline(review(INTENT, UNSEEN, questions=["Is reuse supported?"])), [])
        self.assertNotIn("What this review found", project_review.render(review(INTENT, CONTROL)))

    def test_a_fix_side_that_did_not_behave_as_predicted_is_a_finding_and_a_parent_that_alone_did_not_is_none(self):
        missed = claim("q1", "Intent", ("[in, out, after]", "matched"), ("[in, out]", "unexpected difference"), ("[in, out, after]", "[in, out, after]"))
        parent_only = claim("q4", "Challenge", ("X", "unexpected difference"), ("Y", "matched"), ("Z", "Y"))
        rows = found.findings(review(missed, parent_only, CONTROL))
        self.assertEqual([(r["claim"], r["kind"], r["shape"]) for r in rows], [("q1", "unpredicted", "merge-only")])
        lines = found.headline(review(missed, parent_only, CONTROL))
        self.assertIn("**Not as predicted on the merge — 1.**", lines[2])
        self.assertIn("- `q1` (Intent) · What q1 says. The parent `aaaaaaaaaaaa` returned `[in, out, after]`. The merge `bbbbbbbbbbbb` returned "
                      "`[in, out]`, where it was predicted to return `[in, out, after]`.", lines[4])

    def test_a_failure_on_both_revisions_with_the_control_among_them_points_at_the_harness(self):
        def thrown(ident, role):
            row = claim(ident, role, None, None, ("ok", "ok"))
            for name in ("parent", "fix"):
                row["sides"][name] = {"kind": "finite original JVM", "conclusion": "unexpected difference", "receipt": RECEIPT,
                                      "observation": {"throws": "java.lang.RuntimeException"}}
            return row
        lines = found.headline(review(thrown("metadata", "Intent"), thrown("control", "Control")))
        self.assertIn("**Not as predicted on either revision — 2.**", lines[2])
        self.assertIn("The merge `bbbbbbbbbbbb` threw `java.lang.RuntimeException`, where it was predicted to return `ok`.", lines[4])
        self.assertIn("A control is among them: the harness or the fixture is the likelier cause.", lines)

    def test_a_property_the_jvm_refuted_says_at_which_inputs_and_a_side_with_no_value_says_where_it_stands(self):
        replayed = claim("all-padding", "Formal obligation", None, None, statement="The version starts beneath Since.")
        replayed["sides"] = {"parent": {"kind": "finite original JVM", "conclusion": "refuted by original JVM", "receipt": "runs/j/native-parent.json",
                                        "witnesses": [["3"], ["4", "x"]], "observations": [{"args": ["3"], "value": False}]},
                             "fix": {"kind": "finite original JVM", "conclusion": "refuted by original JVM", "receipt": "runs/j/native-fix.json",
                                     "witnesses": [["6"]], "observations": [{"args": ["6"], "value": False}]}}
        row, = found.findings(review(replayed, kind="proposed"))
        self.assertEqual((row["kind"], row["shape"], row["observed"]),
                         ("unpredicted", "both", {"parent": {"violatedAt": ["3", "4 x"]}, "fix": {"violatedAt": ["6"]}}))
        lines = found.headline(review(replayed, kind="proposed"))
        self.assertIn("The parent `aaaaaaaaaaaa` violated the property at `3`, `4 x`. The submitted revision `bbbbbbbbbbbb` violated the property at `6`. "
                      "[Claim](#formal-obligation--all-padding) · [Parent evidence](runs/j/native-parent.json) · [Fix-side evidence](runs/j/native-fix.json)", lines[4])
        strict = claim("bytes", "Narrower obligation", None, None)
        strict["sides"] = {"parent": {"kind": "formal proof", "conclusion": "established", "receipt": "p.json"},
                           "fix": {"kind": "qualified counterexample", "conclusion": "refuted", "receipt": "f.json",
                                   "witness": [{"input": "bytes(code=13)", "contract": "result == 1", "actual": "0"}]}}
        row, = found.findings(review(strict))
        self.assertEqual((row["shape"], row["observed"]), ("merge-only", {"fix": {"counterexample": "bytes(code=13)", "actual": "0"}}))
        self.assertIn("The parent `aaaaaaaaaaaa` bore out its prediction (established). The merge `bbbbbbbbbbbb` has a counterexample at "
                      "`bytes(code=13)` that the original JVM reproduced (it gave `0`).", found.headline(review(strict))[4])
        earlier = {"id": "q2", "role": "Variation", "statement": "S.", "domain": "D.",
                   "sides": {"parent": {"outcome": "matched", "receipt": "r"}, "fix": {"outcome": "refuted by original JVM", "receipt": "r"}}}
        self.assertIn("The merge `bbbbbbbbbbbb` did not bear out its prediction (refuted by original JVM).", found.headline(review(earlier))[4])

    def test_every_finding_has_an_id_that_publishing_again_and_a_later_assessment_of_the_same_claim_keep(self):
        subject = review(INTENT, REGRESSED, LEFT, UNSEEN, questions=["Is reuse of the builder supported?", {"question": "Does the limit count the header?"}])
        rows = found.findings(subject)
        self.assertEqual([(r["kind"], r["shape"], r.get("claim")) for r in rows],
                         [("remaining-defect", "changed", "q6"), ("remaining-defect", "both", "q5"), ("question", "question", None),
                          ("question", "question", None), ("remaining-defect", "not-observed", "q8")])
        self.assertEqual(rows, found.findings(copy.deepcopy(subject)))
        self.assertEqual(len({r["id"] for r in rows}), 5)
        self.assertTrue(all(r["id"].startswith("RC-") and len(r["id"]) == 13 for r in rows))
        reassessed = {**copy.deepcopy(subject), "assessment": "routing-1", "url": "https://github.com/Acme/Widgets/pull/7"}
        self.assertEqual([r["id"] for r in found.findings(reassessed)], [r["id"] for r in rows])
        other = {**copy.deepcopy(subject), "revisions": {"parent": PARENT, "fix": "c" * 40}}
        self.assertFalse({r["id"] for r in found.findings(other)} & {r["id"] for r in rows})
        # The observations a classification is made for are part of the finding, and the claim's words are not.
        reworded = copy.deepcopy(subject)
        reworded["claims"][1]["statement"] = "Said another way."
        changed = copy.deepcopy(subject)
        changed["claims"][1]["sides"]["fix"]["observation"] = {"return": "something else"}
        self.assertEqual(found.findings(reworded)[0]["observedSha256"], rows[0]["observedSha256"])
        self.assertNotEqual(found.findings(changed)[0]["observedSha256"], rows[0]["observedSha256"])
        self.assertEqual(found.findings({**subject, "state": "blocked"}), [])
        self.assertEqual(found.findings({**subject, "revisions": {"parent": PARENT}}), [])          # a review of one revision compares nothing
        # The id names the kind of finding and both revisions: the same claim on another parent is another candidate.
        self.assertNotEqual(found.candidate_id(subject, "remaining-defect", "q6"), found.candidate_id(subject, "unpredicted", "q6"))
        rebased = {**copy.deepcopy(subject), "revisions": {"parent": "d" * 40, "fix": FIX}}
        self.assertFalse({r["id"] for r in found.findings(rebased)} & {r["id"] for r in rows})
        blank = review(INTENT, questions=["  ", {"question": ""}, {"question": None}, "Asked  twice?", {"question": "Asked twice?"}])
        self.assertEqual([r["question"] for r in found.findings(blank)], ["Asked twice?"])

    # guards: esc-c312d03379804646bddfa577ac13abc8
    def test_a_fix_only_remaining_defect_has_the_same_finding_on_reassessment(self):
        def findings(fix, role="Remaining defect"):
            one = dict(id="q2", role=role, statement="The merge still rounds.", sides={"fix": fix})
            return found.findings(review(INTENT, LEFT, one, UNSEEN, REGRESSED, questions=["Where?"]))

        others = found.findings(review(INTENT, LEFT, UNSEEN, REGRESSED, questions=["Where?"]))
        observation = {"return": "rounded"}
        for word in ("matched", "matched on every replayed input", "observed only"):
            with self.subTest(word=word):
                original = findings(side("rounded", word))
                later = findings(dict(outcome=word, observed=observation, receipt=RECEIPT))
                self.assertEqual([r.get("claim") for r in later], ["q6", "q5", "q2", None, "q8"])
                self.assertEqual(later, original)
                self.assertEqual(later[:2] + later[3:], others)
                row = later[2]
                self.assertEqual((row["kind"], row["shape"]), ("remaining-defect", "one-side"))
                self.assertEqual(row["observed"], {"fix": observation})
                self.assertEqual(row["conclusions"], {"fix": word})
                self.assertEqual(row["evidence"], {"fix": RECEIPT})

        for fields in (dict(outcome="open"), dict(outcome="withheld at routing"), dict(outcome="withheld at admission"),
                       dict(outcome="unknown"), dict(outcome="established"), dict(status="matched"),
                       dict(conclusion=None, outcome="matched"), dict(conclusion="open", outcome="matched")):
            with self.subTest(fields=fields):
                self.assertEqual(findings(dict(fields, observed=observation)), others)
        matched = dict(outcome="matched", observed=observation, receipt=RECEIPT)
        self.assertEqual(findings(matched, role="Control"), others)
        self.assertEqual(findings(dict(matched, conclusion="matched", outcome="open")), findings(side("rounded")))
        self.assertEqual(findings(dict(outcome="matched")), findings(dict(conclusion="matched")))
        self.assertEqual(findings(dict(matched, outcome="refuted")), findings(side("rounded", "refuted")))

    def test_a_reassessments_claims_are_read_as_a_collected_reviews_are(self):
        earlier = {"id": "q5", "role": "Remaining defect", "statement": "Both throw.", "domain": "One call.", "verdict": "established",
                   "expected": {"parent": {"return": "ISE"}, "fix": {"return": "ISE"}}, "formal": {}, "pairedReceipt": None,
                   "population": "original", "evidenceClass": "finite original JVM",
                   "sides": {"parent": {"outcome": "matched", "observed": {"return": "ISE"}, "receipt": "../../runs/j/observations.json"},
                             "fix": {"outcome": "matched", "observed": {"return": "ISE"}, "receipt": "../../runs/j/observations.json"}}}
        intent = {**earlier, "id": "q1", "role": "Intent"}
        subject = review(intent, earlier, reuse={"commit": "c" * 40}, assessment="routing-1", primaryOutcome="established",
                         limitation="The finite histories do not exhaust the domain.", routing={"rows": []}, priorQuestions=[], priorAttempts=[],
                         previousReport="../../review.md")
        self.assertEqual([(r["claim"], r["shape"]) for r in found.findings(subject)], [("q5", "both")])
        page = project_assessment.render(subject)
        self.assertIn("**Left in place by the pull request — 1.**", page)
        self.assertIn("Both revisions returned `ISE`. [Evidence](../../runs/j/observations.json) · candidate [`RC-", page)
        self.assertNotIn("[Claim](", page)                                # its page has a table of claims, no section for each
        self.assertIn("../../../../../../../review-candidates.md#rc-", page)   # from an assessment's folder to verification/
        self.assertIn("**Primary outcome — the property holds on the parent and on the merge.** The finite histories", page)

    def test_a_value_is_one_line_cut_where_it_runs_long_and_safe_inside_a_code_span(self):
        self.assertEqual(found.value({"return": "a\nb"}), "returned `a b`")
        self.assertEqual(found.value({"return": "x`y"}), "returned `` x`y ``")
        self.assertEqual(found.value({"return": ""}), "returned an empty value")
        self.assertEqual(found.value({"throws": "java.lang.IllegalStateException", "causes": ["x"]}), "threw `java.lang.IllegalStateException`")
        self.assertEqual(found.value({"contains": ["a=1", "b=2"]}, predicted=True), "to return text containing `a=1`, `b=2`")
        self.assertEqual(found.value({"stdoutBytes": ""}), 'gave `{"stdoutBytes": ""}`')
        self.assertEqual(found.value({"violatedAt": [str(n) for n in range(9)]}),
                         "violated the property at `0`, `1`, `2`, `3`, `4`, `5` and 3 more")
        self.assertEqual(found.value({"violatedAt": [str(n) for n in range(6)]}), "violated the property at `0`, `1`, `2`, `3`, `4`, `5`")
        long = found.value({"return": "x" * 600})
        self.assertEqual(len(long), len("returned ``") + found.LONGEST + 1)
        self.assertTrue(long.endswith("…`"))


class ThePlansPriorWork(unittest.TestCase):
    def test_prior_work_is_printed_whether_the_plan_holds_a_sentence_or_a_record(self):
        said = project_review.render(review(INTENT, CONTROL, priorWork="Example 650's model."))
        self.assertIn("\nExample 650's model.\n", said)
        record = {"review": "reviews/first.md", "planSha256": "5e3162be", "finite": "Retain the thirteen caller questions."}
        page = project_review.render(review(INTENT, CONTROL, priorWork=record))       # a record ended the rendering with a TypeError
        self.assertIn("\nreview: reviews/first.md. planSha256: 5e3162be. finite: Retain the thirteen caller questions.\n", page)
        self.assertNotIn("priorWork", project_review.render(review(INTENT, CONTROL)))


class ThePullRequestsOwnQuestion(unittest.TestCase):
    def worded(self, parent, fix, expected=("same", "same"), **more):
        return found.own_question(review(claim("q1", "Intent", parent, fix, expected), CONTROL, **more))

    def test_it_is_worded_as_the_comparison_it_is_and_never_a_bare_refuted_where_the_fix_held(self):
        held, failed = lambda v="same": (v, "matched"), lambda v="other": (v, "unexpected difference")
        self.assertEqual(self.worded(failed(), held()), "the bug reproduced on the parent, and the fix holds on the merge")
        self.assertEqual(self.worded(held(), held()), "the property holds on the parent and on the merge")
        self.assertEqual(self.worded(held(), failed()), "the property held on the parent and fails on the merge")
        self.assertEqual(self.worded(failed(), failed()), "the property fails on the parent and on the merge")
        change = ("old", "new")
        self.assertEqual(self.worded(held("old"), held("new"), change), "the change was observed as predicted, on the parent and on the merge")
        self.assertEqual(self.worded(failed(), held("new"), change), "the merge behaves as predicted; the parent did not behave as predicted")
        self.assertEqual(self.worded(held("old"), failed(), change), "the parent behaves as predicted; the merge does not")
        self.assertEqual(self.worded(failed(), failed(), change), "neither the parent nor the merge behaved as predicted")
        self.assertEqual(self.worded(None, None), "open on both revisions")
        self.assertEqual(self.worded(failed(), None), "the bug reproduced on the parent; open on the merge")
        self.assertEqual(self.worded(None, held("new"), change), "open on the parent; the merge behaves as predicted")
        self.assertEqual(self.worded(held("old"), held("new"), change, kind="proposed"),
                         "the change was observed as predicted, on the parent and on the submitted revision")
        self.assertIsNone(found.own_question(review(CONTROL)))
        for parent in (held(), failed(), None):
            for expected in (("same", "same"), change):
                self.assertNotIn("refuted", self.worded(parent, held(expected[1]), expected))

    def test_a_strict_result_on_each_side_is_read_as_a_finite_one_is(self):
        strict = claim("q1", "Intent", None, None)
        strict["sides"] = {"parent": {"kind": "qualified counterexample", "conclusion": "refuted", "receipt": "r.json"},
                           "fix": {"kind": "formal proof", "conclusion": "established", "receipt": "r.json"}}
        self.assertEqual(found.own_question(review(strict)), "the bug reproduced on the parent, and the fix holds on the merge")

    def test_where_a_side_stands_is_read_from_its_own_verdict_then_its_conclusion_then_a_formal_result(self):
        self.assertEqual(found.standing({"finiteVerdict": "established", "conclusion": "open"}), "held")
        self.assertEqual(found.standing({"finiteVerdict": "refuted", "conclusion": "matched"}), "failed")
        self.assertEqual(found.standing({"conclusion": "matched on every replayed input"}), "held")
        self.assertEqual(found.standing({"conclusion": "observed only"}), "observed")
        self.assertEqual(found.standing({"conclusion": "withheld at admission"}), "open")
        seen = claim("q1", "Intent", ("x", "observed only"), ("x", "observed only"))
        self.assertEqual(found.own_question(review(seen)), "observed on both revisions, with no prediction registered")
        proved = claim("q1", "Intent", None, None, ("same", "same"))
        proved["formal"] = {"parent": {"status": "refuted"}, "fix": {"status": "established"}}
        self.assertEqual(found.own_question(review(proved)), "the bug reproduced on the parent, and the fix holds on the merge")
        # A routed review's question is its qualified one, whatever its collected claim of the same name says.
        routed = review(claim("q1", "Intent", ("same", "matched"), ("same", "matched"), ("same", "same")),
                        qualifiedQuestions=[{"id": "q1", "role": "Intent", "expected": {"parent": {"return": "same"}, "fix": {"return": "same"}},
                                             "sides": {"parent": {"outcome": "refuted by original JVM"}, "fix": {"outcome": "matched"}}}])
        self.assertEqual(found.own_question(routed), "the bug reproduced on the parent, and the fix holds on the merge")
        # A prediction registered for one revision alone is no prediction of a change.
        half = claim("q1", "Intent", ("other", "unexpected difference"), ("same", "matched"))
        half["expected"] = {"fix": {"return": "same"}}
        self.assertEqual(found.own_question(review(half)), "the bug reproduced on the parent, and the fix holds on the merge")

    def test_a_prediction_that_matched_while_its_paired_verdict_is_open_says_so(self):
        question = {"id": "q1", "role": "Intent", "verdict": "open", "expected": {"parent": {"return": "old"}, "fix": {"return": "new"}}, "formal": {},
                    "sides": {"parent": {"outcome": "matched", "observed": {"return": "old"}}, "fix": {"outcome": "matched", "observed": {"return": "new"}}}}
        self.assertEqual(found.own_question(review(), [question]),
                         "the change was observed as predicted, on the parent and on the merge (not yet established: its verdict is open)")
        failed = {**question, "sides": {"parent": {"outcome": "unexpected difference", "observed": {"return": "x"}}, "fix": question["sides"]["fix"]}}
        self.assertEqual(found.own_question(review(), [failed]), "the merge behaves as predicted; the parent did not behave as predicted")
        self.assertEqual(found.own_question(review(), [{**question, "verdict": "established"}]),
                         "the change was observed as predicted, on the parent and on the merge")

    def test_a_side_that_threw_where_a_value_was_predicted_is_not_read_as_the_bug_or_as_the_fix_failing(self):
        """A fixture that stops is no evidence about the change: the words say what was thrown, and conclude nothing."""
        def thrown(kind="java.lang.NoSuchMethodError"):
            return {"kind": "finite original JVM", "conclusion": "unexpected difference", "receipt": RECEIPT, "observation": {"throws": kind}}
        stopped = claim("q1", "Intent", None, ("same", "matched"), ("same", "same"))
        stopped["sides"]["parent"] = thrown()
        self.assertEqual(found.own_question(review(stopped)),
                         "the parent threw `java.lang.NoSuchMethodError`, which its prediction did not expect; the property holds on the merge")
        both = claim("q1", "Intent", None, None, ("same", "same"))
        both["sides"] = {"parent": thrown("java.lang.RuntimeException"), "fix": thrown("java.lang.RuntimeException")}
        self.assertEqual(found.own_question(review(both)),
                         "the parent and the merge both threw `java.lang.RuntimeException`, which neither prediction expected")
        self.assertNotIn("does not fix", found.own_question(review(both)))
        # Another exception than the one predicted is said as that, too: a fixture that stopped reads the same.
        predicted = claim("q1", "Intent", None, ("ok", "matched"))
        predicted["expected"] = {"parent": {"throws": "java.lang.IllegalStateException"}, "fix": {"return": "ok"}}
        predicted["sides"]["parent"] = {**thrown("java.lang.NullPointerException")}
        self.assertEqual(found.own_question(review(predicted)),
                         "the parent threw `java.lang.NullPointerException`, which its prediction did not expect; the merge behaves as predicted")
        # The exception the prediction named, in a record that says the side failed, is the prediction failing.
        predicted["expected"]["parent"] = {"throws": "IllegalStateException", "message": "closed"}
        predicted["sides"]["parent"] = {**thrown("java.lang.IllegalStateException")}
        self.assertEqual(found.own_question(review(predicted)), "the merge behaves as predicted; the parent did not behave as predicted")

    def test_several_questions_that_stand_differently_are_each_named(self):
        first = claim("metadata", "Intent", ("x", "unexpected difference"), ("new", "matched"), ("old", "new"))
        second = claim("schema", "Intent", ("old", "matched"), ("new", "matched"), ("old", "new"))
        self.assertEqual(found.own_question(review(first, second)),
                         "`metadata`: the merge behaves as predicted; the parent did not behave as predicted; "
                         "`schema`: the change was observed as predicted, on the parent and on the merge")
        self.assertEqual(found.own_question(review(second, {**second, "id": "other"})), "the change was observed as predicted, on the parent and on the merge")

    def routed(self, outcome, parent, fix):
        graded = {"parent": {"outcome": parent[1], "observed": {"return": parent[0]}, "receipt": RECEIPT, "finiteVerdict": "refuted" if parent[1] != "matched" else "established"},
                  "fix": {"outcome": fix[1], "observed": {"return": fix[0]}, "receipt": RECEIPT, "finiteVerdict": "refuted" if fix[1] != "matched" else "established"}}
        question = {"id": "uniform", "role": "Intent", "verdict": outcome if outcome != "covered" else "established", "formal": {}, "firstOperation": None,
                    "expected": {"parent": {"return": "same"}, "fix": {"return": "same"}}, "sides": graded}
        return review(claim("uniform", "Intent", parent, fix, ("same", "same")), primaryOutcome=outcome, qualifiedQuestions=[question],
                      limitation="The evidence covers the registered inputs.", routing={"rows": [{"subject": "shipped-runtime", "method": "finite original JVM"}]})

    def test_the_page_of_a_fix_that_held_no_longer_reads_as_the_pull_request_failing(self):
        page = project_review.render(self.routed("refuted", ("other", "unexpected difference"), ("same", "matched")))
        self.assertIn("**Primary intent — the bug reproduced on the parent, and the fix holds on the merge.** The evidence covers the registered inputs.", page)
        self.assertNotIn("Primary intent — refuted", page)
        covered = project_review.render(self.routed("covered", ("same", "matched"), ("same", "matched")))
        self.assertIn("**Primary intent — the property holds on the parent and on the merge.** The evidence covers", covered)


class APageThatIsAlreadyPublished(unittest.TestCase):
    def before(self, subject, outcome=None):
        """The page as it was rendered until 2026-12-04: today's, without what the review found and with the outcome
        as one word."""
        page = project_review.render(subject)
        block = "".join(line + "\n" for line in found.headline(subject))
        self.assertIn(block, page)
        page = page.replace(block, "", 1)
        own = found.own_question(subject)
        if outcome:
            return page.replace(f"**Primary intent — {own}.**", f"**Primary intent — {outcome}.**", 1)
        return page.replace(f"**Primary intent — {own}.**\n\n", "", 1)

    def test_it_takes_todays_first_lines_and_nothing_else_of_it_changes(self):
        subject = review(INTENT, CONTROL, LEFT, REGRESSED)
        old = self.before(subject)
        self.assertNotIn("What this review found", old)
        self.assertNotIn("Primary intent", old)
        new = found.with_first_lines(old, subject)
        self.assertEqual(new, project_review.render(subject))               # the same bytes as rendering it again
        self.assertEqual(found.with_first_lines(new, subject), new)          # and again changes nothing
        plain = review(INTENT, CONTROL)                                       # nothing found: its own question alone
        once = found.with_first_lines(self.before(plain), plain)
        self.assertEqual((once, found.with_first_lines(once, plain)), (project_review.render(plain), once))
        linked = review(INTENT, CONTROL, REGRESSED, previousAssessment="../a-0/review.md")   # the link stays before the question
        once = found.with_first_lines(self.before(linked), linked)
        self.assertEqual((once, found.with_first_lines(once, linked)), (project_review.render(linked), once))
        self.assertEqual(once.count("**Primary intent — "), 1)
        routed = ThePullRequestsOwnQuestion().routed("refuted", ("other", "unexpected difference"), ("same", "matched"))
        old = self.before(routed, "refuted")
        self.assertIn("**Primary intent — refuted.**", old)
        self.assertEqual(found.with_first_lines(old, routed), project_review.render(routed))
        # A page whose later lines were worded by an earlier renderer keeps them, byte for byte.
        earlier = self.before(subject).replace("## Preservation and coverage", "## Preservation, as an earlier renderer said it")
        taken = found.with_first_lines(earlier, subject)
        self.assertIn("## Preservation, as an earlier renderer said it", taken)
        block = "".join(line + "\n" for line in found.headline(subject)) + "**Primary intent — the change was observed as predicted, on the parent and on the merge.**\n\n"
        self.assertEqual(taken.replace(block, "", 1), earlier)

    def test_a_page_that_does_not_begin_as_its_record_says_is_left_alone(self):
        subject = review(INTENT, CONTROL, REGRESSED)
        self.assertIsNone(found.with_first_lines("# Proof Workflow review\n\nAnother summary.\n\nBody.\n", subject))
        routed = ThePullRequestsOwnQuestion().routed("refuted", ("other", "unexpected difference"), ("same", "matched"))
        self.assertIsNone(found.with_first_lines(self.before(routed, "covered"), routed))    # the page words another outcome than the record
        other = self.before(review(INTENT, CONTROL)).replace("A made-up change to widget counting.\n\n",
                                                             "A made-up change to widget counting.\n\n**Primary intent — worded another way.**\n\n", 1)
        self.assertIsNone(found.with_first_lines(other, review(INTENT, CONTROL)))             # never a second line beside another wording
        foreign = self.before(subject).replace("A made-up change to widget counting.\n\n",
                                               "A made-up change to widget counting.\n\n## What this review found\n\nSomething else.\n\n", 1)
        self.assertIsNone(found.with_first_lines(foreign, subject))                           # first lines its record does not give
        quiet = review(CONTROL)                                                               # nothing found, no question of its own
        self.assertEqual(found.with_first_lines("anything at all\n", quiet), "anything at all\n")
        self.assertEqual(found.with_first_lines("a source review\n", {**subject, "sourceEvidence": {"schema": "made-up"}}), "a source review\n")


if __name__ == "__main__":
    unittest.main()
