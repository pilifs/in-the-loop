"""Exercise nested replay and the sealed appeal boundary without calling a model."""
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

import appeal_review
import forum
import forum_check
import forum_policy
import forum_review as view
import packet
import providers
import test_appeal


class Forum(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prior = test_appeal.Appeal()
        cls.addClassCleanup(prior.doCleanups)
        r = prior.fixture(stop=True)

        paths = cls.paths = [r.directory]
        while hasattr(r,"parent"):
            r = r.parent
            paths.append(r.directory)
        paths.append(r.original.directory)
        cls.parent = view.pin(forum_check.encode(forum.appeal_check.snapshot(paths[0])))

    def fixture(self, more=False, stop=False):
        paths = self.paths
        root = paths[0].parent/self._testMethodName

        def prepare(kit,directory,contract):
            card = directory/"assignment.md"
            card.write_text("Test assignment")
            contract["inputs"] = dict(assignment=packet.pin(card))
            return card.read_text(), []

        drafts = 0

        def reply(cli,model,prompt,timeout):
            nonlocal drafts
            self.assertNotEqual(cli,"claude")
            value = "1"
            if "Revise the whole book" in prompt:
                word = prompt.split("Include the whole word ")[1].split()[0]
                drafts += 1
                if stop and drafts==3:
                    return providers.Reply(error="provider limit")
                value = "|".join([word,str(drafts),*(["fly"]*9),word])
            elif "to continue the dispute" in prompt:
                value = "MORE" if more and "As CRITIC" in prompt else "DONE"
            elif "Would you recommend" in prompt:
                value = "YES"
            return providers.Reply(json.dumps(dict(choice=value,reason="Private forum")))

        with (patch.object(packet,"prepare",prepare), patch("subprocess.check_output",return_value="cli"),
              patch.object(providers,"invoke",side_effect=reply), redirect_stdout(io.StringIO())):
            args = (root,None,10,7,1,forum.maximum(10),30,paths[0],self.parent,*paths[1:])
            if stop:
                with self.assertRaisesRegex(RuntimeError,"provider limit"):
                    forum.run(*args)
            else:
                forum.run(*args)
        directory = root/"forum"
        digest = view.pin(forum_check.encode(forum_check.snapshot(directory))) if stop else packet.pin(directory/"lock.json")
        review = forum_check.Review(directory,digest,*paths,interrupted=stop)
        review.check()
        return review

    def test_blind_pairs_flip_order_and_keep_both_ledgers_separate(self):
        r = self.fixture(True)
        self.assertEqual(len(r.events),forum.maximum(10))
        tables = view.tables(r)
        h,data = view.decode_rows(*tables)
        actual = forum_policy.compare(data)
        self.assertEqual(len(actual["policies"]),45)
        self.assertEqual(actual["unsupported"],{})
        self.assertEqual(forum_policy.replay(data,cap=3)["selected"]["new_ballot_sets"],2)
        self.assertEqual(len(forum_policy.replay(data,extend="both")["unsupported"]),10)
        self.assertTrue(h.export().startswith(appeal_review.decode_rows(*tables[1:])[0].export()))
        self.assertNotIn(b"Private forum",h.export()+tables[0])
        for j,i in enumerate(r.plan.active):
            c = data["cases"][i]
            f = c["forum"]
            self.assertEqual(c["group"],j)
            self.assertEqual(f["identities"],"123")
            self.assertEqual(f["ruling"],"YES")
            for arm in forum.ARMS:
                self.assertEqual(len(f["branches"][arm]),5)
                inputs = data["events"][f"{arm}draft5-{i}"]["parents"]
                for s in forum.appeal.SLOTS:
                    self.assertEqual(f"{s}0-{i}" in inputs,arm=="open" or s==c["lead"])
                    self.assertNotIn(f"{s}1-{i}",inputs)
                self.assertFalse(any(k.startswith("open" if arm=="hold" else "hold") for k in inputs))
            a,b,x,y = [r.initial[f"forum{s}-{i}"] for s in forum.SLOTS]
            self.assertEqual(a,b)
            self.assertEqual(x,y)
            self.assertNotEqual(a,x)
            self.assertNotEqual(h[f"ballot/first-{i}"]["facts"]["pick"],h[f"ballot/reverse-{i}"]["facts"]["pick"])
            self.assertEqual(data["events"][f"forumgrill-{i}"]["controls"],[f"forumshortlist-{j}"])

    def test_restoring_an_omitted_turn_and_refusing_false_identities(self):
        r = self.fixture()
        raw,*parents = view.tables(r)
        h,data = view.decode_rows(raw,*parents)
        i = r.plan.active[0]
        self.assertEqual(len(data["cases"][i]["forum"]["branches"]["hold"]),3)
        self.assertEqual(forum_policy.replay(data,extend="clear")["unsupported"],{})
        data["cases"][i]["forum"]["branches"]["hold"][-1]["left"] = "?"
        self.assertIn(f"holdpress4-{i}",forum_policy.replay(data,extend="clear")["unsupported"])
        self.assertNotIn(f"holdpress4-{i}",forum_policy.replay(data)["unsupported"])
        with self.assertRaisesRegex(ValueError,"wrong appeal"):
            view.decode_rows(raw,b"bad",*parents[1:])
        lines = raw.splitlines(True)
        with self.assertRaisesRegex(ValueError,"missing turn"):
            view.decode_rows(b"".join(lines[:5]+lines[6:]),*parents)
        with self.assertRaisesRegex(ValueError,"invalid finalist"):
            view.decode_rows(raw.replace(b",123,",b",137,",1),*parents)
        self.assertEqual(h.revision,view.decode_rows(raw,*parents)[0].revision)

    def test_incomplete_edit_wave_never_dispatches_reactions(self):
        r = self.fixture(stop=True)
        h,data = view.decode_rows(*view.tables(r))
        self.assertTrue(data["interrupted"])
        self.assertEqual(len(r.plan.missing),2)
        self.assertFalse(any("rebut" in k for k in data["events"]))
        self.assertEqual(sum(e.get("missing",False) for k,e in data["events"].items() if "draft1-" in k),1)
        self.assertEqual(sum(x["kind"]=="forum" for x in h.rows()),0)
