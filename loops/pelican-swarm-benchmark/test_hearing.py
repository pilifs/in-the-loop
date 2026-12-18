"""End-to-end miniature hearing, without model access."""
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

import board_review
import hearing
import hearing_check
import hearing_review as view
import packet
import providers
import test_board


class Hearing(unittest.TestCase):
    def fixture(self, request="OPEN", more="MORE"):
        prior = test_board.Board()
        self.addCleanup(prior.doCleanups)
        board,*earlier = prior.fixture("DONE")
        root = board.parent/"hearing-run"

        def prepare(kit,directory,contract):
            card = directory/"assignment.md"
            card.write_text("Test assignment")
            contract["inputs"] = dict(assignment=packet.pin(card))
            return card.read_text(), []

        def reply(cli,model,prompt,timeout):
            value = "1"
            if "Rewrite the entire story" in prompt:
                self.assertIn("180 words",prompt)
                word = prompt.split("Include the whole word ")[1].split()[0]
                value = "|".join([word,"owl",*(["bird"]*9),word])
            elif "Before rewriting" in prompt:
                value = request
            elif "reconsider the tradeoff" in prompt:
                value = more if "As CRITIC" in prompt else "DONE"
            elif "Which spread most" in prompt:
                value = "2"
            elif "resolve the underlying" in prompt:
                value = "YES"
            return providers.Reply(json.dumps(dict(choice=value,reason="Hidden evidence")))

        with (patch.object(packet,"prepare",prepare), patch("subprocess.check_output",return_value="cli"),
              patch.object(providers,"invoke",side_effect=reply), redirect_stdout(io.StringIO())):
            hearing.run(root,None,10,7,1,hearing.maximum(10),30,board,packet.pin(board/"lock.json"),*earlier)
        return root/"hearing",board,*earlier

    def reopen(self,directory,*previous):
        with patch.object(providers,"invoke",side_effect=AssertionError("offline")):
            r = hearing_check.Review(directory,packet.pin(directory/"lock.json"),*previous)
            r.check()
            return r

    def test_open_controls_one_edit_and_does_not_enter_the_author_prompt(self):
        r = self.reopen(*self.fixture())
        self.assertEqual(len(r.events),hearing.maximum(10))
        tables = view.tables(r)
        h,data = view.decode_rows(*tables)
        self.assertTrue(h.export().startswith(board_review.decode_rows(*tables[1:])[0].export()))
        self.assertNotIn(b"Hidden evidence",h.export()+tables[0])
        for i in r.plan.active:
            c = data["cases"][i]
            self.assertEqual(len(c["rounds"]),4)
            self.assertNotIn(f"match-{c['group']}",c["events"])
            self.assertNotIn(f"probe-{i}",c["events"])
            self.assertEqual(r.initial[f"link1-{i}"],r.initial[f"push1-{i}"])
            self.assertEqual(h[f"prompt/link1-{i}"]["links"],h[f"prompt/push1-{i}"]["links"])
            self.assertIn(["uses",f"post/lookup1-{i}","dispatch control"],h[f"post/link1-{i}"]["links"])
            self.assertEqual(h[f"prompt/ratelink1-{i}"]["facts"]["fields"],["review","choice"])
            self.assertEqual(h[f"prompt/insist1-{i}"]["links"][-1][1],"literal/"+r.plan.picks[1,i]+f"1-{i}")
            self.assertEqual(h[f"rating/link1-{i}"]["facts"]["words"],12)
            self.assertTrue(h[f"rating/base1-{i}"]["facts"]["resolved"])

    def test_ambiguous_request_skips_the_file_and_missing_evidence_blocks_replay(self):
        d,*previous = self.fixture("OPEN to check", "DONE")
        r = self.reopen(d,*previous)
        raw,*rest = view.tables(r)
        i = r.plan.active[0]
        self.assertEqual(r.initial[f"link1-{i}"],r.initial[f"memo1-{i}"])
        h,data = view.decode_rows(raw,*rest)
        self.assertEqual(h[f"rating/link1-{i}"]["facts"]["request"],"?")
        self.assertEqual(h[f"post/lookup1-{i}"]["facts"]["leading"],"OPEN")
        self.assertEqual(len(data["cases"][i]["rounds"]),2)
        with self.assertRaisesRegex(ValueError,"wrong board"):
            view.decode_rows(raw,b"other",*rest[1:])
        with self.assertRaisesRegex(ValueError,"identities"):
            view.decode_rows(raw.replace(b",1111,",b",1235,",1),*rest)
        path = d/"calls"/(r.answers[f"lookup1-{i}"].id+".in")
        saved = path.read_bytes()
        path.unlink()
        with self.assertRaisesRegex(ValueError,"regular production file"):
            self.reopen(d,*previous)
        path.write_bytes(saved)
        self.assertEqual(self.reopen(d,*previous).h.revision,r.h.revision)
