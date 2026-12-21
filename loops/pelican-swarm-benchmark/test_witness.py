"""Exercise the entire worker handoff on ten seats with a local responder."""
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

import packet
import providers
import test_caucus
import test_recount
import witness


class Witness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parent = test_recount.Recount
        parent.setUpClass()
        cls.addClassCleanup(parent.doClassCleanups)
        output = parent.source.parent/"witness-run"

        def reply(cli,model,prompt,timeout):
            if cli=="claude":
                raise AssertionError("unexpected seat")
            code = "1"
            if "may switch" in prompt or "cast a third vote" in prompt or "KEEP Brief" in prompt:
                code = "KEEP"
            if "let it stand" in prompt:
                code = "MORE"
            if "exactly eight letters" in prompt:
                code = "BBFFBBFF" if "checked_Brief_votes" in prompt else "BFBFBFBF"
            if "Rewrite the entire manuscript" in prompt:
                code = "|".join(["witness revision"]*12)
            return providers.Reply(json.dumps(dict(choice=code,reason="Private witness")))

        with (patch.object(packet,"prepare",test_caucus.Caucus.prepare),
              patch("subprocess.check_output",return_value="cli"),
              patch.object(providers,"invoke",side_effect=reply),redirect_stdout(io.StringIO())):
            witness.run(output,None,10,4,parent.source,packet.pin(parent.source/"lock.json"),*parent.paths)
        cls.source,cls.paths = output/"witness",(parent.source,*parent.paths)
        cls.earlier = parent.raw,*parent.earlier
        import witness_review as view
        review = view.Review(cls.source,packet.pin(cls.source/"lock.json"),*cls.paths)
        cls.plan = review.check()
        cls.raw = review.table()
        cls.h,cls.data = view.decode_rows(cls.raw,*cls.earlier)

    def test_full_schedule(self):
        self.assertEqual(len((self.source/"events.jsonl").read_bytes().splitlines()),witness.maximum(10))

    def test_total_and_only_the_sealed_pair_reach_the_author(self):
        self.assertNotIn(b"Private witness",self.raw+self.h.export())
        self.assertEqual(set(self.plan.shown.values()),set(witness.ARMS))
        sealed = set()
        for i in self.plan.active:
            t = self.data["cases"][i]["witness"]
            self.assertEqual(t["truth"],"BBFFBBFF")
            self.assertEqual(self.h[f"post/verifiedtotal-{i}"]["facts"]["count"],4)
            log = [*t["before"]["books"],t["memo"]]
            for arm,peers in t["audits"].items():
                for pair in peers.values():
                    for k in pair:
                        parents = [*log,*t["before"]["reads"],f"tallycard-{i}"]
                        if arm=="early":
                            parents.append(f"verifiedtotal-{i}")
                        self.assertEqual(self.plan.posts[k].parents,parents)
                        self.assertEqual(self.h["witness/report/"+k]["facts"]["swap"],arm=="late")
                        if k not in t["opening"]:
                            sealed.add(k)
            a,b,author,x,y,mediator = t["opening"][:6]
            log.extend([a,b,f"verifiedtotal-{i}"])
            self.assertEqual(self.plan.posts[author].parents,log)
            for k in (x,y):
                self.assertEqual(self.plan.posts[k].parents,log+[author])
            self.assertEqual(self.plan.posts[mediator].parents,log+[author,x,y])
            for r in t["rounds"]:
                self.assertIn(mediator,self.plan.posts[r["ask"]].parents)
        self.assertEqual(len(sealed),12)
        for post in self.plan.posts.values():
            self.assertTrue(sealed.isdisjoint(post.parents+post.controls))

    def test_ambiguous_reports_missing_votes_and_altered_export(self):
        import witness_review as view
        self.assertIsNone(witness.total(dict(manuscripts_in_vote_order=["unclear"]*8))["checked_Brief_votes"])
        for truth,code in (("BBFFBBFF","?"),("BBFF?BFF","BBFFBBFF")):
            facts,gaps = view.outcome(truth,code)
            self.assertIn("exact",gaps)
            self.assertNotIn("swap",facts)
        lines = self.raw.splitlines(keepends=True)
        for j,line in enumerate(lines):
            if line.startswith(b"witnessauditearly"):
                cells = line.split(b",")
                cells[4] = str(int(cells[4])+1).encode()
                lines[j] = b",".join(cells)
        with self.assertRaisesRegex(ValueError,"unexpected total size"):
            view.decode_rows(b"".join(lines),*self.earlier)

    def test_replay_and_paired_question(self):
        import witness_question as q
        import witness_review as view
        from itl_inference import encode
        d = view.compact(self.data)
        self.assertEqual(len(q.compare(d)),108)
        self.assertEqual(q.replay(d)["selected"]["retained"],2)
        for c in d["cases"]:
            t = c["witness"]
            other = "early" if t["shown"]=="late" else "late"
            row = q.path(t,d["events"],other,"majority","either",4)
            self.assertEqual(row["unsupported"],[t["opening"][2]])
            self.assertEqual(q.path(t,d["events"],"chosen","majority","staged",4)["unsupported"],[t["final"]])
            self.assertNotIn("ruling",row)
            def fragment(k):
                return (f"#witness1={self.h.revision}&story={c['id']}&turn={k}"
                        "&shown=&room=&texts=&filter=swap")
            question = dict(format="pelican-witness/1",question="Did the same ballots support both counts?",
                            view=fragment(t["opening"][0]),other=fragment(t["opening"][3]))
            for v in q.answer(self.h,d,encode(question))["views"]:
                self.assertEqual(v["exact"]["factors"][0]["edges"]["changed"],8)
                self.assertEqual(len(v["exchange"]),5)
            for bad in ("&room=0","&room=11","&room=1&room=2"):
                with self.assertRaises(ValueError):
                    q.answer(self.h,d,encode(dict(question,view=question["view"].replace("&room=",bad))))

    def test_page_has_only_worker_evidence_and_escapes_private_data(self):
        import witness_review as view
        data = view.compact(self.data)
        t = data["cases"][0]["witness"]
        self.assertIn(t["memo"],data["events"])
        self.assertNotIn(self.plan.parent.history[self.plan.active[0]][-1],data["events"])
        page = self.source.parent/"witness.html"
        value = "</script><script>test"
        data["events"][t["memo"]]["reason"] = value
        view.write_page(page,data)
        html = page.read_text()
        self.assertNotIn(value,html)
        embedded = json.loads(html.split('id="data">')[1].split("</script>")[0])
        self.assertEqual(embedded,data)

    def test_questions_share_an_inventory_but_never_mutable_answers(self):
        import witness_question as q
        import witness_review as view
        from itl_inference import encode, Ledger, pin
        data = view.compact(self.data)
        raw = self.h.export()
        h = Ledger.read(io.BytesIO(raw),expected=pin(raw))
        c = data["cases"][0]
        k = c["witness"]["opening"][0]
        fragment = (f"#witness1={h.revision}&story={c['id']}&turn={k}"
                    "&shown=&room=&texts=&filter=swap")
        item = encode(dict(format="pelican-witness/1",question="Same ballots?",view=fragment))
        reference = q.answer(h,data,item)
        with patch.object(h,"watch_patterns",wraps=h.watch_patterns) as build:
            batch = q.answers(h,data,[item]*3)
            first = next(batch)
            self.assertEqual(first,reference)
            first["views"][0]["exact"].clear()
            first["views"][0]["case"].clear()
            self.assertEqual(next(batch),reference)
            self.assertEqual(build.call_count,2)
            h.add("late","correction","reader")
            with self.assertRaisesRegex(ValueError,"history changed"):
                next(batch)
