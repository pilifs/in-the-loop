"""Check the continuation, private handoffs and what an offline reader can conclude."""
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

import council
import council_check
import council_review as view
import packet
import production
import providers
import room_review
import test_room_check


class Continuation(unittest.TestCase):
    def fixture(self, choice="LOGIC", clarify="AGAIN"):
        previous = test_room_check.Rooms()
        self.addCleanup(previous.doCleanups)
        parent = previous.fixture("AGAIN")
        root = parent.parent / "next"

        def prepare(kit, directory, contract):
            card = directory / "assignment.md"
            card.write_text("Private assignment")
            contract["inputs"] = dict(assignment=packet.pin(card))
            return card.read_text(), []

        def reply(cli, model, prompt, timeout):
            vote = "1"
            if "Before revising" in prompt:
                vote = choice
            if "Has the author" in prompt:
                vote = "AGAIN if possible"
            if "Confirm what you want" in prompt:
                vote = clarify
            return providers.Reply(json.dumps(dict(choice=vote, reason="Private argument")))

        with (patch.object(packet, "prepare", prepare), patch("subprocess.check_output", return_value="cli"),
              patch.object(providers, "invoke", side_effect=reply), redirect_stdout(io.StringIO())):
            council.run(root,None,10,123,1,council.maximum(10),30,parent,packet.pin(parent/"lock.json"))
        return root/"council",parent

    def reopen(self, directory, parent):
        with patch.object(providers, "invoke", side_effect=AssertionError("offline")):
            review = council_check.Review(directory,packet.pin(directory/"lock.json"),parent)
            self.assertIs(review.check(),review.plan)
            return review

    def test_lookup_supplies_only_the_requested_exchange_and_worker_votes_control_the_cap(self):
        review = self.reopen(*self.fixture())
        p = review.plan
        self.assertEqual(len(review.events),council.maximum(10))
        self.assertEqual(sum(p.word[i]!=p.parent.word[i] for i in p.stories),5)
        for i in p.stories:
            base = p.base[i]
            self.assertEqual(p.posts[f"bare-{i}"].parents,[base])
            self.assertEqual(p.posts[f"recall-{i}"].parents,[f"object1-{i}",f"reply1-{i}",base])
            self.assertEqual(p.posts[f"reverse-{i}"].parents,p.posts[f"forward-{i}"].parents[::-1])
            self.assertEqual(p.rounds[i],9 if i in p.finalists else 3)
        i = p.finalists[0]
        self.assertNotIn(f"clarify4-{i}",p.posts)
        self.assertNotIn(f"clarify9-{i}",p.posts)
        self.assertIn(f"clarify8-{i}",p.posts[f"dispute9-{i}"].controls)
        self.assertNotIn(f"assess-{i}",p.posts[f"query-{i}"].parents)
        parent = room_review.extract(review.original)
        raw = view.extract(review,parent)
        h,data = view.decode_rows(raw,parent)
        self.assertTrue(h.export().startswith(room_review.decode_rows(parent)[0].export()))
        for body in (raw,h.export(),view.page(data)):
            self.assertNotIn(b"Private argument",body)
        self.assertTrue(h[f"decide5-{i}"]["facts"]["leading"]=="AGAIN")
        self.assertEqual(h[f"decide5-{i}"]["facts"]["code"],"?")
        self.assertEqual(h["forward-0"]["facts"]["distinct"],False)
        self.assertNotIn("post/request-0",[x[1] for x in h["prompt/recall-0"]["links"]])
        self.assertIn("post/request-0",[x[1] for x in h["post/recall-0"]["links"]])
        self.assertIn("post/request-0",[x[1] for x in h["bare-0"]["links"]])
        self.assertNotIn("post/request-0",[x[1] for x in h["post/bare-0"]["links"]])

    def test_unclear_lookup_is_not_a_skip_and_unclear_confirmation_ends_debate(self):
        review = self.reopen(*self.fixture(choice="Maybe logic",clarify="AGAIN?"))
        p = review.plan
        self.assertEqual(set(p.requests.values()),{"?"})
        self.assertEqual(set(p.rounds.values()),{3,5})
        self.assertEqual(review.initial["bare-0"],review.initial["recall-0"])
        table = room_review.extract(review.original)
        raw = view.extract(review,table)
        h,data = view.decode_rows(raw,table)
        self.assertEqual(data["cases"][0]["request"],"?")
        with self.assertRaisesRegex(ValueError,"wrong writing"):
            view.decode_rows(raw,table+b"\n")
        for altered in [raw+b"\n",raw.replace(b"request-0,",b"request-1,"),
                        raw.replace(b"clarify5-",b"clarify6-"),raw.replace(b",111,",b",231,"),
                        raw.replace(b"bare-0,1,-,-,-,1",b"bare-0,1,-,-,-,2")]:
            with self.assertRaises(ValueError):
                view.decode_rows(altered,table)

    def test_restored_input_reproduces_the_prior_history_and_catches_a_relabelled_vote(self):
        d,parent = self.fixture(choice="RHYTHM",clarify="SEND")
        review = self.reopen(d,parent)
        self.assertEqual(review.plan.posts["recall-0"].parents[:2],["object2-0","reply2-0"])
        path = parent/"calls"/(review.answers["reply2-0"].id+".out")
        original = path.read_bytes()
        path.unlink()
        with self.assertRaises(ValueError):
            self.reopen(d,parent)
        path.write_bytes(original)
        self.assertEqual(self.reopen(d,parent).h.revision,review.h.revision)
        log = d/"events.jsonl"
        rows = [json.loads(s) for s in log.read_bytes().splitlines()]
        ballot = next(r for r in rows if r["stage"]=="reverse")
        for k in ("links","parents"):
            ballot[k].reverse()
        log.write_text("".join(production.compact(row)+"\n" for row in rows))
        lock = d/"lock.json"
        packet.dump(lock,dict(json.loads(lock.read_bytes()),**{"events.jsonl":packet.pin(log)}))
        with self.assertRaisesRegex(ValueError,"handoff"):
            self.reopen(d,parent)

    def test_stale_words_are_checked_even_when_the_new_echo_is_present(self):
        text = "|".join(["Ring!", "wheel","rolled"]+["roll"]*8+["ring"])
        self.assertEqual(view.measure("a",text,"ring","roll"),(12,1,0,1,8,12))
        self.assertEqual(view.measure(text,text,"ring","ring"),(12,1,0,1,0,0))

    def test_changed_occurrences_only_require_new_elections_for_changed_manuscripts(self):
        import council_policy
        review = self.reopen(*self.fixture())
        parent = room_review.extract(review.original)
        _,data = view.decode_rows(view.extract(review,parent),parent)
        self.assertEqual(len(council_policy.report(data)["policies"]),72)
        switched = council_policy.report(data,"reverse","reverse")
        self.assertEqual(switched["selected"]["moved"],10)
        self.assertFalse(switched["unsupported"])
        c = data["cases"][0]
        c["identities"] = "123"
        self.assertEqual(council_policy.report(data,"reverse","reverse")["selected"]["new_ballots"],1)
        recorded = data["events"][c["pick"]+"-0"]
        recorded["check"]["passed"] = True
        protected = council_policy.report(data,"reverse","reverse",True)
        self.assertFalse(protected["unsupported"])
        self.assertEqual(protected["selected"]["protected"],1)
        self.assertEqual(protected["stories"][0]["source"],recorded["id"])
