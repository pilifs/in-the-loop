"""One consumer, run on the source module and again using just the binary's exported names."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from uuid import UUID

import itl_sessions as api


def lines(*rows):
    return b"".join(json.dumps(row).encode() + b"\n" for row in rows)


class SessionPackage(unittest.TestCase):
    def test_exports_keep_the_existing_types_and_separate_the_two_readings(self):
        names = {
            "Observation", "Snapshot", "command_outcome", "NATIVE_GAPS", "claude", "codex", "compare",
            "Reading", "ReadGap", "read_jsonl", "Root", "Selection", "discover", "AntigravityReading",
            "antigravity", "Thread", "read_thread", "reconcile", "claude_helper_events", "responses",
            "identity", "row", "explain", "AttemptLink", "compare_attempts", "Commit", "family",
            "pin", "refresh", "refresh_selection",
        }
        self.assertEqual(set(api.__all__), names)
        self.assertTrue(all(hasattr(api, name) for name in names))
        scope = dict(stream="trial", generation=1, policy="invented")
        entry = dict(step_index=1, conversation_id="demo", kind="checkpoint")
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("CREATE TABLE steps(step_index INTEGER PRIMARY KEY, body TEXT)")
            with db:
                db.execute("INSERT INTO steps VALUES (1, ?)", (json.dumps(entry),))
            image = db.serialize()
        agy = api.antigravity("demo", image, lines(entry), **scope)
        self.assertIs(type(agy), api.AntigravityReading)
        self.assertIsNot(type(agy), api.Reading)
        self.assertIs(type(agy.snapshot), api.Snapshot)
        self.assertEqual(api.compare(agy.snapshot)["tools"], [])
        self.assertFalse(agy.companion.gaps)
        self.assertEqual(agy.positions[0].step, 1)
        with closing(sqlite3.connect(":memory:")) as db:
            self.assertEqual(api.refresh(db, [agy])["sources"][agy.stream]["pin"], api.pin(agy))

    def test_frozen_root_to_launcher_and_commit_without_private_imports(self):
        project = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        tree = project / "work"
        tree.mkdir()
        store = project / "producer/codex/sessions/2027/01/01"
        store.mkdir(parents=True)
        sid = str(UUID(int=1))
        meta = dict(type="session_meta", payload=dict(id=sid, cwd=str(tree)))
        data = lines(meta, dict(type="token_usage_record", payload=dict(
            response_id="one", usage=dict(input_tokens=2, cached_input_tokens=2, output_tokens=0))))
        (store / f"rollout-test-{sid}.jsonl").write_bytes(data)
        scan = api.discover(project, repository="demo", policy="v1", worktrees=[tree],
                            retention_days={"codex": 30}, excluded=[])
        self.assertIs(type(scan), api.Selection)
        source, = scan.roots
        self.assertIs(type(source), api.Root)
        scope = dict(stream=source.source, generation=source.generation, policy="v1")
        root = api.read_thread("codex", sid, data, **scope)
        self.assertIs(type(root), api.Thread)
        reading = api.read_jsonl("codex", sid, data, **scope)
        self.assertIs(type(reading), api.Reading)
        self.assertEqual(root.snapshot, reading.snapshot)
        self.assertEqual(api.responses(root, data)["responses"][0]["usage"]["tokens"]["input"], 0)
        self.assertFalse(api.reconcile(root)["gaps"])
        member, = api.family((root, data))
        commit = api.Commit("a"*40, "b"*40, (), (api.pin(member),))
        reserve = api.row("codex", "first", 0, "TurnReserved", session="s", number=1, turn="t", observes=[])
        launch = api.row("codex", "first", 1, "TurnLaunched")
        self.assertTrue(api.explain([reserve, launch])["attempts"][0]["launched"])
        link = api.AttemptLink(api.identity(reserve["source"], reserve["key"]), root.thread, root.stream, root.cut)
        args = dict(bindings=[link], reports=[dict(schema="itl-tools/v1", head="a"*64,
                                                   session=root.snapshot.session, invocations=[])])
        events = lines(reserve, launch)
        compared = api.compare_attempts(events, [root], **args)
        self.assertEqual(compared["attempts"][0]["state"], "bound")
        with closing(sqlite3.connect(":memory:")) as db:
            view = api.refresh_selection(db, scan, {source.stream: (sid, data)}, [commit],
                                         policy="v1", launcher=events, **args)
            self.assertEqual(view["launcher"], compared)
            self.assertEqual(view["commits"][commit.oid]["maker"], source.stream)
            with self.assertRaises(api.ReadGap):
                api.refresh_selection(db, scan, {source.stream: (sid, data + b" ")}, policy="v1")

    def test_claude_helper_can_consult_an_explicit_offline_lookup(self):
        scope = dict(generation=1, policy="v1")
        def start(**fields):
            return lines(dict(type="assistant", sessionId="trial", message=dict(
                content=[dict(type="tool_use", name="Read", id="one")]), **fields))
        root = api.read_thread("claude", "trial", start(), stream="root", **scope)
        helper = api.read_thread("claude", "trial", start(agentId="side", isSidechain=True),
                                 stream="child", parent=root, kind="helper", agent_id="side", **scope)
        call, = helper.actions
        self.assertEqual(len(api.reconcile(root, helper)["actions"]), 2)
        self.assertIs(type(helper.actions[call][0]), api.Observation)
        report = dict(schema="itl-tools/v1", session=root.snapshot.session, head="b"*64, invocations=[])
        self.assertEqual(api.claude_helper_events(helper, report, None), {call: "unknown"})
