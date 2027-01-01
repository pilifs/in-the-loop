"""Invented, explicitly scoped inputs. These examples make no claim about live provider versions."""
from dataclasses import replace
import json
import unittest
from unittest.mock import Mock

from itl_events import identity
from itl_jsonl import ReadGap
from itl_lineage import read_thread, reconcile, claude_helper_events
from itl_sessions import compare


def lines(*rows):
    return b"".join(json.dumps(row).encode() + b"\n" for row in rows)


def meta(name, **extra):
    return dict(type="session_meta", payload=dict(id=name, **extra))


def effect(call, tool="CommandExecution"):
    return dict(type="event_msg", payload=dict(type="item_completed", item=dict(
        type=tool, id=call, status="completed", exit_code=0)))


def message(name, *blocks, role="assistant", **fields):
    return dict(type=role, sessionId=name, message=dict(content=list(blocks)), **fields)


def start(name):
    return dict(type="tool_use", name="Read", id=name)


def finish(name):
    return dict(type="tool_result", tool_use_id=name, is_error=False)


def read(data, name="main", client="codex", **options):
    return read_thread(client, name, data, **dict(dict(stream=name, generation=1, policy="local"), **options))


PARENT = lines(meta("main"), effect("old"))
HELPER = lines(meta("side", parent_thread_id="main", source="subagent"), effect("old"))
FORK = PARENT + lines(meta("fork", forked_from_id="main"))
SIDE = dict(agentId="private-helper", isSidechain=True)


class Lineage(unittest.TestCase):
    def test_copied_calls_stay_with_parent_across_resume_and_identical_reads(self):
        root = read(PARENT)
        side = read(HELPER, "side", parent=root, kind="helper")
        data = FORK + lines(effect("new"), effect("next"))
        fork = lambda data, **kw: read(data, "fork", parent=root, kind="fork", **kw)
        full = fork(data)
        for i in range(len(FORK), len(data) + 1, 7):
            self.assertEqual(fork(data, previous=fork(data[:i])), full)
        result = reconcile(root, side, full, side, fork(data, previous=full))
        self.assertEqual(result["gaps"], ())
        self.assertEqual([(thread, rows[0].row) for (thread, _), rows in result["actions"].items()],
                         [(root.thread, 2), (side.thread, 2), (full.thread, 4), (full.thread, 5)])
        self.assertEqual(full.copied, 2)
        self.assertNotIn("private", repr(result))
        with self.assertRaisesRegex(ReadGap, "conflicting-thread"):
            reconcile(root, fork(FORK), full)
        with self.assertRaisesRegex(ReadGap, "different-parent"):
            reconcile(read(PARENT + lines(effect("more"))), full)

    def test_boundary_requires_exact_parent_and_marker_not_ordinal_or_order(self):
        root = read(PARENT)
        fork = lambda data, **kw: read(data, "fork", parent=root, kind="fork", **kw)
        for data in [FORK.replace(b"old", b"new"), FORK[1:], PARENT, FORK[:-1]]:
            with self.assertRaises(ReadGap):
                fork(data)
        for marker in [None, meta("fork"), meta("fork", forked_from_id="other"),
                       meta("fork", forked_from_id="main", subagent_history_start_ordinal=2),
                       meta("fork", forked_from_id="main", parent_thread_id="main")]:
            child = fork(PARENT + lines(marker, effect("new")))
            self.assertFalse(child.actions)
            self.assertIn((3, "uncertain-history"), child.snapshot.gaps)
        current = fork(FORK)
        with self.assertRaisesRegex(ReadGap, "changed-prefix"):
            fork(FORK.replace(b"forked", b"marked"), previous=current)
        with self.assertRaisesRegex(ReadGap, "different-generation"):
            fork(FORK, previous=replace(current, _reading=replace(current._reading, generation=True)))

    def test_late_marker_withdraws_actions_in_both_clients(self):
        for client, initial, marker in [
            ("codex", PARENT, dict(type="turn_context", parent_thread_id="foreign")),
            ("claude", lines(message("main", start("one"))), dict(type="fork-context-ref")),
        ]:
            first = read(initial, client=client)
            data = initial + lines(marker)
            resumed = read(data, client=client, previous=first)
            self.assertEqual(resumed, read(data, client=client))
            self.assertEqual(len(first.actions), 1)
            self.assertFalse(resumed.actions)
            self.assertEqual(reconcile(resumed)["gaps"], ((first.thread, first.snapshot.rows + 1, "uncertain-history"),))

    def test_claude_delayed_finish_and_batch_interruption_keep_positions_and_gaps(self):
        prefix = lines(message("main", start("origin")))
        root = read(prefix, client="claude")
        header = dict(type="derived-from", parentSessionId="main", sessionId="child")
        opened = prefix + lines(header, message("child", start("alpha"), start("beta"), promptId="turn-a"))
        close = message("child", finish("beta"), role="user", promptId="turn-b", toolUseResult=dict(interrupted=True))
        fork = lambda data, **kw: read(data, "child", "claude", kind="fork", parent=root, **kw)
        child = fork(opened + lines(close), previous=fork(opened))
        self.assertEqual(child, fork(opened + lines(close)))
        self.assertEqual(len(reconcile(root, child)["actions"]), 3)
        first, last = list(child.actions.values())[1]
        self.assertEqual((first.row, first.block, last.row, last.block, last.status), (3, 2, 4, 1, "cancelled"))
        self.assertNotEqual(first.turn, last.turn)
        close["message"]["content"].append(finish("alpha"))
        batch = fork(opened + lines(close)).snapshot
        self.assertEqual(batch.gaps, ((4, "invalid-result"), (4, "invalid-result")))
        self.assertEqual([o.status for o in batch.observations[-2:]], [None, None])
        self.assertFalse(fork(prefix + lines(dict(header, parentSessionId="wrong"), message("child", start("x")))).actions)

    def test_claude_helper_requires_both_pinned_event_handles(self):
        root = read(lines(message("main", start("own"))), client="claude")
        side = lambda *rows: read(lines(*rows), client="claude", parent=root, kind="helper",
                                  agent_id="private-helper", stream="separate")
        opened = message("main", start("private-action"), **SIDE)
        closed = message("main", finish("private-action"), role="user", **SIDE)
        thread = side(opened, closed)
        self.assertEqual(len(reconcile(root, thread)["actions"]), 2)
        for changed in [dict(closed, agentId="other"), dict(closed, isSidechain=1), dict(closed, parent_tool_use_id="outer")]:
            self.assertFalse(side(opened, changed).actions)
        call, = thread.actions
        source = "hook/claude"
        rows = {}
        for end, kind in [("start", "ToolStarted"), ("finish", "ToolFinished")]:
            key = f"{call}/{end}"
            ident = identity(source, key)
            rows[ident] = dict(id=ident, source=source, key=key, kind=kind, data=dict(agent=thread.thread))
        a, b = rows
        tool = dict(start=a, finish=b, status="completed", tool="file_read")
        turn = dict(basis="hooks", source=source, tools=[tool])
        report = dict(schema="itl-tools/v1", head="1"*64, session=root.thread,
                      invocations=[dict(id="2"*32, gap=False, turns=[turn])])
        events = Mock()
        events.lookup.return_value = rows
        self.assertEqual(claude_helper_events(thread, report, events), {call: "confirmed"})
        events.lookup.assert_called_once_with([a, b], at=report["head"])
        for incomplete in [{a: rows[a]}, {**rows, b: dict(rows[b], data={})},
                           {**rows, a: dict(rows[a], data=dict(agent=root.thread))}]:
            events.lookup.return_value = incomplete
            self.assertEqual(claude_helper_events(thread, report, events), {call: "unknown"})
        self.assertNotIn("private", repr(thread))

    def test_intercepted_patch_keeps_parent_conflict_or_two_unmatched_facts(self):
        root = read(PARENT)
        call, = root.actions
        source = "hook/codex"
        hook = dict(start=identity(source, call+"/start"), finish=identity(source, call+"/finish"),
                    tool="command_execution", status="completed")
        turn = dict(source=source, basis="hooks", tools=[hook])
        report = dict(schema="itl-tools/v1", head="1"*64, session=root.thread,
                      invocations=[dict(id="2"*32, gap=False, turns=[turn])])
        for name, counts in [("old", {"conflict": 1}), ("inner", {"hook-only": 1, "native-only": 1})]:
            patch = read(lines(meta("main"), effect(name, "FileChange")))
            self.assertEqual(compare(patch.snapshot, report)["counts"], counts)

    # guards: esc-8ed1093cd16b48afbbea8c3cba2f65a7
    def test_each_thread_has_a_distinct_physical_stream(self):
        root = read(PARENT)
        for data, name, kind in [(FORK, "fork", "fork"), (HELPER, "side", "helper")]:
            with self.subTest(kind=kind), self.assertRaises(ReadGap):
                read(data, name, kind=kind, parent=root, stream="main")
        side = read(HELPER, "side", kind="helper", parent=root)
        child = read(FORK, "fork", kind="fork", parent=root, stream="side")
        with self.assertRaises(ReadGap):
            reconcile(root, side, child)
        self.assertEqual(len(reconcile(root, side, read(FORK, "fork", kind="fork", parent=root))["cuts"]), 3)

    # guards: esc-8c52226a4ffc4df5b59557e37b87f143
    def test_root_retry_is_independent_of_object_identity(self):
        root = read(PARENT)
        self.assertEqual(reconcile(root, root), reconcile(root, read(PARENT)))
        for bad in [None, 1, read(PARENT + lines(effect("late"))), read(lines(meta("other")), "other")]:
            with self.assertRaises(ReadGap):
                reconcile(root, bad)
        with self.assertRaises(ReadGap):
            reconcile(None)
        with self.assertRaises(ValueError):
            claude_helper_events(None, {}, None)

    # guards: esc-3538b52f75414af9a7fa76a2c9feccd5
    def test_fork_marker_distinguishes_false_from_numeric_zero(self):
        data = lines(message("main", start("old")))
        root = read(data, client="claude")
        def fork(**fields):
            header = dict(type="derived-from", parentSessionId="main", sessionId="child", **fields)
            return read(data + lines(header, message("child", start("new"))), "child", "claude",
                        kind="fork", parent=root)
        self.assertEqual(len(fork().actions), 1)
        self.assertEqual(fork(isSidechain=False).snapshot, fork().snapshot)
        for flag in [True, 0, 1, "false"]:
            self.assertEqual(fork(isSidechain=flag).snapshot.gaps, ((2, "uncertain-history"),))
