"""Queue format and transition controls, with made-up entries and isolated files."""
import copy
import json
from pathlib import Path
import unittest

import queue_history
import queue_state as q


class Lifecycle(unittest.TestCase):
    def entry(self):
        return {"name": "sample", "state": "queued", "done": [], "runs": {}}

    def test_table_refuses_out_of_order_steps_and_unauthorized_changes_without_mutation(self):
        entry = self.entry()
        def refused(subject, event, actor, **fields):
            before = copy.deepcopy(subject)
            with self.assertRaises(q.Problem):
                q.transition(subject, event, actor, "control", **fields)
            self.assertEqual(subject, before)
        refused(entry, "step-finished", "queue", step="domain-land")
        refused(entry, "phase-start", "run", phase="domain")
        malformed = {"name": "sample", "state": "domain"}
        refused(malformed, "await-round", "queue", record={"round": "1"})
        entry.update(state="removed", generation="gen", disposition="withdrawn")
        refused(entry, "reopen", "watcher", phase="queued", generation="gen")
        refused(entry, "reopen", "person", phase="queued", generation="another")
        entry["disposition"] = "superseded"
        refused(entry, "reopen", "person", phase="queued", generation="gen")
        hold = {"hold": {"by": "a person, at their terminal", "since": "now", "reason": "watch"}}
        refused(hold, "resume", "run")
        q.transition(hold, "hold", "watcher", "update reason", record={"by": "other", "since": "later", "reason": "changed"})
        self.assertEqual(hold["hold"]["by"], "a person, at their terminal")
        self.assertEqual(hold["hold"]["reason"], "changed")

    def test_return_requires_the_same_round_plan_and_receipt_and_the_seal_is_idempotent(self):
        entry = self.entry()
        entry.update(state="domain", done=["domain-start", "domain-land"], runs={"domain": "session-run"})
        wait = {"round": "2", "planSha256": "b" * 64, "phase": 1, "run": "session-run"}
        q.transition(entry, "await-round", "queue", "landed", record=wait)
        key = {"round_id": "2", "plan": wait["planSha256"]}
        for seal in ["c" * 64] * 2:
            q.transition(entry, "round-seal", "queue", "settled", record={"sealSha256": seal}, **key)
        for event, fields in [("round-seal", {"record": {"sealSha256": "d"*64}}), ("resume-round", {"seal": "wrong"}),
                              ("round-release", {"round_id": "1"}), ("abandon-round", {"plan": "old"})]:
            with self.assertRaises(q.Problem):
                q.transition(entry, event, "watcher" if event == "abandon-round" else "queue", "control", **(key | fields))
        q.transition(entry, "resume-round", "queue", "return", seal=seal, **key)
        self.assertEqual(entry["state"], "domain")
        self.assertNotIn("awaiting", entry)

    def test_session_migration_preserves_client_and_kind_and_unknown_legacy_owner(self):
        data = q.migrate({"lastSessions": {"claude": "a"}, "lastSession": "a", "lastSessionClient": "claude",
                          "lastSessionKinds": {"claude": "product"}, "lastSessionsByKind": {"product": {"claude": "a"}},
                          "lastGenerateSession": "g"})
        self.assertEqual(q.previous_domain(data, "claude", "product"), "a")
        self.assertIsNone(q.previous_domain(data, "codex", "product"))
        self.assertIsNone(q.previous_domain(data, "claude", "pull-requests"))
        with self.assertRaises(q.Problem):
            q.previous_domain(q.migrate({"lastSession": "old"}), "codex")
        s = {"generateSession": "previous", "generateKind": "pull-requests", "generateClient": "claude"}
        self.assertEqual(q.generation_session(data, s), "g")
        q.remember_generation(data, s, "new")
        self.assertIsNone(q.generation_session(data, {**s, "generateClient": "codex"}))
        self.assertEqual(q.migrate(copy.deepcopy(data)), data)

    def test_bad_version_fields_and_inconsistent_lifecycle_are_rejected(self):
        for entry in [self.entry() | {"unknown": 7}, self.entry() | {"done": ["setup-land"]}, self.entry() | {"state": "awaiting"},
                      self.entry() | {"done": False}, self.entry() | {"deadLetter": {"blocker": "x"}}]:
            with self.assertRaises(q.Problem):
                q.validate({"version": 1, "defaults": {}, "entries": [entry]})
        with self.assertRaises(q.Problem):
            q.migrate({"version": 2})


if __name__ == "__main__":
    unittest.main()
