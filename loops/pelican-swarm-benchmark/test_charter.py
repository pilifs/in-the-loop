"""Exercise reconsideration with anonymous reports and independent blind repeats."""
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

import charter
import charter_review as view
import packet
import providers
import test_accord


class Charter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parent = test_accord.Accord
        parent.setUpClass()
        cls.addClassCleanup(parent.doClassCleanups)
        output = parent.source.parent/"charter-run"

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
            if "As worker mediator reconsider" in prompt:
                code = "KEEP" if "Private accord" in prompt[-1200:] else "TAKE"
            elif "mediator's final memo" in prompt or "may switch sides" in prompt:
                code = "TAKE" if "As critic" in prompt else "KEEP"
            elif "answer both challenges" in prompt or "cast a third vote" in prompt:
                code = "KEEP"
            elif "let it stand" in prompt:
                code = next(polls,"DONE")
            elif "anonymous manuscript" in prompt:
                code = next(readers)
            elif "Rewrite the entire manuscript" in prompt:
                code = "|".join(["revised"]*12)
            return providers.Reply(json.dumps(dict(choice=code,reason="Private charter")))

        with (patch.object(packet,"prepare",prepare),patch("subprocess.check_output",return_value="cli"),
              patch.object(providers,"invoke",side_effect=reply),redirect_stdout(io.StringIO())):
            charter.run(output,None,10,1,parent.source,packet.pin(parent.source/"lock.json"),*parent.paths)
        d = output/"charter"
        review = view.Review(d,packet.pin(d/"lock.json"),parent.source,*parent.paths)
        cls.source,cls.paths = d,(parent.source,*parent.paths)
        cls.plan = review.check()
        cls.raw = review.table()
        cls.earlier = parent.raw,*parent.earlier
        cls.h,cls.data = view.decode_rows(cls.raw,*cls.earlier)

    def test_only_mediator_gets_grades_and_every_submission_is_read_again(self):
        self.assertNotIn(b"Private charter",self.raw+self.h.export())
        events = self.data["events"]
        for i in self.plan.active:
            c = self.data["cases"][i]
            t = c["charter"]
            self.assertEqual(t["old"],c["accord"]["vote"][1]["last"])
            papers = t["grades"][t["base"]]+t["grades"][t["proposal"]]
            hidden = {k for group in t["repeat"].values() for k in group}
            for book,grades in t["grades"].items():
                if book not in (t["base"],t["proposal"]):
                    hidden.update(grades)
                for left,right in zip(grades,t["repeat"][book],strict=True):
                    self.assertEqual(events[left]["agent"],events[right]["agent"])
                    for k in (left,right):
                        self.assertEqual(events[k]["parents"],[t["objection"],book])
                        self.assertEqual(events[k]["fields"],["review","choice"])
            for a in charter.ARMS:
                r = t[a][0]
                m = events[r["memo"]]
                self.assertEqual(m["parents"][-6:],papers)
                self.assertEqual(m["parents"][-12:-9],t["original"])
                self.assertEqual(m["fields"][-6:],["choice" if a=="marks" else "review"]*6)
                self.assertFalse(m["same"]["input"])
                self.assertEqual(events[r["left"]]["parents"],events[r["right"]]["parents"])
                self.assertEqual(events[r["chair"]]["parents"][-2:],[r["left"],r["right"]])
                self.assertEqual(events[t[a][1]["ask"]]["parents"][-1],r["last"])
                for row in t[a]:
                    keep = sum(events[row[k]]["code"]=="KEEP" for k in charter.VOTERS)>=2
                    self.assertEqual(row["last"],row["base"] if keep else row["edit"])
                    for s in view.stages(row["n"]):
                        if s!="memo":
                            self.assertTrue((hidden|set(papers)).isdisjoint(events[row[s]]["parents"]))
            self.assertTrue((hidden|set(papers)).isdisjoint(events[t["supervisor"]]["parents"]))
        self.assertEqual(self.h.watch_patterns(**view.QUESTION).summary()["excluded"],8)

    def test_catch_altered_opening_and_reader_fields(self):
        rows = self.raw.splitlines(keepends=True)
        with self.assertRaisesRegex(ValueError,"missing turn"):
            view.decode_rows(b"".join(rows[:-1]),*self.earlier)
        for mark,field,value,error in ((b"amarksmemo0-",-2,b"1111","worker comparison"),
                                       (b"astartagainone0-",4,b"1","different lengths"),
                                       (b"amarksleft0-",-1,b"5+1/64\n","phrase origins|overlap")):
            j = next(j for j,line in enumerate(rows) if line.startswith(mark))
            cells = rows[j].split(b",")
            cells[field] = value
            with self.assertRaisesRegex(ValueError,error):
                view.decode_rows(b"".join(rows[:j]+[b",".join(cells)]+rows[j+1:]),*self.earlier)

    def test_changed_policy_stops_on_each_required_turn(self):
        import charter_policy as policy
        result = policy.compare(self.data)
        self.assertEqual(len(result["policies"]),72)
        self.assertEqual(result["selected"]["retained"],2)
        self.assertTrue(any(p["new_ballot"] for p in result["policies"]))
        for row in policy.replay(self.data,"never")["stories"]:
            t = next(c["charter"] for c in self.data["cases"] if c["id"]==row["story"])
            self.assertEqual(row["unsupported"],[t[a][1]["ask"] for a in charter.ARMS])
            self.assertNotIn("ruling",row)
        for change in ({"cap":1.0},{"rule":"unknown"},{"keep":"typo"}):
            with self.assertRaises(ValueError):
                policy.replay(self.data,**change)

    def test_only_new_triples_from_the_six_reports_count(self):
        from types import SimpleNamespace as Row
        reports = ["x","y","z","u","v","w"]
        p = Row(answers={k:Row(value="YES",reason="same three words | new shared phrase" if k in "xv"
                                else "no match") for k in reports},
                posts={"amarksmemo0-0":Row(parents=["earlier",*reports])})
        p.answers["earlier"] = Row(value="Same THREE words",reason="")
        self.assertEqual(view.match_ids(p,0),{("new","shared","phrase"):(1,17)})

    def test_question_preserves_two_scopes_and_replays_only_existing_choices(self):
        import charter_question as question
        from itl_inference import encode
        i = self.plan.active[0]
        c = self.data["cases"][i]
        r = c["charter"]["marks"][0]
        ref = (f"#charter1={self.h.revision}&story={c['id']}&turn={r['memo']}&step=0"
               "&when=0&test=reversed&prior=&texts=&marks=&kept=&pick=&room=&filter=")
        alternate = ref.replace(r["memo"],r["chair"])+"&keep=never&rule=either&cap=3"
        record = dict(format="pelican-charter/1",question="</script> Inspect both",view=alternate,other=ref)
        result = question.answer(self.h,self.data,encode(record))
        earlier,later = result["views"]
        self.assertNotIn("policy",earlier)
        self.assertEqual(later["path"]["status"],"debate")
        self.assertEqual(earlier["turn"],r["memo"])
        self.assertEqual(later["input"]["id"],"prompt/"+r["chair"])
        self.assertEqual(later["counts"],self.h.watch_patterns(**view.QUESTION).directions())
        for other in (alternate,ref+"&when=1",ref.replace(self.h.revision,"old"),
                      ref.replace("marks=&","marks=mistake&"),ref.replace(r["memo"],"missing")):
            with self.assertRaises(ValueError):
                question.answer(self.h,self.data,encode(dict(record,other=other)))
        with self.assertRaises(ValueError):
            question.answer(self.h,self.data,b"x"*32769)

    def test_shared_page_quotes_imported_text(self):
        path = self.source.parent/"question.html"
        text = "</script> A review"
        view.write_page(path,dict(self.data,question=text))
        page = path.read_text()
        self.assertNotIn(text,page)
        raw = page.split('id="data">')[1].split("</script>")[0]
        self.assertEqual(json.loads(raw)["question"],text)
