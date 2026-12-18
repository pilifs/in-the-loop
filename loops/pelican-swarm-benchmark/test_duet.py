"""Rehearse crossed anonymous choices and worker access without a provider."""
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

import duet
import duet_review as view
import packet
import providers
import test_caucus
import test_crossing


class Duet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parent = test_crossing.Crossing
        parent.setUpClass()
        cls.addClassCleanup(parent.doClassCleanups)
        output = parent.source.parent/"duet-run"

        def reply(cli,model,prompt,timeout):
            if cli=="claude":
                raise AssertionError("unexpected seat")
            code = "1"
            if "may switch" in prompt or "cast a third vote" in prompt or "KEEP Brief" in prompt:
                code = "KEEP"
            if "let it stand" in prompt:
                code = "MORE" if "As critic," in prompt else "DONE"
            if "Before drafting" in prompt:
                code = "SKIP" if "duet revision" in prompt else "OPEN"
            if "Rewrite the entire manuscript" in prompt:
                code = "|".join(["duet revision"]*12)
            return providers.Reply(json.dumps(dict(choice=code,reason="Private duet")))

        with (patch.object(packet,"prepare",test_caucus.Caucus.prepare),
              patch("subprocess.check_output",return_value="cli"),
              patch.object(providers,"invoke",side_effect=reply),redirect_stdout(io.StringIO())):
            duet.run(output,None,10,4,parent.source,packet.pin(parent.source/"lock.json"),*parent.paths)
        cls.source,cls.paths = output/"duet",(parent.source,*parent.paths)
        review = view.Review(cls.source,packet.pin(cls.source/"lock.json"),*cls.paths)
        cls.plan = review.check()
        cls.raw = review.table()
        cls.earlier = parent.raw,*parent.earlier
        cls.h,cls.data = view.decode_rows(cls.raw,*cls.earlier)

    def test_reverse_positions_and_separate_the_held_out_panel(self):
        self.assertEqual(len(self.plan.posts),duet.maximum(10))
        self.assertNotIn(b"Private duet",self.raw+self.h.export())
        for i in self.plan.active:
            t = self.data["cases"][i]["duet"]
            for when in view.WHEN:
                votes = [self.h["duet/read/"+k]["facts"] for k in t[when]["reads"]]
                self.assertEqual([v["pick"] for v in votes],[1,1,2,2]*2)
                self.assertTrue(all(v["initial"] and v["input"] for v in votes))
            for post in self.plan.posts.values():
                self.assertFalse(set(t["after"]["reads"]).intersection(post.parents))
            self.assertEqual(t["after"]["books"],[t["before"]["books"][0]]*2)

    def test_author_lookup_is_specific_to_one_round(self):
        for i in self.plan.active:
            t = self.data["cases"][i]["duet"]
            first,second,third,fourth = t["rounds"]
            posts = self.plan.posts
            self.assertEqual(posts[first["edit"]].parents[:8],t["before"]["reads"])
            self.assertTrue(set(t["before"]["reads"]).isdisjoint(posts[second["edit"]].parents))
            self.assertNotIn(first["casekeep"],posts[third["lookup"]].parents)
            self.assertIn(third["critic"],posts[fourth["ask"]].controls)
            self.assertNotIn(second["critic"],posts[third["ask"]].controls)

    def test_reject_inconsistent_repeats_and_missing_turns(self):
        lines = self.raw.splitlines(keepends=True)
        row = lines[2].split(b",")
        row[4] = b"1"
        for bad,error in ((lines[:2]+[b",".join(row)]+lines[3:],"inconsistent identical"),
                          (lines[:2]+lines[3:],"missing turn")):
            with self.assertRaisesRegex(ValueError,error):
                view.decode_rows(b"".join(bad),*self.earlier)

    def test_questions_recompute_the_scope_and_keep_the_examples_filter_separate(self):
        import duet_question
        from itl_inference import encode
        data = view.compact(self.data)
        c = data["cases"][0]
        t = c["duet"]
        def fragment(k):
            return (f"#duet1={self.h.revision}&story={c['id']}&turn={k}&when=before"
                    "&axis=order&room=&texts=&filter=none")
        q = dict(format="pelican-duet/1",question="Did the first manuscript always win?",
                 view=fragment(t["before"]["reads"][0]),other=fragment(t["before"]["books"][0]))
        result = duet_question.answer(self.h,data,encode(q))
        self.assertEqual(len(result["views"]),2)
        for v in result["views"]:
            self.assertTrue(v["in_scope"])
            self.assertEqual(v["counts"]["factors"][1]["edges"]["changed"],8)
        for before,after in (("room=","room=11"),("order","wrong"),("none","none&texts="),
                             ("before&","afterwards&"),(self.h.revision,"other")):
            with self.assertRaises(ValueError):
                duet_question.answer(self.h,data,encode(dict(q,view=q["view"].replace(before,after))))

    def test_policy_replay_requires_the_first_new_request(self):
        import duet_question
        data = view.compact(self.data)
        self.assertEqual(len(duet_question.compare(data)),72)
        self.assertEqual(duet_question.replay(data)["selected"]["retained"],2)
        t = data["cases"][0]["duet"]
        for settings,keys in ((dict(access="never"),[t["rounds"][0]["edit"]]),
                              (dict(access="always"),[t["rounds"][1]["edit"]]),
                              (dict(poll="both"),[*t["after"]["reads"],t["final"]])):
            row = duet_question.replay(data,**settings)["stories"][0]
            self.assertEqual(row["unsupported"],keys)
            self.assertNotIn("ruling",row)

    def test_compact_page_is_limited_to_its_turns_and_escapes_private_text(self):
        data = view.compact(self.data)
        self.assertEqual(set(data["events"]),set(self.plan.posts) |
                         {b for c in data["cases"] for b in c["duet"]["before"]["books"]})
        page = self.source.parent/"duet.html"
        attack = "</script>test"
        view.write_page(page,dict(data,question=attack))
        html = page.read_text()
        self.assertNotIn(attack,html)
        embedded = json.loads(html.split('id="data">')[1].split("</script>")[0])
        self.assertEqual(embedded["question"],attack)
