"""Use three real scheduling layers and a tiny offline client."""
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

import clinic
import clinic_check
import clinic_review as view
import council_review
import packet
import production
import providers
import room_review
import test_council


class Clinic(unittest.TestCase):
    def fixture(self, *, repeat=False):
        prior = test_council.Continuation()
        self.addCleanup(prior.doCleanups)
        parent, rooms = prior.fixture()
        root = parent.parent / "next"

        def prepare(kit, directory, contract):
            card = directory / "assignment.md"
            card.write_text("Private assignment")
            contract["inputs"] = dict(assignment=packet.pin(card))
            return card.read_text(), []

        def reply(cli, model, prompt, timeout):
            value = "1"
            if "Would you request" in prompt:
                value = "SKIP"
            elif "Revise the whole winning" in prompt:
                word = prompt.split("Include the whole word ")[1].split()[0]
                value = "|".join([word, *(["bird"]*10), word])
            elif "Your last vote" in prompt:
                value = "FIX" if repeat else "KEEP"
            elif "SEND for supervisor" in prompt:
                value = "AGAIN" if repeat else "SEND"
            return providers.Reply(json.dumps(dict(choice=value,reason="Private argument")))

        with (patch.object(packet,"prepare",prepare), patch("subprocess.check_output",return_value="cli"),
              patch.object(providers,"invoke",side_effect=reply), redirect_stdout(io.StringIO())):
            clinic.run(root, None, 10, 8, 1, clinic.maximum(10), 30, parent, packet.pin(parent/"lock.json"), rooms)
        return root/"clinic",parent,rooms

    def reopen(self, directory, parent, original):
        with patch.object(providers, "invoke", side_effect=AssertionError("offline")):
            review = clinic_check.Review(directory, packet.pin(directory/"lock.json"), parent, original)
            review.check()
            return review

    def tables(self, review):
        original = room_review.extract(review.parent.original)
        parent = council_review.extract(review.parent, original)
        return view.extract(review, parent), parent, original

    def test_worker_can_reopen_a_pass_and_see_only_the_current_check(self):
        review = self.reopen(*self.fixture(repeat=True))
        p = review.plan
        self.assertEqual(len(review.events), clinic.maximum(10))
        raw, parent, original = self.tables(review)
        h, data = view.decode_rows(raw, parent, original)
        self.assertTrue(h.export().startswith(council_review.decode_rows(parent,original)[0].export()))
        self.assertNotIn(b"Private argument", h.export()+raw)
        self.assertEqual(h["post/defend-0"]["facts"]["agent"][:4], "head")
        self.assertEqual(h["post/worker-defend-0"]["facts"]["agent"][:6], "worker")
        for i, c in enumerate(data["cases"]):
            self.assertEqual(c["rounds"], 10 if c["selected"] else 5)
            self.assertTrue(c["reopened"])
            self.assertEqual(c["ask"], "SKIP")
            self.assertTrue(h["test/"+c["chosen"]]["facts"]["passed"])
            self.assertEqual(review.initial[f"quiet-{i}"], review.initial[f"twin-{i}"])
            self.assertEqual(h[f"prompt/report-{i}"]["links"], h[f"prompt/quiet-{i}"]["links"] +
                             [["from","test/"+c["base"],"literal check supplied last"]])
            self.assertEqual(data["events"][f"revise5-{i}"]["feedback"], c["chosen"])
            self.assertNotIn(f"reverse-{i}", c["events"])
            if c["selected"]:
                self.assertEqual(data["events"][f"judge-{i}"]["feedback"], c["last"])
        first = review.answers["report-0"]
        evidence = review.h["prompt/"+first.id]["facts"]["spans"][-1]
        self.assertEqual(evidence["id"], "field/test-"+p.base[0]+"/choice")

    def test_missing_feedback_and_impossible_public_counts_cannot_pass_as_observed(self):
        d, parent, original = self.fixture()
        r = self.reopen(d, parent, original)
        self.assertFalse(r.plan.reopened)
        self.assertEqual(set(r.plan.rounds.values()), {4,6})
        raw, previous, prior = self.tables(r)
        h,data = view.decode_rows(raw, previous, prior)
        group = h["post/advance-0"]
        self.assertEqual(sum(ref.startswith("test/") for _, ref, *_ in group["links"]), 5)
        self.assertFalse(any(ref.startswith("test/") for _,ref,*_ in h["prompt/advance-0"]["links"]))
        self.assertEqual(data["cases"][0]["identities"], "111")
        for body in (raw+b"\n",raw.replace(b"quiet-0,", b"quiet-1,"),
                     raw.replace(b"appeal-0,1,KEEP,KEEP,", b"appeal-0,1,FIX,FIX,"),
                     raw.replace(b"report-0,1,-,-,-,12,1", b"report-0,1,-,-,-,12,0")):
            with self.assertRaises(ValueError):
                view.decode_rows(body, previous, prior)
        with self.assertRaises(ValueError):
            view.decode_rows(raw, previous+b" ", prior)
        path = d/"calls"/(r.answers["report-0"].id+".in")
        correct = path.read_bytes()
        path.unlink()
        with self.assertRaisesRegex(ValueError, "regular production file"):
            self.reopen(d, parent, original)
        path.write_bytes(correct)
        self.assertEqual(self.reopen(d, parent, original).h.revision, r.h.revision)
        logfile = d/"events.jsonl"
        rows = [json.loads(x) for x in logfile.read_bytes().splitlines()]
        a = next(x for x in rows if x["stage"] == "appeal")
        a["links"][-1]["id"] = a["parents"][-1] = "test-wrong"
        logfile.write_text("".join(production.compact(x)+"\n" for x in rows))
        lock = d/"lock.json"
        packet.dump(lock, dict(json.loads(lock.read_bytes()), **{"events.jsonl":packet.pin(logfile)}))
        with self.assertRaisesRegex(ValueError, "handoff"):
            self.reopen(d,parent,original)

    def test_check_is_case_insensitive_and_interior_counts_require_twelve_nonempty_spreads(self):
        text = "|".join(["Ring!", *(["a bird"]*10), "ring"])
        self.assertTrue(clinic.inspect(text, "ring", "roll")["passed"])
        self.assertFalse(clinic.inspect(text.replace("bird","roll"), "ring", "roll")["passed"])
        self.assertEqual(view.interior(text, text.replace("bird","pelican",1)),1)
        self.assertEqual(view.interior(text, text.replace("a bird","")), "-")

    def test_policy_reuse_stops_at_changed_history_even_when_ballot_bytes_survive(self):
        import importlib.util
        from pathlib import Path
        path = Path(__file__).with_name("clinic-study") / "policies.py"
        spec = importlib.util.spec_from_file_location("clinic_policies",path)
        policy = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(policy)
        r = self.reopen(*self.fixture(repeat=True))
        _,data = view.decode_rows(*self.tables(r))
        original = policy.compare(data)
        self.assertEqual(len(original["policies"]),50)
        self.assertEqual(original["unsupported"],{})
        self.assertEqual(original["selected"]["known_finals"],2)
        repair = policy.replay(data, preserve=True)
        self.assertEqual(repair["selected"]["election_passes"],10)
        self.assertEqual(repair["selected"]["preserved"],10)
        self.assertEqual(repair["selected"]["elections"],2)
        self.assertEqual(repair["selected"]["known_finals"],0)
        for i,c in enumerate(data["cases"]):
            prior = data["events"][c["chosen"]]["check"]
            data["events"][f"revise5-{i}"]["check"] = dict(prior,identical=True,previous=c["chosen"])
        skipped = policy.replay(data, "miss")
        self.assertEqual(skipped["selected"]["elections"],0)
        self.assertEqual([v["needs"] for v in skipped["unsupported"].values()],["different history"]*2)
        i = r.plan.finalists[0]
        data["events"][f"settle6-{i}"]["code"] = "SEND"
        shorter = policy.replay(data,minimum=1)
        self.assertEqual(shorter["unsupported"][f"inquire-{i}"]["needs"],"supervisor question")
        for n in (8,9,10):
            del data["events"][f"settle{n}-{i}"]
        longer = policy.replay(data,minimum=4)
        self.assertEqual(longer["unsupported"][f"attack8-{i}"]["needs"],"another debate")
        with self.assertRaises(ValueError):
            policy.replay(data,minimum=True)

    def test_reviewer_filters_are_checked_and_returned_prose_remains_data(self):
        from pathlib import Path
        import runpy
        import sys
        import tempfile
        from itl_inference import Ledger
        study = Path(__file__).with_name("clinic-study")
        with patch.object(sys,"path",[str(study),*sys.path]), patch.dict(sys.modules):
            reader = runpy.run_path(str(study/"review.py"))
        h = Ledger()
        for stage in clinic.EDITS:
            h.add(stage+"-0","revision","fixture",
                  facts=dict(story="story-0001",stage=stage,ask="SKIP",passed=stage=="report"))
        q = dict(kind="revision",by=["story"],arm="stage",arms=list(clinic.EDITS),measure="passed")
        draft = dict(reviewer="Reader",revision=h.revision,question=q,cites=[["report-0","passed"]],
                     interpretation="Test </script> this",challenge="Recheck",experiment="Repeat")
        with tempfile.TemporaryDirectory() as tmp:
            paths = [Path(tmp)/k for k in ("one","two")]
            paths[0].write_text(json.dumps(draft))
            q["where"] = {"ask":"CHECK"}
            paths[1].write_text(json.dumps(draft))
            discussion = reader["discussion"](h,paths)
            a,b = discussion["reviews"]
            self.assertEqual(len(a["answer"]["changed"]),1)
            self.assertEqual(len(b["answer"]["excluded"]),3)
            page = reader["annotated"]({},discussion)
            self.assertNotIn(b"Test </script>",page)
            self.assertIn(b"Test \\u003c/script>",page)
            q["where"] = {"unsupported":"yes"}
            paths[1].write_text(json.dumps(draft))
            with self.assertRaisesRegex(ValueError,"filter"):
                reader["discussion"](h,paths)
            paths[1].write_text(json.dumps(dict(draft,revision="different")))
            with self.assertRaisesRegex(ValueError,"inventory"):
                reader["discussion"](h,paths)
