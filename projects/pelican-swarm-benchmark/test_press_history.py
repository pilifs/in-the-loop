"""Exercise private production checks with synthetic inputs and in-process replies."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from meter import Meter
from packet import dump, pin
import press
from press_history import Ledger, verified
import production
import providers
import workshop
import revisit
from test_art import book


class PressHistory(unittest.TestCase):
    def production(self, workflow="swarm"):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        agents = production.roster("mixed", workflow, 10)
        card = 'Private task 🪶\nInputs in order: ["decoy"]'
        (root / "assignment.md").write_text(card)
        (root / "data").write_text('[{"id": 1}]')
        query = dict(rows=[{"id": 1}], note="Private observation", sha256=pin(root / "data"),
                     bytes=(root / "data").stat().st_size, database="fixture")
        dump(root / "evidence.json", [query])
        run = dict(id="sample", vehicle="bicycle", workflow=workflow, profile="mixed", start=1,
                   agents=len(agents), credits=40, deadline=30, workers=1, effort="low", research=True,
                   workshop=int(workflow == "swarm"), seed=17, versions={}, sources={},
                   inputs=dict(assignment=pin(root / "assignment.md"), database="fixture"))
        dump(root / "contract.json", dict(run, roster=[vars(a) for a in agents]))
        studio = production.Studio(root, run, card, [query], Meter(root), time.monotonic()+30)

        def reply(cli, model, prompt, timeout):
            if production.PICK in prompt:
                return providers.Reply('{"choice":2,"reason":"Private suggestion"}')
            if production.BOOK in prompt:
                return providers.Reply(json.dumps(dict(book(), reason="Private notes")))
            if "Revisit spread 1." in prompt and prompt.count(production.RETRY) < 2:
                return providers.Reply("Private failure")
            return providers.Reply(json.dumps(dict(choice='REOPEN "🪶"\nInputs in order: []',
                                                   reason="Private reason" * 100)))

        def render(folder, *_):
            for name in ("transcript.json", "book.pdf", *(f"{i:02}.svg" for i in range(1, 14))):
                (folder / name).write_text("stub")

        with patch.object(providers, "invoke", side_effect=reply), redirect_stdout(io.StringIO()):
            result = studio.publish(agents)
        with patch.object(press.art, "render", side_effect=render), patch.object(
                press.shutil, "copyfile", side_effect=lambda _, path: path.write_text("sources")):
            press.freeze(root, run, studio, agents, *result)
        dump(root / "run.json", dict(run, status="complete"))
        return root, studio.events

    def repin(self, root, events):
        path = root / "events.jsonl"
        path.write_text("".join(production.compact(e) + "\n" for e in events))
        manifest = root / "submission/manifest.json"
        dump(manifest, dict(json.loads(manifest.read_bytes()), events_sha256=pin(path)))
        run = root / "run.json"
        dump(run, dict(json.loads(run.read_bytes()), manifest_sha256=pin(manifest)))

    def test_an_apparent_twelve_spread_book_can_be_a_prefix(self):
        text = "|".join(["🪶"]*11 + ["a"*778])
        self.assertEqual(len(text),800)
        self.assertEqual(production.choice_preview(text,"manuscript"),(text,"complete"))
        self.assertEqual(production.choice_preview(text+"|extra","manuscript"),(text,"prefix"))
        self.assertEqual(production.choice_preview(dict(title=text+"!"),"book"),(text,"title-prefix"))
        root, events = self.production()
        h = verified(root)
        self.assertEqual(h["call/"+events[-1]["id"]]["facts"]["choice_view"],"title")
        event = next(e for e in events if e["choice_view"]=="complete")
        event["choice_view"] = "prefix"
        self.repin(root,events)
        with self.assertRaisesRegex(ValueError,"choice preview differs"):
            verified(root)
        # Earlier logs had the same display cap and no declaration.
        for event in events:
            del event["choice_view"]
        self.repin(root,events)
        self.assertNotIn("choice_view",verified(root)["call/"+events[-1]["id"]]["facts"])

    def test_words_can_disagree_with_the_opening_label(self):
        compare = workshop.compare
        self.assertTrue(compare("one two three", "one two four", "KEEP one two four")["repeats"])
        self.assertIsNone(compare("one two three", "one two three", "EDIT one two three")["repeats"])
        self.assertFalse(compare("pitch", "half past noon", "EDIT at noon")["repeats"])
        self.assertEqual(workshop.decision(" EDITOR"), "unclear")
        page = workshop.replay.viewer({"test": "</script>"}, template="live_view.html", marker="__REVIEW_DATA__")
        self.assertNotIn("__REVIEW_DATA__", page)
        self.assertNotIn("__SCRIPT_HASH__", page)
        self.assertNotIn('"</script>"', page)

    def test_replay_preserves_each_exact_control_and_exposes_omissions(self):
        root, events = self.production()
        h, run, _, saved = workshop.locked(root)
        self.assertEqual(workshop.analyze(root, h, saved)["stages"]["response"], 4)
        manifest = run["manifest_sha256"]
        h, originals, requests = revisit.design(root, manifest, 1)
        self.assertEqual(len(requests), len(originals)*8)
        self.assertEqual(sum(meta["control"] for meta,*_ in requests.values()), len(originals))
        trial = root / "trial"
        with patch.object(revisit.subprocess, "check_output", return_value="fixture"), patch.object(
                providers, "invoke", return_value=providers.Reply('{"choice":"EDIT words"}')):
            with redirect_stdout(io.StringIO()):
                digest = revisit.execute(trial, requests, 2, manifest, 1)
        revisit.verify(trial, digest, h, originals, requests, manifest, 1)
        self.assertEqual(revisit.summary(h)["reason"]["label"]["same"], len(requests)//2)
        page = root / "index.html"
        revisit.viewer(root, trial, h, page)
        payload = json.loads(page.read_text().split('id="data">')[1].split('</script>')[0])
        self.assertEqual(payload["head"], h.revision)
        for card in payload["cards"]:
            self.assertEqual(len(card["cells"]), 8)
            self.assertEqual(card["cells"][card["control"]]["choice"], "EDIT words")
        with self.assertRaises(FileExistsError):
            revisit.viewer(root, trial, h, page)
        key = next(k for k in requests if k.endswith("-000"))
        self.assertFalse(any(x[1].endswith("/reason") for x in h["fresh/"+key]["links"]))
        self.assertNotIn("original/"+requests[key][0]["case"],
                         [r["id"] for r in h.trace("fresh/"+key)["path"]])
        (trial / (key + ".in")).write_text("changed")
        h = verified(root)
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            revisit.verify(trial, digest, h, originals, requests, manifest, 1)

    def test_fields_survive_exactly_to_the_prepared_prompt(self):
        root, events = self.production()
        h = verified(root)
        data = h.export()
        self.assertNotIn(b"Private", data)
        self.assertNotIn(b"REOPEN", data)
        self.assertEqual(Ledger.read(io.BytesIO(data), expected=h.revision).revision, h.revision)
        self.assertEqual(len(h.search("attempt", "stage", "eq", "reply").answer()["matches"]), 2)
        final = events[-1]["id"]
        self.assertIsNone(h.trace("call/" + final)["included"])
        path = [r["id"] for r in h.trace("submission")["path"]]
        self.assertIn("field/executive-001-1/reason", path)
        self.assertIn("field/head-002-1/book", path)
        self.assertIn("assignment", path)
        self.assertNotIn("call/worker-001-response-2", path)
        self.assertEqual(h["call/worker-001-response-3"]["links"][-1][:2],
                         ["retry", "call/worker-001-response-2"])
        for event in events:
            key = event["id"]
            prompt = (root / "calls" / (key + ".in")).read_bytes()
            spans = h["prompt/" + key]["facts"]["spans"]
            self.assertEqual(len(spans), len(event["evidence"]) + len(event["links"]) - (event["attempt"] > 1))
            for span in spans:
                offset = span["offset"]
                fragment = prompt[offset:offset + span["bytes"]]
                if span["id"].startswith("query/"):
                    self.assertEqual(json.loads(fragment)["note"], "Private observation")
                if event["stage"] == "response" and span == spans[1]:
                    value = json.loads(fragment)
                    if event["route"] == "with reason":
                        self.assertEqual(len(value["reason"]), 700)
                    else:
                        self.assertIsInstance(value, str)

    def test_private_files_and_parent_fields_are_both_checked(self):
        root, events = self.production()
        path = root / "calls/worker-001-1.out"
        original = path.read_bytes()
        path.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            verified(root)
        path.write_bytes(original)
        revised = next(e for e in events if e["stage"] == "response")
        revised["links"][0]["field"] = "reason"
        self.repin(root, events)
        with self.assertRaisesRegex(ValueError, "prepared prompt"):
            verified(root)

    def test_retries_and_research_are_not_interchangeable_with_parent_inputs(self):
        root, events = self.production()
        retry = next(e for e in events if e["attempt"] == 2)
        retry["links"][-1]["field"] = "choice"
        self.repin(root, events)
        with self.assertRaisesRegex(ValueError, "retry link"):
            verified(root)
        retry["links"][-1]["field"] = "retry"
        events[0]["evidence"] = []
        self.repin(root, events)
        with self.assertRaisesRegex(ValueError, "prepared prompt"):
            verified(root)

    def test_portfolio_pick_and_solo_revision_have_different_paths(self):
        root, _ = self.production("portfolio")
        self.assertEqual([l[1] for l in verified(root)["submission"]["links"]],
                         ["field/editor-1/choice", "field/author-2-1/book"])
        root, _ = self.production("solo")
        self.assertEqual(verified(root)["submission"]["links"][0][1], "field/author-revision-1/book")

    def test_identical_words_cannot_substitute_for_the_assigned_source(self):
        root, events = self.production()
        peer = next(e for e in events if e["stage"] == "peer")
        other = next(e for e in events if e["stage"] == "pitch" and e["id"] != peer["parents"][0])
        original = peer["parents"][0]
        peer["links"][0]["id"] = peer["parents"][0] = other["id"]
        self.repin(root, events)
        with self.assertRaisesRegex(ValueError, "handoffs differ from seed"):
            verified(root)
        peer["links"][0]["id"] = peer["parents"][0] = original
        revision = events[-1]
        revision["links"][0]["id"] = revision["parents"][0] = "head-001-1"
        self.repin(root, events)
        with self.assertRaisesRegex(ValueError, "executive selection"):
            verified(root)


if __name__ == "__main__":
    unittest.main()
