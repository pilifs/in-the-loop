"""Rehearse crossed anonymous choices and worker access without a provider."""
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

import duet
import recount
import recount_review as view
import packet
import providers
import test_caucus
import test_duet


class Recount(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parent = test_duet.Duet
        parent.setUpClass()
        cls.addClassCleanup(parent.doClassCleanups)
        output = parent.source.parent/"recount-run"

        def reply(cli,model,prompt,timeout):
            if cli=="claude":
                raise AssertionError("unexpected seat")
            code = "1"
            if "may switch" in prompt or "cast a third vote" in prompt or "KEEP Brief" in prompt:
                code = "KEEP"
            if "let it stand" in prompt:
                code = "MORE"
            if "number of votes for Brief" in prompt:
                code = "4" if "manuscripts_in_vote_order" in prompt else "3"
            if "OPEN the eight" in prompt:
                code = "OPEN" if "As critic" in prompt else "SKIP"
            if "Rewrite the entire manuscript" in prompt:
                code = "|".join(["duet revision"]*12)
            return providers.Reply(json.dumps(dict(choice=code,reason="Private recount")))

        with (patch.object(packet,"prepare",test_caucus.Caucus.prepare),
              patch("subprocess.check_output",return_value="cli"),
              patch.object(providers,"invoke",side_effect=reply),redirect_stdout(io.StringIO())):
            recount.run(output,None,10,4,parent.source,packet.pin(parent.source/"lock.json"),*parent.paths)
        cls.source,cls.paths = output/"recount",(parent.source,*parent.paths)
        review = view.Review(cls.source,packet.pin(cls.source/"lock.json"),*cls.paths)
        cls.plan = review.check()
        cls.raw = review.table()
        cls.earlier = parent.raw,*parent.earlier
        cls.h,cls.data = view.decode_rows(cls.raw,*cls.earlier)

    def test_identical_references_still_have_two_distinct_slots(self):
        from types import SimpleNamespace
        p = SimpleNamespace(original={0:["one","one"]},posts={
            k:SimpleNamespace(code="1",parents=["one","one"]) for k in duet.reads("before",0)})
        self.assertEqual(recount.card(p,0)["manuscripts_in_vote_order"],["Brief","Brief","File","File"]*2)
        p.posts["duetbefore1-0"].code = "?"
        self.assertEqual(recount.card(p,0)["manuscripts_in_vote_order"][0],"unclear")

    def test_only_selected_report_and_requested_votes_reach_the_peers(self):
        self.assertEqual(len(self.plan.posts),recount.maximum(10))
        self.assertNotIn(b"Private recount",self.raw+self.h.export())
        self.assertEqual(set(self.plan.shown.values()),set(recount.ARMS))
        for i in self.plan.active:
            t = self.data["cases"][i]["recount"]
            self.assertEqual(t["count"],4)
            reports = {k for keys in t["audits"].values() for k in keys}
            for arm,pair in t["audits"].items():
                for k in pair:
                    self.assertEqual(self.h["recount/report/"+k]["facts"]["exact"],arm=="named")
                    self.assertEqual(f"tallycard-{i}" in self.plan.posts[k].parents,arm=="named")
            released = t["audits"][t["shown"]][0]
            reports.remove(released)
            for post in self.plan.posts.values():
                self.assertTrue(reports.isdisjoint(post.parents))
            for j,k in enumerate(t["opening"][2:4]):
                parents = self.plan.posts[k].parents
                self.assertIn(released,parents)
                self.assertEqual(parents[4:],[] if j else t["before"]["reads"])
                self.assertNotIn(t["opening"][3-j],parents)
            self.assertFalse(set(t["before"]["reads"]).intersection(self.plan.posts[t["opening"][5]].parents))

    def test_seven_rewrites_with_compaction_and_gates(self):
        for i in self.plan.active:
            t = self.data["cases"][i]["recount"]
            rounds = t["rounds"]
            self.assertEqual(len(rounds),7)
            post = self.plan.posts[rounds[6]["ask"]]
            self.assertIn(rounds[5]["casetake"],post.parents)
            self.assertNotIn(rounds[4]["casetake"],post.parents)
            self.assertIn(t["opening"][5],post.parents)
            for r in rounds[:-1]:
                self.assertEqual(r["critic"] in post.controls,r["n"]>=4)
            self.assertEqual([recount.threshold(n) for n in range(1,7)],[0,0,0,1,2,2])

    def test_reject_missing_reply_and_false_card_length(self):
        lines = self.raw.splitlines(keepends=True)
        with self.assertRaisesRegex(ValueError,"missing turn"):
            view.decode_rows(b"".join(lines[:2]+lines[3:]),*self.earlier)
        for j,line in enumerate(lines):
            if line.startswith(b"recountauditnamed"):
                cols = line.split(b",")
                cols[4] = str(int(cols[4])+1).encode()
                lines[j] = b",".join(cols)
        with self.assertRaisesRegex(ValueError,"unexpected card size"):
            view.decode_rows(b"".join(lines),*self.earlier)
