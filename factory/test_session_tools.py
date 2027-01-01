"""Offline tool comparisons. All records are invented. See also replays/session-tools."""
from dataclasses import replace
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.python.itl_events import identity
from engine.python.itl_sessions import Observation, Snapshot, compare
from factory.clients.session_tools import claude, codex

# These IDs came from itl show --tools --json with disposable Claude hooks, independently of the reader.
SESSION = "trial-session"
CALL = "trial-call"
START = "30e7896e93440700cfd1bd650dd5a440"
FINISH = "3075c9737c47b9b45740031000e49e6a"
CODEX_SESSION = "8775a70aaa849c89673ba03e67fc083d"
CODEX_START = "d3b67c6f0e24e9eca51e6ca0de0dcf44"
CODEX_FINISH = "502fe0741e506116073089f937615303"
PRIVATE = "content that must stay private"


def report(*tools, gap=False, basis="hooks", source="hook/claude", session="de889154f070a386525c4085377c0ab4",
           capture_failure=None, **turn_fields):
    turn = dict(source=source, basis=basis, tools=list(tools), **turn_fields)
    step = dict(id="2" * 32, gap=gap, capture_failure=capture_failure, turns=[turn])
    return dict(schema="itl-tools/v1", head="1" * 64, session=session, invocations=[step])


def hook(**changes):
    return {**dict(tool="command_execution", start=START, finish=FINISH, status="completed"), **changes}


def codex_hook(status=None, **fields):
    return report(hook(start=CODEX_START, finish=CODEX_FINISH, status=status),
                  source="hook/codex", session=CODEX_SESSION, **fields)


def message(role, *blocks, **fields):
    return dict(type=role, sessionId=SESSION, promptId="turn", message=dict(role=role, content=list(blocks)), **fields)


def start(call=CALL, name="Bash"):
    return dict(type="tool_use", id=call, name=name, input={"command": PRIVATE})


def finish(call=CALL, **fields):
    return dict(type="tool_result", tool_use_id=call, content=PRIVATE, **fields)


def claude_pair():
    return claude(SESSION, [message("assistant", start()), message("user", finish(is_error=False))])


def meta(**fields):
    return dict(type="session_meta", payload=dict(id=SESSION, **fields))


def effect(call=CALL, operation="CommandExecution", **fields):
    item = dict(id=call, type=operation, **fields)
    return dict(type="event_msg", payload=dict(type="item_completed", item=item, turn_id="turn"))


class NativeReaders(unittest.TestCase):
    def test_claude_pairs_parallel_calls_by_id_and_keeps_original_positions(self):
        opening = message("assistant", dict(type="text", text=PRIVATE), start(), start("other", "Read"))
        opening["message"]["id"] = "one-response"
        closing = message("user", finish("other", is_error=True), finish(is_error=False))
        found = compare(claude(SESSION, iter([opening, closing])), report(hook()))
        self.assertEqual(found["counts"], {"agree": 1, "native-only": 1})
        first, second = [item["native"] for item in found["tools"]]
        self.assertEqual([(o["row"], o["block"]) for o in first], [(1, 2), (2, 2)])
        self.assertEqual(first[0]["response"], second[0]["response"])
        self.assertIsNotNone(first[0]["response"])
        self.assertEqual((second[0]["tool"], second[1]["status"]), ("file_read", "failed"))
        self.assertNotEqual(first[0]["call"], second[0]["call"])

    def test_codex_counts_effects_without_turning_the_outer_exec_into_another_command(self):
        rows = [meta(), dict(type="response_item", payload=dict(type="custom_tool_call", name="exec", call_id="outer")),
                effect(exit_code=2), effect("patch", "FileChange", status="completed"), effect("next", exit_code=0)]
        native = codex(SESSION, iter(rows))
        self.assertEqual([(o.row, o.phase, o.tool, o.status, o.exit) for o in native.observations], [
            (3, "effect", "command_execution", "failed", 2), (4, "effect", "file_change", "completed", None),
            (5, "effect", "command_execution", "completed", 0)])
        self.assertEqual(native.gaps, ())
        self.assertNotEqual(native.observations[0].call, claude_pair().observations[0].call)
        self.assertNotEqual(native.session, codex("other", []).session)

    # guards: esc-741f5d8f99ce4fa1b67ae76cbb53ca25
    def test_a_fork_or_a_different_rollout_withholds_the_whole_prefix(self):
        for rows in ([meta(subagent_history_start_ordinal=0), effect()], [meta(source={"subagent": {}}), effect()],
                     [meta(source="subagent"), effect()], [meta(session_id="parent"), effect()],
                     [meta(parent_thread_id="parent"), effect()], [meta(thread_id="other"), effect()],
                     [meta(forked_from_id="old"), effect()], [effect()], [None, effect()], [meta(), effect(), meta()],
                     [meta(), effect(), dict(type="turn_context", payload=dict(subagent_history_start_ordinal=4))],
                     [meta(), effect(), dict(type="turn_context", subagent_history_start_ordinal=4)],
                     [meta(), effect(), dict(type="turn_context", parent_thread_id="parent")],
                     [meta(), effect(), dict(type="turn_context", thread_id="other")]):
            with self.subTest(rows=rows):
                native = codex(SESSION, rows)
                self.assertTrue(native.gaps)
                self.assertEqual(native.observations, ())

    # guards: esc-b4f27d3ba0b6408b975de1352457b224
    def test_explicit_cancellation_is_distinct_from_an_exit_code(self):
        for code in (130, 137, 143):
            native = codex(SESSION, [meta(), effect(status="cancelled", exit_code=code)])
            result, = native.observations
            self.assertEqual((result.status, result.exit, native.gaps), ("cancelled", code, ()))
            self.assertEqual(compare(native, codex_hook("cancelled"))["counts"], {"agree": 1})
            self.assertEqual(compare(native, codex_hook())["counts"], {"partial": 1})
            plain = codex(SESSION, [meta(), effect(exit_code=code)])
            self.assertEqual(plain.observations[0].status, "failed")

        for error in (True, False):
            result = message("user", finish(is_error=error), toolUseResult=dict(interrupted=True, stdout=PRIVATE))
            native = claude(SESSION, [message("assistant", start()), result])
            self.assertEqual(compare(native, report(hook(status="cancelled")))["counts"], {"agree": 1})
            self.assertNotIn(PRIVATE, repr(native))
        batch = message("user", finish(), finish("other"), toolUseResult=dict(interrupted=True))
        for row in (batch, message("user", finish(), toolUseResult=dict(interrupted="true"))):
            native = claude(SESSION, [row])
            self.assertIn((1, "invalid-result"), native.gaps)
            self.assertTrue(all(o.status is None for o in native.observations))

    def test_metadata_does_not_hide_unknown_records_or_unsupported_calls(self):
        rows = [dict(type=name) for name in ("file-history-snapshot", "queue-operation", "last-prompt",
                                              "attachment", "summary", "custom-title", "cost-state", "api-request")]
        rows.extend([dict(type="call-started", toolUseId=CALL), message("assistant", dict(type="document"), start()),
                     dict(type="call-started", toolUseId="missing"), dict(type="future"),
                     dict(type="fork-context-ref")])
        native = claude(SESSION, rows)
        self.assertEqual(native.gaps, ((11, "unmodeled-call"), (12, "unknown-record"), (13, "uncertain-history")))
        self.assertEqual([(o.row, o.block) for o in native.observations], [(10, 2)])
        rows = [meta(), *(dict(type="event_msg", payload=dict(type=name))
                          for name in ("item_started", "user_message", "agent_message", "agent_reasoning", "context_compacted"))]
        rows += [dict(type="response_item", payload=dict(type=kind, name=name, arguments=PRIVATE)) for kind, name in (
            ("function_call", "spawn_agent"), ("custom_tool_call", PRIVATE), ("mcp_tool_call", PRIVATE),
            ("function_call_output", PRIVATE), ("message", PRIVATE), ("future", PRIVATE))]
        native = codex(SESSION, rows)
        self.assertEqual(native.gaps, ((7, "unmodeled-call"), (8, "unmodeled-call"),
                                       (9, "unmodeled-call"), (12, "unknown-record")))
        self.assertEqual(native.observations, ())
        self.assertNotIn(PRIVATE, repr(native))

    def test_unknowns_do_not_turn_into_success(self):
        for data in ({}, {"status": "completed"}, {"exit_code": True}, {"exit_code": 7, "status": "completed"},
                     {"exit_code": "0"}, {"status": PRIVATE}):
            native = codex(SESSION, [meta(), effect(**data)])
            observation, = native.observations
            self.assertIsNone(observation.status)
            self.assertEqual(observation.exit, 7 if data.get("exit_code") == 7 else None)
            self.assertEqual(bool(native.gaps), "exit_code" in data or data.get("status") == PRIVATE)
        for result in (finish(), finish(is_error=0)):
            native = claude(SESSION, [message("assistant", start()), message("user", result)])
            self.assertIsNone(native.observations[-1].status)
            self.assertEqual(compare(native, report(hook()))["counts"], {"partial": 1})

    # guards: esc-10bc117819a44175a327a9cf00cf00ab
    def test_private_values_and_unreadable_records_stay_out_of_both_views(self):
        rows = [None, {"type": PRIVATE}, message("assistant", start(PRIVATE, PRIVATE), start(None), None),
                message("user", finish(PRIVATE), isSidechain=True), message("assistant", start("unrelated")),
                {"type": "system", "sessionId": PRIVATE}, message("assistant", start("sub"), agentId=""),
                message("assistant", start("nested"), parent_tool_use_id="parent"),
                message("assistant", start("badflag"), isSidechain=0)]
        rows[2]["message"]["id"] = PRIVATE
        rows[4]["sessionId"] = PRIVATE
        native = claude(SESSION, rows)
        self.assertEqual(native.gaps, (
            (1, "invalid-record"), (2, "unknown-record"), (3, "missing-id"), (3, "invalid-record"),
            (4, "uncertain-history"), (5, "different-session"), (6, "different-session"),
            (7, "uncertain-history"), (8, "uncertain-history"), (9, "uncertain-history"),
        ))
        self.assertEqual(len(native.observations), 1)
        bad_codex = codex(SESSION, [meta(), effect(PRIVATE, command=PRIVATE), {}, effect(None),
                                    dict(type="event_msg", payload=dict(type="item_completed", item=None))])
        self.assertEqual(bad_codex.gaps, ((3, "invalid-record"), (4, "missing-id"), (5, "invalid-record")))
        for snapshot in (native, bad_codex):
            self.assertNotIn(PRIVATE, repr(snapshot))
            self.assertNotIn(PRIVATE, json.dumps(compare(snapshot)))
        with self.assertRaises(ValueError):
            replace(native.observations[0], tool=PRIVATE)

    # guards: esc-03a4133df72b48ef9d8b2ede4d93552d
    def test_snapshot_checks_gap_shapes_and_source_order(self):
        native = claude_pair()
        for bad_gaps in (((2, PRIVATE),), (None,), ([1, "invalid-record"],)):
            with self.assertRaises(ValueError):
                replace(native, gaps=bad_gaps)
        first, second = native.observations
        for ordered in ((second, first), (Observation(1, first.call, "start", "tool", block=2),
                                          Observation(1, second.call, "finish", block=1))):
            with self.assertRaises(ValueError):
                Snapshot("claude", native.session, 2, ordered, ())


class Comparison(unittest.TestCase):
    # guards: esc-ca9c94bd30e04c33a15cc1eec7f240e0
    def test_flagged_helper_cannot_match_a_root_tool(self):
        native = codex(SESSION, [meta(), effect(exit_code=0)])
        helper = codex_hook("completed", subagent=True)
        found = compare(native, helper)
        self.assertEqual(found["counts"], {"native-only": 1})
        self.assertEqual(found["gaps"], [dict(invocation="2" * 32, why="subagent-turn", tools=1)])
        self.assertEqual(compare(codex(SESSION, [meta()]), helper)["tools"], [])
        self.assertEqual(compare(native, codex_hook("completed"))["counts"], {"agree": 1})
        # Skipping a helper must not mask a repeated event elsewhere in the report.
        helper["invocations"][0]["turns"].extend(codex_hook()["invocations"][0]["turns"])
        with self.assertRaises(ValueError):
            compare(native, helper)

    def test_a_late_result_keeps_both_turns_and_checks_the_outcome(self):
        closing = message("user", finish(is_error=False))
        closing["promptId"] = "later"
        native = claude(SESSION, [message("assistant", start()), closing])
        found = compare(native, report(hook()))
        self.assertEqual(found["counts"], {"agree": 1})
        first, last = found["tools"][0]["native"]
        self.assertNotEqual(first["turn"], last["turn"])
        self.assertEqual(compare(native, report(hook(status="failed")))["counts"], {"conflict": 1})

    def test_intercepted_patch_does_not_turn_into_a_confirmed_command(self):
        # The hook names the parent command. Do not assume which ID the rollout gives the patch.
        for name, expected in ((CALL, {"conflict": 1}), ("inner", {"native-only": 1, "hook-only": 1})):
            native = codex(SESSION, [meta(), effect(name, "FileChange", status="completed")])
            self.assertEqual(compare(native, codex_hook("completed"))["counts"], expected)

    def test_missing_reports_and_capture_gaps_are_visible_even_without_calls(self):
        found = compare(claude(SESSION, []))
        self.assertEqual([g["why"] for g in found["gaps"]], ["empty-snapshot", "no-hook-report"])
        found = compare(claude_pair(), report(gap=True))
        self.assertEqual(found["gaps"], [{"why": "capture-gap", "invocation": "2" * 32}])
        self.assertEqual(found["counts"], {"native-only": 1})
        self.assertEqual(compare(claude_pair(), report(capture_failure="4" * 32))["gaps"], found["gaps"])

    def test_declarations_do_not_match_and_different_ids_do_not_pair_by_order(self):
        for basis in ("declared", "stdout", "client"):
            found = compare(claude_pair(), report(hook(), basis=basis))
            self.assertEqual(found["counts"], {"native-only": 1})
        found = compare(claude_pair(), report(hook(start="3" * 32, finish="4" * 32)))
        self.assertEqual(found["counts"], {"native-only": 1, "hook-only": 1})

    # guards: esc-62bc85c9cb60497da6a9453436bd436a
    def test_both_hook_ends_must_agree_even_if_one_alone_would_match(self):
        for item in (hook(start=None), hook(finish=None, status=None)):
            self.assertEqual(compare(claude_pair(), report(item))["counts"], {"partial": 1})
        for item in (hook(finish="3" * 32), hook(start=FINISH, finish=START), hook(start=FINISH, finish=None, status=None)):
            found = compare(claude_pair(), report(item))
            self.assertEqual(found["gaps"][0]["why"], "inconsistent-hook-ends")
            self.assertEqual(found["counts"], {"conflict": 1})
            self.assertEqual(len(found["tools"][0]["native"]), 2)
            self.assertEqual(len(found["tools"][0]["hooks"]), 1)
        masked = compare(claude_pair(), report(hook(finish="3" * 32), hook(start=None, finish=FINISH)))
        self.assertEqual(masked["counts"], {"conflict": 1})
        self.assertEqual(len(masked["tools"][0]["hooks"]), 2)
        pair = claude(SESSION, [message("assistant", start(), start("other")),
                                message("user", finish(is_error=False), finish("other", is_error=False))])
        other_finish = identity("hook/claude", f"{pair.observations[1].call}/finish")
        crossed = compare(pair, report(hook(finish=other_finish), hook(start=None, finish=FINISH)))
        self.assertEqual(crossed["counts"], {"conflict": 3})
        self.assertEqual(crossed["gaps"][0]["why"], "inconsistent-hook-ends")

    # guards: esc-e099ca54600f4d6690a34f8623988dc6
    def test_disagreements_and_duplicate_identities_never_give_two_successes(self):
        for item in (hook(tool="file_change"), hook(status="failed")):
            self.assertEqual(compare(claude_pair(), report(item))["counts"], {"conflict": 1})
        duplicate = claude(SESSION, [message("assistant", start(), start()), message("user", finish(is_error=False))])
        self.assertEqual(compare(duplicate, report(hook()))["counts"], {"conflict": 1})
        codex_bad_status = codex(SESSION, [meta(), effect(exit_code=7, status="completed")])
        self.assertEqual(compare(codex_bad_status, codex_hook("completed"))["counts"], {"conflict": 1})
        self.assertEqual(compare(codex_bad_status, codex_hook("failed"))["counts"], {"partial": 1})
        self.assertEqual(compare(codex_bad_status, codex_hook(None))["counts"], {"partial": 1})
        codex_zero_bad = codex(SESSION, [meta(), effect(exit_code=0, status="failed")])
        self.assertEqual(compare(codex_zero_bad, codex_hook("failed"))["counts"], {"conflict": 1})
        with self.assertRaises(ValueError):
            compare(claude_pair(), report(hook(), hook()))

    # guards: esc-20499b4b0e08440ca80e2fed315ce2e4
    def test_unrelated_or_malformed_reports_are_refused_without_repeating_values(self):
        wrong = report(hook())
        wrong["invocations"][0]["turns"][0]["source"] = "hook/codex"
        repeated_step = report(hook())
        repeated_step["invocations"].append(dict(id="2" * 32, gap=False, capture_failure=None, turns=[]))
        for bad in (wrong, repeated_step, report(hook(), basis=PRIVATE), report(hook(), subagent=PRIVATE),
                    report(hook(), capture_failure=PRIVATE), report(hook(tool=PRIVATE)), report(hook(status=PRIVATE)),
                    report(hook(start=PRIVATE)), report(hook(start=None, finish=None)),
                    dict(report(), session="0" * 32), dict(report(), head=None),
                    dict(report(), schema="itl-tools/v2"), dict(report(), invocations=[None])):
            with self.assertRaises(ValueError) as stopped:
                compare(claude_pair(), bad)
            self.assertNotIn(PRIVATE, str(stopped.exception))
