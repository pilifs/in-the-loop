"""A small two-edition production with a withheld card, malformed code and repair."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

import edition_review as reader
import edition_trial as trial
import packet
import providers
import scorecard
import test_roundtable


class Edition(unittest.TestCase):
    def fixture(self, send):
        folder, original, _ = test_roundtable.Roundtable.fixture(self)
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name) / "study"

        def prepare(kit, target, contract):
            path = target / "assignment.md"
            path.write_text("Private card")
            contract["inputs"] = dict(assignment=packet.pin(path))
            return path.read_text(), []

        first = True
        def reply(cli, model, prompt, timeout):
            nonlocal first
            if first:
                first = False
                return providers.Reply("bad json")
            self.assertNotIn("DO NOT FORWARD", prompt)
            if "Before drafting" in prompt:
                code = "READ" if "current wording card" in prompt else "unclear"
            elif trial.WRITE in prompt:
                self.assertNotIn("lookup note",prompt)
                code = "Private draft"
            elif "Review only" in prompt:
                self.assertNotIn("kick the tires", prompt)
                code = "RETURN" if send else "accept"
            elif "Revise your" in prompt:
                code = re.search(r"include (\w+) and omit",prompt)[1]
            elif "Ask the writer" in prompt:
                code = "peer" if send else "unclear"
            else:
                code = "Y"
            reason = "lookup note" if "Before drafting" in prompt else "private </script>"
            return providers.Reply(json.dumps(dict(choice=code, reason=reason)))

        with patch.object(packet, "prepare", prepare), patch.object(trial.jury.subprocess, "check_output",
                return_value="cli"), patch.object(providers, "invoke", side_effect=reply), redirect_stdout(io.StringIO()):
            trial.run(root, None, folder, packet.pin(folder / "lock.json"), 413, 1, 90, 30)
        d = root / "edition"
        r = reader.Review(d,packet.pin(d/"lock.json"),folder)
        with patch.object(providers, "invoke", side_effect=AssertionError("offline")):
            data = r.check()
        self.assertTrue(r.h.export().startswith(original.h.export()))
        scores = scorecard.extract(r.cases)
        rows = reader.extract(data, scores)
        public, shared = reader.decode_rows(rows, scores)
        self.assertEqual(reader.extract(shared,scores),rows)
        self.assertNotIn(b"Private",rows+public.export()+r.h.export())
        self.assertNotIn(b"private </script>",reader.page(data))
        return r,shared,public,rows,scores

    def test_peer_repair_has_a_separate_path_to_the_current_rule(self):
        review, data, h, _, _ = self.fixture(True)
        self.assertEqual(len(review.events),trial.maximum(4)+1)
        for i,c in enumerate(data["cases"]):
            if not c["selected"]:
                continue
            for a,control in [("plain","carry"),("named","push")]:
                key = trial.cell(i,"Luna",a)
                self.assertEqual(review.initial["draft-"+key],review.initial["draft-"+trial.cell(i,"Luna",control)])
                vote = c["votes"]["Luna"][a]
                self.assertEqual(vote["lookup"],"read" if a == "named" else "invalid")
                self.assertFalse(vote["initial"])
                self.assertTrue(vote["final"])
                current = "current/"+c["id"]
                for graph in [h,review.h]:
                    def parents(stage):
                        return [x[1] for x in graph[stage+"/"+vote["id"]]["links"]]
                    self.assertEqual(current in parents("draft"), a=="named")
                    self.assertIn(current,parents("check"))
                    self.assertIn(current,parents("repair"))
        self.assertEqual(sum("panel" in v for c in data["cases"] if c["selected"]
                             for votes in c["votes"].values() for v in votes.values()),2)

    def test_declined_repair_cannot_replace_a_line_or_fabricate_a_panel(self):
        r,data,h,raw,scores = self.fixture(False)
        self.assertFalse(any(e["stage"] in ("repair","answer") for e in r.events.values()))
        self.assertEqual(len(h.search("edition","final","eq",False).answer()["matches"]),20)
        for bad in [raw.replace(b".accept.0.",b".accept.1.",1),
                    raw.replace(b".invalid.Y",b".-.-",1),raw.replace(b"fixed.",b"read.",1)]:
            with self.assertRaises(ValueError):
                reader.decode_rows(bad,scores)
        with self.assertRaises(ValueError):
            reader.decode_rows(raw, scores+b"\n")

    def test_word_counts_use_line_alone_and_keep_both_terms(self):
        card = dict(current="ding", forbid="ring")
        self.assertEqual(trial.count("DING, ding-ding. ring? wring dinging _ding",card),(3,1))
        self.assertFalse(trial.passes((3,1)))
        self.assertTrue(trial.passes((2,0)))
        self.assertFalse(trial.passes((0,0)))

    def test_replay_preserves_stage_sources_and_counts_only_work_before_stop(self):
        import runpy
        path = Path(__file__).parent / "edition-study/challenge.py"
        policy = runpy.run_path(str(path))
        _, data, _, _, _ = self.fixture(True)
        choices = policy["report"](data, changed="named", stable="fresh", stop="draft")
        self.assertEqual(len(choices["policies"]),50)
        self.assertEqual(len(choices["outside"]),2)
        before = choices["selected_rows"]
        after = policy["replay"](data["cases"],changed="named",stable="fresh")
        self.assertEqual([r["source"] for r in before],[r["source"] for r in after])
        self.assertEqual(sorted(r["arm"] for r in before), ["fresh","fresh","named","named"])
        for a,b in zip(before,after):
            self.assertFalse(a["passed"])
            self.assertTrue(b["passed"])
            self.assertEqual((a["repairs"],b["repairs"],b["calls"]-a["calls"]),(0,1,2))
