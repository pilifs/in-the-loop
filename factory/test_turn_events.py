"""Turn a client's own stream into agent turn events. Every stream here is made up."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from factory.clients.turn_events import MISSED, Trace, decode, itl_turns  # noqa: E402

THREAD, OTHER = "11111111-2222-4333-8444-555555555555", "99999999-2222-4333-8444-555555555555"
SECRET = "made-up words of an agent"


def stream(*events):
    return [json.dumps(event) for event in events]


def read(client, *events, resumed=None, **more):
    rows = decode(client, stream(*events), session="s", number=1, attempt="a", given=dict(resumed=resumed), **more)
    report = itl_turns.explain(rows)
    return report["attempts"][0], rows, report


def started(thread=THREAD):
    return {"type": "thread.started", "thread_id": thread}


def item(kind, ident, what="command_execution", **more):
    return {"type": "item." + kind, "item": {"id": ident, "type": what, "command": SECRET, **more}}


def step(index, state, name="run_command", conversation=THREAD, **info):
    return {"event": "step_update", "step_update": dict(
        conversation_id=conversation, step_index=index, state=state, step_type="tool", tool_name=name,
        tool_info=dict(name=name, parameters={"CommandLine": SECRET}, **info))}


INIT = {"event": "init", "conversation_id": THREAD, "init": {}}


class Decoding(unittest.TestCase):
    def test_the_example_traces_are_what_the_decoder_makes_of_the_saved_streams(self):
        for client in ("codex", "agy"):
            rows = []
            for attempt in json.loads((ROOT / f"replays/agent-turns/made-up-{client}.json").read_text())["input"]["attempts"]:
                rows += decode(client, attempt["lines"], end=attempt["end"], usd=attempt["usd"], **attempt["about"])
            saved, gaps = itl_turns.load(Path(itl_turns.__file__).with_name("turns").joinpath(client + ".jsonl").read_text())
            self.assertEqual((rows, []), (saved, gaps))

    def test_nothing_that_the_agent_said_or_ran_is_kept(self):
        _, codex, _ = read("codex", started(), item("started", SECRET), item("completed", SECRET, aggregated_output=SECRET, status=SECRET),
                           item("completed", "m", "agent_message", text=SECRET), {"type": "turn.failed", "error": {"message": SECRET}})
        _, agy, _ = read("agy", INIT, step(1, "ACTIVE", SECRET), step(1, "ERROR", SECRET, error={"message": SECRET}),
                         {"event": "result", "result": {"response": SECRET, "status": SECRET, "usage": SECRET}})
        for rows in (codex, agy):
            self.assertGreater(len(rows), 5)
            self.assertNotIn(SECRET, json.dumps(rows))

    def test_another_conversation_adds_nothing(self):
        for client, events in (
                ("codex", (started(OTHER), item("started", "1"), {"type": "turn.completed", "usage": {"output_tokens": 9}})),
                ("agy", ({**INIT, "conversation_id": OTHER}, step(1, "ACTIVE", conversation=OTHER), step(1, "ACTIVE", conversation=None),
                         {"event": "result", "result": {"conversation_id": OTHER, "usage": {"output_tokens": 9}}})),
                ("agy", ({"event": "result", "result": {"conversation_id": OTHER, "usage": {"output_tokens": 9}}},))):
            found, rows, _ = read(client, *events, resumed=THREAD, end=(1, "error_mismatched_thread"))
            self.assertEqual((found["conversation"], found["resumes"], found["tools"], found["used"]), (None, THREAD, [], None))
            self.assertEqual((found["outcome"], found["basis"], len(rows)), ("mismatched", "host", 3))

    def test_two_conversations_in_one_event_are_told_apart(self):
        result = {"event": "result", "result": {"conversation_id": OTHER, "usage": {"output_tokens": 9}}, "conversation_id": THREAD}
        found, _, _ = read("agy", INIT, {**step(1, "ACTIVE", conversation=OTHER), "conversation_id": THREAD}, step(2, "ACTIVE"), result)
        self.assertEqual((found["conversation"], [t["call"] for t in found["tools"]], found["used"]), (THREAD, ["1"], None))
        # The result itself names the conversation. Its envelope alone binds nothing, and then the count may hold more turns.
        for body, bound, share in ((dict(conversation_id=THREAD), THREAD, {"output": 9}), ({}, None, {})):
            found, _, report = read("agy", {"event": "result", "conversation_id": THREAD, "result": {**body, "usage": {"output_tokens": 9}}})
            self.assertEqual((found["conversation"], found["used"]["tokens"]), (bound, share))
            self.assertEqual(report["used"]["tokens"], share)

    def test_a_call_ends_under_its_own_name(self):
        found, _, _ = read("agy", INIT, step(1, "ACTIVE", "new_tool"), step(1, "DONE", "another_tool"))
        self.assertEqual([(t["started"], t["outcome"]) for t in found["tools"]], [(True, None), (False, "completed")])

    def test_a_tool_without_a_name_here_still_ran(self):
        found, _, _ = read("agy", INIT, step(1, "ACTIVE", "new_tool"), step(1, "CANCELED", "new_tool"), step(2, "DONE", "new_tool"))
        self.assertEqual([(t["tool"], t["started"], t["outcome"]) for t in found["tools"]],
                         [("other", True, "cancelled"), ("other", False, "completed")])

    def test_two_open_calls_of_one_name_keep_no_end(self):
        found, _, report = read("codex", started(), item("started", "1"), item("started", "1"), item("completed", "1", status="completed"))
        self.assertEqual([(t["call"], t["started"], t["outcome"]) for t in found["tools"]],
                         [("1", True, None), ("2", True, None), ("3", False, "completed")])
        self.assertEqual(report["gaps"], [])

    def test_a_count_that_the_client_left_out_is_missing(self):
        def used(usage):
            return read("codex", started(), {"type": "turn.completed", "usage": usage})[0]["used"]["tokens"]
        self.assertEqual(used({"input_tokens": 10, "cached_input_tokens": 0}), {"input": 10, "cache_read": 0})
        self.assertEqual(used({"input_tokens": 10, "output_tokens": 2}), {"output": 2})  # how much was cached is unknown
        self.assertEqual(used({"input_tokens": 10, "cached_input_tokens": 20}), {"cache_read": 20})
        self.assertEqual(used({"output_tokens": "2"}), {})
        self.assertEqual(used(None), {})

    def test_the_stream_of_an_offline_worker(self):
        def said(kind, *blocks, **more):
            return dict(type=kind, thread_id=THREAD, message=dict(content=list(blocks)), **more)
        call, done = dict(type="tool_use", id="a", name="Bash", input=dict(command=SECRET)), dict(type="tool_result", tool_use_id="a", content=SECRET)
        end = dict(type="result", thread_id=THREAD, result=SECRET, turn_cost_usd=0.5, reported_cost_usd=0.5, reported_cost_source="client",
                   usage=dict(input_tokens=5, cache_creation_input_tokens=2, cache_read_input_tokens=1, output_tokens=3))
        events = [dict(type="system", subtype="init", thread_id=THREAD), said("assistant", call), said("user", done | dict(is_error=True)),
                  dict(type="system", subtype="compact_boundary", thread_id=THREAD), said("assistant", dict(type="text", text=SECRET)), end]
        found, rows, report = read("pi", *events, end=(0, "success"))
        self.assertEqual((found["conversation"], found["messages"], found["compactions"], [t["outcome"] for t in found["tools"]], report["gaps"]),
                         (THREAD, 1, 1, ["failed"], []))
        self.assertEqual((report["used"]["tokens"], report["used"]["complete"]), (dict(input=7, cache_read=1, cache_write=2, output=3), True))
        self.assertEqual((found["cost"]["usd"], found["cost"]["basis"]), ("0.5", "client"))
        self.assertNotIn(SECRET, json.dumps(rows))
        self.assertEqual(read("pi", end | dict(reported_cost_source="catalog"))[0]["cost"]["basis"], "estimate")
        self.assertEqual(read("pi", dict(end, usage=dict(input_tokens=5)))[0]["used"]["tokens"], {})  # what it cached is unknown
        other = read("pi", events[0] | dict(thread_id=OTHER), end, resumed=THREAD)[0]
        self.assertEqual((other["conversation"], other["used"]), (None, None))

    def test_claude_code_counts_a_turn_for_itself_and_its_running_cost_is_not_used(self):
        init = dict(type="system", subtype="init", session_id=THREAD)
        call = lambda ident, name, **given: dict(type="assistant", session_id=THREAD, message=dict(content=[dict(type="tool_use", id=ident, name=name, input=given)]))
        back = lambda ident, **more: dict(type="user", session_id=THREAD, message=dict(content=[dict(type="tool_result", tool_use_id=ident, content=SECRET, **more)]))
        done = dict(type="result", subtype="success", session_id=THREAD, total_cost_usd=1.5,
                    usage=dict(input_tokens=1, cache_creation_input_tokens=2, cache_read_input_tokens=3, output_tokens=4))
        said = (init, call("1", "Bash", command=SECRET, run_in_background=True), dict(call("9", "Bash"), parent_tool_use_id="1"), back("1", is_error=False),
                call("2", "mcp__" + SECRET), back("2", is_error=True), call("3", SECRET), back("3"), dict(type="system", subtype="compact_boundary",
                compact_metadata=dict(trigger="auto")), done)
        rows = decode("claude", stream(*said), session=THREAD, number=1, attempt="a", given=dict(resumed=None))
        report = itl_turns.explain(rows)
        one = report["attempts"][0]
        self.assertEqual([(t["tool"], t["outcome"]) for t in one["tools"]],
                         [("background_dispatch", "completed"), ("mcp_tool_call", "failed"), ("tool", "unknown")])
        self.assertEqual((one["used"]["tokens"], one["compactions"], one["cost"], report["gaps"]),
                         (dict(input=3, cache_read=3, cache_write=2, output=4), 1, None, []))
        self.assertNotIn(SECRET, json.dumps(rows))
        # What the second of two results counts is not confirmed. The launcher knows the turn's own cost.
        again = itl_turns.explain(decode("claude", stream(*said, init, dict(done, total_cost_usd=2)), usd=0.5, session=THREAD, number=1, attempt="a", given=dict(resumed=None)))
        self.assertEqual((again["attempts"][0]["used"]["tokens"], again["cost"]["usd"], again["cost"]["basis"]), ({}, "0.5", "client"))

    def test_how_a_turn_of_claude_code_ended_is_in_its_results_or_its_exit_status(self):
        init, good = dict(type="system", subtype="init", session_id=THREAD), dict(type="result", subtype="success", session_id=THREAD)
        for said, code, expected in (((init, good), 143, "success"), ((init, good, init, dict(good, is_error=True)), 0, "error_during_execution"),
                                     ((init,), 143, "error_cancelled"), ((init,), 1, "error_no_result"), ((dict(init, session_id=OTHER),), 0, "error_mismatched_thread")):
            trace = Trace("claude", session=THREAD, number=1, attempt="a", given=dict(resumed=None))
            trace.launched()
            for event in said:
                trace.hear(event)
            self.assertEqual(trace.said(code), expected)

    def test_the_ends_that_a_launcher_sees(self):
        for end, outcome, basis in (((0, "success"), "answered", "client"), ((1, "error_during_execution"), "failed", "client"),
                                    ((-15, "error_cancelled"), "cancelled", "client"), (MISSED, "unknown", "reconciled"), (None, None, None)):
            found, _, report = read("codex", started(), {"type": "turn.completed"}, end=end)
            self.assertEqual((found["outcome"], found["basis"], report["gaps"]), (outcome, basis, []))
        self.assertEqual(read("codex", started(), end=(1, "error_no_result"))[0]["basis"], "host")
        trace = Trace("agy", session="s", number=1, attempt="a", given={})
        trace.not_started()
        found = itl_turns.explain(trace.rows)["attempts"][0]
        self.assertEqual((found["launched"], found["outcome"]), (False, "not-started"))

    def test_a_cost_is_written_out(self):
        for usd, said in ((1e-05, "0.00001"), (12.5, "12.5"), (100.0, "100"), (0.0, "0")):
            self.assertEqual(read("codex", started(), usd=usd)[0]["cost"]["usd"], said)


if __name__ == "__main__":
    unittest.main()
