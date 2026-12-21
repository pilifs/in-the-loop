"""Check first stops, omitted crews, orders, masked handoffs and fresh negotiations."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import recess
import recess_review as view
import rooms
import test_reserve
import test_rivals
from itl_inference import Ledger, encode, pin


def stops(raw):
    # Reserve's first three polls are advisory. Changing them cannot change dispatch.
    for n in (1,3):
        for k in recess.polls(0,n):
            s = k.encode()+b",1,"
            assert s+b"MORE,MORE" in raw
            raw = raw.replace(s+b"MORE,MORE",s+b"DONE,DONE")
    return raw


def trial(parent,*earlier):
    review = SimpleNamespace(workflow="recess",parent=SimpleNamespace(digest=pin(parent)),
                             initial={},events={},h=Ledger())

    def batch(turns):
        replies = {}
        for k,t in turns.items():
            event = f"{t.agent.name}-{k}-1"
            value = plan.posts[k].options[0] if plan.posts[k].options else "private"
            if recess.form(t)=="manuscript":
                value = "|".join([k]*12)
            if k.startswith("recessauditnotes") or k.startswith("arecessleft1"):
                value = "TAKE"
            if k.startswith("recessreadlate2"):
                value = "?"
            replies[k] = rooms.studio.Contribution(event,value,"private")
            raw = encode([t.task,[t0.value for t0 in t.parents]])
            review.initial[k] = pin(raw)
            review.events[event] = dict(started=len(review.events),seconds=0.5,ok=True,
                                        error="",input_sha256=pin(raw))
            review.h.add("prompt/"+event,"prompt","fixture",facts=dict(bytes=len(raw)))
        return replies

    _,_,p = view.prior.reconstruct(parent,*earlier)
    for k in (*p.previous,*p.parent.previous):
        p.answers[k] = rooms.studio.Contribution(k,"|".join([k]*12),"private")
    agents = rooms.studio.roster("mixed","swarm",10)
    plan = review.plan = view.Schedule(agents,p,recess.SEED,batch)
    plan.play()
    return view.Review.table(review)


class Recess(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_reserve.Reserve.setUpClass()
        cls.sources = stops(test_reserve.Reserve.raw),test_reserve.Reserve.parent,b"parent"
        with patch.object(view.prior.prior.prior,"reconstruct",test_rivals.previous):
            cls.raw = trial(*cls.sources)
            cls.h,data = view.decode_rows(cls.raw,*cls.sources)
        cls.data = view.compact(data)
        cls.t = cls.data["cases"][0]["recess"]

    def test_first_agreement_and_other_crew(self):
        self.assertEqual(len(self.data["cases"]),1)
        self.assertEqual(self.t["prior"]["n"],1)
        for i,n in ((1,1),(2,0)):
            self.assertEqual(self.h[f"recess/cut/story-{i:04}"]["facts"]["round"],n)
        self.assertNotIn(b"private",self.raw)
        self.assertLess(len(self.raw.splitlines())-2,recess.maximum(10))
        with patch.object(view.prior.prior.prior,"reconstruct",test_rivals.previous):
            self.assertRaisesRegex(ValueError,"joint early stop",trial,test_reserve.Reserve.raw,*self.sources[1:])

    def test_matched_order_and_missing_ballot(self):
        for when in recess.TIMES:
            for j,k in enumerate(self.t["reads"][when]):
                old = self.t["origin"]
                end = self.t["terminal"] if when=="late" else self.t["prior"]["last"]
                row = self.h["recess/ballot/"+k]
                self.assertEqual(self.data["events"][k]["parents"],[old,end] if j<2 else [end,old])
                if when=="late" and j==1:
                    self.assertIn("endpoint",row["gaps"])
                else:
                    self.assertEqual(row["facts"]["endpoint"],j>=2)
        with patch.object(view.prior.prior.prior,"reconstruct",test_rivals.previous):
            for a,b in ((b",1111,",b",0111,"),(b"recessreadearly1",b"recessreadearly9")):
                self.assertIn(a,self.raw)
                self.assertRaises(ValueError,view.decode_rows,self.raw.replace(a,b,1),*self.sources)

    def test_context_stops_at_the_first_poll_and_releases_one_pair(self):
        t,e = self.t,self.data["events"]
        for role in recess.PEERS:
            x,y = [e[t["audits"][a][role][0]] for a in recess.ARMS]
            self.assertEqual(x["parents"],y["parents"])
            self.assertEqual(x["fields"],["review"]*2+["choice"]*5)
            self.assertEqual(y["fields"],["review"]*7)
            self.assertEqual(x["parents"][-2:],recess.polls(0,1))
            self.assertEqual(x["task"],y["task"])
        self.assertEqual(e[t["opening"][2]]["parents"],t["before"]["books"]+t["opening"][:2])
        for r in t["rounds"]:
            self.assertEqual(e[r["ask"]]["parents"][:12],t["before"]["books"]+t["opening"])
            self.assertEqual(e[r["challenge"]]["parents"][-2:],[r["casekeep"],r["casetake"]])
            self.assertEqual(e[r["answer"]]["parents"][-1],r["challenge"])
            self.assertEqual(self.h["recess/outcome/"+r["edit"]]["facts"]["submitted"],t["last"])

    def test_reopen_controls_and_three_variable_replay(self):
        import recess_question as q
        self.assertEqual(len(q.compare(self.data)),108)
        t = self.t
        view1 = f"#recess1={self.h.revision}&story=story-0001&turn={t['reads']['early'][0]}"
        view1 += "&shown=&texts=&room=&filter=early"
        scenario = "&display=chosen&keep=unanimous&poll=both&cap=4"
        doc = dict(format="pelican-recess/1",question="Does that agreement survive?",
                   other=view1,view=view1+scenario)
        raw = encode(doc)
        answer = q.answer(self.h,self.data,raw)
        self.assertEqual(answer,next(q.answers(self.h,self.data,[raw])))
        first,second = answer["views"]
        self.assertEqual(first["path"]["status"],"same")
        self.assertEqual(second["path"]["status"],"vote")
        self.assertEqual(second["path"]["unsupported"],[t["rounds"][0][s] for s in recess.PEERS])
        self.assertEqual(first["ballots_by_minimum"][2]["matches"]["right"],dict(low=0,high=1))
        self.assertEqual(len(first["ballots"]),8)
        for invalid in (view1+"&texts=same",view1.replace(self.h.revision,"wrong"),view1.replace("0001","0002")):
            self.assertRaises(ValueError,q.answer,self.h,self.data,encode(dict(doc,view=invalid)))
        with TemporaryDirectory() as folder:
            page = Path(folder)/"recess.html"
            bad = "</script><script>unknown()"
            view.write_page(page,dict(self.data,example=bad))
            self.assertNotIn(bad,page.read_text())
