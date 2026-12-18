"""Exercise the production contract without spending credits or reading account state."""
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch

import meter
import packet
import pilot
import production
import providers
from test_art import book


class Production(unittest.TestCase):
    def test_pilot_matches_all_starts_after_every_book(self):
        steps = pilot.schedule(Path("output"), "mixed", 10, 4, 10, "kit.zip", "itl", "codex")
        self.assertEqual(len({s["name"] for s in steps}), 45)
        entries = {s["name"] for s in steps[:27] if s["command"][0] == "press.py"}
        self.assertEqual(len(entries), 27)
        for match in steps[27:]:
            a, b = match["needs"]
            self.assertTrue({a, b} <= entries)
            self.assertEqual(a.split("-")[:2], b.split("-")[:2])
            self.assertTrue(a.endswith("-swarm"))
            self.assertNotEqual(a, b)

    def test_thousand_seats_have_the_requested_models(self):
        people = production.roster("mixed", "swarm", 1000)
        self.assertEqual(len({p.name for p in people}), 1000)
        self.assertEqual(Counter((a.cli, a.model) for a in people), {
            providers.FABLE: 1, providers.ASTRA: 1, providers.SONNET: 4, providers.SOL: 4,
            providers.HYDROGEN: 20, providers.TERRA: 20, providers.HAIKU: 475, providers.LUNA: 475})
        for profile in ("codex", "claude"):
            for size in production.SIZES:
                self.assertEqual({p.cli for p in production.roster(profile, "swarm", size)}, {profile})

    def publish(self, workflow, respond, credits=12):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name)
        config = dict(id="demo", workflow=workflow, credits=credits, workers=2, start=1)
        with meter.Meter(path) as m, patch.object(providers, "invoke", side_effect=respond):
            studio = production.Studio(path, config, "Assignment", [], m, time.monotonic()+10)
            result = studio.publish(production.roster("mixed", workflow, 10))
        return studio.events, result

    def test_real_handoffs_and_retry_ledger(self):
        def respond(cli, model, prompt, timeout):
            if "#1," in prompt and "Try again" not in prompt:
                return providers.Reply("bad")
            if "1-based" in prompt:
                return providers.Reply('{"choice":2,"reason":"Prefer the bells"}')
            if "Book JSON" in prompt:
                title = "New" if "Prefer the bells" in prompt else "Draft"
                return providers.Reply(json.dumps(dict(book(), title=title)))
            return providers.Reply('{"choice":"bell"}')

        events, (final, draft, line) = self.publish("swarm", respond)
        self.assertEqual((len(events), len(line)), (11, 6))
        self.assertEqual((draft.value["title"], final.value["title"]), ("Draft", "New"))
        self.assertEqual(sum(e["ok"] for e in events), 10)
        self.assertEqual(next(e for e in events if e["attempt"] == 2)["parents"], ["worker-001-1"])
        self.assertIn("head-002", line)
        self.assertNotIn("head-001", line)
        self.assertEqual(len(events[-1]["parents"]), 2)
        with self.assertRaisesRegex(RuntimeError, "credit limit"):
            self.publish("swarm", respond, credits=10)

    def test_portfolio_editor_cannot_change_the_selected_book(self):
        def respond(cli, model, prompt, timeout):
            self.assertNotIn("private", prompt)
            if "1-based" in prompt:
                return providers.Reply('{"choice":2,"title":"Edit"}')
            return providers.Reply(json.dumps(dict(book(), title=cli, reason="private")))

        events, (final, draft, _) = self.publish("portfolio", respond)
        self.assertIsNone(draft)
        self.assertEqual(final.value, dict(book(), title="claude"))
        self.assertEqual(len(events), 3)
        events, (_, _, line) = self.publish("solo", respond)
        self.assertEqual([e["agent"] for e in events], line * 2)
        self.assertEqual(events[-1]["parents"], [events[0]["id"]])

    def test_cache_is_bound_to_packet_query_and_params(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            with closing(sqlite3.connect(path / "data.sqlite")) as conn, conn:
                conn.execute("create table t (id integer)")
                conn.execute("insert into t values (5)")
            with patch.object(packet, "QUERIES", [("SELECT * FROM t WHERE id=?", [5], "rows")]):
                def query(pin):
                    return packet.slices(path, pin, path / "cache")[0]
                self.assertFalse(query("first")["hit"])
                self.assertTrue(query("first")["hit"])
                self.assertFalse(query("second")["hit"])
                self.assertEqual(query("second")["rows"], [{"id": 5}])
                self.assertEqual(query("first")["sha256"], query("second")["sha256"])


class Clients(unittest.TestCase):
    def test_tool_restrictions_low_effort_and_missing_receipts(self):
        with tempfile.TemporaryDirectory() as tmp:
            for cli, model in (providers.FABLE, providers.LUNA, providers.HYDROGEN):
                argv, _ = providers.command(cli, model, "story", Path(tmp))
                self.assertIn("low", " ".join(argv))
                self.assertTrue(providers.decode(cli, "", "", 0).error)
                self.assertIn({"codex": "read-only", "claude": "--restricted", "agy": "--sandbox"}[cli], argv)

    def test_usage_and_tool_rejections(self):
        message = dict(type="item.completed", item=dict(type="agent_message", text="words"))
        end = dict(type="turn.completed", usage=dict(input_tokens=120, cached_input_tokens=80))
        output = json.dumps(message) + "\n" + json.dumps(end)
        r = providers.decode("codex", output, "", 0)
        self.assertEqual((r.text, r.usage["input"], r.usage["cached"], r.usage["usd"]), ("words", 40, 80, None))
        tool = json.dumps(dict(type="item.started", item=dict(type="web_search")))
        self.assertTrue(providers.decode("codex", tool + "\n" + output, "", 0).error)
        agy = dict(event="result", result=dict(status="SUCCESS", response="ok", usage=dict(thinking_tokens=7)))
        self.assertEqual(providers.decode("agy", json.dumps(agy), "", 0).usage["reasoning"], 7)
        claude = dict(type="result", subtype="success", result="ok", total_cost_usd=.05)
        self.assertEqual(providers.decode("claude", json.dumps(claude), "", 0).usage["usd"], .05)
        self.assertEqual(providers.decode("claude", "", "not logged in", 1).error, "sign-in required")


if __name__ == "__main__":
    unittest.main()
