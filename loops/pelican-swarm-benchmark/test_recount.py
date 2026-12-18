"""Rehearse the mediator count, peer access and editorial choices without a provider."""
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
                code = "|".join(["recount revision"]*12)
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

    def test_policy_replay_stops_at_each_changed_input(self):
        import recount_question as questions
        from copy import deepcopy
        data = deepcopy(view.compact(self.data))
        self.assertEqual(len(questions.compare(data)),324)
        self.assertEqual(questions.replay(data)["selected"]["retained"],2)
        t = data["cases"][0]["recount"]
        for settings,unsupported in (
                (dict(memo="named" if t["shown"]=="raw" else "raw"),t["opening"][:2]),
                (dict(access="always"),[t["opening"][3]]),
                (dict(access="never"),[t["opening"][2]]),
                (dict(cap=5),[t["final"]])):
            cut = questions.replay(data,**settings)["stories"][0]
            self.assertEqual(cut["unsupported"],unsupported)
            self.assertNotIn("ruling",cut)
        # Stop with a split poll at five. A single MORE would require a fresh debate.
        sixth = t["rounds"][5]["ask"]
        t["rounds"] = t["rounds"][:5]
        t["rounds"][-1]["again"] = False
        data["events"][t["rounds"][-1]["critic"]] = {"code":"DONE"}
        self.assertEqual(questions.replay(data,poll="either")["stories"][0]["unsupported"],[sixth])

    def test_saved_question_reopens_the_card_and_repeated_reports(self):
        import recount_question as questions
        from itl_inference import encode
        data = view.compact(self.data)
        c = data["cases"][0]
        t = c["recount"]
        def fragment(k):
            return (f"#recount1={self.h.revision}&story={c['id']}&turn={k}"
                    "&shown=&room=&texts=&filter=unknown")
        q = dict(format="pelican-recount/1",question="Which ballots did the mediator count?",
                 view=fragment(t["audits"]["raw"][0]),other=fragment(t["audits"]["named"][0]))
        result = questions.answer(self.h,data,encode(q))
        self.assertEqual(len(result["views"]),2)
        for v in result["views"]:
            self.assertTrue(v["in_scope"])
            self.assertEqual(v["counts"]["factors"][0]["edges"]["changed"],4)
            self.assertEqual(v["card"]["facts"]["names"],["Brief","Brief","File","File"]*2)
        for a,b in (("room=","room=11"),("shown=","shown=wrong"),("unknown","none"),
                    ("room=","room=&room="),(self.h.revision,"old")):
            with self.assertRaises(ValueError):
                questions.answer(self.h,data,encode(dict(q,view=q["view"].replace(a,b))))

    def test_shared_page_escapes_text_and_keeps_only_the_selected_events(self):
        data = view.compact(self.data)
        t = data["cases"][0]["recount"]
        self.assertIn(t["before"]["reads"][0],data["events"])
        self.assertNotIn(next(iter(self.plan.parent.logs.values()))[-1],data["events"])
        page = self.source.parent/"recount.html"
        attack = "</script>test"
        view.write_page(page,dict(data,question=attack))
        html = page.read_text()
        self.assertNotIn(attack,html)
        embedded = json.loads(html.split('id="data">')[1].split("</script>")[0])
        self.assertEqual(embedded["question"],attack)
