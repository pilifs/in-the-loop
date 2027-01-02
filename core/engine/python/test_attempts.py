"""Invented launcher, thread and hook cuts. Only the launcher can name an attempt."""
from dataclasses import replace
import json
import unittest

from itl_attempts import AttemptLink, compare_attempts
from itl_jsonl import ReadGap
from itl_lineage import read_thread
from itl_turns import identity, row


def lines(*rows):
    return b"".join(json.dumps(r).encode() + b"\n" for r in rows)


def read(name="private-thread", stream="private-stream", tail=b"", **options):
    data = lines(dict(type="session_meta", payload=dict(id=name))) + tail
    return read_thread("codex", name, data, stream=stream, policy="trial", generation=1, **options)


def reserve(attempt="private-launch"):
    return row("codex", attempt, 0, "TurnReserved", turn="private-turn",
               session="private-session", number=1, observes=["compaction"])


def link(thread):
    reservation = reserve()
    ident = identity(reservation["source"], reservation["key"])
    return AttemptLink(ident, thread.thread, thread.stream, thread.cut)


LAUNCH = row("codex", "private-launch", 1, "TurnLaunched")
BOUND = row("codex", "private-launch", 2, "ConversationBound", conversation="private-thread", resumed=False)
OPEN = lines(reserve(), LAUNCH, BOUND)


class Attempts(unittest.TestCase):
    def test_only_an_explicit_current_pin_selects_an_attempt(self):
        thread = read()
        pin = link(thread)
        def state(*claims, threads=(thread,)):
            view = compare_attempts(OPEN, threads, bindings=claims)
            self.assertNotIn("private", json.dumps(view))
            attempt, = view["attempts"]
            self.assertEqual(attempt["id"], pin.attempt)
            if attempt["state"] != "bound":
                self.assertIsNone(attempt["thread"])
                self.assertIsNone(attempt["cut"])
            return attempt["state"]
        self.assertEqual(state(), "unknown")
        self.assertEqual(state(pin, pin), "bound")
        same_label = lines(row("claude", "private-launch", 0, "TurnReserved", turn="t", session="s",
                               number=1, observes=[]))
        separate = compare_attempts(OPEN + same_label, [thread], bindings=[pin])
        self.assertEqual([a["state"] for a in separate["attempts"]], ["bound", "unknown"])
        self.assertEqual(state(pin, replace(pin, stream="0"*32)), "conflict")
        self.assertEqual(state(replace(pin, stream="0"*32)), "unavailable")
        self.assertEqual(state(pin, threads=[read(tail=lines(dict(type="compacted", payload={})))]), "unavailable")
        other = read("other")
        self.assertEqual(state(link(other), threads=[other]), "conflict")
        marked = read(tail=lines(dict(type="turn_context", payload=dict(forked_from_id="other"))))
        self.assertEqual(state(link(marked), threads=[marked]), "unavailable")
        with self.assertRaises(ReadGap):
            compare_attempts(OPEN, [thread, marked])
        self.assertEqual(compare_attempts(b"", [], bindings=[pin])["unmatched"][0]["why"], "missing-attempt")

    def test_lost_launch_compaction_and_cancel_are_distinct(self):
        thread = read()
        pin = link(thread)
        a = "private-launch"
        lost = lines(reserve(), row("codex", a, 1, "TurnSettled", outcome="unknown", basis="reconciled"))
        view = compare_attempts(lost, [thread], bindings=[pin])
        attempt, = view["attempts"]
        self.assertEqual((attempt["launched"], attempt["state"], attempt["end"]), (False, "unavailable", "missed"))
        self.assertIn("unobserved-launch", {gap["why"] for gap in view["gaps"]})
        compact = row("codex", a, 3, "ContextCompacted", trigger="auto")
        asked = OPEN + lines(compact, compact, row("codex", a, 4, "CancelRequested", by="host"))
        before, = compare_attempts(asked, [thread], bindings=[pin])["attempts"]
        self.assertTrue(before["cancel_requested"])
        self.assertIsNone(before["outcome"])
        for outcome in ("cancelled", "answered"):
            data = asked + lines(row("codex", a, 5, "TurnSettled", outcome=outcome, basis="client"))
            result = compare_attempts(data, [thread], bindings=[pin])
            self.assertEqual(result["gaps"], [])
            after, = result["attempts"]
            self.assertEqual((after["compactions"], after["outcome"], after["end"]), (1, outcome, "confirmed"))
            self.assertEqual((after["stream"], after["thread"], after["cut"]), (thread.stream, thread.thread, thread.cut))

    def test_missing_launcher_rows_and_a_partial_tail_stay_open(self):
        thread = read()
        data = lines(reserve(), BOUND) + b'{"private-body":'
        result = compare_attempts(data, [thread], bindings=[link(thread)])
        self.assertNotIn("private", json.dumps(result))
        self.assertEqual(result["attempts"][0]["state"], "unavailable")
        self.assertTrue({"unfinished-launcher-row", "launcher-gap"} <= {item["why"] for item in result["gaps"]})

    def test_keep_unmatched_hook_evidence_outside_attempts(self):
        thread = read()
        tool = dict(tool="file_change", start="a"*32, finish="b"*32, status="completed")
        turn = dict(basis="hooks", source="hook/codex", tools=[tool])
        step = dict(id="c"*32, gap=True, turns=[turn])
        report = dict(schema="itl-tools/v1", head="d"*64, session=thread.thread, invocations=[step])
        result = compare_attempts(OPEN, [thread], bindings=[link(thread)], reports=[report])
        self.assertEqual(result["comparisons"][0]["counts"], {"hook-only": 1})
        hook, = result["unmatched"]
        self.assertEqual((hook["kind"], hook["start"], hook["head"]), ("hook", tool["start"], report["head"]))
        self.assertNotIn("attempt", hook)
        self.assertIn("capture-gap", {item["why"] for item in result["gaps"]})
        missing = compare_attempts(OPEN, [], reports=[report])["unmatched"]
        self.assertEqual(missing[-2]["why"], "missing-root")
        self.assertEqual(missing[-1], hook)
        with self.assertRaises(ValueError):
            compare_attempts(OPEN, [thread], reports=[report, report])

    def test_keep_each_one_ended_call_on_its_own_side(self):
        thread = read()
        begin = row("codex", "private-launch", 3, "ToolStarted", call="private-start", tool="read")
        finish = row("codex", "private-launch", 4, "ToolEnded", call="private-end", tool="read", outcome="failed")
        turn = dict(basis="hooks", source="hook/codex", tools=[
            dict(tool="file_read", start="a"*32), dict(tool="file_read", finish="b"*32, status="failed")])
        report = dict(schema="itl-tools/v1", head="1"*64, session=thread.thread,
                      invocations=[dict(id="c"*32, gap=False, turns=[turn])])
        view = compare_attempts(OPEN + lines(begin, finish), [thread], bindings=[link(thread)], reports=[report])
        self.assertNotIn("private", json.dumps(view))
        a, b, c, d = view["unmatched"]
        self.assertEqual((a["started"], a["outcome"], b["started"], b["outcome"]), (True, None, False, "failed"))
        self.assertNotEqual(a["call"], b["call"])
        self.assertEqual((c["start"], c["finish"], d["start"], d["finish"]), ("a"*32, None, None, "b"*32))

    # guards: esc-f8d9ce08e5404593bbeed656f9e8e321
    def test_family_gaps_survive_without_matching_hooks(self):
        gap = dict(type="response_item", payload=dict(type="function_call"))
        root = read(tail=lines(gap))
        child = read_thread("codex", "other", lines(dict(type="session_meta", payload=dict(
            id="other", source="subagent", parent_thread_id="private-thread")), gap),
            stream="second", generation=1, policy="trial", parent=root, kind="helper")
        report = dict(schema="itl-tools/v1", session=root.thread, head="a"*64, invocations=[])
        for reports in [(), [report]]:
            view = compare_attempts(OPEN, [root, child, child], reports=reports)
            self.assertEqual([(g["thread"], g["row"], g["why"]) for g in view["gaps"] if "thread" in g],
                             [(item.thread, 2, "unmodeled-call") for item in (root, child)])
        effect = dict(type="event_msg", payload=dict(type="item_completed", item=dict(type="FileChange", id="x")))
        doubled = read(tail=lines(effect, effect))
        self.assertIn("ambiguous-call", {g["why"] for g in compare_attempts(b"", [doubled])["gaps"]})
        marked = read(tail=lines(dict(type="turn_context", parent_thread_id="other")))
        self.assertIn("uncertain-history", {g["why"] for g in compare_attempts(b"", [marked])["gaps"]})
        invalid = dict(report, invocations=[dict(id="1"*32, gap=False, turns=[
            dict(source="hook/unknown", basis="hooks", tools=[])])])
        with self.assertRaises(ValueError):
            compare_attempts(b"", [], reports=[invalid])

    # guards: esc-f5646b9d8e2b4e91badc50b3108ea3fe
    def test_unmatched_native_endpoints_remain_visible(self):
        for role, phase, block in [
            ("assistant", "start", dict(type="tool_use", id="x", name="Read")),
            ("user", "finish", dict(type="tool_result", tool_use_id="x", is_error=False)),
        ]:
            data = lines(dict(type=role, sessionId="native", message=dict(content=[block])))
            thread = read_thread("claude", "native", data, stream="s", generation=1, policy="trial")
            call, = thread.actions
            tool = dict(tool="file_read", status="completed", start=identity("hook/claude", call+"/start"),
                        finish=identity("hook/claude", call+"/finish"))
            turn = dict(source="hook/claude", basis="hooks", tools=[tool])
            report = dict(schema="itl-tools/v1", head="e"*64, session=thread.thread,
                          invocations=[dict(id="f"*32, gap=False, turns=[turn])])
            for reports in [(), [report]]:
                unmatched, = compare_attempts(b"", [thread], reports=reports)["unmatched"]
                self.assertEqual((unmatched["kind"], unmatched["thread"], unmatched["call"], unmatched["phase"]),
                                 ("native", thread.thread, call, phase))

    # guards: esc-17b2d7d24f8045ef869180c2c264dc90
    def test_contradictions_before_availability(self):
        thread = read()
        claim = link(thread)
        def state(data, item=thread, pin=claim, family=()):
            result, = compare_attempts(data, [*family, item], bindings=[pin])["attempts"]
            return result["state"]
        def resume(target):
            start = reserve()
            start["data"]["resumes"] = target
            return lines(start, LAUNCH)
        self.assertEqual(state(resume("different")), "conflict")
        self.assertEqual(state(resume("private-thread")), "bound")
        self.assertEqual(state(OPEN + lines(row("codex", "private-launch", 3, "TurnSettled",
                                                outcome="mismatched", basis="host"))), "conflict")
        self.assertEqual(state(OPEN + lines(row("codex", "private-launch", 4, "CancelRequested")),
                               read("other"), link(read("other"))), "conflict")
        other = row("claude", "private-launch", 0, "TurnReserved", session="s", number=1, turn="t", observes=[])
        wrong = replace(claim, attempt=identity(other["source"], other["key"]))
        self.assertEqual(state(lines(other), pin=wrong), "conflict")
        fork = read_thread("codex", "child", lines(dict(type="session_meta", payload=dict(id="private-thread")),
                           dict(type="session_meta", payload=dict(id="child", forked_from_id="private-thread"))),
                           stream="fork", policy="trial", generation=1, kind="fork", parent=thread)
        self.assertEqual(state(resume("private-thread"), fork, link(fork), [thread]), "bound")
