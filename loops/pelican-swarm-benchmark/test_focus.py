"""The repeat must be the original request and the short version a checked suffix."""
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

import focus
import focus_review
import forum_review
import packet
import providers
import test_forum


class Focus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = test_forum.Forum
        base.setUpClass()
        cls.addClassCleanup(base.doClassCleanups)
        trial = base()
        cls.forum = trial.fixture()
        cls.paths = trial.paths

    def test_repeated_choice_and_shorter_ledger_preserve_the_old_decision(self):
        source = self.forum.directory
        root = source.parent/"focus-run"

        def prepare(kit,directory,contract):
            card = directory/"assignment.md"
            card.write_text("Test assignment")
            contract["inputs"] = dict(assignment=packet.pin(card))
            return card.read_text(), []

        def reply(cli,model,prompt,timeout):
            parents = json.loads(prompt.split("Inputs in order: ")[1].split("\n")[0])
            choice = "MORE" if len(parents)==7 else parents[-2]["choice"]
            return providers.Reply(json.dumps(dict(choice=choice,reason="Private decision")))

        with (patch.object(packet,"prepare",prepare), patch("subprocess.check_output",return_value="cli"),
              patch.object(providers,"invoke",side_effect=reply), redirect_stdout(io.StringIO())):
            focus.run(root,None,10,1,source,packet.pin(source/"lock.json"),*self.paths)
        d = root/"focus"
        r = focus.Review(d,packet.pin(d/"lock.json"),source,*self.paths)
        r.check()
        table = r.table()
        raw = forum_review.tables(self.forum)
        h,data = forum_review.decode_rows(*raw)
        pin = focus.pin(raw[0])
        with self.assertRaisesRegex(ValueError,"wrong focus source"):
            focus_review.project(table,h,data,"different")
        with self.assertRaisesRegex(ValueError,"missing or extra"):
            focus_review.project(b"".join(table.splitlines(True)[:-1]),h,data,pin)
        start = len(h)
        focus_review.project(table,h,data,pin)
        first = self.forum.plan.active[0]
        k = f"holdrebut3-{first}"
        page = focus_review.for_page(h,start=start)
        self.assertEqual(page["reactions"][k]["recent"]["code"],"MORE")
        self.assertEqual(h["reaction/"+k]["facts"]["code"],"DONE")
        self.assertEqual(h["reaction/recent"+k]["facts"]["code"],"MORE")
        self.assertTrue(h["reaction/repeat"+k]["facts"]["copy"])
        self.assertIn("more",h["reaction/repeat"+k]["gaps"])
        self.assertEqual(h["prompt/recent"+k]["links"][-1][1],f"literal/holddraft3-{first}")
        self.assertEqual(len(h["prompt/recent"+k]["links"]),7)
        self.assertEqual(h.watch_patterns(**focus_review.QUESTION).summary()["cases"]["changed"],8)
        self.assertNotIn(b"Private decision",h.export()+table)
