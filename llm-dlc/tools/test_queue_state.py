"""Queue format and transition controls, with made-up entries and isolated files."""
import copy
import json
from pathlib import Path
import tempfile
import sys
from unittest import mock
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
        refused(entry, "bind-run", "run", phase="setup", record="rerun")
        refused(entry, "follow-run", "queue", phase="setup", record="rerun")
        aside = self.entry() | {"deadLetter": {"blocker": {"kind": "setup"}}}
        with q.collecting() as events:
            q.transition(aside, "follow-run", "watcher", "operator selected a run", phase="setup", record="rerun")
        self.assertEqual(aside["runs"], {"setup": "rerun"})
        self.assertEqual((events[0]["event"], events[0]["actor"]), ("follow-run", "watcher"))
        refused(self.entry() | {"state": "removed"}, "follow-run", "person", phase="setup", record="rerun")
        for actor in ("person", "watcher", "run"):
            refused(aside | {"state": "removed"}, "follow-run", actor, phase="setup", record="replacement")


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
                      self.entry() | {"done": False}, self.entry() | {"runs": {"domain": 17}},
                      self.entry() | {"runs": {"other": "run"}}, self.entry() | {"deadLetter": {"blocker": "x"}}]:
            with self.assertRaises(q.Problem):
                q.validate({"version": 1, "defaults": {}, "entries": [entry]})
        with self.assertRaises(q.Problem):
            q.migrate({"version": 2})
        for malformed in ({"deadLetter": False}, {"lastSessions": []}, {"lastSessionsByKind": {"product": 4}}):
            with self.assertRaises(q.Problem):
                q.migrate(malformed)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            queue = root / q.QUEUE
            queue.parent.mkdir(parents=True)
            queue.write_text('{"version": 1, "defaults": {}}')
            with self.assertRaisesRegex(q.Problem, "entries"):
                q.read(root)


class DurableQueue(unittest.TestCase):
    def test_cuts_before_state_after_state_and_after_append_recover_exactly_once(self):
        sys.path.insert(0, str(Path(q.__file__).resolve().parents[2] / "jobs"))
        import attempts
        for cut in ("before state", "after state", "after append"):
            with self.subTest(cut=cut), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                doc = {"version": 1, "entries": [], "defaults": {}}
                q.write(root, doc)
                target = root / q.QUEUE
                changed = {**doc, "entries": [q.new_entry("sample")]}
                write, recover, unlink = attempts.write_durably, q.recover_audit, Path.unlink
                def cut_write(path, data):
                    if path == target and cut == "before state":
                        raise InterruptedError(cut)
                    write(path, data)
                    if path == target and cut == "after state":
                        raise InterruptedError(cut)
                def cut_unlink(path, *args, **kwargs):
                    if path == q.intent(root) and cut == "after append":
                        raise InterruptedError(cut)
                    return unlink(path, *args, **kwargs)
                with mock.patch.object(attempts, "write_durably", cut_write), mock.patch.object(Path, "unlink", cut_unlink):
                    with self.assertRaises(InterruptedError):
                        q.write(root, changed, before=doc)
                q.recover_audit(root)
                q.recover_audit(root)
                self.assertEqual(q.read(root)["entries"], [] if cut == "before state" else changed["entries"])
                journal = root / q.JOURNAL
                records = [json.loads(line) for line in journal.read_bytes().splitlines()] if journal.exists() else []
                self.assertEqual(len(records), int(cut != "before state"))
                self.assertFalse(q.intent(root).exists())

    def test_another_append_completes_a_torn_audit_row_before_its_command(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            doc = {"version": 1, "entries": [], "defaults": {}}
            q.write(root, doc)
            changed = {**doc, "entries": [q.new_entry("sample")]}
            recover = q.recover_audit
            with mock.patch.object(q, "recover_audit", side_effect=[None, InterruptedError("killed after write")]):
                with self.assertRaises(InterruptedError):
                    q.write(root, changed, before=doc)
            row = json.loads(q.intent(root).read_bytes())["rows"][0]
            journal = root / q.JOURNAL
            journal.parent.mkdir(parents=True, exist_ok=True)
            journal.write_bytes(json.dumps(row, ensure_ascii=False).encode()[:23])
            q.append_command(root, {"action": "move", "name": "sample"})
            recover(root)
            self.assertEqual([json.loads(l) for l in journal.read_bytes().splitlines()], [row, {"action": "move", "name": "sample"}])

    def test_old_removed_names_cannot_collapse_during_merge(self):
        gone = {**q.new_entry("sample"), "state": "removed"}
        with self.assertRaisesRegex(q.Problem, "duplicate"):
            q.validate({"version": 1, "defaults": {}, "entries": [gone | {"generation": "a"}, gone | {"generation": "b"}]})

    def test_two_parent_read_pins_the_ordered_first_parent_for_every_path(self):
        import subprocess
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".jj").mkdir()
            with mock.patch.object(q.run_common, "jj", side_effect=[subprocess.CompletedProcess([], 0, "first\nsecond", ""),
                                                                    subprocess.CompletedProcess([], 0, "{}", "")]) as called:
                line = q.Landed(root)
                self.assertEqual(line.commit, "first")
                self.assertEqual(line.json("file.json"), {})
            self.assertIn("parents.map", called.call_args_list[0].args[-1])
            self.assertIn("first", called.call_args_list[1].args)
            self.assertTrue(all(call.kwargs["snapshot"] is False for call in called.call_args_list))

    def test_unknown_audit_events_and_a_missing_queue_entry_fail_the_shadow_comparison(self):
        for rows in [[{"action": "transition", "event": "unknown", "from": "queued", "to": "done", "actor": "run"}],
                     [{"action": "add", "name": "unaccounted"}]]:
            self.assertTrue(queue_history.replay(rows, {"defaults": {}, "entries": []})["differences"])


if __name__ == "__main__":
    unittest.main()
