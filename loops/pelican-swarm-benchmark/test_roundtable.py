"""Dry rehearsal with invented replies, including a contested score, an omission and a retry."""
from collections import Counter
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import desk
import packet
import production
import providers
import scorecard
import roundtable as table


class Roundtable(unittest.TestCase):
    def fixture(self, marks="NY?N"):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name) / "fixture"
        first = True
        def prepare(kit, directory, contract):
            path = directory / "assignment.md"
            path.write_text("Private assignment")
            contract["inputs"] = dict(assignment=packet.pin(path))
            return path.read_text(), []

        def reply(cli, model, prompt, timeout):
            nonlocal first
            if "Revisit spread" in prompt and first:
                first = False
                return providers.Reply("malformed")
            if table.BLIND in prompt:
                self.assertNotIn("DO NOT FORWARD", prompt)
                self.assertNotIn("EDIT:", prompt)
                choice = marks if "calibration" in prompt else "YYYY"
            elif "Revisit spread" in prompt:
                choice = "EDIT: kick the tires"
            elif "Propose one specific change" in prompt:
                return providers.Reply(json.dumps(dict(choice="kick the tires", reason="DO NOT FORWARD 🪶")))
            else:
                choice = "Private test </script>"
            return providers.Reply(json.dumps(dict(choice=choice, reason="Private note")))

        with patch.object(packet, "prepare", prepare), patch.object(table.subprocess, "check_output",
                return_value="cli"), patch.object(providers, "invoke", side_effect=reply), redirect_stdout(io.StringIO()):
            table.run(root, None, 10, 71, 1, 50, 30)
        directory = root / "table"
        review = desk.Review(directory, packet.pin(directory / "lock.json"))
        with patch.object(providers, "invoke", side_effect=AssertionError("offline")):
            data = review.check()
        return directory, review, data

    def test_both_models_cover_every_spread_and_chair_order_is_frozen(self):
        agents = production.roster("mixed", "swarm", 1000)
        workers = agents[50:]
        pages, readers, orders, teams = table.assign(workers, agents[10:50], 71431)
        cells = Counter((p, workers[i].model, workers[readers[i]].model) for i,p in pages.items())
        self.assertEqual(len(cells), 48)
        self.assertGreaterEqual(min(cells.values()), 13)
        self.assertEqual(set(readers), set(pages))
        self.assertFalse(any(i == j for i,j in enumerate(readers)))
        self.assertEqual(set(sum(teams, [])), set(pages))
        self.assertEqual(set(map(len, teams)), {23,24})
        self.assertTrue(all(set(order) == set(table.ARMS) for order in orders.values()))
        self.assertEqual(table.assign(workers, agents[10:50], 71431), (pages, readers, orders, teams))
        self.assertEqual(table.maximum(1000), 6740)

    def test_blind_controls_retries_and_selection_are_independently_visible(self):
        directory, review, data = self.fixture()
        h = review.h
        self.assertNotIn(b"Private", h.export())
        self.assertNotIn(b"DO NOT FORWARD", h.export())
        self.assertEqual(len(review.events), table.maximum(10)+1)
        self.assertEqual(sum(bool(c["second"]) for c in data["cases"]), 2)
        self.assertEqual(sum(not e["ok"] for e in review.events.values()), 1)
        self.assertEqual(len(data["policy"]), 2)
        for c in data["cases"]:
            self.assertTrue(c["same_output"])
            self.assertEqual(len(c["neutral"].encode()), len(c["reason"].encode()))
            self.assertNotIn("DO NOT FORWARD", c["neutral"])
            for arm, a in c["arms"].items():
                row = h["reading/" + a["id"]]
                self.assertEqual(row["facts"]["label"], "EDIT")
                self.assertTrue(row["facts"]["repeats"])
                self.assertEqual(a["verdict"], "NY?N"[a["position"]-1])
                self.assertEqual("verdict" in row["gaps"], a["verdict"] == "?")
                self.assertEqual(row["facts"].get("second"), "Y" if c["second"] else None)
                prompt = h["prompt/" + a["id"]]["facts"]
                self.assertEqual(prompt["spans"][1]["id"].split("/")[-1],
                                 "review" if arm in ("real", "repeat") else arm)
            if c["second"]:
                key = c["second"]["id"]
                self.assertEqual(len(h["prompt/" + key]["facts"]["spans"]), 6)
                self.assertTrue(h["call/" + key]["links"][-1][1].startswith("route/"))
        page = desk.replay.viewer(data, template="desk.html", marker="__DESK_DATA__")
        self.assertNotIn("Private test </script>", page)
        self.assertNotIn("__DESK_DATA__", page)
        self.assertNotIn("__SCRIPT_HASH__", page)
        self.assertIn(data["revision"], page)
        path = directory / "calls" / (data["cases"][0]["audit"]["id"] + ".in")
        path.write_text("replacement")
        with self.assertRaisesRegex(ValueError, "hash"):
            desk.Review(directory, packet.pin(directory / "lock.json")).check()

    def test_portable_scores_match_the_private_selections_without_copying_content(self):
        _, review, data = self.fixture()
        raw = scorecard.extract(data["cases"])
        self.assertNotIn(b"Private", raw)
        self.assertNotIn(b"worker-", raw)
        self.assertNotIn(b"kick", raw)
        public, view = scorecard.decode_rows(raw)
        self.assertTrue(view["scores"])
        self.assertNotEqual(review.h.revision, public.revision)
        self.assertEqual(scorecard.comparisons(public), scorecard.comparisons(review.h))
        self.assertTrue(all(a["body_group"] == 1 for c in view["cases"] for a in c["arms"].values()))
        self.assertEqual(len(public), 20)
        with self.assertRaisesRegex(ValueError, "arm"):
            scorecard.decode_rows(raw.replace(b".1,", b".no,"))
        with self.assertRaisesRegex(ValueError, "fields"):
            scorecard.decode_rows(raw.replace(b"Haiku", b"Private"))

    def test_unanimity_closes_each_desk_and_bad_scores_never_become_no(self):
        directory, review, data = self.fixture("NNNN")
        self.assertTrue(all(c["second"] is None for c in data["cases"]))
        self.assertEqual(table.ratings("YNYN because"), "????")
        self.assertEqual(table.ratings(" Y ? n N "), "Y?NN")
        self.assertEqual(table.body("keeps this"), "keeps this")
        self.assertFalse(review.h["route/0"]["facts"]["sent"])
        self.assertEqual(len(review.h["route/0"]["links"]), 2)
        path = directory / "events.jsonl"
        events = [json.loads(line) for line in path.read_bytes().splitlines()]
        event = next(x for x in events if x["stage"] == "audit")
        event["links"][2:4] = reversed(event["links"][2:4])
        event["parents"][2:4] = reversed(event["parents"][2:4])
        path.write_text("".join(production.compact(e) + "\n" for e in events))
        lock = directory / "lock.json"
        packet.dump(lock, dict(json.loads(lock.read_bytes()), **{"events.jsonl": packet.pin(path)}))
        with self.assertRaisesRegex(ValueError, "handoff"):
            desk.Review(directory, packet.pin(lock)).check()


if __name__ == "__main__":
    unittest.main()
