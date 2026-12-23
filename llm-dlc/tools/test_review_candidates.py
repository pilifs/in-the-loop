#!/usr/bin/env python3
"""What the reviews found reaches one list, once, and what somebody decided about a candidate stays decided.

    python3 llm-dlc/tools/test_review_candidates.py

Between 2026-11-26 and 2026-12-04 the register of upstream defects (VF-065) gained no entry while 49 published
reviews held 71 claims registered as remaining defects (VF-113): nothing carried a review's finding anywhere.
Publication now writes each finding into the review's record with an id, and review_candidates.py makes one page
of every published review's findings, which a landing renders again. In process, on made-up reviews in a made-up
checkout; nothing is committed and no real review is read.
"""
import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "jobs"))
import project_review  # noqa: E402
import review_candidates as register  # noqa: E402
import review_findings as found  # noqa: E402
from test_review_findings import CONTROL, FIX, INTENT, LEFT, PARENT, RECEIPT, REGRESSED, UNSEEN, claim, review  # noqa: E402

PAIR = f"{PARENT}-{FIX}"
CASE = f"verification/projects/acme/widgets/7/{PAIR}"
FINDINGS = """# Findings

### VF-900: something later

- **Status**: open.

### VF-065: real-world bugs the runs found in other projects, to confirm and report

- **Status**: open: a register.

#### Entries

**1. Acme Widgets, PR #3. A first entry.** Text of the first entry.

**2. Acme Widgets, PR #7. The count rounds through a double.** Text of the second entry.{cited}

#### Candidates to sort

- A list kept by hand, which cites `RC-0000000000` and is no entry.

**3. A numbered note among the candidates to sort, which is no entry either.**

### VF-064: something earlier

**9. Not an entry of the register.** `RC-1111111111`
"""


class Checkout(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.page(cited="")

    def page(self, cited):
        path = self.root / register.REGISTER_PAGE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(FINDINGS.format(cited=cited))

    def publish(self, subject, folder=CASE, at="2026-12-05T10:00:00+00:00", title="Count widgets exactly"):
        """A review as its publication leaves it: the record, with its findings, and the page beside it."""
        directory = self.root / folder
        directory.mkdir(parents=True, exist_ok=True)
        subject = {**copy.deepcopy(subject), "findings": found.findings(subject)}
        (directory / "review.json").write_text(json.dumps(subject, indent=2))
        (directory / "review.md").write_text(project_review.render(subject))
        (directory / "comparison.json").write_text(json.dumps({"url": subject["url"], "submittedAt": at, "title": title, "kind": subject["kind"]}))
        return subject

    def ids(self, **where):
        return [r["id"] for r in register.joined(self.root)["candidates"] if all(r[k] == v for k, v in where.items())]

    def one(self, claim_id):
        return next(r for r in register.joined(self.root)["candidates"] if r.get("claim") == claim_id)


class OneListOfWhatTheReviewsFound(Checkout):
    def test_every_finding_of_every_published_review_is_a_candidate_once_however_often_it_is_published(self):
        subject = self.publish(review(INTENT, CONTROL, LEFT, REGRESSED, UNSEEN, questions=["Is reuse of the builder supported?"]))
        first = register.joined(self.root)
        self.assertEqual([(r.get("claim"), r["kind"], r["shape"], r["state"]) for r in first["candidates"]],
                         [("q6", "remaining-defect", "changed", "to-classify"), ("q5", "remaining-defect", "both", "to-classify"),
                          (None, "question", "question", "to-classify"), ("q8", "remaining-defect", "not-observed", "not-observed")])
        row = first["candidates"][0]
        self.assertEqual((row["url"], row["revisions"], row["review"], row["title"], row["observed"], row["evidence"]),
                         ("https://github.com/acme/widgets/pull/7", {"parent": PARENT, "fix": FIX}, CASE + "/review.json", "Count widgets exactly",
                          {"parent": {"return": "9007199254740993"}, "fix": {"return": "9007199254740992"}},
                          {"parent": "runs/20261205-made-up/observations.json", "fix": "runs/20261205-made-up/observations.json"}))
        self.assertEqual([r["id"] for r in first["candidates"]], [f["id"] for f in subject["findings"]])   # what the record holds
        self.publish(subject)                                                                                # published again
        self.publish({**subject, "assessment": "routing-1"}, CASE + "/assessments/routing-1", at="2026-12-06T10:00:00+00:00")
        again = register.joined(self.root)
        self.assertEqual([r["id"] for r in again["candidates"]], [r["id"] for r in first["candidates"]])
        self.assertEqual(again["candidates"][0]["review"], CASE + "/assessments/routing-1/review.json")     # taken from the newest
        self.assertEqual(again["candidates"][0]["earlierReviews"], [CASE + "/review.json"])
        self.assertTrue(all(r["current"] for r in again["candidates"]))
        self.assertEqual(register.counts(again)["remainingDefect"],
                         {"claims": 3, "pullRequests": 1, "changed": 1, "both": 1, "one-side": 0, "not-as-predicted": 0, "not-observed": 1})

    def test_a_finding_of_an_earlier_assessment_that_the_newest_no_longer_shows_is_kept_and_says_so(self):
        failed = claim("metadata", "Intent", ("x", "matched"), ("boom", "unexpected difference"), ("x", "y"))
        self.publish(review(failed, CONTROL, assessment="first"), CASE + "/assessments/first", at="2026-12-03T11:00:00+00:00")
        mended = claim("metadata", "Intent", ("x", "matched"), ("y", "matched"), ("x", "y"))
        self.publish(review(mended, CONTROL, assessment="second"), CASE + "/assessments/second", at="2026-12-03T12:00:00+00:00")
        row, = register.joined(self.root)["candidates"]
        self.assertEqual((row["claim"], row["kind"], row["current"], row["newestReview"]),
                         ("metadata", "unpredicted", False, CASE + "/assessments/second/review.json"))
        self.assertIn("not in the [newest review](projects/acme/widgets/7/" + PAIR + "/assessments/second/review.md) of this pair of revisions",
                      register.render(self.root))

    def test_a_review_that_is_not_reported_or_cannot_be_read_gives_no_candidate_and_stops_nothing(self):
        self.publish(review(INTENT, REGRESSED))
        blocked = self.root / "verification/projects/acme/widgets/8/unresolved"
        blocked.mkdir(parents=True)
        (blocked / "review.json").write_text(json.dumps({"state": "blocked", "url": "https://github.com/acme/widgets/pull/8"}))
        broken = self.root / "verification/projects/acme/widgets/9" / PAIR
        broken.mkdir(parents=True)
        (broken / "review.json").write_text("{ not json")
        retained = self.root / CASE / "runs/job-1"
        retained.mkdir(parents=True)
        (retained / "review.json").write_text(json.dumps(review(INTENT, LEFT)))   # a job's own output is no published review
        self.assertEqual([r["claim"] for r in register.joined(self.root)["candidates"]], ["q6"])

    def test_the_list_since_a_date_leaves_out_earlier_submissions(self):
        self.publish(review(INTENT, REGRESSED), at="2026-11-20T10:00:00+00:00")
        other = {**review(INTENT, LEFT), "url": "https://github.com/acme/widgets/pull/11"}
        self.publish(other, "verification/projects/acme/widgets/11/" + PAIR, at="2026-11-27T10:00:00+00:00")
        self.assertEqual([r["claim"] for r in register.joined(self.root, "2026-11-26")["candidates"]], ["q5"])
        self.assertEqual([r["claim"] for r in register.joined(self.root, "2026-11-27")["candidates"]], ["q5"])   # the day itself is since it
        self.assertEqual(register.joined(self.root, "2026-11-28")["candidates"], [])
        self.assertEqual(len(register.joined(self.root)["candidates"]), 2)

    def test_a_record_of_a_shape_nobody_expects_is_named_and_the_rest_is_listed(self):
        self.publish(review(INTENT, REGRESSED))
        for number, odd in (("31", {"state": "reported", "revisions": {"fix": FIX}}),                         # no pull request, no parent
                            ("32", {**review(INTENT), "claims": ["not a claim"]}),
                            ("33", {**review(INTENT), "claims": [{"id": "q9", "role": "Remaining defect", "sides": "not sides"}]}),
                            ("34", {**review(INTENT, REGRESSED), "revisions": "a string"}),
                            ("35", {**review(INTENT, REGRESSED), "revisions": [PARENT, FIX]})):
            folder = self.root / f"verification/projects/acme/widgets/{number}" / PAIR
            folder.mkdir(parents=True)
            (folder / "review.json").write_text(json.dumps(odd))
        (self.root / CASE / "comparison.json").write_text("[]")                    # a comparison that is no table counts as none
        view = register.joined(self.root)
        self.assertEqual([r["claim"] for r in view["candidates"]], ["q6"])
        self.assertEqual(len(view["problems"]), 4)                                 # 33's claim has no sides to read: no finding, no harm
        self.assertRegex(view["problems"][0], r"widgets/34/.*review.json cannot be read as a review \(its revisions are no table\)")
        self.assertRegex(view["problems"][2], r"widgets/31/.*review.json cannot be read as a review \(KeyError")
        self.assertEqual(register.render(self.root).count("**Needs attention:**"), 4)
        states = [r["state"] for r in register.rerender(self.root, write=True)]       # and the pages are gone through all the same
        self.assertEqual(sorted(states), ["left", "left", "left", "unchanged"])
        out = register.at_landing(self.root, lambda *a: None, lambda *a: [])      # and a landing still renders the rest
        self.assertEqual(out["changed"], True)


class WhatSomebodyDecided(Checkout):
    def test_a_classification_is_recorded_with_who_why_and_the_evidence_and_republication_keeps_it(self):
        subject = self.publish(review(INTENT, CONTROL, LEFT, REGRESSED))
        q6, q5 = self.one("q6")["id"], self.one("q5")["id"]
        written = register.classify(self.root, [q6], "regression", "The parent kept the exact long; the merge rounds it.", "a made-up reader",
                                    evidence=CASE + "/review.md", at="2026-12-05")
        self.assertEqual(written, [{"id": q6, "classification": "regression", "why": "The parent kept the exact long; the merge rounds it.",
                                    "by": "a made-up reader", "at": "2026-12-05", "observedSha256": self.one("q6")["observedSha256"],
                                    "evidence": CASE + "/review.md"}])
        self.assertEqual((self.one("q6")["state"], self.one("q5")["state"]), ("classified", "to-classify"))
        self.assertEqual((self.root / register.PAGE).read_text(), register.render(self.root))     # the page is written with the decision
        register.classify(self.root, [q6], "regression", "The parent kept the exact long;\n  the merge rounds it.", "a made-up reader", at="2026-12-05")
        self.assertEqual(self.one("q6")["decision"]["why"], "The parent kept the exact long; the merge rounds it.")   # one line, for the page
        self.assertNotIn("evidence", self.one("q6")["decision"])                                    # no evidence given: none kept from before
        register.classify(self.root, [q6], "regression", "The parent kept the exact long; the merge rounds it.", "a made-up reader",
                          evidence=CASE + "/review.md#remaining-defect--q6", at="2026-12-05")
        kept = (self.root / register.DECISIONS).read_bytes()
        self.publish(subject)                                                      # published again: the decisions are no publication's file
        self.publish({**subject, "assessment": "routing-1"}, CASE + "/assessments/routing-1", at="2026-12-06T10:00:00+00:00")
        self.assertEqual((self.root / register.DECISIONS).read_bytes(), kept)
        self.assertEqual((self.one("q6")["state"], self.one("q6")["decision"]["classification"]), ("classified", "regression"))
        page = register.render(self.root)
        self.assertIn("Classified **a regression introduced by the change** by a made-up reader, 2026-12-05: The parent kept the exact long; "
                      f"the merge rounds it. [Evidence](projects/acme/widgets/7/{PAIR}/review.md#remaining-defect--q6)", page)
        self.assertEqual(self.ids(state="to-classify"), [q5])

    def test_a_classification_made_for_other_observations_is_asked_again(self):
        subject = self.publish(review(INTENT, REGRESSED))
        ident = self.one("q6")["id"]
        register.classify(self.root, [ident], "intended", "The pull request says it rounds.", "a made-up reader")
        changed = copy.deepcopy(subject)
        changed["claims"][1]["sides"]["fix"]["observation"] = {"return": "something else again"}
        self.publish(changed)
        row = self.one("q6")
        self.assertEqual((row["id"], row["state"], row["stale"], row["decision"]["classification"]), (ident, "to-classify", True, "intended"))
        self.assertIn("**Its observations have changed since: classify it again.**", register.render(self.root))

    def test_what_cannot_be_recorded_is_refused_with_its_reason_and_writes_nothing(self):
        self.publish(review(INTENT, REGRESSED, UNSEEN))
        q6, q8 = self.one("q6")["id"], self.one("q8")["id"]
        for arguments, said in (((["RC-ffffffffff"], "regression", "why", "me"), "no candidate RC-ffffffffff"),
                                (([q6], "regression", "  ", "me"), "says why"),
                                (([q6], "a hunch", "why", "me"), "no classification 'a hunch'"),
                                (([q6], None, None, "me"), "say what it is"),
                                (([q8], "artefact", "why", "me"), "nothing observed has nothing to classify"),
                                (([q6], "regression", "why", "me", None, 5), "has no entry 5"),
                                (([q6], "regression", "why", "me", None, 3), "has no entry 3"),      # a numbered note is no entry
                                (([q6], "regression", "why", "me", "no/such/file.md"), "a link a reader can open"),
                                (([q6], "regression", "why", "me", "../outside.md"), "a link a reader can open"),
                                (([q6], "regression", "why", "me", "http://example.org/x"), "a link a reader can open"),
                                (([q6], None, "why", "me", None, 30), "go with a classification"),
                                (([q6], "regression", "why", "me", None, None, "2026-13-45"), "a day of the calendar"),
                                (([q6], "regression", "why", "me", None, None, "yesterday"), "YYYY-MM-DD")):
            with self.assertRaisesRegex(register.Problem, said):
                register.classify(self.root, *arguments)
        self.assertFalse((self.root / register.DECISIONS).exists())
        self.assertFalse((self.root.parent / "outside.md").write_text("") or (self.root / register.DECISIONS).exists())
        (self.root / register.DECISIONS).write_text("{ not json")
        with self.assertRaisesRegex(register.Problem, "cannot be read"):
            register.classify(self.root, [q6], "regression", "why", "me")
        self.assertEqual((self.root / register.DECISIONS).read_text(), "{ not json")

    def test_a_candidate_the_register_already_holds_is_recognised_and_not_listed_again(self):
        self.publish(review(INTENT, CONTROL, LEFT, REGRESSED))
        q6, q5 = self.one("q6")["id"], self.one("q5")["id"]
        self.assertEqual(sorted(register.register_entries(self.root)), [1, 2])          # the entries of VF-065 and of nothing else
        register.classify(self.root, [q6], "regression", "Entry 2 says so.", "a made-up reader", entry=2)
        self.assertEqual((self.one("q6")["state"], self.one("q6")["entry"]), ("registered", 2))
        self.page(cited=f" Candidate `{q5}`.")                                          # an entry that cites the id, with no command
        self.assertEqual((self.one("q5")["state"], self.one("q5")["entry"]), ("registered", 2))
        page = register.render(self.root)
        listed = page.split("## In the register")[1]
        self.assertIn(q6, listed)
        self.assertIn(q5, listed)
        self.assertIn("In the register: [VF-065](findings.md), entry 2.", listed)
        self.assertNotIn(q6, page.split("## In the register")[0].split("**2 candidates**")[1])
        self.assertEqual(register.counts(register.joined(self.root))["toClassify"], 0)
        register.classify(self.root, [q5], None, None, "a made-up reader", entry=1)     # the entry alone, with no classification
        self.assertEqual(self.one("q5")["entry"], 1)
        # An entry that is gone is said, and the candidate is asked again; one that cites the id still holds it.
        (self.root / register.REGISTER_PAGE).write_text(FINDINGS.format(cited="").replace("**2. ", "**22. "))
        view = register.joined(self.root)
        self.assertEqual(view["problems"], [f"{q6} is recorded as entry 2 of VF-065, which has no such entry"])
        self.assertEqual(self.one("q6")["state"], "classified")
        self.assertIn("**Needs attention:**", register.render(self.root))
        (self.root / register.REGISTER_PAGE).write_text(FINDINGS.format(cited=f" Candidate `{q6}`.").replace("**2. ", "**22. "))
        self.assertEqual((self.one("q6")["state"], self.one("q6")["entry"]), ("registered", 22))
        # A register with no heading over its entries: an entry ends at the next heading, and what follows is not its text.
        (self.root / register.REGISTER_PAGE).write_text(FINDINGS.format(cited="").replace("#### Entries\n\n", ""))
        self.assertNotIn("RC-0000000000", register.register_entries(self.root)[2])

    def test_a_decision_says_who_made_it_and_an_interrupted_write_leaves_the_record_as_it_was(self):
        with mock.patch.dict(register.os.environ, {"CLAUDE_CODE_SESSION_ID": "made-up-session"}):
            self.assertEqual(register.who(), "Claude Code session made-up-session")
        with mock.patch.dict(register.os.environ, {"CODEX_THREAD_ID": "made-up-thread"}, clear=True):
            self.assertEqual(register.who(), "Codex thread made-up-thread")
        with mock.patch.dict(register.os.environ, {"ANTIGRAVITY_CONVERSATION_ID": "made-up-conv"}, clear=True):
            self.assertEqual(register.who(), "Agy conversation made-up-conv")
        with mock.patch.dict(register.os.environ, {}, clear=True), mock.patch.object(register.sys.stdin, "isatty", lambda: True, create=True):
            self.assertEqual(register.who(), "a person, at their terminal")
        record = self.root / register.DECISIONS
        register.write_text(record, "as it was\n")
        with mock.patch.object(register.os, "replace", side_effect=OSError("the disk is full")), self.assertRaises(OSError):
            register.write_text(record, "half of")
        self.assertEqual(record.read_text(), "as it was\n")

    def test_a_record_that_names_no_classification_the_tool_knows_is_said_and_asked_again(self):
        self.publish(review(INTENT, REGRESSED))
        ident = self.one("q6")["id"]
        (self.root / register.DECISIONS).write_text(json.dumps({"schema": register.SCHEMA, "decisions": {ident: {"classification": "a hunch", "why": "?"}}}))
        view = register.joined(self.root)
        self.assertEqual((self.one("q6")["state"], view["problems"]),
                         ("to-classify", [f"{ident} is recorded as 'a hunch', which is no classification: it is asked again"]))
        self.assertIn(ident, register.render(self.root).split("## Regression candidates on a merged revision")[1])   # still on the page
        for odd, said in (({"classification": ["regression"], "why": "?"}, "which is no classification"),
                          ({"register": 30}, "record of its register entry cannot be read"),
                          ({"register": {"entry": "30"}}, "record of its register entry cannot be read")):
            (self.root / register.DECISIONS).write_text(json.dumps({"schema": register.SCHEMA, "decisions": {ident: odd, "RC-0000000000": odd}}))
            self.assertIn(said, register.joined(self.root)["problems"][0])
            self.assertEqual(self.one("q6")["state"], "to-classify")
            self.assertIn("RC-0000000000", register.render(self.root))

    def test_a_decision_whose_candidate_no_review_holds_any_more_is_kept_and_shown(self):
        self.publish(review(INTENT, REGRESSED, LEFT))
        ident = self.one("q5")["id"]
        register.classify(self.root, [ident], "artefact", "The fixture closes the stream twice.", "a made-up reader")
        self.publish(review(INTENT, REGRESSED))                                         # the plan dropped the claim
        view = register.joined(self.root)
        self.assertEqual(list(view["orphans"]), [ident])
        self.assertIn(f"- `{ident}` · a harness or fixture artefact · The fixture closes the stream twice.", register.render(self.root))


class ThePage(Checkout):
    def test_a_regression_candidate_on_a_merged_revision_is_called_out_above_the_rest_and_nothing_unclassified_is_hidden(self):
        half = claim("q9", "Remaining defect", ("wrong", "matched"), None, ("wrong", "wrong"))
        gone = claim("q10", "Remaining defect", ("wrong", "matched"), ("right", "unexpected difference"), ("wrong", "wrong"))
        self.publish(review(INTENT, CONTROL, LEFT, REGRESSED, UNSEEN, half, gone, questions=["Is reuse of the builder supported?"]))
        missed = claim("q1", "Intent", ("old", "matched"), ("odd", "unexpected difference"), ("old", "new"))
        open_pr = {**review(missed, REGRESSED, kind="proposed"), "url": "https://github.com/acme/widgets/pull/12"}
        self.publish(open_pr, "verification/projects/acme/widgets/12/" + PAIR)
        page = register.render(self.root)
        titles = [line for line in page.splitlines() if line.startswith("#")]
        self.assertEqual(titles, ["# Review candidates for the register of upstream defects", "## Regression candidates on a merged revision",
                                  "### Changed by the merge, not yet classified (1)", "## To classify", "### The same on both revisions (1)",
                                  "### Registered as a defect, observed on one revision only (1)",
                                  "### Registered as a defect, not observed as predicted (1)",
                                  "### Changed by a submitted revision that has not landed (2)", "### Questions for the maintainers (1)",
                                  "## Registered predictions that nothing observed"])
        todo = [r for r in register.joined(self.root)["candidates"] if r["state"] == "to-classify"]
        self.assertEqual(sum(page.count(f'<a id="{r["id"].lower()}">') for r in todo), len(todo))   # each on the page, once
        self.assertIn("**8 candidates** from 2 reviews of 2 pull requests: 1 regression candidate(s) on a merged revision, 6 more to classify, "
                      "0 classified, 0 in the register, 1 registered prediction(s) that nothing observed.", page)
        q6 = next(r["id"] for r in register.joined(self.root)["candidates"] if r["claim"] == "q6" and r["pullRequest"] == "landed")
        first = page.split("## To classify")[0]
        self.assertIn(f"- <a id=\"{q6.lower()}\"></a>**`{q6}`** · [acme/widgets #7](https://github.com/acme/widgets/pull/7) · `q6` (Remaining defect) · "
                      "registered as a defect; the two revisions differ", first)
        self.assertIn("  Parent `aaaaaaaaaaaa` returned `9007199254740993`. Merge `bbbbbbbbbbbb` returned `9007199254740992`.", first)
        self.assertIn(f"  [Review](projects/acme/widgets/7/{PAIR}/review.md#remaining-defect--q6) · "
                      f"[Evidence](projects/acme/widgets/7/{PAIR}/runs/20261205-made-up/observations.json)", first)
        self.assertIn("Submitted revision `bbbbbbbbbbbb` returned `odd`, predicted to return `new`.", page)
        # Classified a regression, it stays above the rest until the register holds it; classified something else, it leaves.
        register.classify(self.root, [q6], "regression", "The merge rounds it.", "a made-up reader")
        first = register.render(self.root).split("## To classify")[0]
        self.assertIn("### Classified a regression, not yet in the register (1)", first)
        register.classify(self.root, [q6], "intended", "The pull request says it rounds.", "a made-up reader")
        page = register.render(self.root)
        self.assertNotIn("## Regression candidates on a merged revision", page)
        self.assertIn("## Classified", page)
        self.assertIn("### Intended behaviour (1)", page)
        self.assertEqual(register.render(self.root), page)                                    # the same page from the same records

    def test_a_landing_renders_the_page_and_commits_it_only_when_what_the_reviews_found_changed(self):
        recorded, left = [], []
        record = lambda root, paths, summary, body: recorded.append((paths, summary)) or None
        clean = lambda root, paths: left
        self.assertIsNone(register.at_landing(self.root, record, clean))                      # a checkout with no reviews
        self.publish(review(INTENT, CONTROL))                                                 # a review that found nothing more
        self.assertEqual(register.at_landing(self.root, record, clean), {"changed": False})   # no page is made to say so
        self.assertFalse((self.root / register.PAGE).exists())
        self.publish(review(INTENT, REGRESSED))
        ident = self.one("q6")["id"]
        self.assertEqual(register.at_landing(self.root, record, clean), {"changed": True, "new": [ident]})
        self.assertEqual(recorded, [([register.PAGE], "Bring the review candidates up to the landed reviews")])
        self.assertEqual((self.root / register.PAGE).read_text(), register.render(self.root))
        self.assertEqual(register.at_landing(self.root, record, clean), {"changed": False})   # nothing new: nothing written, nothing committed
        self.assertEqual(len(recorded), 1)
        self.assertIsNone(register.due(self.root))
        self.publish(review(INTENT, REGRESSED, LEFT))                                         # a landing brought a finding
        out = register.at_landing(self.root, lambda *a: "not committed: the lock was held", clean)
        self.assertEqual((out["changed"], out["new"], out["problem"]),
                         (True, [self.one("q5")["id"]], "the page is rendered and not committed: the lock was held"))
        # The page is as it should be and was never committed: the next landing commits it, and does not answer "nothing changed".
        left.append(register.PAGE)
        self.assertEqual(register.at_landing(self.root, record, clean), {"changed": True, "new": []})
        self.assertEqual(len(recorded), 2)
        left.clear()
        (self.root / register.DECISIONS).write_text("{ not json")                             # the landing stands whatever this finds
        self.publish(review(INTENT, REGRESSED))
        out = register.at_landing(self.root, record, clean)
        self.assertIsNone(out["changed"])
        self.assertIn("the list of review candidates is still due (Problem:", out["problem"])
        with mock.patch.object(register, "due", side_effect=AttributeError("a record of another shape")):
            self.assertIn("still due (AttributeError: a record of another shape)", register.at_landing(self.root, record, clean)["problem"])
        self.assertEqual(len(recorded), 2)

    def test_the_commit_names_its_files_alone_and_says_whether_it_stands_when_the_check_after_it_reported(self):
        tool = self.root / "llm-dlc/tools/sync.py"
        self.assertIsNone(register.commit(self.root, [register.PAGE], "Summary", "Body"))     # a checkout with no sync.py commits nothing
        tool.parent.mkdir(parents=True)
        tool.write_text("")
        calls = []
        def run(argv, **kw):
            calls.append(argv)
            return mock.Mock(returncode=code, stdout="", stderr="1 error(s)")
        code = 0
        with mock.patch.object(register.subprocess, "run", run):
            self.assertIsNone(register.commit(self.root, [register.DECISIONS, register.PAGE], "Summary", "Body", left=lambda *a: []))
            self.assertEqual(calls[0][1:], [str(tool), "commit", "--only", register.DECISIONS, register.PAGE, "-m", "Summary", "-m", "Body"])
            code = 1
            self.assertEqual(register.commit(self.root, [register.PAGE], "S", "B", left=lambda *a: []),
                             "committed; the check after the commit reported: 1 error(s)")
            self.assertEqual(register.commit(self.root, [register.PAGE], "S", "B", left=lambda *a: [register.PAGE]), "not committed: 1 error(s)")
            self.assertEqual(register.commit(self.root, [register.PAGE], "S", "B", left=lambda *a: None), "not committed: 1 error(s)")
            said = "no commit was made: no path named after --only has a change that a commit could take"
            with mock.patch.object(register.subprocess, "run", lambda argv, **kw: mock.Mock(returncode=1, stdout="", stderr=said)):
                self.assertIsNone(register.commit(self.root, [register.PAGE], "S", "B", left=lambda *a: []))   # nothing was owed
            # Another refusal that begins with the same words is a refusal of a commit that was owed.
            refused = "no commit was made: the selected paths are ambiguous"
            with mock.patch.object(register.subprocess, "run", lambda argv, **kw: mock.Mock(returncode=2, stdout="", stderr=refused)):
                self.assertEqual(register.commit(self.root, [register.PAGE], "S", "B", left=lambda *a: [register.PAGE]), "not committed: " + refused)
        # The sentence is the one `sync.py commit` says, word for word.
        self.assertIn(f'print("{register.NOTHING_TO_COMMIT}"', (Path(register.__file__).parents[2] / "factory/older/sync_commands/commit.py").read_text())

    def test_the_commands_list_show_classify_and_check_the_page(self):
        self.publish(review(INTENT, REGRESSED, LEFT))
        def run(*argv):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = register.main(["--root", str(self.root), *argv])
            return code, out.getvalue(), err.getvalue()
        code, out, _ = run("list", "--json")
        listed = json.loads(out)
        self.assertEqual((code, listed["counts"]["candidates"], [r["claim"] for r in listed["candidates"]]), (0, 2, ["q6", "q5"]))
        q6, q5 = (r["id"] for r in listed["candidates"])
        self.assertEqual(run("render", "--check")[0], 1)                                      # no page yet
        self.assertEqual(run("render")[0], 0)
        self.assertEqual(run("render", "--check")[:2], (0, "up to date\n"))
        code, out, _ = run("classify", q5, "--as", "left-in-place", "--why", "Both revisions throw.", "--by", "a made-up reader",
                           "--at", "2026-12-01", "--no-commit")
        self.assertEqual((code, json.loads(out)["committed"], json.loads(out)["recorded"][0]["at"]), (0, False, "2026-12-01"))
        self.assertEqual(run("render", "--check")[0], 0)                                      # classify wrote the page with the decision
        code, out, _ = run("list", "--open")
        self.assertIn(q6, out)
        self.assertNotIn(q5, out)
        self.assertEqual(json.loads(run("show", q5)[1])["decision"]["classification"], "left-in-place")
        code, _, err = run("show", "RC-ffffffffff")
        self.assertEqual((code, err), (1, "review_candidates: no candidate RC-ffffffffff\n"))
        code, _, err = run("classify", q6, "--as", "regression", "--no-commit")
        self.assertEqual(code, 1)
        self.assertIn("says why", err)


class PublicationWritesTheCandidates(Checkout):
    def test_publishing_a_review_writes_its_findings_into_its_record_and_twice_writes_the_same(self):
        directory = self.root / CASE
        directory.mkdir(parents=True)
        (directory / "plan.json").write_text(json.dumps({"schema": "project-review-plan/v1", "claims": []}))
        pair = {"url": "https://github.com/acme/widgets/pull/7", "before": PARENT, "after": FIX, "kind": "landed"}
        collected = review(INTENT, CONTROL, LEFT, REGRESSED, questions=["Is reuse of the builder supported?"])
        evidence = directory / RECEIPT
        evidence.parent.mkdir(parents=True)
        evidence.write_text(json.dumps({c["id"]: {side: row.get("observation") for side, row in c["sides"].items()}
                                        for c in collected["claims"]}))
        with mock.patch.object(project_review, "collect", lambda *a: copy.deepcopy(collected)), \
                mock.patch("project_plan.in_force", lambda d: {"revision": 0}), \
                mock.patch("project_plan.labelled_at_publication", lambda d, state, attempts: state):
            first = project_review.publish(self.root, pair, {"jobs": []})
            record, page = (directory / "review.json").read_bytes(), (directory / "review.md").read_bytes()
            project_review.publish(self.root, pair, {"jobs": []})
        self.assertEqual(first["findings"], found.findings(collected))
        self.assertEqual([f["claim"] for f in json.loads(record)["findings"] if f["kind"] != "question"], ["q6", "q5"])
        self.assertEqual(((directory / "review.json").read_bytes(), (directory / "review.md").read_bytes()), (record, page))
        self.assertTrue(page.decode().startswith("# Proof Workflow review\n\nA made-up change to widget counting.\n\n## What this review found\n"))
        self.assertEqual([r["id"] for r in register.joined(self.root)["candidates"]], [f["id"] for f in first["findings"]])


class ReviewsPublishedBefore(Checkout):
    def old(self, subject, folder):
        """A review published before its first lines said what it found: the page without them."""
        self.publish(subject, folder)
        page = self.root / folder / "review.md"
        text = page.read_text()
        block = "".join(line + "\n" for line in found.headline(subject))
        own = found.own_question(subject)
        page.write_text(text.replace(block, "", 1).replace(f"**Primary intent — {own}.**\n\n", "", 1))
        return page

    def test_an_earlier_page_takes_the_first_lines_alone_a_held_one_only_in_scratch_and_only_write_writes(self):
        subject = review(INTENT, CONTROL, LEFT, REGRESSED)
        free = self.old(subject, CASE)
        held_folder = "verification/projects/acme/widgets/21/" + PAIR
        held = self.old({**subject, "url": "https://github.com/acme/widgets/pull/21"}, held_folder + "/assessments/a-1")
        odd_folder = "verification/projects/acme/widgets/22/" + PAIR
        odd = self.old({**subject, "url": "https://github.com/acme/widgets/pull/22"}, odd_folder)
        odd.write_text("# Proof Workflow review\n\nA summary its record does not have.\n")
        self.publish({**subject, "url": "https://github.com/acme/widgets/pull/23"}, "verification/projects/acme/widgets/23/" + PAIR)   # has them already
        sibling = self.old({**subject, "url": "https://github.com/acme/widgets/pull/24"}, held_folder + "-landed")   # another comparison
        before = {p: p.read_text() for p in (free, held, odd, sibling)}
        scratch = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with self.assertRaisesRegex(register.Problem, "scratch pages do not go into the checkout"):
            register.rerender(self.root, held=(held_folder,), scratch=self.root)             # they would be the published pages themselves
        with self.assertRaisesRegex(register.Problem, "scratch pages do not go into the checkout"):
            register.rerender(self.root, scratch=self.root / "verification/scratch")
        for misspelt in (held_folder + "x", "verification/projects/acme/widgets/99/" + PAIR, "/somewhere/else", "llm-dlc"):
            with self.assertRaisesRegex(register.Problem, "is no comparison's folder|is not in this checkout"):
                register.rerender(self.root, write=True, held=(misspelt,))                   # a hold that would hold nothing
        self.assertEqual({p: p.read_text() for p in before}, before)
        for spelt in (held_folder + "/", "./" + held_folder, str(self.root / held_folder)):  # the same folder, however it is written
            states = {r["review"]: r["state"] for r in register.rerender(self.root, held=(spelt,))}
            self.assertEqual((states[held_folder + "/assessments/a-1/review.md"], states[held_folder + "-landed/review.md"]), ("held", "rerendered"))
        rows = register.rerender(self.root, held=(held_folder,), scratch=scratch)
        self.assertEqual({r["review"].split("/")[4]: (r["state"], r.get("sameAsRendering")) for r in rows if "-landed" not in r["review"]},
                         {"7": ("rerendered", True), "21": ("held", True), "22": ("left", None), "23": ("unchanged", True)})
        self.assertEqual(next(r["state"] for r in rows if "-landed" in r["review"]), "rerendered")   # a sibling folder is not held
        self.assertFalse(list(scratch.glob("**/23/**/review.md")))                             # scratch takes the new pages alone
        self.assertEqual({p: p.read_text() for p in before}, before)                          # a dry run writes no published page
        self.assertEqual((scratch / CASE / "review.md").read_text(), project_review.render(subject))
        self.assertTrue((scratch / held_folder / "assessments/a-1/review.md").is_file())      # the held one, for a reader
        self.assertFalse((scratch / odd_folder).exists())
        register.rerender(self.root, write=True, held=(held_folder,))
        self.assertEqual(free.read_text(), project_review.render(subject))
        self.assertEqual((held.read_text(), odd.read_text()), (before[held], before[odd]))
        self.assertNotEqual(sibling.read_text(), before[sibling])

    def test_the_comparisons_of_a_batch_that_is_held_are_never_rewritten_whoever_forgets_to_name_them(self):
        subject = review(INTENT, CONTROL, REGRESSED)
        free = self.old(subject, CASE)
        held_folder = "verification/projects/acme/widgets/21/" + PAIR
        held = self.old({**subject, "url": "https://github.com/acme/widgets/pull/21"}, held_folder)
        loops = self.root / "llm-dlc/loops"
        loops.mkdir(parents=True)
        (loops / "queue.jsonl").write_text("not json\n" + json.dumps({"action": "add", "name": "pr-widgets-21", "project": held_folder,
                                                                        "submission": {"batch": "b" * 64, "position": 1}}) + "\n"
                                           + json.dumps({"action": "add", "name": "pr-widgets-7", "project": CASE, "submission": {"batch": "c" * 64}}) + "\n")
        (loops / "dead-letter-holds.json").write_text(json.dumps({"batches": {"b" * 64: {"reason": "a study has yet to freeze its ledger"}}}))
        self.assertEqual(register.held_batches(self.root), [held_folder])
        before = held.read_text()
        states = {r["review"].split("/")[4]: r["state"] for r in register.rerender(self.root, write=True)}       # no --except at all
        self.assertEqual((states, held.read_text()), ({"7": "rerendered", "21": "held"}, before))
        (loops / "dead-letter-holds.json").write_text(json.dumps({"batches": {}}))                               # the hold has ended
        self.assertEqual(next(r["state"] for r in register.rerender(self.root, write=True) if "/21/" in r["review"]), "rerendered")
        self.assertNotEqual(held.read_text(), before)
        again = register.rerender(self.root, write=True, held=(held_folder,))
        self.assertEqual(next(r["state"] for r in again if "/7/" in r["review"]), "unchanged")

    def test_a_hold_that_cannot_be_read_stops_the_rewriting_and_never_holds_nothing_without_a_word(self):
        subject = review(INTENT, CONTROL, REGRESSED)
        held_folder = "verification/projects/acme/widgets/21/" + PAIR
        held = self.old({**subject, "url": "https://github.com/acme/widgets/pull/21"}, held_folder)
        loops, before = self.root / "llm-dlc/loops", held.read_text()
        loops.mkdir(parents=True)
        holds, log = json.dumps({"batches": {"b" * 64: {"reason": "a study has yet to freeze its ledger"}}}), loops / "queue.jsonl"
        line = {"action": "add", "name": "pr-widgets-21", "project": "./" + held_folder + "/", "submission": {"batch": "b" * 64}}
        log.write_text(json.dumps(line) + "\n" + json.dumps({"action": "add", "submission": "not a table"}) + "\n")
        (loops / "dead-letter-holds.json").write_text(holds)
        self.assertEqual(register.held_batches(self.root), [held_folder])            # the log's spelling is the folder's
        for damage in (lambda: (loops / "dead-letter-holds.json").write_text("<<<<<<< conflict\n" + holds),
                       lambda: (loops / "dead-letter-holds.json").write_text(json.dumps([holds])),
                       lambda: (loops / "dead-letter-holds.json").write_text(json.dumps({"batches": ["b" * 64]})),
                       lambda: log.write_text(json.dumps({**line, "submission": {"batch": "c" * 64}}) + "\n"),
                       lambda: log.unlink()):
            (loops / "dead-letter-holds.json").write_text(holds)
            damage()
            with self.assertRaisesRegex(register.Problem, "no page is rewritten until"):
                register.rerender(self.root, write=True)
            self.assertEqual(held.read_text(), before)


if __name__ == "__main__":
    unittest.main()
