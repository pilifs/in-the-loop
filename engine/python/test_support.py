"""Reusable investigations on a small ordered plan, with no checkout or services."""
from itertools import product
import unittest
from unittest import mock

from itl_inference import pin
from itl_questions import evaluate, validate
from itl_support import (Projection, Study, agreement_evidence, compare, compare_thresholds,
                         compare_uncertainty, decide, impact_breakdown, impact_summary, threshold_bounds)

SPEC = dict(schema="itl-support/v1", operation="support", input="default", title="Can we report it?",
            group="sample", examples=["b", "a"], assumptions="Independent sources must agree.",
            rule=dict(type="agreement", minimum=2))


def project():
    p = Projection()
    p.evidence("x", "page#1", "red", origin="book")
    p.evidence("copy", "page#2", "red", origin="book")
    p.evidence("y", "page#3", "red", origin="test")
    p.evidence("z", "page#4", "blue", origin="other")
    p.evidence("gap", "page#5", gap="unreadable")
    p.case("b", "plan#1", {"sample": ["x", "copy"]})
    p.case("a", "plan#2", {"sample": ["x", "y"]})
    p.case("d", "plan#3", {"sample": ["z", "x"]})
    p.case("c", "plan#4", {"sample": ["gap", "absent"]})
    p.case("e", "plan#5", {"sample": []})
    p.case("f", "plan#6", {"sample": []}, excluded={"sample": "unregistered"})
    return p.ledger


class Support(unittest.TestCase):
    def test_impact_groups_use_each_case_and_record_once_even_with_many_labels(self):
        p = Projection()
        h = p.ledger
        for item in ("one", "two", "unused"):
            p.evidence(item, item, "Y")
        p.evidence("gap", "source", gap="unreadable")
        for key, tier in (("a", False), ("b", 0), ("c", False)):
            h.add(key, "case", "plan", facts=dict(groups={"sample": ["one", "two", "gap"]}, tier=tier),
                  links=[("uses", "one", "red"), ("uses", "unused", "red"), ("cites", "two", "blue"),
                         ("uses", "one", "blue"), ("uses", "one", "red")])
        h.add("d", "case", "plan", facts=dict(groups={"sample": ["one"]}), gaps=dict(tier="unknown"),
              links=[("uses", "one", "other")])
        p.case("e", "empty", {"sample": []})
        study = Study(h, dict(SPEC, rule=dict(type="all")))
        answer = study.answer(withdraw_each=True)
        table = impact_breakdown(h, answer, group_by=["tier"], by_link="uses")
        self.assertEqual(table["gaps"], {"d": {"tier": "unknown"}, "e": {"tier": "unavailable"}})
        self.assertEqual(table["untested"], ["e"])
        roles = ["red", "blue", "red"]
        self.assertEqual([g["key"] for g in table["groups"]],
                         [[False, roles], [False, []], [0, roles], [0, []], [None, ["other"]]])
        self.assertIs(table["groups"][0]["key"][0], False)
        self.assertEqual(table["groups"][0]["pairs"], {"unsupported": [["a", "one"], ["c", "one"]]})
        self.assertEqual(table["groups"][-1]["pairs"], {"lost": [["d", "one"]]})
        by_field = impact_breakdown(h, answer, group_by=["tier"])["groups"][0]
        self.assertEqual((by_field["records"], by_field["counts"]), (2, {"unsupported": 4}))
        self.assertEqual(sum(sum(g["counts"].values()) for g in table["groups"]), 7)
        self.assertEqual(answer, study.answer(withdraw_each=True))
        for kwargs in ({}, dict(group_by="tier"), dict(group_by=["tier", "tier"]), dict(by_link="unknown"),
                       dict(group_by=["absent"])):
            with self.assertRaises(ValueError):
                impact_breakdown(h, answer, **kwargs)
        with self.assertRaisesRegex(ValueError, "withdraw_each"):
            impact_breakdown(h, study.answer(), by_link="uses")
        h.add("later", "extra", "later")
        with self.assertRaisesRegex(ValueError, "inventory differs"):
            impact_breakdown(h, answer, by_link="uses")

    def test_threshold_losses_include_known_negative_answers(self):
        p = Projection()
        p.evidence("first", "first", "Y")
        p.evidence("second", "second", "Y")
        p.evidence("last", "last", "N")
        p.case("met", "one", {"sample": ["first", "second"]})
        p.case("below", "two", {"sample": ["second", "last"]})
        spec = dict(SPEC, rule=dict(type="threshold", minimum=2, choices=["Y", "N"], outcomes=["Z", "A"]))
        study = Study(p.ledger, spec)
        answer = study.answer(withdraw_each=True)
        group, = impact_breakdown(p.ledger, answer, by_link="cites")["groups"]
        self.assertEqual(group["counts"], {"lost": 3, "retained": 1})
        self.assertEqual(group["lost_threshold"], {"met": 2, "below": 1})
        self.assertEqual(group["records"], 3)
        self.assertEqual(group["pairs"]["retained"], [["below", "second"]])
        custom = study.answer(withdraw_each=True, policy=decide)
        self.assertNotIn("lost_threshold", impact_breakdown(p.ledger, custom, by_link="cites")["groups"][0])

    def test_profile_separates_hidden_ids_from_gaps_and_uses_the_original_plan(self):
        from itl_support import profile
        h = project()
        h.add("unused", "evidence", "extra", facts=dict(origin="other", value="secret"))
        study = Study(h, SPEC)
        masked = profile(h, "sample", without_origin=["book", "other"])
        self.assertEqual(masked, study.profile(without=["x", "copy", "z"]))
        self.assertEqual((masked["distinct"], masked["withheld"], masked["gaps"]), (6, 3, 2))
        self.assertEqual(masked["values"], [dict(value="red", count=1, first="y", case="a")])
        self.assertEqual(masked["origins"], 1)
        h.add("absent", "evidence", "later", facts=dict(value="blue", origin="book"))
        self.assertEqual(masked, study.profile(without_origin=["book", "other"]))
        self.assertEqual(profile(h, "sample", without_origin=["book", "other"])["withheld"], 4)
        hidden = study.profile(without=["gap"])
        self.assertEqual(hidden["first_gap"], dict(id="absent", case="c", source=None, reason="absent"))
        self.assertEqual(hidden["gaps"], 1)
        self.assertNotIn("page#5", str(hidden))
        for options in (dict(without=["absent"]), dict(without=["x", "x"]), dict(without_origin=["unknown"]),
                        dict(without=["x"], without_origin=["test"])):
            with self.assertRaises(ValueError):
                study.profile(**options)

    def test_group_profile_uses_planned_ids_once_before_rule_or_withdrawal(self):
        from itl_support import profile

        h = project()
        result = profile(h, "sample")
        self.assertEqual((result["cases"], result["excluded"], result["empty"]), (6, 1, 1))
        self.assertEqual(result["widths"], [dict(inputs=2, cases=4)])
        self.assertEqual((result["slots"], result["distinct"], result["gaps"]), (8, 6, 2))
        self.assertEqual(result["first_gap"], dict(id="gap", case="c", source="page#5", reason="unreadable"))
        self.assertEqual(result["values"], [dict(value="red", count=3, first="x", case="b"),
                                           dict(value="blue", count=1, first="z", case="d")])
        self.assertEqual((result["origins"], result["unidentified"]), (3, 0))
        spec = dict(SPEC, rule=dict(type="threshold", choices=["red", "green"], minimum=2, outcomes=["A", "B"]))
        study = Study(h, spec)
        h.add("absent", "evidence", "later", facts=dict(value="red"))
        self.assertEqual(study.answer(without=["x"])["cases"]["d"]["gaps"]["z"], "unrecognized choice")
        self.assertEqual(study.profile(), result)
        self.assertEqual(profile(h, "sample")["gaps"], 1)

    def test_empty_and_absent_plans_and_typed_values_are_distinct(self):
        from itl_questions import fields
        from itl_support import profile

        p = Projection()
        values = [False, 0, "0", {"value": [1]}]
        ids = [p.evidence(str(i), "log", value) for i, value in enumerate(values)]
        p.case("row", "plan", dict(sample=["missing"] + ids, empty=[], partial=[]))
        p.case("other", "plan", dict(sample=[], empty=[]))
        groups = fields(p.ledger)["case"]["support_groups"]
        self.assertEqual(groups, {"sample": {"records": 2}, "empty": {"records": 2}, "partial": {"records": 1}})
        self.assertEqual(profile(p.ledger, "empty")["empty"], 2)
        with self.assertRaisesRegex(ValueError, "missing group partial at other"):
            profile(p.ledger, "partial")
        study = Study(p.ledger, SPEC)
        data = study.profile()
        self.assertEqual(data["first_gap"], dict(id="missing", case="row", reason="absent", source=None))
        self.assertEqual(data["unidentified"], 4)
        self.assertEqual([v["value"] for v in data["values"]], values)
        data["values"][-1]["value"].clear()
        self.assertEqual(study.answer()["citations"]["3"]["value"], values[-1])

    def test_whole_origin_loss_includes_gaps_and_distinguishes_single_record_effects(self):
        p = Projection()
        p.evidence("first", "p1", 0, origin="A")
        p.evidence("second", "p2", 0, origin="A")
        p.evidence("blank", "p3", gap="illegible", origin="A")
        p.evidence("unused", "p4", "outside", origin="A")
        p.evidence("signed", "p5", False, origin="B")
        p.evidence("unknown", "p6", False)
        p.case("only", "one", {"sample": ["second", "first"]})
        p.case("disputed", "two", {"sample": ["first", "signed", "second", "blank"]})
        p.case("unsigned", "three", {"sample": ["signed", "unknown", "first"]})
        p.case("absent", "four", {"sample": ["none"]})
        study = Study(p.ledger, dict(SPEC, rule=dict(type="agreement", minimum=1)))
        p.evidence("later", "p7", 0, origin="A")
        result = study.origin_impact()
        self.assertEqual(result["summary"], dict(origins=2, memberships=5, unidentified=1,
                         lost=dict(maximum=1, origins=["A"]), gained=dict(maximum=2, origins=["A"])))
        a, b = result["trials"]
        self.assertEqual((a["origin"], a["records"]), ("A", 4))
        self.assertEqual(a["only_together"], dict(lost=1, gained=1))
        self.assertEqual([hit["alone"] for hit in a["cases"]], [[], [], ["first"]])
        self.assertEqual(a["cases"][0]["withdrawn"], ["second", "first"])
        self.assertEqual(b["counts"], dict(gained=1, unsupported=1))
        self.assertEqual(study.origin_impact(case="absent")["trials"], [])
        with self.assertRaisesRegex(ValueError, "outside the roster"):
            study.origin_impact(case="elsewhere")
        partial = study.origin_impact(without=["first"], case="only")["trials"]
        self.assertEqual(partial[0]["cases"][0]["alone"], ["second"])
        self.assertEqual(partial[0]["records"], 3)
        self.assertEqual(study.origin_impact(), result)

    def test_origin_trials_match_full_readings_with_either_kind_of_starting_withdrawal(self):
        p = Projection()
        ids = ["x", "copy", "no", "other", "bad", "blank", "absent"]
        origins = {"A": ["x", "copy", "blank"], "B": ["other"], "C": ["bad"]}
        for key, value in zip(ids[:-1], ["Y", "Y", "N", "Y", "?", None], strict=True):
            origin = next((k for k, group in origins.items() if key in group), None)
            p.evidence(key, key, value, origin=origin, gap="faded" if value is None else None)
        for i in range(len(ids)):
            p.case(str(i), "plan", {"sample": ids[i:] + ids[:i]})
        for rule in (dict(type="all"), dict(type="all", missing="need {id}"),
                     dict(type="threshold", minimum=2, choices=["Y", "N"], outcomes=["up", "down"]),
                     dict(type="agreement", minimum=1), dict(type="agreement", minimum=2)):
            study = Study(p.ledger, dict(SPEC, rule=rule))
            for view in ({}, dict(without=["x", "no"]), dict(without_origin=["C", "B"])):
                saved = study.answer(**view)
                result = study.origin_impact(**view)
                self.assertEqual(study.origin_impact(policy=decide, **view), dict(result, calculation="custom, unchecked"))
                self.assertEqual(result["view_sha256"], saved["view_sha256"])
                hidden = saved["view"]["without"]
                self.assertEqual([t["origin"] for t in result["trials"]],
                                 [k for k, group in origins.items() if set(group).difference(hidden)])
                for trial in result["trials"]:
                    additional = [key for key in origins[trial["origin"]] if key not in hidden]
                    direct = study.answer(without=hidden + additional)
                    self.assertEqual(direct["view_sha256"], trial["view_sha256"])
                    for hit, key in zip(trial["cases"], saved["roster"], strict=True):
                        row = direct["cases"][key]
                        self.assertEqual(hit["case"], key)
                        self.assertEqual(hit["after"], {k: row[k] for k in ("state", "value", "reason", "possible")
                                                        if k in row})

        with self.assertRaisesRegex(ValueError, "nonempty"):
            study._trial_pin(saved["view"], batch=True)([])

    def test_recovery_describes_all_and_only_minimum_sets_for_each_case(self):
        from itertools import combinations
        p = Projection()
        ids = list("abcdef")
        for key, value, origin in zip(ids, ("yes", "yes", "yes", "no", "no", "?"),
                                      ("A", "A", "B", "C", None, "D"), strict=True):
            p.evidence(key, "log/" + key, value, origin=origin)
        p.case("first", "plan", {"sample": list("bac")})
        p.case("second", "plan", {"sample": list("dabef")})
        p.case("third", "plan", {"sample": list("edc") + ["missing"]})
        p.case("empty", "plan", {"sample": []})
        p.case("outside", "plan", {"sample": []}, excluded={"sample": "unregistered"})

        def subsets(keys):
            for i in range(len(keys) + 1):
                for subset in combinations(keys, i):
                    yield frozenset(subset)

        def conclusion(case):
            return (case["state"], case.get("value")) if case["state"] in ("determined", "covered") else None

        vote = dict(type="threshold", choices=["yes", "no"], outcomes=["pass", "fail"])
        for rule in (dict(type="all"), dict(type="agreement", minimum=1), dict(type="agreement", minimum=2),
                     dict(vote, minimum=2), dict(vote, minimum=3), dict(vote, minimum=6)):
            study = Study(p.ledger, dict(SPEC, rule=rule))
            answers = {s: study.answer(without=sorted(s)) for s in subsets(ids)}
            for hidden, saved in answers.items():
                if not hidden:
                    continue
                table = study.recovery(without=sorted(hidden))
                self.assertEqual(table["view_sha256"], saved["view_sha256"])
                self.assertEqual(table["roster"], saved["roster"])
                for key, row in table["cases"].items():
                    intact = answers[frozenset()]["cases"][key]
                    self.assertEqual(row["intact"], intact)
                    self.assertEqual(row["current"], saved["cases"][key])
                    target = conclusion(intact)
                    if target is None:
                        self.assertIsNone(row["minimum"])
                        self.assertIsNone(row["restore"])
                        continue
                    possible = [s for s in subsets(hidden) if conclusion(answers[hidden - s]["cases"][key]) == target]
                    size = len(possible[0])
                    minima = {s for s in possible if len(s) == size}
                    self.assertEqual(row["minimum"], size)
                    self.assertIn(frozenset(row["restore"]), minima)
                    self.assertEqual(conclusion(row["after"]), target)
                    described = {frozenset(choice) for groups in combinations(row["options"], size)
                                 for choice in product(*groups)}
                    self.assertEqual(described, minima)

    def test_recovery_distinguishes_an_outage_from_a_gap_or_a_hidden_conflict(self):
        p = Projection()
        p.evidence("one", "first", {"year": 1905}, origin="A")
        p.evidence("copy", "second", {"year": 1905}, origin="A")
        p.evidence("other", "third", {"year": 1905}, origin="B")
        p.evidence("dispute", "fourth", {"year": 1906}, origin="C")
        p.evidence("illegible", "archive", gap="no year", origin="A")
        p.case("yes", "plan", {"sample": ["one", "other", "copy", "illegible"]})
        p.case("no", "plan", {"sample": ["one", "other", "dispute"]})
        study = Study(p.ledger, SPEC)
        p.evidence("later", "added", 1905, origin="A")
        result = study.recovery(without_origin=["B", "A"], case="yes")
        row = result["cases"]["yes"]
        self.assertEqual(result["roster"], ["yes"])
        self.assertEqual(result["view"]["without"], ["other", "one", "copy", "illegible"])
        self.assertEqual(result["gap_sources"], {"illegible": "archive"})
        self.assertEqual(row["restore"], ["one", "other"])
        self.assertEqual(row["options"], [["one", "copy"], ["other"]])
        self.assertEqual(row["minimum"], 2)
        result["citations"]["one"]["value"].clear()
        row["intact"]["value"].clear()
        self.assertEqual(study.answer()["cases"]["yes"]["value"], {"year": 1905})
        hidden = study.recovery(without_origin=["C"])
        self.assertEqual(hidden["counts"], {"retained": 1, "masked_conflict": 1})
        self.assertIsNone(hidden["cases"]["no"]["minimum"])
        for kwargs in ({}, {"without": ["later"]}, {"case": "absent", "without": ["one"]}):
            with self.assertRaises(ValueError):
                study.recovery(**kwargs)

    def test_restoring_one_shared_record_can_both_reverse_and_restore_answers(self):
        p = Projection()
        p.evidence("conflict", "first", 0, origin="hidden")
        p.evidence("also", "second", False, origin="hidden")
        p.evidence("open", "third", False, origin="visible")
        p.evidence("unused", "fourth", "x", origin="hidden")
        p.case("new", "plan", {"sample": ["conflict"]})
        p.case("lost", "plan", {"sample": ["open", "conflict"]})
        p.case("premature", "plan", {"sample": ["conflict", "also"]})
        p.case("untouched", "plan", {"sample": ["open"]})
        study = Study(p.ledger, dict(SPEC, rule=dict(type="agreement", minimum=1)))
        view = dict(without_origin=["hidden"])
        baseline = study.answer(**view)
        p.evidence("later", "not at cutoff", 1, origin="hidden")
        table = study.restorations(**view)
        self.assertEqual(table["view_sha256"], baseline["view_sha256"])
        self.assertEqual(table["roster"], ["new", "lost", "premature"])
        self.assertEqual(table["total"], 4)
        first, second, unused = table["trials"]
        self.assertEqual(first["counts"], dict(restored=1, lost=1, provisional=1))
        self.assertEqual([c["change"] for c in first["cases"]], ["restored", "lost", "provisional"])
        self.assertEqual(second["counts"], dict(provisional=1))
        self.assertEqual(unused, dict(restore="unused", cases=[], counts={}))
        self.assertEqual(table["summary"], dict(most_restored=1, leaders=["conflict"], with_loss=["conflict"],
                                                mixed=["conflict"], with_provisional=["conflict", "also"],
                                                distinct_cases=dict(restored=1, lost=1, provisional=1)))
        focus = study.restorations(record="also", **view)
        self.assertEqual(focus["trials"], [second])
        self.assertEqual(focus["summary"]["leaders"], [])
        self.assertEqual(focus["roster"], ["premature"])
        self.assertEqual(set(focus["citations"]), {"conflict", "also"})
        self.assertEqual(study.answer(**view), baseline)
        for record in ("later", "open", "absent", ""):
            with self.assertRaisesRegex(ValueError, "withheld evidence"):
                study.restorations(record=record, **view)

    def test_single_returns_match_direct_recalculation_including_first_gap_and_invalid_vote(self):
        p = Projection()
        ids = ["x", "copy", "no", "other", "bad", "blank", "absent"]
        for key, value, origin in zip(ids[:-1], ["Y", "Y", "N", "Y", "?", None],
                                      ["A", "A", None, "B", "C", "A"], strict=True):
            p.evidence(key, key, value, origin=origin, gap="faded" if value is None else None)
        for i in range(len(ids)):
            p.case(str(i), "list", {"sample": ids[i:] + ids[:i]})
        p.case("small", "list", {"sample": ids[:3]})
        for rule in (dict(type="all"), dict(type="all", missing="need {id}"),
                     dict(type="threshold", minimum=2, choices=["Y", "N"], outcomes=["up", "down"]),
                     dict(type="agreement", minimum=1), dict(type="agreement", minimum=2)):
            study = Study(p.ledger, dict(SPEC, rule=rule))
            for hidden in (ids[:-1], ids[2:-1], ["blank", "x"], ["no"]):
                result = study.restorations(without=hidden)
                custom = study.restorations(without=hidden, policy=decide)
                self.assertEqual(custom, dict(result, calculation="custom, unchecked"))
                self.assertEqual([t["restore"] for t in result["trials"]], hidden)
                for trial in result["trials"]:
                    item = trial["restore"]
                    direct = study.answer(without=[key for key in hidden if key != item])
                    for hit in trial["cases"]:
                        row = direct["cases"][hit["case"]]
                        self.assertEqual(hit["after"], {k: row[k] for k in ("state", "reason", "value", "possible")
                                                        if k in row})
                        self.assertEqual(trial.get("gap"), row["gaps"].get(item))

    def test_origin_view_freezes_all_groups_and_does_not_leak_attributed_gaps(self):
        p = Projection()
        p.evidence("a", "hidden", False, origin="A")
        p.evidence("b", "visible", 0, origin="B")
        p.evidence("gap", "hidden", gap="unreadable", origin="A")
        p.evidence("copy", "hidden", False, origin="A")
        p.evidence("unsigned", "A", 0)
        p.case("mixed", "plan", {"sample": ["a", "b", "gap", "unsigned"], "second": ["copy", "gap"]})
        h = p.ledger
        h.add("mention", "memo", "hidden", facts={"origin": "A"})
        spec = dict(SPEC, rule=dict(type="agreement", minimum=1))
        s = Study(h, spec)
        baseline = s.answer()
        p.evidence("later", "new", False, origin="A")
        self.assertEqual(s.origins(), {"A": 3, "B": 1})
        after = s.answer(without_origin=["A"])
        self.assertEqual(after["view"]["without"], ["a", "gap", "copy"])
        self.assertEqual(after["view"]["base"], baseline["view"]["base"])
        self.assertNotIn("hidden", str(after))
        self.assertEqual(after["cases"]["mixed"]["visible"], ["b", "unsigned"])
        self.assertEqual(after["cases"]["mixed"]["gaps"], {"a": "withheld", "gap": "withheld"})
        self.assertEqual(compare(baseline, after)["gained"], ["mixed"])
        explicit = s.answer(without=after["view"]["without"])
        self.assertEqual(explicit["cases"], after["cases"])
        self.assertNotEqual(explicit["view_sha256"], after["view_sha256"])
        self.assertFalse(compare(explicit, after)["same"]["without_origin"])
        self.assertTrue(compare(explicit, after)["same"]["withdrawal"])
        self.assertEqual(Study(h, spec).answer(without_origin=["B", "A"])["view"]["without"],
                         ["b", "a", "gap", "copy", "later"])
        after["view"]["without"].clear()
        self.assertEqual(s.answer(without_origin=["A"])["cases"], explicit["cases"])
        self.assertEqual(s.answer(), baseline)
        for bad in ("A", [""], [" "], [1], ["A", "A"], ["A", "a"]):
            with self.assertRaises(ValueError):
                s.answer(without_origin=bad)
        with self.assertRaises(ValueError):
            s.answer(without_origin=["A"], without=["b"])
        sweep = s.answer(without_origin=["A"], withdraw_each=True)
        self.assertNotIn("hidden", str(sweep))
        self.assertEqual([t["without"] for t in sweep["impact"]["trials"]], ["b", "unsigned"])

    def test_projection_preserves_citation_occurrences_and_missing_requirements(self):
        p = Projection()
        p.evidence("one", "original", 1905, origin="book")
        p.evidence("gap", "copy", gap="illegible")
        p.case("row", "plan", {"sample": ["one", "missing", "gap"], "other": ["one"]})
        h = p.ledger
        self.assertEqual(h["row"]["links"], [["cites", "one", "sample"], ["cites", "gap", "sample"],
                                              ["cites", "one", "other"]])
        refs = h.references("one")
        self.assertEqual(refs["occurrences"], 2)
        user, = refs["references"]
        self.assertEqual([item["position"] for item in user["matches"]], [0, 2])
        self.assertNotIn("missing", h)
        self.assertEqual(Study(h, SPEC).answer()["cases"]["row"]["gaps"],
                         {"missing": "absent", "gap": "illegible"})

    def test_gaps_exclusions_and_conflict_survive_policy_and_cutoff_changes(self):
        h = project()
        study = Study(h, SPEC)
        base = study.answer()
        self.assertEqual(base["roster"], list("badcef"))
        self.assertEqual(base["counts"], dict(determined=1, unresolved=3, incomplete=1, excluded=1))
        rows = base["cases"]
        self.assertIn("1 independent", rows["b"]["reason"])
        self.assertIn("conflict", rows["d"]["reason"])
        self.assertEqual(rows["c"]["gaps"], {"gap": "unreadable", "absent": "absent"})
        self.assertEqual(rows["f"]["reason"], "unregistered")
        alternative = dict(SPEC, rule=dict(type="agreement", minimum=1))
        change = compare(base, evaluate(h, alternative, {}))
        self.assertEqual(change["gained"], ["b"])
        self.assertTrue(change["same"]["inventory"])
        self.assertFalse(change["same"]["question"])
        h.add("new", "case", "later", facts={"groups": {"sample": ["x", "y"]}})
        self.assertEqual(base, study.answer())
        later = evaluate(h, SPEC, {})
        self.assertEqual(compare(base, later)["added"], ["new"])
        self.assertEqual(compare(later, base)["removed"], ["new"])
        self.assertFalse(compare(base, later)["same"]["population"])

    def test_sparse_and_full_interventions_agree_without_mutation_or_hidden_values(self):
        spec = dict(SPEC, rule={"type": "all"})
        s = Study(project(), spec)
        base = s.answer()
        for key, rows in s.trials():
            result = s.answer(without=[key])
            self.assertNotIn(key, result["citations"])
            self.assertEqual(rows, {k: v for k, v in result["cases"].items() if v != base["cases"][k]})
        delta = compare(s.answer(without=["copy"]), s.answer(without=["y"]))
        self.assertEqual((delta["gained"], delta["lost"]), (["b"], ["a"]))
        self.assertEqual(compare(base, s.answer(without=["x"]))["lost"], ["b", "a", "d"])
        self.assertEqual(base, s.answer())
        for bad in (["x", "x"], ["b"], ["absent"], "x"):
            with self.assertRaises(ValueError):
                s.answer(without=bad)

    def test_single_withdrawals_count_cases_once_and_flag_missing_controls(self):
        h = project()
        loose = Study(h, dict(SPEC, rule={"type": "agreement", "minimum": 1}))
        strict = Study(h, SPEC)
        answer = loose.answer(withdraw_each=True)
        impact = answer["impact"]
        self.assertEqual([t["without"] for t in impact["trials"]], ["x", "copy", "y", "z"])
        self.assertEqual(impact["memberships"], 6)
        self.assertEqual(impact["counts"], {"retained": 4, "gained": 2})
        self.assertNotIn("leaders", impact_summary(impact))
        self.assertEqual(impact_summary(impact, include_leaders=True)["leaders"],
                         dict(lost=dict(maximum=0, records=[]), gained=dict(maximum=1, records=["x", "z"])))
        for trial in impact["trials"]:
            one = loose.answer(without=[trial["without"]])
            self.assertEqual(trial["view_sha256"], one["view_sha256"])
            for row in trial["cases"]:
                full = one["cases"][row["case"]]
                for field in ("state", "reason", "value"):
                    self.assertEqual(full.get(field), row.get(field))
        delta = compare(answer, strict.answer(withdraw_each=True))
        x = delta["impact"]["trials"][0]
        self.assertEqual(x["lost_right"], ["a"])
        self.assertEqual(x["lost_all"], [])
        self.assertEqual(x["gained_either"], ["d"])
        self.assertIn("unavailable", compare(answer, strict.answer())["impact"])
        h.add("extra", "evidence", "new", facts={"value": 1})
        later = Study(h, SPEC).answer(withdraw_each=True)
        self.assertIn("unavailable", compare(answer, later)["impact"])
        restricted = strict.answer(withdraw_each=True, without=["x"])
        self.assertIn("unavailable", compare(answer, restricted)["impact"])
        self.assertEqual([t["without"] for t in restricted["impact"]["trials"]], ["copy", "y", "z"])
        with self.assertRaises(ValueError):
            evaluate(h, SPEC, {"withdraw_each": "yes"})

    def test_compact_trials_match_recomputing_each_omission_with_shared_sources_and_gaps(self):
        p = Projection()
        # Identical values can share an origin or come from two independent reports.
        for i, (value, origin) in enumerate((("yes", "A"), ("yes", "A"), ("yes", "B"),
                                              ("no", None), ("other", "C"), (None, None))):
            p.evidence(str(i), "receipt", value, gap="unreadable" if value is None else None, origin=origin)
        inputs = ["0", "1", "2", "3", "4", "5", "absent"]
        for i, keep in enumerate(product((False, True), repeat=len(inputs))):
            ids = [key for key, include in zip(inputs, keep) if include]
            p.case(f"row-{i}", "plan", {"sample": ids[::-1] if i % 2 else ids})
        for rule in (dict(type="all"), dict(type="all", missing="need {id}"),
                     dict(type="threshold", choices=["yes", "no"], outcomes=["pass", "fail"], minimum=2),
                     dict(type="agreement", minimum=1), dict(type="agreement", minimum=2)):
            study = Study(p.ledger, dict(SPEC, rule=rule))
            impact = study.answer(withdraw_each=True)["impact"]
            # A Python callback still receives every visible value, never cached outcomes.
            direct = study.answer(withdraw_each=True, policy=decide)["impact"]
            self.assertEqual(impact, direct)
            self.assertEqual([t["without"] for t in impact["trials"]], [i for i, _ in study.trials()])

    def test_further_omissions_keep_the_original_view_and_match_direct_readings(self):
        p = Projection()
        ids = ['null', 'a"b', 'β', 'again', 'blank', 'other', 'missing']
        for key, value, origin in zip(ids[:-1], ["yes", "no", "yes", "yes", None, "?"],
                                      ["A", "B", "A", "B", "A", "C"], strict=True):
            p.evidence(key, "page/" + key, value, gap="unknown" if value is None else None, origin=origin)
        for i in range(len(ids)):
            p.case(str(i), "plan", {"sample": ids[i:] + ids[:i]})
        for rule in (dict(type="all"), dict(type="agreement", minimum=1),
                     dict(type="threshold", minimum=3, choices=["yes", "no"], outcomes=["y", "n"])):
            study = Study(p.ledger, dict(SPEC, rule=rule))
            for view in (dict(without_origin=["A"]), dict(without=ids[1:4]), dict(without=ids[:-1])):
                baseline = study.answer(**view)
                hidden = baseline["view"]["without"]
                sweep = study.answer(**view, withdraw_each=True)
                impact = sweep.pop("impact")
                self.assertEqual(sweep, baseline)
                self.assertEqual(impact, study.answer(**view, withdraw_each=True, policy=decide)["impact"])
                trials = list(study.trials(**view))
                self.assertEqual(set(baseline["citations"]), {key for key, _ in trials})
                for item in hidden:
                    for hit in study.uses(item, **view):
                        self.assertEqual(hit["gap"], "withheld")
                        self.assertNotIn("without", hit)
                for trial, (key, rows) in zip(impact["trials"], trials, strict=True):
                    direct = study.answer(without=[*hidden, key])
                    self.assertEqual(trial["without"], key)
                    self.assertEqual(trial["view_sha256"], direct["view_sha256"])
                    self.assertEqual(rows, direct["cases"])
                    for case, hit in zip(trial["cases"], study.uses(key, **view), strict=True):
                        self.assertEqual(case, dict(hit["without"], case=hit["case"], change=hit["change"]))
                        self.assertEqual(hit["view_sha256"], direct["view_sha256"])
                self.assertEqual(study.answer(**view), baseline)

    def test_threshold_bounds_and_private_policy_see_only_visible_values(self):
        spec = dict(SPEC, rule=dict(type="threshold", choices=["red", "blue"],
                                    minimum=2, outcomes=["warm", "cool"]))
        h = project()
        h.add("ballot", "case", "schedule", facts={"groups": {"sample": ["x", "z", "y"]},
                                                  "secret_outcome": "warm"})
        study = Study(h, spec)
        view = study.answer(without=["z"])
        self.assertEqual(view["cases"]["ballot"]["value"], "warm")
        self.assertEqual(study.answer(without=["x"])["cases"]["ballot"]["possible"], ["cool", "warm"])

        def patch(rule, visible, gaps):
            self.assertNotIn("z", visible)
            self.assertNotIn("secret_outcome", str(visible))
            rule["minimum"] = 3
            return decide(rule, visible, gaps)

        other = study.answer(without=["z"], policy=patch, implementation=b"trial")
        self.assertEqual(other["custom_sha256"], pin(b"trial"))
        diff = compare(view, other)
        self.assertIn("ballot", diff["lost"])
        self.assertIn("custom", diff["thresholds"]["unavailable"])
        with self.assertRaisesRegex(ValueError, "declared"):
            threshold_bounds(other, "ballot")
        self.assertFalse(diff["same"]["implementation"])
        self.assertTrue(diff["same"]["question"])
        self.assertEqual(view, study.answer(without=["z"]))

    def test_threshold_tests_distinguish_reversed_labels_from_reversed_choices(self):
        h = project()
        rule = dict(type="threshold", choices=["red", "blue"], minimum=1, outcomes=["A", "B"])
        for field in ("choices", "outcomes"):
            with self.assertRaisesRegex(ValueError, "distinct IDs"):
                Study(h, dict(SPEC, rule=dict(rule, **{field: [False, 0]})))
        first = Study(h, dict(SPEC, rule=rule)).answer()
        changed = dict(rule, minimum=2, outcomes=["B", "A"])
        second = Study(h, dict(SPEC, rule=changed)).answer()
        delta = compare(first, second)
        self.assertEqual(delta["different_values"], ["b", "a"])
        self.assertIn("d", delta["unchanged"])
        self.assertEqual(delta["thresholds"], dict(
            choice="red", minimum=[1, 2], groups=["sample", "sample"], determined=3, met_only_left=["d"], met_only_right=[],
            determined_only_left=[], determined_only_right=[], same_result_new_label=["b", "a"],
            same_label_new_result=["d"]))
        self.assertEqual(compare_thresholds(second, first)["met_only_right"], ["d"])
        for key in ("e", "f"):
            self.assertIsNone(threshold_bounds(first, key))
        self.assertEqual(threshold_bounds(second, "c"), dict(choice="red", minimum=2, lower=0, upper=2, met=None))
        for choices in (["blue", "red"], ["red", "green"]):
            third = Study(h, dict(SPEC, rule=dict(rule, choices=choices))).answer()
            self.assertIn("unavailable", compare_thresholds(first, third))
        self.assertNotIn("thresholds", compare(first, Study(h, SPEC).answer()))

    def test_agreement_cites_only_visible_disagreements_and_never_groups_unknown_authors(self):
        p = Projection()
        values = [("a", "one", [0]), ("b", "one", [False]), ("c", "two", [0]),
                  ("d", "two", [0.0]), ("e", None, [0]), ("f", " ", [False])]
        keys = [p.evidence(key, "file#" + key, value, origin=name) for key, name, value in values]
        p.case("item", "plan", dict(sample=keys))
        study = Study(p.ledger, SPEC)
        for hidden in product([False, True], repeat=len(keys)):
            answer = study.answer(without=[k for k, removed in zip(keys, hidden) if removed])
            actual = agreement_evidence(answer, "item")
            visible = [(key, name.strip() if name else "", type(value[0]))
                       for key, name, value in values if key in answer["citations"]]
            self.assertEqual(actual["origins"], len({name for _, name, _ in visible if name}))
            self.assertEqual(actual["minimum"], 2)
            pairs = {(i, j): ("unidentified" if not x or not y else x if x == y else "between")
                     for i, x, a in visible for j, y, b in visible if a is not b}
            found = dict(actual["within"])
            for kind in ("between", "unidentified"):
                if actual[kind]:
                    found[kind] = actual[kind]
            self.assertEqual(set(found), set(pairs.values()))
            for kind, pair in found.items():
                self.assertEqual(pairs[tuple(pair)], kind)
        legacy = Study(p.ledger, SPEC, _legacy=True).answer()
        self.assertIsNone(agreement_evidence(legacy, "item")["unidentified"])
        hidden = study.answer(without_origin=["one"])
        self.assertNotIn("one", agreement_evidence(hidden, "item")["within"])

    def test_still_unresolved_separates_reasons_gaps_and_new_conflicts_from_roster_changes(self):
        p = Projection()
        a = p.evidence("a", "first", "yes", origin="book")
        b = p.evidence("b", "second", "no", origin="book")
        c = p.evidence("c", "third", "no", origin="test")
        p.case("reason", "plan", dict(sample=[a, b]))
        p.case("conflict", "plan", dict(sample=[a, b, c]))
        p.case("still", "plan", dict(sample=[a, c]))
        p.case("empty", "plan", dict(sample=[]))
        p.case("excluded", "plan", dict(sample=[]), excluded={"sample": "outside"})
        before = Study(p.ledger, SPEC).answer(without=["b"])
        p.case("late", "later", dict(sample=[a, b]))
        study = Study(p.ledger, SPEC)
        after = study.answer()
        result = compare_uncertainty(before, after)
        self.assertEqual(result["incomplete"], dict(both=1, reason_changed=[], gaps_changed=[]))
        self.assertEqual(result["unresolved"], dict(
            both=3, reason_changed=["reason"], gaps_changed=["reason", "conflict"],
            conflicts=[dict(before=[], after=["within"], ids=["reason"]),
                       dict(before=["between"], after=["within", "between"], ids=["conflict"])]))
        delta = compare(before, after)
        self.assertEqual(delta["uncertainty"], result)
        self.assertEqual(delta["added"], ["late"])
        self.assertEqual(delta["changed"], [])
        self.assertEqual(compare_uncertainty(after, before)["unresolved"]["both"], 3)
        self.assertIsNone(agreement_evidence(before, "excluded"))
        self.assertIsNone(agreement_evidence(before, "empty"))
        custom = study.answer(policy=decide)
        self.assertIsNone(compare_uncertainty(custom, after))
        self.assertNotIn("uncertainty", compare(custom, after))
        with self.assertRaisesRegex(ValueError, "declared agreement"):
            agreement_evidence(custom, "reason")
        all_items = Study(p.ledger, dict(SPEC, rule=dict(type="all", missing="gap")))
        report = compare_uncertainty(all_items.answer(without=[a]), all_items.answer(without=[b]))
        self.assertEqual(report, dict(incomplete=dict(both=4, gaps_changed=["reason", "conflict", "late"],
                                                      reason_changed=[])))

    def test_unattributed_values_can_contradict_but_never_confirm_a_quorum(self):
        p = Projection()
        for key, origin, year in (("a", "one", 1905), ("b", "two", 1905),
                                  ("signed-by-nobody", None, 1905), ("conflict", None, 1906)):
            p.evidence(key, "reports#" + key, year, origin=origin)
        p.case("bell", "schedule", {"sample": ["a", "b", "signed-by-nobody", "conflict"]})
        study = Study(p.ledger, SPEC)
        self.assertEqual(study.answer()["cases"]["bell"]["reason"], "conflicting observations")
        restored = study.answer(without=["conflict"])
        self.assertEqual(restored["cases"]["bell"]["value"], 1905)
        self.assertNotIn("conflict", restored["citations"])
        short = study.answer(without=["conflict", "b"])
        self.assertEqual(short["cases"]["bell"]["reason"], "1 independent source, need 2")

    def test_citation_changes_are_visible_even_when_both_records_are_unreadable(self):
        def study(page):
            p = Projection()
            p.evidence("gap", page, gap="smudged")
            p.case("item", "schedule", {"sample": ["gap", "absent"]})
            return Study(p.ledger, SPEC)

        old, current = study("page1"), study("page2")
        delta = compare(old.answer(), current.answer())
        self.assertEqual(delta["unchanged"], ["item"])
        self.assertIn("item", delta["details"])
        self.assertEqual(delta["evidence"], {"gap": [{"source": "page1"}, {"source": "page2"}]})
        self.assertEqual(current.answer(without=["gap"])["gap_sources"], {})

    def test_nested_conclusions_do_not_share_mutable_objects_with_the_index(self):
        p = Projection()
        for key in ("x", "y"):
            p.evidence(key, "report", {"labels": ["early"]}, origin=key)
        for key in ("s", "t"):
            p.evidence(key, "report", "plain", origin=key)
        p.case("row", "plan", {"sample": ["x", "y"]})
        p.case("flat", "plan", {"sample": ["s", "t"]})
        reads, read = [], type(p.ledger).__getitem__
        with mock.patch.object(type(p.ledger), "__getitem__", lambda h, key: reads.append(key) or read(h, key)):
            study = Study(p.ledger, SPEC)
            answer = study.answer()
        # Each case and each evidence row is decoded once, and what is given out is still the caller's own.
        self.assertEqual(reads, ["row", "flat", "x", "y", "s", "t"])
        answer["cases"]["row"]["value"]["labels"].clear()
        answer["citations"]["y"]["value"].clear()
        answer["citations"]["s"]["source"] = "elsewhere"
        again = study.answer()
        self.assertEqual(again["cases"]["row"]["value"], {"labels": ["early"]})
        self.assertEqual(again["cases"]["flat"]["value"], "plain")
        self.assertEqual(again["citations"]["y"], dict(value={"labels": ["early"]}, source="report", origin="y"))
        self.assertEqual(again["citations"]["s"], dict(value="plain", source="report", origin="s"))

    def test_comparison_preserves_json_types_in_values_and_custom_details(self):
        def study(value):
            p = Projection()
            p.evidence("x", "same page", {"marks": [value]}, origin="lab")
            p.case("row", "plan", {"sample": ["x"]})
            return Study(p.ledger, dict(SPEC, rule=dict(type="agreement", minimum=1)))

        for old, new in ((False, 0), (1, True), (0, 0.0), (-0.0, 0.0)):
            a, b = study(old), study(new)
            delta = compare(a.answer(), b.answer())
            self.assertEqual(delta["different_values"], ["row"])
            self.assertIn("row", delta["details"])
            self.assertIn("x", delta["evidence"])

            def answer(mark):
                return a.answer(policy=lambda *args: dict(state="covered", reason=None, notes=[mark]))

            delta = compare(answer(old), answer(new))
            self.assertEqual(delta["unchanged"], ["row"])
            self.assertIn("row", delta["details"])
            self.assertFalse(delta["evidence"])

    def test_invalid_questions_and_ambiguous_groups_fail_closed(self):
        for bad in (dict(SPEC, run="script"), dict(SPEC, examples=["x", "x"]), dict(SPEC, group=""),
                    dict(SPEC, input="../outside"), dict(SPEC, rule=dict(type="agreement", minimum=True)),
                    dict(SPEC, rule=dict(type="threshold", choices=["x", "x"], outcomes=["a", "b"], minimum=1))):
            with self.assertRaises(ValueError):
                validate(bad)
        for group in (["x", "x"], ["x", None], "x"):
            p = Projection()
            with self.assertRaises(ValueError):
                p.case("a", "plan", {"sample": group})
            p.ledger.add("a", "case", "plan", facts={"groups": {"sample": group}})
            with self.assertRaises(ValueError):
                Study(p.ledger, SPEC)
        with self.assertRaises(ValueError):
            evaluate(project(), SPEC, {"policy": "custom"})
