"""Reconstruct a branching review with a withheld recommendation and a client retry."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

import access_review as reader
import access_trial as trial
import packet
import providers
import scorecard
import test_roundtable


class Access(unittest.TestCase):
    def test_desk_priority_changes_only_the_selected_cases_without_supplying_a_new_opinion(self):
        study = Path(__file__).resolve().parent / "access-study"
        reselect = runpy.run_path(str(study / "reselect.py"))["reselect"]
        def case(n, left, right, request="skip"):
            a = reader.rating("bundled", "direct", left, 1)
            b = reader.rating("separate", request, right, 2)
            votes = dict(bundled=dict(a, id=f"left{n}"), separate=dict(b, id=f"right{n}"))
            return dict(id=str(n), position=n, selected=True, votes={"Luna":votes})
        cases = [dict(case(0,"YY","YX"), panel_model="Luna"), case(1,"YY","Y?"),
                 case(2,"YN","YY"), case(3,"YY","YN","peer"), dict(selected=False)]
        options = {}
        for n, option in enumerate([None, "verdict_only", "resolved_only", "prefer_request"]):
            if option:
                options[option] = True
            rows = reselect(cases[::-1], **options)
            self.assertEqual(rows[0]["case"], str(n))
            self.assertEqual(rows[0]["stops"], n != 0)
            self.assertEqual(rows[0]["reads"], [f"left{n}", f"right{n}"])
            self.assertNotIn("chair", rows[0])

    def fixture(self, choose=True):
        folder, parent, _ = test_roundtable.Roundtable.fixture(self)
        self.parent = folder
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
                return providers.Reply("not JSON")
            haiku = model == providers.HAIKU[1]
            if "Before scoring" in prompt:
                self.assertNotIn("DO NOT FORWARD", prompt)
                choice = ("PEER" if haiku else "AUTHOR") if choose else ("SKIP" if haiku else "unknown")
            elif "Alternatively," in prompt:
                choice = "PEER" if choose else ("YN" if haiku else "unusable")
            elif trial.SCORE in prompt:
                self.assertNotIn("private lookup", prompt)
                self.assertEqual("DO NOT FORWARD" in prompt, trial.SUFFIX["peer"] in prompt)
                choice = "YX"
            elif "Which assessment" in prompt:
                choice = "1" if choose else "undecided"
            else:
                choice = "Y"
            return providers.Reply(json.dumps(dict(choice=choice, reason="private lookup </script>")))

        with patch.object(packet, "prepare", prepare), patch.object(trial.jury.subprocess, "check_output",
                return_value="cli"), patch.object(providers, "invoke", side_effect=reply), redirect_stdout(io.StringIO()):
            trial.run(root, None, folder, packet.pin(folder / "lock.json"), 413, 1, 90, 30)
        directory = root / "access"
        review = reader.Review(directory, packet.pin(directory / "lock.json"), folder)
        with patch.object(providers, "invoke", side_effect=AssertionError("offline")):
            data = review.check()
        self.assertTrue(review.h.export().startswith(parent.h.export()))
        scores = scorecard.extract(review.cases)
        raw = reader.extract(data, scores)
        for forbidden in (b"DO NOT FORWARD", b"private lookup", b"Private"):
            self.assertNotIn(forbidden, raw)
            self.assertNotIn(forbidden, review.h.export())
        self.assertNotIn(b"private lookup </script>", reader.page(data))
        public, shared = reader.decode_rows(raw, scores)
        self.assertEqual(reader.extract(shared, scores), raw)
        self.assertEqual(reader.comparison(review.h)["directions"], reader.comparison(public)["directions"])
        self.assertEqual(sum(c["selected"] for c in shared["cases"]), 2)
        return review, public, shared, scores, raw

    def test_lookup_controls_the_call_but_only_the_selected_reason_reaches_the_prompt(self):
        review, public, shared, _, _ = self.fixture()
        self.assertEqual(len(review.events), trial.maximum(4)+1)
        self.assertEqual(sum(e["stage"] == "reply" for e in review.events.values()), 2)
        for i in review.selected:
            job = trial.cell(i, "Luna", "separate")
            key = "finish-" + job
            self.assertEqual(review.initial[key], review.initial[trial.cell(i,"Luna","author")])
            attempt = review.answers[key].id
            prompt = review.h["prompt/"+attempt]
            self.assertEqual(prompt["facts"]["spans"][-1]["id"],
                             "field/" + review.cases[i]["arms"]["real"]["id"] + "/reason")
            self.assertNotIn("lookup/"+job, str(prompt["links"]))
            self.assertEqual(review.h["call/"+attempt]["links"][-1][1], "lookup/"+job)
            links = review.h["lookup/"+job]["links"]
            self.assertEqual([r[0] for r in links], ["uses","available","selected"])
            c = shared["cases"][i]
            self.assertIn(c["asked"], ("bundled", "separate"))
            self.assertEqual(public[c["votes"]["Luna"]["separate"]["id"]]["facts"]["shown"], "author")
        self.assertEqual(reader.comparison(public)["cases"], dict(changed=2, same=2, unresolved=0))

    def test_skip_invalid_and_unsampled_are_distinct_and_export_rejects_substitutions(self):
        review, h, data, scores, raw = self.fixture(False)
        self.assertFalse(any(e["stage"] == "reply" for e in review.events.values()))
        self.assertEqual(reader.comparison(h, measure="verdict")["cases"]["unresolved"], 2)
        for c in data["cases"]:
            if not c["selected"]:
                self.assertFalse(h[c["source_id"]]["facts"]["selected"])
                self.assertNotIn("votes", c)
                continue
            self.assertEqual(c["asked"], "invalid")
            self.assertEqual(c["votes"]["Haiku"]["separate"]["request"], "skip")
            self.assertEqual(c["votes"]["Luna"]["separate"]["request"], "invalid")
            self.assertEqual(c["votes"]["Luna"]["separate"]["shown"], "none")
        for before, after in [(b"skip.",b"direct."), (b"invalid.??.",b"invalid.YY."),
                              (b"fixed.",b"peer."), (b"invalid,Y",b"invalid,0")]:
            self.assertIn(before, raw)
            with self.assertRaises(ValueError):
                reader.decode_rows(raw.replace(before, after, 1), scores)
        with self.assertRaises(ValueError):
            reader.decode_rows(raw, scores + b"\n")
        with self.assertRaises(ValueError):
            reader.decode_rows(raw.splitlines(keepends=True)[0], scores)
        directory = review.directory
        item = next((directory / "calls").glob("*.in"))
        old = item.read_bytes()
        item.unlink()
        def rebuild():
            return reader.Review(directory, packet.pin(directory / "lock.json"),
                                 self.parent).check()
        with self.assertRaisesRegex(ValueError, "regular"):
            rebuild()
        item.write_bytes(old)
        self.assertEqual(rebuild()["revision"], review.h.revision)


if __name__ == "__main__":
    unittest.main()
