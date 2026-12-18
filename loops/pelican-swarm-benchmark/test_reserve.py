"""Two complete crews using local votes and checked Rivals projections."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import reserve
import reserve_review as view
import rooms
import test_rivals
from itl_inference import Ledger, encode, pin


def trial(parent,mode="mixed"):
    review = SimpleNamespace(workflow="reserve",card=b"same",parent=SimpleNamespace(digest=pin(parent),card=b"same"),
                             initial={},events={},h=Ledger())

    def batch(turns):
        replies = {}
        for k,t in turns.items():
            event = f"{t.agent.name}-{k}-1"
            value = plan.posts[k].options[0] if plan.posts[k].options else "private"
            if reserve.form(t)=="manuscript":
                value = "|".join([k]*12)
            if "request" in k and (mode=="skip" or (mode=="mixed" and "defender" in k)):
                value = "SKIP"
            if "choose" in k and ("swap" in k or mode=="all"):
                value = "TAKE"
            if "two0" in k:
                value = "NO"
            replies[k] = rooms.studio.Contribution(event,value,"private")
            review.initial[k] = pin(encode([t.task,[t0.value for t0 in t.parents]]))
            review.events[event] = dict(started=len(review.events),seconds=0.5,ok=True,
                                        error="",input_sha256=review.initial[k])
            review.h.add("prompt/"+event,"prompt","fixture",facts=dict(bytes=100))
        return replies

    _,_,p = view.prior.reconstruct(parent,b"parent")
    # The public predecessor retains labels. Restore the fixture words to write new masks.
    for k in p.previous:
        p.answers[k] = rooms.studio.Contribution(k,"|".join([k]*12),"private")
    agents = rooms.studio.roster("mixed","swarm",10)
    plan = review.plan = view.Schedule(agents,p,reserve.SEED,batch)
    plan.play()
    return view.Review.table(review)


class Reserve(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_rivals.Rivals.setUpClass()
        cls.parent = test_rivals.Rivals.raw
        with patch.object(view.prior.prior,"reconstruct",test_rivals.previous):
            cls.raw = trial(cls.parent)
            cls.h,data = view.decode_rows(cls.raw,cls.parent,b"parent")
        cls.data = view.compact(data)

    def test_invitations_change_only_the_nominated_slots(self):
        events = self.data["events"]
        self.assertNotIn(b"private",self.raw)
        for c in self.data["cases"]:
            t = c["reserve"]
            x,y = t["original"]
            for a,b in t["branches"].items():
                self.assertEqual(events[b["opening"][2]]["parents"][-2:],b["books"])
                self.assertEqual(events[b["opening"][3]]["parents"][-2:],b["books"])
                for k in b["reads"]:
                    self.assertEqual(events[k]["parents"][-1],b["start"])
                    self.assertTrue(events[k]["same"]["initial"])
                    self.assertFalse(events[k]["same"]["choice"])
                if a=="plain":
                    self.assertEqual(b["books"],[x,y])
                    self.assertEqual(b["invites"],{})
                    continue
                d = b["invites"]["defender"]
                self.assertIsNone(d["decision"])
                r = b["invites"]["critic"]
                self.assertEqual(events[r["decision"]]["parents"][-2:],[r["request"],r["offer"]])
                self.assertIn(r["decision"],events[b["opening"][2]]["controls"])
                self.assertNotIn(r["decision"],events[b["opening"][2]]["parents"])
                self.assertEqual(b["books"],[r["offer"] if a=="swap" else x,y])
            for r in t["rounds"]:
                self.assertEqual(events[r["ask"]]["parents"][6:16],t["opening"])
                for b in t["branches"].values():
                    self.assertTrue(set(b["reads"]).isdisjoint(events[r["ask"]]["parents"]))

    def test_all_open_or_all_skip(self):
        with patch.object(view.prior.prior,"reconstruct",test_rivals.previous):
            for mode,n in (("all",300),("skip",292)):
                raw = trial(self.parent,mode)
                self.assertEqual(n,len(raw.splitlines())-2)
                _,data = view.decode_rows(raw,self.parent,b"parent")
                for c in data["cases"]:
                    t = c["reserve"]
                    expected = mode=="skip"
                    for a in ("repeat","swap"):
                        self.assertEqual(t["branches"][a]["books"]==t["original"],expected)
                self.assertEqual(reserve.maximum(10),300)

    def test_control_card_and_table_integrity(self):
        def run(n,extra=b""):
            return SimpleNamespace(card=b"Limit %d credits"%n+extra,contract=dict(credits=n))
        self.assertEqual(view.compare_card(run(50),run(60)),"credits")
        self.assertRaises(ValueError,view.compare_card,run(50),run(60,b"!"))
        with patch.object(view.prior.prior,"reconstruct",test_rivals.previous):
            for old,new in ((b",identical\n",b",other\n"),(b",OPEN,",b",SKIP,"),(b",1101,",b",1111,")):
                self.assertIn(old,self.raw)
                self.assertRaises(ValueError,view.decode_rows,self.raw.replace(old,new,1),self.parent,b"parent")

    def test_choice_of_another_recorded_opening_stops_at_first_new_challenge(self):
        import reserve_question as q
        data = self.data
        self.assertEqual(len(q.compare(data)),144)
        self.assertEqual(q.replay(data)["selected"]["retained"],2)
        c = data["cases"][0]
        t = c["reserve"]
        other = next(a for a in reserve.ARMS if a!=t["shown"])
        k = t["branches"][other]["opening"][2]
        v = f"#reserve1={self.h.revision}&story={c['id']}&turn={k}&shown=&room=&texts=&filter=opened"
        question = dict(format="pelican-reserve/1",question="Who asked to replace their book?",other=v,
                        view=v+f"&display={other}&keep=single&poll=both&cap=4")
        raw = encode(question)
        answer = q.answer(self.h,data,raw)
        self.assertEqual(answer,next(q.answers(self.h,data,[raw])))
        first,second = answer["views"]
        self.assertEqual(len(first["readings"]),8)
        self.assertEqual([r["facts"]["initial"] for r in first["peers"]],list("112"))
        self.assertEqual(second["path"]["unsupported"],[t["rounds"][0]["ask"]])
        self.assertEqual(second["path"]["book"],t["branches"][other]["books"][0])
        self.assertNotIn("ruling",second["path"])
        self.assertRaises(ValueError,q.answer,self.h,data,encode(dict(question,view=v+"&cap=4")))

    def test_observed_request_equality_is_local_and_checked(self):
        import paired_review
        events = self.data["events"]
        for c in self.data["cases"]:
            t = c["reserve"]
            first = [events[t["branches"][a]["opening"][2]]["comparison"] for a in reserve.ARMS]
            self.assertEqual([x["initial"] for x in first],list("112"))
            self.assertTrue(all(x["reason"]=="1" for x in first))
            keys = [t["branches"][a]["opening"][2] for a in reserve.ARMS]
            for invalid in ("111112111111","113113111111","111"):
                self.assertRaises(ValueError,paired_review.checked_identities,events,keys,invalid)
        html = "</script><script>unknown()"
        with TemporaryDirectory() as folder:
            page = Path(folder)/"reserve.html"
            view.write_page(page,dict(self.data,example=html))
            self.assertNotIn(html,page.read_text())
