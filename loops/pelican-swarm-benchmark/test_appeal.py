"""Exercise real dispatch barriers and both readers without any provider calls."""
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

import appeal
import appeal_check
import appeal_policy
import appeal_review as view
import hearing_review
import packet
import providers
import test_hearing


class Appeal(unittest.TestCase):
    def fixture(self, more="MORE", stop=False):
        prior = test_hearing.Hearing()
        self.addCleanup(prior.doCleanups)
        hearing,*earlier = prior.fixture("OPEN","DONE")
        root = hearing.parent/"appeal-run"

        def prepare(kit,directory,contract):
            card = directory/"assignment.md"
            card.write_text("Test assignment")
            contract["inputs"] = dict(assignment=packet.pin(card))
            return card.read_text(), []

        rereads = 0

        def reply(cli,model,prompt,timeout):
            nonlocal rereads
            value = "1"
            if "Rewrite all twelve" in prompt:
                word = prompt.split("Include the whole word ")[1].split()[0]
                value = "|".join([word,*(["fly"]*10),word])
            elif "Does this text meet" in prompt:
                if stop and "fly|fly" in prompt:
                    rereads += 1
                    if rereads == 3:
                        return providers.Reply(error="provider limit")
                value = "YES" if cli=="codex" else "NO"
            elif "to reopen debate" in prompt:
                value = more if "As CRITIC" in prompt else "DONE"
            return providers.Reply(json.dumps(dict(choice=value,reason="Private feedback")))

        with (patch.object(packet,"prepare",prepare), patch("subprocess.check_output",return_value="cli"),
              patch.object(providers,"invoke",side_effect=reply), redirect_stdout(io.StringIO())):
            args = (root,None,10,7,1,appeal.maximum(10),30,hearing,packet.pin(hearing/"lock.json"),*earlier)
            if stop:
                with self.assertRaisesRegex(RuntimeError,"provider limit"):
                    appeal.run(*args)
            else:
                appeal.run(*args)
        directory = root/"appeal"
        digest = view.pin(appeal_check.encode(appeal_check.snapshot(directory))) if stop else packet.pin(directory/"lock.json")
        r = appeal_check.Review(directory,digest,hearing,*earlier,interrupted=stop)
        r.check()
        return r

    def test_blind_readers_share_bytes_and_only_assignments_enter_debate(self):
        r = self.fixture()
        self.assertEqual(len(r.events),appeal.maximum(10))
        tables = view.tables(r)
        h,data = view.decode_rows(*tables)
        self.assertTrue(h.export().startswith(hearing_review.decode_rows(*tables[1:])[0].export()))
        self.assertNotIn(b"Private feedback",h.export()+tables[0])
        for pair in r.plan.matches:
            self.assertEqual({r.plan.access[i] for i in pair},{"one","four"})
        for i in r.plan.active:
            c = data["cases"][i]
            self.assertEqual(len(c["rounds"]),3)
            self.assertTrue(c["rounds"][1]["identical"])
            self.assertNotIn(f"duel-{c['group']}",c["events"])
            self.assertNotIn(f"grill-{i}",c["events"])
            self.assertEqual(h[f"prompt/l11-{i}"]["facts"]["fields"],["review","choice"])
            self.assertEqual(r.initial[f"h11-{i}"],r.initial[f"l22-{i}"])
            self.assertEqual(h[f"prompt/rework2-{i}"]["links"][-1][1],f"literal/rework1-{i}")
            self.assertEqual(h[f"reading/h12-{i}"]["facts"]["yes"],False)
            parents = data["events"][f"clash1-{i}"]["parents"]
            for slot in appeal.SLOTS:
                self.assertEqual(f"{slot}0-{i}" in parents,c["access"]=="four" or c["lead"]==slot)

    def test_missing_or_inconsistent_reading_cannot_reconstruct(self):
        r = self.fixture("MORE about this")
        raw,*rest = view.tables(r)
        h,data = view.decode_rows(raw,*rest)
        i = r.plan.active[0]
        self.assertEqual(len(data["cases"][i]["rounds"]),2)
        self.assertEqual(h[f"post/protest2-{i}"]["facts"]["code"],"?")
        with self.assertRaisesRegex(ValueError,"wrong hearing"):
            view.decode_rows(raw,b"other",*rest[1:])
        with self.assertRaisesRegex(ValueError,"missing turn"):
            view.decode_rows(b"".join(x for x in raw.splitlines(True) if not x.startswith(b"h20-")),*rest)
        lines = raw.splitlines(True)
        j = next(j for j,x in enumerate(lines) if x.startswith(b"h20-"))
        cells = lines[j].split(b",")
        cells[4] = str(1+int(cells[4])).encode()
        lines[j] = b",".join(cells)
        with self.assertRaisesRegex(ValueError,"input lengths"):
            view.decode_rows(b"".join(lines),*rest)
        self.assertEqual(h.revision,view.decode_rows(raw,*rest)[0].revision)

    def test_open_barrier_preserves_returns_without_inventing_worker_reactions(self):
        r = self.fixture(stop=True)
        self.assertFalse((r.directory/"lock.json").exists())
        raw,*rest = view.tables(r)
        h,data = view.decode_rows(raw,*rest)
        self.assertTrue(data["interrupted"])
        self.assertEqual(len(r.plan.missing),14)
        self.assertFalse(any(k.startswith("protest") for k in data["events"]))
        group = [x for x in h.rows() if x["kind"]=="appeal" and x["facts"]["version"]==1]
        self.assertEqual(sum("yes" in x["facts"] for x in group),2)
        self.assertEqual(sum(x["facts"]["status"]=="unobserved" for x in group),13)
        self.assertFalse(any(x["facts"]["disclosed"] for x in group))
        for x in group:
            if x["facts"]["status"]=="unobserved":
                self.assertNotIn(x["id"].replace("reading/","prompt/"),[k[1] for k in x["links"]])
        with self.assertRaisesRegex(ValueError,"unexpected missing"):
            view.decode_rows(raw.replace(b"-interruption",b"",1),*rest)
        result = appeal_policy.compare(data)
        self.assertEqual(len(result["policies"]),45)
        self.assertEqual(len(result["gaps"]),14)
        self.assertEqual(len(appeal_policy.replay(data,panel="cross")["unsupported"]),4)
        self.assertEqual(appeal_policy.replay(data,panel="repeat")["selected"]["split"],0)
        self.assertEqual(appeal_policy.replay(data,panel="cross",expand="split")["selected"]["known_edits"],2)
