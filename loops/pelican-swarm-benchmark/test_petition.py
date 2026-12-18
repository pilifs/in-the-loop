"""Preserve worker choice, identical repeats, dissent and hidden readings."""
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

import packet
import petition
import petition_review as view
import providers
import test_treaty


class Petition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parent = test_treaty.Treaty
        parent.setUpClass()
        cls.addClassCleanup(parent.doClassCleanups)
        output = parent.source.parent/"petition-run"

        def prepare(kit,directory,contract):
            card = directory/"assignment.md"
            card.write_text("Test assignment")
            contract["inputs"] = dict(assignment=packet.pin(card))
            return card.read_text(), []

        decisions = iter(("OPEN","SKIP"))
        readers = iter(("YES","NO","YES")*14)
        def reply(cli,model,prompt,timeout):
            if cli=="claude":
                raise AssertionError("unexpected seat")
            code = "1"
            if "settle the last two" in prompt:
                code = next(decisions)
            elif "negotiate unaided" in prompt:
                code = "SKIP" if "As critic" in prompt else "OPEN"
            elif "apply the negotiated test" in prompt:
                code = "MORE" if "As critic" in prompt else "DONE"
            elif "anonymous manuscript" in prompt:
                code = next(readers)
            elif "Rewrite the entire manuscript" in prompt:
                code = "|".join(["story"]*12)
            return providers.Reply(json.dumps(dict(choice=code,reason="Private petition")))

        with (patch.object(packet,"prepare",prepare),patch("subprocess.check_output",return_value="cli"),
              patch.object(providers,"invoke",side_effect=reply),redirect_stdout(io.StringIO())):
            petition.run(output,None,10,1,parent.source,packet.pin(parent.source/"lock.json"),*parent.paths)
        d = output/"petition"
        review = view.Review(d,packet.pin(d/"lock.json"),parent.source,*parent.paths)
        cls.source, cls.paths = d,(parent.source,*parent.paths)
        cls.plan = review.check()
        cls.raw = review.table()
        cls.earlier = parent.raw,*parent.earlier
        cls.h,cls.data = view.decode_rows(cls.raw,*cls.earlier)

    def test_petitions_have_no_access_to_hidden_answers(self):
        self.assertNotIn(b"Private petition",self.raw+self.h.export())
        events = self.data["events"]
        self.assertEqual(set(self.plan.opened.values()),{True,False})
        for i in self.plan.active:
            t = self.data["cases"][i]["petition"]
            self.assertEqual(t["identities"],"11111")
            self.assertFalse(t["requested"])
            self.assertEqual([len(t[a]) for a in petition.ARMS],[2,2])
            critic,defender,author = t["petitions"]
            self.assertEqual(events[critic]["parents"],events[defender]["parents"])
            self.assertEqual(events[author]["parents"][-2:],[critic,defender])
            self.assertTrue(set(t["advice"]).isdisjoint(events[author]["parents"]))
            for a in petition.ARMS:
                for r in t[a]:
                    parents = events[r["edit"]]["parents"]
                    self.assertEqual([k for k in parents if k in t["advice"]],
                                     t["advice"] if t["opened"] and a=="choice" else [])
                    self.assertNotIn(self.data["cases"][i]["treaty"]["final"],parents)
                    for k in r["grades"]:
                        self.assertEqual(events[k]["parents"],[t["objection"],r["edit"]])
                        self.assertEqual(events[k]["fields"],["review","choice"])
                        self.assertNotIn(k,events[t["supervisor"]]["parents"])
            self.assertEqual(events[t["final"]]["fields"],["choice"]*3)
        self.assertEqual(self.h.watch_patterns(**view.QUESTION).summary()["excluded"],10)
        self.assertEqual(view.majority(["NO","NO","?"]),"NO")
        self.assertEqual(view.majority(["NO","YES","?"]),"?")

    def test_reject_missing_turn_and_inconsistent_grade_projection(self):
        rows = self.raw.splitlines(keepends=True)
        with self.assertRaisesRegex(ValueError,"missing turn"):
            view.decode_rows(b"".join(rows[:-1]),*self.earlier)
        j = next(j for j,line in enumerate(rows) if line.startswith(b"jbasetwo0-"))
        cells = rows[j].split(b",")
        cells[4] = b"1"
        rows[j] = b",".join(cells)
        with self.assertRaisesRegex(ValueError,"different lengths"):
            view.decode_rows(b"".join(rows),*self.earlier)

    def test_access_precedes_debate_and_keeps_other_branch(self):
        import petition_policy as policy
        result = policy.compare(self.data)
        self.assertEqual(len(result["policies"]),60)
        self.assertEqual(result["selected"]["retained"],2)
        for row in policy.replay(self.data,access="never",rule="either")["stories"]:
            self.assertNotIn("chosen",row)
            self.assertNotIn("ruling",row)
            self.assertEqual(row["paths"]["sealed"]["rounds"],2)
            self.assertEqual(row["paths"]["choice"]["rounds"],0 if self.data["cases"][
                int(row["story"].split("-")[1])-1]["petition"]["opened"] else 2)
            self.assertEqual(len(row["unsupported"]),2)
        for access,count in (("always",2),("either",2),("both",0),("never",0)):
            self.assertEqual(policy.replay(self.data,access)["selected"]["opened"],count)
        for key in ({"rule":"all"},{"access":"no"},{"cap":3.0}):
            with self.assertRaises(ValueError):
                policy.replay(self.data,**key)

    def test_readers_can_pool_equal_text_or_follow_one_seat(self):
        grouped = self.h.watch_repeats(**view.REPEATS)
        summary = grouped.summary()
        self.assertEqual(summary["measured"],30)
        self.assertEqual(sum(summary["pairs"].values()),2*15*14//2)
        self.assertEqual(len(grouped.answer()["groups"]),2)
        self.assertGreater(summary["pairs"]["changed"],0)
        slots = self.h.watch_repeats(**dict(view.REPEATS,by=["story","identity","slot"]))
        self.assertEqual(sum(slots.summary()["pairs"].values()),6*5*4//2)
