#!/usr/bin/env python3
"""Tests for the record of which session worked which brief (session_record.py; `brief_queue.py report NAME`,
`report --session ID`, `report --sessions`).
Run: python3 llm-dlc/tools/test_session_record.py
In process, on test_queue_kinds.py's made-up checkout: the run tool is a stand-in that writes a run's record and
starts nothing, no model is called, and nothing touches this repository, ~/.claude or ~/.cache."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from factory.briefs import brief_queue
from factory.briefs import session_record
from factory.briefs import single_run
from test_queue_kinds import World

PRIMARY = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"  # the product kind's session, as `previous` means it


class WhichSessionWorkedWhichBrief(World):
    def setUp(self):
        super().setUp()
        self.clock = 0

        def run_tool(root, command, run, *args):
            args = [str(a) for a in args]
            self.started.append((command, run, args))
            record = single_run.Run(root, run)
            if command == "land":
                record.update(landed="commit-1")
                return {"commit": "commit-1"}
            given = lambda flag: args[args.index(flag) + 1] if flag in args else None
            session, began = given("--session") or f"{len(self.started):08x}-0000-4000-8000-000000000000", self.tick()
            record.update(name=run, session=session, client=given("--client"), model=given("--model"), effort=given("--effort"),
                          workspace=given("--workspace"), continued=bool(given("--session")), queue=json.loads(given("--queue-record")),
                          legs=[{"started": began, "first": "the prompt"}], loop={"pid": os.getpid(), "started": began})
            return {"session": session, "model": given("--model")}

        for p in (mock.patch.object(brief_queue, "run_tool", run_tool),
                  mock.patch.object(brief_queue, "checkpoint", lambda root: {"checkpoint": "a stand-in"}),
                  mock.patch.object(brief_queue, "cleanup", lambda root: {"cleared": 0}),
                  mock.patch.object(brief_queue, "line", lambda root: "the-line-then"),
                  mock.patch.object(brief_queue, "conflict_refusal", lambda root, command: None)):
            p.start()
            self.addCleanup(p.stop)

    def tick(self) -> str:
        self.clock += 1
        return f"2026-12-05T00:{self.clock:02}:00Z"

    def end(self, run: str, status: int = 0) -> None:
        record, at = single_run.Run(self.root, run), self.tick()
        data = record.read()
        record.update(loop={**data["loop"], "ended": at, "status": status},
                      legs=[*data["legs"][:-1], {**data["legs"][-1], "ended": at, "status": status}])

    def test_the_record_answers_both_directions_over_a_restart_and_a_new_session(self):
        code, _, err = self.queue("defaults", "--last-session", PRIMARY, "--last-session-client", "claude", "--kind", "product")
        self.assertEqual(code, 0, err)
        first = self.add("tool-brief.md", "kind=product", "review=none")["name"]
        second = self.add("other-brief.md", "kind=product", "review=none", "session=new")["name"]
        brief_queue.cmd_next(self.root, False)
        # The first run's turn fails (an expired login, say) and the run is started again by hand: a second leg.
        self.end(first, status=1)
        record = single_run.Run(self.root, first)
        report = self.root / "leg-1.md"
        report.write_text("# Feature loop\n\n- cycle 1, 2026-12-05 00:03:00, `abc`: A commit\n\nStopped 2026-12-05 00:04:00: the turn of cycle 2 did not end well: "
                          "Failed to authenticate: this login reached its time limit.\n")
        legs = record.read()["legs"]
        legs[0]["record"] = str(report)
        record.update(legs=[*legs, {"started": self.tick(), "first": "the continue message"}], loop={"pid": os.getpid(), "started": "later"})
        code, out, err = self.queue("report", first, "--json")
        self.assertEqual((code, out["sessions"]), (0, [PRIMARY]), err)
        self.assertEqual([(r["leg"], r["legs"], r["status"], r["cycles"], r["first"], r["basis"]) for r in out["worked"]],
                         [(1, 2, 1, 1, "the prompt", "the sessions record"), (2, 2, None, None, "the continue message", "the sessions record")])
        self.assertIn("Failed to authenticate", out["worked"][0]["how"])
        text = self.queue("report", first)[1]
        self.assertIn(f"{first}: 1 session(s) worked it, in 2 run leg(s), in this order", text)
        self.assertIn("leg 2 of 2 (the continue message)", text)
        self.end(first)
        brief_queue.cmd_next(self.root, True)
        began = single_run.Run(self.root, second).read()["session"]
        code, out, _ = self.queue("report", "--session", began[:8], "--json")
        (session,) = out["sessions"]
        self.assertEqual((session["session"], session["primary"], session["briefs"]), (began, True, [second]))
        code, out, _ = self.queue("report", "--sessions", "--json")
        self.assertEqual([(s["session"], s["primary"], s["briefs"]) for s in out["sessions"]], [(PRIMARY, False, [first]), (began, True, [second])])
        self.assertIn("not the one `previous` continues", self.queue("report", "--session", PRIMARY[:8])[1])
        later = self.queue("report", "--sessions", "--since", "2030-01-01", "--json")[1]["sessions"]
        self.assertEqual([(r["run"], r["leg"], r["ended"]) for s in later for r in s["worked"]], [(second, 1, None)], "only what is still going")
        self.assertIn("no brief never-queued", self.queue("report", "never-queued")[2])
        self.assertIn("one of them", self.queue("report", first, "--sessions")[2])

    def test_runs_from_before_the_record_are_reconstructed_and_what_no_record_holds_is_said(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        records = {
            "old": {"session": "s-old", "client": "claude", "model": "m", "effort": "high", "workspace": "w", "fork": None, "continued": True,
                    "legs": [{"started": "2026-12-01T10:00:00Z", "ended": "2026-12-01T11:00:00Z", "status": 0, "first": "the prompt"}]},
            "old-setup": {"session": "s-setup", "client": "claude", "legs": [{"started": "2026-12-01T09:00:00Z", "ended": "2026-12-01T09:30:00Z", "status": 0}]},
            "by-hand": {"session": "s-old", "client": "claude", "fork": "s-root", "legs": [{"started": "2026-12-02T08:00:00Z"}]},
        }
        data = {"entries": [{"name": "old", "state": "done", "runs": {"setup": "old-setup", "domain": "old"}}], "deadLetter": []}
        log = [{"time": "2026-11-30T10:00:00Z", "action": "start", "name": "gone", "run": "gone", "session": "s-gone"},
               {"time": "2026-12-01T12:00:00Z", "action": "set", "name": "old", "settings": {"run": "old-second"}}]
        rows = session_record.worked(root, data, log, lambda run: records.get(run, {}), every_run=list(records))
        by_run = {(r["run"], r["leg"]): r for r in rows}
        self.assertEqual(sorted(r["run"] for r in rows), ["by-hand", "gone", "old", "old-second", "old-setup"])
        self.assertEqual((by_run["old", 1]["entry"], by_run["old", 1]["phase"], by_run["old", 1]["basis"], by_run["old", 1]["cycles"]), ("old", "domain", "reconstructed", None))
        self.assertEqual((by_run["old-setup", 1]["phase"], by_run["old-setup", 1]["session"]), ("setup", "s-setup"))
        gone = by_run["gone", None]
        self.assertEqual((gone["session"], gone["started"], gone["legs"]), ("s-gone", "2026-11-30T10:00:00Z", 0))
        self.assertIn("only what the queue's log says of its start", gone["unknown"])
        self.assertEqual((by_run["old-second", None]["entry"], by_run["old-second", None]["unknown"]), ("old", "the run has no leg on record"))
        hand = by_run["by-hand", 1]
        self.assertEqual((hand["entry"], hand["forkOf"], hand["ended"]), (None, "s-root", None))
        self.assertIn("no entry of the queue names it", hand["namedBy"])
        self.assertEqual(sorted(r["run"] for r in rows if r["entry"] == "old"), ["old", "old-second", "old-setup"])
        told = session_record.sessions(session_record.of_session(rows, "s-old"), data, {"the last session of claude": "s-old"})
        self.assertEqual((told[0]["briefs"], told[0]["primary"], told[0]["primaryBy"], told[0]["basis"], len(told[0]["worked"])),
                         (["old"], True, ["the last session of claude"], "reconstructed", 2))
        self.assertIn("(no queue entry names this run)", session_record.session_text(told[0]))
        self.assertEqual([r["run"] for r in session_record.since(rows, "2026-12-02")], ["by-hand"])

    def test_the_report_on_one_brief_opens_its_own_runs_and_leaves_nothing_out(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        entry = lambda name, state="done", **runs: {"name": name, "state": state, "source": "b.md", "copy": "b.md", "runs": runs, "done": [], "settings": {}}
        data = {"defaults": {}, "deadLetter": [], "entries": [
            entry("a", setup="a-setup", domain="a"), entry("b", domain="shared"), entry("c", domain="shared"),  # the later entry has the run
            entry("gone", "removed", domain="gone"), entry("lost", "domain", domain="lost")]}
        log = [{"time": "2026-12-01T01:00:00Z", "action": "start", "name": "b", "run": "only-log", "session": "s-log"},
               {"time": "2026-12-01T02:00:00Z", "action": "start", "name": "c", "run": "a", "session": "s-other"}]  # the entry's word stands
        (root / brief_queue.QUEUE).parent.mkdir(parents=True)
        (root / brief_queue.QUEUE).write_text(json.dumps(data))
        for name, legs in {"a": 2, "a-setup": 1, "shared": 1, "gone": 1, "by-hand": 1}.items():
            run = single_run.Run(root, name)
            run.dir.mkdir(parents=True)
            (run.dir / "watch.json").write_text(json.dumps({"session": f"s-{name}", "legs": [
                {"started": f"2026-12-0{n + 2}T00:00:00Z", "ended": f"2026-12-0{n + 2}T01:00:00Z"} for n in range(legs)]}))
        opened, read = [], single_run.Run.read
        with mock.patch.object(brief_queue.queue_state, "journal_rows", lambda root: log), \
                mock.patch.object(single_run.Run, "read", lambda run: (opened.append(run.name), read(run))[1]):
            for when in (None, "2026-12-03"):
                every = [row for s in brief_queue.cmd_sessions(root, since=when)["sessions"] for row in s["worked"]]
                self.assertIn("by-hand", opened)
                for name, runs in {"a": ["a", "a-setup"], "b": ["only-log"], "c": ["shared"], "gone": ["gone"], "lost": ["lost"]}.items():
                    opened.clear()
                    found = brief_queue.cmd_sessions(root, brief=name, since=when)["worked"]
                    self.assertEqual(sorted(opened), runs)
                    key = lambda row: (row["run"], row["leg"] or 0)
                    self.assertEqual(sorted([r for r in found if r["session"]], key=key), sorted([r for r in every if r["entry"] == name], key=key))
            opened.clear()
            self.assertEqual([r["unknown"] for r in brief_queue.cmd_sessions(root, brief="lost")["worked"]], ["the run has no leg on record"])
            self.assertRaisesRegex(brief_queue.Problem, "no brief by-hand", brief_queue.cmd_sessions, root, brief="by-hand")


if __name__ == "__main__":
    unittest.main()
