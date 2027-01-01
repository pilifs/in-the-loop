"""Explain agent turns from events alone. Every trace here is made up."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import itl_events
from itl_turns import describe, explain, identity, load, row
CHECKOUT = Path(__file__).resolve().parents[2]
if CHECKOUT.name == "core" and not (CHECKOUT / "lib/tools").is_dir():
    CHECKOUT = CHECKOUT.parent  # the engine's planned place is core/engine
sys.path.append(str(CHECKOUT / "lib/tools"))
from cost_tier import cost  # noqa: E402

TRACES = Path(__file__).with_name("turns")
ALL = ["progress", "tools", "tool-outcomes", "compaction", "usage", "cost"]


def attempt(name, *events, number=1, client="made-up", resumes=None, launched=True):
    """The rows of one attempt: its reservation, its launch and EVENTS as (kind, facts)."""
    about = dict(turn=f"turn-{name}", session="s", number=number, observes=ALL, **({"resumes": resumes} if resumes else {}))
    events = [("TurnReserved", about), *([("TurnLaunched", {})] if launched else []), *events]
    return [row(client, name, n, kind, **facts) for n, (kind, facts) in enumerate(events)]


def bound(resumed=False, conversation="c"):
    return "ConversationBound", dict(conversation=conversation, resumed=resumed)


def used(scope="conversation", **tokens):
    return "UsageReported", dict(scope=scope, tokens=tokens)


DONE = ("TurnSettled", dict(outcome="answered", basis="client"))


def why(report):
    return [gap["why"] for gap in report["gaps"]]


class Traces(unittest.TestCase):
    def read(self, name):
        rows, gaps = load((TRACES / name).read_text())
        return explain(rows, gaps=gaps)

    def test_two_clients_give_the_same_facts_and_keep_their_names(self):
        def facts(report):
            return [(a["number"], a["turn"], a["end"], a["outcome"], a["conversation"], a["resumed"], a["messages"],
                     [(t["tool"], t["outcome"]) for t in a["tools"]], a["cost"],
                     a["used"] and {k: n for k, n in a["used"]["tokens"].items() if k != "cache_write"})
                    for a in report["attempts"]]
        codex, agy = self.read("codex.jsonl"), self.read("agy.jsonl")
        self.assertEqual([{a["client"] for a in r["attempts"]} for r in (codex, agy)], [{"codex"}, {"agy"}])
        for report, missing in ((codex, []), (agy, ["cache_write"])):
            first, lost, last = report["attempts"]
            self.assertEqual([t["outcome"] for t in first["tools"]], ["completed", "failed"])
            self.assertEqual((lost["end"], lost["outcome"], lost["used"], lost["tools"][0]["outcome"]), ("interrupted",) + (None,) * 3)
            # The third report covers the lost attempt as well. The first one is in the total once.
            self.assertEqual(last["used"]["covers"], [lost["attempt"], last["attempt"]])
            self.assertEqual(last["used"]["tokens"]["input"], 2500)
            self.assertEqual((report["used"]["tokens"]["input"], report["used"]["missing"], report["used"]["complete"]),
                             (3500, missing, True))
            self.assertEqual((report["cost"]["usd"], report["cost"]["complete"]), ("0.032", False))
            self.assertEqual(report["gaps"], [])
        self.assertEqual([[t["call"] for t in a["tools"]] for a in codex["attempts"]], [["1", "2"], ["1"], ["1"]])
        for one, other in zip(facts(codex), facts(agy)):
            self.assertEqual(one, tuple(
                {**x, "covers": [c.replace("agy", "codex") for c in x["covers"]]} if isinstance(x, dict) and "covers" in x else x
                for x in other))

    def test_a_cut_trace_names_the_attempt_that_was_interrupted(self):
        text = (TRACES / "cut.jsonl").read_text()
        self.assertTrue((TRACES / "codex.jsonl").read_text().startswith(text))
        report = self.read("cut.jsonl")
        first, lost = report["attempts"]
        self.assertEqual((first["end"], lost["end"], lost["outcome"], lost["last"]["kind"]),
                         ("confirmed", "open", None, "TurnProgressed"))
        self.assertEqual((report["used"]["tokens"]["input"], report["used"]["complete"]), (1000, False))
        self.assertEqual(why(report), ["no readable event"])

    @cost("tool")
    def test_a_consumer_needs_this_file_and_a_trace_alone(self):
        with TemporaryDirectory() as folder:
            shutil.copy(Path(__file__).with_name("itl_turns.py"), folder)
            shutil.copy(TRACES / "agy.jsonl", folder)
            said = subprocess.run([sys.executable, "-I", "-S", "itl_turns.py", "agy.jsonl", "--json"], cwd=folder,
                                  env={}, capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(said), self.read("agy.jsonl"))

    def test_an_event_is_one_that_the_journal_takes(self):
        mine = attempt("a", bound())[2]  # append refuses any other field, such as an ID
        self.assertEqual(mine, itl_events.event(mine["source"], mine["key"], mine["kind"], mine["data"], inputs=mine["inputs"]))
        self.assertEqual(identity("a", "b"), itl_events.identity("a", "b"))
        read_back = [{**r, "id": identity(r["source"], r["key"]), "offset": 7} for r in attempt("a", bound())]
        self.assertEqual(explain(read_back), explain(attempt("a", bound())))


class Counting(unittest.TestCase):
    def test_reading_events_twice_changes_nothing(self):
        rows = attempt("a", bound(), used(input=5), ("ContextCompacted", dict(trigger="auto")), DONE)
        self.assertEqual(explain(rows + rows), explain(rows))

    def test_what_a_client_does_not_say_is_no_zero(self):
        report = explain(attempt("a", bound(), used(input=5, output=0), DONE))
        self.assertEqual(report["used"]["tokens"], {"input": 5, "output": 0})
        self.assertEqual(report["used"]["missing"], ["cache_read", "cache_write", "reasoning"])
        self.assertEqual(report["cost"], {"usd": None, "basis": None, "complete": False})
        nothing = explain(attempt("a", bound(), used(), DONE))
        self.assertEqual((nothing["used"]["tokens"], nothing["used"]["complete"]), ({}, False))

    def test_a_count_from_before_the_trace_is_no_attempts_own(self):
        report = explain(attempt("a", bound(True), used(input=900), DONE) + attempt("b", bound(True), used(input=950), DONE, number=2))
        self.assertEqual([a["used"]["tokens"] for a in report["attempts"]], [{}, {"input": 50}])
        self.assertEqual(report["conversations"][0]["used"]["tokens"], {"input": 950})

    def test_an_attempt_that_reports_nothing_leaves_a_sum_of_attempts_open(self):
        def total(*middle):
            return explain(attempt("a", bound(), used("attempt", input=5), DONE) + attempt("b", bound(True), *middle, number=2)
                           + attempt("c", bound(True), used("attempt", input=7), DONE, number=3))["used"]
        self.assertEqual((total()["tokens"], total()["complete"]), ({"input": 12}, False))
        self.assertFalse(total(DONE)["complete"])
        self.assertFalse(total(used("attempt", input=1))["complete"])
        whole = total(used("attempt", input=1), DONE)
        self.assertEqual((whole["tokens"], whole["complete"]), ({"input": 13}, True))
        # Attempts from before the trace may have used something as well.
        late = explain(attempt("a", bound(True), used("attempt", input=5), DONE))["used"]
        self.assertEqual((late["tokens"], late["complete"]), ({"input": 5}, False))

    def test_a_count_that_one_report_lacks_is_missing_in_the_result(self):
        rows = attempt("a", bound(), used(input=5), DONE) + attempt("b", bound(True), used(input=7, output=9), DONE, number=2)
        report = explain(rows)
        self.assertEqual(report["attempts"][1]["used"]["tokens"], {"input": 2})  # 9 may hold some of the first attempt
        self.assertEqual(report["used"]["tokens"], {"input": 7, "output": 9})
        apart = explain(attempt("a", bound(), used("attempt", input=5, output=1), DONE)
                        + attempt("b", bound(True), used("attempt", input=7), DONE, number=2))["used"]
        self.assertEqual((apart["tokens"], "output" in apart["missing"]), ({"input": 12}, True))

    def test_counts_that_cannot_be_added_stay_unknown(self):
        for second, reason in ((used(input=3), "the running count of its conversation fell (used)"),
                               (used("attempt", input=3), "its attempts count in two ways, so their sum is unknown (used)")):
            report = explain(attempt("a", bound(), used(input=5), DONE) + attempt("b", bound(True), second, DONE, number=2))
            self.assertEqual((report["used"]["tokens"], report["used"]["complete"], why(report)), ({}, False, [reason]))

    def test_a_sum_is_complete_only_after_a_confirmed_end(self):
        lost = ("TurnSettled", dict(outcome="unknown", basis="reconciled"))
        for events, complete in (((DONE,), True), ((), False), ((lost,), False)):
            for scope in ("conversation", "attempt"):
                total = explain(attempt("a", bound(), used(scope, input=5), *events))["used"]
                self.assertEqual((total["tokens"], total["complete"]), ({"input": 5}, complete))
        silent = explain(attempt("a", bound(), used(input=5), DONE) + attempt("b", bound(True), DONE, number=2))["used"]
        self.assertEqual((silent["tokens"], silent["complete"]), ({"input": 5}, False))
        # The trace may end before the launch was written down.
        self.assertFalse(explain(attempt("a", bound(), used(input=5), DONE) + attempt("b", number=2, launched=False))["used"]["complete"])
        for rows in ([], attempt("a", launched=False)):
            report = explain(rows)
            self.assertEqual(report["cost"], {"usd": None, "basis": None, "complete": False})
            self.assertEqual((report["used"]["tokens"], report["used"]["complete"]), ({}, False))

    def test_a_gap_without_a_known_attempt_leaves_the_sums_open(self):
        rows = attempt("a", bound(), used(input=5), DONE)
        _, cut = load('{"source": "agent-tu')
        other = attempt("b", number=2)
        for more, gaps in (([], cut), ([{**other[0], "version": 2}], []), (other[1:], [])):
            report = explain(rows + more, gaps=gaps)
            self.assertEqual((report["used"]["complete"], report["conversations"][0]["used"]["complete"]), (False, True))

    def test_a_count_from_an_attempt_that_named_no_conversation_is_kept(self):
        report = explain(attempt("a", used("attempt", input=5), DONE) + attempt("b", bound(), used(input=7), DONE, number=2))
        self.assertEqual(report["attempts"][0]["used"]["tokens"], {"input": 5})
        self.assertEqual((report["used"]["tokens"], report["used"]["complete"]), ({"input": 12}, False))
        apart = explain(attempt("a", used("attempt", input=5), DONE) + attempt("b", used("attempt", input=3), DONE, number=2))
        self.assertEqual((apart["used"]["tokens"], [c["conversation"] for c in apart["conversations"]], apart["gaps"]),
                         ({"input": 8}, [None, None], []))

    def test_a_running_count_of_an_unnamed_conversation_enters_no_sum(self):
        # The second count may hold the first one already.
        report = explain(attempt("a", used(input=10), DONE) + attempt("b", bound(True), used(input=15), DONE, number=2))
        self.assertEqual((report["attempts"][0]["used"]["tokens"], report["used"]["tokens"], report["used"]["complete"]),
                         ({}, {"input": 15}, False))
        self.assertEqual(why(report), ["a running count without a named conversation can't be placed (used)"])

    def test_a_count_that_falls_is_noticed_across_a_report_without_it(self):
        report = explain(attempt("a", bound(), used(output=10), DONE) + attempt("b", bound(True), used(input=7), DONE, number=2)
                         + attempt("c", bound(True), used(output=3), DONE, number=3))
        self.assertEqual((report["used"]["tokens"], report["used"]["complete"]), ({}, False))
        self.assertEqual(why(report), ["the running count of its conversation fell (used)"])

    def test_two_clients_may_use_the_same_names(self):
        rows = [row(client, "a", 0, "TurnReserved", turn="t", client=client, session="s", number=n, observes=ALL)
                for client, n in (("one", 1), ("two", 2))]
        report = explain([*rows, row("one", "a", 2, "TurnLaunched")])
        self.assertEqual([(gap["client"], gap["attempt"]) for gap in report["gaps"]], [("one", "a")])
        self.assertIn("\ngap · one attempt 1 event ", describe(report))

    def test_an_attempt_that_named_no_conversation_leaves_the_sum_open(self):
        known = attempt("a", bound(), used(input=5), DONE)
        self.assertTrue(explain(known)["used"]["complete"])
        self.assertFalse(explain(known + attempt("b", number=2))["used"]["complete"])
        # One that was sent into the conversation may have worked there.
        self.assertFalse(explain(known + attempt("b", number=2, resumes="c"))["used"]["complete"])
        later = attempt("d", bound(True), used(input=9), DONE, number=3)
        self.assertEqual(explain(known + attempt("b", number=2, resumes="c") + later)["attempts"][2]["used"]["covers"], ["b", "d"])
        unsent = attempt("b", ("TurnSettled", dict(outcome="not-started", basis="host")), number=2, resumes="c", launched=False)
        self.assertTrue(explain(known + unsent)["used"]["complete"])


class Endings(unittest.TestCase):
    def end(self, *events):
        report = explain(attempt("a", bound(), *events))
        return report["attempts"][0]["end"], report["attempts"][0]["outcome"], why(report)

    def test_only_a_settlement_ends_an_attempt(self):
        lost = ("TurnSettled", dict(outcome="unknown", basis="reconciled"))
        found = ("TurnSettled", dict(outcome="answered", basis="reconciled"))
        late = ("TurnProgressed", dict(messages=1))
        self.assertEqual(self.end(late, used(input=5)), ("open", None, []))
        self.assertEqual(self.end(("CancelRequested", {})), ("open", None, []))
        self.assertEqual(self.end(("CancelRequested", {}), DONE), ("confirmed", "answered", []))
        self.assertEqual(self.end(lost), ("missed", "unknown", []))
        self.assertEqual(self.end(lost, late), ("missed", "unknown", ["its attempt had ended"]))
        self.assertEqual(self.end(lost, found), ("confirmed", "answered", []))
        self.assertEqual(self.end(DONE, lost), ("confirmed", "answered", ["its attempt had ended"]))
        self.assertEqual(self.end(DONE, late), ("confirmed", "answered", ["its attempt had ended"]))

    def test_a_missing_event_is_noticed(self):
        rows = attempt("a", bound(), ("TurnProgressed", dict(messages=1)), used(input=5), DONE)
        report = explain(rows[:3] + rows[4:])
        self.assertEqual(why(report), ["events of its attempt are missing before it"])
        self.assertEqual((report["attempts"][0]["partial"], report["used"]["complete"]), (True, False))
        later = attempt("b", bound(True), used(input=9), DONE, number=2)  # its count holds what was lost
        self.assertTrue(explain(rows[:3] + rows[4:] + later)["used"]["complete"])
        self.assertEqual(set(why(explain(rows[1:]))), {"its attempt has no reservation here"})
        self.assertIn("it comes after a later event of its attempt", why(explain([*rows[:2], rows[3], rows[2]])))

    def test_the_end_of_a_call_belongs_to_its_start(self):
        def tool(kind, call, **more):
            return row("made-up", "a", more.pop("at"), kind, call=call, tool="t", **more)
        rows = attempt("a", bound())
        first = tool("ToolStarted", "1", at=3)
        start = identity(first["source"], first["key"])
        report = explain([*rows, first, tool("ToolStarted", "2", at=4),
                          tool("ToolEnded", "2", at=5, outcome="completed", start=start),
                          tool("ToolEnded", "1", at=6, outcome="failed", start=start),
                          tool("ToolEnded", "3", at=7, outcome="completed")])
        self.assertEqual([(t["call"], t["started"], t["outcome"]) for t in report["attempts"][0]["tools"]],
                         [("1", True, "failed"), ("2", True, None), ("3", False, "completed")])
        self.assertEqual(why(report), ["it doesn't belong to the open call of that name"])


class Strange(unittest.TestCase):
    def test_an_unusable_event_is_a_gap_that_repeats_nothing_of_it(self):
        good = attempt("a", bound())
        secret = "rm -rf made-up"
        last = row("made-up", "a", 3, "TurnProgressed", messages=1)
        for change, reason in (
                (dict(version=2), "version 2 needs another reader"), (dict(version=secret), "no version"),
                (dict(version=True), "no version"), (dict(kind=secret), "unknown kind"), (dict(kind=["a"]), "unknown kind"),
                (dict(data=secret), "no facts"), (dict(data=dict(attempt="a", messages=-1)), "missing or unusable: messages"),
                (dict(data=dict(attempt="a", messages=True)), "missing or unusable: messages"),
                (dict(data=dict(attempt="a", messages=1, **{secret: 1})), "facts that this kind doesn't have"),
                (dict(id=secret), "an ID that doesn't belong to it"), (dict(key="a/" + secret), "an ID that doesn't belong to it"),
                (dict(inputs=None), "an ID that doesn't belong to it"),
                (dict(inputs=[secret]), "it doesn't name the reservation of its attempt")):
            with self.subTest(change):
                report = explain([*good, {**last, **change}])
                self.assertEqual(why(report), [reason])
                self.assertNotIn(secret, json.dumps(report) + describe(report))
                self.assertEqual(report["attempts"][0]["messages"], 0)
        changed = {**good[2], "data": {**good[2]["data"], "conversation": "other"}}
        twice = explain([*good, changed])
        self.assertEqual((why(twice), twice["attempts"][0]["partial"]), (["another event has this ID"], True))
        self.assertEqual(why(explain([good[2], changed])), ["its attempt has no reservation here", "another event has this ID"])

    def test_a_launcher_cannot_build_an_unusable_event(self):
        for kind, position, facts in (("TurnLaunched", 0, {}), ("Strange", 1, {}), ("TurnProgressed", 1, dict(messages=1.5)),
                                      ("TurnProgressed", 1, dict(messages=1, command="ls")),
                                      ("TurnSettled", 1, dict(outcome="unknown", basis="host")),
                                      ("CostReported", 1, dict(scope="attempt", usd="-1", basis="client")),
                                      ("CostReported", 1, dict(scope="attempt", usd="NaN", basis="client"))):
            with self.subTest(kind), self.assertRaises(ValueError):
                row("made-up", "a", position, kind, **facts)

    def test_other_events_and_unreadable_lines(self):
        rows, gaps = load('{"source": "landing"}\n[1]\n\n{"source": "agent-tu')
        self.assertEqual([gap["line"] for gap in gaps], [2, 4])
        self.assertEqual((explain(rows)["attempts"], explain(rows)["gaps"], describe(explain(rows))), ([], [], "No events of agent turns."))


if __name__ == "__main__":
    unittest.main()
