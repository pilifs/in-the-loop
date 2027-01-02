"""Invented response cuts and launcher rows, with no running client."""
import json
import unittest

from itl_jsonl import ReadGap
from itl_lineage import read_thread
from itl_responses import responses
from itl_turns import explain, row


def lines(*rows):
    return b"".join(json.dumps(r).encode() + b"\n" for r in rows)


def read(client, data, **options):
    return read_thread(client, "private-root", data, stream="source", policy="trial", generation=1, **options)


def claude(name, *blocks, **fields):
    return dict(type="assistant", sessionId="private-root", message=dict(id=name, content=blocks, **fields))


def codex(kind, **fields):
    return dict(type=kind, payload=fields)


def accounting(client, counts, scope):
    return explain([
        row(client, "a", 0, "TurnReserved", turn="t", client=client, session="s", number=1, observes=["usage"]),
        row(client, "a", 1, "TurnLaunched"),
        row(client, "a", 2, "ConversationBound", conversation="c", resumed=False),
        row(client, "a", 3, "UsageReported", scope=scope, tokens=counts),
        row(client, "a", 4, "TurnSettled", outcome="answered", basis="client"),
    ])["used"]["tokens"]


META = codex("session_meta", id="private-root")
CALL = codex("response_item", type="custom_tool_call", name="exec",
             call_id="private-call", response_id="private-response")
TOKENS = dict(input_tokens=12, cached_input_tokens=5, output_tokens=0)


class Responses(unittest.TestCase):
    def test_one_claude_message_across_blocks_and_rows_keeps_one_usage(self):
        usage = dict(input_tokens=7, cache_creation_input_tokens=3, cache_read_input_tokens=4, output_tokens=0)
        text = dict(type="text", text="private-text")
        tool = dict(type="tool_use", name="Read", id="private-tool")
        data = lines(claude("private-message", text, tool, usage=usage),
                     claude("private-message", text, usage=usage, stop_reason="end_turn"),
                     claude("private-next", text, stop_reason="interrupted"))
        view = responses(read("claude", data), data)
        first, second = view["responses"]
        self.assertEqual(first["rows"], [1, 2])
        self.assertEqual(first["usage"]["tokens"], accounting("claude", dict(
            input=10, cache_read=4, cache_write=3, output=0), "attempt"))
        self.assertIn("reasoning", first["usage"]["missing"])
        self.assertEqual(first["usage"]["tokens"]["output"], 0)
        self.assertIn("output", second["usage"]["missing"])
        self.assertTrue(second["interrupted"])
        self.assertIs(first["interrupted"], False)
        effect, = view["effects"]
        self.assertEqual((effect["response"], effect["block"]), (first["id"], 2))
        self.assertNotIn("private", json.dumps(view))

    def test_two_effects_share_a_call_but_no_counter_and_no_position_is_added_twice(self):
        def effect(item, tool):
            return codex("event_msg", type="item_completed", item=dict(
                type=tool, id=item, call_id="private-call", status="completed", exit_code=0))
        total = dict(input_tokens=101, cached_input_tokens=11, output_tokens=100)
        data = lines(META, CALL, effect("action-a", "CommandExecution"), effect("action-b", "FileChange"),
                     codex("event_msg", type="token_count", response_id="private-response",
                           info=dict(total_token_usage=total, last_token_usage=TOKENS)),
                     codex("token_usage_record", response_id="private-response", usage=TOKENS))
        thread = read("codex", data)
        view = responses(thread, data)
        response, = view["responses"]
        call, = response["calls"]
        self.assertEqual([e["row"] for e in view["effects"]], [3, 4])
        self.assertEqual({e["call"] for e in view["effects"]}, {call})
        self.assertEqual({e["id"] for e in view["effects"]}, set(thread.actions))
        self.assertEqual(response["usage"]["tokens"], dict(input=7, cache_read=5, output=0))
        self.assertEqual(response["usage"]["source"], ["codex-last", "codex-response"])
        sample, = view["totals"]
        self.assertEqual(sample["tokens"], accounting("codex", dict(input=90, cache_read=11, output=100), "conversation"))
        self.assertEqual(view["gaps"], [])
        self.assertNotIn("private", json.dumps(view))

    def test_missing_conflicting_invalid_and_real_zero_remain_distinct(self):
        data = lines(META, CALL, codex("token_usage_record", response_id="private-response", usage=TOKENS),
                     codex("token_usage_record", response_id="private-response", usage=dict(TOKENS, output_tokens=3)),
                     codex("token_usage_record", response_id="b", usage=dict(output_tokens=False, input_tokens=0)),
                     codex("token_usage_record", response_id="c", usage=dict(input_tokens=0, cached_input_tokens=0)),
                     codex("event_msg", type="turn_aborted", response_id="b"),
                     codex("event_msg", type="turn_aborted"))
        view = responses(read("codex", data), data)
        a, b, c = view["responses"]
        self.assertIn("output", a["usage"]["missing"])
        self.assertEqual(b["usage"]["tokens"], {})
        self.assertTrue(b["interrupted"])
        self.assertEqual(c["usage"]["tokens"]["input"], 0)
        self.assertIsNone(c["interrupted"])
        self.assertTrue({"invalid-usage", "conflicting-usage", "unbound-interruption"} <= {g["why"] for g in view["gaps"]})

    def test_resume_replaces_the_view_and_never_reuses_an_uncertain_prefix(self):
        parent = lines(META, CALL)
        root = read("codex", parent)
        header = codex("session_meta", id="child", forked_from_id="private-root")
        complete = parent + lines(header, codex("token_usage_record", response_id="new", usage=TOKENS))
        def child(data, previous=None):
            return read_thread("codex", "child", data, kind="fork", parent=root, generation=1,
                               policy="trial", stream="separate", previous=previous)
        before = child(complete[:-1])
        self.assertFalse(responses(before, complete[:-1])["responses"])
        final = child(complete, before)
        self.assertEqual(responses(final, complete), responses(child(complete), complete))
        item, = responses(final, complete)["responses"]
        self.assertEqual(item["rows"], [4])
        with self.assertRaises(ReadGap):
            responses(final, complete.replace(b"new", b"old"))
        marked = complete + lines(dict(type="turn_context", parent_thread_id="other"))
        view = responses(child(marked, final), marked)
        self.assertEqual((view["responses"], view["effects"], view["totals"]), ([], [], []))
        self.assertEqual(view["gaps"], [dict(row=5, why="uncertain-history")])

    def test_an_ambiguous_or_missing_outer_call_does_not_link_by_order(self):
        data = lines(META, CALL, dict(CALL, payload=dict(CALL["payload"], response_id="other")),
                     codex("event_msg", type="item_completed", item=dict(type="FileChange", id="file",
                                                                          call_id="private-call")),
                     codex("event_msg", type="item_completed", item=dict(type="CommandExecution", id="command")),
                     codex("event_msg", type="token_count", info=dict(last_token_usage=TOKENS)))
        view = responses(read("codex", data), data)
        self.assertEqual([e["response"] for e in view["effects"]], [None, None])
        self.assertTrue({"missing-response", "unbound-effect", "conflicting-call"} <= {g["why"] for g in view["gaps"]})

    # guards: esc-2ab0cb6c61ee4b729116bec3de40139a
    def test_usage_consistency_precedes_conversion(self):
        def project(first, second):
            data = lines(META, codex("token_usage_record", response_id="a", usage=first),
                         codex("event_msg", type="token_count", response_id="a", info=dict(last_token_usage=second)))
            view = responses(read("codex", data), data)
            self.assertTrue(view["gaps"])
            return view["responses"][0]["usage"]
        for first, second, invalid in [
            (dict(output_tokens=5), dict(reasoning_output_tokens=50), ("output", "reasoning")),
            (TOKENS, dict(cache_write_input_tokens=50), ("input", "cache_write")),
            (dict(input_tokens=1, cached_input_tokens=2), {}, ("input", "cache_read")),
            (TOKENS, dict(input_tokens=99), ("input",)),
            (TOKENS, dict(output_tokens=False), ("output",)),
        ]:
            with self.subTest(invalid=invalid):
                self.assertTrue(set(invalid).isdisjoint(project(first, second)["tokens"]))
        self.assertEqual(project(TOKENS, "invalid")["source"], ["codex-response"])
        self.assertEqual(project(dict(output_tokens=5), dict(output_tokens=6))["source"], [])
        data = lines(claude("m", usage=dict(input_tokens=7, cache_creation_input_tokens=3)),
                     claude("m", usage=dict(input_tokens=999)))
        self.assertIn("input", responses(read("claude", data), data)["responses"][0]["usage"]["missing"])

    # guards: esc-4973bbd1f1f146c2b84b3c848c2ec3b6
    def test_interruption_needs_consistent_evidence(self):
        for flag, reason in [(False, "cancelled"), (True, "end_turn"), (0, "cancelled"), (False, 7)]:
            with self.subTest(flag=flag, reason=reason):
                uncertain = claude("m", interrupted=flag, stop_reason=reason, usage=dict(output_tokens=0))
                done = claude("m", stop_reason="end_turn")
                for data in (lines(uncertain), lines(done, uncertain), lines(uncertain, done)):
                    view = responses(read("claude", data), data)
                    self.assertIsNone(view["responses"][0]["interrupted"])
                    self.assertTrue(any("interruption" in g["why"] for g in view["gaps"]))
        data = lines(claude("m", interrupted=True, stop_reason="cancelled"))
        self.assertIs(responses(read("claude", data), data)["responses"][0]["interrupted"], True)

    # guards: esc-e2ad3835e0ba425fa1a46e7cf6f7fa43
    def test_anonymous_claim_blocks_reassignment(self):
        tool = dict(type="tool_use", id="shared", name="Read")
        def item(key, **extra):
            return codex("event_msg", type="item_completed", item=dict(type="FileChange", id=key,
                                                                       call_id="private-call"), **extra)
        for client, data in [
            ("claude", lines(claude(None, tool), claude("m", tool))),
            ("codex", lines(META, dict(CALL, payload=dict(CALL["payload"], response_id=None)), CALL, item("a"))),
            ("codex", lines(META, item("a", response_id="r"), item("b", response_id=""))),
        ]:
            with self.subTest(client=client):
                view = responses(read(client, data), data)
                self.assertTrue(view["effects"] and all(e["response"] is None for e in view["effects"]))
                self.assertFalse(any(r["calls"] for r in view["responses"]))
                self.assertIn("conflicting-call", {g["why"] for g in view["gaps"]})

    # guards: esc-f3e310eb93a54fe4b3da4c3ec945983f
    def test_empty_usage_records_cannot_disappear(self):
        for info in [{}, None, dict(total_token_usage={}), dict(last_token_usage=None)]:
            data = lines(META, codex("event_msg", type="token_count", response_id="r", info=info),
                         codex("token_usage_record", response_id="r", usage=TOKENS))
            self.assertTrue(responses(read("codex", data), data)["gaps"])
        for extra in [{}, dict(usage=None), dict(usage={})]:
            data = lines(META, codex("token_usage_record", response_id="r", **extra),
                         codex("event_msg", type="token_count", response_id="r", info=dict(last_token_usage=TOKENS)))
            view = responses(read("codex", data), data)
            self.assertTrue(view["gaps"])
            self.assertEqual(view["responses"][0]["usage"]["tokens"]["output"], 0)
