"""Exercise a nine-stage study with tiny stand-ins and no provider access."""
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

import focus
import forum_review
import packet
import providers
import recall
import recall_review as view
import test_forum


class Recall(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = test_forum.Forum
        base.setUpClass()
        cls.addClassCleanup(base.doClassCleanups)
        trial = base()
        forum = trial.fixture(True)
        source = forum.directory
        root = source.parent/"recent-run"
        output = source.parent/"recall-run"

        def prepare(kit,directory,contract):
            card = directory/"assignment.md"
            card.write_text("Test assignment")
            contract["inputs"] = dict(assignment=packet.pin(card))
            return card.read_text(), []

        archive = iter(["READERS","FIRST","PASS","unclear"])
        edits = 0

        def reply(cli,model,prompt,timeout):
            nonlocal edits
            if cli=="claude":
                raise AssertionError("unexpected seat")
            value = "1"
            if "Ask the archive" in prompt:
                value = next(archive)
            elif "demand another full rewrite" in prompt:
                parents = json.loads(prompt.split("Inputs in order: ")[1].split("\n")[0])
                value = "DONE" if parents[-2]["choice"]=="PASS" else "unclear"
            elif "rewrite the whole manuscript" in prompt:
                word = prompt.split("Include the whole word ")[1].split()[0]
                edits += 1
                value = "|".join([word,str(edits),*(["fly"]*9),word])
            elif "keep debating" in prompt:
                value = "MORE" if "As critic" in prompt else "DONE"
            return providers.Reply(json.dumps(dict(choice=value,reason="Private response")))

        with (patch.object(packet,"prepare",prepare), patch("subprocess.check_output",return_value="cli"),
              patch.object(providers,"invoke",side_effect=reply), redirect_stdout(io.StringIO())):
            focus.run(root,None,10,1,source,packet.pin(source/"lock.json"),*trial.paths)
            paths = [root/"focus",source,*trial.paths]
            recall.run(output,None,10,1,paths[0],packet.pin(paths[0]/"lock.json"),*paths[1:])
        d = output/"recall"
        cls.source, cls.paths = d, paths
        r = view.Review(d,packet.pin(d/"lock.json"),*paths)
        cls.p = r.check()
        cls.raw = r.table()
        fr = focus.Review(paths[0],packet.pin(paths[0]/"lock.json"),*paths[1:])
        fr.check()
        cls.prior = (fr.table(),*forum_review.tables(forum))
        cls.h,cls.data = view.decode_rows(cls.raw,*cls.prior)

    def test_older_sources_and_recent_votes_are_new_inputs_only_on_the_new_branch(self):
        self.assertEqual(len(self.p.previous),9)
        self.assertEqual(self.h.watch_patterns(**view.QUESTION).summary()["unknown"],0)
        for key,e in self.data["events"].items():
            if key.startswith("repeat") and key.removeprefix("repeat") in self.data["events"]:
                if key.removeprefix("repeat").startswith(("hold","open")):
                    self.assertEqual(e["parents"],self.data["events"][key.removeprefix("repeat")]["parents"])
                    self.assertTrue(all(j in self.data["events"] for j in e["parents"]))
        self.assertNotIn(b"Private response",self.raw+self.h.export())
        for (arm,i),archive in self.p.opened.items():
            row = self.data["cases"][i]["recall"]["branches"][arm]
            events = self.data["events"]
            self.assertEqual(len(row["rounds"]),0 if row["request"]=="PASS" else 3)
            self.assertEqual(len(archive),6 if row["request"] in ("READERS","FIRST") else 0)
            votes = row["votes"]["critic"]
            short,echo,linked = [events[votes[v]] for v in recall.VIEWS]
            self.assertEqual(echo["parents"],short["parents"])
            self.assertEqual(linked["parents"],archive+short["parents"])
            self.assertEqual(short["parents"][-3:-1],[f"recent{arm}{s}3-{i}" for s in focus.SIDES])
            if row["rounds"]:
                self.assertFalse(events[row["last"]]["check"]["identical"])
                inputs = events[row["last"]]["parents"]
                self.assertIn(linked["id"],inputs)
                self.assertNotIn(short["id"],inputs)
                self.assertNotIn(f"{arm}draft4-{i}",inputs)
        self.assertEqual(self.h.watch_patterns(**view.QUESTION).summary()["cases"],
                         dict(changed=0,same=2,unresolved=6))

    def test_refuse_wrong_focus_snapshot_missing_votes_or_changed_input_length(self):
        with self.assertRaisesRegex(ValueError,"wrong recall source"):
            view.decode_rows(self.raw,b"",*self.prior[1:])
        lines = self.raw.splitlines(True)
        with self.assertRaisesRegex(ValueError,"missing turn"):
            view.decode_rows(b"".join(lines[:-1]),*self.prior)
        with self.assertRaisesRegex(ValueError,"unchanged draft"):
            view.decode_rows(self.raw.replace(b",12,12,",b",11,12,",1),*self.prior)
        j = next(i for i,line in enumerate(lines) if b"echocritic" in line)
        fields = lines[j].split(b",")
        fields[4] = b"1"
        lines[j] = b",".join(fields)
        with self.assertRaisesRegex(ValueError,"archive sizes"):
            view.decode_rows(b"".join(lines),*self.prior)

    def test_expanding_the_cap_requires_new_arguments_and_stopping_early_needs_a_new_vote(self):
        import recall_policy
        actual = recall_policy.compare(self.data)
        self.assertEqual(actual["unsupported"],{})
        self.assertEqual(len(actual["policies"]),45)
        self.assertEqual(actual["selected"]["supported_rounds"],9)
        more = recall_policy.replay(self.data,cap=4)
        self.assertEqual(more["selected"]["new_debates"],3)
        self.assertTrue(all("object4-" in k for k in more["unsupported"]))
        stop = recall_policy.replay(self.data,"echo","both",1)
        self.assertEqual(stop["selected"]["new_ballots"],2)
        self.assertEqual(stop["selected"]["reusable"],0)

    def test_phrase_comparison_excludes_older_matches_and_counts_repetition_once(self):
        from types import SimpleNamespace
        keys = ["old","critic","defense","reply","memo","draft"]
        values = ["inside the box|outside","inside the box now","now comes rain","the box now",
                  "find the shell","inside the box now|the box now|find the shell"]
        p = SimpleNamespace(posts={"draft":SimpleNamespace(parents=keys[:-1]+["old"])},
                            answers={k:SimpleNamespace(value=v,reason="") for k,v in zip(keys,values)},
                            previous={"draft":"old"})
        self.assertEqual(view.matches(p,"draft"),"1+0+0+1")
        self.assertFalse(view.triples("the box|now","the box","now"))
