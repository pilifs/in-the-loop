"""A few answers judge a result. The case itself supplies the rest of its record."""
import json
import os
import shutil
import unittest
from contextlib import nullcontext
from unittest import mock

import finding_reports
import finding_workflow
import held_results
import judged_results as judged
import project_evidence
import project_pr
import test_review_candidates as sample
from factory.commands import results

CASE = sample.CASE
PROMISE = {"says": "Counts every widget", "url": "https://example.org/docs", "from": "documentation"}
NOTICE = {"who": "Whoever counts more than 2^53 widgets", "effect": "data", "input": "unusual"}
NO = "no: a caller only gets a wrong number"
FOUND = {"on": "2026-12-23", "for": "widget count", "issues": [], "fixes": []}
LINE = "https://example.org/widgets/blob/0123abc/Count.java#L3"
ROW = {"id": "RC-0123456789", "claim": "q6", "kind": "remaining-defect", "shape": "changed", "statement": "The merge loses a widget.", "pullRequest": "landed",
       "url": "https://github.com/acme/widgets/pull/7", "revisions": {"parent": "a" * 40, "fix": "b" * 40}, "review": CASE + "/review.json", "assessment": None,
       "observed": {"parent": {"return": "9007199254740993"}, "fix": {"return": "List<Widget> at /home/me"}}, "standing": {"parent": "held", "fix": "held"},
       "evidence": {"parent": "runs/first/observations.json", "fix": "runs/first/observations.json"}, "observedSha256": "ab" * 32}
CONTROL = {"id": "q2", "role": "Control", "statement": "Three widgets are three."}


def release(state, change=True, **changes):
    return {"of": "first", "release": "7.1.0", "at": "2026-12-22",
            "standing": {"comparable": True, "controls": ["q2"], "broken": [], "hasChange": change, "claims": {"q6": state}}, **changes}


def judgment(outcome, **answers):
    return {"claim": "q6", "outcome": outcome, "title": "A widget goes missing", "why": "The count is a double.", **answers}


def asked(judgment, claim=None, row=ROW, found=release("same")):
    return [line.split(":")[0].removeprefix('"').removesuffix('"') if line[0] == '"' else line.split(":")[0] for line in judged.missing(CASE, row, claim or {}, judgment, found)]


FULL = dict(against="Nobody has so many.", promise=PROMISE, notice=NOTICE, attack=NO, upstream=FOUND, cause=LINE)


class Judgments(unittest.TestCase):
    def test_each_outcome_asks_only_for_what_it_rests_on(self):
        wanted = {"report": ["against", "promise", "notice", held_results.QUESTION[:20], "upstream"], "repaired": [held_results.QUESTION[:20], "upstream"],
                  "intended": ["promise", held_results.QUESTION[:20]], "harmless": ["against", held_results.QUESTION[:20]],
                  "open": [held_results.QUESTION[:20], "next"], "wrong-prediction": [], "own-setup": []}
        for outcome, keys in {**wanted, "ask": wanted["report"]}.items():
            self.assertEqual([line[:20] for line in asked(judgment(outcome))], keys, outcome)
        self.assertEqual(asked({}), ["outcome"])
        self.assertEqual(asked(judgment("report", tilte="x")), ["no such answers"])
        self.assertEqual(asked({**judgment("own-setup"), "title": "See https://example.org"}), ["title"])

    def test_an_outcome_and_its_answers_have_to_agree(self):
        self.assertEqual(asked(judgment("report", **FULL)), [])
        nobody = {**FULL, "promise": "none: the page says nothing about it"}
        self.assertEqual((asked(judgment("ask", **nobody)), asked(judgment("report", **nobody))), ([], ["nobody promised otherwise, so the outcome is \"ask\", or give the promise"]))
        self.assertEqual(asked(judgment("repaired", attack=NO, upstream=FOUND)), ["upstream"])
        self.assertEqual(asked(judgment("intended", attack=NO, promise="none: a guess")), ["promise"])
        javadoc = {**PROMISE, "url": "https://example.org/Collection.html#remove(java.lang.Object)"}
        self.assertEqual(asked(judgment("report", **{**FULL, "promise": javadoc})), [])
        self.assertEqual(asked(judgment("report", **{**FULL, "promise": {**PROMISE, "url": "http://example.org"}, "cause": "Count.java"})), ["promise", "cause"])
        self.assertEqual(asked(judgment("report", **FULL, program="report/Lost.java")), ["shows"], "a program that prints the right thing shows nothing")
        self.assertEqual(asked(judgment("report", **FULL, seen="cd" * 6)), ["the program has said something else since this was judged. Look again, then take out \"seen\""])

    def test_the_plans_answers_count_for_the_behaviour_it_predicted_and_for_no_other(self):
        claim = {"promise": PROMISE, "notice": NOTICE, "attack": NO}
        short = judgment("report", against="Nobody has so many.", upstream=FOUND, cause=LINE)
        self.assertEqual(asked(short, claim), [])
        for other in ({"shape": "not-as-predicted"}, {"kind": "unpredicted"}):
            self.assertEqual(len(asked(short, claim, {**ROW, **other})), 3)

    def test_the_newest_release_decides_whether_there_is_something_to_report(self):
        full = judgment("report", **FULL)
        for found, words in ((None, "result check"), (release("same", of="an earlier job"), "result check"), (release("as before the change"), '"repaired"'),
                             (release("different"), "behaves differently"), ({"of": "first", "problem": "no release"}, "no release")):
            why, = judged.missing(CASE, ROW, {}, full, found)
            self.assertIn(words, why)
        self.assertEqual(asked(full, found=release("as before the change", change=False)), [], "the change is still on its way")
        self.assertEqual(asked({**full, "release": "It needs a server."}, found=None), [])
        self.assertEqual(asked({**full, "upstream": {**FOUND, "issues": ["https://example.org/issues/1"]}}, found=None), [], "somebody has reported it already")
        self.assertEqual(asked(full, row={**ROW, "pullRequest": "proposed"}, found=None), [], "nothing released to look at")
        self.assertIn("result check", judged.missing(CASE, ROW, {}, full, release("same", revisions={"fix": "c" * 40}))[0])
        self.assertEqual(asked({**full, "upstream": {**FOUND, "on": "2026-02-30"}}), ["upstream"])
        self.assertEqual(asked({**full, "notice": {"effect": [], "input": "ordinary", "who": "users"}}), ["notice"])


    def test_who_reports_has_looked_at_todays_main_branch(self):
        """Three reports would have repeated a repair that was not released yet, and one what the project had just documented."""
        unread = {key: value for key, value in FULL.items() if key != "cause"}
        self.assertEqual((asked(judgment("report", **unread)), asked(judgment("ask", **unread))), (["cause"], ["cause"]))
        self.assertEqual(asked(judgment("report", **unread, sameAs="q9")), [], "the first one of its cause has the line")
        self.assertEqual(asked(judgment("report", **{**unread, "upstream": {**FOUND, "issues": [LINE]}})), [], "nobody reports it again")
        self.assertEqual(asked(judgment("report", **unread), row={**ROW, "pullRequest": "proposed"}), [], "it is on no main branch yet")
        project = "https://github.com/acme/widgets"
        path = "/blob/" + "b" * 40 + "/Count.java"
        for link in (project + "/issues/7", project + "/blob/main/Count.java#L3", project + path,
                     "https://github.com/acme/other" + path + "#L3"):
            self.assertEqual(asked(judgment("report", **unread, cause=link)), ["cause"], link)
        self.assertEqual(asked(judgment("ask", **unread, cause=project + path + "#L3-L9")), [])


class Records(unittest.TestCase):
    def record(self, short, row=ROW, found=release("same"), held=True):
        facts = {"by": "a session", "on": "2026-12-23", "jdk": "25", "tested": "2026-12-22", "files": [CASE + "/plan.json"],
                 "releaseFile": CASE + "/runs/check/release.json", "controlHeld": held}
        full = judged.record(CASE, row, {}, CONTROL, short, found, facts)
        finding_reports.validate(full)
        return full

    def test_the_rest_of_the_record_comes_from_the_case(self):
        full = self.record(judgment("report", **FULL))
        self.assertEqual([(c["target"], c["result"]) for c in full["checks"]], [
            ("Parent " + "a" * 12, "absent"), ("Merge " + "b" * 12, "reproduced"), ("Control q2", "absent"), ("Release 7.1.0", "reproduced"),
            ("Promised by the documentation", "source-only"), ("Cause in the source", "source-only")])
        self.assertEqual([full[k] for k in ("interpretation", "impact", "origin", "upstream", "action")], ["breach", "demonstrated", "introduced", "no-match", "draft-issue"])
        self.assertIn("still happens in 7.1.0", full["limits"])
        self.assertNotIn("/home/", json.dumps(full["checks"]), "what a program returns may name a path of this machine")
        failed = self.record(judgment("own-setup"), held=False)
        self.assertEqual((failed["checks"][2]["result"], failed["interpretation"]), ("inconclusive", "artefact"))
        self.assertIn("did not behave as predicted", failed["control"])

    def test_what_a_search_found_and_where_the_change_is_say_what_happens_next(self):
        tracked = {**FULL, "upstream": {**FOUND, "issues": ["https://example.org/issues/1"]}}
        proposed = {**ROW, "pullRequest": "proposed"}
        for short, row, action, origin in ((judgment("ask", **FULL), ROW, "draft-question", "introduced"), (judgment("report", **tracked), ROW, "link-only", "introduced"),
                                           (judgment("report", **FULL), proposed, "hold", "proposal-only"), (judgment("report", **FULL, sameAs="RC-9876543210"), ROW, "hold", "introduced"),
                                           (judgment("report", **FULL), {**ROW, "observed": {side: {"return": "1"} for side in ("parent", "fix")}}, "draft-issue", "pre-existing")):
            full = self.record(short, row)
            self.assertEqual((full["action"], full["origin"]), (action, origin))

    def test_what_needs_nothing_more_is_not_called_unresolved(self):
        for outcome, status in (("report", "external"), ("ask", "question"), ("intended", "explained"), ("harmless", "explained"), ("wrong-prediction", "explained"),
                                ("own-setup", "explained"), ("open", "unresolved")):
            self.assertEqual(judged.confirmation.status(self.record(judgment(outcome, **FULL, next="a second run"))), status, outcome)

    def test_results_of_one_cause_become_one_group_with_one_report(self):
        rows = {claim: {**ROW, "claim": claim, "id": ident} for claim, ident in (("q6", "RC-0123456789"), ("q7", "RC-1123456789"))}
        shorts = {"q6": judgment("report", **FULL), "q7": {**judgment("report", **FULL, sameAs="q6"), "claim": "q7"}}
        found = release("same", standing={**release("same")["standing"], "claims": {"q6": "same", "q7": "same"}})
        full = judged.grouped({claim: self.record(shorts[claim], rows[claim], found) for claim in rows}, shorts)
        self.assertEqual([(d["primary"], d["members"], d["action"]) for d in full.values()], [("RC-0123456789", ["RC-0123456789", "RC-1123456789"], action) for action in ("draft-issue", "hold")])
        self.assertEqual(judged.without_first({"q7": full["q7"]}, shorts), {"q7": ['"sameAs": judge q6 first']})
        self.assertEqual(set(judged.grouped({"q6": full["q6"]}, shorts)), {"q6"})
        cycle = {**shorts, "q6": {**shorts["q6"], "sameAs": "q7"}}
        self.assertEqual(set(judged.without_first(full, cycle)), {"q6", "q7"})


class Published(sample.Checkout):
    """A published case of a made-up project, judged in its own folder."""

    def setUp(self):
        super().setUp()
        self.publish(sample.review(sample.REGRESSED, sample.CONTROL))
        self.write(sample.RECEIPT, {"result": "fixture"})
        self.claims = [{"id": c["id"], "role": c["role"], "statement": c["statement"]} for c in (sample.REGRESSED, sample.CONTROL)]
        self.write("plan.json", {"claims": self.claims, "questions": ["Is a widget meant to count twice?"], "route": {"kind": "public-comparison"}})
        self.write("comparison.json", {"url": "https://github.com/acme/widgets/pull/7"})
        self.enterContext(mock.patch.object(finding_workflow, "prepared", lambda root, *_, **__: nullcontext(root)))

    def write(self, name, value):
        path = self.root / CASE / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))

    def judge(self):
        return judged.judge(self.root, CASE, by="a session", on="2026-12-23")


class ACase(Published):
    def test_a_judgment_is_marked_with_what_the_program_had_said(self):
        first = self.judge()
        self.assertEqual((list(first["needs"]), first["records"]), (["q6"], []))
        self.write(judged.FILE, {"schema": judged.SCHEMA, "results": [judgment("report", **FULL)]})
        waits = self.judge()
        self.assertEqual(judged.told(waits)[0], f"q6 ({first['rows'][0]['id']}) is answered and waits for the newest release")
        self.assertEqual((first["attacks"], waits["attacks"]), ({}, {"q6": (FULL["attack"], "20261205-made-up")}), "a push need not wait for the release")
        self.assertIn('"outcome": report (', "\n".join(judged.told(first)))
        self.assertIn("The plan asked: Is a widget meant to count twice?", judged.told(first))
        self.write(judged.FILE, {"schema": judged.SCHEMA, "results": [judgment("report", **FULL, release="It was not asked."), {"claim": "q99"}]})
        self.assertEqual(self.judge()["needs"], {"q99": ["no result of this case has this claim"]})
        named = CASE + "/assessments/routing-1"
        self.publish({**sample.review(sample.REGRESSED, sample.CONTROL), "assessment": "routing-1"}, named, at="2026-12-06T10:00:00+00:00")
        with mock.patch.object(judged, "measured", wraps=judged.measured) as scans:
            self.assertEqual(self.judge()["needs"]["q6"], [f"it is a result of {named}. Judge it there"])
            self.assertEqual(scans.call_count, 1)
        hold = {"id": "H1", "case": named, "state": held_results.KEPT}
        with mock.patch.object(held_results, "holds", return_value=[hold]):
            words = "\n".join(judged.told(self.judge()))
            self.assertIn("H1", words)
            self.assertNotIn(named, words)
        shutil.rmtree(self.root / CASE / "assessments")
        kept = json.loads((self.root / CASE / judged.FILE).read_text())
        self.assertEqual((kept["by"], len(kept["results"][0]["seen"]), "seen" in kept["results"][1]), ("a session", 12, False))
        self.assertIn("q6: judged, external: A widget goes missing", judged.told(self.judge()))
        kept["results"] = [{**kept["results"][0], "seen": "0" * 12}]
        self.write(judged.FILE, kept)
        outdated = self.judge()
        self.assertIn("something else since", outdated["needs"]["q6"][0])
        self.assertEqual(outdated["attacks"], {})

    def test_judging_answers_a_push_for_its_claim_and_says_what_it_does_not_speak_for(self):
        job, silent = "20261205-made-up", "runs/20261205-made-up/receipts/late/result.json"
        self.write(sample.RECEIPT, [{"id": "q6", "side": "fix", "outcome": {"return": 7}, "prediction": "refuted"}])
        self.write(silent, {"status": "refuted"})
        self.write(judged.FILE, {"schema": judged.SCHEMA, "results": [judgment("report", **FULL)]})
        record = self.root / f"verification/results/2026/12/05/{job}/result.json"
        record.parent.mkdir(parents=True)
        record.write_text(json.dumps({"id": job, "sourceCommit": "1" * 40, "outputs": [{"path": f"{CASE}/{name}"} for name in (sample.RECEIPT, silent)]}))
        with mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.root / "state")}), mock.patch.object(results, "ROOT", self.root):
            self.assertEqual(held_results.asked(self.root, CASE), ["q6", silent])
            told = results.judge(CASE).lines
            self.assertEqual(held_results.asked(self.root, CASE), [silent])
            # Another job said the same of an earlier version, and the review has not read it.
            before = record.read_text().replace(job, "20261204-made-up").replace("1" * 40, "2" * 40)
            (record.parent.parent / "20261204-made-up").mkdir()
            (record.parent.parent / "20261204-made-up/result.json").write_text(before)
            self.write(sample.RECEIPT.replace(job, "20261204-made-up"), [{"id": "q6", "side": "fix", "outcome": {"return": 7}, "prediction": "refuted"}])
            both = results.judge(CASE).lines
        self.assertIn(f"No judgment covers every result for {silent}, and a push asks.", "\n".join(told))
        self.assertIn(f"No judgment covers every result for q6 {silent}, and a push asks.", "\n".join(both))

    def test_a_python_cache_beside_the_adapter_is_no_input(self):
        for name in ("run.py", "__pycache__/run.cpython-314.pyc"):
            self.write(f"public/adapter/{name}", {})
        self.assertEqual(judged.of_asset(self.root, {"route": {"asset": CASE + "/public"}}), [CASE + "/public/adapter/run.py"])

    def test_a_held_case_and_duplicate_answers_are_never_marked(self):
        short = judgment("own-setup")
        self.write(judged.FILE, {"schema": judged.SCHEMA, "results": [short, judgment("wrong-prediction")]})
        path = self.root / CASE / judged.FILE
        original = path.read_bytes()
        with self.assertRaisesRegex(ValueError, "more than one"):
            self.judge()
        self.assertIn("more than one", judged.recorded(self.root)[CASE][0])
        with mock.patch.object(held_results, "holds", return_value=[{"id": "H1", "case": CASE, "state": held_results.WAITS}]):
            with self.assertRaisesRegex(ValueError, "H1") as no:
                self.judge()
            self.assertNotIn(CASE, str(no.exception))
        self.assertEqual(path.read_bytes(), original)

    def test_only_the_matching_job_supplies_a_test_date_and_the_saved_stamp_matches_the_preview(self):
        self.write("runs/new/release.json", release("same", of="other"))
        self.write(judged.FILE, {"schema": judged.SCHEMA, "by": "earlier", "on": "2026-12-14",
                                "results": [judgment("own-setup"), {"claim": "q99", "sameAs": "q6"}]})
        answer = self.judge()
        record, = answer["records"]
        saved = json.loads((self.root / CASE / judged.FILE).read_bytes())
        self.assertEqual((record["assessor"], record["date"]), (saved["by"], saved["on"]))
        self.assertEqual(record["lastTested"], "2026-12-05")
        self.assertEqual(answer["newest"]["q6"][0], "not-run")
        self.assertNotIn("seen", saved["results"][1])
        # The file's stamp cannot speak for an answer added since the last check.
        saved["results"][0].pop("seen")
        self.write(judged.FILE, saved)
        self.assertIn("factory result judge", judged.recorded(self.root)[CASE][0])
        self.assertFalse((self.root / judged.confirmation.DECISIONS).exists())

    def test_no_job_runs_before_a_predicted_defect_has_its_three_answers(self):
        with mock.patch.object(held_results, "holds", return_value=[]):
            with self.assertRaises(project_pr.Problem) as why:
                project_evidence.check_answers(self.root, CASE, {"claims": self.claims})
            self.assertEqual([line.split(": ")[1].strip('"')[:7] for line in str(why.exception).splitlines()], ["Could s", "promise", "notice"])
            self.claims[0].update(promise="none: the page says nothing about it", notice=NOTICE, attack=NO)
            project_evidence.check_answers(self.root, CASE, {"claims": self.claims})


if __name__ == "__main__":
    unittest.main()
