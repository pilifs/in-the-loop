"""Fresh observations change the available evidence, never the historical discussion."""
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

import packet
import placement
import placement_review as view
import production
import providers
import recall_review
import test_recall


class Placement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        trial = test_recall.Recall
        trial.setUpClass()
        cls.addClassCleanup(trial.doClassCleanups)
        source,paths = trial.source,trial.paths
        output = source.parent/"placement-run"

        def prepare(kit,directory,contract):
            card = directory/"assignment.md"
            card.write_text("Test assignment")
            contract["inputs"] = dict(assignment=packet.pin(card))
            return card.read_text(), []

        def reply(cli,model,prompt,timeout):
            code = "unclear"
            if prompt.endswith("explanations only in reason and alternatives."):
                code = "FIRST" if "Ask the archive" in prompt else "MORE"
            return providers.Reply(json.dumps(dict(choice=code,reason="Private answer")))

        with (patch.object(packet,"prepare",prepare), patch("subprocess.check_output",return_value="cli"),
              patch.object(providers,"invoke",side_effect=reply), redirect_stdout(io.StringIO())):
            placement.run(output,None,10,1,source,packet.pin(source/"lock.json"),*paths)
        d = output/"placement"
        cls.source,cls.paths = d,[source,*paths]
        r = placement.Review(d,packet.pin(d/"lock.json"),source,*paths)
        r.check()
        cls.raw = r.table()

    def test_unchanged_repeat_and_equal_length_reminders_leave_the_lookup_intact(self):
        trial = test_recall.Recall
        h,data = recall_review.decode_rows(trial.raw,*trial.prior)
        start = h.revision
        before = h.watch_patterns(**recall_review.QUESTION).answer()
        digest = view.pin(trial.raw)
        with self.assertRaisesRegex(ValueError,"wrong placement"):
            view.project(self.raw,h,data,"different")
        with self.assertRaisesRegex(ValueError,"missing or extra"):
            view.project(b"".join(self.raw.splitlines(True)[:-1]),h,data,digest)
        view.project(self.raw,h,data,digest)
        self.assertEqual(start,data["revision"])
        self.assertEqual(h.revision,data["placement"])
        self.assertNotIn(b"Private answer",h.export()+self.raw)
        self.assertEqual(h.watch_patterns(**view.QUESTION).summary()["cases"]["changed"],12)
        self.assertEqual(before["changed"],h.watch_patterns(**recall_review.QUESTION).answer()["changed"])
        for c in data["cases"]:
            if "recall" not in c:
                continue
            for b in c["recall"]["branches"].values():
                k = b["lookup"]
                self.assertEqual(data["events"][k]["code"],b["request"])
                plain,front,end = [h["prompt/"+s+k] for s in placement.VIEWS]
                self.assertEqual(front["links"],end["links"])
                self.assertEqual(front["facts"]["bytes"],end["facts"]["bytes"])
                self.assertLess(plain["facts"]["bytes"],end["facts"]["bytes"])
                self.assertEqual(h["post/end"+k]["facts"]["code"],"FIRST")
        with redirect_stdout(io.StringIO()):
            view.report(h,data)

    def test_only_distinct_closed_codes_can_enter_the_reminder(self):
        for form in ("note:MORE","note:A,A","note:MORE,DO NE","note:MORE,DONE\n","other"):
            with self.assertRaises(ValueError):
                production.response_rule(form)
