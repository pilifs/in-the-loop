"""Check exact controls, worker cross-examination and incomplete repeat readings."""
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

import caucus
import caucus_review as view
import packet
import providers
import test_charter


class Caucus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parent = test_charter.Charter
        parent.setUpClass()
        cls.addClassCleanup(parent.doClassCleanups)
        output = parent.source.parent/"caucus-run"

        def prepare(kit,directory,contract):
            card = directory/"assignment.md"
            card.write_text("Test assignment")
            contract["inputs"] = dict(assignment=packet.pin(card))
            return card.read_text(), []

        polls = iter(["MORE","MORE","DONE","MORE"]*4)
        readers = iter(["YES","NO","YES","NO"]*30)

        def reply(cli,model,prompt,timeout):
            if cli=="claude":
                raise AssertionError("unexpected seat")
            code = "1"
            if "mediator's final memo" in prompt:
                code = "TAKE" if "As critic" in prompt else "KEEP"
            elif "answer both challenges" in prompt or "cast a third vote" in prompt:
                code = "KEEP"
            elif "vote again after" in prompt or "binding third vote" in prompt:
                code = "TAKE"
            elif "may switch sides" in prompt:
                code = "KEEP"
            elif "let it stand" in prompt:
                code = next(polls,"DONE")
            elif "anonymous manuscript" in prompt:
                code = next(readers)
            elif "Rewrite the entire manuscript" in prompt:
                code = "|".join(["revised again"]*12)
            return providers.Reply(json.dumps(dict(choice=code,reason="Private caucus")))

        with (patch.object(packet,"prepare",prepare),patch("subprocess.check_output",return_value="cli"),
              patch.object(providers,"invoke",side_effect=reply),redirect_stdout(io.StringIO())):
            caucus.run(output,None,10,1,parent.source,packet.pin(parent.source/"lock.json"),*parent.paths)
        d = output/"caucus"
        review = view.Review(d,packet.pin(d/"lock.json"),parent.source,*parent.paths)
        cls.source,cls.paths = d,(parent.source,*parent.paths)
        cls.plan = review.check()
        cls.raw = review.table()
        cls.earlier = parent.raw,*parent.earlier
        cls.h,cls.data = view.decode_rows(cls.raw,*cls.earlier)
        cls.prepare,cls.reply = staticmethod(prepare),staticmethod(reply)

    def test_only_two_peers_get_reports_and_only_binding_votes_choose(self):
        self.assertNotIn(b"Private caucus",self.raw+self.h.export())
        events = self.data["events"]
        for i in self.plan.active:
            c = self.data["cases"][i]
            t = c["caucus"]
            self.assertEqual(t["old"],c["charter"]["marks"][0]["last"])
            reports = t["grades"][t["base"]]+t["grades"][t["proposal"]]
            seen = set()
            for j,s in enumerate(caucus.INITIAL[:2]):
                before = events[t["original"][j]]
                x,y = (events[t[a][0][s]] for a in caucus.ARMS)
                self.assertEqual(x["parents"],before["parents"])
                self.assertEqual(y["parents"],[*x["parents"][:-1],*reports,x["parents"][-1]])
                self.assertEqual(y["fields"][-7:],["review"]*7)
                seen.add(y["id"])
            self.assertEqual(seen,{k for k in self.plan.posts if set(events[k]["parents"])&set(reports)})
            for a in caucus.ARMS:
                first = t[a][0]
                self.assertEqual(events[first["judge"]]["parents"][-2:],[first["scout"],first["guard"]])
                self.assertEqual(events[first["answer"]]["parents"][-1],first["challenge"])
                self.assertEqual(events[first["left"]]["parents"][-1],first["answer"])
                self.assertTrue(first["initial_keep"])
                self.assertFalse(first["kept"])
                self.assertEqual(events[t[a][1]["ask"]]["parents"][-1],t["proposal"])
                self.assertEqual(len(t["repeat"][t[a][1]["edit"]]),3)
                if len(t[a])==3:
                    self.assertEqual(t["repeat"][t[a][2]["edit"]],[])
        self.assertEqual(len(self.h.patterns(**view.SWITCHES)["same"]),4)

    def test_reject_false_control_missing_vote_and_changed_projection(self):
        rows = self.raw.splitlines(keepends=True)
        with self.assertRaisesRegex(ValueError,"missing turn"):
            view.decode_rows(b"".join(rows[:-1]),*self.earlier)
        for mark,field,value,error in ((b"aclosedscout0-",4,b"100","control request"),
                                       (b"aopenguard0-",-2,b"1111","worker comparison"),
                                       (b"aclosedjudge0-",-1,b"5+1/64\n","overlap|phrase origins")):
            j = next(j for j,line in enumerate(rows) if line.startswith(mark))
            cells = rows[j].split(b",")
            cells[field] = value
            with self.assertRaisesRegex(ValueError,error):
                view.decode_rows(b"".join(rows[:j]+[b",".join(cells)]+rows[j+1:]),*self.earlier)

    def test_replay_holds_advisory_votes_fixed_and_stops_before_new_answers(self):
        import caucus_policy as policy
        result = policy.compare(self.data)
        self.assertEqual(len(result["policies"]),72)
        self.assertEqual(result["selected"]["retained"],2)
        for row in policy.replay(self.data,"never")["stories"]:
            t = next(c["caucus"] for c in self.data["cases"] if c["id"]==row["story"])
            self.assertEqual(row["unsupported"],[t[a][1][s] for a in caucus.ARMS
                                                  for s in ("critic","defender")])
            self.assertNotIn("ruling",row)
        with self.assertRaises(ValueError):
            policy.replay(self.data,cap=True)

    def test_recompute_both_views_and_constrain_sources_to_the_selected_stories(self):
        import caucus_question as q
        from itl_inference import encode
        c = self.data["cases"][self.plan.active[0]]
        t = c["caucus"]
        ref = (f"#caucus1={self.h.revision}&story={c['id']}&turn={t['closed'][0]['scout']}&step=0"
               "&when=0&test=initial_reversed&prior=&texts=&closed=&kept=&pick=&room=&split=&turncoat=&retry=&filter=")
        alternate = ref.replace("aclosedscout","aopenscout")+"&keep=majority&rule=either&cap=3"
        raw = dict(format="pelican-caucus/1",question="Inspect both",view=alternate,other=ref)
        record = q.answer(self.h,self.data,encode(raw))
        self.assertEqual(record["revision"],self.h.revision)
        self.assertEqual(q.reports(self.data,record["views"]),
                         ["post/"+k for b in (t["base"],t["proposal"]) for k in t["grades"][b]])
        earlier,later = record["views"]
        self.assertNotIn("policy",earlier)
        self.assertEqual(later["policy"]["cap"],3)
        self.assertEqual(earlier["counts"],self.h.watch_patterns(**view.QUESTION).directions())
        for other in (alternate,ref+"&turncoat=false",ref.replace("split=","split=yes"),
                      ref.replace("caucus1","charter1"),ref.replace(self.h.revision,"old")):
            with self.assertRaises(ValueError):
                q.answer(self.h,self.data,encode(dict(raw,other=other)))
        with self.assertRaises(ValueError):
            q.validate(dict(view.QUESTION,where=dict(step="first",split=1)))

    def test_never_interpret_supplied_writing_as_markup(self):
        path = self.source.parent/"caucus.html"
        text = "</script> A review"
        view.write_page(path,dict(self.data,question=text))
        page = path.read_text()
        self.assertNotIn(text,page)
        raw = page.split('id="data">')[1].split("</script>")[0]
        self.assertEqual(json.loads(raw)["question"],text)

    def test_partial_hearing_keeps_arguments_failures_and_unattempted_slots_separate(self):
        import caucus_policy
        root = self.source.parent/"cut"
        parent,*before = self.paths

        def stop(cli,model,prompt,timeout):
            if "Last two entries are incumbent then proposal." in prompt:
                return providers.Reply(error="provider limit")
            return self.reply(cli,model,prompt,timeout)

        with (patch.object(packet,"prepare",self.prepare),patch("subprocess.check_output",return_value="cli"),
              patch.object(providers,"invoke",side_effect=stop),redirect_stdout(io.StringIO())):
            with self.assertRaisesRegex(RuntimeError,"provider limit"):
                caucus.run(root,None,10,1,parent,packet.pin(parent/"lock.json"),*before)
        d = root/"caucus"
        self.assertFalse((d/"lock.json").exists())
        digest = view.pin(view.encode(view.snapshot(d)))
        with self.assertRaisesRegex(ValueError,"wrong interruption pin"):
            view.Review(d,"old",*self.paths)
        review = view.Review(d,digest,*self.paths)
        plan = review.check()
        raw = review.table()
        h,data = view.decode_rows(raw,*self.earlier)
        self.assertTrue(data["caucusInterrupted"])
        self.assertEqual(set(data["caucusMissing"]),plan.missing)
        failed,*unobserved = data["caucusMissing"]
        self.assertTrue(unobserved)
        self.assertEqual(h["prompt/"+failed]["facts"]["capture"],"prepared")
        self.assertFalse(h["caucus/"+failed+"/1"]["facts"]["selected"])
        for k in unobserved:
            self.assertEqual(h["post/"+k]["mode"],"gap")
            self.assertEqual(h["prompt/"+k]["mode"],"gap")
            self.assertFalse(data["events"][k]["attempts"])
            self.assertTrue(all(rel=="references" for rel,*_ in h["prompt/"+k]["links"]))
        result = caucus_policy.replay(data)
        self.assertEqual(result["selected"]["interrupted"],2)
        self.assertEqual(result["selected"]["retained"],0)
        for r in result["stories"]:
            self.assertNotIn("ruling",r)
            self.assertEqual(r["unsupported"],data["caucusMissing"])
            for a in caucus.ARMS:
                row = h[f"caucus/first/{a}/{r['story']}"]
                self.assertTrue(row["facts"]["proposal_only"])
                self.assertIn("pick",row["gaps"])
        with self.assertRaisesRegex(ValueError,"interruption differs"):
            view.decode_rows(raw.replace(b"-interruption",b"",1),*self.earlier)
        with self.assertRaisesRegex(ValueError,"planned slot"):
            view.decode_rows(raw.replace(b",0,-,-,-,-,-,-,-,-,unobserved",b",8,-,-,-,-,-,-,-,-,unobserved",1),
                             *self.earlier)
