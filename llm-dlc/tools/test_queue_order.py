#!/usr/bin/env python3
"""Whose turn it is on the brief queue (queue_order.py), and the commands that change it: `move`, `hold NAME`,
`release`, `archive`, `remove`. The queue files are made up, a commit is recorded and not made, and no run starts.
One test replays what the queue's log recorded.
Run: python3 llm-dlc/tools/test_queue_order.py"""
from __future__ import annotations

import contextlib
import io
import itertools
import json
import os
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from factory.briefs import brief_queue as queue
from factory.briefs import dead_letter
import queue_lock
from factory.briefs import queue_order


def brief(name, state="queued", **fields):
    return {"name": name, "state": state, "source": f"{name}.md", "done": [], "runs": {}, "settings": {}, **fields}


def first(data):
    """The brief with the turn, in a queue whose briefs share one workspace."""
    return next(iter(queue_order.turns(data)), None)


SET_UP = dict(state="setup", done=["setup-start", "setup-land", "notes"], runs={"setup": "first-setup"})


class Turns(unittest.TestCase):
    def test_a_brief_that_began_keeps_its_turn_until_it_is_done_moved_back_or_set_aside(self):
        began, second, third = brief("first", **SET_UP), brief("second"), brief("third")
        named = lambda *rows: {"entries": list(rows)}
        self.assertIsNone(first(named(brief("old", "done"), brief("gone", "removed"))))
        self.assertIs(first(named(second, third)), second)
        ahead = named(second, began, third)
        self.assertIs(first(ahead), began, "a brief put before the one at work waits for it")
        self.assertEqual([e["name"] for e in queue_order.before(ahead, third)], ["first", "second"])
        self.assertEqual((queue_order.before(ahead, began), queue_order.waits(ahead, began)), ([], None))
        began["parked"] = {"at": "then", "by": "a test"}
        self.assertIs(first(ahead), second, "moved back: its place decides, as for one that has not begun")
        self.assertIn("first was moved back in the queue and waits behind second", queue_order.waits(ahead, began))
        second["state"] = "done"
        self.assertIs(first(ahead), began)
        self.assertIsNone(queue_order.waits(ahead, began), "it has the turn again")

    def test_each_workspace_has_a_turn_of_its_own(self):
        there = {"settings": {"workspace": "stream-2"}}
        one, two, three, four = brief("one"), brief("two", **there), brief("three"), brief("four", **there)
        data = {"entries": [one, two, three, four]}
        shared = queue_order.workspace(data, one)
        names = lambda rows: [e["name"] for e in rows]
        self.assertEqual(queue_order.named(data), {"current": "one", "turns": {shared: "one", "stream-2": "two"}})
        self.assertEqual((queue_order.ahead(data, three), queue_order.ahead(data, two)), (one, None))
        self.assertEqual(names(queue_order.before(data, four)), ["one", "two", "three"], "of every workspace: any may hold the queue")
        four["runs"] = {"domain": "four"}
        self.assertEqual(names(queue_order.turns(data)), ["one", "four"], "it has begun, and keeps the turn of its own workspace")
        four["parked"] = {"at": "then", "by": "a test"}
        self.assertEqual(queue_order.waits(data, four), "four was moved back in the queue and waits behind two")
        two["state"] = four["state"] = "done"
        self.assertEqual(queue_order.named(data), {"current": "one"}, "with one workspace a report names one brief, as ever")

    def test_an_interrupted_run_is_suspended_only_while_nothing_touched_it(self):
        entry = brief("first", "domain", generation=2, runs={"domain": "first"}, parked={"run": "first", "receipt": "r"})
        run = {"endedLegReceipt": "r", "stopAsked": {"at": "then"}, "memberGeneration": 2}
        self.assertTrue(queue_order.suspended(entry, run))
        for changed in ({"name": "other"}, {"endedLegReceipt": "later"}, {"stopAsked": None}, {"memberGeneration": 3}):
            self.assertFalse(queue_order.suspended(entry, {**run, **changed}), changed)
        for changed in ({"parked": {"at": "then"}}, {"runs": {"domain": "other"}}, {"done": ["review-start"]}, {"runs": {"review": "r"}}, {"state": "review"}):
            self.assertFalse(queue_order.suspended({**entry, **changed}, run), changed)


class TheRecordedStarts(unittest.TestCase):
    """What the queue's own log says from the last case of the old assembly line (2026-12-12) to 2026-12-22, replayed against
    the order of today. The queue still worked in families then (llm-dlc/retired.md). A family's park counts as `hold NAME`
    of its briefs, and its end as `release NAME`. The input is a file of its own (`record`), so a new decision changes nothing."""

    FIXED = Path(__file__).with_name("fixtures") / "recorded-starts.json"
    SINCE, UNTIL = "2026-12-12T01", "2026-12-22T17"
    MOVED = ("add", "move", "start", "transition")
    # One waited for the user's word all that time. The other was a blocked case of the old line, archived on 12-14.
    OUT_OF_TURN = {"apache-kafka-30-pr-project-affinity", "pr-json-java-1078-88baa33522f2-brief"}

    @classmethod
    def record(cls, revision):
        """Write the input again from the log in REVISION, a full commit ID. The file names the one it came from. No test calls
        this. From llm-dlc/tools: python3 -c "import test_queue_order as t; t.TheRecordedStarts.record('REVISION')" """
        state = queue.queue_state
        with tempfile.TemporaryDirectory() as folder:
            log = subprocess.run(["git", "archive", revision, state.JOURNAL, state.JOURNAL_DIR], cwd=queue.REPO, capture_output=True, check=True)
            subprocess.run(["tar", "-x", "-C", folder], input=log.stdout, check=True)
            rows = [row for row in state.journal_rows(Path(folder)) if row["time"] < cls.UNTIL]
        # One save writes a row for each brief it changed: what ended counts before what started.
        saves = itertools.groupby(rows, key=lambda row: str(row.get("id") or id(row)).split("/")[0])
        # The log of the first weeks does not say how every brief ended. One that nothing touched in this time had.
        acted = {row.get("name") for row in rows if row["time"] >= cls.SINCE and row["action"] in cls.MOVED} - {None}
        used = {*cls.MOVED, "done", "remove", "dead-letter", "archive-dead-letter", "release"}
        fixed = []
        for _, save in saves:
            for row in sorted(save, key=lambda row: cls.started(row) is not None):
                if row["action"] in used and row.get("name") in acted or row["action"] in ("family-parked", "family-unparked"):
                    fact = {"time": row["time"][:16], **{key: row[key] for key in ("action", "name", "family", "position", "other") if row.get(key)}}
                    if row["action"] == "family-parked":
                        fact["landed"] = (row.get("until") or {}).get("landed")
                    if row["action"] == "transition":
                        fact.update(started=cls.started(row), after={key: row["after"][key] for key in ("done", "runs", "state") if key in row["after"]})
                    fixed.append(json.dumps(fact))
        cls.FIXED.write_text(f'{{"revision": "{revision}", "rows": [\n' + ",\n".join(fixed) + "\n]}\n")

    @staticmethod
    def started(row):
        """The phase a row starts, or None. A brief of that time could also start by being written, which is gone."""
        steps = row["operations"] if row["action"] == "transition" and row["name"] else ()
        return next((step["args"]["phase"] for step in steps if step["event"] == "phase-start"), None)

    def test_the_order_of_today_picks_every_brief_that_was_started_but_in_one_episode(self):
        rows = json.loads(self.FIXED.read_text())["rows"]
        acted = {row.get("name") for row in rows} - self.OUT_OF_TURN
        family = {row["name"]: row["family"] for row in rows if row["action"] == "start" and row.get("family")}
        entries, by, parks, same, other = [], {}, {}, 0, []

        def place(entry, position, beside):
            if entry in entries:
                entries.remove(entry)
            # Use the same placement as add and move. A missing neighbor lies outside this replay.
            if position in ("before", "after") and by.get(beside) not in entries:
                position = None
            queue.placed(entries, entry, position, beside)

        for row in rows:
            action, name, after = row["action"], row.get("name"), row.get("after")
            if action == "add" and name in acted:
                by[name] = brief(name)
                place(by[name], row.get("position"), row.get("other"))
            elif action == "family-parked":
                parks[row["family"]] = row["landed"]
            elif action == "family-unparked":
                parks.pop(row["family"], None)
            if not (entry := by.get(name)):
                continue
            if action == "move":
                place(entry, row["position"], row.get("other"))
            elif action in ("done", "remove", "dead-letter", "archive-dead-letter"):
                entry.update(state="done", aside=action == "dead-letter")
            elif action == "release" and entry.pop("aside", None):
                entry["state"] = "queued"
            elif action == "transition":
                if row["time"] >= self.SINCE and (phase := row["started"]) not in (None, "generate"):
                    parks = {key: until for key, until in parks.items() if by.get(until, {}).get("state") != "done"}
                    now = first({"entries": [e for e in entries if family.get(e["name"], e["name"]) not in parks]})
                    same += now is entry
                    other += [] if now is entry else [(row["time"][:16], name, phase, now["name"])]
                entry.update({key: after[key] for key in ("done", "runs") if key in after})
                if "state" in after and not entry.get("aside"):
                    entry["state"] = after["state"]
        # One episode of 2026-12-15: families passed over briefs that carried stale start problems and started two others
        # out of the user's order, until the watcher put it right by hand. Today the brief whose turn it is keeps it.
        self.assertEqual(other, [("2026-12-15T17:28", "boot-u06-u10-json-conversion", "setup", "proof-backlog-stages-2-3"),
                                 ("2026-12-15T17:31", "boot-u11-u15-messages", "setup", "boot-u06-u10-json-conversion"),
                                 ("2026-12-15T17:32", "boot-u11-u15-messages", "domain", "boot-u06-u10-json-conversion"),
                                 ("2026-12-15T18:03", "maintenance-operations", "domain", "boot-u06-u10-json-conversion")])
        self.assertEqual(same, 84)


class Places(unittest.TestCase):
    """Where a brief that was set aside returns to (dead_letter.py)."""

    @staticmethod
    def put(data, name):
        entry = next(e for e in data["entries"] if e["name"] == name)
        return dead_letter.put(data, entry, {"kind": "person", "why": "a look"}, commit="c", at="then", hold={})

    @staticmethod
    def back(data, name):
        dead_letter.back(data, dead_letter.find(data, name)[1], at="now", commit="c", why="released")

    def test_two_and_three_briefs_come_back_in_their_order_whatever_was_set_aside_or_released_first(self):
        wrong, tried = [], 0
        for queued, many in (("abcde", 2), ("abcde", 3), ("abc", 3)):
            for names in itertools.combinations(queued, many):
                # Each brief is named twice: the first time it is set aside, the second time it is released.
                for steps in set(itertools.permutations(names * 2)):
                    data = {"entries": [brief(name) for name in queued]}
                    for n, name in enumerate(steps):
                        (self.back if name in steps[:n] else self.put)(data, name)
                        order = "".join(e["name"] for e in data["entries"])
                        if order != "".join(sorted(order)):
                            wrong.append((queued, "".join(steps), order))
                            break
                    tried += 1
        self.assertEqual((wrong[:5], len(wrong)), ([], 0), f"of {tried}")
        self.assertEqual(tried, 10 * 6 + 10 * 90 + 90)

    def test_an_append_while_every_brief_is_set_aside_stays_last_in_either_release_order(self):
        for held in ("ab", "ba"):
            for released in ("ab", "ba"):
                with self.subTest(held=held, released=released):
                    data = {"entries": [brief("a"), brief("b")]}
                    for name in held:
                        self.put(data, name)
                    data["entries"].append(brief("new"))
                    for name in released:
                        self.back(data, name)
                        self.assertEqual(data["entries"][-1]["name"], "new")
                    self.assertEqual([e["name"] for e in data["entries"]], ["a", "b", "new"])

    def test_a_place_counts_from_its_neighbors_also_when_they_moved_or_are_gone(self):
        data = {"entries": [brief(name) for name in "abcde"]}
        for name in "bcd":
            self.put(data, name)
        a, e = data["entries"]
        data["entries"] = [e, a, brief("new")]  # a moved back, and a brief was added behind it
        self.back(data, "d")
        self.assertEqual([e["name"] for e in data["entries"]], ["e", "a", "d", "new"], "behind a, where b and c belong too")
        self.back(data, "b")
        self.back(data, "c")
        self.assertEqual([e["name"] for e in data["entries"]], ["e", "a", "b", "c", "d", "new"])
        # Neither neighbor is known any more: its number in the queue has to do.
        self.put(data, "c")
        for entry in data["deadLetter"]:
            entry["deadLetter"]["position"].update(after="gone", before="gone too")
        self.back(data, "c")
        self.assertEqual([e["name"] for e in data["entries"]], ["e", "a", "b", "c", "d", "new"])


class QueueFile(unittest.TestCase):
    """A queue file of the test's own, and the commands as a person or a session gives them."""

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for folder in ("loop-summaries", "loops"):
            (self.root / "llm-dlc" / folder).mkdir(parents=True)
        self.commits, self.running, self.person, self.released = [], set(), False, []
        self.write([brief("first", **SET_UP), brief("second"), brief("third")])
        for p in (mock.patch.object(queue, "commit", lambda root, paths, title, body: self.commits.append((title, list(paths)))),
                  mock.patch.object(queue.run_common, "enclosing_loop", lambda *a: None),  # the watcher asks, also when a run's agent tests
                  mock.patch.object(queue, "line", lambda root: "line-1"),
                  mock.patch.object(queue, "run_state", lambda root, run, data=None: "running" if run in self.running else "stopped"),
                  mock.patch.object(queue.single_run, "person_at_terminal", lambda: self.person),
                  mock.patch.object(queue.machine_budget, "HostBudget", lambda root: SimpleNamespace(release=self.released.append))):
            self.enterContext(p)

    def write(self, entries, **fields):
        (self.root / queue.QUEUE).write_text(json.dumps({"defaults": {}, "entries": entries, **fields}))

    def data(self):
        return json.loads((self.root / queue.QUEUE).read_text())

    def order(self):
        return [e["name"] for e in self.data()["entries"]]

    def logged(self):
        return [row for row in map(json.loads, queue.queue_state.journal_lines(self.root)) if row["action"] != "transition"]

    def run_queue(self, *args, status=0):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(queue.main(list(args), root=self.root), status, err.getvalue())
        return json.loads(out.getvalue()) if out.getvalue().lstrip().startswith(("{", "[")) else out.getvalue() + err.getvalue()


class EndedReview(QueueFile):
    """A review that a provider's filter stopped in round 2 of 3, and the person who ends it there (VF-061)."""
    BASE, HEAD, SESSION, RUN = "a" * 40, "b" * 40, "0a0a0a0a-1111-4222-8333-444455556666", "first-review"
    EVENTS = [{"type": "cycle-start", "cycle": 1}, {"type": "run", "cycle": 1, "commit": "madeupchange"}, {"type": "decided", "cycle": 1, "committed": "yes"},
              {"type": "cycle-start", "cycle": 2}, {"type": "ended"}]
    END = ("release", "first", "--end-review", "--reason", "my exception")

    def setUp(self):
        super().setUp()
        self.record = queue.single_run.Run(self.root, self.RUN)
        self.record.dir.mkdir(parents=True)
        self.record.update(session=self.SESSION, workspace="ws", cycles=3, review={"head": self.BASE, "domainRun": "first"})
        self.said(self.EVENTS)
        blocker = {"kind": "policy", "policy": "provider-filter-stop", "stage": "review", "step": None, "why": "stopped in round 2 of 3"}
        hold = {"since": "2026-12-25T16:00:00Z", "by": "a session", "reason": blocker["why"], "policy": blocker["policy"]}
        aside = {"blocker": blocker, "since": hold["since"], "commit": "line-1", "position": {"index": 0, "after": None, "before": "second"}, "hold": hold}
        self.write([brief("second")], version=1, flaggedSessions={self.SESSION: {"entry": "first", "at": hold["since"], "why": blocker["why"]}}, deadLetter=[
            brief("first", "review", done=["domain-start", "review-start"], runs={"domain": "first", "review": self.RUN}, deadLetter=aside,
                  history=[{"at": hold["since"], "action": "dead-lettered", "blocker": blocker, "commit": "line-1", "hold": hold}])])
        self.states, self.parents, self.writer = {"first": "stopped", self.RUN: "stopped"}, [self.HEAD], mock.Mock(return_value=None)
        for p in (mock.patch.object(queue, "run_state", lambda root, run, data=None: self.states.get(run, "none")),
                  mock.patch.object(queue.run_common, "workspaces", lambda root: {"ws": self.root}),
                  mock.patch.object(queue.run_common, "working_parents", lambda folder: list(self.parents)),
                  mock.patch.object(queue.landing, "is_ancestor", lambda folder, a, b: (a, b) == (self.BASE, self.HEAD)),
                  mock.patch("factory.base.person.actor", lambda: {"kind": "person", "known": "terminal"}),
                  mock.patch("factory.landing.writer_workspace.configured", self.writer)):
            self.enterContext(p)

    def said(self, rows):
        (self.record.dir / "events.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))

    def refused(self, why, *command):
        before = (self.root / queue.QUEUE).read_bytes()
        self.assertIn(why, self.run_queue(*(command or self.END), status=1))
        self.assertEqual(((self.root / queue.QUEUE).read_bytes(), self.logged(), self.commits), (before, [], []))

    def test_only_a_person_at_an_ordinary_terminal_ends_it(self):
        self.refused("a person's call")
        self.refused("neither retried nor rerouted", "release", "first")
        before = (self.root / queue.QUEUE).read_bytes()
        would = self.run_queue(*self.END, "--dry-run")["wouldEndReview"]
        self.assertEqual((would["run"], would["finished"], would["planned"], would["head"]), (self.RUN, 1, 3, self.HEAD))
        self.assertEqual(((self.root / queue.QUEUE).read_bytes(), self.logged(), self.commits), (before, [], []))
        self.person = True  # a service, an agent or a run with a terminal of its own
        for asks in ("service", "agent", "unknown"):
            with mock.patch("factory.base.person.actor", lambda: {"kind": asks}):
                self.refused("and this is " + asks)
        with mock.patch.object(queue.run_common, "enclosing_loop", lambda *a: "a-loop"), mock.patch.dict(os.environ, {queue.run_common.NESTED_RUN_OK: "allow"}):
            self.refused("inside the loop a-loop")

    def test_the_plain_release_and_other_holds_know_no_exception(self):
        self.person = True
        self.refused("neither retried nor rerouted", "release", "first")
        for command in (("release", "first", "--end-review"), ("release", "first", "--reason", "x"), ("release", "first", "--dry-run")):
            self.refused("belong to it alone", *command)

    def cannot(self, why, data=None):
        with self.assertRaisesRegex(queue.Problem, why):
            data = data or self.data()
            queue.stopped_review(self.root, data, data["deadLetter"][0])

    def test_every_condition_is_asked_for(self):
        self.assertEqual(queue.stopped_review(self.root, self.data(), self.data()["deadLetter"][0])["finished"], 1)
        for why, change in (("no provider's filter stopped it", lambda data, e: e["deadLetter"].update(blocker={"kind": "person", "stage": "review", "why": "x"})),
                            ("not in its review", lambda data, e: e["deadLetter"]["blocker"].update(stage="domain")), ("not in its review", lambda data, e: e.update(state="domain")),
                            ("not flagged", lambda data, e: data.pop("flaggedSessions")), ("final pass has begun", lambda data, e: e["runs"].update(final="first-final"))):
            data = self.data()
            change(data, data["deadLetter"][0])
            self.cannot(why, data)
        for why, change, back in (("final pass has begun", lambda: self.states.update({"first-final": "stopped"}), lambda: self.states.pop("first-final")),
                                  ("is running, not stopped", lambda: self.states.update({self.RUN: "running"}), lambda: self.states.update({self.RUN: "stopped"})),
                                  ("finished no round", lambda: self.said(self.EVENTS[3:]), lambda: self.said(self.EVENTS)),
                                  ("no round of it is committed", lambda: self.parents.__setitem__(0, self.BASE), lambda: self.parents.__setitem__(0, self.HEAD)),
                                  ("no round of it is committed", lambda: self.parents.append(self.BASE), lambda: self.parents.pop()),
                                  ("no round of it is committed", lambda: self.record.update(workspace="gone"), lambda: self.record.update(workspace="ws"))):
            change()
            self.cannot(why)
            back()
        self.writer.return_value = object()
        with mock.patch("factory.briefs.writer_runs.check_finished_review", side_effect=ValueError("made up")):
            self.cannot("its record does not fit the queue .made up.")
        data = self.data()
        data["deadLetter"][0]["deadLetter"]["archive"] = {"outcome": "policy-held", "reason": "x", "at": "then", "by": "a test"}
        (self.root / queue.QUEUE).write_text(json.dumps(data))
        self.refused("it is archived", *self.END, "--dry-run")

    # guards: esc-20ee44dc96364e64835beeadbf12ca5b
    def test_a_round_that_finished_must_have_made_a_commit(self):
        start, stopped = {"type": "cycle-start", "cycle": 1}, self.EVENTS[3:]
        for commit, committed, counts in (("none", "no", False), ("madeupchange", "yes", True), (None, "yes", True), ("madeupchange", None, True)):
            rows = [start, *([{"type": "run", "cycle": 1, "commit": commit}] if commit else []), *([{"type": "decided", "cycle": 1, "committed": committed}] if committed else [])]
            self.said(rows + stopped)  # the workspace's head has a commit in each case: the stopped round may have made it
            if counts:
                self.assertEqual(queue.stopped_review(self.root, self.data(), self.data()["deadLetter"][0])["finished"], 1)
            else:
                self.cannot("no round that it finished made a commit")
        idle, third = [start, {"type": "decided", "cycle": 1, "committed": "no"}], {"type": "cycle-start", "cycle": 3}
        self.said([*idle, {**start, "cycle": 2}, {"type": "decided", "cycle": 2, "committed": "yes"}, third, self.EVENTS[-1]])
        self.assertEqual(queue.stopped_review(self.root, self.data(), self.data()["deadLetter"][0])["finished"], 2, "a round without a commit has finished too")

    # guards: esc-785c1f015d844705b0e278ed63bd3628
    def test_a_trial_run_stores_nothing_with_the_writer_either(self):
        import hashlib
        from factory.briefs import writer_runs
        text, folder = b"# First\n", self.root / "run-inputs"
        (self.root / "first-copy.md").write_bytes(text)
        folder.mkdir()
        digest, chosen = hashlib.sha256(text).hexdigest(), {"command": None, "generation": 0}
        ledger = SimpleNamespace(selected=lambda group: chosen, command=lambda _: {"payload": {"digest": digest}}, issue=mock.Mock(side_effect=AssertionError("it wrote")))
        self.writer.return_value = SimpleNamespace(directory=folder.parent, ledger=lambda: contextlib.nullcontext(ledger))
        self.enterContext(mock.patch.object(writer_runs, "_finished_review", lambda *a: {"initialHead": self.BASE, "brief": a[-1]}))
        data = self.data()
        data["deadLetter"][0]["copy"] = "first-copy.md"
        inputs = lambda: {path.name: path.read_bytes() for path in folder.iterdir()}
        brief_ = {"digest": digest, "copy": "first-copy.md", "generation": 0}
        for approved, stored, command, why in ((brief_, None, None, "the text of its approved brief is missing"), (None, None, None, "approval of its brief is not on record"),
                                               (None, None, "approved", None), (brief_, b"altered", None, "differs from its digest"), (brief_, text, None, None)):
            data["deadLetter"][0].update(approvedBrief=approved) if approved else data["deadLetter"][0].pop("approvedBrief", None)
            chosen["command"] = command
            if stored:
                (folder / digest).write_bytes(stored)
            (self.root / queue.QUEUE).write_text(json.dumps(data))
            before = inputs()
            if why:
                self.refused(why, *self.END, "--dry-run")
            else:
                stands = (self.root / queue.QUEUE).read_bytes()
                self.assertEqual(self.run_queue(*self.END, "--dry-run")["wouldEndReview"]["finished"], 1)
                self.assertEqual(((self.root / queue.QUEUE).read_bytes(), self.logged(), self.commits), (stands, [], []))
            self.assertEqual(inputs(), before)

    def test_the_record_says_for_good_what_happened_and_it_can_be_taken_back(self):
        self.person, before = True, self.data()
        out = self.run_queue(*self.END)
        self.assertIn(f"next --finished {self.RUN}", out["next"])
        entry = self.data()["entries"][0]
        self.assertEqual((entry["name"], entry["state"], "deadLetter" in entry, entry["settings"]), ("first", "review", False, before["deadLetter"][0]["settings"]))
        stop, ended = entry["history"][-2:]
        self.assertEqual((stop["action"], stop["blocker"]["policy"], stop["blocker"]["why"]), ("unblocked", "provider-filter-stop", "stopped in round 2 of 3"))
        self.assertEqual({k: ended[k] for k in ("action", "run", "finished", "planned", "reason", "stop")},
                         {"action": "review-ended", "run": self.RUN, "finished": 1, "planned": 3, "reason": "my exception", "stop": "stopped in round 2 of 3"})
        self.assertIn("person", ended["by"])
        self.assertRegex(dead_letter.told_of(ended), f"stopped {self.RUN} in round 2 of 3. A person.* ended the review there, so rounds 2 to 3 never finished")
        self.assertEqual(self.data()["flaggedSessions"], before["flaggedSessions"], "the stopped session stays flagged")
        self.assertEqual(self.logged()[-1]["reviewEnded"]["reason"], "my exception")
        self.person = False
        self.run_queue("hold", "first", "--policy", "provider-filter-stop", "--reason", "taken back")
        self.assertIn("neither retried nor rerouted", self.run_queue("release", "first", status=1))
        self.assertIn("review-ended", [row["action"] for row in self.data()["deadLetter"][0]["history"]], "a later hold erases nothing")

    # guards: esc-a1150f8d8e694f489149a7594e72f875
    def test_the_author_gets_the_final_pass_even_if_the_review_only_wrote_notes(self):
        run = {"first": {"workspace": "ws"}, self.RUN: {"workspace": "ws", "review": {"head": self.BASE, "domainRun": "first"}}}
        for ended, starts in (([], 0), ([{"action": "review-ended", "run": "an-earlier-review"}], 0), ([{"action": "review-ended", "run": self.RUN}], 1)):
            entry = {**brief("first", "review", runs={"domain": "first", "review": self.RUN}), "copy": "brief.md", "history": ended,
                     "reviewNote": {"status": "warning", "run": self.RUN}}
            with (mock.patch.object(queue.single_run, "Run", lambda root, name: SimpleNamespace(name=name, read=lambda: run.get(name, {}))),
                  mock.patch.object(queue, "_review_parents", return_value=[self.HEAD]),
                  mock.patch.object(queue.final_review, "reason_to_skip", return_value="the reviewer changed only review notes"),
                  mock.patch.object(queue.final_review, "escape_summary", return_value="none"), mock.patch.object(queue, "_bind_final"),
                  mock.patch.object(queue, "_launch_final") as start, mock.patch.object(queue, "_final_note") as skip):
                queue._start_final_step(self.root, {}, entry, True)
            self.assertEqual((start.call_count, [call.args[2] for call in skip.call_args_list]), (starts, [] if starts else ["skipped"]), skip.call_args)

    def test_the_final_pass_goes_to_the_author_and_leaves_the_other_brief_alone(self):
        author, final = {"session": "author", "client": "claude", "model": "made-up", "effort": "high", "memory": "none", "workspace": "ws"}, "first-final"
        queue.single_run.Run(self.root, "first").dir.mkdir(parents=True)
        queue.single_run.Run(self.root, "first").update(**author)
        data, order = self.data(), []
        entry = {k: v for k, v in data.pop("deadLetter")[0].items() if k != "deadLetter"}
        entry.update(copy="brief.md", reviewNote={"status": "warning", "run": self.RUN, "reason": "rounds 2 to 3 never finished"})
        entry["history"].append({"action": "review-ended", "run": self.RUN, "at": "then"})
        data["entries"].insert(0, entry)
        before = json.loads(json.dumps(data))

        def started(root, command, name, *args):
            given = dict(zip(args[::2], args[1::2]))
            order.append((command, name, given["--session"], given["--workspace"], entry["state"]))
            run = queue.single_run.Run(root, name)
            run.dir.mkdir(parents=True)
            run.update(**{**author, "session": given["--session"]}, queue=json.loads(given["--queue-record"]))
            self.states[name] = "running"
            self.assertIn("rounds 2 to 3 never finished", given["--prompt"])
            return {}

        with (mock.patch.object(queue, "run_tool", started), mock.patch.object(queue, "session_holder", return_value=None), mock.patch.object(queue, "_review_parents", return_value=[self.HEAD]),
              mock.patch.object(queue.final_review, "reason_to_skip", return_value="only notes"), mock.patch.object(queue.final_review, "escape_summary", return_value="none")):
            out = queue._start_final_step(self.root, data, entry, True)
        self.assertEqual(order, [("start", final, "author", "ws", "review")], "once, and the queue binds it afterwards")
        self.assertEqual((out.get("started"), out.get("session"), entry["state"], entry["runs"]), (final, "author", "final", {"domain": "first", "review": self.RUN, "final": final}), out)
        self.assertEqual(out["ranWith"]["finalReview"], {"domainRun": "first", "reviewRun": self.RUN, "base": self.BASE, "head": self.HEAD})
        self.assertEqual((data["entries"][1:], data["flaggedSessions"], entry["history"][:2]), (before["entries"][1:], before["flaggedSessions"], before["entries"][0]["history"]))

    # guards: esc-a026763c19504d218c43e18b7106257e
    def test_an_old_ticket_of_another_run_does_not_start_the_flagged_session(self):
        import hashlib
        from factory.briefs import writer_runs
        folder = self.root / "run-inputs"
        folder.mkdir()
        data = self.data()
        data["entries"].append({**{k: v for k, v in data["deadLetter"][0].items() if k != "deadLetter"}, "name": "ended", "runs": {"domain": "ended", "review": "ended-review"},
                                "settings": {"workspace": "ws"}, "history": [{"action": "review-ended", "run": "ended-review", "at": "then"}]})
        for args, extra, starts in (({"session": self.SESSION}, None, False), ({"session": None}, {"review": {"domainRun": "first"}}, False),
                                    ({"session": None, "workspace": "ws"}, {"review": {"domainRun": "a made-up name"}}, False), ({"session": "clean"}, None, True)):
            raw = json.dumps({"args": args, "extra": extra, "inputs": {}}).encode()
            digest = hashlib.sha256(raw).hexdigest()
            (folder / digest).write_bytes(raw)
            ticket = {"id": "old", "state": "recorded", "answer": None, "payload": {"run": "another", "phase": "domain", "envelope": digest}}
            ledger = contextlib.nullcontext(SimpleNamespace(command=lambda _: ticket))
            blocked = lambda *a, seen: seen.update(queue=data)  # its record names no session, so nothing speaks against it
            with (mock.patch.object(writer_runs, "blocked", blocked), mock.patch.object(writer_runs.launch_look, "look"),
                  mock.patch.object(writer_runs.launch_look, "kept", lambda *a: contextlib.nullcontext({})),
                  mock.patch.object(queue.single_run, "_start", return_value=1) as start):
                with self.assertRaisesRegex(ValueError, "controller refused" if starts else "never continued|gets no other review"):
                    writer_runs._drive(None, SimpleNamespace(root=self.root, directory=self.root, ledger=lambda: ledger), ticket)
            self.assertEqual(start.call_count, int(starts))

    def test_a_ticket_of_the_same_work_goes_on_and_starts_once(self):
        """The author's final pass starts after the stop, and what a ticket has done already is only reported, also for the flagged run."""
        import hashlib
        from factory.briefs import writer_runs
        folder, order = self.root / "run-inputs", []
        receipt = lambda run: {"id": f"receipt of {run}", "kind": "AgentLegEnded", "run": run}
        folder.mkdir()
        raw = json.dumps({"args": {"session": "author", "workspace": "ws"}, "extra": None, "inputs": {}}).encode()
        (folder / hashlib.sha256(raw).hexdigest()).write_bytes(raw)
        entry = self.data()["deadLetter"][0]
        data = {"entries": [{**{k: v for k, v in entry.items() if k != "deadLetter"}, "history": [{"action": "review-ended", "run": self.RUN, "at": "then"}]}], "flaggedSessions": self.data()["flaggedSessions"]}
        tickets = {"final": {"id": "final", "state": "recorded", "answer": None, "payload": {"run": "first-final", "phase": "final", "entry": "first", "envelope": hashlib.sha256(raw).hexdigest()}},
                   "review": {"id": "review", "state": "completed", "answer": receipt(self.RUN), "payload": {"run": self.RUN, "phase": "review", "entry": "first"}}}
        ledger = SimpleNamespace(command=tickets.get, transaction=contextlib.nullcontext, answer=lambda key, state, answer: (order.append(("answered", key)), tickets[key].update(state=state, answer=answer)))
        authority = SimpleNamespace(root=self.root, directory=self.root, ledger=lambda: contextlib.nullcontext(ledger))

        def start(run, args, extra, ticket):
            order.append((run.name, args.session, args.workspace, ticket[1]["id"]))
            tickets["final"].update(state="started", answer={"pid": 1})
            print(json.dumps({"run": run.name, "pid": 1}))
            return 0

        before = (self.root / queue.QUEUE).read_bytes()
        with (mock.patch.object(writer_runs, "blocked", lambda *a, seen: (order.append("asked"), seen.update(queue=data))[1]), mock.patch.object(writer_runs.launch_look, "look"),
              mock.patch.object(writer_runs.launch_look, "kept", lambda *a: contextlib.nullcontext({})), mock.patch.object(queue.queue_state, "read", return_value=data),
              mock.patch.object(queue.single_run, "_start", start)):
            drive = lambda name: writer_runs._drive(None, authority, tickets[name])
            self.assertEqual(drive("final"), {"run": "first-final", "pid": 1})
            self.assertEqual(order, ["asked", ("first-final", "author", "ws", "final"), ("answered", "final")])
            self.assertEqual(drive("final"), {"run": "first-final", "pid": 1}, "the same reply")
            tickets["final"].update(state="completed", answer=receipt("first-final"))
            self.assertEqual((drive("final"), drive("review")), (receipt("first-final"), receipt(self.RUN)), "each its own")
        self.assertEqual((len(order), (self.root / queue.QUEUE).read_bytes()), (3, before), "nothing starts or is written a second time")

    def test_a_flagged_session_starts_nothing_whoever_asks(self):
        from factory.briefs import writer_runs
        data = {"entries": [], "flaggedSessions": {"bad": {"entry": "stopped", "at": "then", "why": "filter stop"}}}
        run = queue.single_run.Run(self.root, "stopped-review")
        for record, args in (({"session": "bad"}, {}), ({}, {"session": "bad"}), ({"session": "clean"}, {"session": "bad"})):
            with self.assertRaisesRegex(ValueError, "never continued, retried or given to another"):
                writer_runs._register(None, None, run, SimpleNamespace(**args), record, data, {"phase": "review"}, extra=None, generation=None, dependency=None)
        run.dir.mkdir(parents=True)
        run.update(session="bad", launchIntent="old")
        ledger = SimpleNamespace(selected=lambda what: {"command": "ticket" if what == "run/stopped-review" else None, "generation": 0})
        ticket = {"id": "ticket", "aggregate": "run/stopped-review", "payload": {"phase": "review", "entry": "stopped"}}
        with mock.patch.object(queue.queue_state, "read", return_value=data):
            self.assertIn("never continued", writer_runs.blocked(SimpleNamespace(mode=lambda: {"mode": "active"}), ledger, run, ticket), "nor a ticket from before the stop")
            with mock.patch.object(queue.single_run, "_start", side_effect=AssertionError("it started")), mock.patch("factory.landing.writer_workspace.configured", return_value=None):
                self.assertIn("never continued", self.start("stopped-review"))
        self.assertIsNone(queue.queue_state.flag_refusal(data, "clean", "x"))
        self.assertIsNone(queue.queue_state.flag_refusal(data, None, "x"))
        run.update(loop={"status": 1})
        advice = queue.ended_run(self.root, "stopped-review", "the usual", data)["next"]
        self.assertNotIn("single_run.py start", advice)
        self.assertIn("next --finished stopped-review", advice)

    def test_no_other_review_of_the_stopped_work_starts_until_it_has_landed(self):
        ended = {"action": "review-ended", "run": "first-review", "finished": 1, "planned": 3, "by": "a person", "at": "then"}
        aside = {"blocker": {"kind": "policy", "policy": "provider-filter-stop", "stage": "review", "why": "x"}}
        entry = lambda **more: brief("first", "review", runs={"domain": "first", "review": "first-review"}, settings={"workspace": "ws"}, **more)
        other = brief("other", "domain", runs={"domain": "other"}, settings={"workspace": "ws-2"})
        ask = lambda row, queue={}, review=None, workspace=None: dead_letter.start_refusal(
            {"defaults": {}, "entries": [other] + [row] * ("deadLetter" not in row), "deadLetter": [row] * ("deadLetter" in row)}, "fresh", None, queue, review, workspace)
        by_domain, by_entry = dict(review={"domainRun": "first"}), dict(queue={"phase": "review", "entry": "first"})
        for row in (entry(history=[ended]), entry(deadLetter=aside), entry(deadLetter=aside, history=[ended])):
            for asked in (by_domain, by_entry):
                self.assertIn("The work gets no other review", ask(row, **asked))
        released = entry(history=[ended])
        self.assertIn("a person ended it there", ask(released, review={"domainRun": "a made-up name"}, workspace="ws"), "its workspace has its work")
        for asked in (dict(queue={"phase": "final", "entry": "first"}, workspace="ws"), dict(queue={"phase": "domain", "entry": "first"}, workspace="ws"),
                      dict(review={"domainRun": "other"}, workspace="ws-2"), dict(queue={"phase": "review", "entry": "other"})):
            self.assertIsNone(ask(released, **asked), asked)
        self.assertIsNone(ask(entry(deadLetter=aside), review={"domainRun": "another"}, workspace="ws"), "set aside, it doesn't keep its workspace")
        for row in (entry(), {**released, "state": "done"}):
            self.assertIsNone(ask(row, **by_domain, workspace="ws"))

    def start(self, name):
        with contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertEqual(queue.single_run.main(["start", name], root=self.root), 1)
        return said.getvalue()


class UnreadRuns(QueueFile):
    """The commands that take a brief out of its place, with the real reader of its runs' states."""
    COMMANDS = (("hold", "first", "--reason", "a look"), ("move", "first", "--after", "second"), ("remove", "first"))
    FILTER = ("hold", "first", "--policy", "provider-filter-stop", "--reason", "made up")

    def setUp(self):
        real = queue.run_state
        super().setUp()
        self.enterContext(mock.patch.object(queue, "run_state", real))
        self.record = queue.single_run.Run(self.root, "first-setup")
        self.at_work = {"session": "s", "loop": {"pid": os.getpid()}}
        self.record.update(**self.at_work)

    def refused(self, *command):
        before = (self.root / queue.QUEUE).read_bytes()
        said = self.run_queue(*command, status=1)
        self.assertEqual(((self.root / queue.QUEUE).read_bytes(), self.released, self.logged(), self.commits), (before, [], [], []), command)
        return said

    # guards: esc-3bffa76fe65249aabe30ae7aa4c7b6b2
    def test_a_brief_keeps_its_place_while_nobody_can_say_whether_its_agent_is_at_work(self):
        whole = self.record.path.read_text()
        for command in self.COMMANDS:
            self.assertIn("under way", self.refused(*command))
            for left in (whole[:len(whole) // 2], "", "[]"):
                self.record.path.write_text(left)
                said = self.refused(*command)
                self.assertIn("the run's state can't be read: llm-dlc/loop-summaries/single-first-setup/watch.json", said)
                self.assertIn("first cannot", said)
                self.assertEqual(self.record.path.read_text(), left)
            self.record.path.write_text(whole)

    # guards: esc-3bffa76fe65249aabe30ae7aa4c7b6b2
    def test_each_read_of_a_command_can_fail_without_a_change(self):
        self.record.update(loop={"pid": os.getpid(), "ended": "then", "status": 0})
        real, reads = Path.read_text, []

        def read_text(file, *args, **kwargs):
            if file == self.record.path:
                reads.append(1)
                if len(reads) == self.fails:
                    raise PermissionError(13, "Permission denied")
            return real(file, *args, **kwargs)
        with mock.patch.object(Path, "read_text", read_text):
            for command in (*self.COMMANDS, self.FILTER):
                for self.fails in (1, 2, 3)[:2 + (command == self.FILTER)]:  # whether it is at work, what it may give back, and whom to flag  # noqa: B020  It sets an attribute.
                    reads.clear()
                    self.assertIn("(Permission denied)", self.refused(*command))
                    self.assertEqual(len(reads), self.fails)
            self.fails = None
            self.run_queue(*self.COMMANDS[0])
            self.released.clear(), self.commits.clear(), reads.clear()
            aside, self.fails, rows = (self.root / queue.QUEUE).read_bytes(), 1, self.logged()
            self.assertIn("the session of first cannot be flagged", self.run_queue(*self.FILTER, status=1))
            self.assertEqual(((self.root / queue.QUEUE).read_bytes(), self.logged()), (aside, rows), "a stopped session is flagged or the hold is refused")

    # guards: esc-3bffa76fe65249aabe30ae7aa4c7b6b2
    def test_a_launch_that_cannot_be_read_keeps_a_brief_that_has_not_begun(self):
        launched = queue.single_run.Run(self.root, "second-setup")
        launched.update(session="s", queue={"entry": "second"})
        self.assertIn("reconcile the launch of second-setup", self.refused("move", "second", "--first"))
        launched.path.write_text("{")
        self.assertIn("single-second-setup/watch.json", self.refused("move", "second", "--first"))

    def test_a_stopped_run_and_one_without_a_state_let_the_brief_go(self):
        before = (self.root / queue.QUEUE).read_bytes()
        self.record.update(loop={"pid": os.getpid(), "ended": "then", "status": 0})
        self.run_queue("hold", "first", "--reason", "a look")
        (self.root / queue.QUEUE).write_bytes(before)
        self.record.path.unlink()
        self.run_queue("remove", "first")
        self.assertEqual(self.released, ["first-setup"] * 2)

    # guards: esc-d6388db654734e61890097106335b333
    def test_a_brief_that_leaves_its_turn_keeps_the_reservation_of_a_leg_that_is_being_started(self):
        over, died = {"pid": os.getpid(), "ended": "then", "status": 0}, {"pid": 0, "launchIntent": "old"}
        for launch, named, loop, back in (("new", "old", over, False), ("old", "old", over, True), (False, "old", over, True), ("old", "old", died, True),
                                          ("new", "new", None, False), ("new", "new", {}, False), ("new", "new", died, False)):
            self.released.clear()
            self.record.update(launchIntent=named, loop=loop)
            with mock.patch("factory.briefs.early_dispatch._unresolved", return_value=launch):
                queue.give_back(self.root, self.data()["entries"][0])
            self.assertEqual(self.released, ["first-setup"] * back, (launch, named, loop))


class Commands(QueueFile):
    def test_a_begun_brief_moves_back_with_all_it_has_and_takes_its_turn_again_in_order(self):
        self.running = {"first-setup"}
        self.assertIn("its run first-setup is under way", self.run_queue("move", "first", "--after", "second", status=1))
        self.running = set()
        self.run_queue("move", "first", "--after", "second")
        moved = self.data()["entries"][1]
        self.assertEqual((self.order(), {k: moved[k] for k in SET_UP}), (["second", "first", "third"], SET_UP))
        self.assertEqual(first(self.data())["name"], "second")
        self.assertEqual([(row["action"], row["state"]) for row in self.logged()], [("move", "setup")])
        self.assertEqual(self.commits, [("Move first on the brief queue", [queue.LOG])], "a move that is refused commits nothing")
        self.assertIn("moved back", self.run_queue("list"))
        data = self.data()
        data["entries"][0]["state"] = "done"
        self.write(data["entries"])
        self.run_queue("move", "third", "--before", "first")
        self.assertEqual((self.order(), "parked" in self.data()["entries"][2]), (["second", "third", "first"], False))
        self.assertEqual(first(self.data())["name"], "first", "its turn came, and it keeps it")

    def test_a_brief_with_work_that_is_not_landed_does_not_move(self):
        for state, done, runs in (("setup", ["setup-start"], {"setup": "first-setup"}),
                                  ("domain", [*SET_UP["done"], "domain-start"], {"setup": "first-setup", "domain": "first"})):
            self.write([brief("first", state, done=done, runs=runs), brief("second")])
            self.assertIn("work of it is not landed", self.run_queue("move", "first", "--after", "second", status=1))
        self.assertEqual((self.order(), self.commits), (["first", "second"], []))

    def test_an_interrupted_run_is_continued_when_its_brief_has_the_turn_and_the_turn_is_kept_from_then_on(self):
        mark = {"at": "then", "by": "a test", "run": "first", "receipt": "r"}
        entry = brief("first", "domain", done=[*SET_UP["done"], "domain-start"], runs={"setup": "first-setup", "domain": "first"}, parked=mark)
        self.write([entry, brief("second")])
        run = queue.single_run.Run(self.root, "first")
        run.dir.mkdir(parents=True)
        run.update(session="s", endedLegReceipt="r", stopAsked={"at": "then"}, memberGeneration=0)
        self.assertEqual(self.run_queue("next")["next"], "continue the interrupted run with `single_run.py start first`")
        self.assertEqual(self.data()["entries"][0]["parked"], mark, "the start still has to find it")
        # A hold refuses that start, so `next` does not advise it. That goes for a planned one too, once its brief is over.
        self.run_queue("hold")
        self.assertEqual(self.run_queue("next")["next"], "queue held. The interrupted run first is continued after `brief_queue.py resume`")
        self.run_queue("resume")
        there = {"settings": {"workspace": "stream-2"}}
        self.write([brief("over", "done"), entry, brief("second"), brief("beside", "domain", done=["domain-start"], runs={"domain": "b"}, **there)],
                   landings={"plannedHold": {"since": "then", "by": "a test", "reason": None, "after": ["over", "beside"]}})
        with mock.patch.object(queue, "step", lambda *args: {"underWay": "b"}):
            out = self.run_queue("next")
        advice, = [row["next"] for row in [out, *out["others"]] if row["brief"] == "first"]
        self.assertIn("after over: the queue is to be held after beside. The interrupted run first is continued after", advice)
        self.write([entry, brief("second")])
        run.update(stopAsked=None)
        self.run_queue("move", "second", "--before", "first")
        self.assertEqual((self.order(), first(self.data())["name"]), (["second", "first"], "first"), "no brief slips in before it")

    def test_a_brief_set_aside_by_name_keeps_what_it_has_and_is_released_to_its_place(self):
        report = self.run_queue("hold", "first", "--reason", "its plan and its setup disagree")
        self.assertEqual((report["from"], "queueHeld" in report), ("the queue", False))
        data = self.data()
        mark = data["deadLetter"][0]["deadLetter"]
        self.assertEqual((self.order(), mark["blocker"]["kind"], mark["commit"], mark["position"]["before"]), (["second", "third"], "person", "line-1", "second"))
        self.assertIn("first [setup] set aside at setup since", self.run_queue("list"))
        self.assertIn("on the queue already, as first (set aside)", self.taken(data))
        self.assertIn("it is set aside", self.run_queue("move", "first", "--first", status=1))
        self.assertEqual(self.run_queue("set", "first", "effort=high")["name"], "first", "`set` reaches it")
        self.assertEqual(self.run_queue("release", "first")["returned"], "the queue")
        back = self.data()["entries"][0]
        self.assertEqual((self.order(), {k: back[k] for k in SET_UP}), (["first", "second", "third"], SET_UP))
        self.assertEqual([h["action"] for h in back["history"]], ["dead-lettered", "unblocked"])
        self.assertEqual([row["action"] for row in self.logged()], ["dead-letter", "set", "release"])

    def test_neighbors_set_aside_one_after_the_other_come_back_in_their_order(self):
        # Until 2026-12-24 both remembered "first" as the brief before them: released in this order, third came before second.
        self.write([brief(name) for name in ("first", "second", "third", "fourth")])
        for command in ("hold", "release"):
            for name in ("second", "third"):
                self.run_queue(command, name)
        self.assertEqual(self.order(), ["first", "second", "third", "fourth"])

    def taken(self, data):
        source = self.root / "x.md"
        source.write_text("# A brief\n")
        data["deadLetter"][0]["source"] = str(source)
        with self.assertRaises(queue.Problem) as refused:
            queue.make_entry(self.root, data, source)
        return str(refused.exception)

    def test_a_begun_brief_released_while_another_is_at_work_waits_behind_it(self):
        self.run_queue("hold", "first", "--reason", "a look")
        data = self.data()
        data["entries"][0].update(state="domain", done=["setup-start", "setup-land", "notes", "domain-start"], runs={"setup": "x", "domain": "second"})
        self.write(data["entries"], deadLetter=data["deadLetter"])
        self.assertEqual(self.run_queue("release", "first")["next"], "it waits behind second")
        self.assertEqual((self.order(), first(self.data())["name"]), (["first", "second", "third"], "second"))

    def test_a_persons_hold_is_a_persons_to_end_and_a_stopped_phase_gives_its_reservation_back(self):
        self.write([brief("first", "setup", done=["setup-start"], runs={"setup": "first-setup"}), brief("second")])
        self.person = True
        self.run_queue("hold", "first", "--reason", "I am looking at it")
        self.assertEqual(self.released, ["first-setup"])
        self.person = False
        self.assertIn("a person's call", self.run_queue("release", "first", status=1))
        self.assertIn("a person's call", self.run_queue("hold", "first", "--reason", "mine now", status=1), "nor does a session's hold take its place")
        self.assertTrue(self.data()["deadLetter"][0]["deadLetter"]["hold"]["by"].startswith("a person"))
        self.person = True
        self.run_queue("release", "first")
        self.assertEqual(self.order(), ["first", "second"])

    def test_a_begun_brief_that_was_to_be_looked_at_holds_the_queue_when_it_is_set_aside(self):
        self.write([brief("first", **SET_UP, settings={"holdAfter": "yes"}), brief("second", settings={"holdAfter": "yes"})])
        self.assertIn("first was to be looked at", self.run_queue("hold", "first")["queueHeld"]["reason"])
        self.assertIn("holdAfter=yes", self.data()["hold"]["by"])
        self.run_queue("resume")
        self.assertNotIn("queueHeld", self.run_queue("hold", "second"), "one that has not begun leaves nothing to look at")

    def test_a_filter_stop_flags_its_session_and_is_archived_never_released(self):
        run = queue.single_run.Run(self.root, "first-setup")
        run.dir.mkdir(parents=True)
        run.update(session="0a0a0a0a-1111-4222-8333-444455556666")
        self.run_queue("hold", "first", "--policy", "provider-filter-stop", "--reason", "the provider stopped it")
        self.assertIn("neither retried nor rerouted", self.run_queue("release", "first", status=1))
        self.assertIn("flagged by a provider policy stop", self.run_queue("set", "second", f"session={run.read()['session']}", status=1))
        self.run_queue("hold", "third", "--reason", "pause")
        self.assertIn("still actionable", self.run_queue("archive", "--entry", "third", "recovered", "temporary", status=1))
        args = ("archive", "--entry", "first", "policy-held", "retire the stop")
        before = self.data()
        self.assertEqual((self.run_queue(*args, "--dry-run")["wouldArchive"], self.data()), (["first"], before))
        self.assertEqual(self.run_queue(*args)["archived"], ["first"])
        self.assertEqual(self.run_queue(*args)["archived"], [], "said once")
        self.assertEqual([row["name"] for row in dead_letter.rows(self.data())], ["third"])
        row, = self.run_queue("status", "--archived", "--json")
        self.assertEqual((row["name"], row["archive"]["outcome"], row["blocker"]["policy"]), ("first", "policy-held", "provider-filter-stop"))
        self.assertIn("not released", self.run_queue("release", "first", status=1))

    def test_a_flagged_session_is_never_continued_by_previous_or_by_name(self):
        data = {"entries": [], "flaggedSessions": {"bad": {"entry": "stopped", "at": "then", "why": "filter stop"}},
                "sessionHistory": {"domain": {"codex": {"last": "bad", "kind": "product", "byKind": {"product": "bad"}}}, "review": {"agy": {"last": "bad"}}}}
        review = lambda session: queue.review_session(data, {"reviewClient": "agy", "reviewSession": session})
        self.assertEqual((queue.previous_session(data, "codex", "product"), review("previous"), review("clean")), (None, None, "clean"))
        with self.assertRaisesRegex(queue.Problem, "flagged by a provider policy stop"):
            review("bad")
        with self.assertRaisesRegex(queue.Problem, "flagged by a provider policy stop"):
            queue._check_unflagged_session(data, "bad", "next-brief")
        for given in ("previous", "new", "clean"):
            queue._check_unflagged_session(data, given, "next-brief")

    def test_a_brief_removed_while_it_is_set_aside_keeps_its_place_in_the_record(self):
        self.run_queue("hold", "first", "--reason", "blocked")
        self.run_queue("remove", "first")
        data = self.data()
        self.assertEqual(([(e["name"], e["state"]) for e in data["entries"]], data["deadLetter"]),
                         ([("first", "removed"), ("second", "queued"), ("third", "queued")], []))


class NoCommandWaitsBehindALanding(QueueFile):
    def setUp(self):
        self.real_commit = queue.commit   # before the stand-in takes its place
        super().setUp()
        self.write([brief("ended", "domain", done=["setup-start", "setup-land", "notes", "domain-start"]), brief("waiting")])
        self.landing, self.go = threading.Event(), threading.Event()

        def step(root, data, entry, s, name, finished):
            if name == "domain-land":
                queue.doing(f"landing {entry['name']}")
                self.landing.set()
                self.go.wait(20)  # the landing: merge, checks, projections, publication
            if name in queue.START_STEPS:
                entry["state"] = name.split("-")[0]
                entry["runs"][entry["state"]] = entry["name"]
                return {"started": entry["name"]}
            return None

        self.enterContext(mock.patch.object(queue, "step", step))

    def test_a_queue_command_during_a_landing_finishes_at_once_and_a_second_next_says_who_is_at_work(self):
        """On 2026-12-04 an `add` waited 7.5 minutes behind a landing, without a word: the landing was made inside the
        queue's lock."""
        result = {}
        worker = threading.Thread(target=lambda: result.update(report=queue.cmd_next(self.root, True)))
        worker.start()
        try:
            self.assertTrue(self.landing.wait(20))
            began = time.monotonic()
            with queue.locked(self.root, "a change made during the landing") as data:   # what `add`, `set`, `move` and `remove` take
                data["entries"].append(brief("added-meanwhile"))
                data["entries"][1]["settings"]["effort"] = "high"
            self.assertLess(time.monotonic() - began, 10, "it did not wait for the landing")
            busy = queue.cmd_next(self.root, False, wait=0)
            self.assertEqual((busy["busy"]["for"], busy["busy"]["pid"]), ("next: landing ended", os.getpid()))
            self.assertIn("another `next` is at work", busy["next"])
            self.assertRegex(busy["busy"]["since"], r"^\d{4}-\d\d-\d\dT")
        finally:
            self.go.set()
            worker.join(20)
        self.assertEqual([(e["name"], e["state"]) for e in self.data()["entries"]], [("ended", "done"), ("waiting", "setup"), ("added-meanwhile", "queued")],
                         "the landing's own changes and the command's are both in the queue")
        self.assertEqual(self.data()["entries"][1]["settings"], {"effort": "high"})
        self.assertIn("ended", result["report"]["done"])
        self.assertIsNone(queue_lock.holder_of((self.root / queue.QUEUE).with_suffix(".next.lock")), "the note of who held it is gone")

    def test_the_handovers_own_save_waits_for_the_lock_and_loses_nothing_it_did(self):
        """Every other command gives up after a minute. The handover is the one caller with work that is in no file
        yet: giving up there dropped the record of a landing it had made ("Nothing was changed" was false)."""
        work = queue.Working(self.root)
        work.data["entries"][0].update(state="done", done=[*work.data["entries"][0]["done"], "domain-land"])
        taken, release, said = threading.Event(), threading.Event(), []

        def hold():
            with queue.locked(self.root, "another command, still writing"):
                taken.set()
                release.wait(20)
        holder = threading.Thread(target=hold)
        with mock.patch.object(queue, "LOCK_WAIT", 0.1), mock.patch.object(queue, "_said", said.append):
            holder.start()
            self.assertTrue(taken.wait(20))
            with self.assertRaisesRegex(queue.Problem, "Nothing was changed"):
                with queue.locked(self.root, "set"):
                    pass
            threading.Timer(1.3, release.set).start()
            work.save()
        holder.join(20)
        self.assertEqual(self.data()["entries"][0]["state"], "done")
        self.assertTrue(any("it waits until the lock is free" in text and "another command, still writing" in text for text in said), said)

    def test_the_queues_commit_reads_each_path_s_own_line_and_says_when_it_waits_behind_another_command(self):
        tools = self.root / "llm-dlc/tools"
        tools.mkdir(parents=True)
        (tools / "sync.py").write_text("import sys\nprint('waiting for a landing (pid 7) to finish with this repository', file=sys.stderr, flush=True)\n"
                                       f"print('NOT in the commit: {queue.LOG}: it is held by the merge in progress')\nsys.exit(1)\n")
        said = []
        with mock.patch.object(queue, "changed", lambda root, paths: list(paths)), mock.patch.object(queue, "_said", said.append):
            with self.assertRaisesRegex(queue.Problem, f"could not commit {queue.LOG}"):
                self.real_commit(self.root, [queue.LOG], "A line of the log", "")
            # Each form sync.py gives the line: plain, a folder's count, and a file another command appended to since.
            for tail in ("", " (3 file(s))", f"; changed again since, and that later change is uncommitted: {queue.LOG}"):
                (tools / "sync.py").write_text(f"print({(f'in the commit: {queue.LOG}' + tail)!r})\n")
                self.real_commit(self.root, [queue.LOG], "A line of the log", "")
        self.assertEqual(len(said), 1)
        self.assertIn("waiting for a landing (pid 7)", said[0])

    def test_a_command_that_must_wait_says_who_holds_the_lock_since_when_and_for_what_and_gives_up(self):
        path, said, now = self.root / "x.lock", [], [0.0]
        with queue_lock.held(path, name="the brief queue's lock", by="a person, at their terminal", what="add", wait=0):
            with self.assertRaises(queue_lock.Busy) as refused:
                with queue_lock.held(path, name="the brief queue's lock", by="another session", what="set", wait=30, say=said.append,
                                     clock=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + 5)):
                    self.fail("the lock was held")
        self.assertEqual(len(said), 1)
        for part in ("held by a person, at their terminal", f"pid {os.getpid()}", "since 20", "for add", "giving up after 30 s"):
            self.assertIn(part, said[0])
        self.assertIn("gave up after 30 s", str(refused.exception))
        self.assertEqual(refused.exception.holder["for"], "add")
        with mock.patch.object(queue, "LOCK_WAIT", 0), queue_lock.held((self.root / queue.QUEUE).with_suffix(".lock"), name="x", by="y", what="z", wait=0):
            with self.assertRaisesRegex(queue.Problem, "held by y .* for z.*Nothing was changed"):
                with queue.locked(self.root):
                    pass


if __name__ == "__main__":
    unittest.main()
