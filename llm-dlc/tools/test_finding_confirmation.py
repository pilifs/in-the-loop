"""Run the decision boundary against independent proof, caller and publication controls."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import finding_confirmation as fc
import finding_decisions as decisions
import finding_disclosure as disclosure
import finding_reports as reports
import finding_workflow as workflow
import review_candidates as rc
import review_findings as rf
import test_review_candidates as sample


HERE = Path(__file__).resolve().parents[2] / "verification/experiments/finding-confirmation"
RECEIPT = sample.CASE + "/" + sample.RECEIPT


def proposal(ident, **fields):
    base = dict(id=ident, title="Zero passes the power of two check", date="2026-12-14", assessor="observer",
                review="reviewed", interpretation="breach", surface="internal", impact="excluded-in-scope",
                origin="pre-existing", upstream="unchecked", action="hold", issues=[], fixes=[], public=True,
                lastTested="2026-12-13", obligation="Only positive powers of two pass",
                summary="The helper accepts zero. The public method excludes this input.",
                subject="An internal size helper", prediction="Both return true", scope="Helper and one caller",
                control="One and four pass, three fails", reach="Package callers only", limits="Private note",
                basis="The helper accepts every nonnegative integer. The wrapper requires a positive value.",
                exclusion="Short circuit evaluation requires n > 0 before calling the helper.",
                rationale="A legal helper call fails", search="No upstream for a synthetic example",
                revisit="Another entry point bypasses the guard", attack="no: the public method excludes this input",
                checks=[dict(target="Merge", result="reproduced", detail="Zero accepted", evidence=RECEIPT)])
    return {**base, **fields}


class RecordedAnswers(unittest.TestCase):
    def test_confirmation_and_change_reader_use_the_same_fix_answer(self):
        from viewer_export import readers

        # The recorded word and the need for confirmation are separate facts.
        answers = {
            "matched": "matched-defect",
            "matched on every replayed input": "matched-defect",
            "observed only": "matched-defect",
            "established": "other",
            "unexpected difference": "contradicted",
            "refuted by original JVM": "contradicted",
            "refuted": "contradicted",
            "open": "other",
        }
        self.assertEqual(set(answers), rf.REASSESSMENT_ANSWERS)
        cases = [(dict(outcome=word), word, reason) for word, reason in answers.items()]
        cases += [
            ({}, None, "other"),
            (dict(conclusion=None, outcome="refuted"), None, "other"),
            (dict(conclusion="open", outcome="matched"), "open", "other"),
            (dict(conclusion="matched", outcome="open"), "matched", "matched-defect"),
            (dict(conclusion="refuted", outcome="open"), "refuted", "contradicted"),
            (dict(conclusion="violation"), "violation", "contradicted"),
            (dict(kind="qualified counterexample", outcome="open"), "open", "contradicted"),
            (dict(status="refuted"), None, "other"),
        ]
        cases += [(dict(outcome=value), None, "other") for value in
                  ("withheld at routing", "withheld at admission", "unknown", "violation", " matched ", None, {"status": "refuted"})]
        path = sample.CASE + "/review.json"
        pin = Mock()
        pin.list_paths.side_effect = lambda prefix: [path] if prefix == "verification/projects" else []
        pin.first_added.return_value = {}
        for role in ("Remaining defect", "Intent"):
            claims = [dict(id=str(i), role=role, sides=dict(parent=dict(outcome="refuted"), fix=fix))
                      for i, (fix, _, _) in enumerate(cases)]
            pin.read_many.return_value = {path: json.dumps(sample.review(*claims)).encode()}
            rows, _, _ = readers.read_changes(pin)
            (_, change), = rows
            for claim, projected, (_, word, reason) in zip(claims, change["reviews"][0]["claims"], cases, strict=True):
                with self.subTest(role=role, fix=claim["sides"]["fix"]):
                    recorded = projected["sides"]["fix"]["conclusion"]
                    self.assertEqual(recorded, word)
                    self.assertEqual(rf.recorded_conclusion(claim["sides"]["fix"]), recorded)
                    expected = "other" if role == "Intent" and reason == "matched-defect" else reason
                    self.assertEqual(fc.polarity(projected), expected)
                    self.assertEqual(fc.polarity(claim), expected)


class Investigation(sample.Checkout):
    def setUp(self):
        super().setUp()
        self.subject = self.publish(sample.review(sample.REGRESSED, sample.LEFT, sample.CONTROL))
        self.receipt = self.root / RECEIPT
        self.receipt.parent.mkdir(parents=True)
        self.receipt.write_text('{"result":"fixture"}')
        self.a, self.b = self.ids()

    def save(self, *proposals):
        _, data = decisions.prepare(self.root, proposals)
        (self.root / rc.DECISIONS).write_text(rc.encoded(self.root, data))
        return data

    def prior_confirmation(self, *, earlier=False, reading="other", word="matched", **fields):
        case = Path(sample.CASE)
        if earlier:
            case /= "assessments/again"
            (self.root / case).mkdir(parents=True)
            (self.root / case / "comparison.json").write_text(json.dumps(dict(submittedAt="2026-12-06")))
        claim = dict(sample.REGRESSED, sides={
            side: dict(outcome=word, observed=row["observation"], receipt=("../../" if earlier else "") + sample.RECEIPT)
            for side, row in sample.REGRESSED["sides"].items()})
        (self.root / case / "review.json").write_text(json.dumps(sample.review(claim)))
        current = fc.polarity
        with patch.object(fc, "polarity", lambda c: reading if "outcome" in c["sides"]["fix"] else current(c)):
            request, data = decisions.prepare(self.root, [proposal(self.a, **fields)])
            (self.root / rc.DECISIONS).write_text(rc.encoded(self.root, data))
            self.assertFalse(self.one("q6")["needsReview"])
        return case, request

    def check_confirmation(self, case, valid):
        review = json.loads((self.root / case / "review.json").read_bytes())
        claims = {c["id"]: c for c in review["claims"]}
        self.assertEqual(self.one("q6")["needsReview"], not valid)
        self.assertEqual(set(disclosure._confirmation(self.root, case, claims, None, None)), {"q6"} if valid else set())

    def test_only_the_reader_changed_for_a_recorded_confirmation(self):
        case, request = self.prior_confirmation(earlier=True)
        prior = request["edits"][0]["binding"]
        self.assertEqual((prior["polarity"], prior["triggerReview"]), ("other", sample.CASE + "/review.json"))
        self.check_confirmation(case, True)
        row = self.one("q6")
        self.assertEqual((row["polarity"], row["triggerReview"]), ("matched-defect", str(case / "review.json")))
        self.assertEqual(fc.assessment(row)["status"], "internal")
        self.assertEqual(rc.decisions(self.root)[self.a]["assessments"][-1]["binding"], prior)
        # New submissions must still use the current reading.
        with self.assertRaisesRegex(ValueError, "evidence changed"):
            decisions.apply(self.root, request, {})
        fresh, _ = decisions.prepare(self.root, [proposal(self.a)])
        self.assertEqual(fresh["edits"][0]["binding"]["polarity"], "matched-defect")

    def test_a_prior_confirmation_still_checks_every_input(self):
        case, _ = self.prior_confirmation(word="unexpected difference")
        self.check_confirmation(case, True)
        path = self.root / case / "review.json"
        original = path.read_bytes()
        for field in ("statement", "answer", "observation"):
            review = json.loads(original)
            claim = review["claims"][0]
            if field == "statement":
                claim["statement"] = "A different claim."
            elif field == "answer":
                claim["sides"]["fix"]["outcome"] = "refuted"
            else:
                claim["sides"]["fix"]["observed"] = {"return": "another value"}
            path.write_text(json.dumps(review))
            with self.subTest(field=field):
                self.check_confirmation(case, False)
        path.write_bytes(original)
        self.receipt.write_text("changed evidence")
        self.check_confirmation(case, False)

    def test_other_changes_of_reading_still_need_confirmation(self):
        case, _ = self.prior_confirmation(reading="contradicted")
        self.check_confirmation(case, False)
        # The recorded reading decides on its own, even if every other field would fit.
        self.prior_confirmation()
        self.check_confirmation(case, True)
        data = rc.decisions(self.root)
        last = data[self.a]["assessments"][-1]
        last["binding"]["polarity"] = "contradicted"
        last["evidenceSha256"] = fc.digest(last["binding"])
        last["revision"] = fc.digest({k: v for k, v in last.items() if k != "revision"})
        (self.root / rc.DECISIONS).write_text(rc.encoded(self.root, data))
        self.check_confirmation(case, False)

    def test_an_unfinished_assessment_is_not_kept_when_the_reader_changed(self):
        case, _ = self.prior_confirmation(review="blocked")
        self.check_confirmation(case, False)

    def test_a_recorded_other_must_be_explained_by_an_absent_conclusion(self):
        # Both readers would have seen this explicit conclusion.
        with patch.object(fc, "polarity", return_value="other"):
            self.save(proposal(self.a))
        self.check_confirmation(Path(sample.CASE), False)

    def test_a_changed_inherited_reason_cannot_be_ignored(self):
        case, _ = self.prior_confirmation(earlier=True)
        path = self.root / sample.CASE / "review.json"
        prior = json.loads(path.read_bytes())
        prior["claims"][0]["sides"]["fix"]["conclusion"] = "unexpected difference"
        path.write_text(json.dumps(prior))
        self.check_confirmation(case, False)

    def test_viewer_vectors_identify_the_trigger_not_the_defect(self):
        for example in json.loads((HERE / "triggers.json").read_text()):
            claim = example["claim"]
            self.assertEqual(fc.polarity(claim), example["polarity"])
            if example["polarity"] != "other":
                trigger, = rf.findings(sample.review(claim))
                self.assertEqual(trigger["claim"], "c")
                self.assertEqual(fc.handoff(sample.review(claim))["investigations"],
                                 [{"id": trigger["id"], "trigger": example["polarity"]}])
            else:
                self.assertEqual(fc.handoff(sample.review(claim)), {})
        self.assertEqual(fc.handoff(dict(self.subject, state="waiting for jobs")), {})
        self.assertFalse(rf.findings(sample.review(sample.INTENT, sample.CONTROL)))
        self.assertEqual(len(workflow.worklist(self.root)["entries"]), 2)
        one_side = {"id": "one", "role": "Intent", "sides": {"fix": {"conclusion": "violation"}}}
        self.assertEqual(len(rf.findings(sample.review(one_side))), 1)

    def test_reviewed_helper_remains_internal_until_the_new_caller_is_supported(self):
        d = proposal(self.a)
        saved = self.save(d)
        self.assertEqual(fc.assessment(self.one("q6"))["status"], "internal")
        archived = dict(d, action="archive")
        self.assertEqual(fc.status(archived), "internal")
        with self.assertRaisesRegex(ValueError, "positive assessment"):
            fc.inputs_for(self.root, dict(self.one("q6"), observed={}), archived)
        self.assertEqual(fc.status(dict(archived, interpretation="ambiguous", impact="demonstrated")), "question")
        self.assertNotIn("Private note", json.dumps(fc.assessment(self.one("q6"))))
        self.assertIn("Private note", reports.assessment(d))
        with self.assertRaisesRegex(ValueError, "exclusion"):
            reports.validate(dict(d, exclusion=""))
        self.save(dict(d, surface="extension", impact="demonstrated", exclusion=None,
                       reach="The extension passes zero", summary="A supported caller can pass zero"))
        row = self.one("q6")
        self.assertEqual(fc.assessment(row)["status"], "external")
        self.assertEqual(row["decision"]["assessments"][1]["previous"], saved[self.a]["assessments"][0]["revision"])
        self.assertEqual(len(fc.assessment(row)["history"]), 2)
        self.assertEqual(len(workflow.worklist(self.root)["entries"]), 1)
        self.save(dict(d, interpretation="intended", action="archive"))
        self.earlier(self.a, classification="regression", register={"finding": rc.REGISTER, "entry": 1})
        self.assertEqual(fc.assessment(self.one("q6"))["status"], "explained")
        self.assertFalse(fc.legacy_positive(self.one("q6")))
        # Withdrawal clears earlier public summaries if a candidate is later republished.
        self.save(dict(d, date="2026-12-15", public=False, withdrawn=True, summary="Withdrawn summary"))
        self.assertIsNone(fc.assessment(self.one("q6")))
        self.save(dict(d, date="2026-12-15", public=True, withdrawn=False, summary="Clean restatement"))
        self.assertEqual(fc.assessment(self.one("q6"))["history"], [{"at": "2026-12-15", "summary": "Clean restatement"}])
        # Non-HTTPS check evidence and malformed session/member types fail validation cleanly with ValueError.
        for bad in (dict(discoverySession=123), dict(members=[None]),
                    dict(checks=[dict(target="Merge", result="reproduced", detail="x", evidence="file:///etc/passwd")]),
                    dict(checks=[dict(target="Merge", result="reproduced", detail="x", evidence="http://example.org/x")])):
            with self.assertRaises(ValueError):
                reports.validate(proposal(self.a, **bad))

    def test_receipt_or_domain_changes_reopen_but_an_omission_and_collector_timing_do_not(self):
        self.save(proposal(self.a))
        self.publish(sample.review(sample.INTENT), sample.CASE + "/assessments/narrow", "2026-12-06")
        self.assertFalse(self.one("q6")["current"])
        self.assertFalse(self.one("q6")["needsReview"])
        self.assertIn("not revisited", rc.render(self.root))
        self.publish({**self.subject, "attempts": [{"wallSeconds": 5}]})
        self.assertFalse(self.one("q6")["needsReview"])
        self.receipt.write_text("changed")
        self.assertEqual(fc.assessment(self.one("q6"))["review"], "needs-review")
        self.receipt.write_text('{"result":"fixture"}')
        before = self.one("q6")["observedSha256"]
        self.subject["claims"][0]["domain"] = "All values instead of just one"
        self.publish(self.subject)
        row = self.one("q6")
        self.assertEqual(row["observedSha256"], before)
        self.assertEqual(fc.assessment(row)["status"], "unresolved")
        self.assertTrue(row["stale"])
        self.receipt.unlink()
        with self.assertRaisesRegex(ValueError, "missing evidence"):
            self.save(proposal(self.a))
        self.save(proposal(self.a, public=False, withdrawn=True))
        self.assertIsNone(fc.assessment(self.one("q6")))

    def test_scoped_selection_sees_earlier_and_contrary_claims_and_never_reads_a_sibling_project(self):
        self.save(proposal(self.a))
        new = sample.CASE + "/assessments/again"
        self.publish(sample.review(dict(sample.INTENT, id="q6")), new, "2026-12-06")
        row = self.one("q6")
        self.assertIn("supersededBy", row)
        self.assertTrue(row["needsReview"])
        folders = workflow.worklist(self.root, sample.CASE)
        self.assertEqual(folders["entries"], workflow.worklist(self.root)["entries"])
        self.assertEqual(workflow.worklist(self.root, new)["entries"], [])
        self.publish(sample.review(sample.REGRESSED), new, "2026-12-06")
        (self.root / new / sample.RECEIPT).parent.mkdir(parents=True)
        (self.root / new / sample.RECEIPT).write_bytes(self.receipt.read_bytes())
        again = proposal(self.a)
        again["checks"][0]["evidence"] = new + "/" + sample.RECEIPT
        self.save(again)
        with workflow.visible_case(self.root, Path(new), self.root) as scratch:
            self.assertEqual(workflow.worklist(scratch, new)["entries"], [])
            self.assertEqual(workflow.worklist(scratch, new, True)["entries"][0]["reason"], "reuse")
        # A reassessment using outcome-only sides keeps its earlier trigger polarity in public assessments.
        routing = sample.CASE + "/assessments/routing-1"
        outcome_only = dict(sample.REGRESSED, sides={
            s: {"outcome": "matched", "observed": sample.REGRESSED["sides"][s]["observation"], "receipt": "../../" + sample.RECEIPT}
            for s in ("parent", "fix")
        })
        routing_dir = self.root / routing
        routing_dir.mkdir(parents=True, exist_ok=True)
        (routing_dir / "review.json").write_text(json.dumps({**sample.review(outcome_only), "reuse": {"case": sample.CASE}}))
        (routing_dir / "comparison.json").write_text(json.dumps({"submittedAt": "2026-12-07"}))
        extra_note = sample.CASE + "/evidence-notes.md"
        (self.root / extra_note).write_text("notes\n")
        re_assessed = proposal(self.a, inputs=[extra_note])
        with workflow.visible_case(self.root, Path(routing), self.root, extra=[extra_note]) as scratch:
            previewed = workflow.preview(scratch, [re_assessed])
            self.assertEqual(previewed["viewer"][self.a]["polarity"], "matched-defect")

    def test_current_registration_does_not_imply_public_eligibility(self):
        self.page(cited=self.a)
        self.assertFalse(fc.legacy_positive(self.one("q6")))
        self.earlier(self.a, classification="regression")
        self.assertTrue(fc.legacy_positive(self.one("q6")))
        self.save(proposal(self.a, public=False))
        self.assertIsNone(fc.assessment(self.one("q6")))
        self.assertFalse(fc.legacy_positive(self.one("q6")))
        self.assertNotIn("Private note", rc.render(self.root))

    def test_a_failed_control_a_question_and_missing_or_other_evidence_cannot_confirm(self):
        self.publish(sample.review(sample.UNSEEN, questions=["A question?"]))
        for ident in self.ids():
            with self.assertRaisesRegex(ValueError, "fix-side"):
                self.save(proposal(ident, inputs=[RECEIPT]))
        self.publish(sample.review(sample.claim("c", "Control", ("ok", "matched"), ("bad", "unexpected difference"))))
        with self.assertRaisesRegex(ValueError, "control"):
            self.save(proposal(self.ids()[0]))
        self.publish(self.subject)
        with self.assertRaisesRegex(ValueError, "missing evidence"):
            self.save(proposal(self.a, inputs=["verification/no-such-file.json"]))
        self.publish(sample.review(dict(sample.REGRESSED, control="c"),
                                   sample.claim("c", "Control", ("ok", "matched"), ("bad", "unexpected difference"))))
        with self.assertRaisesRegex(ValueError, "control"):
            self.save(proposal(self.a))
        self.publish(self.subject)
        self.receipt.unlink()
        with self.assertRaisesRegex(ValueError, "missing evidence"):
            self.save(proposal(self.a))

    def test_mutable_inputs_and_split_group_changes_are_checked_at_admission(self):
        group = dict(primary=self.a, members=[self.a, self.b], groupReason="Same input law and one repair")
        docs = [proposal(k, **group) for k in group["members"]]
        request, _ = decisions.prepare(self.root, docs)
        with self.assertRaisesRegex(ValueError, "private"):
            self.save(docs[0], dict(docs[1], public=False))
        with self.assertRaisesRegex(ValueError, "every affected"):
            self.save(docs[0])
        self.receipt.write_text("late correction")
        with self.assertRaisesRegex(ValueError, "evidence changed"):
            decisions.apply(self.root, request, {})
        self.save(*docs)
        with self.assertRaisesRegex(ValueError, "every affected"):
            self.save(proposal(self.b))
        self.save(proposal(self.a), proposal(self.b))
        self.assertEqual(fc.assessment(self.one("q5"))["primary"], self.b)
        # The second member's match still prevents a fresh draft for the primary.
        tracked = dict(docs[1], upstream="tracked", issues=["https://example.org/issues/14"])
        with self.assertRaisesRegex(ValueError, "upstream match"):
            self.save(dict(docs[0], action="draft-issue", upstream="no-match"), tracked)
        self.save(docs[0], tracked)
        self.assertEqual(fc.assessment(self.one("q6"))["issues"], tracked["issues"])

    def test_a_human_report_preserves_its_link_and_an_agent_cannot_reset_it(self):
        saved = self.save(proposal(self.a))
        link = "https://example.org/issues/1"
        with patch("decisions_store.person_at_terminal", return_value=False), self.assertRaises(ValueError):
            decisions.choose(self.root, self.a, "reported", "Reported", link)
        with patch("decisions_store.person_at_terminal", return_value=True):
            request = decisions.choose(self.root, self.a, "reported", "Reported", link)
        with self.assertRaisesRegex(ValueError, "person"):
            decisions.apply(self.root, request, saved)
        updated = decisions.apply(self.root, request, saved, human=True)
        (self.root / rc.DECISIONS).write_text(rc.encoded(self.root, updated))
        public = fc.assessment(self.one("q6"))
        self.assertEqual((public["choice"], public["issues"], public["action"]), ("reported", [link], "link-only"))
        with self.assertRaisesRegex(ValueError, "choice"):
            self.save(proposal(self.a, action="draft-issue", upstream="no-match"))
        # Choice validation applies on admission too, including required links and full group membership.
        for bad_choice in ({"choice": "bogus", "why": "x", "issue": None},
                           {"choice": "reported", "why": "x", "issue": None},
                           {"choice": "declined", "why": "  ", "issue": None},
                           {"choice": "handled", "why": "x", "issue": "http://example.org/1"}):
            bad_req = {**request, "edits": [{**request["edits"][0], "choice": bad_choice}]}
            with self.assertRaises(ValueError):
                decisions.apply(self.root, bad_req, saved, human=True)
        group = dict(primary=self.a, members=[self.a, self.b], groupReason="Same obligation and repair")
        regrouped = {**group, "primary": self.b}
        with self.assertRaisesRegex(ValueError, "filing choice"):
            self.save(proposal(self.a, **regrouped), proposal(self.b, **regrouped, action="draft-issue", upstream="no-match"))
        self.save(proposal(self.a, **regrouped), proposal(self.b, **regrouped))
        self.assertEqual(fc.assessment(self.one("q5"))["issues"], [link])
        grouped = self.save(proposal(self.a, **group), proposal(self.b, **group))
        partial = {**request, "edits": [{"subject": self.a, "previous": fc.digest(grouped[self.a]),
                                         "choice": {"choice": "declined", "why": "Not filing", "issue": None}}]}
        with self.assertRaisesRegex(ValueError, "every member"):
            decisions.apply(self.root, partial, grouped, human=True)

    def test_render_local_draft_never_serializes_private_copy_in_the_writer_request(self):
        d = proposal(self.a, action="draft-issue", upstream="no-match")
        draft = {k:"Complete draft copy" for k in reports.PUBLIC}
        draft["links"] = {k:"https://example.org/" + k for k in ("Contract", "Implementation", "Results")}
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "local"
            result = workflow.preview(self.root, [d], {self.a: draft}, out)
            self.assertEqual(result["drafts"], [self.a])
            self.assertNotIn("Complete draft copy", (out / "request.json").read_text())
            self.assertIn("Complete draft copy", (out / (self.a + ".body.md")).read_text())
            self.assertIn("Copy Markdown", (out / "drafts.html").read_text())
            self.assertFalse((self.root / rc.DECISIONS).exists())
        for updates in (dict(origin="proposal-only"), dict(upstream="tracked", issues=["https://example.org/1"]),
                        dict(interpretation="intended"), dict(surface="model-only"), dict(review="needs-review")):
            with self.assertRaises(ValueError):
                reports.body({**d, "report": draft, **updates})

    def test_a_passing_predecessor_does_not_verify_a_fix_or_clear_other_branches(self):
        d = proposal(self.a, upstream="verified-fixed", fixes=["https://example.org/2"], action="link-only")
        d["checks"][0]["target"] = "2.23.1"
        for target in ("2.22.4", "2.24.0"):
            repair = dict(url=d["fixes"][0], failing="2.23.1", passing=target, witness="Same input", control="Same control",
                          contains=target + " contains the change per https://example.org/compare")
            extra = [dict(target=target, result="absent", detail="zero rejected", evidence=RECEIPT),
                     dict(target="Lineage", result="source-only", detail="includes repair", evidence="https://example.org/compare")]
            trial = dict(d, fixed_target=target, repair=repair, checks=d["checks"] + extra)
            if target == "2.22.4":
                with self.assertRaisesRegex(ValueError, "predecessor"):
                    reports.validate(trial)
            else:
                reports.validate(trial)
                self.assertEqual(fc.status(trial), "fixed")
                trial["affectedTargets"] = ["2.23.1"]
                reports.validate(trial)
                self.assertEqual(fc.status(trial), "internal")
                with self.assertRaisesRegex(ValueError, "source check"):
                    reports.validate(dict(trial, repair=dict(repair, contains="someone says so")))
