#!/usr/bin/env python3
"""Tests for several agents of one kind (brief_queue.py, FORKING_CLIENTS; switched off: no kind of the real file has
a count) and for the record of which session worked which brief (session_record.py; `brief_queue.py report NAME`,
`report --session ID`, `report --sessions`).
Run: python3 llm-dlc/tools/test_queue_agents.py
In process, on test_queue_kinds.py's made-up checkout: the run tool is a stand-in that writes a run's record and
starts nothing, no model is called, and nothing touches this repository, ~/.claude or ~/.cache."""
from __future__ import annotations

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import brief_queue
import session_record
import single_run
from test_queue_kinds import KINDS, World

PRIMARY = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"  # the product kind's session, as `previous` means it
TWO = copy.deepcopy(KINDS)
TWO["kinds"]["product"]["agents"] = 2


class Agents(World):
    """The kinds tests' world, with runs that have records: a started run is under way until the test ends it."""
    kinds = TWO

    def setUp(self):
        super().setUp()
        self.landed, self.clock = [], 0
        for name, title in (("more-brief.md", "Make the tool list more"), ("fourth-brief.md", "Make the tool quieter")):
            (self.briefs / name).write_text(f"# {title}\n\nAnd say so.\n")

        def run_tool(root, command, run, *args):
            args = [str(a) for a in args]
            self.started.append((command, run, args))
            record = single_run.Run(root, run)
            if command == "land":
                self.landed.append(run)
                record.update(landed=f"commit-{len(self.landed)}")
                return {"commit": f"commit-{len(self.landed)}"}
            given = lambda flag: args[args.index(flag) + 1] if flag in args else None
            session = given("--session") or f"{len(self.started):08x}-0000-4000-8000-000000000000"
            began = self.tick()
            record.update(name=run, session=session, fork=given("--fork"), client=given("--client"), model=given("--model"),
                          effort=given("--effort"), workspace=given("--workspace"), continued=bool(given("--session")),
                          queue=json.loads(given("--queue-record")), legs=[{"started": began, "first": "the prompt"}],
                          loop={"pid": os.getpid(), "started": began})
            return {"session": session, "model": given("--model")}

        for p in (mock.patch.object(brief_queue, "run_tool", run_tool),
                  mock.patch.object(brief_queue, "checkpoint", lambda root: {"checkpoint": "a stand-in"}),
                  mock.patch.object(brief_queue, "cleanup", lambda root: {"cleared": 0}),
                  mock.patch.object(brief_queue, "line", lambda root: "the-line-then"),
                  mock.patch.object(brief_queue, "conflict_refusal", lambda root, command: None),
                  mock.patch.object(session_record, "fork_point", lambda root, parent, at, line, projects=None:
                                    {"time": at, "line": line, "parentTranscript": {"bytes": 4096, "lines": 12}})):
            p.start()
            self.addCleanup(p.stop)

    def tick(self) -> str:
        self.clock += 1
        return f"2026-12-05T00:{self.clock:02}:00Z"

    def end(self, run: str, status: int = 0) -> None:
        record = single_run.Run(self.root, run)
        data, at = record.read(), self.tick()
        record.update(loop={**data["loop"], "ended": at, "status": status}, legs=[*data["legs"][:-1], {**data["legs"][-1], "ended": at, "status": status}])

    def product(self, brief: str, *more) -> str:
        return self.add(brief, "kind=product", *more)["name"]

    def previous_is(self, session: str = PRIMARY) -> None:
        code, _, err = self.queue("defaults", "--last-session", session, "--last-session-client", "claude", "--kind", "product")
        self.assertEqual(code, 0, err)

    def starts(self) -> list[tuple[str, dict]]:
        return [(run, {flag: self.given(args, flag)[0] for flag in ("--session", "--fork", "--workspace", "--client")})
                for command, run, args in self.started if command == "start"]

    def data(self) -> dict:
        return brief_queue.read(self.root)


class TwoBriefsOfAKindAtOnce(Agents):
    def test_two_briefs_start_at_once_and_the_second_runs_in_a_fork_of_the_kinds_session_in_a_workspace_of_its_own(self):
        self.previous_is()
        first, second, third = self.product("tool-brief.md"), self.product("other-brief.md"), self.product("more-brief.md")
        report = brief_queue.cmd_next(self.root, False)
        (run_a, a), (run_b, b) = self.starts()
        self.assertEqual((run_a, run_b), (first, second), "two briefs of the kind are started by one `next`; the third waits")
        self.assertEqual((a["--session"], a["--fork"], a["--workspace"]), (PRIMARY, None, "foundation-domain-streams"))
        self.assertEqual((b["--session"], b["--fork"]), (None, PRIMARY), "the second starts as a fork of the kind's session, not cold")
        self.assertRegex(b["--workspace"], r"^agent-product-other-[0-9a-f]{6}$")
        self.assertEqual((report["brief"], report["started"], [x["brief"] for x in report["alsoAtWork"]]), (first, first, [second]))
        self.assertEqual((report["alsoAtWork"][0]["forkOf"], report["alsoAtWork"][0]["forkedAt"]["line"]), (PRIMARY, "the-line-then"))
        data = self.data()
        fork = single_run.Run(self.root, second).read()["session"]
        kept = data["sessions"]
        self.assertEqual((kept[PRIMARY]["primary"], kept[PRIMARY]["parent"], [w["entry"] for w in kept[PRIMARY]["worked"]]), (True, None, [first]))
        self.assertEqual((kept[fork]["primary"], kept[fork]["parent"], kept[fork]["forkedAt"]["parentTranscript"], [w["entry"] for w in kept[fork]["worked"]]),
                         (False, PRIMARY, {"bytes": 4096, "lines": 12}, [second]))
        self.assertEqual(kept[fork]["worked"][0]["workspace"], b["--workspace"])
        self.assertEqual(brief_queue.queue_state.legacy_sessions(data)["lastSessionsByKind"]["product"]["claude"], PRIMARY, "`previous` keeps meaning the kind's own session")
        # What a brief ran in, and what it was forked from, is in its run's own record and in the queue's log.
        said = single_run.Run(self.root, second).read()["queue"]["agent"]
        self.assertEqual((said["forkOf"], said["beside"], said["workspace"], said["forkedAt"]["line"]), (PRIMARY, first, b["--workspace"], "the-line-then"))
        self.assertEqual(single_run.Run(self.root, second).read()["fork"], PRIMARY)
        logged = [l for l in self.log() if l["action"] == "start"]
        self.assertEqual([(l["name"], l.get("forkOf")) for l in logged], [(first, None), (second, PRIMARY)])
        self.assertEqual(self.entry(third)["state"], "queued")
        # Asked again while both are at work: nothing more starts, and both are said to be under way.
        again = brief_queue.cmd_next(self.root, False)
        self.assertEqual((len(self.starts()), again["underWay"], [x["underWay"] for x in again["alsoAtWork"]]), (2, first, [second]))

    def test_they_land_one_at_a_time_in_the_order_they_finish_and_two_stopped_runs_must_be_told_apart(self):
        self.previous_is()
        first, second, third = self.product("tool-brief.md"), self.product("other-brief.md"), self.product("more-brief.md")
        brief_queue.cmd_next(self.root, False)
        self.end(second)  # the fork finishes first
        report = brief_queue.cmd_next(self.root, True)  # one run has stopped: `--finished` needs no name
        self.assertEqual((self.landed, report["done"]), ([second], [second]))
        self.assertEqual(self.entry(first)["state"], "domain", "the first is still at work, and was not taken for finished")
        # Its place is free: the third brief starts in the same call, as a further agent beside the first.
        self.assertEqual([run for run, _ in self.starts()], [first, second, third])
        self.assertEqual((self.starts()[2][1]["--fork"], self.entry(third)["agent"]["beside"]), (PRIMARY, first))
        self.end(first), self.end(third)
        with self.assertRaisesRegex(brief_queue.Problem, r"2 runs have stopped \(.*\): say which has finished, `brief_queue.py next --finished RUN`"):
            brief_queue.cmd_next(self.root, True)
        self.assertEqual(self.landed, [second], "nothing is landed while it is not said which run has finished")
        with self.assertRaisesRegex(brief_queue.Problem, "no run not-a-run among the entries at work"):
            brief_queue.cmd_next(self.root, "not-a-run")
        brief_queue.cmd_next(self.root, third)
        self.assertEqual(self.landed, [second, third])
        brief_queue.cmd_next(self.root, True)
        self.assertEqual((self.landed, [self.entry(n)["state"] for n in (first, second, third)]), ([second, third, first], ["done"] * 3))
        self.assertEqual(self.queue("next", "--finished", "x")[0], 0, "the command takes a run's name")

    def test_when_the_kinds_own_session_is_free_again_the_next_brief_continues_it_in_the_queues_workspace(self):
        self.previous_is()
        first, second = self.product("tool-brief.md"), self.product("other-brief.md")
        brief_queue.cmd_next(self.root, False)
        self.end(first)
        brief_queue.cmd_next(self.root, True)  # the first, in the kind's own session, has landed; the fork is still at work
        third = self.product("more-brief.md")
        brief_queue.cmd_next(self.root, False)
        run, flags = self.starts()[-1]
        self.assertEqual((run, flags["--session"], flags["--fork"], flags["--workspace"]), (third, PRIMARY, None, "foundation-domain-streams"))
        self.assertNotIn("agent", self.entry(third))
        self.assertTrue(self.data()["sessions"][PRIMARY]["primary"])
        self.assertEqual([w["entry"] for w in self.data()["sessions"][PRIMARY]["worked"]], [first, third])

    def test_an_entry_that_did_not_begin_is_not_marked_and_a_held_queue_starts_no_further_agent(self):
        self.previous_is()
        first = self.product("tool-brief.md")
        brief_queue.cmd_next(self.root, False)
        second = self.product("other-brief.md")
        self.assertEqual(self.queue("hold", "--reason", "a look at the first")[0], 0)
        report = brief_queue.cmd_next(self.root, False)
        self.assertEqual((len(self.starts()), report["underWay"], report["heldAt"]), (1, first, "domain-start"))
        self.assertNotIn("agent", self.entry(second), "it did not begin: whose agent it is, is decided when it does")
        self.assertEqual(self.queue("resume")[0], 0)
        brief_queue.cmd_next(self.root, False)
        self.assertEqual((self.starts()[-1][0], self.starts()[-1][1]["--fork"], self.entry(second)["agent"]["beside"]), (second, PRIMARY, first))

    def test_the_lane_ends_at_a_brief_of_another_kind_or_one_that_could_not_be_forked(self):
        self.previous_is()
        first = self.product("tool-brief.md")
        campaign = self.add("campaign-brief.md", "kind=pull-requests")["name"]
        self.product("other-brief.md")
        brief_queue.cmd_next(self.root, False)
        self.assertEqual([run for run, _ in self.starts()], [first], "no entry is passed that has not started")
        self.assertEqual(self.entry(campaign)["state"], "queued")
        data = self.data()
        data["entries"][1]["settings"].update(kind="product", client="codex", model="gpt-6.2-astra", effort="max")
        self.assertEqual([e["name"] for e in brief_queue.lane(data)], [first], "a client that cannot fork is no further agent")

    def test_a_session_too_near_its_compaction_point_is_not_forked_when_the_brief_asks_for_a_new_one_then(self):
        self.previous_is()
        self.product("tool-brief.md")
        second = self.product("other-brief.md", "handover=new")
        with mock.patch.object(brief_queue.single_run, "session_context", lambda folder, client, session: {"contextTokens": 500_000}):
            brief_queue.cmd_next(self.root, False)
        run, flags = self.starts()[-1]
        self.assertEqual((run, flags["--session"], flags["--fork"]), (second, None, None))
        self.assertRegex(flags["--workspace"], "^agent-product-other-")
        self.assertEqual(brief_queue.queue_state.legacy_sessions(self.data())["lastSessionsByKind"]["product"]["claude"], PRIMARY, "its new session is not the kind's own")


class TheCount(Agents):
    kinds = KINDS

    def test_a_count_above_one_is_refused_for_a_client_that_cannot_fork_and_for_a_phase_of_the_proof_workflow(self):
        code, _, err = self.queue("defaults", "--kind", "pull-requests", "agents=2")
        self.assertEqual(code, 1)
        self.assertIn("codex cannot fork a session, so each further agent would start cold", err)
        self.assertNotIn("agents", json.loads((self.root / brief_queue.KINDS).read_text())["kinds"]["pull-requests"])
        self.assertIn("the assembly policy's", self.queue("defaults", "--kind", "proof-domain", "agents=2")[2])
        self.assertIn("a whole number, 1 or more", self.queue("defaults", "--kind", "product", "agents=many")[2])
        # Switching it on is a person's decision: it has run on stand-ins alone.
        code, _, err = self.queue("defaults", "--kind", "product", "agents=2")
        self.assertEqual(code, 1)
        self.assertIn("is a person's call", err)
        with mock.patch.object(brief_queue.single_run, "person_at_terminal", lambda: True):
            code, out, err = self.queue("defaults", "--kind", "product", "agents=2")
        self.assertEqual((code, out["kinds"]["product"]["agents"]), (0, 2), err)
        self.assertEqual((self.log()[-1]["settings"], self.commits[-1][0]), ({"agents": "2"}, [brief_queue.KINDS, brief_queue.LOG]))
        # While the count is above 1 the kind's client is not changed to one that cannot fork.
        code, _, err = self.queue("defaults", "--kind", "product", "client=codex", "model=gpt-6.2-astra", "effort=max")
        self.assertEqual(code, 1)
        self.assertIn("codex cannot fork a session", err)
        self.assertEqual(json.loads((self.root / brief_queue.KINDS).read_text())["kinds"]["product"]["settings"]["client"], "claude")
        code, out, _ = self.queue("defaults", "--kind", "product", "agents=")
        self.assertEqual((code, "agents" in out["kinds"]["product"]), (0, False), "`agents=` takes the count off: one at a time again")
        bad = copy.deepcopy(KINDS)
        bad["kinds"]["product"]["agents"] = 0
        (self.root / brief_queue.KINDS).write_text(json.dumps(bad))
        self.assertIn("agents is a whole number, 1 or more", self.queue("list")[2])

    def test_with_the_count_at_one_nothing_changes(self):
        """The default left in place: no kind of the file has a count, and the queue is one brief at a time."""
        self.previous_is()
        first, second = self.product("tool-brief.md"), self.product("other-brief.md")
        report = brief_queue.cmd_next(self.root, False)
        self.assertEqual([(run, flags["--session"], flags["--fork"], flags["--workspace"]) for run, flags in self.starts()],
                         [(first, PRIMARY, None, "foundation-domain-streams")])
        self.assertNotIn("alsoAtWork", report)
        self.assertEqual([e["name"] for e in brief_queue.lane(self.data())], [first])
        again = brief_queue.cmd_next(self.root, False)
        self.assertEqual((again["underWay"], len(self.starts()), self.entry(second)["state"]), (first, 1, "queued"))
        self.end(first)
        brief_queue.cmd_next(self.root, True)
        self.assertEqual([(run, flags["--session"], flags["--fork"]) for run, flags in self.starts()], [(first, PRIMARY, None), (second, PRIMARY, None)])
        self.assertFalse(any("agent" in e for e in self.data()["entries"]))
        # And the first brief of a kind that has a count is started exactly as it is without one.
        one = [args for command, run, args in self.started if command == "start"][0]
        other = type("Other", (TwoBriefsOfAKindAtOnce,), {"runTest": lambda self: None})()
        other.setUp()
        try:
            other.previous_is()
            other.product("tool-brief.md")
            brief_queue.cmd_next(other.root, False)
            two = [a.replace(str(other.root), "ROOT") for a in other.started[0][2]]
        finally:
            other.doCleanups()
        self.assertEqual([a.replace(str(self.root), "ROOT") for a in one], two, "the same command, argument for argument")


class WhichSessionWorkedWhichBrief(Agents):
    def test_the_record_answers_both_directions_for_a_fork_and_a_restart(self):
        self.previous_is()
        first, second = self.product("tool-brief.md"), self.product("other-brief.md")
        brief_queue.cmd_next(self.root, False)
        # The first run's turn fails (an expired login, say) and the run is started again by hand: a second leg.
        self.end(first, status=1)
        record = single_run.Run(self.root, first)
        loops = self.root / "loops-records"
        loops.mkdir()
        (loops / "leg-1.md").write_text("# Feature loop\n\n- cycle 1, 2026-12-05 00:03:00, `abc`: A commit\n\nStopped 2026-12-05 00:04:00: the turn of cycle 2 did not end well: "
                                        "Failed to authenticate: this login reached its time limit.\n")
        legs = record.read()["legs"]
        legs[0]["record"] = str(loops / "leg-1.md")
        record.update(legs=[*legs, {"started": self.tick(), "first": "the continue message"}], loop={"pid": os.getpid(), "started": "later"})
        fork = single_run.Run(self.root, second).read()["session"]
        code, out, err = self.queue("report", first, "--json")
        self.assertEqual((code, out["sessions"]), (0, [PRIMARY]), err)
        self.assertEqual([(r["leg"], r["legs"], r["status"], r["cycles"], r["first"], r["basis"]) for r in out["worked"]],
                         [(1, 2, 1, 1, "the prompt", "the sessions record"), (2, 2, None, None, "the continue message", "the sessions record")])
        self.assertIn("Failed to authenticate", out["worked"][0]["how"])
        text = self.queue("report", first)[1]
        self.assertIn(f"{first}: 1 session(s) worked it, in 2 run leg(s), in this order", text)
        self.assertIn("leg 2 of 2 (the continue message)", text)
        code, out, _ = self.queue("report", "--session", fork[:8], "--json")
        (session,) = out["sessions"]
        self.assertEqual((session["session"], session["forkOf"], session["primary"], session["briefs"], session["forkedAt"]["line"]),
                         (fork, PRIMARY, False, [second], "the-line-then"))
        text = self.queue("report", "--session", fork[:8])[1]
        self.assertIn(f"forked from {PRIMARY} at 20", text)
        self.assertIn("(line the-line-the, parent transcript 12 lines)", text)
        self.assertIn("not the one `previous` continues", text)
        code, out, _ = self.queue("report", "--sessions", "--json")
        self.assertEqual([(s["session"], s["primary"], s["briefs"]) for s in out["sessions"]], [(PRIMARY, True, [first]), (fork, False, [second])])
        later = self.queue("report", "--sessions", "--since", "2030-01-01", "--json")[1]["sessions"]
        self.assertEqual(sorted((r["run"], r["leg"], r["ended"]) for s in later for r in s["worked"]), [(second, 1, None), (first, 2, None)], "only what is still going")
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
        self.assertEqual(sorted(r["run"] for r in session_record.of_brief(rows, "old")), ["old", "old-second", "old-setup"])
        told = session_record.sessions(session_record.of_session(rows, "s-old"), data, {"the last session of claude": "s-old"})
        self.assertEqual((told[0]["briefs"], told[0]["primary"], told[0]["primaryBy"], told[0]["basis"], len(told[0]["worked"])),
                         (["old"], True, ["the last session of claude"], "reconstructed", 2))
        self.assertIn("(no queue entry names this run)", session_record.session_text(told[0]))
        self.assertEqual([r["run"] for r in session_record.since(rows, "2026-12-02")], ["by-hand"])


if __name__ == "__main__":
    unittest.main()
