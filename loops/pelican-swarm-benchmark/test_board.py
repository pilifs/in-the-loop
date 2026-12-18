"""Reconstruct a small board from all four schedulers without model access."""
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

import board
import board_check
import board_policy
import board_review as view
import clinic_review
import packet
import providers
import test_clinic


class Board(unittest.TestCase):
    def fixture(self, vote):
        prior = test_clinic.Clinic()
        self.addCleanup(prior.doCleanups)
        clinic,council,rooms = prior.fixture()
        root = clinic.parent / "next"

        def prepare(kit,directory,contract):
            card = directory/"assignment.md"
            card.write_text("Private assignment")
            contract["inputs"] = dict(assignment=packet.pin(card))
            return card.read_text(), []

        def reply(cli,model,prompt,timeout):
            value = "1"
            if "Revise the entire final" in prompt:
                word = prompt.split("Include the whole word ")[1].split()[0]
                value = "|".join([word,"owl",*(["bird"]*9),word])
            elif "test the winning edit" in prompt:
                value = vote if "As the CRITIC" in prompt else "DONE"
            elif "Challenge it on" in prompt:
                value = "2"
            return providers.Reply(json.dumps(dict(choice=value,reason="Private argument")))

        with (patch.object(packet,"prepare",prepare), patch("subprocess.check_output",return_value="cli"),
              patch.object(providers,"invoke",side_effect=reply), redirect_stdout(io.StringIO())):
            board.run(root,None,10,7,1,board.maximum(10),30,clinic,packet.pin(clinic/"lock.json"),council,rooms)
        return root/"board",clinic,council,rooms

    def reopen(self,directory,*previous):
        with patch.object(providers,"invoke",side_effect=AssertionError("offline")):
            r = board_check.Review(directory,packet.pin(directory/"lock.json"),*previous)
            r.check()
            return r

    def test_debate_retains_both_arguments_and_the_original_controls(self):
        r = self.reopen(*self.fixture("MORE"))
        self.assertEqual(len(r.events),board.maximum(10))
        tables = view.tables(r)
        h,data = view.decode_rows(*tables)
        self.assertTrue(h.export().startswith(clinic_review.decode_rows(*tables[1:])[0].export()))
        self.assertNotIn(b"Private argument",h.export()+tables[0])
        self.assertEqual(sum(c["finalist"] for c in data["cases"]),2)
        for i,c in enumerate(data["cases"]):
            if not c["active"]:
                self.assertEqual(c["rounds"],[])
                continue
            self.assertEqual(len(c["rounds"]),5)
            self.assertNotIn(f"attack6-{i}",c["events"])
            brief = h[f"prompt/brief1-{i}"]["links"]
            file = h[f"prompt/file1-{i}"]["links"]
            self.assertEqual([k for _,k,_ in file],[f"post/objectboard1-{i}",f"post/stand1-{i}",
                                                       f"post/digest1-{i}","post/"+c["base"]])
            self.assertEqual([k for _,k,_ in brief],[k for _,k,_ in file[2:]])
            self.assertEqual(h[f"brief1-{i}"]["facts"]["changed"],[2])
            self.assertFalse(h[f"brief1-{i}"]["facts"]["conflict"])
            self.assertTrue(h[f"brief1-{i}"]["facts"]["kept"])
            self.assertTrue(h[f"brief1-{i}"]["facts"]["addressed"])
            self.assertFalse(h[f"brief2-{i}"]["facts"]["addressed"])
            self.assertEqual(r.initial[f"brief1-{i}"],r.initial[f"echo1-{i}"])
            self.assertNotIn(f"left2-{i}",data["events"][f"right2-{i}"]["parents"])
        self.assertEqual(board_policy.compare(data)["unsupported"],{})
        self.assertEqual(board_policy.replay(data,extend="both")["selected"]["matches"],2)
        i = r.plan.active[0]
        pick = r.plan.picks[1,i]
        data["events"][f"{pick}1-{i}"]["check"]["kept"] = False
        result = board_policy.replay(data,"kept","both",3)
        self.assertEqual(result["selected"]["matches"],1)
        self.assertEqual(result["selected"]["finals"],3)
        self.assertEqual(set(result["unsupported"]),{f"left1-{i}",f"right1-{i}","match-1"})

    def test_missing_input_wrong_pin_changed_mask_and_unclear_votes(self):
        d,*previous = self.fixture("MORE if possible")
        r = self.reopen(d,*previous)
        tables = view.tables(r)
        h,data = view.decode_rows(*tables)
        i = r.plan.active[0]
        self.assertEqual(len(data["cases"][i]["rounds"]),2)
        self.assertEqual(h[f"post/left2-{i}"]["facts"]["code"],"?")
        self.assertEqual(h[f"post/left2-{i}"]["facts"]["leading"],"MORE")
        raw,*rest = tables
        for bad in (raw+b"\n",raw.replace(b"010000000000",b"011",1),raw.replace(b"brief1-",b"other-",1)):
            with self.assertRaises(ValueError):
                view.decode_rows(bad,*rest)
        with self.assertRaisesRegex(ValueError,"wrong clinic"):
            view.decode_rows(raw,b"other",*rest[1:])
        a = r.answers[f"file1-{i}"]
        path = d/"calls"/(a.id+".in")
        body = path.read_bytes()
        path.unlink()
        with self.assertRaisesRegex(ValueError,"regular production file"):
            self.reopen(d,*previous)
        path.write_bytes(body)
        self.assertEqual(self.reopen(d,*previous).h.revision,r.h.revision)

    def test_retention_is_unknown_when_positions_cannot_be_compared(self):
        demand = dict(target="1",protect="?")
        text = "Bird!|" * 11 + "tide"
        self.assertEqual(view.movement(text,text.lower().replace("!","")),"0"*12)
        self.assertEqual(view.movement(text,"broken"),"-")
        self.assertIsNone(view.compare(board.clinic.inspect(text,"bird","bird"),
                                       board.clinic.inspect(text,"bird","bird"),"0"*12,demand)["kept"])
        start = board.clinic.inspect(text,"bird","bird")
        self.assertIsNone(view.compare(dict(beats=0),start,"-",demand)["addressed"])
        with self.assertRaisesRegex(ValueError,"unchanged spreads"):
            view.compare(dict(start,open=0),start,"0"*12,demand)

    def test_reviewers_can_separate_conflicts_without_replacing_the_history(self):
        from pathlib import Path
        import runpy
        import sys
        import tempfile
        from itl_inference import Ledger
        study = Path(__file__).with_name("board-study")
        with patch.object(sys,"path",[str(study),*sys.path]), patch.dict(sys.modules):
            reader = runpy.run_path(str(study/"review.py"))
        h = Ledger()
        for i in (0,1):
            for arm in board.EDITS:
                h.add(f"{arm}1-{i}","retention","test",
                      facts=dict(story=f"story-{i+1:04}",round=1,arm=arm,conflict=i==0,kept=i==1 or arm!="file"))
        draft = dict(question=dict(reader["QUESTION"],where={"conflict":True}),revision=h.revision,
                     reviewer="First",cites=[["brief1-0","kept"]],interpretation="</script>",
                     challenge="Look for a competing demand",experiment="Repeat")
        with tempfile.TemporaryDirectory() as tmp:
            a,b = Path(tmp)/"first",Path(tmp)/"second"
            a.write_text(json.dumps(draft))
            draft["question"]["where"] = {"conflict":False}
            b.write_text(json.dumps(draft))
            result = reader["discussion"](h,[a,b])
            left,right = result["reviews"]
            self.assertEqual(len(left["answer"]["changed"]),1)
            self.assertEqual(len(right["answer"]["same"]),1)
            self.assertEqual(len(right["answer"]["excluded"]),3)
            self.assertEqual(h.revision,draft["revision"])
            self.assertIn(b"\\u003c/script>",reader["annotated"]({},result))
            draft["question"]["where"] = {"conflict":1}
            b.write_text(json.dumps(draft))
            with self.assertRaisesRegex(ValueError,"filter"):
                reader["discussion"](h,[a,b])
