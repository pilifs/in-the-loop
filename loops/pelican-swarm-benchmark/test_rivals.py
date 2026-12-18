"""Exercise a full two-crew debate without replaying 23 earlier sessions."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import clinic
from itl_inference import Ledger, encode, pin
import rivals
import rivals_question as questions
import rivals_review as view
import rooms


def previous(raw):
    h = Ledger()
    data = dict(cases=[],events={})
    agents = rooms.studio.roster("mixed","swarm",10)
    p = rooms.Rooms(agents,1,None)
    p.active,p.old = [0,1],p.word
    p.objection,p.previous,p.proposals,p.original = {},{},{},{}
    p.heads,p.chiefs = p.heads[:1],p.chiefs[:1]
    for i in p.active:
        p.members[i].append(p.members[i][0])
        base = p.objection[i] = f"old-{i}"
        p.original[i] = [base,base]
        proposal = p.proposals["pact",4,i] = f"rewrite-{i}"
        p.previous[proposal] = base
        old = dict(n=4,target="1",protect="2",base=base)
        for s in view.PREVIOUS[1:]:
            old[s] = rivals.key("pact",s,4,i)
        for field in view.PREVIOUS:
            k = old[field]
            value = "|".join(["incumbent"]*12) if field=="base" else "1"
            p.answers[k] = rooms.studio.Contribution(k,value,"private")
            p.posts[k] = SimpleNamespace(controls=[])
            data["events"][k] = dict(id=k)
            h.add("post/"+k,"post","fixture")
        check = clinic.inspect(p.answers[base].value,p.word[i],p.old[i])
        data["events"][base]["check"] = dict(check,words=12)
        data["cases"].append(dict(id=f"story-{i+1:04}",room=1,events=[],old=p.old[i],
                                  word=p.word[i],pact=dict(rounds=[{}, {}, {}, old])))
    return h,data,p


class Rivals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _,_,p = previous(b"parent")
        review = SimpleNamespace(workflow="rivals",parent=SimpleNamespace(digest=pin(b"parent")),
                                 initial={},events={},h=Ledger())

        def batch(turns):
            replies = {}
            for k,t in turns.items():
                event = f"{t.agent.name}-{k}-1"
                value = plan.posts[k].options[0] if plan.posts[k].options else "private"
                if rivals.form(t)=="manuscript":
                    value = "|".join([k]*12)
                replies[k] = rooms.studio.Contribution(event,value,"private")
                review.initial[k] = t.task
                review.events[event] = dict(started=len(review.events),seconds=0.5,ok=True,
                                            error="",input_sha256=pin(t.task.encode()))
                review.h.add("prompt/"+event,"prompt","fixture",facts=dict(bytes=100))
            return replies

        agents = rooms.studio.roster("mixed","swarm",10)
        plan = review.plan = view.Schedule(agents,p,rivals.SEED,batch)
        plan.play()
        cls.raw = view.Review.table(review)
        with patch.object(view.prior,"reconstruct",previous):
            cls.h,data = view.decode_rows(cls.raw,b"parent")
        cls.data = view.compact(data)

    def test_rivals_and_only_their_selected_exchange_reach_the_debate(self):
        self.assertEqual(len(self.raw.splitlines())-2,rivals.maximum(10))
        self.assertNotIn(b"private",self.raw)
        events = self.data["events"]
        held = set()
        for c in self.data["cases"]:
            t = c["rivals"]
            log = [t["prior"][s] for s in view.PREVIOUS]
            self.assertEqual(len(set(t["ids"].values())),16)
            self.assertEqual(t["scenes"][t["rounds"][-1]["edit"]],"G"*12)
            for arm in rivals.ARMS:
                for peer in rivals.PEERS:
                    for k in t["audits"][arm][peer]:
                        self.assertEqual(events[k]["parents"],log)
                        self.assertTrue(events[k]["same"]["input"])
                        self.assertFalse(events[k]["same"]["choice"])
                        if k not in t["before"]["books"]:
                            held.add(k)
            for k in t["opening"][2:4]:
                self.assertEqual(events[k]["parents"],log+t["before"]["books"])
            for r in t["rounds"]:
                self.assertEqual(events[r["challenge"]]["parents"][-2:],[r["casekeep"],r["casetake"]])
                self.assertEqual(events[r["answer"]]["parents"][-1],r["challenge"])
                for field in ("left","right"):
                    self.assertEqual(events[r[field]]["parents"][-1],r["answer"])
        self.assertEqual(len(held),12)
        self.assertTrue(all(held.isdisjoint(e.get("parents",[])+e.get("controls",[])) for e in events.values()))

    def test_reject_inconsistent_repeat_and_spread_labels(self):
        with patch.object(view.prior,"reconstruct",previous):
            for old,new in ((b",1101,",b",1111,"),(b"G"*12,b"H"*12)):
                self.assertIn(old,self.raw)
                with self.assertRaises(ValueError):
                    view.decode_rows(self.raw.replace(old,new),b"parent")

    def test_opening_attribution_requires_both_rivals_and_the_submitted_words(self):
        t = self.data["cases"][0]["rivals"]
        x,y = t["before"]["books"]
        labels = dict(t["scenes"])
        labels[t["prior"]["base"]] = labels[y]
        final = t["rounds"][0]["edit"]
        labels[final] = labels[y][0]+labels[x][1:]
        c = dict(id="one",rivals=dict(t,scenes=labels,start=x,last=final))
        h = Ledger()
        for k in ("rivals/spreads/one","prompt/"+t["rounds"][0]["ask"],"post/"+t["final"]):
            h.add(k,"test","test")
        view.reuse(h,c,list(t["ids"]),lambda k:"test")
        facts = h["rivals/reuse/one"]["facts"]
        self.assertEqual(facts["positions"],[1])
        self.assertEqual(facts["earlier"],[1])

    def test_pinned_questions_stop_at_the_two_unsent_challenges(self):
        d = self.data
        c = d["cases"][0]
        t = c["rivals"]
        other = next(a for a in rivals.ARMS if a!=t["shown"])
        self.assertEqual(len(questions.compare(d)),108)
        self.assertEqual(questions.replay(d)["selected"]["retained"],2)
        v = (f"#rivals1={self.h.revision}&story={c['id']}&turn={t['opening'][2]}"
             "&shown=&room=&texts=&filter=shift")
        question = dict(format="pelican-rivals/1",question="Who else could meet both?",other=v,
                        view=v+f"&display={other}&keep=single&poll=both&cap=4")
        raw = encode(question)
        result = questions.answer(self.h,d,raw)
        self.assertEqual(next(questions.answers(self.h,json.loads(encode(d)),[raw])),result)
        first,second = result["views"]
        self.assertEqual(len(first["readings"]),8)
        self.assertEqual(len(first["handed"]),2)
        self.assertEqual(second["path"]["unsupported"],t["opening"][2:4])
        self.assertNotIn("ruling",second["path"])
        for bad in (v+"&cap=4",v+"&shown=protect",v.replace("shift","invented")):
            with self.assertRaises(ValueError):
                questions.answer(self.h,d,encode(dict(question,view=bad)))

    def test_private_page_escapes_comments(self):
        data = deepcopy(self.data)
        k = data["cases"][0]["rivals"]["opening"][0]
        injection = "</script><script>unsafe()"
        data["events"][k]["reason"] = injection
        with TemporaryDirectory() as root:
            page = Path(root)/"private.html"
            view.write_page(page,data)
            html = page.read_text()
        self.assertNotIn(injection,html)
        self.assertEqual(json.loads(html.split('id="data">')[1].split("</script>")[0]),data)
