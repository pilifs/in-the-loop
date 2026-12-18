"""Keep early answers, unseen alternatives and blind judgments separately checkable."""
import json
from pathlib import Path
import runpy
import unittest

import packet
import room_review as view
import room_watch
import test_room_check


class Reader(unittest.TestCase):
    def fixture(self):
        other = test_room_check.Rooms()
        self.addCleanup(other.doCleanups)
        d = other.fixture()
        return d, other.reopen(d, packet.pin(d/"lock.json"))

    def test_only_checked_projections_cross_the_public_boundary(self):
        _, review = self.fixture()
        raw = view.extract(review)
        h,data = view.decode_rows(raw)
        self.assertEqual(len(h),3*len(review.answers))
        for body in (raw,h.export(),view.page(data)):
            self.assertNotIn(b"Private argument",body)
        for i,c in enumerate(data["cases"]):
            first = [f"{stage}-{i}" for stage in ("draft","object1","reply1")]
            latest = [f"{stage}-{i}" for stage in ("edit1","object2","reply2")]
            for arm in view.rooms.ARMS:
                k = f"{arm}-{i}"
                self.assertEqual([x[1] for x in h["prompt/"+k]["links"]],
                                 ["post/"+x for x in (latest if arm=="short" else first+latest)])
                self.assertEqual([x[1] for x in h[k]["links"][1:]], ["post/"+x for x in first+latest])
            self.assertEqual(c["pick"],review.plan.order[i][0])
            self.assertEqual(c["rounds"],4 if c["selected"] else 2)
        for malformed in (raw.replace(b"blind-0,1,1,",b"blind-0,1,99,"),
                          raw.replace(b"full-0,1,-,1,0,0,0,0,0,0",b"full-0,1,-,1,0,0,0,0,1,1"),
                          raw.replace(b"vote4-",b"vote6-"),raw.split(b"question-")[0], raw+b"\n"):
            with self.assertRaises(ValueError):
                view.decode_rows(malformed)

    def test_echo_and_distinct_pair_checks(self):
        self.assertEqual(view.check("Ding! | dinghy | ding-ding","ding"), (3,1,0,2))
        self.assertEqual(view.check("hop| |hop","hop"), (0,1,0,1))
        self.assertEqual(view.pairs("A big | bird", "Big bird"), {("a","big"), ("big","bird")})
        self.assertEqual(view.pairs("A big","bird"),{("a","big")})
        _,review = self.fixture()
        a = review.plan.answers
        a["object1-0"].value = "Blue bird sings"
        a["reply1-0"].reason = "Little blue bird"
        a["reply2-0"].reason = "Blue bird"
        a["short-0"].value = "Little blue|bird sings"
        a["full-0"].value = "Little | blue | bird"
        _, data = view.decode_rows(view.extract(review))
        full,short = (data["events"][k+"-0"]["check"] for k in ("full","short"))
        self.assertEqual((full["earlier"],full["reused"],full["within"]),(2,1,0))
        self.assertEqual((short["earlier"],short["reused"],short["within"]),(2,2,2))

    def test_live_comparison_retains_earlier_missing_records(self):
        d,review = self.fixture()
        w = room_watch.Watch(json.loads((d/"contract.json").read_bytes()))
        for line in (d/"events.jsonl").read_bytes().splitlines(keepends=True):
            w.accept(line)
            if len(w.h)==10:
                before = w.report()
        self.assertEqual(before["comparisons"]["draft/edit1"]["cases"]["unresolved"],10)
        result = w.report()
        self.assertEqual(result["failed"],1)
        self.assertEqual(result["comparisons"]["draft/edit1"]["cases"]["same"],10)
        h,_ = view.decode_rows(view.extract(review))
        for q in result["comparisons"].values():
            self.assertEqual(q["directions"],h.watch_pairs(**q["question"]).directions()["directions"])

    def test_stopping_policy_never_credits_an_unseen_panel(self):
        _,review = self.fixture()
        a = review.plan.answers
        for k,i in (("draft",0),("edit1",1)):
            word = review.plan.word[i]
            a[f"{k}-{i}"].value = "|".join([word]+["oh"]*10+[word])
        _,data = view.decode_rows(view.extract(review))
        report = runpy.run_path(str(Path(__file__).parent/"room-study/policies.py"))["report"]
        result = report(data,early=True,passing="keep",missing="blind")
        self.assertEqual(len(result["policies"]),40)
        self.assertEqual(result["stories"][0]["source"],"draft-0")
        self.assertEqual(result["stories"][1]["source"],"edit1-1")
        self.assertEqual(result["selected"]["passed"],2)
        self.assertEqual(result["selected"]["calls"],86)

    def test_revision_follows_the_chosen_path_and_separates_competing_arguments(self):
        _,review = self.fixture()
        p = review.plan
        i = p.finalists[0]
        k = f"edit3-{i}"
        old = view.previous(p,p.posts[k])
        self.assertEqual(old,f"{p.order[i][0]}-{i}")
        p.answers[old].value = "Peach pit | dusk"
        p.answers[f"object3-{i}"].value = "silver sky"
        p.answers[f"reply3-{i}"].value = "sky wing"
        p.answers[f"reply3-{i}"].reason = "silver sky"
        p.answers[k].value = "Peach pit! | silver sky wing"
        self.assertEqual(view.movement(p,k),(1,0,1,1))
        h,data = view.decode_rows(view.extract(review))
        self.assertEqual(h[k]["facts"]["previous"],old)
        self.assertEqual(data["events"][k]["check"]["changed"],1)
        self.assertEqual(data["events"][k]["check"]["both"],1)

    def test_three_identical_texts_cannot_count_as_three_different_stories(self):
        _,review = self.fixture()
        raw = view.extract(review)
        h,data = view.decode_rows(raw)
        self.assertEqual(h["blind-0"]["facts"]["distinct"],1)
        self.assertEqual(data["events"]["blind-0"]["identities"],"111")
        self.assertEqual(view.identities(["A","B","A"]),"121")
        self.assertEqual(view.identities(["A","a","a "]),"123")
        for bad in (raw.replace(b",111,",b",211,"),
                    raw.replace(b"full-0,1,-,1,0,0,0,",b"full-0,1,-,1,1,0,1,")):
            with self.assertRaises(ValueError):
                view.decode_rows(bad)

    def test_leading_word_does_not_rewrite_the_worker_decision(self):
        self.assertEqual(view.leading("AGAINST",("AGAIN",)),"?")
        self.assertEqual(view.leading(" again. but ask first",("AGAIN",)),"AGAIN")
        _,review = self.fixture()
        i = review.plan.finalists[0]
        k = f"vote4-{i}"
        review.plan.answers[k].value = "AGAIN? Ask first"
        review.plan.posts[k].code = "?"
        raw = view.extract(review)
        h,data = view.decode_rows(raw)
        self.assertTrue(h[k]["facts"]["extra_round"])
        self.assertEqual(h["post/"+k]["facts"]["code"],"?")
        self.assertNotIn("leading",h["post/"+k]["facts"])
        self.assertNotIn(f"edit5-{i}", data["events"])
        self.assertEqual(data["cases"][i]["rounds"],4)
        with self.assertRaises(ValueError):
            view.decode_rows(raw.replace(b",AGAIN\n",b",UNKNOWN\n"))
