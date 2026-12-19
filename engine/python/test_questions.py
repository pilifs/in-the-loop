"""Catalog operations over small checked histories. No project or installed binary needed."""
from copy import deepcopy
import json
import unittest

from itl_inference import Ledger, encode
from itl_questions import evaluate, validate


TRACE = dict(schema="itl-question/v1", title="Inputs?", operation="trace")
OVERVIEW = dict(TRACE, operation="overview")
STUDY = dict(schema="itl-inference-study/v1", title="Changed?", operation="patterns",
             question=dict(kind="reading", by=["key"], arm="condition",
                           arms=["z", "a", "repeat"], measure="answer"),
             measures=["answer", "score"], compare=[["z", "repeat"], ["z", "a"]],
             examples=["two", "one"])


class Questions(unittest.TestCase):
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
