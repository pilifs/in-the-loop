"""Exercise a live-shaped debate from the archive decision through the supervisor."""
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

import exchange
import exchange_review as view
import packet
import providers
import test_placement


class Exchange(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parent = test_placement.Placement
        parent.setUpClass()
        cls.addClassCleanup(parent.doClassCleanups)
        source = parent.source
        output = source.parent/"next"

        def prepare(kit,directory,contract):
            card = directory/"assignment.md"
            card.write_text("Test assignment")
            contract["inputs"] = dict(assignment=packet.pin(card))
            return card.read_text(), []

        def reply(cli,model,prompt,timeout):
            if cli=="claude":
                raise AssertionError("unexpected seat")
            code = "1"
            if "Demand another debate" in prompt:
                code = "MORE" if "one of MORE, DONE" in prompt else "DONE"
            elif "anonymous manuscript" in prompt:
                code = "YES"
            elif "Rewrite the whole manuscript" in prompt:
                code = "|".join(["story"]*12)
            return providers.Reply(json.dumps(dict(choice=code,reason="Private exchange")))

        with (patch.object(packet,"prepare",prepare),patch("subprocess.check_output",return_value="cli"),
              patch.object(providers,"invoke",side_effect=reply),redirect_stdout(io.StringIO())):
            exchange.run(output,None,10,1,source,packet.pin(source/"lock.json"),*parent.paths)
        d = output/"exchange"
        cls.source,cls.paths = d,[source,*parent.paths]
        review = view.Review(d,packet.pin(d/"lock.json"),source,*parent.paths)
        cls.plan = review.check()
        cls.raw = review.table()
        recall = test_placement.test_recall.Recall
        cls.earlier = parent.raw,recall.raw,*recall.prior
        cls.h,cls.data = view.decode_rows(cls.raw,*cls.earlier)
        cls.monitor = view.exchange_watch.Watch(review.contract)
        with (d/"events.jsonl").open("rb") as f:
            cls.monitor.poll(f)

    def test_worker_ballots_enter_only_the_assigned_history(self):
        self.assertEqual(len(self.plan.posts),exchange.maximum(10))
        view.exchange_watch.compare(self.monitor.report(),self.h,view.QUESTION,view.GRADES)
        self.assertNotIn(b"Private exchange",self.raw+self.h.export())
        events = self.data["events"]
        self.assertEqual(self.h.watch_patterns(**view.QUESTION).agreements()["agreements"],
                         [dict(pattern=[1,1,2,2],cases=16,
                               example=dict(story=self.data["cases"][self.plan.active[0]]["id"],round=1,speaker="critic"))])
        for i in self.plan.active:
            x = self.data["cases"][i]["exchange"]
            self.assertEqual(len(x["opened"]),6)
            self.assertEqual(x["request"],"FIRST")
            panel = events[f"exchangegrill-{i}"]["parents"]
            self.assertIn(x["lookup"],panel)
            self.assertNotIn(x["lookup"][3:],panel)
            self.assertEqual(panel[-1],x["last"])
            for r in x["rounds"]:
                self.assertEqual(r["identities"][-1],r["identities"][-2])
                for role,group in r["votes"].items():
                    for v,k in group.items():
                        self.assertEqual(k in panel,v==r["used"][role])
                for s,k in r["grades"].items():
                    self.assertNotIn(k,panel)
                    self.assertEqual(events[k]["parents"],[f"xobject{r['n']}-{i}",r["versions"][s]])
                    self.assertEqual(events[k]["fields"],["review","choice"])
                self.assertEqual(events[r["ballot"]]["fields"],["choice"]*3)

    def test_rejects_missing_replies_and_inconsistent_lengths(self):
        lines = self.raw.splitlines(keepends=True)
        with self.assertRaisesRegex(ValueError,"missing turn"):
            view.decode_rows(b"".join(lines[:-1]),*self.earlier)
        pos = next(i for i,line in enumerate(lines) if line.startswith(b"xrepeatcritic1-"))
        fields = lines[pos].split(b",")
        fields[4] = b"1"
        lines[pos] = b",".join(fields)
        with self.assertRaisesRegex(ValueError,"unequal vote request"):
            view.decode_rows(b"".join(lines),*self.earlier)

    def test_time_and_usage_keep_unknown_counts_separate_from_zero(self):
        event = dict(started=11.25,seconds=1.1,usage=dict(input=0,cached=None,output=13,other="private"))
        raw = view.measure(event,10)
        self.assertEqual(raw,"1250/1100/0/-/13")
        self.assertEqual(view.measurements(raw,1),[dict(offset_ms=1250,duration_ms=1100,input=0,output=13)])
        for bad in (raw+"+"+raw,"1/2/3","-/1/2/3/4","1/2/3/4/not-a-count"):
            with self.assertRaises(ValueError):
                view.measurements(bad,1)
        k = next(iter(self.plan.posts))
        row = self.h["exchange/"+k+"/1"]
        self.assertIn("duration_ms",row["facts"])
        self.assertEqual(row["gaps"]["cached"],"unreported")
