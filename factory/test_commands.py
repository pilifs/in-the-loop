"""What the first questions say, on data in the form the areas give."""
import itertools
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import commands, words  # noqa: E402,F401
from factory.areas import ROOT, Said  # noqa: E402
from factory.commands import changes, findings, jobs, now, parity, queue, runs, tests  # noqa: E402
from factory.run import Refused  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

LONG = "2020-01-02T03:04:05Z"


def brief(name, state, **more):
    return {"name": name, "state": state, "nextStep": "domain-start", "agent": "claude a-model high, session new", "runs": {}, "source": "~/b.md", **more}


class Queue(unittest.TestCase):
    def test_unreadable_queue_and_missing_watcher_are_reported_as_refusals(self):
        from factory import run
        with (tempfile.TemporaryDirectory() as tmp, mock.patch.object(queue, "ROOT", Path(tmp)),
              mock.patch.object(runs, "ROOT", Path(tmp))):
            state = runs.load("factory.briefs.queue_state")
            file = Path(tmp) / state.QUEUE
            file.parent.mkdir(parents=True)
            file.write_text("{")
            with mock.patch.object(state, "watcher_root", side_effect=state.Problem("no watcher")):
                for words in (["queue", "list"], ["run", "show"], ["run", "show", "a"]):
                    calls, errors = [], []
                    code = run.run(words, out=self.fail, err=errors.append, record=calls.append)
                    self.assertEqual((code, len(errors), len(calls)), (run.NO, 1, 1))
                    self.assertIn("cannot read" if words[0] == "queue" else "no watcher", errors[0])

    def test_what_is_at_work_and_what_waits_is_said_and_the_finished_are_only_counted(self):
        view = {"queue": [brief("old", "done", nextStep=None), brief("a", "domain"), brief("b", "queued"), brief("stuck", "setup")],
                "deadLetter": [{"name": "stuck", "since": LONG, "blocker": {"why": "its client\nrefused"}}],
                "needsAPerson": [{"run": "a", "reason": "sign in"}], "hold": {"at": LONG, "reason": "the user decides"}}
        self.assertEqual(queue.said(view), [
            "on hold since 2 Jan 2020: the user decides", "at work: 1", "  a  domain, next domain-start  (claude a-model high)",
            "waiting: 1", "  b  queued, next domain-start  (claude a-model high)", "needs a person: a: sign in",
            "set aside: stuck  since 2 Jan 2020: its client refused", "finished: 1"])
        self.assertEqual(queue.said(view, short=True)[1:], ["at work: a. Waiting: 1, first b", "needs a person: a: sign in"])
        self.assertEqual(queue.said({"queue": [], "deadLetter": [], "needsAPerson": []}, short=True), ["the queue is running", "at work: nothing. Waiting: 0"])
        # A planned hold shows before it takes effect, and afterwards what still goes on under it.
        empty = {"queue": [], "deadLetter": [], "needsAPerson": []}
        plan = {"since": LONG, "reason": "update itl", "awaited": ["a", "b"], "goesOn": ["c"], "landsSetup": [], "stopsSetups": ["d"]}
        self.assertEqual(queue.said({**empty, "plannedHold": plan})[:4], [
            "the queue is running", "to be held after a, b: update itl", "goes on to its landing under the hold: c", "the hold stops the early setup of d"])
        by_hand = {**empty, "hold": {"at": LONG, "reason": "now"}}
        self.assertEqual(queue.said({**by_hand, "plannedHold": {**plan, "goesOn": [], "stopsSetups": []}}, short=True)[1:],
                         ["to be held again after a, b: update itl", "at work: nothing. Waiting: 0"], "both show")
        held = queue.said({**by_hand, "plannedHold": {**plan, "heldSince": "x", "awaited": [], "stopsSetups": []}}, short=True)
        self.assertEqual(held[1:], ["at work: nothing. Waiting: 0"])

    def both(self, *rows, aside=(), **view):
        """What the two views say of these briefs. The rows of the long one follow its two counts."""
        view = {"queue": list(rows), "deadLetter": [{"name": name} for name in aside], "needsAPerson": [], **view}
        before = json.dumps(view)
        short, long = queue.said(view, short=True), queue.said(view)
        self.assertEqual(json.dumps(view), before, "the data stays as it was")
        briefs = [line.strip().removesuffix("  (claude a-model high)") for line in long if line.startswith("  ")]
        self.assertEqual(sorted(line.split("  ")[0] for line in briefs), sorted({r["name"] for r in rows if r["state"] != "done"} - set(aside)), "each open brief once")
        at_work, waiting = (next(line for line in long if line.startswith(word)) for word in ("at work: ", "waiting: "))
        self.assertIn(waiting.replace("waiting: ", "Waiting: ").replace("nothing", "0"), short[-1], "both views count alike")
        self.assertEqual(int(at_work.split()[-1].replace("nothing", "0")) + int(waiting.split()[1].replace("nothing", "0")), len(briefs))
        return short[-1], briefs

    def test_a_parked_brief_and_a_pending_intake_wait_and_say_why(self):
        hint = "pending intake: brief_queue.py intake resume pend"
        pend = brief("pend", "queued", pendingAdmission=True, waitingFor=hint)
        park = brief("park", "domain", nextStep="domain-land", parked={"at": LONG, "by": "x"}, runs={"domain": "park (stopped)"})
        act, plain = brief("act", "domain", nextStep="domain-land", runs={"domain": "act (running)"}), brief("plain", "queued")
        # The turn of the first workspace is the pending brief's. Nobody goes before it there.
        self.assertEqual(self.both(pend, park, act, plain, current="pend", turns={"one": "pend", "two": "act"}), (
            "at work: act. Waiting: 3 (1 pending intake, 1 parked), first pend (pending intake, has the turn)",
            ["act  domain, next domain-land", f"pend  queued, has the turn, {hint}", "park  domain, parked, waits for its turn, next domain-land",
             "plain  queued, next domain-start"]))
        # In a second workspace the one with the turn is named too, although others stand before it in the queue.
        self.assertEqual(self.both(act, plain, pend, current="act", turns={"one": "act", "two": "pend"})[0],
                         "at work: act. Waiting: 2 (1 pending intake), first plain and pend (pending intake, has the turn)")
        # Its turn is back, but its run is only continued by the next step of the queue. A hold or a set-aside brief changes nothing in that.
        aside = brief("aside", "domain", parked=True)
        plan = {"plannedHold": {"since": LONG, "reason": "a look", "awaited": ["z"], "goesOn": [], "landsSetup": [], "stopsSetups": []}}
        for more in ({}, {"hold": {"at": LONG, "reason": "a look"}}, plan):
            self.assertEqual(self.both(aside, park, plain, aside=["aside"], current="park", **more), (
                "at work: nothing. Waiting: 2 (1 parked), first park (parked, has the turn)",
                ["park  domain, parked, has the turn, next domain-land", "plain  queued, next domain-start"]))
        # The mark goes with the next save. A run that is back already is at work.
        back = {**park, "runs": {"domain": "park (running)"}}
        self.assertEqual(self.both(back, current="park"), ("at work: park. Waiting: 0", ["park  domain, next domain-land"]))

    def test_parked_and_pending_at_once_is_one_brief_and_old_data_needs_no_new_fields(self):
        one = brief("one", "domain", parked=True, pendingAdmission=True, waitingFor="pending intake: resume one")
        self.assertEqual(self.both(one, brief("two", "domain", parked=True), current="one"), (
            "at work: nothing. Waiting: 2 (1 parked with pending intake, 1 parked), first one (parked, pending intake, has the turn)",
            ["one  domain, parked, has the turn, pending intake: resume one", "two  domain, parked, waits for its turn, next domain-start"]))
        # Without the later fields nothing is said about a turn or a hint.
        bare = [{k: v for k, v in brief(name, state, **more).items() if k != "runs"}
                for name, state, more in (("a", "queued", {"pendingAdmission": True}), ("b", "setup", {"parked": True}), ("c", "review", {}))]
        self.assertEqual(self.both(*bare), ("at work: c. Waiting: 2 (1 pending intake, 1 parked), first a (pending intake)",
                                            ["c  review, next domain-start", "a  queued, pending intake", "b  setup, parked, next domain-start"]))

    def test_the_queue_file_gives_the_views_what_they_need(self):
        keeper = queue.load("factory.briefs.brief_queue")
        entry = lambda name, state, where, **more: {"name": name, "state": state, "source": "b.md", "copy": "b.md", "runs": {}, "done": [],
                                                    "settings": {"workspace": where, "setup": "none"}, **more}
        begun = {"runs": {"domain": "park"}, "done": ["domain-start"]}
        entries = [entry("pend", "queued", "one", intake={"pending": True}), entry("park", "domain", "one", parked={"at": LONG, "by": "x"}, **begun),
                   entry("act", "domain", "two", runs={"domain": "act"}, done=["domain-start"])]
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / keeper.QUEUE
            file.parent.mkdir(parents=True)
            file.write_text(json.dumps({"defaults": {}, "entries": entries}))
            view = keeper.describe(Path(tmp))
        self.assertEqual(queue.said(view, short=True)[1:], [
            "at work: act. Waiting: 2 (1 pending intake, 1 parked), first pend (pending intake, has the turn)"])
        self.assertIn("pending intake: brief_queue.py intake resume pend", queue.said(view)[4])

    def test_a_planned_hold_is_handed_on_with_its_names(self):
        with mock.patch.object(queue, "tool") as tool, mock.patch.object(queue, "whole"):
            queue.hold(reason="update itl", after=["a", "b"], finish_setup=["c"])
            queue.hold("a", reason="a look")
        self.assertEqual([call.args[1:] for call in tool.call_args_list], [
            ("hold", "--after", "a", "b", "--finish-setup", "c", "--reason", "update itl"), ("hold", "a", "--reason", "a look")])

    def test_one_brief_says_what_its_runs_cost_and_how_a_step_ended(self):
        said = queue.one(brief("a", "done", nextStep=None, runs={"domain": "a (stopped)"}, costs={"domain": {"usd": 1.5}},
                               finalNote={"status": "skipped", "at": LONG, "reason": "nothing changed"}))
        self.assertEqual(said, ["a  done", "  agent: claude a-model high, session new", "  domain run: a (stopped)  $1.50",
                                "  last changes: skipped 2 Jan 2020: nothing changed", "  text: ~/b.md"])

    def test_one_brief_says_what_keeps_it_from_its_next_step(self):
        parked, pending = {"parked": {"at": LONG, "by": "x"}}, {"pendingAdmission": True, "waitingFor": "pending intake: resume a"}
        stopped, back = {"runs": {"domain": "a (stopped)"}}, {"runs": {"domain": "a (running)"}}
        for more, says in (({}, "a  domain, next domain-start"), ({**parked, **stopped}, "a  domain, parked, next domain-start"),
                           ({**parked, **back}, "a  domain, next domain-start"), (pending, "a  domain, pending intake"),
                           ({**parked, **pending}, "a  domain, parked, pending intake")):
            with self.subTest(says):
                said = queue.one(brief("a", "domain", **more))
                self.assertEqual(said[0], says)
                self.assertEqual("  waits for: pending intake: resume a" in said, "pending intake" in says)


class Findings(unittest.TestCase):
    def test_open_ones_are_listed_by_importance_and_one_that_does_not_say_comes_first(self):
        page = ("# Findings\n\n- **Importance**: 1\n\n## Open\n\n### VF-9: slow\n\n- **Importance**: 3\n- **Status**: open\n\n"
                "### VF-8: loses data\n\n- **Importance**: 1\n\n### VF-NEW-a-b: nobody judged it\n\n- **Status**: open\n\n"
                "### VF-7: slow too\n\n- **Importance**: 3\n\n## Decided and closed\n\n### VF-6: done\n\n- **Importance**: 1\n")
        self.assertEqual([(one["id"], one["importance"]) for one in findings.opened(page)],
                         [("VF-NEW-a-b", None), ("VF-8", 1), ("VF-9", 3), ("VF-7", 3)])
        self.assertEqual(findings.opened("# Findings\n"), [])
        # Code blocks are evidence, even when they quote the register itself.
        sample = ("## Open\n### VF-NEW-b: unranked\n```md\n- **Importance**: 4\n### VF-99: sample\n```\n"
                  "~~~\n## Decided and closed\n~~~\n### VF-012: earlier\n- **Importance**: 2\n")
        self.assertEqual([(one["id"], one["importance"]) for one in findings.opened(sample)],
                         [("VF-NEW-b", None), ("VF-012", 2)])


class Runs(unittest.TestCase):
    def run_(self, **more):
        return {"name": "a", "running": False, "elapsed": "2 h", "ended": LONG, "client": "claude", "model": "m", "effort": None, "workspace": "w",
                "session": "s", "cycle": {"cycle": 2, "state": "ended"}, "question": None, "spent": None, "turnCosts": None, "commits": [], **more}

    def test_a_run_at_work_says_what_it_asks_and_one_that_ended_whether_it_landed(self):
        working = runs.said(self.run_(running=True, question={"number": "1.3", "type": "run"}, spent=2.0, turnCosts={"turns": 4}, commits=["abc Do it"]))
        self.assertEqual(working, ["a  running for 2 h", "  claude m  in w, session s", "  asks (question 1.3): run",
                                   "  cycle 2 ended, $2.00 in 4 turns", "  commits: 1, last: Do it"])
        self.assertIn("ended 2 Jan 2020, not landed", runs.said(self.run_())[0])
        self.assertIn("landed as 0123456789ab", runs.said(self.run_(landed="0123456789abcdef"))[0])
        self.assertEqual(runs.said(self.run_(workspaceGone=True))[1:], ["  claude m  in w (gone), session s", "  cycle 2 ended"])

    def more(self, **facts):
        """The lines that these facts add to a run's text. Everything else stays."""
        plain, text = runs.said(self.run_()), runs.said(self.run_(**facts))
        self.assertEqual([line for line in text if line in plain], plain)
        return [line.strip() for line in text if line not in plain]

    def test_a_stop_says_if_its_agent_knows_and_if_it_is_overdue(self):
        for agent, turn, late, said in (
                ("is told after its next tool call", "under way", False, "stop, asked 2 Jan 2020: the agent is told after its next tool call, its turn is under way"),
                (f"was told at {LONG}", "under way", True, "overdue stop, asked 2 Jan 2020: the agent was told 2 Jan 2020, its turn is under way"),
                ("can't be told during its turn: SECRET takes no such text", "under way", True,
                 "overdue stop, asked 2 Jan 2020: the agent can't be told during its turn, its turn is under way"),
                (f"was told at {LONG}", "over", False, "stop, asked 2 Jan 2020: the agent was told 2 Jan 2020, its turn is over"),
                ("was not told", "over", False, "stop, asked 2 Jan 2020: the agent was not told, its turn is over"),
                ("has ended its turn", "over", False, "stop, asked 2 Jan 2020: the agent has ended its turn")):
            self.assertEqual(self.more(stop={"asked": LONG, "agent": agent, "turn": turn, **({"late": True} if late else {})}), [said])
        # A damaged record: what isn't a time is not repeated, and what is missing is not guessed.
        self.assertEqual(self.more(stop={"asked": "SECRET", "agent": "was told at SECRET", "turn": "over"}), ["stop, asked: the agent was told, its turn is over"])
        self.assertEqual(self.more(stop={"asked": LONG}), ["stop, asked 2 Jan 2020: not known if the agent was told"])

    def test_a_scratch_copy_that_failed_was_not_compared_or_holds_newer_work_is_said(self):
        row, compared = {"folder": "SECRET", "lines": 9, "files": 3, "changed": LONG}, {"when": "x", "files": 5, "since": "c" * 40}
        newer = "copy has work newer than the last commit"
        for kept, said in (
                ({**compared, "newer": []}, []),
                ({"failed": "SECRET", "newer": []}, ["scratch: the last copy failed"]),
                ({"notCompared": "SECRET", "newer": []}, ["scratch: the last copy was not compared with the last commit"]),
                # The last commit wasn't found, so the copy has no comparison and says no reason.
                ({"when": "x", "files": 5, "newer": []}, ["scratch: the last copy was not compared with the last commit"]),
                ({**compared, "newer": [row, row]}, [f"scratch: the last {newer} (6 file(s) in 2 folder(s))"]),
                ({**compared, "newer": [row] * 20}, [f"scratch: the last {newer} (at least 60 file(s) in 20 folder(s))"]),
                ({"failed": "SECRET", "newer": [row]}, [f"scratch: the last copy failed, an earlier {newer} (3 file(s) in 1 folder(s))"]),
                ({"failed": "SECRET", "notCompared": "SECRET", "newer": [row]},
                 [f"scratch: the last copy failed and was not compared with the last commit, an earlier {newer} (3 file(s) in 1 folder(s))"])):
            self.assertEqual(self.more(scratch=kept), said)

    def test_the_records_of_a_run_give_both_warnings_and_no_private_word(self):
        single_run = runs.load("factory.briefs.single_run")
        copied = {"type": "scratch-copy", "when": "SECRET", "copy": "a" * 40, "files": 9, "changed": 9, "leftOut": 0}
        work = {"folder": "SECRET", "lines": 9, "files": 3, "changed": LONG}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(single_run.scratch_newer, "last_commit", return_value=None):
            run = single_run.Run(Path(tmp), "a")
            record = {"name": "a", "session": "s", "folder": f"{tmp}/gone", "workspace": "w", "loop": {"pid": os.getpid(), "started": LONG}, "legs": [{"started": LONG}]}
            run.dir.mkdir(parents=True)
            (run.dir / "watch.json").write_text(json.dumps(record))
            single_run.conductor.append_event(run.dir, type="cycle-start", cycle=1, takesStop=True)
            plain = runs.said(single_run.state(run, jobs=False))
            (run.dir / "watch.json").write_text(json.dumps({**record, "stopAsked": {"at": LONG, "leg": 1, "now": False, "reason": "SECRET"}}))
            single_run.conductor.append_event(run.dir, **copied, since="c" * 40, newer=[work], newerFolders=1)
            single_run.conductor.append_event(run.dir, type="scratch-copy", when="SECRET", failed="SECRET")
            data = single_run.state(run, jobs=False)
            text = runs.said(data)
        self.assertIn("SECRET", json.dumps(data), "the data keeps its reasons")
        self.assertNotIn("SECRET", " ".join(text))
        self.assertEqual([line for line in text if line not in plain], [
            "  overdue stop, asked 2 Jan 2020: the agent is not told, its turn is under way",
            "  scratch: the last copy failed, an earlier copy has work newer than the last commit (3 file(s) in 1 folder(s))"])

    def test_the_list_names_what_cannot_wait_of_a_run_at_work(self):
        single_run = runs.load("factory.briefs.single_run")
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))

        def made(name, *events, **more):
            run = single_run.Run(folder, name)
            run.update(**{"session": "s", "workspace": "w", "legs": [{}], "loop": {"pid": os.getpid(), "started": LONG}, **more})
            for event in events:
                single_run.conductor.append_event(run.dir, **event)
        cycle, asks = {"type": "cycle-start", "cycle": 1}, {"type": "compaction", "cycle": 1, "needsVerdict": True, "deadline": 9e9}
        made("busy", cycle, asks, {"type": "scratch-copy", "failed": "SECRET"}, stopAsked={"at": LONG, "leg": 1})
        made("calm", cycle, {"type": "scratch-copy", "notCompared": "SECRET"}, stopAsked={"at": single_run.conductor.now(), "leg": 1})
        made("ending", cycle, {"type": "ended", "status": 0})
        made("over", cycle, asks, loop={"started": LONG, "ended": LONG})
        made("torn")
        (single_run.Run(folder, "torn").dir / "events.jsonl").write_bytes(b'{"n": "\xff')
        rows = single_run.known_runs(folder)
        self.assertEqual(runs.at_work(rows), [
            "busy  since 2 Jan 2020, in w", "  asks (question 1.2): compaction", "  overdue stop, asked 2 Jan 2020: the agent is not told, its turn is under way",
            "  scratch: the last copy failed", "calm  since 2 Jan 2020, in w", "ending  since 2 Jan 2020, in w",
            "torn  since 2 Jan 2020, in w", "  not known if it asks something: its events can't be read"])
        self.assertEqual([sorted(row.keys() - rows[1].keys()) for row in rows], [["question", "scratch", "stop"], [], [], [], ["unread"]])
        self.assertNotIn("SECRET", json.dumps(rows))

    def test_the_runs_at_work_are_named_and_who_needs_a_person_comes_first(self):
        rows = [{"name": "a", "running": False, "needs": "sign in"}, {"name": "b", "running": True, "started": LONG, "workspace": "w"}]
        self.assertEqual(runs.at_work(rows), ["needs a person: a: sign in", "b  since 2 Jan 2020, in w"])
        self.assertEqual(runs.at_work([]), ["none at work"])


class Jobs(unittest.TestCase):
    def view(self, *rows, **more):
        return {"jobs": [{"id": f"j{n}", "state": state, "why": why} for n, (state, why) in enumerate(rows)],
                "runner": {"atWork": False, "elsewhere": None}, **more}

    def test_open_jobs_are_grouped_by_the_kind_of_reason(self):
        view = self.view(("collected", None), ("superseded", "j9 did it"), ("blocked", "input b4f90595d171 was withheld (absent): x: y"),
                         ("blocked", "input 7eb2de810b59aa was withheld (absent): z"), ("queued", None))
        self.assertEqual(jobs.said(view), ["3 open (2 blocked, 1 queued), the runner is not running",
                                           "  2 blocked: input was withheld (absent)  (like j3)", "  1 queued: no reason given  (like j4)"])
        self.assertEqual(jobs.said(view, "queued")[1:], ["  1 queued: no reason given  (like j4)"])
        self.assertEqual(jobs.said(view, groups=1)[1:], ["  2 blocked: input was withheld (absent)"])

    def test_a_stop_and_a_source_nobody_allowed_are_said(self):
        view = self.view(drain={"at": LONG, "reason": "a move"}, sources={"asked": [{"url": "https://x.example/", "wantedBy": ["a", "b"]}]})
        view["runner"]["elsewhere"] = {"root": "/w"}
        self.assertEqual(jobs.said(view), ["0 open, the runner is at work in /w", "no new job starts since 2 Jan 2020: a move",
                                           "needs a person: https://x.example/ is not an allowed source, wanted by 2 job(s)"])

    def test_now_overlaps_checks_and_revisits_upstream_when_a_hold_changes(self):
        caller = threading.current_thread()
        meet = threading.Barrier(2, timeout=3)
        view = self.view()

        def sections(at):
            self.assertIsNot(threading.current_thread(), caller)
            meet.wait()
            return {"at": at, "told": ["earlier"]}

        def work(*, for_now):
            self.assertIs(threading.current_thread(), caller)
            self.assertTrue(for_now)
            meet.wait()
            return view

        with (mock.patch.object(queue, "view", return_value={}), mock.patch.object(runs, "known", return_value=[]),
              mock.patch.object(jobs, "view", side_effect=work), mock.patch.object(now, "_sections", side_effect=sections),
              mock.patch("held_results.holds", side_effect=[[dict(id=id_, case="same", state="held")] for id_ in (1, 2)]),
              mock.patch("factory.commands.upstream.view", return_value=[]) as upstream,
              mock.patch("factory.commands.results.waiting", return_value=["new"]) as waiting,
              mock.patch.object(now, "assemble") as assemble):
            now.now()
        waiting.assert_called_once_with()
        upstream.assert_called_once_with()
        briefs, jobs_read, activity, checks = assemble.call_args.args
        self.assertEqual((briefs, jobs_read, activity, checks["told"], checks["held"]), ({}, view, [], [], ["new"]))

    def test_live_checks_propagate_failures_and_join_the_worker_on_exit(self):
        workers = []

        def unavailable(at, *, root):
            workers.append(threading.current_thread())
            raise Refused("unavailable")

        with mock.patch.object(now, "live", side_effect=unavailable) as live:
            with self.assertRaisesRegex(Refused, "unavailable"):
                with now.live_checks(LONG, root=ROOT) as checked:
                    checked()
            live.assert_called_once_with(LONG, root=ROOT)
            with self.assertRaisesRegex(Refused, "jobs failed"):
                with now.live_checks(LONG, root=ROOT):
                    raise Refused("jobs failed")
        self.assertEqual(len(workers), 2)
        self.assertFalse(any(worker.is_alive() for worker in workers))

    def test_now_keeps_runs_and_holds_in_json_and_asks_once_per_stopped_run(self):
        view = self.view(("queued", None), drain={"at": LONG, "reason": "a move"},
                         sources={"asked": [{"url": "https://x.example/", "wantedBy": ["j0"]}]})
        activity = [{"name": "a", "running": False, "needs": "sign in again"},
                    {"name": "b", "running": True, "workspace": "w", "started": LONG}]
        briefs = {"queue": [], "deadLetter": [], "needsAPerson": [{"run": "a", "reason": "sign in"}]}
        with (mock.patch.object(queue, "view", return_value=briefs), mock.patch.object(jobs, "view", return_value=view) as report,
              mock.patch.object(changes, "line", return_value={"last": None, "maintenance": {"state": None}}),
              mock.patch("factory.services.backup.known", return_value=["itl-20200102T030405Z.tar.zst"]) as copies,
              mock.patch("factory.services.backup.archived", return_value="itl-20200102T030405Z.tar.zst"),
              mock.patch("factory.services.dark_run.known", return_value=None) as beside,
              mock.patch("factory.services.dark_run.given", return_value=[]) as given,
              mock.patch.object(runs, "known", return_value=activity) as known):
            answer = now.now()
            report.assert_called_once_with(for_now=True)
            known.assert_called_once_with()
            self.assertFalse([s for s in answer.lines if s.startswith("Dark run")])
            given.side_effect = PermissionError("cannot read control")
            unreadable = now.now()
            self.assertEqual(unreadable.data["runs"], activity)
            self.assertTrue(any("cannot check what the writer handed over" in s for s in unreadable.lines))
            copies.side_effect, beside.return_value = PermissionError("unreadable"), {"at": LONG, "problem": "a new kind"}
            unavailable = now.now()
        self.assertEqual(unavailable.data["darkRun"], beside.return_value)
        self.assertIn("needs a person: the dark run stopped: a new kind. `python3 factory dark show` says more", unavailable.lines)
        self.assertIn("cannot check the daily backup", unavailable.data["backup"])
        self.assertEqual(answer.data["runs"], unavailable.data["runs"])
        self.assertEqual(answer.data["runs"], activity)
        for key in ("jobs", "runner", "drain", "sources"):
            self.assertEqual(answer.data[key], view[key])
        self.assertEqual([s for s in answer.lines if s.startswith("needs a person: a:")], ["needs a person: a: sign in again"])
        self.assertTrue(any("b  since" in s for s in answer.lines))
        self.assertIn(f"needs a person: {answer.data['backup']}", answer.lines)

    def test_one_job_says_its_result_and_what_asked_again_for_it(self):
        row = {"id": "j", "state": "collected", "title": "A proof", "supersededBy": ["k"],
               "result": {"status": "failed", "summary": "1 failed", "attention": ["look"], "finishedAt": LONG, "host": "vm", "path": "results/j"}}
        self.assertEqual(jobs.one(row), ["j  collected, failed", "  A proof", "  result: 1 failed", "  needs attention: look",
                                         "  finished 2 Jan 2020 on vm", "  files: results/j", "  asked again as: k"])

    def test_a_failed_job_shows_the_steps_that_failed_and_their_last_words(self):
        step = {"name": "prove", "status": "failed", "exitCode": 1, "tail": ["a", "b", "c", "   ~~^^", "d", ""], "log": {"path": "logs/1.log"}}
        row = {"id": "j", "state": "collected", "title": "A proof", "result": {"status": "failed", "path": "r/j"}}
        self.assertEqual(jobs.one(row, [{"name": "build", "status": "passed"}, step, {"name": "next", "status": "skipped"}])[2:],
                         ["  step prove: failed, exit 1", "    b", "    c", "    d", "    log: r/j/logs/1.log", "  files: r/j"])
        stopped = {"name": "x", "status": "timeout"}
        self.assertEqual(jobs.broken([stopped] * 4, "r"), ["  step x: timeout"] * 2 + ["  and 2 more steps that did not pass"])
        no_path = {**step, "log": {"bytes": 40}}
        with mock.patch.object(jobs, "load") as load:
            view = load.return_value.view_of
            view.return_value = {"snapshot": {"views": {}}, "runner": {"atWork": False}, "jobs": [{**row, "steps": [no_path]}]}
            answer = jobs.show("j")
            self.assertTrue(view.call_args.kwargs["with_steps"])
            self.assertFalse(view.call_args.kwargs["for_now"])
            self.assertEqual(answer.data["steps"], [no_path])
            self.assertIn("  step prove: failed, exit 1", answer.lines)
            self.assertFalse(any("log:" in line for line in answer.lines))
            jobs.listing()
            self.assertFalse(view.call_args.kwargs["with_steps"])
            self.assertFalse(view.call_args.kwargs["for_now"])
        with mock.patch.object(jobs, "view", side_effect=AssertionError("an unknown state needs no look at the queue")):
            for state in ("blokced", "collected", ""):
                with self.assertRaisesRegex(jobs.Refused, "no state of an open job. Choose .*blocked, .*finished"):
                    jobs.listing(state)
        self.assertIn("  receipt: unavailable", jobs.one({**row, "result": {"problem": "unavailable"}}))


class Changes(unittest.TestCase):
    @cost("tool")
    def test_a_question_uses_the_writers_history_and_never_creates_its_ledger(self):
        from factory.run import LATER, Refused
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(changes, "ROOT", Path(tmp)):
            def git(*args):
                return subprocess.check_output(["git", "-C", tmp, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                                                *args], text=True, stdin=subprocess.DEVNULL).strip()    # an empty -m reads it

            git("init", "-q")
            self.assertEqual(changes.said_line(changes.line()), ["no commit yet"])
            tree = git("write-tree")
            empty = git("commit-tree", tree, "-m", "")
            other = git("commit-tree", tree, "-m", "local replacement")
            git("update-ref", "HEAD", empty)
            git("replace", empty, other)
            self.assertEqual(changes.show().data["summary"], "")
            git("update-ref", changes.LINE, empty)
            # A checkout with a writer line also asks for maintenance health, even before a heartbeat.
            with mock.patch.dict(sys.modules, writer_maintenance=None):
                line = changes.line()
            self.assertEqual((line["last"]["commit"], line["maintenance"]["state"]), (empty, "unknown"))
            database = Path(tmp) / ".git/itl-writer-v1/events.sqlite"
            with self.assertRaises(Refused) as missing:
                changes.show()
            self.assertEqual(missing.exception.code, LATER)
            self.assertFalse(database.exists())
            with changes.load("factory.landing.writer_ledger").Ledger(database) as ledger:
                ledger.insert_event({"id": "one", "kind": "CommitAccepted", "after": empty}, ["notify"])
                row, = changes.show().data["followUp"]
                self.assertEqual((row["consumer"], row["state"]), ("notify", "pending"))
                ledger.insert_event({"id": "two", "kind": "CommitLanded", "after": empty}, ["metrics"])
                with mock.patch("factory.base.person.in_agent_session", return_value=True):
                    view = changes.show()
                    self.assertEqual(view.data["followUp"], [row])
                    self.assertIn("follow-up work: 1 pending", "\n".join(view.lines))
                    self.assertNotIn("metrics", "\n".join(view.lines))
                with mock.patch("factory.base.person.in_agent_session", return_value=False):
                    self.assertEqual({d["consumer"] for d in changes.show().data["followUp"]}, {"metrics", "notify"})

    def test_a_commit_says_where_it_landed_and_only_what_is_left_to_follow(self):
        data = {"commit": "0123456789abcdef", "summary": "Do it", "made": LONG, "on": {"the line": True, "develop": False},
                "followUp": [{"consumer": "notify", "state": "done"}, {"consumer": "metrics", "state": "pending"}]}
        self.assertEqual(changes.said(data), ["0123456789ab  Do it", "  made 2 Jan 2020, on the line", "  follow-up work: 1 done, 1 pending",
                                              "    metrics is pending"])
        self.assertEqual(changes.said({**data, "on": {"the line": False}})[1:], ["  made 2 Jan 2020, not landed"])
        self.assertEqual(changes.said_line({"last": data, "maintenance": {"state": "active", "verdict": {"says": "slow but alive"}}})[1],
                         "maintenance is slow but alive")


def test_run(last, *suites, code=0, more=""):
    account = {"run": "r1", "suites": [{"target": t, "state": state, "firstFailure": {"names": names, "log": "a/output.log"}} for t, state, names in suites]}
    return Said(code, f"{more}\nITL test evidence {json.dumps(account)}\ndefault tier: {last}\n", Path("/l"))


class Migrations(unittest.TestCase):
    def test_lookup_and_pre_edit_advice_agree_for_a_proposed_file(self):
        from factory import run
        from factory.base import deprecation

        path = "closed/new.py"
        report = dict(ok=True, findings=[dict(id="closed-tree")], gaps=[])
        with (mock.patch.object(deprecation, "explain", return_value=report) as explain,
              mock.patch.object(deprecation, "callers", return_value=report) as callers,
              mock.patch.object(deprecation, "lines", return_value=["closed-tree"]),
              mock.patch("escapes.view", return_value=(["earlier defect"], dict(records=[])))):
            for verb, lookup in (("explain", explain), ("callers", callers)):
                shown = []
                self.assertEqual(run.run(["change", verb, path, "--json"], out=shown.append), 0)
                self.assertEqual(json.loads(shown[0]), report)
                lookup.assert_called_once_with(ROOT, path)
            answer = tests.escapes("./" + path)
            explain.assert_called_with(ROOT, path)
            self.assertEqual(answer.lines, ["closed-tree", "earlier defect"])
            self.assertEqual(answer.data["deprecations"], report)
            explain.reset_mock()
            tests.escapes("closed/test_a.py::T.test_one")
            tests.escapes("replay:demo:first")
            explain.assert_not_called()

    def test_warnings_and_stops_reach_local_checks_preview_and_commit(self):
        from factory import run
        from factory.base import deprecation

        for ok in (True, False):
            report = dict(ok=ok, findings=[dict(id="old-name")], gaps=[])
            code = 0 if ok else 1
            text = "WARN  old-name" if ok else "STOP  old-name"
            with (mock.patch.object(deprecation, "local", return_value=report) as local,
                  mock.patch.object(deprecation, "lines", return_value=[text]),
                  mock.patch("test_costs.changed_paths", return_value=["new.py"]),
                  mock.patch.object(tests, "handoff", return_value=([], {})),
                  mock.patch.object(changes, "tool", return_value=test_run("1 passed")) as tool,
                  mock.patch("factory.briefs.queue_state.watcher_root", return_value=ROOT)):
                checked = changes.check(from_="base")
                self.assertEqual(bool(checked.next), ok)
                tool.return_value = Said(code, json.dumps(dict(state="planned" if ok else "blocked", deprecations=report,
                                                               guardAdvice=LandingPreview.CLEAN)), Path("/unused"))
                preview = changes.preview("rev")
                if ok:
                    tool.return_value = Said(0, json.dumps(dict(state="accepted", evidence=dict(deprecations=report),
                                                                workspaceView=dict(state="pending"))), Path("/unused"))
                committed = changes.commit_change(m=["Change"])
                local.assert_called_once_with(ROOT, "base")
                for answer in (checked, preview, committed):
                    self.assertEqual(answer.code, code)
                    self.assertIn(text, run.render(answer))
                    self.assertEqual(run.render(answer).count("old-name"), 1)
                    self.assertEqual(answer.data.get("evidence", answer.data)["deprecations"], report)

    def test_all_four_anchor_lookups_work_without_the_old_module_name(self):
        from factory.older.doc_links import anchors

        def stop(*args, **kwargs):
            self.assertIs(kwargs.get("anchors", args[-1]), anchors)
            raise ValueError("received anchors")

        cases = [("review_lessons.view", lambda: tests.escapes("a.py", related="edit")),
                 ("escapes.view", lambda: tests.escapes("a.py", needs_work=True)),
                 ("guard_evidence.compare", lambda: tests.compare("esc-" + "a" * 32, run="one", rev="rev")),
                 ("handoff_evidence.read", lambda: tests.test_handoff("one", rev="rev"))]
        with mock.patch.dict(sys.modules, doc_links=None):
            for name, invoke in cases:
                with self.subTest(name), mock.patch(name, side_effect=stop), self.assertRaisesRegex(Refused, "received anchors"):
                    invoke()


class Checks(unittest.TestCase):
    # guards: esc-f8fcbe02fc3a4fa1a7e2269cbabb234b
    def test_only_the_exact_pin_failure_reproduces_vf_150(self):
        import replay

        ok = {"unshallowed": [], "held": [], "other": ["entries/0/how"]}
        for answer, status in [
            (ok, "matched"),
            ({**ok, "unshallowed": ["entries/0/how"]}, "reproduced"),
            ({**ok, "unshallowed": ["entries/0/name"]}, "unverified"),
            ({**ok, "other": []}, "unverified"),
            ({"raises": "FileNotFoundError"}, "unverified"),
        ]:
            with self.subTest(answer), mock.patch.object(replay, "ask", return_value=answer):
                shown = tests.escapes("VF-150")
                self.assertEqual((shown.code, shown.data["status"]), (0 if status == "matched" else 1, status))
                self.assertIn("replays/setups/made-up-vf-150.json", "\n".join(shown.lines))
        # The same number can become known as soon as a record is added.
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(tests, "ROOT", Path(tmp)):
            with self.assertRaisesRegex(Refused, "no escape record for VF-151"):
                tests.escapes("VF-151")
            record = dict(id="esc-" + "a" * 32, vf="VF-151", paths=["check.py"], stage="review",
                          symptom="Missing entry", evidence="check.md", next="Check the reader")
            folder = Path(tmp) / tests.load("escapes").FOLDER
            folder.mkdir(parents=True)
            (folder / (record["id"] + ".json")).write_text(json.dumps(record))
            self.assertEqual(tests.escapes("VF-151").data["records"], [record])

    def test_no_validator_and_a_cached_reader_from_another_checkout_leave_the_guard_unverified(self):
        foreign = mock.Mock(__file__="/another/jobs/setup.py")
        for missing, why in [({"jsonschema": None}, "jsonschema"), ({"setup": foreign}, "another checkout")]:
            with self.subTest(why), mock.patch.dict(sys.modules, missing):
                shown = tests.escapes("VF-150")
                self.assertEqual((shown.code, shown.data["status"]), (1, "unverified"))
                self.assertIn(why, "\n".join(shown.lines))

    def test_a_test_run_is_one_line_when_it_passes_and_says_what_failed_and_where_to_read(self):
        self.assertEqual(tests.said(test_run("9 of 9 passed", more="replays: 3 agree"), 4.4), ["tests: 9 of 9 passed (4 s)"])
        failed = test_run("8 of 9 passed; failed: x.py", ("x.py", "failed/incomplete", ["A.a", "A.b", "A.c", "A.d"]), ("y.py", "verified-retry", ["B.b"]),
                          code=1, more="jobs: 3 records agree, 2 differ for a known reason\nturns: 1 records agree, 1 differ")
        self.assertEqual(tests.said(failed, 0), [
            "tests: 8 of 9 passed (0 s)", "  failed: x.py", "    A.a", "    A.b", "    A.c", "    and 1 more", "    log: ~/.local/state/in-the-loop/test-runs/r1/a/output.log",
            "  failed once, passed again: y.py", "    B.b", "    log: ~/.local/state/in-the-loop/test-runs/r1/a/output.log", "  turns: 1 records agree, 1 differ"])
        self.assertEqual(tests.said(Said(2, "a\nno such revision\n", Path("/l")), 1),
                         ["the tests did not run to their end (exit 2, 1 s)", "  a", "  no such revision", "  all it said: /l"])

    def test_only_a_changed_test_asks_for_the_slow_check_of_the_register(self):
        self.assertEqual(list(changes.checks(["jobs/pipeline.py"], None)), ["tests", "guides", "retired names", "lint"])
        asked = changes.checks(["jobs/test_view.py"], "abc")
        self.assertEqual(asked["test register"][1:], ("lint",))
        self.assertEqual((asked["tests"][-2:], asked["guides"][1:]), (("--from", "abc"), ("--from", "abc")))
        paths = ("lib/src/module.rs", "lib/tests/case.rs", "engine/cli/src/module.rs")
        for file in paths:
            self.assertIn("test register", changes.checks([file], None))
        ok = Said(0, "", Path("/l"))
        selection = mock.Mock()
        selection.changed_paths.return_value = ["jobs/test_old.py", "jobs/new.py"]
        with (mock.patch.object(changes, "load", return_value=selection),
              mock.patch("factory.base.deprecation.local", return_value=dict(ok=True, findings=[], gaps=[])),
              mock.patch.object(changes, "changed", return_value=[]) as left,
              mock.patch.object(changes, "tool", return_value=ok)):
            self.assertIn("test register", changes.check().data)
            selection.changed_paths.assert_called_once_with(changes.ROOT, None)
            left.assert_not_called()
            selection.changed_paths.side_effect = SystemExit("unknown revision")
            with self.assertRaisesRegex(Refused, "unknown revision"):
                changes.check(from_="missing")

    def test_a_changed_python_file_or_ruff_setting_asks_for_ruff_alone(self):
        for file in ("jobs/pipeline.py", "stubs/a.pyi", "ruff.toml"):
            self.assertEqual(changes.checks(["notes.md", file], None)["lint"], ("factory", "lint", "--changed", "--only", "python"))
        self.assertEqual(changes.checks(["jobs/pipeline.py"], "abc")["lint"], ("factory", "lint", "--from", "abc", "--only", "python"))
        for file in ("notes.md", "engine/src/lib.rs", "toolchains.toml"):
            self.assertNotIn("lint", changes.checks([file], None))

    def test_a_changed_rust_source_asks_for_clippy_unless_only_python_was_asked_for(self):
        for file in ("engine/cli/src/main.rs", "lib/Cargo.toml", "engine/Cargo.lock", "clippy-lint.toml", "lib/clippy.toml", "engine/.clippy.toml"):
            self.assertEqual(changes.checks([file], "abc")["clippy"], ("factory", "lint", "--from", "abc", "--only", "rust"))
            self.assertNotIn("clippy", changes.checks([file], "abc", "python"))
        for file in ("jobs/pipeline.py", "verification/experiments/a/src/main.rs", "lib/README.md", "lib/benchmark/a/src/main.rs", "clippy.toml"):
            self.assertNotIn("clippy", changes.checks([file], None))

    def test_registering_tests_stops_at_the_first_failure_and_reports_the_tag_changes_on_success(self):
        paths = ("jobs/test_view.py", "lib/tests/case.rs", "engine/cli/src/module.rs")
        estimated = Said(0, "analysis counts", Path("/estimate"))
        tagged = Said(0, "jobs/test_view.py: 1 tests changed", Path("/tag"))
        with mock.patch.object(tests, "tool", side_effect=[estimated, tagged]):
            result = tests.add(*paths)
            self.assertEqual((result.data, result.next), ({"files": paths}, "change check"))
            self.assertEqual(result.lines, [f"registered: {', '.join(paths)}", f"  {tagged.text}"])
        with mock.patch.object(tests, "tool", return_value=Said(2, "bad evidence", Path("/estimate"))) as tool:
            result = tests.add(*paths)
            tool.assert_called_once_with(tests.RUNNER, "estimate", "--reuse")
            self.assertEqual((result.code, result.lines[0], result.data["log"]), (1, "the estimate failed", "/estimate"))
        with mock.patch.object(tests, "tool", side_effect=[estimated, Said(1, "tag failed", Path("/tag"))]):
            result = tests.add(*paths)
            self.assertEqual((result.code, result.data["log"]), (1, "/tag"))
            self.assertIn("tagging failed", result.lines[0])

    def test_named_test_files_are_a_choice_of_their_own_and_what_is_left_out_is_said(self):
        done = Said(0, "running\n  7 tests that take over 0.2 s are left out\n" + test_run("1 of 1 passed").text, Path("/run"))
        for files, more, words in (((), {}, ["--changed"]), ((), {"from_": "abc", "slow": True}, ["--changed", "--from", "abc", "--slow"]),
                                   (("a/test_x.py", "b/test_y.py"), {}, ["a/test_x.py", "b/test_y.py"])):
            with self.subTest(files=files, more=more), mock.patch.object(tests, "tool", return_value=done) as tool:
                self.assertEqual(tests.run_tests(*files, **more).lines[1], "  7 tests that take over 0.2 s are left out")
                tool.assert_called_once_with(tests.RUNNER, "run", *words, slow=True)
        for more in ({"slow": True}, {"from_": "abc"}):
            with self.subTest(more), mock.patch.object(tests, "tool") as tool, self.assertRaisesRegex(Refused, "name test files, or"):
                tests.run_tests("a/test_x.py", **more)
            tool.assert_not_called()

    def test_every_check_is_one_line_unless_it_stops_the_commit(self):
        self.assertEqual(changes.said_check("guides", Said(0, "x", Path("/l"))), ["ok    guides"])
        self.assertEqual(changes.said_check("guides", Said(1, "a.md: no such page", Path("/l"))), ["STOP  guides", "  a.md: no such page", "  all it said: /l"])
        self.assertEqual(changes.said_check("tests", test_run("9 of 9 passed")), ["ok    tests: 9 of 9 passed"])


class Commits(unittest.TestCase):
    RECEIPT = {"state": "prepared", "candidate": "0123456789abcdef", "submission": "commit/1", "integrity": {"status": "pending-admission"}}

    def commit(self, run, *left, **words):
        with mock.patch.object(changes, "tool", return_value=run) as asked, mock.patch.object(changes, "changed", return_value=list(left)):
            return changes.commit_change(**words), asked.call_args.args

    def test_a_commit_says_its_id_its_state_and_what_stayed_behind(self):
        done, asked = self.commit(Said(0, f"note\n{json.dumps(self.RECEIPT)}\n", Path("/l")), "a", "b", m=["Do it", "Because."], only=["x", "y"])
        self.assertEqual(asked[1:], ("commit", "--only", "x", "y", "-m", "Do it", "-m", "Because."))
        self.assertEqual((done.code, done.lines), (0, ["0123456789ab  Do it", "  prepared, waits for its landing", "  submission: commit/1", "  left uncommitted: a, b"]))
        merge = json.dumps({**self.RECEIPT, "mergeInProgress": ["fedcba9876543210"]})
        self.assertIn("the other side (fedcba987654) stays out", self.commit(Said(0, merge, Path("/l")), m=["Do it"], only=["x"])[0].lines[-1])
        landed = {**self.RECEIPT, "state": "landed", "integrity": {"errors": 0}}
        self.assertEqual(changes.said_commit(landed, "Do it", [])[1::2], ["  landed, 0 error(s)", "  left uncommitted: nothing"])
        accepted = {"state": "accepted", "submission": "commit/1", "candidate": self.RECEIPT["candidate"],
                    "evidence": {"integrity": {"status": "passed", "commits": 3, "errors": 0}}}
        self.assertIn("3 commits, 0 errors, integrity passed", changes.said_landing(accepted)[1])
        with (mock.patch.object(changes, "tool", return_value=Said(0, json.dumps(accepted), Path("/l"))),
              mock.patch.object(changes, "changed", side_effect=Refused("stale workspace"))):
            answer = changes.commit_change(m=["Do it"])
        self.assertEqual((answer.code, answer.data["submission"], answer.data["left"]), (0, "commit/1", None))
        self.assertIn("accepted, 0 error(s)", answer.lines[1])
        self.assertIn("stale workspace", answer.data["leftProblem"])
        accepted["workspaceView"] = {"state": "pending", "reason": "refresh failed"}
        answer, _ = self.commit(Said(0, json.dumps(accepted), Path("/l")), m=["Do it"])
        self.assertIsNone(answer.data["left"])
        self.assertIn("refresh failed", answer.lines[-1])

    # guards: esc-3341f452605a4c7a8888a13ad48e1dbe
    def test_a_commit_passes_on_at_once_that_run_records_are_not_archived(self):
        warning = "run records NOT archived yet (1 OSError). What is committed stands. " + "Don't rewrite or delete them. " * 20
        for code, files in itertools.product((0, 1), (1, 9)):  # 1: made, but a named file was held back
            said = "\n".join([warning.strip(), *(f"in the commit: {n}" for n in range(files)), json.dumps(self.RECEIPT)])
            answer, _ = self.commit(Said(code, said, Path("/l")), m=["Do it"])
            self.assertEqual([line for line in answer.lines if "NOT archived" in line], [warning.strip()])
            self.assertEqual((answer.code, answer.data["notArchived"]), (code, warning.strip()))
        self.assertNotIn("notArchived", self.commit(Said(0, json.dumps(self.RECEIPT), Path("/l")), m=["Do it"])[0].data)

    def test_a_refused_commit_says_so_in_the_tools_words(self):
        for text in ("no receipt\n", "{truncated\n"):
            done, _ = self.commit(Said(0, text, Path("/l")), m=["Do it"])
            self.assertEqual(done.code, 1)
            self.assertIn("check the history before retrying", done.lines[0])
        done, _ = self.commit(Said(1, "commit: the summary is too long\n", Path("/l")), m=["Do it"])
        self.assertEqual((done.code, done.lines[0]), (1, "not committed (exit 1)"))
        self.assertIn("  commit: the summary is too long", done.lines)
        done, _ = self.commit(Said(1, f"NOT in the commit: a: why\n{json.dumps(self.RECEIPT)}\n", Path("/l")), m=["Do it"], only=["a", "b"])
        self.assertEqual((done.code, done.lines[:2]), (1, ["committed, but not every file you named (exit 1)", "  NOT in the commit: a: why"]))
        self.assertRaises(Refused, changes.commit_change)
        resolution = {"state": "needs-resolution", "workspace": "watcher-merge-a"}
        with mock.patch.object(changes, "tool", return_value=Said(1, json.dumps(resolution), Path("/l"))):
            answer = changes.land("abc")
        self.assertEqual((answer.code, answer.data["workspace"]), (1, "watcher-merge-a"))


def declared(text, name):
    """Whether a source declares NAME: a Python function or class, a Rust function of a limited scope, or a shell function."""
    return re.search(rf"^\s*(def|class|pub\((?:crate|super|in crate(?:::\w+)+)\) fn) {name}\b|^{name}\(\)", text, re.M) is not None


class LandingPreview(unittest.TestCase):
    """The writer would take all of these. The watcher lands only what has a clean guard check."""
    CLEAN = {"state": "clean", "history": "checked", "issues": [], "errors": 0, "tree": "a" * 40}

    def preview(self, advice, **more):
        receipt = {"state": "planned", "incoming": "b" * 40, "before": "c" * 40, **more,
                   "integrity": {"status": "passed", "commits": 2, "errors": 0, "bindings": 1}, "guardAdvice": advice}
        with (mock.patch.object(changes, "tool", return_value=Said(0, json.dumps(receipt), Path("/l"))),
              mock.patch("factory.briefs.queue_state.watcher_root", return_value=ROOT)):
            return changes.preview("rev")

    # guards: esc-601e5eb26f2f4672bdd6286b9104352e
    def test_a_strategy_that_names_a_rule_by_its_old_place_gets_no_yes(self):
        """As with H2.10: the function has moved, a forward is at its old place, and the strategy still names that."""
        from build.checks import guard_links

        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        strategy = "llm-dlc/regressions/strategies/made-up.json"

        def advice(rule):
            claim = {"strategy": "replay", "claim": "It reads.", "expected": "It reads.", "origin": "synthetic", "rule": rule,
                     "tests": ["replay:demo:made-up/one"]}
            for name, text in {"old/read.py": "from new.read import decide\n", "new/read.py": "def decide():\n    pass\n",
                               "replays/demo/component.py": "", "replays/demo/one.json": json.dumps({"id": "made-up/one"}),
                               "lib/tests/costs.json": json.dumps({"python": [], "rust": []}),
                               strategy: json.dumps({"id": "made-up", "behavior": "Read", "paths": ["new/read.py"], "claims": [claim]})}.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text)
            extra = {}
            errors = guard_links.validate(root, [strategy], (), previous={}, report_strategy=lambda: extra.update(strategyIssue="Check the strategies."))
            self.assertEqual([e.rpartition(" · ")[2] for e in errors], ["unknown production rule " + rule] if rule.startswith("old") else [])
            return {**self.CLEAN, "state": "issues" if errors else "clean", "errors": len(errors), **extra}

        moved = self.preview(advice("old/read.py::decide"))
        self.assertEqual(moved.code, 1)
        self.assertEqual(moved.lines[0], "rev does not land as it is: the guard check of the merged tree found 1 error(s)")
        self.assertIn("Check the strategies. They are in llm-dlc/regressions/strategies", moved.lines[1])
        good = self.preview(advice("new/read.py::decide"))
        self.assertEqual((good.code, good.lines), (0, ["bbbbbbbbbbbb  planned, onto cccccccccccc", "  2 commits, 0 errors, integrity passed"]))

    def test_the_answer_says_yes_only_where_the_strict_rule_does(self):
        """That rule is the watcher's own, for the day it lands by itself."""
        from factory.rules import watcher_gates

        one, seal = "d" * 64, watcher_gates.key({})
        facts = dict(request=seal, objects=seal, state="planned", integrity=dict(status="passed", errors=0, commits=1, bindings=1),
                     bindings=[one], custody=[one], heldLine=True, owners=True, resolutions=True)
        row = dict(escape="esc-1", selector="test_a.py::T.test_b", reason="missing marker")
        for change in ({}, dict(state="issues"), dict(state="unknown"), dict(state=None), dict(history="unknown"), dict(issues=[row]),
                       dict(errors=2), dict(errors=None), dict(state="issues", issues=[row], errors=1, history="unknown")):
            with self.subTest(change=change):
                advice = {**self.CLEAN, **change}
                try:
                    watcher_gates.preview(dict(tree="a" * 40), {}, {**facts, "guardAdvice": advice}, [1], {})
                    yes = True
                except watcher_gates.Refusal as said:
                    self.assertEqual(said.reason, "preview.guards")
                    yes = False
                answer = self.preview(advice)
                self.assertEqual((yes, answer.code), (not change, 0 if yes else 1))
                self.assertEqual("esc-1  test_a.py::T.test_b  missing marker" in "\n".join(answer.lines), "issues" in change)
        self.assertIn("could not finish, so nobody knows", self.preview(None).lines[0])
        self.assertEqual(self.preview(None, state="accepted").code, 0, "a landed revision has no preview any more")


class Parity(unittest.TestCase):
    # guards: esc-73221f6cd91d47faa80456236431a888
    def test_a_function_is_found_in_every_form_the_inventory_lists_and_an_absent_one_is_not(self):
        for line in ("pub(crate) fn run(", "pub(super) fn run(", "pub(in crate::agents::git) fn run<T>(", "    pub(super) fn run(",
                     "def run(", "    def run(", "class run:", "run() {"):
            with self.subTest(line):
                self.assertTrue(declared(f"// first\n{line}\n", "run"))
                self.assertFalse(declared(f"// first\n{line}\n", "gone"))
        for line in ("pub(super) fn running(", "pub(super) fn rerun(", "// pub(super) fn run(", "    run();", "use super::run;"):
            with self.subTest(line):
                self.assertFalse(declared(f"{line}\n", "run"))

    # guards: esc-47b6c49d4df84bf48d67b51a7c6e5dd9
    def test_every_action_on_the_list_names_a_function_that_exists(self):
        known, texts = parity.areas(), {}
        for title, rows in known.items():
            self.assertEqual(len({row["action"] for row in rows}), len(rows), title)
            for row in rows:
                self.assertIn(row["itl"], parity.STATES)
                if row["by"] != "a person, by hand":
                    file, name = re.fullmatch(r"`(\S+)` `(\w+)`", row["by"]).groups()
                    if file not in texts:
                        self.assertTrue((ROOT / file).is_file(), row)
                        texts[file] = (ROOT / file).read_text()
                    self.assertTrue(declared(texts[file], name), row)
        self.assertIn(f" of {sum(map(len, known.values()))} actions", parity.show().lines[0])
        with self.assertRaisesRegex(Refused, "there is no area 9. The areas are 1 "):
            parity.show("9")


class Words(unittest.TestCase):
    def test_a_finding_can_be_listed_before_it_names_a_pull_request(self):
        from factory.commands import upstream

        row = {"id": "NT-0123456789", "title": "A lost widget", "outcome": "ask", "alike": 0}
        url = "https://github.com/acme/widgets"
        for suffix, target in (("", "acme/widgets"), ("/pull/7", "acme/widgets #7"), ("/issues/9", "acme/widgets #9")):
            self.assertIn(f"{target}: A lost widget", upstream.line({**row, "url": url + suffix}))

    def test_a_main_branch_warning_reaches_the_text_and_json_from_one_lookup(self):
        from factory.commands import upstream

        row = dict(id="RC-0123456789", step="file", url="https://github.com/acme/widgets/pull/7", case="a/case",
                   claim="count", title="A lost widget", outcome="report", newest="Latest release", alike=0)
        tool = mock.Mock()
        tool.report.return_value = dict(text="Report", cause="a line", notice=dict(who="users", effect="data", input="ordinary"),
                                        wants=None, against="Another reading", to="https://example.org/")
        tool.on_main.return_value = "Check the source first"
        with mock.patch.object(upstream, "view", return_value=[row]), mock.patch.object(upstream, "load", return_value=tool):
            answer = upstream.show(row["id"])
        self.assertIn(tool.on_main.return_value, answer.lines)
        self.assertEqual(answer.data["onMain"], tool.on_main.return_value)
        tool.on_main.assert_called_once_with("a line")

    def test_a_time_is_as_long_as_it_has_to_be(self):
        from datetime import datetime, timezone
        now = datetime(2026, 12, 23, 10, tzinfo=timezone.utc)
        for stamp, said in (("2026-12-23T09:30:12Z", "09:30Z"), ("2026-12-23T01:30:00+02:00", "22 Dec 23:30Z"), (LONG, "2 Jan 2020"), (None, "?"), ("soon", "soon")):
            self.assertEqual(words.when(stamp, now), said)
        self.assertEqual((words.cut("a  b\nc"), words.cut("x" * 9, 5)), ("a b c", "xxxx…"))


if __name__ == "__main__":
    unittest.main()
