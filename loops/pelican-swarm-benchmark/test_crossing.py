"""Replay the handoff and challenge the control, gates and word projections."""
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

import crossing
import crossing_review as view
import packet
import providers
import test_caucus
import test_quorum


class Crossing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parent = test_quorum.Quorum
        parent.setUpClass()
        cls.addClassCleanup(parent.doClassCleanups)
        output = parent.source.parent/"crossing-run"

        def reply(cli,model,prompt,timeout):
            if cli=="claude":
                raise AssertionError("unexpected seat")
            code = "1"
            if "may switch" in prompt or "cast a third vote" in prompt:
                code = "KEEP"
            if "let it stand" in prompt:
                code = "MORE"
            if "anonymous manuscript" in prompt:
                code = "YES"
            if "Rewrite the entire manuscript" in prompt:
                code = "|".join(["crossing revision"]*12)
            return providers.Reply(json.dumps(dict(choice=code,reason="Private crossing")))

        with (patch.object(packet,"prepare",test_caucus.Caucus.prepare),
              patch("subprocess.check_output",return_value="cli"),
              patch.object(providers,"invoke",side_effect=reply),redirect_stdout(io.StringIO())):
            crossing.run(output,None,10,4,parent.source,packet.pin(parent.source/"lock.json"),*parent.paths)
        cls.source,cls.paths = output/"crossing",(parent.source,*parent.paths)
        review = view.Review(cls.source,packet.pin(cls.source/"lock.json"),*cls.paths)
        cls.plan = review.check()
        cls.raw = review.table()
        cls.earlier = parent.raw,*parent.earlier
        cls.h,cls.data = view.decode_rows(cls.raw,*cls.earlier)

    def test_first_writer_only_gets_the_archive_and_echo_never_returns(self):
        self.assertEqual(len(self.plan.posts),crossing.maximum(10))
        self.assertNotIn(b"Private crossing",self.raw+self.h.export())
        for i in self.plan.active:
            c = self.data["cases"][i]
            t = c["crossing"]
            self.assertEqual(t["eligible"],["solo","reply"])
            self.assertEqual(t["base"],c["quorum"][t["path"]][-1]["last"])
            posts = self.plan.posts
            x,y = (posts[t[a][0]["edit"]] for a in crossing.ARMS)
            self.assertEqual(y.parents,t["archive"]+x.parents)
            self.assertEqual(posts[t["echo"]].parents,x.parents)
            held = {t["echo"],*(k for trio in t["grades"].values() for k in trio)}
            for k,post in posts.items():
                if k not in t["grades"][t["echo"]]:
                    self.assertFalse(held.intersection(post.parents))
            for a in crossing.ARMS:
                self.assertEqual(len(t[a]),3)
                self.assertNotIn(t["rejected"],posts[t[a][1]["ask"]].parents)
        self.assertEqual(len(self.h.patterns(**view.QUESTION)["same"]),2)

    def test_reject_an_extra_disclosure_or_contradictory_comparison(self):
        rows = self.raw.splitlines(keepends=True)
        for mark,field,value,error in ((b"adoubleedit1-",4,b"123","disclosure"),
                                       (b"crossingvote-",17,b"1+1+1+1+1+1+1+1+1\n","phrase counts"),
                                       (b"afileedit1-",15,b"1111","worker comparison")):
            j = next(j for j,line in enumerate(rows) if line.startswith(mark))
            cells = rows[j].split(b",")
            cells[field] = value
            with self.assertRaisesRegex(ValueError,error):
                view.decode_rows(b"".join(rows[:j]+[b",".join(cells)]+rows[j+1:]),*self.earlier)

    def test_phrase_exclusion_keeps_field_and_spread_boundaries(self):
        self.assertEqual(view.triples("Red ball | falls past trees. Falls past trees"),
                         {("falls","past","trees"),("past","trees","falls"),("trees","falls","past")})
        from types import SimpleNamespace
        p = SimpleNamespace(base={1:"book"},rejected={1:"lost"},rounds={("brief",1):0,("file",1):0},
                            posts={"abriefedit1-1":SimpleNamespace(parents=["book"])})
        p.answers = {k:SimpleNamespace(value=v,reason="inside the nest") for k,v in
                     (("book","rose and fell"),("lost","inside the nest|a gull lands"),
                      ("adoubleedit1-1","A gull lands again"))}
        self.assertEqual(view.phrases(p,1),"0+1+1")

    def test_two_views_replay_without_using_the_browsing_filter(self):
        import crossing_question
        from itl_inference import encode
        c = self.data["cases"][self.plan.active[0]]
        t = c["crossing"]
        def fragment(a):
            return (f"#crossing1={self.h.revision}&story={c['id']}&turn={t[a][0]['edit']}"
                    "&step=1&test=matched&when=first&eligible=both&path=&room=&pick=&filter=neither")
        raw = dict(format="pelican-crossing/1",question="Which version reached the author?",
                   view=fragment("file"),other=fragment("brief"))
        result = crossing_question.answer(self.h,self.data,encode(raw))
        self.assertEqual(len(result["views"]),2)
        self.assertTrue(all(x["in_scope"] for x in result["views"]))
        self.assertEqual(result["views"][0]["counts"]["cases"]["same"],2)
        for old,new in (("both","other"),("step=1","step=0"),("first","reopen"),
                        (self.h.revision,"wrong"),("fileedit","briefedit")):
            with self.assertRaises(ValueError):
                crossing_question.answer(self.h,self.data,encode(dict(raw,view=raw["view"].replace(old,new))))

    def test_replay_ends_at_the_first_changed_input(self):
        import crossing_question
        result = crossing_question.compare(self.data)
        self.assertEqual(len(result["policies"]),72)
        self.assertEqual(result["selected"]["retained"],2)
        for row in crossing_question.replay(self.data,"never","either",2)["stories"]:
            t = next(c["crossing"] for c in self.data["cases"] if c["id"]==row["story"])
            self.assertEqual(row["unsupported"],[t[a][0][s] for a in crossing.ARMS for s in ("critic","defender")])
            self.assertNotIn("ruling",row)
        cut = crossing_question.replay(self.data,cap=1)["selected"]
        self.assertEqual((cut["new_ballot"],cut["recorded_rounds"]),(2,4))

    def test_private_text_cannot_become_active_markup(self):
        path = self.source.parent/"crossing.html"
        text = "</script> A review"
        view.write_page(path,dict(self.data,question=text))
        page = path.read_text()
        self.assertNotIn(text,page)
        raw = page.split('id="data">')[1].split("</script>")[0]
        self.assertEqual(json.loads(raw)["question"],text)
