"""Offline replays of synthetic OpenCode durable events and Pi v3/RPC records."""
import json
import tempfile
import unittest
import uuid
from pathlib import Path

from factory.base.problem import Problem
from factory.clients import continuity, opencode_client as oc, pi_client as pi
from cache_files import sha256


class Continuity(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.trace = str(uuid.uuid4())

    def lock(self, **options):
        given = dict(client="opencode", cwd=self.root, profile=self.root, build="synthetic")
        return continuity.locked(self.root, self.trace, **{**given, **options})

    def test_only_an_explicit_fresh_launch_can_create(self):
        with self.assertRaises(Problem), self.lock():
            self.fail()
        with self.lock(fresh=True) as bound:
            self.assertEqual(bound.path.stat().st_mode & 0o777, 0o600)
            with self.assertRaisesRegex(Problem, "already in use"), self.lock():
                self.fail()
        for options in ({}, {"fresh": True}):
            with self.assertRaises(Problem), self.lock(**options):
                self.fail()
        bound.path.write_bytes(b"{")
        with self.assertRaisesRegex(Problem, "invalid binding"), self.lock():
            self.fail()

    def test_retry_cannot_steal_a_pending_attempt(self):
        with self.lock(fresh=True) as bound:
            bound.identify({"id": "ses_a"}, {"seq": 2})
        other = self.root / "other"
        other.mkdir()
        for changed in (dict(build="other"), dict(cwd=other), dict(profile=other), dict(client="pi")):
            with self.assertRaisesRegex(Problem, "selection"), self.lock(**changed):
                self.fail()
        with self.lock() as bound:
            first = bound.begin("prompt", "same")
            bound.finish({"seq": 7}, continuity.Observation(reply="done"))
            second = bound.begin("prompt", "same")
            self.assertNotEqual(first["message"], second["message"])
            self.assertNotEqual(first["attempt"], second["attempt"])
            self.assertEqual(first["promptSha256"], second["promptSha256"])
            self.assertEqual(json.loads(bound.path.read_bytes())["pending"], second)
            with self.assertRaises(Problem):
                bound.finish({"seq": 9}, continuity.Observation(call="call", reply="done"))
        with self.assertRaisesRegex(Problem, "reconciliation"), self.lock():
            self.fail()

    def test_pi_prefix_cursor_and_selected_path_are_distinct_checks(self):
        path = self.root / "one.jsonl"
        state = dict(sessionId="custom", sessionFile=str(path))
        native = pi.identity(state, self.root)
        header = dict(type="session", version=3, id="custom", cwd=str(self.root), timestamp="2026-01-01")
        entries = [dict(id="a", parentId=None), dict(id="b", parentId="a")]
        live = dict(entries=entries, leafId="b")
        raw = "".join(json.dumps(row) + "\r\n" for row in [header, *entries]).encode()
        path.write_bytes(raw)
        checkpoint, added = pi.history(native, self.root, live=live)
        self.assertEqual((added, checkpoint["branch"]), (entries, ["a", "b"]))
        pi.history(native, self.root, checkpoint)
        for bad in (b"", raw[:-1], raw.replace(b"01-01", b"01-02"), raw + b'{"id":"c","parentId":"a"}\n'):
            path.write_bytes(bad)
            with self.assertRaises(Problem):
                pi.history(native, self.root, checkpoint)
        path.write_bytes(raw)
        for wrong in (dict(live, leafId="a"), dict(live, entries=entries[:-1]), dict(live, leafId="missing")):
            with self.assertRaises(Problem):
                pi.history(native, self.root, checkpoint, live=wrong)
        sibling = dict(id="c", parentId="a")
        path.write_bytes(raw + json.dumps(sibling).encode() + b"\n")
        with self.assertRaisesRegex(Problem, "branch"):
            pi.history(native, self.root, checkpoint, live=dict(entries=entries+[sibling], leafId="c"))
        path.unlink()
        with self.assertRaises(Problem):
            pi.history(native, self.root, checkpoint)

    def test_pi_needs_the_new_final_reply_after_settlement(self):
        prompt = dict(role="user", content="review")
        reply = dict(role="assistant", provider="fixture", model="local", stopReason="stop",
                     content=[dict(type="text", text="OK")])
        pending = dict(operation="prompt", promptSha256=sha256(b"review"))
        events = [dict(type="message_end", message=reply), dict(type="agent_end")]
        entries = [dict(type="message", message=m) for m in (prompt, reply)]
        self.assertIsNone(pi.observe(entries, pending, events).reply)
        events.append(dict(type="agent_settled", aborted=False))
        self.assertEqual(pi.observe(entries, pending, events).reply, "OK")
        for bad in (entries[:1], entries[1:], entries*2, entries+[dict(type="message", message=dict(reply, stopReason="length"))]):
            with self.assertRaises(Problem):
                pi.observe(bad, pending, events)
        events[-1]["aborted"] = True
        with self.assertRaises(Problem):
            pi.observe(entries, pending, events)

    def test_opencode_reconciles_the_inbox_id_and_one_execution(self):
        native = dict(id="ses_a", project="p", directory=str(self.root))
        pending = dict(operation="prompt", message="msg_a", promptSha256=sha256(b"review"))
        events = []

        def emit(kind, **data):
            seq = len(events)
            events.append(dict(type="session."+kind, id="evt_"+str(seq), data=dict(sessionID="ses_a", **data),
                               durable=dict(aggregateID="ses_a", seq=seq, version=1)))

        emit("created", projectID="p", location={"directory": str(self.root)})
        old, _ = oc.history(native, events)
        emit("inbox.enqueued", inboxID="msg_a", item=dict(type="user", payload=dict(text="review")))
        emit("execution.started")
        emit("inbox.delivered", inboxID="msg_a")
        emit("step.started", assistantMessageID="msg_b", model=dict(id="local", providerID="fixture"))
        emit("text.ended", assistantMessageID="msg_b", text="new reply")
        emit("step.ended")
        self.assertIsNone(oc.observe(events[1:], pending).reply)
        emit("execution.succeeded")
        _, suffix = oc.history(native, events, old)
        self.assertEqual(oc.observe(suffix, pending).reply, "new reply")
        for bad in (dict(pending, message="msg_c"), dict(pending, promptSha256=sha256(b"different"))):
            with self.assertRaises(Problem):
                oc.observe(suffix, bad)
        for bad in (suffix[1:], suffix+suffix, suffix+[dict(type="session.execution.failed", data={})]):
            with self.assertRaises(Problem):
                oc.observe(bad, pending)
        for bad in (events + events[-1:], [dict(events[0], id="evt_other"), *suffix],
                    events + [dict(events[-1], data=dict(sessionID="child"))]):
            with self.assertRaises(Problem):
                oc.history(native, bad, old)


if __name__ == "__main__":
    unittest.main()
