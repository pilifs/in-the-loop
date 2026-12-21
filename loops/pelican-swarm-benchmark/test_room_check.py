"""A private room rehearsal with identical answers from distinct workers."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import packet
import production
import providers
import room_check
import rooms


class Rooms(unittest.TestCase):
    def fixture(self, vote="SEND"):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name) / "trial"

        def prepare(kit, directory, contract):
            path = directory / "assignment.md"
            path.write_text("Private assignment")
            contract["inputs"] = dict(assignment=packet.pin(path))
            return path.read_text(), []

        first = True

        def reply(cli, model, prompt, timeout):
            nonlocal first
            if first:
                first = False
                return providers.Reply("malformed private response")
            choice = vote if "Put SEND or AGAIN" in prompt else "1"
            return providers.Reply(json.dumps(dict(choice=choice, reason="Private argument")))

        with (patch.object(packet, "prepare", prepare), patch("subprocess.check_output", return_value="cli"),
              patch.object(providers, "invoke", side_effect=reply), redirect_stdout(io.StringIO())):
            rooms.run(root, None, 10, 29, 1, rooms.maximum(10) + 1, 30)
        return root / "rooms"

    def reopen(self, directory, expected):
        with patch.object(providers, "invoke", side_effect=AssertionError("offline")):
            review = room_check.Review(directory, expected)
            self.assertIs(review.check(), review.plan)
            return review

    def test_branch_inputs_retries_controls_and_withheld_file(self):
        directory = self.fixture("AGAIN")
        expected = packet.pin(directory / "lock.json")
        review = self.reopen(directory, expected)
        self.assertNotIn(b"Private", review.h.export())
        self.assertEqual(len(review.events), len(review.answers) + 1)
        self.assertEqual(len(review.events), rooms.maximum(10) + 1)
        for i in range(10):
            self.assertEqual(review.plan.rounds[i], 6 if i in review.plan.finalists else 2)
            self.assertEqual(review.initial[f"full-{i}"], review.initial[f"repeat-{i}"])
            self.assertNotEqual(review.initial[f"full-{i}"], review.initial[f"short-{i}"])
        i = review.plan.finalists[0]
        job = f"object5-{i}"
        self.assertIn(f"vote4-{i}", review.plan.posts[job].controls)
        key = review.answers[job].id
        for parent in review.plan.posts[job].controls:
            control = ["uses", "field/" + review.answers[parent].id + "/choice", "dispatch control"]
            self.assertIn(control, review.h["call/" + key]["links"])
            self.assertNotIn(control, review.h["prompt/" + key]["links"])
        path = directory / "calls" / (key + ".in")
        raw = path.read_bytes()
        path.unlink()
        with self.assertRaisesRegex(ValueError, "regular"):
            self.reopen(directory, expected)
        path.write_bytes(raw)
        self.assertEqual(self.reopen(directory, expected).h.revision, review.h.revision)

    def test_new_pin_cannot_move_a_supervisor_earlier_or_relabel_identical_edits(self):
        directory = self.fixture()
        path = directory / "events.jsonl"
        events = [json.loads(line) for line in path.read_bytes().splitlines()]
        self.assertEqual(sum(event["stage"] == "vote4" for event in events), 2)
        self.assertFalse(any(event["stage"] == "vote5" for event in events))

        def reopen_with(new_events):
            path.write_text("".join(production.compact(event) + "\n" for event in new_events))
            lock = directory / "lock.json"
            packet.dump(lock, dict(json.loads(lock.read_bytes()), **{"events.jsonl": packet.pin(path)}))
            self.reopen(directory, packet.pin(lock))

        reordered = events.copy()
        supervisor = next(i for i, event in enumerate(events) if event["role"] == "supervisor")
        reordered.insert(0, reordered.pop(supervisor))
        with self.assertRaisesRegex(ValueError, "unexpected"):
            reopen_with(reordered)
        vote = next(event for event in events if event["stage"] == "blind")
        for field in ("parents", "links"):
            vote[field].reverse()
        with self.assertRaisesRegex(ValueError, "handoff"):
            reopen_with(events)
