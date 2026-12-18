"""Check both sides of a contested rewrite and the separate endpoint readings."""
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

import accord
import accord_review as view
import packet
import providers
import test_petition


class Accord(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parent = test_petition.Petition
        parent.setUpClass()
        cls.addClassCleanup(parent.doClassCleanups)
        output = parent.source.parent/"accord-run"

        def prepare(kit,directory,contract):
            card = directory/"assignment.md"
            card.write_text("Test assignment")
            contract["inputs"] = dict(assignment=packet.pin(card))
            return card.read_text(), []

        chairs = iter(["KEEP","TAKE"]*6)
        polls = iter(["MORE","MORE","DONE","MORE"]*4)
        readers = iter(["NO","YES","YES","NO","NO","YES"]*12)

        def reply(cli,model,prompt,timeout):
            if cli=="claude":
                raise AssertionError("unexpected seat")
            code = "1"
            if "cast a third vote" in prompt:
                code = next(chairs)
            elif "may switch sides" in prompt:
                code = "TAKE" if "As critic" in prompt else "KEEP"
            elif "let it stand" in prompt:
                code = next(polls,"DONE")
            elif "anonymous manuscript" in prompt:
                code = next(readers)
            elif "Rewrite the entire manuscript" in prompt:
                code = "|".join(["revised"]*12)
            return providers.Reply(json.dumps(dict(choice=code,reason="Private accord")))

        with (patch.object(packet,"prepare",prepare),patch("subprocess.check_output",return_value="cli"),
              patch.object(providers,"invoke",side_effect=reply),redirect_stdout(io.StringIO())):
            accord.run(output,None,10,1,parent.source,packet.pin(parent.source/"lock.json"),*parent.paths)
        d = output/"accord"
        review = view.Review(d,packet.pin(d/"lock.json"),parent.source,*parent.paths)
        cls.source,cls.paths = d,(parent.source,*parent.paths)
        cls.plan = review.check()
        cls.raw = review.table()
        cls.earlier = parent.raw,*parent.earlier
        cls.h,cls.data = view.decode_rows(cls.raw,*cls.earlier)

    def test_rejected_proposal_stays_visible_without_exposing_the_grades(self):
        self.assertNotIn(b"Private accord",self.raw+self.h.export())
        events = self.data["events"]
        outcomes = set()
        for i in self.plan.active:
            c = self.data["cases"][i]
            t = c["accord"]
            first = t["vote"][0]
            outcomes.add(first["kept"])
            self.assertEqual(first["edit"],c["petition"]["choice"][0]["edit"])
            self.assertEqual(events[first["casekeep"]]["parents"][-2:],[first["base"],first["edit"]])
            self.assertEqual(events[first["left"]]["parents"],events[first["right"]]["parents"])
            self.assertEqual(events[first["chair"]]["parents"][-2:],[first["left"],first["right"]])
            hidden = set(t["grades"])
            for a in accord.ARMS:
                hidden.update(t["repeat"][a])
                for r in t[a]:
                    hidden.update(r["grades"])
                    votes = sum(events[r[s]]["code"]=="KEEP" for s in ("left","right","chair"))
                    self.assertEqual(r["kept"],a=="vote" and votes>=2)
                    self.assertEqual(r["last"],r["base"] if r["kept"] else r["edit"])
                    self.assertEqual(events[r["critic"]]["parents"][-1],r["last"])
                    self.assertEqual(events[r["defender"]]["feedback"],r["last"])
                    for k in r["grades"]:
                        self.assertEqual(events[k]["parents"],[t["objection"],r["edit"]])
                for k in t["repeat"][a]:
                    self.assertEqual(events[k]["parents"],[t["objection"],t[a][-1]["last"]])
                    self.assertEqual(events[k]["fields"],["review","choice"])
            self.assertTrue(hidden.isdisjoint(events[t["supervisor"]]["parents"]))
            self.assertEqual(events[t["final"]]["fields"],["choice"]*3)
        self.assertEqual(outcomes,{True,False})
        self.assertEqual(self.h.watch_patterns(**view.QUESTION).summary()["excluded"],8)

    def test_check_missing_attempt_and_repeat_size(self):
        rows = self.raw.splitlines(keepends=True)
        with self.assertRaisesRegex(ValueError,"missing turn"):
            view.decode_rows(b"".join(rows[:-1]),*self.earlier)
        j = next(j for j,line in enumerate(rows) if line.startswith(b"avotetwo0-"))
        cells = rows[j].split(b",")
        cells[4] = b"1"
        rows[j] = b",".join(cells)
        with self.assertRaisesRegex(ValueError,"different lengths"):
            view.decode_rows(b"".join(rows),*self.earlier)
