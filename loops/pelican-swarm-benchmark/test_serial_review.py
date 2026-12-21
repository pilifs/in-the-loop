"""Exercise each side of the conditional lookup without live models."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from packet import dump, pin
import production
from providers import Reply
import serial_review as serial
from test_art import book


class Serial(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.parent = self.root / "parent"
        (self.parent / "calls").mkdir(parents=True)
        (self.parent / "assignment.md").write_text("Private assignment")
        self.branch = self.root / "branch"
        self.agents = production.roster("mixed", "swarm", 100)

    def locked(self, parent):
        h = serial.history.Ledger()
        h.add("assignment", "assignment", "fixture", facts=dict(sha256=pin(parent / "assignment.md")))
        events = {}
        def add(key, value, agent="", page=None):
            form = "book" if page is None else "note"
            field = "book" if page is None else "choice"
            path = parent / "calls" / (key + ".out")
            dump(path, value if page is None else dict(choice=value))
            events[key] = dict(id=key, form=form, output_sha256=pin(path), ok=True,
                               stage=form if page is None else "response", agent=agent, spread=page)
            raw = production.compact(value).encode()
            h.add(f"field/{key}/{field}", "field", "fixture", facts=dict(sha256=serial.pin(raw)))
        add("final", book())
        add("draft", dict(book(), title="Draft"))
        events["final"]["parents"] = ["draft"]
        for i in range(36):
            add(f"idea-{i}", "Private proposal", f"worker-{i+13:03}", i % 12 + 1)
        return (h, dict(profile="mixed", workshop=1, vehicle="bicycle", start=1),
                dict(final_event="final", contributors=[vars(a) for a in self.agents]), events)

    def trial(self, lookups):
        def respond(cli, model, prompt, timeout):
            if "Review spread 1 " in prompt:
                if production.RETRY not in prompt:
                    return Reply("malformed")
                return Reply('{"choice":"IDEAS"}')
            if "Review spread 2 " in prompt:
                return Reply('{"choice":"DRAFT"}')
            if "Decide spread" in prompt:
                return Reply('{"choice":"EDIT"}')
            return Reply('{"choice":"KEEP"}')
        with patch.object(serial.workshop, "locked", self.locked), redirect_stdout(io.StringIO()):
            with patch("providers.invoke", side_effect=respond):
                serial.run(self.parent, self.branch, 330, 30, lookups)
            with patch("providers.invoke", side_effect=AssertionError("offline")):
                h = serial.verify(self.parent, self.branch, self.root / "history", self.root / "review.html",
                                  pin(self.branch / "events.jsonl"))
        self.assertNotIn(b"Private", h.export())
        self.assertEqual(pin(self.root / "history"), h.revision)
        return h

    def test_replay_preserves_history_and_peer_across_conditional_decisions(self):
        h = self.trial(False)
        row = h["prompt/worker-001-serial-3-read-1"]
        self.assertEqual([s["id"] for s in row["facts"]["spans"]], [
            "field/final/book", "field/worker-001-serial-1-ideas-1/choice",
            "field/worker-001-serial-2-draft-1/choice", "field/worker-012-serial-2-draft-1/choice"])
        self.assertIsNone(h.trace("call/worker-001-serial-3-read-1")["included"])
        (self.branch / "calls/worker-001-serial-3-read-1.in").write_bytes(b"changed")
        with patch.object(serial.workshop, "locked", self.locked), self.assertRaisesRegex(ValueError, "hash"):
            serial.verify(self.parent, self.branch)

    def test_directed_lookup_still_needs_an_actual_request(self):
        h = self.trial(True)
        self.assertEqual(len(h.search("serial-label", "label", "eq", "keep").answer()["matches"]), 120)
        spans = h["prompt/worker-001-serial-1-ideas-1"]["facts"]["spans"]
        self.assertEqual(len(spans), len({s["id"] for s in spans}))
        with patch.object(serial.workshop, "locked", self.locked), self.assertRaisesRegex(ValueError, "branch"):
            serial.verify(self.parent, self.branch, expected="wrong")


if __name__ == "__main__":
    unittest.main()
