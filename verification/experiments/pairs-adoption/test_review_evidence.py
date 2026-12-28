"""An operator can compare a complete rehearsal without repeating journal work."""
import copy
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qualify
import reader_pins
import review_evidence as review
import test_reader_pins


class Review(unittest.TestCase):
    def setUp(self):
        t = self.t = test_reader_pins.Pins()
        self.addCleanup(t.doCleanups)
        t.setUp()
        self.enterContext(patch.object(qualify, "ROOT", t.root))
        self.enterContext(patch.object(qualify, "Native", side_effect=AssertionError("started a client trial")))
        ac = review.agent_client
        self.enterContext(patch.object(ac, "root_of", return_value=t.root))
        self.enterContext(patch.object(ac.agy_client, "guard_problem", return_value=None))
        self.text = ("Shared procedure and llm-dlc/operating-notes.md for all clients.\n"
                     "Private wording on mailbox recovery.\n"
                     "Keep all frozen assignments and existing restrictions.")
        for name, body in {
            "CLAUDE.md": self.text, "GEMINI.md": "Read CLAUDE.md and llm-dlc/operating-notes.md",
            "llm-dlc/operating-notes.md": "Private note", ".claude/skills/pairs/SKILL.md": "Pairs",
            ".claude/settings.json": "{}", ".agents/hooks.json": '{"example":{}}',
            ".agents/skills.json": '{"exclude":["orchestrate-run"]}',
        }.items():
            path = t.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body)
            reader_pins.SOURCES.add(name)
            t.entries[name] = "100644", reader_pins.git_objects.git_blob_id(body.encode(), 40)
        (t.root / ".claude/skills/orchestrate-run").mkdir()
        self.prompt = SimpleNamespace(stdout=self.text + "\n- pairs (file: r1/pairs/SKILL.md)", returncode=0)
        self.render = self.enterContext(patch.object(ac.subprocess, "run", return_value=self.prompt))
        self.pin = t.pin()
        self.rows = {}
        hashes = {name: reader_pins.digest(path) for name, path in t.files.items()}
        for name, body in review.outcomes(qualify.EXPECTED):
            if name in ("history", "burst"):
                body["recovery"] = hashes["recovery"]
            self.rows[name] = dict(body, inventorySha256=self.pin, revision="c"*40, previous=hashes["previous"],
                                   candidate=hashes["recovery"], itl=[hashes["user-itl"], hashes["protected-itl"]])
            self.save(name, self.rows[name])

    def save(self, name, row):
        path = self.t.root / (name+".json")
        path.write_text(json.dumps(row))
        path.chmod(0o600)
        return path

    def check(self):
        return self.t.ask("review", "--results", str(self.t.root), "--expect", self.pin)

    def test_review_checks_each_file_and_uses_only_the_local_prompt_renderer(self):
        report = self.check()
        self.assertNotIn(str(self.t.root), report)
        self.assertNotIn("Private note", report)
        data = json.loads(report)
        self.assertEqual(data["inventorySha256"], self.pin)
        self.assertEqual(data["clients"], dict(agy="sources only", claude="sources only",
                                               codex="complete local CLAUDE.md and Pairs listing"))
        self.assertEqual(data["rehearsals"], {name: hashlib.sha256((self.t.root / (name+".json")).read_bytes()).hexdigest()
                                             for name in ("codex", "claude", "agy", "history", "burst")})
        self.render.assert_called_once()
        self.assertEqual(self.render.call_args.args[0][:3], ["codex", "debug", "prompt-input"])
        self.t.run_history.assert_not_called()

    def test_the_previous_edition_cannot_pass_with_the_same_markers_and_listing(self):
        listing = "- pairs (file: r1/pairs/SKILL.md)"
        earlier = self.text.replace("Private wording on mailbox recovery.", "Prior procedure.")
        for parts in ([earlier], self.text.splitlines(), ["extra " + self.text], [self.text + " extra"]):
            self.prompt.stdout = json.dumps(dict(messages=parts, skills=listing))
            with self.subTest(parts=parts), self.assertRaisesRegex(ValueError, "complete CLAUDE.md"):
                self.check()
        self.prompt.stdout = json.dumps(dict(messages=["wrapper\n" + self.text + "\nend"], skills=listing))
        answer = self.check()
        self.assertNotIn("Private wording", answer)
        self.assertEqual(json.loads(answer)["clients"]["codex"], "complete local CLAUDE.md and Pairs listing")
        self.t.run_history.assert_not_called()

    def test_exchanging_actors_counts_or_pins_stops_before_any_client_check(self):
        for name, fields, replacement in (
            ("claude", ("client",), "agy"), ("codex", ("revision",), "e"*40),
            ("agy", ("inventorySha256",), "a"*64), ("claude", ("itl",), self.rows["claude"]["itl"][::-1]),
            ("codex", ("roles", 1), "worker"), ("codex", ("counts", "DispatchDraft"), True),
            ("agy", ("recipients", 0), "Check-reviewer"), ("agy", ("reviews",), 1),
            ("codex", ("peerCuts", 0, "advice"), 0), ("claude", ("peerCuts", 4, "assignments"), 15),
            ("agy", ("peerCuts", 0, "outgoingMatches"), False),
            ("codex", ("peerCuts", 1, "advice"), 0), ("agy", ("peerCuts", 2, "advice"), 1),
            ("claude", ("ownerDifferences", 1, "closedEditors"), 0),
            ("agy", ("ownerDifferences", 2, "unboundDeliveries"), 0),
            ("agy", ("peerCuts", 3, "review"), "observed-match"), ("codex", ("peerCuts", 4, "inclusion"), "outside"),
            ("history", ("histories", "candidate", "fixedCuts", 0, "holds"), 1),
            ("history", ("histories", "candidate", "previousReader"), "identical"),
            ("burst", ("recovery",), "b"*64), ("burst", ("histories", "previous", "recovered"), 11),
        ):
            row = dest = copy.deepcopy(self.rows[name])
            for part in fields[:-1]:
                dest = dest[part]
            dest[fields[-1]] = replacement
            self.save(name, row)
            with self.subTest(name=name, fields=fields), self.assertRaisesRegex(ValueError, name):
                self.check()
            self.save(name, self.rows[name])
        path = self.t.root / "history.json"
        for change in (lambda: path.chmod(0o644), lambda: path.write_text('{"x":0,"x":1}'), path.unlink):
            self.save("history", self.rows["history"])
            change()
            with self.assertRaisesRegex(ValueError, "unreadable.*history"):
                self.check()
        self.render.assert_not_called()
        self.t.run_history.assert_not_called()

    def test_a_missing_listing_stale_role_or_another_clients_sources_cannot_confirm_pairs(self):
        self.prompt.stdout = self.text  # Both root markers still match.
        with self.assertRaisesRegex(ValueError, "listing"):
            self.check()
        self.render.reset_mock()
        ac = review.agent_client
        answer = ac.instructions_agy(self.t.root)
        for key, value in (("root", "other"), ("client", "claude"), ("delivered", {}), ("projectTextMatches", True), ("skills", {}),
                           ("sources", answer["sources"][1:]), ("sources", answer["sources"]*2)):
            with patch.object(ac, "instructions_agy", return_value=dict(answer, **{key: value})), self.assertRaises(ValueError):
                self.check()
        self.t.page.write_text("Earlier worker instructions")
        with self.assertRaisesRegex(ValueError, "source differs"):
            self.check()
        self.render.assert_not_called()
