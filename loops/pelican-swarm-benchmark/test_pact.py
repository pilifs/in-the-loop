"""Exercise the entire worker handoff on ten seats with a local responder."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import packet
import providers
import test_caucus
import test_inquest
import pact


class MockPact(unittest.TestCase):
    """One invented decision, independent of the cost of producing its parent studies."""

    def test_mock_pact_source_must_match_its_parent(self):
        import pact_review as view
        parent = b"inquest sample"
        raw = f"pact/v1,{pact.SEED},{view.pin(parent)}\n{view.HEADER}\n".encode()
        # Stop at the boundary to the earlier study. A mismatch must never reach it.
        with patch.object(view.prior, "reconstruct", side_effect=RuntimeError("opening parent")) as reopen:
            with self.assertRaisesRegex(ValueError, "wrong Pact source"):
                view.decode_rows(raw, parent + b" changed")
            reopen.assert_not_called()
            with self.assertRaisesRegex(RuntimeError, "opening parent"):
                view.decode_rows(raw, parent)
            reopen.assert_called_once_with(parent)

    def test_mock_spread_size(self):
        import pact_review as view
        size = 15 + len('{"scene":"café"}\n'.encode())
        view.check_spread_size(15, size, {"scene": "café"})
        with self.assertRaisesRegex(ValueError, "unexpected spread check size"):
            view.check_spread_size(15, size - 1, {"scene": "café"})

    def test_mock_replay_stops_at_an_unseen_input(self):
        import pact_question as q
        opening = ["a", "b", "c", "d", "left", "right", "chair"]
        t = dict(shown="plain", opening=opening, before={"books": ["one", "two"]}, rounds=[dict(ask="ask")])
        events = {k: {"code": "KEEP" if k != "chair" else "TAKE"} for k in opening[-3:]}
        changed = q.path(t, events, "card", "majority", "either", 4)
        self.assertEqual(changed["unsupported"], ["c", "d"])
        self.assertNotIn("ruling", changed)
        study = dict(cases=[dict(id="story-0001", pact=t)], events=events, pact="example")
        replay = q.replay(study, keep="unanimous")
        self.assertEqual(replay["selected"]["stopped"]["start"], 1)
        self.assertEqual(replay["stories"][0]["unsupported"], ["ask"])
        self.assertNotIn("ruling", replay["stories"][0])

    def test_mock_unaligned_proposal_preserves_the_incumbent(self):
        import pact_review as view
        from itl_inference import Ledger
        h = Ledger()
        for key in ("pact/bargain/edit", "pact/spreads/story-0001", "post/final", "prompt/final"):
            h.add(key, "evidence", "test")
        turn = dict(n=1, base="base", edit="edit", last="base", target="1", protect="1", kept=True)
        t = dict(rounds=[turn], final="final", last="base", scenes={"base": "1"*12, "edit": "-"})
        view.follow(h, dict(id="story-0001", pact=t), turn, lambda _: "test")
        result = h["pact/outcome/edit"]
        self.assertEqual(result["gaps"]["defender_proposed"], "unaligned spreads")
        self.assertTrue(result["facts"]["defender_advanced"])
        self.assertFalse(result["facts"]["critic_advanced"])

    def test_mock_page_escapes_private_text(self):
        import pact_review as view
        injection = "</script><script>unsafe()"
        prior = {name: name for name in ("base", "ask", "defend", "terms", "edit")}
        t = dict(prior=prior, audits={"plain": {"critic": ["opening"]}})
        case = dict(id="story-0001", room=1, events=["opening"], pact=t)
        events = {k: {} for k in [*prior, "opening"]}
        events["edit"]["reason"] = injection
        data = view.compact(dict(cases=[case], events=events, pact="example"))
        self.assertEqual(data["events"]["edit"]["reason"], injection)
        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "pact.html"
        view.write_page(path, data)
        html = path.read_text()
        self.assertNotIn(injection, html)
        self.assertEqual(json.loads(html.split('id="data">')[1].split("</script>")[0]), data)


class Pact(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parent = test_inquest.Inquest
        parent.setUpClass()
        import gc
        del parent.h,parent.data,parent.plan
        gc.collect()
        cls.addClassCleanup(parent.doClassCleanups)
        output = parent.source.parent/"pact-run"

        def reply(cli,model,prompt,timeout):
            if cli=="claude":
                raise AssertionError("unexpected seat")
            code = "1"
            if "may switch" in prompt or "cast a third vote" in prompt or "KEEP incumbent" in prompt:
                code = "KEEP"
            if "let it stand" in prompt:
                code = "MORE"
            if "As defender HOLD" in prompt:
                code = "HOLD"
            if "As critic INSIST" in prompt:
                code = "YIELD"
            if "vote KEEP incumbent or TAKE rewrite." in prompt:
                code = "TAKE" if "requested_protection" in prompt else "KEEP"
            if "Rewrite the entire manuscript" in prompt:
                code = "|".join(["pact revision"]*12)
            return providers.Reply(json.dumps(dict(choice=code,reason="Private pact")))

        with (patch.object(packet,"prepare",test_caucus.Caucus.prepare),
              patch("subprocess.check_output",return_value="cli"),
              patch.object(providers,"invoke",side_effect=reply),redirect_stdout(io.StringIO())):
            pact.run(output,None,10,4,parent.source,packet.pin(parent.source/"lock.json"),*parent.paths)
        cls.source,cls.paths = output/"pact",(parent.source,*parent.paths)
        cls.earlier = parent.raw,*parent.earlier
        import pact_review as view
        review = view.Review(cls.source,packet.pin(cls.source/"lock.json"),*cls.paths)
        cls.plan = review.check()
        cls.raw = review.table()
        del review
        gc.collect()
        cls.h,cls.data = view.decode_rows(cls.raw,*cls.earlier)

    def test_authority_and_card(self):
        self.assertEqual(len((self.source/"events.jsonl").read_bytes().splitlines()),pact.maximum(10))
        self.assertNotIn(b"Private pact",self.raw+self.h.export())
        self.assertEqual(set(self.plan.shown.values()),set(pact.ARMS))
        held = set()
        for i in self.plan.active:
            t = self.data["cases"][i]["pact"]
            log = pact.sources(self.plan.parent,i)
            card = pact.card(i)
            self.assertEqual(self.h["post/"+card]["facts"],pact.measure(self.plan.parent,i))
            for display in pact.ARMS:
                for peer in pact.PEERS:
                    for k in t["audits"][display][peer]:
                        expected = log+([card] if display=="card" else [])
                        self.assertEqual(self.plan.posts[k].parents,expected)
                        self.assertEqual(self.h["pact/reading/"+k]["facts"]["handed"],k in t["opening"])
                        if k not in t["opening"]:
                            held.add(k)
            log.extend(t["opening"][:2])
            for k in t["opening"][2:4]:
                self.assertEqual(self.plan.posts[k].parents,log)
            for r in t["rounds"]:
                self.assertEqual(self.plan.posts[r["counter"]].parents[-1],r["pledge"])
                self.assertEqual(self.plan.posts[r["edit"]].parents[-3:],[r["pledge"],r["counter"],r["base"]])
                self.assertEqual(self.h["pact/bargain/"+r["edit"]]["facts"]["counter"],"YIELD")
                self.assertEqual(self.h["pact/outcome/"+r["edit"]]["facts"]["submitted"],t["last"])
        self.assertEqual(len(held),12)
        for post in self.plan.posts.values():
            self.assertTrue(held.isdisjoint(post.parents+post.controls))
    def test_reject_wrong_size_for_spread_check(self):
        import pact_review as view
        lines = self.raw.splitlines(keepends=True)
        for j,line in enumerate(lines):
            if line.startswith(b"pactauditcardcritic"):
                cells = line.split(b",")
                cells[4] = str(int(cells[4])+1).encode()
                lines[j] = b",".join(cells)
        with self.assertRaisesRegex(ValueError,"unexpected spread check size"):
            view.decode_rows(b"".join(lines),*self.earlier)

    def test_replay_and_reopen(self):
        import pact_question as q
        import pact_review as view
        from itl_inference import encode
        d = view.compact(self.data)
        self.assertEqual(len(q.compare(d)),108)
        self.assertEqual(q.replay(d)["selected"]["retained"],2)
        for c in d["cases"]:
            t = c["pact"]
            other = "card" if t["shown"]=="plain" else "plain"
            changed = q.path(t,d["events"],other,"majority","either",4)
            self.assertEqual(changed["unsupported"],t["opening"][2:4])
            self.assertNotIn("ruling",changed)
            self.assertEqual(q.path(t,d["events"],"chosen","majority","staged",4)["unsupported"],[t["final"]])

            def fragment(k):
                return (f"#pact1={self.h.revision}&story={c['id']}&turn={k}"
                        "&shown=&room=&texts=&filter=shift")

            question = dict(format="pelican-pact/1",question="Was the demand released?",
                            view=fragment(t["rounds"][1]["counter"]),other=fragment(t["opening"][0]))
            reply = q.answer(self.h,d,encode(question))
            self.assertEqual(next(q.answers(self.h,d,[encode(question)])),reply)
            self.assertEqual(len(reply["views"][1]["bargains"]),1)
            for v in reply["views"]:
                self.assertEqual(len(v["readings"]),8)
                self.assertEqual(v["answers"]["factors"][0]["bounds"]["complete"]["net"],-8)
            variant = question["view"]+f"&display={other}&keep=single&poll=both&cap=4"
            modified = encode(dict(question,view=variant))
            x,y = q.answer(self.h,d,modified)["views"]
            self.assertEqual(x["policy"]["retained"],2)
            self.assertEqual(y["path"],changed)
            self.assertNotIn("ruling",y["path"])
            self.assertEqual(next(q.answers(self.h,d,[modified])),q.answer(self.h,d,modified))
            # Reformatting JSON objects must preserve the comparison order.
            reordered = json.loads(encode(d))
            self.assertEqual(q.answer(self.h,reordered,modified),q.answer(self.h,d,modified))
            self.assertEqual([r["facts"]["slot"] for r in x["readings"]],view.DESIGN["arms"])
            for bad in ("&cap=04","&cap=3","&cap=4&keep=majority",""):
                with self.assertRaises(ValueError):
                    q.answer(self.h,d,encode(dict(question,view=variant.replace("&cap=4",bad))))
            for bad in ("&room=0","&room=11","&room=1&room=2"):
                with self.assertRaises(ValueError):
                    q.answer(self.h,d,encode(dict(question,view=question["view"].replace("&room=",bad))))

    def test_veto_preserves_a_checked_incumbent_when_the_proposal_is_unaligned(self):
        import pact_review as view
        from itl_inference import Ledger
        c = self.data["cases"][self.plan.active[0]]
        t = c["pact"]
        r = t["rounds"][0]
        self.assertTrue(r["kept"])
        h = Ledger()
        for k in ("pact/bargain/"+r["edit"],"pact/spreads/"+c["id"],
                  "post/"+t["final"],"prompt/"+t["final"]):
            h.add(k,"evidence","test")
        labels = dict(t["scenes"])
        labels[r["base"]] = "1"*12
        labels[r["edit"]] = "-"
        view.follow(h,dict(c,pact=dict(t,scenes=labels)),r,lambda k:"test")
        result = h["pact/outcome/"+r["edit"]]
        self.assertIn("defender_proposed",result["gaps"])
        self.assertTrue(result["facts"]["defender_advanced"])
        self.assertFalse(result["facts"]["critic_advanced"])

    def test_page_escapes_private_text(self):
        import pact_review as view
        from copy import deepcopy
        d = deepcopy(view.compact(self.data))
        k = d["cases"][0]["pact"]["prior"]["edit"]
        injection = "</script><script>unsafe()"
        d["events"][k]["reason"] = injection
        path = self.source.parent/"pact.html"
        view.write_page(path,d)
        html = path.read_text()
        self.assertNotIn(injection,html)
        self.assertEqual(json.loads(html.split('id="data">')[1].split("</script>")[0]),d)
