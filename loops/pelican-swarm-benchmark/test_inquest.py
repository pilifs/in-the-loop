"""Exercise the entire worker handoff on ten seats with a local responder."""
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

import packet
import providers
import test_caucus
import test_witness
import inquest


class Inquest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parent = test_witness.Witness
        parent.setUpClass()
        cls.addClassCleanup(parent.doClassCleanups)
        output = parent.source.parent/"inquest-run"

        def reply(cli,model,prompt,timeout):
            if cli=="claude":
                raise AssertionError("unexpected seat")
            code = "1"
            if "may switch" in prompt or "cast a third vote" in prompt or "KEEP Brief" in prompt:
                code = "KEEP"
            if "let it stand" in prompt:
                code = "MORE"
            if "choose ONE ballot" in prompt:
                code = "3" if "As critic choose" in prompt else "invalid"
            if "Which book did that one ballot" in prompt:
                code = "FILE" if "checked_pick" in prompt else "BRIEF"
            if "Rewrite the entire manuscript" in prompt:
                code = "|".join(["inquest revision"]*12)
            return providers.Reply(json.dumps(dict(choice=code,reason="Private inquest")))

        with (patch.object(packet,"prepare",test_caucus.Caucus.prepare),
              patch("subprocess.check_output",return_value="cli"),
              patch.object(providers,"invoke",side_effect=reply),redirect_stdout(io.StringIO())):
            inquest.run(output,None,10,4,parent.source,packet.pin(parent.source/"lock.json"),*parent.paths)
        cls.source,cls.paths = output/"inquest",(parent.source,*parent.paths)
        cls.earlier = parent.raw,*parent.earlier
        import inquest_review as view
        review = view.Review(cls.source,packet.pin(cls.source/"lock.json"),*cls.paths)
        cls.plan = review.check()
        cls.raw = review.table()
        import gc
        del review
        gc.collect()
        cls.h,cls.data = view.decode_rows(cls.raw,*cls.earlier)

    def test_full_schedule(self):
        self.assertEqual(len((self.source/"events.jsonl").read_bytes().splitlines()),inquest.maximum(10))

    def test_one_lookup_and_one_shared_answer_per_peer(self):
        self.assertNotIn(b"Private inquest",self.raw+self.h.export())
        self.assertEqual(set(self.plan.shown.values()),set(inquest.ARMS))
        sealed = set()
        for i in self.plan.active:
            t = self.data["cases"][i]["inquest"]
            log = [*t["before"]["books"],t["memo"],*t["prior"][:2],f"verifiedtotal-{i}",t["prior"][2]]
            for peer,request in t["lookups"].items():
                self.assertEqual(self.plan.posts[request].parents,log)
                for arm in inquest.ARMS:
                    extra = []
                    if peer=="critic":
                        extra.append(t["before"]["reads"][2])
                        if arm=="named":
                            extra.append(inquest.checked(i,peer))
                    for k in t["audits"][arm][peer]:
                        post = self.plan.posts[k]
                        self.assertEqual(post.parents,log+[request]+extra)
                        self.assertIn(request,post.controls)
                        row = self.h["inquest/reading/"+k]
                        self.assertEqual(row["facts"]["handed"],k in t["opening"])
                        if k not in t["opening"]:
                            sealed.add(k)
                        if peer=="critic":
                            self.assertEqual(row["facts"]["exact"],arm=="named")
                            self.assertTrue(row["facts"]["reverse"])
                        else:
                            self.assertEqual(row["gaps"]["exact"],"no valid request")
            self.assertEqual(self.h["post/"+inquest.checked(i,"critic")]["facts"],
                             dict(ballot=3,checked_pick="File"))
            log.extend([*t["lookups"].values(),*t["opening"][:2]])
            for k in t["opening"][2:4]:
                self.assertEqual(self.plan.posts[k].parents,log)
            for r in t["rounds"]:
                self.assertIn(t["opening"][6],self.plan.posts[r["ask"]].parents)
        self.assertEqual(len(sealed),12)
        for post in self.plan.posts.values():
            self.assertTrue(sealed.isdisjoint(post.parents+post.controls))

    def test_reject_wrong_size_for_checked_name(self):
        import inquest_review as view
        lines = self.raw.splitlines(keepends=True)
        for j,line in enumerate(lines):
            if line.startswith(b"inquestauditnamedcritic"):
                cells = line.split(b",")
                cells[4] = str(int(cells[4])+1).encode()
                lines[j] = b",".join(cells)
        with self.assertRaisesRegex(ValueError,"unexpected name size"):
            view.decode_rows(b"".join(lines),*self.earlier)

    def test_question_includes_both_peers_and_preserves_unknown_references(self):
        import inquest_question as q
        import inquest_review as view
        from itl_inference import encode
        d = view.compact(self.data)
        self.assertEqual(len(q.compare(d)),108)
        self.assertEqual(q.replay(d)["selected"]["retained"],2)
        for c in d["cases"]:
            t = c["inquest"]
            other = "named" if t["shown"]=="raw" else "raw"
            changed = q.path(t,d["events"],other,"majority","either",4)
            self.assertEqual(changed["unsupported"],t["opening"][2:4])
            self.assertNotIn("ruling",changed)
            self.assertEqual(q.path(t,d["events"],"chosen","majority","staged",4)["unsupported"],[t["final"]])

            def fragment(k):
                return (f"#inquest1={self.h.revision}&story={c['id']}&turn={k}"
                        "&shown=&room=&texts=&filter=overlooked")

            question = dict(format="pelican-inquest/1",question="Did both peers open the same vote?",
                            view=fragment(t["prior"][2]),other=fragment(t["opening"][0]))
            reply = q.answer(self.h,d,encode(question))
            self.assertEqual(next(q.answers(self.h,d,[encode(question)])),reply)
            for v in reply["views"]:
                self.assertEqual(len(v["original"]),8)
                self.assertTrue(all(item["facts"]["input"] for item in v["original"]))
                b = v["exact"]["factors"][0]["bounds"]
                self.assertEqual((b["complete"]["net"],b["low"],b["high"]),(4,0,8))
                self.assertEqual([r["facts"]["code"] for r in v["lookups"]],["3","?"])
            for bad in ("&room=0","&room=11","&room=1&room=2"):
                with self.assertRaises(ValueError):
                    q.answer(self.h,d,encode(dict(question,view=question["view"].replace("&room=",bad))))

    def test_page_preserves_the_prior_votes_and_escapes_private_answers(self):
        from copy import deepcopy
        import inquest_review as view
        data = deepcopy(view.compact(self.data))
        t = data["cases"][0]["inquest"]
        for k in (*t["prior"],*t["before"]["reads"]):
            self.assertIn(k,data["events"])
        self.assertNotIn(self.plan.parent.history[self.plan.active[0]][-1],data["events"])
        path = self.source.parent/"inquest.html"
        injection = "</script><script>unsafe()"
        data["events"][t["opening"][0]]["reason"] = injection
        view.write_page(path,data)
        html = path.read_text()
        self.assertNotIn(injection,html)
        self.assertEqual(json.loads(html.split('id="data">')[1].split("</script>")[0]),data)
