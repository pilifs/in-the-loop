"""Two paths through a disagreement with an unchanged reader control."""
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

import packet
import providers
import test_exchange
import treaty
import treaty_review as view


class Treaty(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parent = test_exchange.Exchange
        parent.setUpClass()
        cls.addClassCleanup(parent.doClassCleanups)
        output = parent.source.parent/"treaty-run"

        def prepare(kit,directory,contract):
            card = directory/"assignment.md"
            card.write_text("Test assignment")
            contract["inputs"] = dict(assignment=packet.pin(card))
            return card.read_text(), []

        def reply(cli,model,prompt,timeout):
            if cli=="claude":
                raise AssertionError("unexpected seat")
            code = "1"
            if "Demand more negotiation" in prompt:
                code = "MORE" if 'Inputs in order: [{"choice":"YES"' in prompt else "DONE"
            elif "anonymous manuscript" in prompt:
                code = "NO"
            elif "Rewrite the entire manuscript" in prompt:
                code = "|".join(["story"]*12)
            return providers.Reply(json.dumps(dict(choice=code,reason="Private bargain")))

        with (patch.object(packet,"prepare",prepare),patch("subprocess.check_output",return_value="cli"),
              patch.object(providers,"invoke",side_effect=reply),redirect_stdout(io.StringIO())):
            treaty.run(output,None,10,1,parent.source,packet.pin(parent.source/"lock.json"),*parent.paths)
        d = output/"treaty"
        review = view.Review(d,packet.pin(d/"lock.json"),parent.source,*parent.paths)
        cls.plan = review.check()
        cls.raw = review.table()
        cls.earlier = parent.raw,*parent.earlier
        cls.h,cls.data = view.decode_rows(cls.raw,*cls.earlier)

    def test_only_prior_advice_enters_shared_negotiation(self):
        self.assertNotIn(b"Private bargain",self.raw+self.h.export())
        events = self.data["events"]
        for i in self.plan.active:
            t = self.data["cases"][i]["treaty"]
            self.assertEqual([len(t[a]) for a in treaty.ARMS],[2,3])
            self.assertEqual(t["identities"],"111111")
            self.assertTrue(t["requested"])
            self.assertEqual(events[t["advice"]]["code"],"YES")
            self.assertTrue(all(events[k]["code"]=="NO" for k in t["grades"]))
            for arm in treaty.ARMS:
                for r in t[arm]:
                    edit = events[r["edit"]]
                    self.assertEqual(t["advice"] in edit["parents"],arm=="shared")
                    self.assertFalse(any(k.startswith("exchange") for k in edit["parents"]))
                    self.assertEqual(edit["feedback"],r["base"])
                    for k in r["grades"]:
                        self.assertEqual(events[k]["parents"],[t["objection"],r["edit"]])
                        self.assertEqual(events[k]["fields"],["review","choice"])
                        self.assertNotIn(k,events[t["supervisor"]]["parents"])
            self.assertEqual(events[t["final"]]["fields"],["choice"]*3)
        self.assertEqual(self.h.watch_patterns(**view.QUESTION).directions()["cases"]["same"],2)

    def test_reject_different_grade_inputs_or_missing_turn(self):
        rows = self.raw.splitlines(keepends=True)
        pos = next(j for j,row in enumerate(rows) if row.startswith(b"tbaseecho"))
        cells = rows[pos].split(b",")
        cells[4] = b"1"
        with self.assertRaisesRegex(ValueError,"different lengths"):
            view.decode_rows(b"".join(rows[:pos]+[b",".join(cells)]+rows[pos+1:]),*self.earlier)
        with self.assertRaisesRegex(ValueError,"missing turn"):
            view.decode_rows(b"".join(rows[:-1]),*self.earlier)
