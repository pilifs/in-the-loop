"""Replay parallel debates without giving either side the control reply."""
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

import packet
import providers
import quorum
import quorum_policy
import quorum_review as view
import test_caucus


class Quorum(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parent = test_caucus.Caucus
        parent.setUpClass()
        cls.addClassCleanup(parent.doClassCleanups)
        output = parent.source.parent/"quorum-run"

        def reply(cli,model,prompt,timeout):
            if cli=="claude":
                raise AssertionError("unexpected seat")
            code = "1"
            if "As critic, expose" in prompt:
                code = "TAKE"
            elif "As defender, take" in prompt:
                code = "TAKE" if "lead response" in prompt else "KEEP"
            elif "binding" in prompt or "KEEP" in prompt:
                code = "KEEP"
            if "let it stand" in prompt:
                code = "MORE"
            if "anonymous manuscript" in prompt:
                code = "YES"
            if "Rewrite the entire manuscript" in prompt:
                code = "|".join(["quorum revision"]*12)
            reason = "lead response" if "As critic, expose" in prompt else "Private quorum"
            return providers.Reply(json.dumps(dict(choice=code,reason=reason)))

        with (patch.object(packet,"prepare",parent.prepare),patch("subprocess.check_output",return_value="cli"),
              patch.object(providers,"invoke",side_effect=reply),redirect_stdout(io.StringIO())):
            quorum.run(output,None,10,4,parent.source,packet.pin(parent.source/"lock.json"),*parent.paths)
        d = output/"quorum"
        cls.source,cls.paths = d,(parent.source,*parent.paths)
        review = view.Review(d,packet.pin(d/"lock.json"),*cls.paths)
        cls.plan = review.check()
        cls.raw = review.table()
        cls.earlier = parent.raw,*parent.earlier
        cls.h,cls.data = view.decode_rows(cls.raw,*cls.earlier)

    def test_control_is_held_out_and_both_paths_reason_from_their_own_scout(self):
        self.assertEqual(len(self.plan.posts),quorum.maximum(10))
        self.assertNotIn(b"Private quorum",self.raw+self.h.export())
        events = self.data["events"]
        for i in self.plan.active:
            t = self.data["cases"][i]["quorum"]
            x,y = (events[t[a][0]["scout"]] for a in quorum.ARMS)
            self.assertEqual(x["parents"],events[t["echo"]]["parents"])
            self.assertEqual(y["parents"],x["parents"]+[t["lead"]])
            self.assertEqual((x["code"],y["code"]),("KEEP","TAKE"))
            for a in quorum.ARMS:
                r = t[a][0]
                self.assertEqual(events[r["challenge"]]["parents"][-2:],[t["lead"],r["scout"]])
                self.assertEqual(events[r["answer"]]["parents"][-1],r["challenge"])
                self.assertEqual(len(t[a]),3)
            held = {t["echo"],*(k for trio in t["grades"].values() for k in trio)}
            self.assertFalse(any(held.intersection(post.parents) for post in self.plan.posts.values()))
        self.assertEqual(len(self.h.patterns(**view.QUESTION)["changed"]),2)

    def test_reject_missing_turn_impossible_start_and_false_equality(self):
        rows = self.raw.splitlines(keepends=True)
        with self.assertRaisesRegex(ValueError,"missing turn"):
            view.decode_rows(b"".join(rows[:-1]),*self.earlier)
        for mark,field,value,error in ((b"quorumecho-",4,b"100","disclosure"),
                                       (b"areplyscout0-",15,b"1111","worker comparison"),
                                       (b"asoloedit2-",14,b"0/1/1/1/1","prerequisites")):
            j = next(j for j,line in enumerate(rows) if line.startswith(mark))
            cells = rows[j].split(b",")
            cells[field] = value
            with self.assertRaisesRegex(ValueError,error):
                view.decode_rows(b"".join(rows[:j]+[b",".join(cells)]+rows[j+1:]),*self.earlier)

    def test_policy_cuts_before_a_replacement_debate(self):
        result = quorum_policy.compare(self.data)
        self.assertEqual(len(result["policies"]),72)
        self.assertEqual(result["selected"]["retained"],2)
        for row in quorum_policy.replay(self.data,"never")["stories"]:
            t = next(c["quorum"] for c in self.data["cases"] if c["id"]==row["story"])
            self.assertEqual(row["unsupported"],[t[a][1]["ask"] for a in quorum.ARMS])
            self.assertNotIn("ruling",row)

    def test_word_matches_distinguish_positions_invalid_books_and_identical_rejections(self):
        import quorum_scenes as scenes
        book = ["Feathers fly"]*12
        rejected = [*book[:11],"Ring!"]
        new = ["Other",*book[1:11],"ring."]
        x,y,z,bad = scenes.project("|".join(parts) for parts in (book,rejected,new,new[:11])).split("+")
        self.assertEqual(scenes.compare(x,y,z),[12])
        self.assertEqual(scenes.compare(x,x,z),[])
        self.assertIsNone(scenes.compare(x,y,bad))
        with self.assertRaisesRegex(ValueError,"invalid spread identity"):
            scenes.check(["a"],"2"*12,{}, {}, {})
        counts = dict(beats=12,words=24,changed=[1])
        with self.assertRaisesRegex(ValueError,"contradict"):
            scenes.check(["a","b"],x+"+"+y,{},dict.fromkeys("ab",dict(check=counts)),{"b":"a"})

    def test_saved_question_recomputes_both_sides_and_rejects_changed_scope(self):
        import quorum_question
        from itl_inference import encode
        c = self.data["cases"][self.plan.active[0]]
        ref = (f"#quorum1={self.h.revision}&story={c['id']}&turn={c['quorum']['solo'][0]['scout']}"
               "&step=0&when=0&test=agrees&prior=&texts=&solo=&kept=&pick=&room=&opening=&echo=&retry=&filter=")
        other = ref.replace("asoloscout","areplyscout")+"&keep=majority&rule=both&cap=2"
        raw = dict(format="pelican-quorum/1",question="Inspect both",view=other,other=ref)
        record = quorum_question.answer(self.h,self.data,encode(raw))
        earlier,later = record["views"]
        self.assertEqual(earlier["counts"],self.h.watch_patterns(**view.QUESTION).directions())
        self.assertNotIn("policy",earlier)
        self.assertEqual(later["policy"]["retained"],2)
        self.assertEqual(later["opening_agreement"]["agreed"],dict(solo=0,echo=0,reply=2))
        self.assertEqual(later["policy_scope"]["retained"],2)
        self.assertEqual(quorum_question.critics(self.data,record["views"]),["post/"+c["quorum"]["lead"]])
        for bad in (other,ref+"&echo=false",ref.replace("quorum1","caucus1"),ref.replace(self.h.revision,"old")):
            with self.assertRaises(ValueError):
                quorum_question.answer(self.h,self.data,encode(dict(raw,other=bad)))

    def test_export_treats_all_supplied_text_as_data(self):
        path = self.source.parent/"quorum.html"
        text = "</script> A review"
        view.write_page(path,dict(self.data,question=text))
        page = path.read_text()
        self.assertNotIn(text,page)
        raw = page.split('id="data">')[1].split("</script>")[0]
        self.assertEqual(json.loads(raw)["question"],text)
