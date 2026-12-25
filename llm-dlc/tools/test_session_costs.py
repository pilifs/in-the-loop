#!/usr/bin/env python3
"""Tests for session_costs.py: what a turn cost, with one meaning for every client.
Run: python3 llm-dlc/tools/test_session_costs.py
Every event and transcript here is made up, and nothing outside a temporary folder is read or written."""
from __future__ import annotations

import contextlib
import errno
import io
import itertools
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from factory.briefs import session_costs as costs, single_run
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

CLAUDE = "11111111-2222-4333-8444-555555555555"
CODEX = "66666666-7777-4888-8999-aaaaaaaaaaaa"


def result(total=None, session=CLAUDE, n=1, **more):
    """A result event as a client's turn ends with one: Claude Code's carries the session's running total."""
    return {"type": "result", "subtype": "success", "session_id": session, "uuid": f"made-up-{n}", "num_turns": 3,
            "duration_ms": 1000 * n, "total_cost_usd": total, **more}


def codex(own, n=1):
    """The Codex binding's: the turn's own cost, priced from the thread's log."""
    return {"type": "result", "subtype": "success", "session_id": CODEX, "client": "codex", "attempt": f"attempts/{n:03d}.jsonl",
            "num_turns": 9, "duration_ms": 1000 * n, "total_cost_usd": own}


def says(*texts):
    return {"type": "assistant", "message": {"content": [{"type": "text", "text": text} for text in texts]}}


def call(name):
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": name, "name": "Agent", "input": {}}]}}


def back(name):
    return {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": name, "content": "ok"}]}}


class WhatATurnCost(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "checkout"
        self.root.mkdir()
        env = mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.root.parent / "claude")})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("AGENT_CLIENT_STATE", None)

    def run_dir(self, name):
        return self.root / "llm-dlc/loop-summaries" / f"single-{name}"

    def transcript(self, *lines):
        path = costs.transcript(self.root, CLAUDE)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(line, separators=(",", ":")) + "\n" for line in lines))
        return path

    def test_a_continued_claude_session_is_charged_the_rise_and_never_what_earlier_runs_spent(self):
        """The figures of session 2dca147d on 2026-12-03: an earlier run ended at $408.83, the next run's turns read
        $494.04, $500.46 and $514.33, and that run's own share was about $105, not $514 and not their sum."""
        earlier, later = self.run_dir("earlier"), self.run_dir("later")
        first = costs.account(self.root, result(380.03, n=1), run_dir=earlier, fresh=True, kind="cycle", cycle=1)
        self.assertEqual((first["turnUsd"], first["sessionUsd"], first["basis"]), (380.03, 380.03, "new-session"))
        costs.account(self.root, result(408.83, n=2), run_dir=earlier, kind="summary")
        rows = [costs.account(self.root, result(total, n=n), run_dir=later, kind="cycle", cycle=n - 2)
                for n, total in ((3, 494.04), (4, 500.46), (5, 514.33))]
        self.assertEqual([(r["turnUsd"], r["sessionUsd"], r["basis"]) for r in rows],
                         [(85.21, 494.04, "ledger"), (6.42, 500.46, "ledger"), (13.87, 514.33, "ledger")])
        spent = costs.spent(later)
        self.assertEqual((spent["turns"], spent["unknownTurns"], spent["usd"], spent["cents"]), (3, 0, 105.5, 10550))
        self.assertEqual(spent["sessions"], {CLAUDE: 514.33})
        self.assertEqual(costs.spent(earlier)["usd"], 408.83)
        self.assertEqual(costs.said(rows[0]), "$85.21 this turn, session $494.04 cumulative")

    def test_a_session_this_ledger_never_saw_is_counted_from_the_cost_state_its_transcript_held_as_the_turn_began(self):
        self.transcript({"type": "user", "timestamp": "2026-12-03T14:00:00Z"},
                        {"type": "cost-state", "totalCostUSD": 406.81}, {"type": "cost-state", "totalCostUSD": 408.83})
        seen = costs.before(self.root, CLAUDE, "claude")
        self.assertEqual((seen["stateUsd"], seen["fresh"]), (408.83, False))
        # the turn writes its own state as it ends: nothing of the turn itself is in what was seen before it
        with open(costs.transcript(self.root, CLAUDE), "a") as f:
            f.write(json.dumps({"type": "cost-state", "totalCostUSD": 494.04}, separators=(",", ":")) + "\n")
        row = costs.account(self.root, result(494.04), seen=seen, kind="cycle", cycle=1)
        self.assertEqual((row["turnUsd"], row["sessionUsd"], row["basis"]), (85.21, 494.04, "cost-state"))
        self.assertIn("counted from the session's last recorded cost state", costs.said(row))
        # a later turn the watcher reads from the turn's file, nobody having looked before it: the ledger has the total
        self.assertEqual(costs.account(self.root, result(500.46, n=2))["turnUsd"], 6.42)

    def test_turns_taken_in_the_session_outside_any_loop_are_not_the_next_turns_cost(self):
        costs.account(self.root, result(10.0, n=1), fresh=True)
        self.transcript({"type": "cost-state", "totalCostUSD": 10.0}, {"type": "cost-state", "totalCostUSD": 25.0})
        row = costs.account(self.root, result(26.5, n=2), seen=costs.before(self.root, CLAUDE, "claude"))
        self.assertEqual((row["turnUsd"], row["sessionUsd"], row["basis"], row["outsideUsd"]), (1.5, 26.5, "cost-state", 15.0))

    def test_a_resumed_session_with_no_earlier_total_on_record_says_so_and_the_turn_after_it_is_known(self):
        self.transcript({"type": "user", "timestamp": "2026-12-03T14:00:00Z"})
        seen = costs.before(self.root, CLAUDE, "claude")
        self.assertFalse(seen["fresh"])
        row = costs.account(self.root, result(211.0), seen=seen, run_dir=self.run_dir("r"))
        self.assertEqual((row["turnUsd"], row["sessionUsd"], row["basis"]), (None, 211.0, "no-earlier-total"))
        self.assertEqual(costs.said(row), "this turn's cost unknown, session $211.00 cumulative (no earlier total of this session is on record)")
        self.assertEqual(costs.account(self.root, result(213.5, n=2), run_dir=self.run_dir("r"))["turnUsd"], 2.5)
        self.assertEqual({k: costs.spent(self.run_dir("r"))[k] for k in ("turns", "unknownTurns", "usd")},
                         {"turns": 2, "unknownTurns": 1, "usd": 2.5})

    def test_a_new_session_is_seen_to_be_new_and_its_first_turn_costs_its_total(self):
        seen = costs.before(self.root, CLAUDE, "claude")
        self.assertTrue(seen["fresh"], "no transcript and no row")
        row = costs.account(self.root, result(12.5), seen=seen)
        self.assertEqual((row["turnUsd"], row["sessionUsd"], row["basis"]), (12.5, 12.5, "new-session"))

    def test_every_codex_turn_costs_what_it_reports_and_the_session_total_is_their_sum(self):
        """verification-intake-fast-follow-10's lines read $75.81, $0.61 and $17.66: each is a turn's own cost. Read
        as running totals, as Claude Code's are, the second and third came out as nought."""
        rows = [costs.account(self.root, codex(own, n), run_dir=self.run_dir("intake"), kind="cycle", cycle=n)
                for n, own in enumerate((75.81, 0.61, 17.66), 1)]
        self.assertEqual([(r["turnUsd"], r["sessionUsd"], r["basis"]) for r in rows],
                         [(75.81, 75.81, "client-turn"), (0.61, 76.42, "client-turn"), (17.66, 94.08, "client-turn")])
        self.assertEqual(costs.spent(self.run_dir("intake"))["usd"], 94.08)
        self.assertEqual(costs.said(rows[1]), "$0.61 this turn, session $76.42 cumulative")

    def test_a_client_that_names_the_turns_own_cost_is_taken_at_its_word(self):
        row = costs.account(self.root, result(999.0, turn_cost_usd=1.25), fresh=True)
        self.assertEqual((row["turnUsd"], row["sessionUsd"], row["basis"]), (1.25, 1.25, "client-turn"))

    def test_the_same_event_is_one_row_whoever_reads_it_and_two_results_with_one_total_cost_once(self):
        run = self.run_dir("twice")
        first = costs.account(self.root, result(4.0), run_dir=run, fresh=True, kind="cycle", cycle=1)
        again = costs.account(self.root, result(4.0), run_dir=run, kind="cycle", cycle=1)  # the watcher, from the turn's file
        self.assertEqual((again["key"], again["turnUsd"]), (first["key"], 4.0))
        self.assertEqual(len(costs.rows_of(costs.journal_path(run))), 1)
        self.assertEqual(len(costs.rows_of(costs.ledger_path(self.root, CLAUDE))), 1)
        # A second result of the same turn, with the same total (seen in loop.log on 2026-12-02 and 12-03): nothing more.
        second = costs.account(self.root, result(4.0, n=2), run_dir=run, kind="cycle", cycle=1)
        self.assertEqual((second["turnUsd"], second["sessionUsd"]), (0.0, 4.0))
        self.assertEqual(costs.spent(run)["usd"], 4.0)

    def test_a_line_that_was_cut_off_costs_no_other_turn_its_row(self):
        """What a crash leaves of a row stays as it is, and the next turn's row is on record at once, in both files."""
        left = {"a cut-off row": lambda data: data + b'{"schema": "turn-cost/v1", "turnUsd": 1',
                "a whole row without its line break": lambda data: data.removesuffix(b"\n"), "a clean end": bytes}
        for n, (what, where) in enumerate(itertools.product(left, ("ledger", "journal", "both"))):
            session, run = f"{n:08d}-2222-4333-8444-555555555555", self.run_dir(f"run-{n}")
            files = {"ledger": costs.ledger_path(self.root, session), "journal": costs.journal_path(run)}
            turn = lambda i, total: costs.account(self.root, result(total, session, i), run_dir=run, fresh=i == 1)["turnUsd"]
            rows = lambda: [[row["turnUsd"] for row in costs.rows_of(path)] for path in files.values()]
            for path in files.values():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()  # an empty file has no row, and no line to end
            with self.subTest(what, where=where):
                self.assertEqual(turn(1, 1.0), 1.0)
                for file, path in files.items():
                    if where in (file, "both"):
                        path.write_bytes(left[what](path.read_bytes()))
                before = [path.read_bytes() for path in files.values()]
                self.assertEqual((turn(2, 3.0), rows(), costs.spent(run)["usd"]), (2.0, [[1.0, 2.0]] * 2, 3.0))
                self.assertTrue(all(path.read_bytes().startswith(old) for path, old in zip(files.values(), before)))
                self.assertEqual((turn(1, 1.0), turn(2, 3.0), rows()), (1.0, 2.0, [[1.0, 2.0]] * 2), "each is on record already")
                self.assertEqual((turn(3, 6.0), costs.spent(run)["usd"]), (3.0, 6.0), "counted from the turn before it")
                self.assertFalse(any(b"\n\n" in path.read_bytes() for path in files.values()), "a clean end needs no line break")

    def test_unknown_stays_unknown_and_is_counted_as_a_turn(self):
        run = self.run_dir("quiet")
        costs.account(self.root, codex(2.0, 1), run_dir=run)
        none = costs.account(self.root, codex(None, 2), run_dir=run)
        self.assertEqual((none["turnUsd"], none["sessionUsd"], none["basis"]), (None, 2.0, "no-cost"))
        lost = costs.missing(self.root, CODEX, "codex", run_dir=run, kind="cycle", cycle=3)
        self.assertEqual((lost["turnUsd"], lost["basis"]), (None, "no-result"))
        self.assertEqual({k: costs.spent(run)[k] for k in ("turns", "unknownTurns", "usd", "cents")},
                         {"turns": 3, "unknownTurns": 2, "usd": 2.0, "cents": 200})
        self.assertIsNone(costs.spent(self.run_dir("never-started")), "no turn on record is not a cost of nought")

    def test_a_count_that_fell_is_a_new_count_and_the_session_total_goes_on(self):
        costs.account(self.root, result(50.0, n=1), fresh=True)
        row = costs.account(self.root, result(3.0, n=2))
        self.assertEqual((row["turnUsd"], row["sessionUsd"], row["basis"]), (3.0, 53.0, "counter-restarted"))
        after = costs.account(self.root, result(4.5, n=3))
        self.assertEqual((after["turnUsd"], after["sessionUsd"], after["basis"]), (1.5, 54.5, "ledger"))

    def test_a_runs_total_is_that_of_the_turns_shown_with_it_even_if_a_turn_ends_meanwhile(self):
        run = self.run_dir("goes-on")
        costs.account(self.root, codex(1.0, 1), run_dir=run)
        one = costs.rows_of(costs.journal_path(run))
        costs.account(self.root, codex(2.0, 2), run_dir=run)
        two = costs.rows_of(costs.journal_path(run))

        def shown(*flags, journal):
            with mock.patch.object(costs, "rows_of", side_effect=journal) as read, redirect_stdout(io.StringIO()) as out:
                self.assertEqual(costs.main(["run", str(run), *flags]), 0)
            read.assert_called_once()
            return out.getvalue()
        for now, usd in ((one, 1.0), (two, 3.0)):  # the next call sees the second turn, in both
            with self.subTest(turns=len(now)):
                doc = json.loads(shown("--json", journal=[now, two]))
                self.assertEqual((doc["turns"], doc["spent"]["turns"], doc["spent"]["usd"]), (now, len(now), usd))
                *turns, total = shown(journal=[now, two]).splitlines()
                self.assertEqual(len(turns), len(now))
                self.assertTrue(total.startswith(f"{len(now)} turn(s), ${usd:.2f} for"), total)

    def test_cents_are_whole_and_never_a_float_away_from_the_dollars(self):
        self.assertEqual([costs.cents(v) for v in (0.07, 5.0, 75.81, 0.001, 0.0)], [7, 500, 7581, 1, 0])


class TheEndOfATurn(unittest.TestCase):
    """What a finished turn's stream says of its end, however its texts and its last line look."""

    def end(self, *events, line_end="\n", tail=b""):
        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "turn"
        path.write_bytes(line_end.join([*(json.dumps(e, ensure_ascii=False) for e in events), ""]).encode() + tail)
        results, closing = costs.turn_end(path)
        self.assertEqual((single_run.last_result(path), single_run.closing_message(path), costs.results_of(path)),
                         (results[-1] if results else None, closing, results), "each reader on its own says the same")
        self.assertEqual(costs.main(["closed", str(path)]), 0 if closing else 1)
        return results, closing

    def test_every_whole_event_counts(self):
        cut = '{"type": "result", "result": "caf\u00e9'.encode()[:-1]  # in the middle of a character
        for mark, line_end, tail in itertools.product(("", "\u2028", "\u2029", "\u0085"), ("\n", "\r\n"), (b"", cut)):
            with self.subTest(mark=mark, line_end=line_end, tail=tail):
                done = result(1.0, result=f"All{mark}done.")
                self.assertEqual(self.end(says(f"All{mark}done."), done, line_end=line_end, tail=tail), ([done], f"All{mark}done."))
        last = result(2.0, n=2)
        self.assertEqual(self.end(done, tail=json.dumps(last).replace(", ", ",\r").encode())[0], [done, last], "in order, and only \\n ends one")

    def test_only_the_turns_own_agent_closes_it(self):
        """The loop decides by it whether a late client error costs the cycle, and the watcher reports the message."""
        a, b, done, child = call("a"), call("b"), says("Done."), {**says("Child finished."), "parent_tool_use_id": "b"}
        error = says("API error: at capacity")
        clients = [says("(the client reports: at capacity)"), {**error, "isApiErrorMessage": True}, {**error, "error": "server_error"},
                   {**error, "message": {**error["message"], "model": "<synthetic>"}}]
        both = {"type": "assistant", "message": {"content": [*says("I look.")["message"]["content"], *a["message"]["content"]]}}
        for closing, *events in (
                (None, b, child),
                ("Done.", b, child, back("b"), done, child, {**back("c"), "parent_tool_use_id": "b"}),
                (None, a, b, back("a"), done, {**child, "client": "codex"}),
                ("Done.", a, b, back("a"), child, back("b"), done),
                (None, both), (None, both, back("a")), ("Done.", both, back("a"), done),
                (None, {**both, "message": {"content": both["message"]["content"][::-1]}}),
                ("Done.\nReally.", a, back("a"), says("Done.", " ", "Really."), *clients),
                (None, says("I start."), a, back("a"), *clients), (None, *clients), (None,),
                ("API error: at capacity", error),  # an agent may write of errors
                (None, done, says(" ")), (None, done, {**says("[Request interrupted by user]"), "type": "user"}),
                (None, {"type": "assistant", "message": {"content": [*done["message"]["content"], {"type": "thinking", "thinking": "Or not?"}]}}),
                *((None, done, {"type": "assistant", "message": odd}) for odd in (None, "text", {"content": "text"}, {"content": [None, {"type": "text"}]})),
                ("Done.", {"type": "system", "subtype": "init", "client": "codex"}, a, done)):  # Codex's answers aren't in its stream
            with self.subTest(events=events):
                self.assertEqual(self.end(*events, result(1.0))[1], closing)

    @cost("tool")
    def test_the_loop_asks_the_same_reader(self):
        script = (Path(costs.__file__).parents[2] / "llm-dlc/tools/feature-loop.sh").read_text()
        asks = re.search(r"^turn_closed\(\) \{\n.*?^\}\n", script, re.M | re.S)[0]
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name, events in (("open", [call("a"), {**says("Child finished."), "parent_tool_use_id": "a"}]), ("closed", [call("a"), back("a"), says("Done.")])):
            (folder / name).write_text("".join(json.dumps(e) + "\n" for e in events))
        both = subprocess.run(["bash", "-c", asks + 'turn_closed "$1" & turn_closed "$2"; echo $?; wait $!; echo $?', "loop", folder / "open", folder / "closed"],
                              cwd=Path(costs.__file__).parents[2], capture_output=True, text=True)
        self.assertEqual((both.stdout.split(), both.stderr), (["0", "1"], ""))

    def test_a_file_that_cannot_be_read_to_its_end_says_nothing(self):
        def halfway(*_, **__):
            def lines():
                yield json.dumps(result(1.0))
                raise OSError(errno.EIO, "Input/output error")
            return contextlib.nullcontext(lines())
        with mock.patch.object(costs, "open", halfway, create=True):
            self.assertEqual(costs.turn_end("turn"), ([], None))
        self.assertEqual((costs.turn_end(None), costs.turn_end("/no/such/file")), (([], None), ([], None)))


class TheLinesOfALoopLog(unittest.TestCase):
    OLD_CLAUDE = ("[2026-12-03 15:52:18] turn done: success, 212 steps, 59.5 min, $494.04\n"
                  "[2026-12-03 16:17:47] turn done: success, 43 steps, 18.1 min, $500.46\n"
                  "[2026-12-03 16:17:50] cycle 2: the instruction is 120 characters\n"
                  "[2026-12-03 17:00:57] turn done: success, 7 steps, 1.6 min, $514.33\n")
    OLD_CODEX = ("[2026-12-03 13:47:45] turn done: success, 390 steps, 127.6 min, $75.81\n"
                 "[2026-12-03 13:50:57] turn done: success, 0 steps, 1.9 min, $0.61\n"
                 "[2026-12-03 14:26:45] turn done: success, 191 steps, 35.8 min, $17.66\n")

    def test_a_new_line_gives_both_figures_and_an_old_one_says_what_its_figure_is(self):
        new = costs.read_line("[2026-12-04 10:00:00] turn done: success, 4 steps, 1.0 min, $1.25 this turn, session $40.00")
        self.assertEqual(new, {"turnUsd": 1.25, "sessionUsd": 40.0, "meaning": "turn and session"})
        unknown = costs.read_line("[t] turn done: success, 4 steps, 1.0 min, this turn's cost unknown, session $211.00 (no earlier total of this session is on record)")
        self.assertEqual((unknown["turnUsd"], unknown["sessionUsd"]), (None, 211.0))
        for expected in (new, unknown):
            line = "turn done: success, 4 steps, 1.0 min, " + costs.said(expected)
            self.assertEqual(costs.read_line(line), expected)
        old = "[2026-12-03 15:52:18] turn done: success, 212 steps, 59.5 min, $494.04"
        self.assertEqual(costs.read_line(old, "claude")["meaning"], "session-total")
        self.assertEqual((costs.read_line(old, "codex")["meaning"], costs.read_line(old, "codex")["turnUsd"]), ("turn", 494.04))
        self.assertEqual((costs.read_line(old)["meaning"], costs.read_line(old)["turnUsd"]), ("unknown", None))
        self.assertIsNone(costs.read_line("[t] cycle 2: codex exited with status 1"))
        none = costs.read_line("[t] turn done: success, 2 steps, 0.1 min, cost unknown (codex: 10 tokens in, 2 out)")
        self.assertEqual(none["meaning"], "no cost reported")

    def test_old_claude_lines_are_running_totals_and_old_codex_lines_are_turns(self):
        claude = costs.read_log(self.OLD_CLAUDE, "claude")
        self.assertEqual([t["turnUsd"] for t in claude["turns"]], [None, 6.42, 13.87], "the first line's turn began before the log")
        self.assertEqual((claude["usd"], claude["unknownTurns"]), (20.29, 1))
        self.assertEqual(costs.read_log(self.OLD_CLAUDE, "claude", new_session=True)["usd"], 514.33)
        self.assertEqual(costs.read_log(self.OLD_CODEX, "codex")["usd"], 94.08)

    def test_with_no_client_an_old_log_is_not_added_up(self):
        doc = costs.read_log(self.OLD_CODEX)
        self.assertIsNone(doc["usd"])
        self.assertIn("no word of what it means", doc["problem"])
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "loop.log"
            log.write_text(self.OLD_CLAUDE)
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(costs.main(["log", str(log)]), 2)
            self.assertIn("nothing is added up", err.getvalue())
            # Both continuing a session and copying it carried the earlier total into the first line.
            for watch, total, unknown in (({"continued": True}, 20.29, 1),
                                          ({"continued": False, "fork": CLAUDE}, 20.29, 1),
                                          ({"continued": False, "fork": None}, 514.33, 0)):
                with self.subTest(watch=watch):
                    (Path(tmp) / "watch.json").write_text(json.dumps({"client": "claude", **watch}))
                    with redirect_stdout(io.StringIO()) as out:
                        self.assertEqual(costs.main(["log", str(log), "--json"]), 0)
                    doc = json.loads(out.getvalue())
                    self.assertEqual((doc["usd"], doc["client"], doc["unknownTurns"]), (total, "claude", unknown))


if __name__ == "__main__":
    unittest.main()
