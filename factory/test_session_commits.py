"""Isolated commit rehearsal. All provider and writer inputs are invented."""
from contextlib import closing
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
import unittest
from unittest.mock import patch
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.places import scratch
from factory.services import session_capture as capture
from factory.services import dark_box, session_events as events, session_journal, session_redaction as redaction
from capture_store import ProviderPrefix
from cost_tier import cost
import trace_cut


def line(**data):
    return (json.dumps(data) + "\n").encode()


def say(text):
    return line(type="user", message=dict(role="user", content=text))


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def identifier(n):
    return str(uuid.UUID(int=n))


class Fixture(unittest.TestCase):
    def setUp(self):
        top = Path(self.enterContext(scratch("fixture-")))
        env = session_journal._environment(top)
        env.update(ITL=dark_box.program(), ITL_UNDER_TEST="1")
        self.enterContext(patch.dict(os.environ, env, clear=True))
        script = Path(__file__).resolve().parents[1] / "llm-dlc/tools/artifacts.py"
        listing = subprocess.check_output([sys.executable, str(script), "list", "--json"], cwd=top, timeout=5)
        self.assertTrue(json.loads(listing) == [])
        policy = redaction.Policy(capture.opaque(), capture.opaque(), (), "", secrets.token_bytes(32),
                                  frozenset(), frozenset())
        self.state = redaction.State(policy, frozenset(), frozenset())
        self.owner = self.enterContext(capture.rehearsal(lambda: self.state, excluded={identifier(9)}))
        self.clients = self.owner.providers
        self.main = put(self.clients.claude / "alpha.jsonl", say("first"))

    def codex(self, n, folder, **more):
        data = line(type="session_meta", payload=dict(cwd=str(folder), id=identifier(n), **more))
        return put(self.clients.codex / "2026/12/01" / f"rollout-demo-{identifier(n)}.jsonl",
                   data + line(type="event_msg", payload=dict(type="user_message", message="example")))

    def child(self):
        return put(self.clients.claude / "alpha/subagents/child.jsonl", say("child"))

    def interrupt(self, point, error=InterruptedError):
        def fault(when):
            if when == point:
                raise error("fixture interruption")
        return patch.object(self.owner, "fault", fault)


class ProviderCuts(Fixture):
    @cost("tool")
    def test_census_ignores_hooks_and_keeps_helpers_and_outputs_private(self):
        self.child()
        put(self.clients.claude / "alpha/tool-results/example.txt", b"tool output")
        self.codex(1, self.owner.workspace)
        self.codex(2, self.owner.workspace, session_id=identifier(1))
        self.codex(3, self.owner.workspace / ".scratch")
        self.codex(4, self.owner.top / "another")
        self.codex(9, self.owner.workspace)
        self.assertEqual(self.owner.coverage(), {"unseen": 5})
        sealed = self.owner.reconcile()
        self.assertCountEqual([s.role for s in sealed], ["main", "child", "main"])
        self.assertEqual(self.owner.coverage(), {"covered": 5})
        self.assertEqual(self.owner.journal.read().seq, 6)
        self.assertEqual(len(self.owner.reconcile(producer="alpha")), 2)
        self.owner.prompt(identifier(1))
        self.assertEqual(len(self.owner.reconcile(producer="alpha")), 3)
        self.assertEqual(len(self.owner.reconcile(producer="alpha", clock=10**11)), 2)
        self.main.write_bytes(say("first") + say("silent end"))
        self.assertEqual(self.owner.coverage()["changed"], 1)
        self.owner.reconcile()
        self.assertEqual(self.owner.coverage(), {"covered": 5})

    @cost("tool")
    def test_antigravity_child_and_disappearing_child(self):
        with closing(sqlite3.connect(self.clients.agy / "conversation_summaries.db")) as db:
            db.execute("CREATE TABLE conversation_summaries(conversation_id, workspace_uris, parent_conversation_id)")
            for n in (1, 2):
                db.execute("INSERT INTO conversation_summaries VALUES(?,?,?)",
                           (identifier(n), json.dumps([self.owner.workspace.as_uri()]), identifier(1) if n == 2 else None))
                logs = self.clients.agy / "brain" / identifier(n) / ".system_generated/logs"
                path = put(logs / "transcript_full.jsonl",
                           line(step_index=0, type="USER_INPUT", source="USER_EXPLICIT", content="sample"))
            db.commit()
        sealed = self.owner.reconcile(producer=identifier(1))
        self.assertCountEqual([s.role for s in sealed], ["main", "child"])
        path.unlink()
        with self.assertRaises(events.Gap):
            self.owner.reconcile(producer=identifier(1))

    @cost("tool")
    def test_unhooked_child_is_required_and_an_interior_edit_rotates_the_generation(self):
        child = self.child()
        sealed = self.owner.reconcile(producer="alpha")
        original = next(s.seal for s in sealed if s.role == "main")
        before = self.main.stat()
        self.main.write_bytes(say("other"))
        os.utime(self.main, ns=(before.st_atime_ns, before.st_mtime_ns))
        self.assertEqual(self.main.stat().st_size, before.st_size)
        self.assertEqual(self.owner.coverage()["changed"], 1)
        next_cut = next(s.seal for s in self.owner.reconcile() if s.role == "main")
        self.assertEqual((next_cut.generation, next_cut.previous), (2, original.cut))
        self.assertNotEqual(next_cut.digest, original.digest)
        self.main.write_bytes(b"{")
        child.unlink()
        self.assertEqual(self.owner.coverage(), {"missing": 1, "truncated": 1})
        with self.assertRaises(events.Gap):
            self.owner.reconcile(producer="alpha")

    @cost("tool")
    def test_pending_tail_replay_resumption_and_new_policy_preserve_the_original(self):
        self.main.write_bytes(say("first") + b'{"ty')
        first, = self.owner.reconcile()
        self.assertEqual(first.seal.boundary, len(say("first")))
        self.assertEqual(self.owner.reconcile(), (first,))
        self.assertEqual(self.owner.work["scans"], 0)
        self.main.write_bytes(say("first") + say("next"))
        second, = self.owner.reconcile()
        self.assertEqual(second.seal.previous, first.seal.cut)
        self.assertEqual(self.owner.work["scans"], 1)
        self.state = replace(self.state, policy=replace(self.state.policy, edition=capture.opaque()))
        revised, = self.owner.reconcile()
        self.assertEqual(revised.seal.revises, second.seal.cut)
        self.assertEqual(self.owner.journal.read().view.heads[first.seal.stream], second.seal.cut)
        self.main.unlink()
        body = self.owner.verify(first.seal.cut, materialize=True)
        self.assertEqual(body, trace_cut.serialize(json.loads(say("first"))).encode())
        self.state = replace(self.state, withdrawn=frozenset({second.seal.cut}))
        with self.assertRaises(events.Gap):
            self.owner.authorize(revised.seal.cut, capture.Scanner(self.state.policy))

    @cost("tool")
    def test_delivery_survives_either_side_of_the_journal_write(self):
        for n, point in enumerate(("before-journal", "after-journal"), 1):
            self.main.write_bytes(self.main.read_bytes() + say(point))
            with self.interrupt(point), self.assertRaises(InterruptedError):
                self.owner.reconcile()
            self.owner.flush()
            self.owner.reconcile()
            self.assertEqual(self.owner.journal.read().seq, 2 * n)

    @cost("tool")
    def test_offline_prefix_reads_only_its_explicit_record_and_never_enrolls(self):
        raw = say("checkpoint")
        path = put(self.clients.offline / "fixture.jsonl", raw + b"incomplete later data")
        put(self.clients.offline / "other.jsonl", say("other"))
        prefix = ProviderPrefix(path, "offline", "offline/pi/one", "pi", len(raw), sha256(raw).hexdigest(),
                                "0" * 64, 1, "1" * 64, lambda rows, cursor: rows, lambda: None)
        before = self.owner.offline(prefix)
        path.write_bytes(raw + say("later"))
        self.assertEqual(self.owner.offline(prefix), before)
        self.assertEqual(self.owner.journal.read().seq, 0)
        self.assertEqual(self.owner.coverage(), {"unseen": 1})
        self.assertEqual([s.session for s in self.owner.reconcile()], ["alpha"])
        with self.assertRaises(events.Gap):
            self.owner.reconcile(producer="offline")
