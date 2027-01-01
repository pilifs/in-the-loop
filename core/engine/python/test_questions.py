"""Catalog operations over small checked histories. No project or installed binary needed."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from itl_inference import Ledger, case_id, encode, pin
from itl_questions import (QuestionIndex, breakdown, case_examples, case_groups, case_readings, case_targets, challenge, check_examples,
                           compare_frequency, compare_inputs, compare_patterns, crossed, evaluate, field_values, preview_pair,
                           record_fields, template, validate)


TRACE = dict(schema="itl-question/v1", title="Inputs?", operation="trace")
OVERVIEW = dict(TRACE, operation="overview")
STUDY = dict(schema="itl-inference-study/v1", title="Changed?", operation="patterns",
             question=dict(kind="reading", by=["key"], arm="condition",
                           arms=["z", "a", "repeat"], measure="answer"),
             measures=["answer", "score"], compare=[["z", "repeat"], ["z", "a"]],
             examples=["two", "one"])


FREQUENCY = dict(schema="itl-frequency/v1", operation="frequency", title="Expected?", input="default",
                 question=dict(kind="reading", by=["key"], where=dict(active=True), measure="value"),
                 expected=[False], assumptions="One response per task.", examples=[])


class Questions(unittest.TestCase):
    def test_case_groups_preserve_typed_values_reasons_and_each_rosters_order(self):
        h = Ledger()
        for key, value in (("b", [False]), ("zero", [0]), ("a", [False]), ("gap", None), ("new", "[0]")):
            h.add(key, "reading", "file", facts=dict(active=True, key=key, value=value))
        early = evaluate(h, dict(FREQUENCY, roster=["b", "zero", "gap", "a", "no record"]), {})
        later = evaluate(h, dict(FREQUENCY, expected=[[False]]), {})
        old = encode(early)
        table = case_groups(early, later)
        self.assertEqual(table["size"], 6)
        groups = table["groups"]
        self.assertEqual([g["ids"] for g in groups], [["b", "a"], ["zero"], ["gap"], ["no record"], ["new"]])
        self.assertEqual([g["number"] for g in groups], [1, 2, 3, 4, 5])
        self.assertEqual([r["state"] for r in groups[0]["readings"]], ["unexpected", "expected"])
        self.assertEqual([encode(g["readings"][0]["value"]) for g in groups[:2]], [b"[false]", b"[0]"])
        self.assertEqual(groups[2]["readings"][0], dict(state="unresolved", reason="unavailable"))
        self.assertEqual(groups[3]["readings"], [dict(state="unresolved", reason="no matching record"), None])
        self.assertEqual(groups[4]["readings"], [None, dict(state="unexpected", value="[0]")])
        groups[0]["readings"][0]["value"].clear()
        self.assertEqual(encode(early), old)
        with self.assertRaisesRegex(ValueError, "different case keys"):
            case_groups(early, dict(later, selection=dict(later["selection"], by="observation")))
        with self.assertRaisesRegex(ValueError, "with cases"):
            case_groups(evaluate(h, OVERVIEW, {}))

    def test_case_groups_keep_joint_pair_states_and_explain_only_eligible_gaps(self):
        h = Ledger()
        for i, (key, arm) in enumerate((("one", "z"), ("one", "a"), ("one", "a"),
                                        ("two", "z"), ("two", "repeat"), ("skip", "z"))):
            h.add(str(i), "reading", "sheet", facts=dict(key=key, condition=arm, keep=key != "skip",
                                                          answer=[arm], score=1))
        h.add("late", "reading", "sheet", facts=dict(key="two", condition="a"), gaps=dict(answer="timeout"))
        spec = dict(STUDY, roster=["two", "skip", "one", "missing"], schema="itl-inference-study/v2",
                    question=dict(STUDY["question"], where={}), assumptions="Require first.", when={"z": {"keep": True}})
        a = evaluate(h, spec, {})
        b = evaluate(h, STUDY, {"measure": "score"})
        table = case_groups(a, b)
        self.assertEqual(table["size"], 4)
        two, skip, one, missing = [g["readings"] for g in table["groups"]]
        self.assertEqual(two[0], dict(pairs=[["z", "repeat", "changed"], ["z", "a", "unresolved"]],
                                      problems={"a": dict(state="gap", reason="timeout")}))
        self.assertEqual(two[1]["pairs"][0], ["z", "repeat", "same"])
        self.assertEqual(skip[0], {"eligibility": "excluded"})
        self.assertEqual(one[0]["problems"], {"repeat": dict(state="absent"), "a": dict(state="duplicate")})
        self.assertEqual(missing, [{"eligibility": "unknown"}, None])
        self.assertNotIn("timeout", str(two[1]))
        self.assertEqual(case_groups(a)["groups"][0]["readings"], [two[0]])

    def test_cited_cases_reuse_both_scans_and_keep_the_default_preview_boundary(self):
        h = Ledger()
        for key, view in [("full", "complete"), ("short", "prefix")]:
            for arm in ("z", "a"):
                h.add(key + arm, "reading", "sheet", facts=dict(key=key, condition=arm, choice="yes",
                                                              choice_view=view, score=arm))
        spec = dict(STUDY, question=dict(STUDY["question"], measure="choice"), measures=["choice", "score"])
        with patch.object(h, "pattern_readings", wraps=h.pattern_readings) as scan:
            detail = case_readings(h, spec, {"measure": "score"}, ["short", "full"])
        self.assertEqual(scan.call_count, 2)  # each measure qualifies choice differently
        self.assertEqual(list(detail["readings"]), ["short", "full"])
        short, full = detail["readings"].values()
        self.assertEqual(short["default"]["pairs"][1]["state"], "unresolved")
        self.assertEqual(full["default"]["pairs"][1]["state"], "same")
        self.assertEqual(short["default"]["case"]["a"][0]["gap"], "text limited for display")
        self.assertNotIn("yes", json.dumps(short))
        self.assertEqual(short["pairs"][1]["state"], "changed")
        self.assertEqual(detail["settings"]["question"]["measure"], "score")
        self.assertEqual(spec["question"]["measure"], "choice")
        with self.assertRaisesRegex(ValueError, "outside the roster"):
            case_readings(h, spec, {}, ["full", "absent"])

    def test_same_record_comparison_retains_both_missing_sides_and_whole_choice_limits(self):
        h = Ledger()
        for key, left, right in (("both", [False], [False]), ("change", [0], [False]),
                                 ("no", False, False), ("absent", None, None)):
            h.add(key, "reading", "sheet", facts=dict(active=True, value=left, choice=right, choice_view="complete"))
        h.add("two", "reading", "sheet", facts=dict(active=True), gaps=dict(value="blank", choice="no review"))
        h.add("cut", "reading", "sheet", facts=dict(active=True, value="ok", choice="clipped", choice_view="prefix"))
        h.add("hidden", "reading", "sheet", mode="opaque",
              facts=dict(active=True, value=0, choice=0, choice_view="complete"))
        h.add("missing", "reading", "sheet", mode="gap", facts=dict(active=True), gaps=dict(value="lost"))
        h.add("exclude", "reading", "sheet", facts=dict(active=False))
        h.add("unknown", "reading", "sheet", gaps=dict(active="not recorded"))
        q = dict(FREQUENCY["question"], by="observation", same_as="choice")
        spec = dict(FREQUENCY, schema="itl-frequency/v2", question=q, expected=[True])
        with patch.object(Ledger, "__getitem__", side_effect=AssertionError):
            answer = evaluate(h, spec, {})
        self.assertEqual(answer["counts"], dict(expected=2, unexpected=1, unresolved=5))
        self.assertEqual(answer["unexpected_ids"], ["change"])
        self.assertEqual(answer["excluded"], ["exclude"])
        self.assertEqual(answer["unknown"], {"unknown": {"active": "not recorded"}})
        self.assertNotIn("clipped", str(answer))
        self.assertNotIn("linked", answer)
        self.assertEqual(case_targets(answer, "change"), ["change"])
        records = {k: c["records"][0] for k, c in answer["cases"].items()}
        self.assertEqual(records["cut"]["values"], dict(value="ok"))
        self.assertEqual(records["cut"]["gaps"], dict(choice="text limited for display"))
        self.assertEqual(records["two"]["gaps"], dict(value="blank", choice="no review"))
        self.assertEqual(records["absent"]["gaps"], dict(value="unavailable", choice="unavailable"))
        self.assertEqual(records["missing"]["gaps"]["value"], "lost")
        self.assertEqual(records["hidden"]["values"], {})
        self.assertIn("opaque record", records["hidden"]["gap"])
        reverse = dict(spec, question=dict(q, measure="choice", same_as="value"))
        self.assertEqual(evaluate(h, reverse, {})["unresolved_ids"], answer["unresolved_ids"])
        self.assertEqual(h["cut"]["facts"]["choice"], "clipped")
        for edit in (dict(same_as="value"), dict(same_as=None), dict(same_as=""),
                     dict(by=["choice"]), dict(where={"choice": "yes"}), dict(repeats="all", by=["key"]),
                     dict(matches=dict(relation="references", label="other", field="value"))):
            with self.assertRaises(ValueError):
                validate(dict(spec, question=dict(q, **edit)))
        for edit in (dict(expected=[1]), dict(schema="itl-frequency/v1")):
            with self.assertRaises(ValueError):
                validate(dict(spec, **edit))

    def test_same_record_corrections_can_change_both_fields_without_changing_agreement(self):
        def observed(a, b):
            h = Ledger()
            for key, left, right in (("one", a, b), ("two", False, a), ("three", True, b)):
                h.add(key, "reading", "sheet", facts=dict(key=key, active=True, value=left, review=right, prior=True))
            return h

        q = dict(FREQUENCY["question"], same_as="review")
        spec = dict(FREQUENCY, schema="itl-frequency/v2", question=q, expected=[True])
        first, later = observed(False, False), observed(True, True)
        a, b = (evaluate(ledger, spec, {}) for ledger in (first, later))
        delta = compare_frequency(a, b)
        self.assertEqual(delta["changed"], ["three", "two"])
        self.assertIn("one", delta["details"])
        self.assertEqual(delta["citation_only"], [])
        altered = dict(spec, question=dict(q, same_as="prior"))
        self.assertFalse(challenge(first, spec, {}, altered)["comparison"]["same"]["same_as"])
        cross = crossed((first, spec, {}), (later, altered, {}), case="one")
        self.assertEqual([cell["case"]["value"] for cell in cross["cells"]], [True, False, True, True])
        with patch.object(first, "readings", wraps=first.readings) as read:
            opposite = challenge(first, spec, {}, dict(spec, expected=[False]))
            self.assertEqual(read.call_count, 1)
        self.assertEqual(opposite["comparison"]["cleared"], ["three"])
        examples = case_examples(first, spec, ["one"])
        examples["cases"]["one"]["records"][0]["values"]["review"] = 0
        self.assertEqual(check_examples(first, spec, examples)[0]["status"], "mismatch")
        first.add("again", "reading", "sheet", facts=dict(key="one", active=True, value=False, review=False))
        self.assertEqual(evaluate(first, spec, {})["cases"]["one"]["reason"], "multiple matching records")

    def test_record_fields_keep_link_positions_and_restrict_choice_previews(self):
        h = Ledger()
        h.add("a", "source", "sheet:12", facts=dict(text="parent body"))
        links = [["uses", "a", "first"], ["references", "a", "note"], ["uses", "a", "first"]]
        h.add("b", "decision", "rule", mode="derived", links=links, gaps={"why": "unreported"},
              facts=dict(choice_view="prefix", choice="clipped", count=0))
        with patch.object(Ledger, "rows", side_effect=AssertionError):
            detail = record_fields(h, "b")
        self.assertEqual(detail["sources"], {"a": dict(mode="external", kind="source", source="sheet:12")})
        self.assertEqual(detail["record"]["links"], links)
        self.assertEqual(detail["record"]["facts"], dict(choice_view="prefix", count=0))
        self.assertEqual(detail["record"]["gaps"], dict(why="unreported", choice="text limited for display"))
        self.assertEqual(h["b"]["facts"]["choice"], "clipped")
        with self.assertRaisesRegex(ValueError, "record ID"):
            record_fields(h, "not here")

    def test_repeat_conflict_survives_gaps_while_agreement_requires_all_values(self):
        h = Ledger()
        values = {"same": ["false", "false"], "different": [None, [0], [False], [0]],
                  "partial": [1, 1, None], "one": [True], "outside": [1, 2]}
        for key, observations in values.items():
            for i, value in enumerate(observations):
                h.add(key + str(i), "reading", "sheet", facts=dict(active=True, key=key, value=value))
        h.add("no", "reading", "sheet", facts=dict(active=False))
        h.add("unknown", "reading", "sheet", facts=dict(active=True))
        q = dict(FREQUENCY["question"], repeats="all")
        spec = dict(FREQUENCY, schema="itl-frequency/v2", question=q, expected=[True],
                    roster=["same", "different", "partial", "one", "absent"])
        a = evaluate(h, spec, {})
        self.assertEqual(a["counts"], dict(expected=1, unexpected=1, unresolved=3))
        self.assertEqual(a["unexpected_ids"], ["different"])
        self.assertEqual(a["repeats"], dict(measured=8, gaps=2, singletons=1,
                                           pairs=dict(same=3, changed=2, unresolved=5)))
        self.assertEqual(a["cases"]["different"]["repeats"]["first_change"], ["different1", "different2"])
        self.assertEqual([a["cases"][k]["reason"] for k in a["unresolved_ids"]],
                         ["missing repeated value", "only one matching record", "no matching record"])
        self.assertEqual(list(a["outside"]), ["outside"])
        self.assertEqual(a["excluded"], ["no"])
        self.assertEqual(a["unknown"], {"unknown": {"key": "unavailable"}})
        examples = case_examples(h, spec, ["different", "partial"])
        self.assertEqual([r["status"] for r in check_examples(h, spec, examples)], ["ok", "ok"])
        examples["cases"]["different"]["repeats"]["pairs"]["changed"] = 1
        self.assertEqual(check_examples(h, spec, examples)[0]["status"], "mismatch")
        plain = dict(spec, question=FREQUENCY["question"])
        with patch.object(h, "readings", wraps=h.readings) as read:
            delta = challenge(h, plain, {}, spec)["comparison"]
            self.assertEqual(read.call_count, 1)
        self.assertFalse(delta["same"]["repeats"])
        self.assertEqual(delta["gained"], ["same", "different"])
        self.assertEqual(delta["lost"], ["one"])
        for change in (dict(schema="itl-frequency/v1"), dict(expected=[1]), dict(question=dict(q, repeats=True)),
                       dict(question=dict(q, by="observation")),
                       dict(question=dict(q, matches=dict(relation="uses", label="a", field="key")))):
            with self.assertRaises(ValueError):
                validate(dict(spec, **change))

    def test_repeats_keep_partial_choices_as_gaps_and_clashing_context_unassigned(self):
        h = Ledger()
        for i, state in enumerate(("complete", "complete", "prefix", "unknown")):
            h.add(str(i), "reading", "sheet", facts=dict(key="run", team=True, choice_view=state,
                                                        choice="red" if i < 2 else "blue", trial=i))
        q = dict(kind="reading", measure="choice", by=["key", "team"], where={}, repeats="all")
        spec = dict(FREQUENCY, schema="itl-frequency/v2", question=q, context=["trial"], group_by=["trial"])
        key = case_id("run", True)
        before = evaluate(h, spec, {})
        self.assertEqual(before["unresolved_ids"], [key])
        self.assertEqual(before["breakdown"]["unassigned"], {key: "conflicting group values"})
        self.assertEqual(before["repeats"]["pairs"], dict(same=1, changed=0, unresolved=5))
        self.assertNotIn("blue", str(before))
        h.add("last", "reading", "sheet", facts=dict(key="run", team=True, choice_view="complete", choice="green"))
        after = evaluate(h, spec, {})
        self.assertEqual(after["counts"]["expected"], 1)
        self.assertEqual(compare_frequency(before, after)["gained"], [key])
        self.assertEqual(after["cases"][key]["repeats"]["first_change"], ["0", "last"])

    def test_upstream_starts_include_consulted_context_without_promoting_a_reference(self):
        h = Ledger()
        h.add("source", "original", "page")
        h.add("example", "sample", "line", facts=dict(mark=False), links=[("uses", "source", "basis")])
        for k, n in (("one", 1), ("two", 2)):
            h.add(k, "reading", "page", facts=dict(active=True, key=k, value=False),
                  links=[("references", "example", "other mark")] * n)
        match = dict(relation="references", label="other mark", field="mark")
        spec = dict(FREQUENCY, question=dict(FREQUENCY["question"], matches=match), expected=[True])
        answer = evaluate(h, spec, {})
        self.assertEqual(case_targets(answer, "absent"), [])
        self.assertEqual(case_targets(answer, "two"), ["two"])
        targets = case_targets(answer, "one")
        self.assertEqual(targets, ["one", "example"])
        paths = h.compare_upstream(h, targets)["before"]["nodes"]
        self.assertEqual(paths["source"]["toward"]["id"], "example")
        self.assertIsNone(paths["example"]["toward"])

    def test_input_scan_includes_read_context_and_discloses_only_requested_changes(self):
        a, b = Ledger(), Ledger()
        for h in (a, b):
            facts = dict(private="unused", mark=True)
            if h is a:
                facts.update(note=None, code=False)
            else:
                facts.update(code=0)
            h.add("source", "sample", "page", facts=facts, gaps={} if h is a else dict(note="unavailable"))
            for key, n in (("one", 1), ("ambiguous", 2)):
                h.add(key, "reading", "page", facts=dict(key=key, value=True, active=True),
                      links=[("references", "source", "check")] * n)
        match = dict(relation="references", label="check", field="mark")
        spec = dict(FREQUENCY, question=dict(FREQUENCY["question"], matches=match), expected=[True])
        left, right = [evaluate(h, spec, {}) for h in (a, b)]
        scan = compare_inputs(a, left, b, right)
        self.assertEqual(scan["changed"], {"one": dict(record="source", distance=0)})
        self.assertEqual(scan["unchanged"], ["ambiguous"])
        self.assertNotIn("values", compare_inputs(a, left, b, right, case="one"))
        delta = compare_inputs(a, left, b, right, case="one", values_for="source")
        self.assertNotIn("unused", str(delta))
        self.assertEqual(encode(delta["values"]), encode(dict(record="source",
            before=dict(facts=dict(note=None, code=False), gaps={}),
            after=dict(facts=dict(code=0), gaps=dict(note="unavailable")))))
        with self.assertRaisesRegex(ValueError, "reached on both"):
            compare_inputs(a, left, b, right, case="ambiguous", values_for="source")
        with self.assertRaisesRegex(ValueError, "revisions differ"):
            compare_inputs(a, right, b, left)

    def test_case_examples_compare_typed_classifications_and_missing_members_by_identity(self):
        h = Ledger()
        for key, value in [("yes", False), ("no", 0), ("extra", False)]:
            h.add(key, "reading", "page", facts=dict(key=key, active=True, value=value, origin="desk"))
        spec = dict(FREQUENCY, context=["origin"], group_by=["origin"], roster=["yes", "no", "gap"])
        examples = case_examples(h, spec, ["yes", "no", "gap"])
        self.assertNotIn("extra", json.dumps(examples))
        self.assertEqual(examples["cases"]["yes"]["group"], {"origin": "desk"})
        self.assertEqual(examples["cases"]["gap"]["reason"], "no matching record")
        readings = check_examples(h, dict(spec, title="Edited"), examples)
        self.assertEqual([r["status"] for r in readings], ["ok"] * 3)
        examples["cases"]["yes"]["value"] = 0
        results = check_examples(h, dict(spec, roster=["yes", "no"]), examples)
        self.assertEqual([r["status"] for r in results], ["mismatch", "ok", "mismatch"])
        self.assertIsNone(results[-1]["actual"])
        for cases in ([], ["yes", "yes"], ["missing"]):
            with self.assertRaises(ValueError):
                case_examples(h, spec, cases)
        for invalid in (dict(examples, cases={}), dict(examples, schema="future"),
                        dict(examples, view={"measure": "origin"}), dict(examples, path="elsewhere")):
            with self.assertRaises(ValueError):
                check_examples(h, spec, invalid)
        h.add("late", "note", "page")
        with self.assertRaisesRegex(ValueError, "inventory pin"):
            check_examples(h, spec, examples)

    def test_case_examples_include_ordered_membership_duplicates_and_unresolved_pairs(self):
        h = Ledger()
        for key, side in [("one", "z"), ("one", "a"), ("one", "a"), ("two", "a"), ("out", "z")]:
            h.add(str(len(h)), "reading", "page", facts=dict(key=key, condition=side, ok=key != "out", answer=True))
        spec = dict(STUDY, schema="itl-inference-study/v2", question=dict(STUDY["question"], where={}),
                    assumptions="Use z", when={"z": {"ok": True}})
        draft = case_examples(h, spec, ["two", "one", "out"])
        cases = draft["cases"]
        self.assertEqual([r["eligibility"] for r in cases.values()], ["unknown", "eligible", "excluded"])
        self.assertFalse(cases["two"]["pairs"] or cases["out"]["pairs"])
        self.assertEqual([r["id"] for r in cases["one"]["arms"]["a"]], ["1", "2"])
        self.assertEqual(cases["one"]["pairs"], [["z", "repeat", "unresolved"], ["z", "a", "unresolved"]])
        results = check_examples(h, dict(spec, compare=spec["compare"][::-1]), draft)
        self.assertEqual([r["case"] for r in results if r["status"] == "mismatch"], ["one"])

    def test_case_examples_use_only_the_explicit_support_view_and_recompute_after_rule_changes(self):
        from itl_support import Projection
        p = Projection()
        p.evidence("first", "line 1", "yes", origin="A")
        p.evidence("other", "line 2", "no", origin="B")
        p.case("vote", "plan", {"votes": ["first", "other"]})
        spec = dict(schema="itl-support/v1", operation="support", title="Who?", input="default", group="votes",
                    assumptions="Require agreement", examples=[], rule=dict(type="agreement", minimum=1))
        view = {"without_origin": ["B"]}
        draft = case_examples(p.ledger, spec, ["vote"], view=view)
        view["without_origin"].clear()
        self.assertEqual(draft["cases"]["vote"], dict(state="determined", value="yes", inputs=["first", "other"],
                                                      gaps={"other": "withheld"}))
        self.assertNotIn("line 2", json.dumps(draft))
        self.assertEqual(check_examples(p.ledger, spec, draft)[0]["status"], "ok")
        changed = dict(spec, rule=dict(spec["rule"], minimum=2))
        self.assertEqual(check_examples(p.ledger, changed, draft)[0]["status"], "mismatch")
        self.assertEqual(evaluate(p.ledger, spec, {})["cases"]["vote"]["reason"], "conflicting observations")
        for invalid in ({"withdraw_each": True}, {"without": []}, {"without": ["absent"]}, {"without": ["other"],
                        "without_origin": ["A"]}):
            with self.assertRaises(ValueError):
                check_examples(p.ledger, spec, dict(draft, view=invalid))

    def test_record_lookup_separates_context_dependencies_and_case_classification(self):
        h = Ledger()
        h.add("start", "input", "schedule")
        h.add("step", "process", "page", links=[("from", "start", "context")])
        for key, case, arm, relation, parent in [
                ("only", "c", "z", "references", "start"),
                ("seen", "a", "z", "uses", "step"),
                ("again", "a", "z", "uses", "step"),
                ("other", "a", "a", "uses", "only"),
                ("ambiguous", "b", "repeat", "uses", "start")]:
            h.add(key, "reading", "page", facts=dict(key=case, condition=arm, active=True, value=0, answer=False),
                  links=[(relation, parent, "first"), (relation, parent, "second")])
        idx = QuestionIndex(h)
        spec = dict(FREQUENCY, roster=["c", "a", "missing"])
        with patch.object(Ledger, "readings", autospec=True, side_effect=Ledger.readings) as scan:
            idx.add("one", spec)
            idx.add("two", dict(spec, expected=[0]))
            self.assertEqual(scan.call_count, 1)
        idx.add("pairs", dict(STUDY, routes=dict(source="start", exclude_labels=["context"])))
        report = idx.lookup("start")
        self.assertEqual(report["occurrences"], 5)
        self.assertEqual(list(report["routes"]["targets"]), ["only", "seen", "again", "ambiguous"])
        one, two, pairs = report["studies"].values()
        self.assertEqual([(hit["case"], hit["state"], hit["direct"], hit["path"]) for hit in one["matches"]],
                         [("c", "unexpected", True, "unreached"), ("a", "unresolved", False, "reached"),
                          ("a", "unresolved", False, "reached")])
        self.assertEqual(two["matches"][0]["state"], "expected")
        self.assertEqual(one["counts"], dict(unexpected=1, expected=0, unresolved=2))
        self.assertEqual(pairs["matches"][1]["occurrences"], 2)
        self.assertEqual(pairs["matches"][1]["declared_path"], "unreached")
        self.assertEqual(pairs["matches"][1]["pairs"][1]["state"], "unresolved")
        self.assertEqual(pairs["matches"][-1]["arm"], "repeat")
        self.assertEqual(idx.lookup("other")["studies"]["two"]["matches"][0]["path"], "source")
        one["matches"][0]["record"]["value"] = "changed"
        self.assertEqual(idx.lookup("start")["studies"]["one"]["matches"][0]["record"]["value"], 0)
        with self.assertRaisesRegex(ValueError, "distinct question"):
            idx.add("one", spec)
        h.add("next", "input", "later")
        with self.assertRaisesRegex(ValueError, "rebuild"):
            idx.lookup("start")

    def test_lookup_finds_unrecorded_requirements_without_manufacturing_a_link_or_loss(self):
        from itl_support import Projection
        p = Projection()
        p.ledger.add("raw", "scan", "original")
        p.ledger.add("x", "evidence", "first", facts=dict(value="A"), mode="derived",
                     links=[("from", "raw", "transcription")])
        p.evidence("y", "second", "B", origin="hall")
        p.evidence("gap", "third", gap="illegible")
        p.case("case", "plan", dict(votes=["x", "y", "missing", "gap"], other=["y"]))
        spec = dict(schema="itl-support/v1", operation="support", title="Accepted?", input="default",
                    rule=dict(type="agreement", minimum=1), group="votes", examples=[], assumptions="One origin")
        idx = QuestionIndex(p.ledger)
        idx.add("votes", spec)
        idx.add("other", dict(spec, group="other"))
        upstream = idx.lookup("raw")["studies"]
        self.assertEqual(upstream["votes"]["dependencies"], [dict(id="x", role="evidence", cases=["case"])])
        self.assertFalse(upstream["votes"]["matches"] or upstream["other"]["dependencies"])
        absent = idx.lookup("missing")
        self.assertEqual((absent["present"], absent["occurrences"]), (False, 0))
        self.assertEqual(absent["studies"]["votes"]["matches"][0]["gap"], "absent")
        self.assertNotIn("without", absent["studies"]["votes"]["matches"][0])
        self.assertEqual(idx.lookup("gap")["studies"]["votes"]["matches"][0]["gap"], "illegible")
        self.assertEqual(idx.lookup("case")["studies"]["other"]["matches"][0]["before"]["value"], "B")
        users = idx.lookup("x")["studies"]
        self.assertEqual(users["votes"]["matches"][0]["change"], "gained")
        self.assertEqual(users["other"]["matches"], [])
        self.assertEqual(idx.lookup("y")["occurrences"], 2)
        with self.assertRaisesRegex(ValueError, "unknown observation"):
            idx.lookup("typo")

    def test_lookup_shares_a_withdrawal_view_without_turning_hidden_ids_into_fresh_losses(self):
        from itl_support import Projection, Study
        p = Projection()
        p.ledger.add("raw", "scan", "original")
        p.ledger.add("x", "evidence", "first", facts=dict(value="hidden mark", origin="archive"), mode="derived",
                     links=[("from", "raw", "transcription")])
        p.evidence("y", "second", "B", origin="hall")
        p.case("question", "plan", {"votes": ["x", "y"]})
        spec = dict(schema="itl-support/v1", operation="support", title="Accepted?", input="default",
                    rule=dict(type="agreement", minimum=1), group="votes", examples=[], assumptions="One origin")
        reader = Study(p.ledger, spec)
        args = dict(without_origin=["archive"], withdraw_each=True)
        expected = reader.answer(**args)
        idx = QuestionIndex(p.ledger)
        idx.add("recorded", spec)
        idx.add("trial", spec, args)
        args["without_origin"].clear()
        with patch.object(Study, "_resolve_view", side_effect=AssertionError):
            report = idx.lookup("x")
            self.assertNotIn("evidence", report)
            self.assertTrue(idx.lookup("raw")["studies"]["trial"]["dependencies"][0]["withheld"])
            trial = report["studies"]["trial"]
            self.assertTrue(trial["withheld"])
            self.assertEqual(trial["withheld_origins"], ["archive"])
            self.assertEqual(trial["view_sha256"], expected["view_sha256"])
            self.assertEqual(trial["matches"][0]["gap"], "withheld")
            self.assertNotIn("change", trial["matches"][0])
            self.assertEqual(report["studies"]["recorded"]["matches"][0]["change"], "gained")
            hit, = idx.lookup("y")["studies"]["trial"]["matches"]
        self.assertEqual(hit["change"], "lost")
        self.assertEqual(hit["view_sha256"], expected["impact"]["trials"][0]["view_sha256"])
        self.assertEqual(hit, reader.uses("y", without=["x"])[0])
        for bad in (dict(without=["missing"]), dict(withdraw_each=1), dict(measure="y")):
            with self.assertRaises(ValueError):
                idx.add("bad", spec, bad)

    def test_lookup_uses_invocation_groups_and_measures_for_the_same_record(self):
        h = Ledger()
        h.add("x", "reading", "page 1", facts=dict(key="a", condition="z", answer=True, score=0, active=True, value=0))
        h.add("y", "reading", "page 2", facts=dict(key="a", condition="a", answer=False, score=0, active=False))
        idx = QuestionIndex(h)
        idx.add("score", STUDY, dict(measure="score", source="x"))
        spec = dict(FREQUENCY, context=["score", "answer", "absent"], group_by=["answer"])
        idx.add("group", spec, dict(group_by=["score", "answer"]))
        idx.add("missing", spec, dict(group_by=["absent"]))
        score, grouped, gap = idx.lookup("x")["studies"].values()
        self.assertEqual(score["measure"], "score")
        self.assertEqual(score["matches"][0]["pairs"][1]["state"], "same")
        self.assertEqual(score["matches"][0]["declared_path"], "source")
        self.assertEqual(grouped["group_by"], ["score", "answer"])
        self.assertEqual(grouped["matches"][0]["group"], [0, True])
        grouped["matches"][0]["group"].clear()
        self.assertEqual(idx.lookup("x")["studies"]["group"]["matches"][0]["group"], [0, True])
        self.assertIsNone(gap["matches"][0]["group"])
        self.assertIn("absent", gap["matches"][0]["unassigned"])

    def test_same_origin_and_group_reuse_observations_before_each_rule_qualifies_them(self):
        from itl_support import Projection
        p = Projection()
        p.evidence("one", "first", "Y", origin="outside")
        p.evidence("two", "second", "abstain", origin="inside")
        p.evidence("three", "third", "N", origin="outside")
        p.case("case", "plan", dict(votes=["one", "two"], other=["two", "three"]))
        h = p.ledger
        vote = dict(schema="itl-support/v1", operation="support", title="Won?", input="default",
                    rule=dict(type="threshold", choices=["Y", "N"], outcomes=["pass", "fail"], minimum=1),
                    group="votes", examples=[], assumptions="One yes")
        view = dict(without_origin=["outside"])
        census = dict(vote, rule=dict(type="agreement", minimum=1))
        with patch.object(Ledger, "watch_requirements", autospec=True, side_effect=Ledger.watch_requirements) as scan:
            report = challenge(h, vote, view, census)
        self.assertEqual(scan.call_count, 1)
        self.assertEqual(report["original"]["gap_sources"], {"two": "second"})
        self.assertEqual(report["proposal"]["cases"]["case"]["value"], "abstain")
        self.assertIn("reminder", report["edits"])
        self.assertEqual(challenge(h, census, view, vote)["proposal"], report["original"])
        stricter = dict(vote, rule=dict(vote["rule"], minimum=2), assumptions="Two yes votes")
        self.assertIn("outcome labels", challenge(h, vote, view, stricter)["edits"]["reminder"])
        renamed = dict(stricter, rule=dict(stricter["rule"], outcomes=["both", "fewer"]))
        self.assertNotIn("reminder", challenge(h, vote, view, renamed)["edits"])
        other = dict(census, group="other")
        report = challenge(h, vote, view, other)
        self.assertEqual(report["proposal"]["view"], report["original"]["view"])
        self.assertEqual(report["proposal"]["cases"]["case"]["gaps"], {"three": "withheld"})
        alt = dict(without_origin=["inside"])
        with patch.object(Ledger, "watch_requirements", autospec=True, side_effect=Ledger.watch_requirements) as scan:
            study = crossed((h, vote, view), (h, census, alt), case="case")
        self.assertEqual(scan.call_count, 1)
        for cell, (args, spec) in zip(study["cells"], ((view, vote), (view, census), (alt, vote), (alt, census))):
            direct = evaluate(h, spec, args)
            self.assertEqual(cell["case"], direct["cases"]["case"])
            self.assertEqual(cell["result_sha256"], pin(encode(direct)))

    def test_challenge_classifies_typed_outcomes_on_one_checked_view(self):
        h = Ledger()
        for key, value in (("a", False), ("b", 0), ("c", {"seen": True})):
            h.add(key, "reading", "notes", facts=dict(key=key, active=True, value=value))
        spec = dict(FREQUENCY, roster=["a", "b", "c", "absent"])
        edited = template(spec, {})
        edited["expected"] = [0, {"seen": 1}]
        edited["roster"].remove("b")
        report = challenge(h, spec, {}, edited)
        self.assertEqual(report["original"], evaluate(h, spec, {}))
        self.assertEqual(report["proposal"], evaluate(h, edited, {}))
        delta = report["comparison"]
        self.assertEqual(delta["flagged"], ["a"])
        self.assertEqual(delta["removed"], ["b"])
        self.assertEqual(delta["changed"], [])
        self.assertEqual(report["proposal"]["unexpected_ids"], ["a", "c"])
        report["proposal"]["cases"]["c"]["records"][0]["value"]["seen"] = False
        self.assertEqual(report["original"], evaluate(h, spec, {}))
        with self.assertRaisesRegex(ValueError, "same kind"):
            challenge(h, spec, {}, STUDY)

    def test_challenge_reuses_the_withdrawal_and_recomputes_eligibility(self):
        from itl_support import Projection
        projection = Projection()
        projection.evidence("left", "line 1", "yes")
        projection.evidence("right", "line 2", "yes")
        projection.evidence("chair", "line 3", "no")
        projection.case("one", "ballot", dict(votes=["left", "right", "chair"]))
        h = projection.ledger
        all_votes = dict(schema="itl-support/v1", operation="support", title="Complete?", input="default",
                         group="votes", rule=dict(type="all"), examples=[], assumptions="Need all votes.")
        args = dict(without=["chair"])
        winner = template(all_votes, args)
        self.assertEqual(winner, all_votes)
        winner.update(title="Who won?", assumptions="Two votes in favor are enough.")
        unchanged = challenge(h, all_votes, args, winner)
        self.assertEqual(unchanged["edits"]["fields"], ["assumptions", "title"])
        self.assertEqual(unchanged["edits"]["calculation_fields"], [])
        self.assertIn("only checks completeness", unchanged["edits"]["notice"])
        self.assertEqual(unchanged["proposal"]["cases"]["one"]["state"], "incomplete")
        winner.update(rule=dict(type="threshold", choices=["for", "against"], minimum=2, outcomes=["pass", "fail"]))
        unknown = challenge(h, all_votes, args, winner)
        self.assertEqual(unknown["proposal"]["cases"]["one"]["state"], "unresolved")
        self.assertEqual(unknown["edits"]["unrecognized"],
                         dict(id="left", case="one", source="line 1", value="yes"))
        winner.update(rule=dict(type="threshold", choices=["yes", "no"], minimum=2, outcomes=["pass", "fail"]))
        study = challenge(h, all_votes, args, winner)
        self.assertNotIn("notice", study["edits"])
        self.assertEqual(study["comparison"]["gained"], ["one"])
        self.assertEqual(study["proposal"]["cases"]["one"]["value"], "pass")
        self.assertEqual(study["proposal"]["view_sha256"], study["original"]["view_sha256"])
        self.assertNotIn("chair", study["proposal"]["citations"])
        self.assertEqual(evaluate(h, all_votes, {})["counts"], {"covered": 1})
        sweep = challenge(h, all_votes, dict(withdraw_each=True), winner)
        self.assertEqual([r["lost_all"] for r in sweep["comparison"]["impact"]["trials"]], [["one"], ["one"], []])

    def test_crossed_frequency_keeps_partial_membership_and_typed_values(self):
        def ledger(later):
            h = Ledger()
            for key, active, value in (("a", True, 0 if later else False), ("b", False, 0),
                                       ("c", later, 0), ("d", not later, False)):
                h.add(key, "reading", "run", facts=dict(key=key, active=active, value=value))
            return h

        a, b = ledger(False), ledger(True)
        first = dict(FREQUENCY, expected=[0, False])
        second = dict(FREQUENCY, roster=["a", "c", "missing"], expected=[0])
        result = crossed((a, first, {}), (b, second, {}), case="c")
        table, = result["tables"]
        self.assertEqual(table["masked"], ["a"])
        self.assertEqual(table["partial"], ["d", "c", "missing"])
        self.assertEqual(table["by_question"], [["a"], []])
        self.assertEqual(table["by_evidence"], [[], ["a", "c"]])
        self.assertEqual(result["value_changes"], [["a"], ["a"]])
        self.assertEqual([x["case"] and x["case"]["state"] for x in result["cells"]],
                         [None, "unresolved", "expected", "expected"])
        self.assertEqual(table["counts"][1], {"unresolved": 2, "unexpected": 1})
        self.assertEqual(table["patterns"][0]["states"], ["expected", "unexpected", "expected", "expected"])
        for x, (h, spec) in zip(result["cells"], ((a, first), (a, second), (b, first), (b, second))):
            self.assertEqual(x["result_sha256"], pin(encode(evaluate(h, spec, {}))))
            self.assertEqual(x["revision"], h.revision)
        with self.assertRaisesRegex(ValueError, "case keys"):
            crossed((a, first, {}), (b, dict(second, question=dict(second["question"], by=["other"])), {}))
        # Only the right question on left evidence finds b. Neither saved roster needs to mention it.
        other = dict(first, question=dict(first["question"], where={"active": False}))
        b = Ledger()
        b.add("f", "reading", "run", facts=dict(key="f", active=True, value=0))
        b.add("g", "reading", "run", facts=dict(key="g", active=False, value=0))
        study = crossed((a, first, {}), (b, other, {}), case="b")
        self.assertEqual([bool(x["case"]) for x in study["cells"]], [False, True, False, False])
        self.assertIn("b", study["tables"][0]["partial"])

    def test_crossed_study_holds_measure_and_routes_with_the_question(self):
        def sample(later):
            h = Ledger()
            h.add("root", "file", "input")
            h.add("gate", "rule", "check", links=[("uses", "root", "source")])
            for arm in ("a", "z"):
                changed = arm == "a" and later
                h.add(arm, "reading", "new" if later else "old", links=[
                    ("from", "root" if changed else "gate", "read")],
                    facts=dict(key="one", condition=arm, answer=int(changed), score=[False if later else 0]))
            return h

        first, second = sample(False), sample(True)
        spec = dict(STUDY, compare=[["z", "a"], ["repeat", "z"]])
        left = (first, STUDY, dict(source="root", via="gate"))
        right = (second, spec, dict(measure="score", source="root"))
        study = crossed(left, right, case="one")
        self.assertEqual(study["unpaired"], [[["z", "repeat"]], [["repeat", "z"]]])
        table, = study["tables"]
        self.assertEqual(table["pair"], ["z", "a"])
        self.assertEqual(table["masked"], ["one"])
        self.assertEqual(table["patterns"][0]["states"], ["same", "same", "changed", "same"])
        self.assertEqual(study["value_changes"], [["one"], ["one"]])
        self.assertEqual(study["routes"]["by_evidence"][0]["reclassified"], {"a": ["through_only", "bypass_only"]})
        self.assertEqual(study["routes"]["by_evidence"][1]["witness_changed"], {"a": ["bypass"]})
        self.assertEqual(study["cells"][1]["sources"], {"a": "old", "z": "old"})
        self.assertEqual(study["cells"][2]["paths"]["records"][1]["state"], "bypass_only")
        with self.assertRaisesRegex(ValueError, "no shared ordered pair"):
            crossed(left, (second, dict(spec, compare=[["a", "z"]]), {}))
        first.add("new", "file", "after")
        with self.assertRaisesRegex(ValueError, "left question on right evidence.*unknown route source new"):
            crossed((first, STUDY, dict(source="new")), right)

    def test_crossed_thresholds_match_tests_independently_of_labels_and_roster_edits(self):
        from itl_support import Projection
        original = Projection()
        for k, value in (("a", "yes"), ("b", "no"), ("c", "no")):
            original.evidence(k, "source " + k, value)
        original.case("only early", "plan", dict(votes=["a"]))
        original.case("contest", "plan", dict(votes=["a", "b", "c"]))
        later = Projection()
        for k, value in (("a", "yes"), ("b", "no"), ("c", "no")):
            later.evidence(k, "source " + k, value)
        later.case("contest", "plan", dict(votes=["a", "b", "c"]))
        later.case("only late", "plan", dict(votes=["a", "b"]))
        rule = dict(type="threshold", minimum=2, choices=["yes", "no"], outcomes=["A", "B"])
        spec = dict(schema="itl-support/v1", operation="support", title="Vote?", input="default", examples=[],
                    group="votes", rule=rule, assumptions="Majority")
        strict = dict(spec, rule=dict(rule, minimum=3, outcomes=["met", "below"]))
        left, right = (original.ledger, spec, {}), (later.ledger, strict, {"without": ["b"]})
        result = crossed(left, right, case="contest")
        self.assertEqual(result["tables"][0]["masked"], [])
        self.assertEqual(result["thresholds"]["masked"], ["contest"])
        before, after = result["thresholds"]["by_question"]
        self.assertEqual(before["same_result_new_label"], ["only early", "contest"])
        self.assertEqual(after["determined_only_right"], ["contest", "only late"])
        self.assertEqual(after["determined"], 0)
        self.assertEqual([c["threshold"]["met"] for c in result["cells"]], [False, False, None, False])
        self.assertEqual(result["cells"][2]["threshold"], dict(choice="yes", minimum=2, lower=1, upper=2, met=None))
        self.assertNotIn("b", result["cells"][3]["citations"])
        other = dict(spec, rule=dict(rule, choices=["no", "yes"]))
        self.assertIn("unavailable", crossed(left, (later.ledger, other, {}))["thresholds"])

    def test_crossed_support_keeps_withdrawals_out_of_both_rules(self):
        from itl_support import Projection
        p = Projection()
        p.evidence("one", "source1", [False], origin="first")
        p.evidence("two", "source2", [0], origin="second")
        p.evidence("gap", "source3", gap="faded")
        p.case("print", "plan", dict(year=["one", "two", "gap"], other=["two"]))
        spec = dict(schema="itl-support/v1", operation="support", title="Print?", input="default", examples=[],
                    group="year", rule=dict(type="agreement", minimum=1), assumptions="One source and no conflict")
        h = p.ledger
        left = (h, spec, dict(without=["one"]))
        right = (h, dict(spec, group="other"), dict(without=["two"]))
        study = crossed(left, right, case="print")
        cells = study["cells"]
        self.assertEqual([x["view"]["without"] for x in cells], [["one"], ["one"], ["two"], ["two"]])
        self.assertEqual(cells[0]["gap_sources"], {"gap": "source3"})
        self.assertEqual(cells[3]["citations"], {})
        self.assertEqual(cells[3]["case"]["gaps"], {"two": "withheld"})
        self.assertEqual(study["tables"][0]["by_evidence"], [["print"], ["print"]])
        self.assertEqual(crossed(left, right, case="print"), study)
        self.assertEqual(evaluate(h, spec, {})["cases"]["print"]["reason"], "conflicting observations")
        q = Projection()
        q.case("print", "plan", dict(year=["missing"]))
        with self.assertRaisesRegex(ValueError, "right question on left evidence.*missing group other"):
            crossed((q.ledger, spec, {}), right)
        with self.assertRaisesRegex(ValueError, "one view"):
            crossed((h, spec, {"withdraw_each": True}), right)

    def test_route_witness_changes_are_distinct_from_membership_and_value_changes(self):
        def study(later):
            h = Ledger()
            h.add("root", "input", "file")
            h.add("gate", "rule", "file", links=[("uses", "root", "rule")])
            h.add("copy", "step", "note", links=[("from", "root", "direct")])
            h.add("join", "step", "note", links=[("uses", "gate", "verified"),
                                                  ("uses", "root" if later else "copy", "sample")])
            for i in range(40):
                key = str(i)
                h.add(key, "reading", "late" if later else "early",
                      facts=dict(active=True, key=key, value=False, condition="z", answer="no"),
                      links=[("from", str(i-1) if i else "join", "result")])
            h.add("missing", "reading", "other", facts=dict(key="unknown"))
            return h

        args = dict(source="root", via="gate")
        h = study(False)
        earlier = evaluate(h, FREQUENCY, args)
        later = evaluate(study(True), FREQUENCY, args)
        delta = compare_frequency(earlier, later)
        self.assertEqual(delta["routes"]["witness_changed"], {str(i): ["bypass"] for i in range(40)})
        self.assertEqual(delta["routes"]["reclassified"], {})
        self.assertEqual(delta["citation_only"], [])
        self.assertFalse(delta["changed"])
        self.assertTrue(delta["same"]["routes"])
        self.assertEqual(len(earlier["routes"]["nodes"]), 44)
        spec = dict(FREQUENCY, routes=dict(args, exclude_labels=["rule"]), roster=["1", "never"])
        masked = evaluate(h, spec, {})
        self.assertEqual(masked["routes"]["targets"], {"1": "bypass_only"})
        self.assertEqual(masked["unresolved_ids"], ["never"])
        change = compare_frequency(earlier, masked)
        self.assertFalse(change["same"]["routes"])
        self.assertEqual(change["routes"]["reclassified"], {"1": ["both", "bypass_only"]})
        self.assertEqual(len(change["routes"]["removed"]), 39)
        self.assertIn("unavailable", compare_frequency(evaluate(h, FREQUENCY, {}), earlier)["routes"])
        for invalid in ({}, None, {"source": "a", "via": "a"}, {"source": "a", "exclude_labels": ["a", "a"]}):
            with self.assertRaises(ValueError):
                validate(dict(FREQUENCY, routes=invalid))
        with self.assertRaises(ValueError):
            evaluate(h, FREQUENCY, args, index=study(True).native())
        self.assertEqual(evaluate(h, FREQUENCY, args), earlier)

    def test_routes_are_per_record_preserving_gaps_and_abstention_for_ambiguous_slots(self):
        h = Ledger()
        h.add("source", "file", "raw")
        for key in ("first", "other", "limited"):
            h.add(key, "reading", "data", facts=dict(key="one", condition="a" if key == "limited" else "z",
                                                    choice="yes", choice_view="prefix" if key == "limited" else "complete"),
                  links=[("cites" if key == "other" else "from", "source", "response")])
        spec = dict(STUDY, measures=["choice"], question=dict(STUDY["question"], measure="choice"))
        plain = evaluate(h, spec, {})
        routed = evaluate(h, spec, {"source": "source"})
        self.assertEqual(routed["routes"]["targets"], dict(first="reached", other="unreached", limited="reached"))
        self.assertEqual(routed["cases"], plain["cases"])
        self.assertEqual(routed["pairs"][1]["unresolved"], 1)
        self.assertEqual(routed["cases"]["one"]["a"][0]["gap"], "text limited for display")
        delta = compare_patterns(routed, evaluate(h, spec, dict(source="other")), left_spec=spec, right_spec=spec)
        self.assertEqual(delta["routes"]["cases"], ["one"])
        self.assertEqual(delta["routes"]["reclassified"]["other"], ["unreached", "source"])

    def test_values_are_typed_and_filtered_with_preview_boundaries(self):
        h = Ledger()
        for i, value in enumerate([False, 0, 0.0, [0], [False], [0], None]):
            h.add(str(i), "vote", "sheet", facts=dict(team="A", seen=True, choice=value, choice_view="complete"))
        h.add("partial", "vote", "sheet", facts=dict(team="A", seen=True, choice="secret", choice_view="prefix"))
        h.add("missing", "vote", "sheet", facts=dict(team="A", seen=True))
        h.add("unknown", "vote", "sheet", facts=dict(team="A"))
        h.add("excluded", "vote", "sheet", facts=dict(seen=1))
        h.add("other", "different", "sheet", facts=dict(team="A", seen=True))
        table = field_values(h, "vote", "choice", where=dict(team="A", seen=True))
        self.assertEqual([table[k] for k in ("records", "selected", "excluded", "unknown", "gaps")], [11, 9, 1, 1, 3])
        self.assertEqual(table["first_gap"]["id"], "6")
        self.assertEqual(encode([v["value"] for v in table["values"]]), b'[false,0,0.0,[0],[false]]')
        self.assertEqual(table["values"][3], dict(value=[0], count=2, first="3"))
        self.assertNotIn(b"secret", encode(table))
        table["values"][3]["value"].append(1)
        self.assertEqual(h["3"]["facts"]["choice"], [0])
        self.assertEqual(field_values(h, "vote", "seen", where=dict(choice="secret"))["selected"], 0)
        with self.assertRaisesRegex(ValueError, "unknown kind"):
            field_values(h, "vote", "missing")
        with self.assertRaisesRegex(ValueError, "non-null"):
            field_values(h, "vote", "choice", where=dict(team=None))
        for field, where in (("choice", None), ("team", {"choice": False})):
            with self.assertRaisesRegex(ValueError, "unknown kind or field"):
                field_values(h, "different", field, where=where)

        def qualify(row):
            facts = row["facts"]
            facts["enabled"] = facts.pop("seen")
            facts["result"] = False
            row["gaps"]["note"] = "pending"
            return row

        counts = h.value_counts("different", "result", where={"enabled": True}, prepare=qualify)
        self.assertEqual(counts["values"], [dict(value=False, count=1, first="other")])
        self.assertEqual(h.value_counts("different", "note", prepare=qualify)["first_gap"]["reason"], "pending")
        with self.assertRaisesRegex(ValueError, "unknown kind or field"):
            h.value_counts("different", "seen", prepare=qualify)
        self.assertEqual(h["other"]["facts"], dict(team="A", seen=True))

    def test_ordered_composite_keys_keep_typed_membership_and_gaps_across_a_filter_change(self):
        h = Ledger()
        for i, (case, reader) in enumerate([("x/y", "z"), ("x", "y/z"), ("x", False), ("x", 0)]):
            for arm in ("z", "a"):
                facts = dict(key=case, reader=reader, answer=i if arm == "z" else 0, score=0,
                             condition=arm, active=False)
                h.add(f"{i}/{arm}", "reading", "sheet", facts=facts)
        h.add("duplicate", "reading", "sheet", facts=facts)
        h.add("other", "reading", "sheet", facts=dict(facts, active=0))
        h.add("out", "reading", "sheet", facts=dict(condition="else"))
        h.add("gap", "reading", "sheet", facts=dict(condition="z", key="x"), gaps=dict(reader="late"))
        cases = ['["x/y","z"]', '["x","y/z"]', '["x",false]', '["x",0]', '["new",true]']
        question = dict(STUDY["question"], by=["key", "reader"], where=dict(active=False), arms=["z", "a"])
        spec = dict(STUDY, schema="itl-inference-study/v2", assumptions="One reading per reviewer.",
                    question=question, compare=[["z", "a"]], examples=cases[:1], roster=cases)
        raw = {k: v for k, v in spec.items() if k != "roster"}
        self.assertEqual(preview_pair(h, raw), dict(cases=4, missing={"z": 0, "a": 0}, duplicates=1,
                                                    excluded=2, unknown=1))
        before_duplicate = h.excerpt([k for k in h.ids("reading") if k != "duplicate"])
        by_key = dict(raw, question=dict(question, by=["key"]), examples=[])
        self.assertEqual(preview_pair(before_duplicate, by_key)["distinct_fields"], ["reader"])
        answer = evaluate(h, spec, {})
        pair, = answer["pairs"]
        self.assertEqual(answer["roster"], cases)
        self.assertEqual(pair["same_ids"], cases[:1])
        self.assertEqual(pair["changed_ids"], cases[1:3])
        self.assertEqual(pair["unresolved_ids"], cases[3:])
        self.assertEqual(answer["absent_ids"], cases[-1:])
        self.assertEqual(answer["excluded"], ["other", "out"])
        self.assertEqual(answer["unknown"], {"gap": dict(reader="late", active="unavailable")})
        self.assertEqual(case_id("x", 0), cases[3])
        other = dict(spec, question=dict(question, where=dict(active=0)))
        with self.assertRaisesRegex(ValueError, "matching selection"):
            compare_patterns(answer, answer, left_spec=spec, right_spec=other)
        delta = challenge(h, spec, {}, other)["comparison"]
        self.assertFalse(delta["same"]["filters"])
        self.assertFalse(delta["same"]["question"])
        self.assertEqual(delta["pairs"][0]["lost"], cases[:3])
        self.assertEqual(delta["pairs"][0]["both_different"], [])
        with patch.object(h, "_of_kind", wraps=h._of_kind) as scan:
            b = evaluate(h, spec, dict(measure="score"))
            self.assertEqual(scan.call_count, 1)
        self.assertEqual(b["pairs"][0]["lost_changed_ids"], cases[1:3])
        self.assertEqual(b["selection"]["measure"], "score")
        study = crossed((h, spec, {}), (before_duplicate, other, {"measure": "score"}), case=cases[3])
        self.assertEqual([len(c["case"]["a"]) for c in study["cells"]], [2, 1, 1, 1])
        self.assertEqual(study["tables"][0]["by_evidence"][0], cases[3:4])
        index = QuestionIndex(h)
        index.add("filtered", spec)
        self.assertEqual(index.lookup("2/z")["studies"]["filtered"]["matches"][0]["case"], cases[2])
        self.assertFalse(index.lookup("other")["studies"]["filtered"]["matches"])
        with self.assertRaisesRegex(ValueError, "case keys"):
            challenge(h, spec, {}, dict(raw, question=dict(question, by=["reader", "key"])))
        for edit in (dict(where=dict(score=0)), dict(by=["answer"]), dict(where=dict(condition="a")),
                     dict(where=dict(active=None)), dict(where=[])):
            with self.assertRaises(ValueError):
                validate(dict(raw, question=dict(question, **edit)))
        for bad in ('[1]', '["x", 0]', '["x",null]', 'abc'):
            with self.assertRaises(ValueError):
                validate(dict(raw, examples=[bad]))

    def test_case_conditions_keep_partners_and_separate_unknown_membership_from_missing_outcomes(self):
        h = Ledger()
        for i, (key, side, flag) in enumerate((
            ("in", "z", False), ("in", "a", 0), ("out", "z", 0), ("out", "a", False),
            ("missing", "z", False), ("absent", "a", False), ("gap", "z", None),
            ("duplicate", "z", False), ("duplicate", "z", False), ("duplicate", "a", True),
            ("unclear", "z", False), ("unclear", "a", True),
        )):
            facts = dict(key=key, condition=side, score=0, answer=None if key == "unclear" else side)
            if flag is not None:
                facts["flag"] = [flag]
            h.add(str(i), "reading", "source", facts=facts, gaps={} if flag is not None else dict(flag="no response"))
        q = dict(STUDY["question"], arms=["z", "a"], where={})
        spec = dict(STUDY, schema="itl-inference-study/v2", question=q, when={"z": {"flag": [False]}},
                    compare=[["z", "a"]], assumptions="Choose by first arm.", examples=[])
        self.assertEqual(preview_pair(h, spec)["eligibility"], dict(eligible=3, excluded=1, unknown=3))
        roster = ["in", "out", "missing", "absent", "gap", "duplicate", "unclear", "planned"]
        spec["roster"] = roster
        a = evaluate(h, spec, {})
        self.assertEqual(a["eligibility"]["counts"], dict(eligible=3, excluded=1, unknown=4))
        self.assertEqual(a["eligibility"]["states"]["duplicate"], "unknown")
        self.assertEqual(a["eligibility"]["states"]["planned"], "unknown")
        self.assertEqual(a["cases"]["gap"]["z"][0]["context_gaps"], dict(flag="no response"))
        self.assertNotIn("context", a["cases"]["in"]["a"][0])
        self.assertEqual(a["pairs"][0]["changed_ids"], ["in"])
        self.assertEqual(a["pairs"][0]["unresolved_ids"], ["missing", "unclear"])
        with patch.object(h, "_of_kind", wraps=h._of_kind) as scan:
            b = evaluate(h, spec, dict(measure="score"))
            self.assertEqual(scan.call_count, 1)
        self.assertEqual(b["pairs"][0]["same_ids"], ["in", "unclear"])
        with patch.object(h, "_of_kind", wraps=h._of_kind) as scan:
            readings = case_readings(h, spec, dict(measure="score"), roster)["readings"]
            self.assertEqual(scan.call_count, 1)
        for key, reading in readings.items():
            for part, answer in ((reading, b), (reading["default"], a)):
                self.assertEqual(part["case"], answer["cases"][key])
                self.assertEqual(part["eligibility"], answer["eligibility"]["states"][key])
                states = [state for state in ("same", "changed", "unresolved") if key in answer["pairs"][0][state+"_ids"]]
                self.assertEqual([pair["state"] for pair in part["pairs"]], states)
        other = dict(spec, when={"z": {"flag": [0]}})
        with patch.object(h, "_of_kind", wraps=h._of_kind) as scan:
            change = challenge(h, spec, {}, other)
            self.assertEqual(scan.call_count, 1)
        delta = change["comparison"]
        self.assertFalse(delta["same"]["when"] or delta["same"]["eligibility"])
        self.assertEqual(delta["eligibility"]["transitions"], [
            dict(before="eligible", after="excluded", ids=["in", "missing", "unclear"]),
            dict(before="excluded", after="eligible", ids=["out"])])
        self.assertFalse(any(delta["pairs"][0][k] for k in ("gained", "lost", "became_equal", "became_different")))
        change["proposal"]["cases"]["in"]["z"][0]["context"]["flag"].append(1)
        self.assertEqual(change["original"]["cases"]["in"]["z"][0]["context"]["flag"], [False])
        with self.assertRaisesRegex(ValueError, "matching case"):
            compare_patterns(a, a, left_spec=spec, right_spec=other)
        both = dict(spec, when={"z": {"flag": [False]}, "a": {"flag": [False]}})
        states = evaluate(h, both, {})["eligibility"]["states"]
        self.assertEqual(states["missing"], "unknown")
        self.assertEqual(states["duplicate"], "excluded")
        idx = QuestionIndex(h)
        idx.add("filtered", spec)
        hit, = idx.lookup("3")["studies"]["filtered"]["matches"]
        self.assertEqual(hit["eligibility"], "excluded")
        self.assertEqual(hit["pairs"][0]["state"], "excluded")
        later = h.excerpt([i for i in h.ids("reading") if i != "0"])
        result = crossed((h, spec, {}), (later, other, {}), case="in")
        self.assertEqual([c["eligibility"] for c in result["cells"]],
                         ["eligible", "excluded", "unknown", "unknown"])
        table, = result["tables"]
        self.assertEqual(table["patterns"][0]["states"], ["changed", "excluded", "unknown", "unknown"])
        self.assertEqual(table["by_evidence"], [["in"], ["in"]])
        self.assertFalse(table["partial"])

    def test_select_by_first_outcome_without_filtering_partners_or_changing_the_reference_measure(self):
        h = Ledger()
        for task, side, outcome in [
            ("changed", "z", False), ("changed", "a", True), ("changed", "repeat", False),
            ("same", "z", False), ("same", "a", False), ("out", "z", 0),
            ("missing", "z", False), ("unknown", "a", True),
            ("duplicate", "z", False), ("duplicate", "z", True),
        ]:
            h.add(str(len(h)), "reading", "page", facts=dict(key=task, condition=side, answer=outcome, score=0))
        spec = dict(STUDY, schema="itl-inference-study/v2", question=dict(STUDY["question"], where={}),
                    assumptions="First failures only.", when={"z": {"answer": False}})
        pair = dict(spec, question=dict(spec["question"], arms=["z", "a"]), compare=[["z", "a"]])
        preview = preview_pair(h, pair)
        self.assertEqual(preview["missing"], {"z": 1, "a": 3})
        self.assertEqual(preview["eligible_missing"], {"z": 0, "a": 1})
        answer = evaluate(h, spec, {})
        self.assertEqual(answer["eligibility"]["counts"], dict(eligible=3, excluded=1, unknown=2))
        self.assertEqual(answer["eligibility"]["states"]["out"], "excluded")
        self.assertEqual(answer["eligibility"]["states"]["duplicate"], "unknown")
        repeat, partner = answer["pairs"]
        self.assertEqual(repeat["same_ids"], ["changed"])
        self.assertEqual(partner["same_ids"], ["same"])
        self.assertEqual(partner["changed_ids"], ["changed"])
        self.assertEqual(partner["unresolved_ids"], ["missing"])
        with patch.object(h, "_of_kind", wraps=h._of_kind) as scan:
            other = evaluate(h, spec, dict(measure="score"))
            self.assertEqual(scan.call_count, 1)
        self.assertEqual(answer["eligibility"], other["eligibility"])
        self.assertEqual(other["pairs"][1]["same_ids"], ["changed", "same"])
        self.assertEqual(other["pairs"][1]["lost_changed_ids"], ["changed"])
        # Even an alternate outcome can define the cohort, always on the common first arm.
        validate(dict(spec, when={"z": {"score": 0}}))
        with self.assertRaisesRegex(ValueError, "first arm"):
            validate(dict(spec, compare=[["z", "a"], ["repeat", "z"]]))
        with self.assertRaisesRegex(ValueError, "first arm"):
            validate(dict(spec, when={"z": {"answer": False}, "a": {"score": 0}}))
        with self.assertRaisesRegex(ValueError, "measured outcome"):
            validate(dict(spec, question=dict(spec["question"], where={"answer": False})))

    def test_case_condition_qualifies_choice_and_rejects_invalid_or_circular_rules(self):
        h = Ledger()
        h.add("clip", "reading", "source", facts=dict(key="a", condition="z", choice="yes", choice_view="prefix"))
        spec = dict(STUDY, schema="itl-inference-study/v2", question=dict(STUDY["question"], where={}),
                    assumptions="Require a full choice.", when={"z": {"choice": "yes"}})
        a = evaluate(h, spec, {})
        self.assertEqual(a["eligibility"]["states"], {"a": "unknown"})
        self.assertEqual(a["cases"]["a"]["z"][0]["context_gaps"], {"choice": "text limited for display"})
        self.assertEqual(a["cases"]["a"]["z"][0]["context"], {})
        measured = dict(spec, question=dict(spec["question"], measure="choice"), measures=["choice"])
        self.assertEqual(evaluate(h, measured, {})["eligibility"]["states"], {"a": "unknown"})
        for when in (None, {}, [], {"new": {"ok": True}}, {"z": {}}, {"z": {"x": None}},
                     {"repeat": {"score": 0}}, {"a": {"answer": 2}}, {"z": {"condition": "z"}}):
            with self.assertRaises(ValueError):
                validate(dict(spec, when=when))
        with self.assertRaises(ValueError):
            validate(dict(STUDY, when=spec["when"]))
        with self.assertRaises(ValueError):
            validate(dict(spec, question=dict(spec["question"], where={"choice": "yes"})))
        for context in ([], {"none": ["choice"]}, {"z": ["x", "x"]}, {"a": "unexpected"}):
            with self.assertRaises(ValueError):
                h.pattern_readings(**spec["question"], arm_context=context)

    def test_partial_choice_cannot_supply_a_filter_or_component_of_a_pair(self):
        h = Ledger()
        for i, view in enumerate(("prefix", "complete", "title", "title-prefix", "unknown")):
            h.add(str(i), "reading", "sheet", facts=dict(key="k", condition="z", answer=10,
                                                         choice="word", choice_view=view))
        h.add("match", "reading", "sheet", facts=dict(key="k", condition="a", answer=10,
                                                       choice="word", choice_view="complete"))
        for by, where in ((["key", "choice"], {}), (["key"], dict(choice="word"))):
            q = dict(STUDY["question"], where=where, by=by)
            spec = dict(STUDY, schema="itl-inference-study/v2", assumptions="One word.", question=q, examples=[])
            result = evaluate(h, spec, {})
            self.assertEqual(result["pairs"][1]["same"], 1)
            self.assertEqual(set(result["unknown"]), {"0", "2", "3", "4"})
            self.assertEqual(result["unknown"]["0"]["choice"], "text limited for display")
        self.assertEqual(h["0"]["facts"]["choice"], "word")
        mixed = dict(STUDY, measures=["answer", "choice"])
        with patch.object(h, "_of_kind", wraps=h._of_kind) as scan:
            full = evaluate(h, mixed, dict(measure="choice"))
            self.assertEqual(scan.call_count, 2)
        self.assertEqual(full["cases"]["k"]["z"][0]["gap"], "text limited for display")

    def test_pattern_transitions_separate_eligibility_agreement_and_raw_readings(self):
        def study(pairs, rows):
            h = Ledger()
            for case, outcomes in rows.items():
                for arm, value in zip(["z", "a", "a"], outcomes):
                    h.add(str(len(h)), "reading", "run", facts=dict(key=case, condition=arm, answer=value))
            h.add("excluded", "reading", "run", facts=dict(condition="other"))
            h.add("gap", "reading", "run", facts=dict(key="one"), gaps=dict(condition="unknown"))
            spec = dict(STUDY, compare=pairs, roster=list(rows))
            result = evaluate(h, spec, {})
            watch = h.watch_patterns(**spec["question"])
            expected = watch.pairwise(pairs)["pairs"]
            for pair, counts in zip(result["pairs"], expected, strict=True):
                self.assertEqual({k: pair[k] for k in counts}, dict(counts, unresolved=counts["unresolved"]
                                                                   + len(result["absent_ids"])))
            self.assertEqual(result["unknown"], {"gap": {"condition": "unknown"}})
            self.assertEqual(result["excluded"], ["excluded"])
            return spec, result

        left, x = study([["z", "repeat"], ["z", "a"]], {
            "one": [1, 1], "two": [1, 2], "three": [1], "four": [2, 2], "five": [0, 0],
            "six": [1, None], "gone": [1, 2], "seven": []})
        right, y = study([["z", "a"], ["repeat", "z"]], {
            "new": [1, 1], "six": [1, 2], "five": [False, False], "four": [2, 2, 2],
            "three": [1, 1], "two": [2, 2], "one": [0, False], "seven": [None]})
        delta = compare_patterns(x, y, left_spec=left, right_spec=right)
        self.assertIsNone(delta["same"]["inventory"])
        self.assertFalse(delta["same"]["population"])
        self.assertEqual(delta["added"], ["new"])
        self.assertEqual(delta["removed"], ["gone"])
        removed, pair, added = delta["pairs"]
        self.assertIsNone(added["before"])
        self.assertIsNone(removed["after"])
        self.assertEqual(pair["became_different"], ["one"])
        self.assertEqual(pair["became_equal"], ["two"])
        self.assertEqual(pair["gained"], ["three", "six"])
        self.assertEqual(pair["lost"], ["four"])
        self.assertEqual(len(delta["details"]["four"]["after"]["a"]), 2)
        self.assertEqual(delta["details"]["seven"]["after"]["z"][0]["gap"], "unavailable")
        self.assertIsNone(delta["details"]["gone"]["after"])
        with self.assertRaisesRegex(ValueError, "case keys"):
            compare_patterns(x, y, left_spec=left, right_spec=dict(right, question=dict(right["question"], by=["other"])))
        with self.assertRaisesRegex(ValueError, "corresponding"):
            compare_patterns(x, y, left_spec=right, right_spec=left)
        with self.assertRaisesRegex(ValueError, "named input"):
            validate(dict(right, input="../change"))

    def test_pattern_comparison_catches_typed_evidence_even_if_agreement_stays_fixed(self):
        def read(value):
            h = Ledger()
            for arm in ("z", "a"):
                h.add(arm, "reading", "record", facts=dict(condition=arm, key="one", answer={"level": value}))
            return evaluate(h, STUDY, {})

        x, y = read(0), read(False)
        delta = compare_patterns(x, y, left_spec=STUDY, right_spec=STUDY)
        self.assertEqual(list(delta["details"]), ["one"])
        self.assertFalse(delta["pairs"][1]["became_different"])
        self.assertEqual(delta["pairs"][1]["after"]["same_ids"], ["one"])
        self.assertTrue(all(delta["same"][k] for k in ("measure", "arms", "question", "pairs", "population")))
        self.assertFalse(compare_patterns(x, x, left_spec=STUDY, right_spec=STUDY)["details"])

    def test_group_context_and_outcome_have_independent_gaps(self):
        h = Ledger()
        for case, team in (("a", False), ("b", 0), ("c", "unknown"), ("d", None),
                           ("double", False), ("double", False), ("split", 0), ("split", False),
                           ("partial", False), ("partial", None), ("other", "outside")):
            h.add(str(len(h)), "reading", "r", facts=dict(key=case, active=True, team=team, value=case == "a",
                                                         extra={"task": [0]}))
        h.add("gap", "reading", "r", facts=dict(key="gap", active=True, team=0, extra={"task": [0]}),
              gaps=dict(value="timeout"))
        spec = dict(FREQUENCY, roster=["gap", "a", "missing", "b", "c", "d", "double", "split", "partial"],
                    context=["team", "extra"])
        flat = evaluate(h, spec, {})
        fields = ["team", "extra"]
        full = evaluate(h, spec, {"group_by": fields})
        grouped = full.pop("breakdown")
        self.assertEqual(encode(full), encode(flat))
        self.assertEqual(encode(grouped), encode(breakdown(flat, fields)))
        self.assertEqual(grouped["fields"], fields)
        zero, false, missing, unknown = grouped["groups"]
        self.assertEqual(encode(zero["key"]), b'[0,{"task":[0]}]')
        self.assertEqual(encode(false["key"]), b'[false,{"task":[0]}]')
        self.assertEqual(zero["ids"], ["gap", "b"])
        self.assertEqual(false["ids"], ["a", "double"])
        self.assertEqual(false["counts"], dict(expected=0, unexpected=1, unresolved=1))
        self.assertEqual(false["distribution"], [dict(value=True, expected=False, count=1)])
        self.assertEqual(missing["ids"], ["missing", "d", "split", "partial"])
        self.assertEqual(missing["counts"], dict(expected=1, unexpected=0, unresolved=3))
        self.assertIsNone(missing["key"])
        self.assertEqual(unknown["key"][0], "unknown")
        self.assertEqual(grouped["unassigned"]["split"], "conflicting group values")
        self.assertEqual(grouped["unassigned"]["missing"], "no matching record")
        self.assertIn("team", grouped["unassigned"]["partial"])
        false["key"][1]["task"].clear()
        self.assertEqual(flat["cases"]["a"]["records"][0]["context"]["extra"], {"task": [0]})
        for value in ([], None, "team", ["absent"], ["team", "team"], [True]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate(dict(spec, group_by=value))
            with self.assertRaises(ValueError):
                evaluate(h, spec, {"group_by": value})

    def test_group_changes_keep_swaps_distinct_from_reclassification_and_roster(self):
        spec = dict(FREQUENCY, context=["side", "choice"], group_by=["side"])

        def history(pairs):
            h = Ledger()
            for key, side, value in pairs:
                h.add(key, "reading", "report", facts=dict(key=key, active=True, value=value, side=side,
                                                           choice="ok", choice_view="title"))
            return h

        first = history([("a", 0, False), ("b", False, False), ("c", "same", True),
                         ("d", "same", False), ("e", "old", False)])
        second = history([("b", 0, False), ("a", False, False), ("d", "same", True),
                          ("c", "same", False), ("f", "new", False)])
        a, b = (evaluate(h, spec, {}) for h in (first, second))
        delta = compare_frequency(a, b)
        self.assertEqual(delta["changed"], ["c", "d"])
        table = delta["breakdown"]
        self.assertEqual(table["moved"], ["a", "b"])
        zero, false, same, old, new = table["groups"]
        self.assertEqual((zero["entered"], zero["exited"]), (["b"], ["a"]))
        self.assertEqual((false["entered"], false["exited"]), (["a"], ["b"]))
        self.assertEqual(same["before"], same["after"])
        self.assertEqual(same["reclassified"], ["c", "d"])
        self.assertIsNone(old["after"])
        self.assertIsNone(new["before"])
        alt = {"group_by": ["choice"]}
        masked = evaluate(second, spec, alt)
        self.assertTrue(all("title only" in v for v in masked["breakdown"]["unassigned"].values()))
        self.assertIn("unavailable", compare_frequency(a, masked)["breakdown"])
        plain = evaluate(first, dict(FREQUENCY, context=spec["context"]), {})
        self.assertFalse(compare_frequency(a, plain)["same"]["group_by"])
        grid = crossed((first, spec, {}), (second, spec, alt))
        self.assertEqual(grid["breakdown"]["by_evidence"][0], table)
        self.assertFalse(grid["breakdown"]["by_evidence"][1]["moved"])
        self.assertEqual(grid["cells"][3]["result_sha256"], pin(encode(masked)))
        self.assertIn("unavailable", grid["breakdown"]["by_question"][0])

    def test_compare_each_observation_to_one_specific_link_without_inferring_missing_values(self):
        h = Ledger()
        h.add("original", "input", "line 1", facts={"choice": [False], "choice_view": "complete"})
        h.add("title", "input", "line 2", facts={"choice": [False], "choice_view": "title"})
        h.add("opaque", "input", "line 3", facts={"choice": [False], "choice_view": "complete"}, mode="opaque")
        h.add("lost", "input", "line 4", gaps={"choice": "no original"}, mode="gap")
        for key, source, value, n in (("first", "original", False, 1), ("zero", "original", 0, 1),
                                      ("repeat", "original", False, 2), ("unlinked", "original", False, 0),
                                      ("partial", "title", False, 1), ("opaque-parent", "opaque", False, 1),
                                      ("missing", "lost", False, 1), ("clipped", "original", False, 1)):
            h.add(key, "reading", "reply", facts=dict(id="same", observation="same", active=True, choice=[value],
                  choice_view="prefix" if key == "clipped" else "complete"),
                  links=[("cites", "original", "peer"), ("uses", "title", "own")] + [("uses", source, "peer")] * n)
        h.add("outside", "reading", "reply", facts=dict(active=False))
        h.add("no-filter", "reading", "reply", gaps=dict(active="unknown"))
        rule = dict(relation="uses", label="peer", field="choice")
        q = dict(FREQUENCY["question"], by="observation", measure="choice", matches=rule)
        spec = dict(FREQUENCY, question=q, expected=[True])
        with patch.object(Ledger, "__getitem__", autospec=True, side_effect=Ledger.__getitem__) as get:
            result = evaluate(h, spec, {})
            self.assertEqual([call.args[1] for call in get.call_args_list], ["original", "title", "opaque", "lost"])
        self.assertEqual(result["counts"], dict(expected=1, unexpected=1, unresolved=6))
        self.assertEqual(result["excluded"], ["outside"])
        self.assertEqual(result["unknown"], {"no-filter": {"active": "unknown"}})
        self.assertEqual(result["unexpected_ids"], ["zero"])
        cases = result["cases"]
        self.assertEqual(cases["first"]["records"][0]["observed"], [False])
        self.assertEqual(result["linked"]["original"], dict(field="choice", value=[False], source="line 1"))
        self.assertEqual(cases["repeat"]["records"][0]["links"],
                         [dict(position=i, id="original") for i in (2, 3)])
        for key, reason in (("repeat", "multiple matching links"), ("unlinked", "no matching link"),
                            ("partial", "complete title only"), ("clipped", "text limited for display"),
                            ("opaque-parent", "opaque record"), ("missing", "no original")):
            self.assertIn(reason, cases[key]["reason"])
        self.assertIsNone(cases["clipped"]["records"][0]["observed"])
        self.assertNotIn("value", result["linked"]["title"])
        grouped = evaluate(h, dict(spec, question=dict(q, by=["observation"])), {})
        self.assertEqual(grouped["unresolved_ids"], ["same"])
        with self.assertRaisesRegex(ValueError, "case keys"):
            compare_frequency(result, grouped)
        for bad in (None, {}, dict(rule, label=""), dict(rule, relation="guessed"), dict(rule, index=0)):
            with self.assertRaisesRegex(ValueError, "matches"):
                validate(dict(spec, question=dict(q, matches=bad)))
        with self.assertRaisesRegex(ValueError, "boolean"):
            validate(dict(spec, expected=[1]))

    def test_changing_a_linked_value_can_leave_the_comparison_unchanged(self):
        def inventory(value):
            h = Ledger()
            h.add("input", "input", "plan", facts=dict(code=value))
            for key in ("a", "b"):
                h.add(key, "reading", "trial", facts=dict(value="fail", active=True),
                      links=[("references", "input", "plan")])
            return h

        rule = dict(relation="references", label="plan", field="code")
        q = dict(FREQUENCY["question"], by="observation", matches=rule)
        spec = dict(FREQUENCY, question=q)
        h = inventory(0)
        other = inventory(False)
        a, b = (evaluate(history, spec, {}) for history in (h, other))
        delta = compare_frequency(a, b)
        self.assertEqual(delta["changed"], [])
        self.assertEqual(list(delta["details"]), ["a", "b"])
        self.assertEqual(list(delta["linked"]), ["input"])
        self.assertIs(delta["linked"]["input"]["after"]["value"], False)
        ref = QuestionIndex(h)
        ref.add("study", spec)
        lookup = ref.lookup("input")["studies"]["study"]
        self.assertEqual(lookup["linked"], a["linked"])
        self.assertEqual(lookup["consulted_by"], ["a", "b"])
        self.assertEqual([r["path"] for r in lookup["matches"]], ["unreached", "unreached"])
        alt = dict(spec, question=dict(q, matches=dict(rule, relation="uses")))
        change = challenge(h, spec, {}, alt)
        self.assertEqual(change["comparison"]["lost"], ["a", "b"])
        self.assertFalse(change["comparison"]["same"]["matches"])
        study = crossed((h, spec, {}), (other, alt, {}), case="b")
        self.assertEqual([c["linked"] for c in study["cells"]], [a["linked"], {}, b["linked"], {}])

    def test_frequency_typed_values_missing_cases_and_cited_duplicates(self):
        h = Ledger()
        for case, value in (("two", False), ("one", 0), ("three", "unknown"),
                            ("other", "yes"), ("dup", True), ("dup", True)):
            h.add("r" + str(len(h)), "reading", "run", facts=dict(key=case, active=True, value=value, count=0))
        h.add("gap", "reading", "run", facts=dict(key="lost", active=True),
              gaps=dict(value="timeout", count="not recorded"))
        h.add("off", "reading", "run", facts=dict(active=1))
        h.add("maybe", "reading", "run", facts=dict(key="four"), gaps=dict(active="unknown arm"))
        spec = dict(FREQUENCY, roster=["one", "two", "lost", "four", "three", "dup"],
                    expected=[0, "unknown", "unused"], context=["count"])
        answer = evaluate(h, spec, {})
        self.assertEqual(answer["counts"], dict(expected=2, unexpected=1, unresolved=3))
        self.assertEqual(answer["unexpected_ids"], ["two"])
        self.assertEqual([b["ids"] for b in answer["distribution"]], [["one"], ["three"], [], ["two"]])
        self.assertEqual(answer["unresolved_ids"], ["lost", "four", "dup"])
        self.assertEqual(answer["outside"]["other"][0]["id"], "r3")
        self.assertEqual(answer["unknown"], {"maybe": {"active": "unknown arm"}})
        self.assertEqual(answer["excluded"], ["off"])
        self.assertEqual(answer["cases"]["one"]["records"][0]["context"], {"count": 0})
        self.assertEqual(answer["cases"]["lost"]["records"][0]["context_gaps"], {"count": "not recorded"})
        self.assertEqual(answer["cases"]["four"]["reason"], "no matching record")
        dup = answer["cases"]["dup"]
        self.assertEqual(dup["reason"], "multiple matching records")
        self.assertEqual([r["id"] for r in dup["records"]], ["r4", "r5"])
        self.assertEqual(evaluate(h, FREQUENCY, {})["roster"], ["dup", "lost", "one", "other", "three", "two"])
        self.assertEqual(encode(answer), encode(evaluate(h, json.loads(encode(spec)), {})))

    def test_frequency_does_not_treat_a_clipped_choice_as_an_outcome_or_context(self):
        h = Ledger()
        for state in ("title", "title-prefix", "prefix", "unknown", "complete"):
            h.add(state, "reading", "receipt", facts=dict(key=state, active=True, value=False,
                                                         choice="ok", choice_view=state))
        spec = dict(FREQUENCY, expected=["ok"], question=dict(FREQUENCY["question"], measure="choice"))
        answer = evaluate(h, spec, {})
        self.assertEqual(answer["distribution"][0]["ids"], ["complete"])
        self.assertEqual(len(answer["unresolved_ids"]), 4)
        other = evaluate(h, dict(FREQUENCY, context=["choice"]), {})
        record, = other["cases"]["prefix"]["records"]
        self.assertEqual(record["context"], {})
        self.assertEqual(record["context_gaps"], {"choice": "text limited for display"})
        self.assertEqual(other["counts"]["expected"], 5)
        filtered = dict(FREQUENCY["question"], where=dict(choice="ok"))
        self.assertEqual(evaluate(h, dict(FREQUENCY, question=filtered), {})["roster"], ["complete"])

    def test_frequency_changes_separate_expectations_membership_and_missing_results(self):
        def sample(rows, expected, extra):
            h = Ledger()
            for key, value in rows.items():
                h.add(key, "reading", "row/" + key, facts=dict(key=key, value=value, active=True))
            spec = dict(FREQUENCY, roster=[*rows, extra], expected=expected)
            return evaluate(h, spec, {})
        rows = dict(a="fail", b="pass", c=None, d=0, e="fail")
        before = sample(rows, ["pass", 0], "remove")
        spec_change = compare_frequency(before, sample(rows, ["pass", "fail"], "remove"))
        self.assertTrue(spec_change["same"]["inventory"])
        self.assertFalse(spec_change["same"]["expectations"])
        self.assertEqual(spec_change["flagged"], ["d"])
        self.assertEqual(spec_change["cleared"], ["a", "e"])
        self.assertFalse(spec_change["changed"])
        after = sample(dict(a="pass", b="fail", c="fail", d=False, e=None), ["pass", 0], "new")
        delta = compare_frequency(before, after)
        self.assertEqual(delta["flagged"], ["b", "d"])
        self.assertEqual(delta["cleared"], ["a"])
        self.assertEqual(delta["changed"], ["a", "b", "d"])
        self.assertEqual(delta["gained"], ["c"])
        self.assertEqual(delta["lost"], ["e"])
        self.assertEqual(delta["added"], ["new"])
        self.assertEqual(delta["removed"], ["remove"])
        self.assertIsNone(delta["details"]["remove"]["after"])
        self.assertFalse(delta["same"]["population"])
        with self.assertRaisesRegex(ValueError, "case keys"):
            compare_frequency(before, dict(after, selection=dict(after["selection"], by=["different"])))

    def test_citation_change_does_not_hide_typed_context_or_new_observations(self):
        def study(source, value, name):
            h = Ledger()
            for key, row, context in (("same", "s", 0), ("type", "t", value), ("replaced", name, 0)):
                h.add(row, "reading", source, facts=dict(key=key, value=False, active=True, extra=[context]))
            return evaluate(h, dict(FREQUENCY, context=["extra"]), {})

        delta = compare_frequency(study("old", 0, "first"), study("new", False, "second"))
        self.assertEqual(delta["citation_only"], ["same"])
        self.assertEqual(set(delta["details"]), {"type", "replaced", "same"})
        self.assertFalse(delta["changed"])

    def test_frequency_uses_the_same_typed_cases_as_ordered_readings(self):
        h = Ledger()
        group = 'a,"β'
        parts = [False, 0, "0", {"x": [False]}, "absent"]
        keys = [case_id(group, part) for part in parts]
        for i, part in enumerate([*parts[:-1], 0, "extra", None]):
            h.add(str(i), "reading", "sheet", facts=dict(active=True, key=group, peer=part, phase="a", value=False))
        h.add("out", "reading", "sheet", facts=dict(active=False))
        q = dict(FREQUENCY["question"], by=["key", "peer"])
        spec = dict(FREQUENCY, schema="itl-frequency/v2", question=q, roster=keys, examples=keys[:1],
                    context=["peer"], group_by=["peer"])
        answer = evaluate(h, spec, {})
        self.assertEqual(answer["counts"], dict(expected=3, unresolved=2, unexpected=0))
        self.assertEqual(answer["unresolved_ids"], [keys[1], keys[4]])
        self.assertEqual(answer["unknown"], {"6": {"peer": "unavailable"}})
        self.assertEqual(answer["excluded"], ["out"])
        self.assertEqual(list(answer["outside"]), [case_id(group, "extra")])
        self.assertEqual([g["ids"] for g in answer["breakdown"]["groups"]], [[k] for k in keys])
        self.assertEqual(answer["breakdown"]["unassigned"], {keys[-1]: "no matching record"})
        groups = h.pattern_readings(**q, arm="phase", arms=["a", "b"])["groups"]
        self.assertEqual(list(groups), list(h.readings(**q)["groups"]))
        self.assertEqual([r["id"] for r in answer["cases"][keys[1]]["records"]], ["1", "4"])
        for by in (["peer", "value"], ["value", "peer"], ["key", "key"]):
            with self.assertRaises(ValueError):
                validate(dict(spec, question=dict(q, by=by)))
        for bad in ('["one"]', '["a", "b"]', '["a",null]', '["a",false,0]', "user"):
            for field in ("examples", "roster"):
                with self.assertRaises(ValueError):
                    validate(dict(spec, **{field: [bad]}))
        with self.assertRaisesRegex(ValueError, "case keys"):
            compare_frequency(answer, evaluate(h, dict(spec, question=dict(q, by=q["by"][::-1])), {}))

    def test_frequency_rejects_partial_choices_in_any_part_of_a_key(self):
        h = Ledger()
        for state in ("complete", "prefix", "title"):
            h.add(state, "reading", "sheet", facts=dict(key="a", choice="ok", choice_view=state, value=False))
        for by in (["key", "choice"], ["choice", "key"]):
            q = dict(FREQUENCY["question"], where={}, by=by)
            answer = evaluate(h, dict(FREQUENCY, schema="itl-frequency/v2", question=q), {})
            self.assertEqual(answer["counts"]["expected"], 1)
            self.assertEqual(set(answer["unknown"]), {"prefix", "title"})
            self.assertEqual(answer["unknown"]["title"]["choice"], "complete title only")

    def test_expected_on_both_inputs_separates_absence_gaps_and_disagreement(self):
        def sample(copy):
            h = Ledger()
            for key, values in (("both", [False, False]), ("one", [False, 0]), ("neither", [0, 0]),
                                ("gap", [None, 0]), ("out", [None, False]), ("extra", [False, False])):
                h.add(key, "reading", "sheet", facts=dict(key=key, active=True, value=key == "extra",
                                                        other=values[copy], in_scope=key != "out" or copy == 0))
            return h

        a, b = sample(0), sample(1)
        alt = dict(FREQUENCY, question=dict(FREQUENCY["question"], where=dict(in_scope=True), measure="other"))
        result = crossed((a, FREQUENCY, {}), (b, alt, {}))
        summary = result["expected_on_both"]
        self.assertEqual(summary["left"], 5)
        self.assertEqual(summary["right"], 2)
        self.assertEqual(summary["among_left"], dict(both=1, one=1, neither=1, unresolved=1, outside=1))
        self.assertEqual(summary["examples"],
                         dict(both="both", one="one", neither="neither", unresolved="gap", outside="out"))
        self.assertEqual(compare_frequency(evaluate(a, alt, {}), evaluate(b, alt, {}))["both_expected"], 2)
        reverse = crossed((b, alt, {}), (a, FREQUENCY, {}))["expected_on_both"]
        self.assertEqual(reverse["among_left"], dict(both=1, one=0, neither=1, unresolved=0, outside=0))

    def test_frequency_requires_an_explicit_filter_and_expectations(self):
        for edits in (dict(expected=[]), dict(expected=[None]), dict(expected=[False, False]),
                      dict(assumptions=" "), dict(roster=[]), dict(context="abc"), dict(context=["a", "a"]),
                      dict(input="../other"), dict(script="x"), dict(schema="unknown")):
            with self.subTest(edits=edits), self.assertRaises(ValueError):
                validate(dict(FREQUENCY, **edits))
        for edits in (dict(by=["a", "b"]), dict(by=["value"]), dict(where={"value": 2}),
                      dict(where={"a": None}), dict(where=[]), dict(arm="value")):
            with self.subTest(edits=edits), self.assertRaises(ValueError):
                validate(dict(FREQUENCY, question=dict(FREQUENCY["question"], **edits)))
        with self.assertRaisesRegex(ValueError, "no matching"):
            evaluate(Ledger(), FREQUENCY, {})
        with self.assertRaisesRegex(ValueError, "frequency accepts only source, via and group_by"):
            evaluate(Ledger(), FREQUENCY, {"measure": "other"})

    def test_validate_rejects_ambiguous_shapes_before_opening_evidence(self):
        for spec in (TRACE, OVERVIEW, STUDY, dict(STUDY, examples=[], roster=["one", "two"])):
            self.assertIsNone(validate(spec))
        bad = [None, [], {}, dict(TRACE, schema="itl-question/v2"), dict(TRACE, operation=[]),
               dict(TRACE, title=" "), dict(TRACE, script="read.py"), dict(OVERVIEW, question={}),
               dict(STUDY, schema="itl-study/v1"), dict(STUDY, measures=["other"]),
               dict(STUDY, measures=["answer", "answer"]), dict(STUDY, examples=[[]]),
               dict(STUDY, examples=["two", "two"]), dict(STUDY, roster=["x", "x"]),
               dict(STUDY, question=None), dict(STUDY, compare=[]), dict(STUDY, compare=["za"]),
               dict(STUDY, compare=[["z", "a", "repeat"]]), dict(STUDY, compare=[["z", "z"]]),
               dict(STUDY, compare=[["z", "a"], ["a", "z"]]), dict(STUDY, compare=[["z", "other"]])]
        for edit in (dict(by="key"), dict(by=["condition"]), dict(by=["x", "y"]), dict(kind=False),
                     dict(arms={"z": 0, "a": 1}), dict(arms=["z", "z"]), dict(arm=[]), dict(extra=0)):
            bad.append(dict(STUDY, question=dict(STUDY["question"], **edit)))
        for spec in bad:
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                validate(spec)

    def test_arguments_must_match_the_operation_and_inventory(self):
        for spec, args in ((TRACE, {}), (TRACE, dict(id="absent")), (TRACE, dict(id=[])),
                           (OVERVIEW, dict(measure="answer")), (STUDY, dict(measure="undeclared")),
                           (STUDY, dict(id="x")), (STUDY, {})):
            with self.subTest(args=args), self.assertRaises(ValueError):
                evaluate(Ledger(), spec, args)

    def test_trace_preserves_links_including_repeats_separately_from_ancestry(self):
        h = Ledger()
        h.add("input", "file", "fixture", mode="gap", gaps=dict(bytes="withheld"))
        h.add("note", "file", "fixture")
        use = ["uses", "input", "file"]
        cite = ["cites", "note", "note"]
        h.add("old", "reading", "fixture", links=[use, cite, cite])
        h.add("new", "reading", "fixture", links=[cite, use, use, use], facts=dict(capture="prepared"))
        summary = evaluate(h, OVERVIEW, {})
        self.assertEqual(summary["records"], 4)
        self.assertEqual(summary["kinds"], dict(file=2, reading=2))
        self.assertEqual(summary["modes"], dict(gap=1, external=3))
        answer = evaluate(h, TRACE, dict(id="new", against="old"))
        self.assertEqual(answer["path"], ["input", "new"])
        self.assertEqual(answer["capture"], "prepared")
        self.assertEqual(answer["links"], [cite, use, use, use])
        self.assertEqual(answer["against_links"], [use, cite, cite])
        self.assertEqual(answer["added_links"], [use, use])
        self.assertEqual(answer["removed_links"], [cite])
        refs = dict(TRACE, operation="references")
        users = evaluate(h, refs, {"id": "input"})
        self.assertEqual(users["occurrences"], 4)
        self.assertEqual([r["id"] for r in users["references"]], ["old", "new"])
        self.assertEqual(users["references"][1]["matches"], [dict(position=i, link=use) for i in (1, 2, 3)])
        self.assertEqual(evaluate(h, refs, {"id": "note"})["occurrences"], 3)
        self.assertEqual(evaluate(h, refs, {"id": "new"})["references"], [])
        with self.assertRaisesRegex(ValueError, "unknown observation"):
            evaluate(h, refs, {"id": "absent"})
        self.assertEqual(summary["gaps"], answer["gaps"])
        self.assertEqual(answer["gaps"], {"input": {"bytes": "withheld"}})

    def test_preview_preserves_producer_limits_without_inferring_them_from_length(self):
        h = Ledger()
        text = "🪶" * 800
        for state in ("complete", "title", "prefix", "title-prefix", "unknown"):
            facts = dict(choice=text)
            if state != "unknown":
                facts["choice_view"] = state
            h.add(state, "reading", "fixture", facts=facts)
            result = evaluate(h, TRACE, dict(id=state))
            self.assertEqual(result["preview"]["state"], state)
            self.assertTrue(result["preview"]["reason"])
            self.assertNotIn(text, str(result))
            self.assertEqual(result["gaps"], {})
        h.add("empty", "reading", "fixture", mode="gap", gaps=dict(choice="timeout"))
        result = evaluate(h, TRACE, dict(id="empty"))
        self.assertEqual(result["preview"], dict(state="unavailable", reason="timeout"))
        # The display strings are identical. Only a complete choice can
        # support a comparison of the whole value, even at the exact cap.
        spec = dict(STUDY, measures=["choice"], question=dict(STUDY["question"], measure="choice"))
        for marker in ("complete", "title", "prefix", "title-prefix", "unknown", "unavailable"):
            h = Ledger()
            for arm in ("z", "a"):
                facts = dict(key="one", condition=arm, choice=text)
                if arm == "z" or marker != "unknown":
                    facts["choice_view"] = "complete" if arm == "z" else marker
                h.add(arm, "reading", "fixture", facts=facts)
            revision = h.revision
            result = evaluate(h, spec, {})
            self.assertEqual(result["pairs"][1]["same"], int(marker == "complete"))
            self.assertEqual(result["pairs"][1]["unresolved"], int(marker != "complete"))
            if marker != "complete":
                self.assertEqual(result["cases"]["one"]["a"][0]["gap"],
                                 evaluate(h, TRACE, {"id": "a"})["preview"]["reason"])
            self.assertEqual(h.revision, revision)
        h.add("bad", "reading", "fixture", facts=dict(choice_view=[]))
        with self.assertRaises(ValueError):
            evaluate(h, TRACE, dict(id="bad"))

    def test_comparison_keeps_typed_answers_repeats_and_order_when_measure_changes(self):
        h = Ledger()
        for case, values in (("one", [("unknown", 1), ("unknown", 2), ("yes", 1)]),
                             ("two", [(False, "x"), (0, "x"), (False, "x")])):
            for arm, (answer, score) in zip(STUDY["question"]["arms"], values):
                h.add(case+arm, "reading", "fixture",
                      facts=dict(key=case, condition=arm, answer=answer, score=score))
        spec = deepcopy(STUDY)
        original = evaluate(h, spec, {})
        repeat, other = original["pairs"]
        self.assertEqual(repeat["changed_ids"], ["one"])
        self.assertEqual(other["changed_ids"], ["two"])
        self.assertEqual(other["same_ids"], ["one"])
        self.assertEqual(original["population"], "observed")
        self.assertEqual(original["example_order"], ["two", "one"])
        self.assertEqual(original["examples"]["one"], ["unknown", "unknown", "yes"])
        self.assertEqual(encode(original), encode(evaluate(h, json.loads(encode(spec)), {})))
        changed = evaluate(h, spec, dict(measure="score"))
        self.assertEqual(changed["default_measure"], "answer")
        self.assertEqual(changed["pairs"][1]["gained_changed_ids"], ["one"])
        self.assertEqual(changed["pairs"][1]["lost_changed_ids"], ["two"])
        self.assertEqual(changed["examples"]["one"], [1, 2, 1])
        self.assertEqual(spec, STUDY)
        self.assertEqual(original, evaluate(h, spec, {}))

    def test_planned_cases_keep_unseen_partners_duplicates_and_unknown_keys_distinct(self):
        h = Ledger()
        h.add("only", "reading", "fixture", facts=dict(key="one", condition="repeat", answer="ok"))
        h.add("gap", "reading", "fixture", facts=dict(key="two", condition="z", score=1),
              gaps=dict(answer="timeout"))
        h.add("read", "reading", "fixture", facts=dict(key="two", condition="a", answer="ok", score=2))
        h.add("no-key", "reading", "fixture", facts=dict(condition="a"), gaps=dict(key="unavailable"))
        h.add("other", "reading", "fixture", facts=dict(condition="x"))
        spec = dict(STUDY, roster=["two", "never", "one"])
        result = evaluate(h, spec, {})
        self.assertEqual(result["population"], "planned")
        self.assertEqual(result["absent_ids"], ["never"])
        self.assertEqual(result["excluded"], ["other"])
        self.assertEqual(result["unknown"], {"no-key": dict(key="unavailable")})
        self.assertEqual(result["pairs"][1]["unresolved_ids"], spec["roster"])
        self.assertEqual(result["cases"]["two"]["z"], [dict(id="gap", value=None, gap="timeout")])
        self.assertEqual(result["cases"]["never"]["z"], [])
        self.assertEqual(result["examples"]["one"], [None, None, "ok"])
        other = evaluate(h, spec, dict(measure="score"))["pairs"][1]
        self.assertEqual(other["lost_unresolved_ids"], ["two"])
        self.assertEqual(other["unresolved_ids"], ["never", "one"])
        h.add("duplicate", "reading", "fixture", facts=dict(key="two", condition="a", score=2))
        late = evaluate(h, spec, dict(measure="score"))
        self.assertEqual(late["pairs"][1]["unresolved"], 3)
        self.assertEqual(late["examples"]["two"], [1, None, None])
        self.assertEqual([r["id"] for r in late["cases"]["two"]["a"]], ["read", "duplicate"])
        self.assertEqual(evaluate(h, STUDY, {})["roster"], ["one", "two"])
        with self.assertRaisesRegex(ValueError, "outside the roster"):
            evaluate(h, dict(STUDY, roster=["one"]), {})


if __name__ == "__main__":
    unittest.main()
