"""Evidence, independent assessments, and change over observation windows."""
from io import BytesIO
import json
from pathlib import Path
import unittest

from itl_inference import Ledger, encode, pin

CASES = Path(__file__).resolve().parents[2] / "briefs/artifacts/getintheloop-discovery-north-star/cases.json"


def fixture(data, *, withheld=False):
    h = Ledger()
    for r in data["cases"][:4]:
        fields = {k: v for k, v in r.items() if v is not None and not k.endswith("_gap") and k != "id"}
        gaps = {k[:-4]: v for k, v in r.items() if k.endswith("_gap")}
        if withheld and r["id"] == "A":
            del fields["reply"]
            gaps["reply"] = "withheld"
        h.add(r["id"], "case", "synthetic", facts=fields, gaps=gaps)
    return h


def query(h):
    return h.search("case", "reply", "eq", "unsupported_layout")


class Inference(unittest.TestCase):
    def test_match_controls_without_collapsing_repeats_or_losing_gaps(self):
        h = Ledger()
        def add(key, case, arm, verdict):
            h.add(key, "decision", "fixture", facts=dict(case=case, arm=arm, verdict=verdict))
        add("a", 0, "left", 0)
        add("b", 0, "right", False)
        add("c", 1, "right", 7)
        add("d", 1, "left", 7)
        add("e", 2, "left", "only")
        add("f", 3, "left", None)
        add("g", 3, "right", 7)
        add("h", 4, "different", 7)
        add("i", None, "left", 7)
        q = dict(kind="decision", by=["case"], arm="arm", left="left", right="right", measure="verdict")
        result = h.pairs(**q)
        self.assertEqual([len(result[k]) for k in ("changed","same","unresolved","excluded","unknown")],
                         [1, 1, 2, 1, 1])
        self.assertEqual(result["changed"][0]["left"][0]["id"], "a")
        self.assertEqual(result["unresolved"][1]["left"][0]["gap"], "unavailable")
        self.assertEqual(len(h.pairs(**q, where={"case": 1})["excluded"]), 6)
        note = h.review(q, reviewer="worker", cites=[("b", "verdict")], interpretation="different types",
                        challenge="schema change?", experiment="recover versions")
        self.assertEqual(h.verify(note, expected=pin(note))["answer"], result)
        add("late", 0, "right", 0)
        self.assertEqual(len(h.pairs(**q)["unresolved"]), 3)
        self.assertEqual(len(result["changed"]), 1)
        with self.assertRaises(ValueError):
            h.verify(note, expected=pin(note))
        with self.assertRaises(ValueError):
            h.pairs(**dict(q, by=["arm"]))

    def test_changed_population_and_missing_evidence(self):
        data = json.loads(CASES.read_bytes())
        h = fixture(data)
        first = h.export()
        watch = query(h)
        self.assertEqual(watch.update(), 4)
        before = watch.answer()
        self.assertEqual(before["matches"], ["A", "D"])
        self.assertEqual(before["excluded"], ["B"])
        self.assertEqual(list(before["unknown"]), ["C"])
        self.assertEqual(h.search("case", "observed_calls", "ge", 12).answer()["matches"], ["A", "B", "C"])
        missing = fixture(data, withheld=True)
        self.assertEqual(query(missing).answer()["matches"], ["D"])
        self.assertEqual(query(missing).answer()["unknown"]["A"], "withheld")
        self.assertNotEqual(h.revision, missing.revision)
        self.assertEqual(fixture(data).revision, h.revision)
        self.assertFalse(h.trace("B")["later"])
        h.add("E", "case", "later", facts=data["cases"][4], links=[("uses", "B", "variant-B@1")])
        self.assertEqual(h.trace("B")["later"], ["E"])
        self.assertEqual(watch.update(), 1)
        self.assertEqual(watch.update(), 0)
        self.assertEqual(watch.answer(), query(Ledger.read(BytesIO(h.export()), expected=h.revision)).answer())
        self.assertEqual(query(Ledger.read(BytesIO(first), expected=before["revision"])).answer(), before)
        self.assertEqual(before["excluded"], ["B"])

    def test_supplied_is_distinct_from_ancestry_and_unknown(self):
        data = json.loads(CASES.read_bytes())
        h = fixture(data)
        h.add("memory@1", "memory", "T1", facts={"text": "The caller launched."},
              links=[("from", "A", "check"), ("from", "A", "artifact")])
        h.add("opaque@1", "compaction", "T2", mode="opaque",
              links=[("from", "memory@1", "boundary"), ("from", "B", "declared reason")])
        for c, capture in zip(data["contexts"], ["complete"]*3 + ["reference", "unavailable"]):
            links = [(k, parent, c["request_source"]) for k in ("available", "selected", "included")
                     for parent in c[k] or []]
            h.add(c["id"], "attempt", "local", facts={"capture": capture}, links=links)
            self.assertEqual(h.trace(c["id"])["included"], c["included"])
        self.assertEqual([r["id"] for r in h.trace("K4")["path"]], ["A","B","memory@1","opaque@1","K4"])
        self.assertEqual(len(h.trace("K2")["path"]), 1)
        self.assertNotEqual(*h.compare("K1", "K2")["links"])
        self.assertEqual(h.trace("K5")["included"], None)
        with self.assertRaises(ValueError):
            h.add("lie", "attempt", "test", facts={"capture": "unavailable"},
                  links=[("included", "A", "retrieval")])

    def test_reviewers_can_disagree_and_only_explicit_advice_enters_history(self):
        data = json.loads(CASES.read_bytes())
        h = fixture(data)
        answer = query(h).answer()
        for view in data["assessments"]:
            raw = h.review(answer["question"], reviewer=view["reviewer"], interpretation=view["interpretation"],
                           challenge=view["challenge"], experiment="fresh control",
                           cites=[c.split(".") for c in view["cites"]])
            self.assertEqual(h.verify(raw, expected=pin(raw))["answer"], answer)
        fake = json.loads(raw)
        fake["answer"]["matches"].remove("D")
        with self.assertRaises(ValueError):
            h.verify(encode(fake), expected=pin(encode(fake)))
        fake["cites"] = [["C", "reply"]]
        with self.assertRaisesRegex(ValueError, "citation"):
            h.verify(encode(fake), expected=pin(encode(fake)))
        self.assertEqual(h.revision, answer["revision"])
        advice = h.advice(raw, expected=pin(raw))
        h.add("next", "attempt", "test", facts={"capture":"complete"}, links=[("included", advice, "pushed")])
        self.assertEqual(h.trace("next")["included"], ["advice/" + pin(raw)])

    def test_verified_span_unknown_links_and_corrupt_history(self):
        h = Ledger()
        facts = dict(text="été a")
        h.add("start", "source", "human", facts=facts)
        facts["text"] = "bad"
        self.assertEqual(h["start"]["facts"]["text"], "été a")
        for parent, span in (("start", [0, 0, 6]), ("future", [0, 0, 5]), ("start", [-1, 0, 1])):
            with self.assertRaises(ValueError):
                h.add("copy", "extract", "worker", facts=dict(text="été"), mode="derived",
                      links=[("span", parent, "utf8", span)])
        h.add("copy", "extract", "worker", facts=dict(text="été"), mode="derived",
              links=[("span", "start", "utf8", [0, 0, 5])])
        with self.assertRaises(ValueError):
            Ledger.read(BytesIO(h.export().replace(b"human", b"other")), expected=h.revision)
        with self.assertRaises(ValueError):
            Ledger.read(BytesIO(h.export()[:-1]), expected=h.revision)
        with self.assertRaises(ValueError):
            Ledger.read(BytesIO(h.export().replace(b'"id":', b'"id":"a","id":')), expected=h.revision)


if __name__ == "__main__":
    unittest.main()
