"""The campaign rehearsal before there is a campaign: does the small objective do what the scenarios say, and does the judge notice a wrong run?"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import itertools
import json
import os
from pathlib import Path
import pickle
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.problem import Problem
from factory.base.refs import key
from factory.campaign_rehearsal import __main__ as command, evidence, examples, facts, objective, reader, scenarios
from factory.rules import campaigns
from factory.services import campaign_rehearsal_lab, campaign_rehearsal_runs, dispatch_lab, rehearse_readers
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402
import cost_inventory  # noqa: E402


def fresh(case):
    """A new small repository until the class ends. Git itself says that it is one of its own and not the checkout."""
    folder = tempfile.TemporaryDirectory()
    case.addClassCleanup(folder.cleanup)
    git = objective.Repository(folder.name)
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=folder.name, env=git.env, check=True, capture_output=True, text=True, timeout=4).stdout
    if Path(top.strip()) != Path(folder.name).resolve():
        raise AssertionError(f"{folder.name} isn't a repository of its own")
    return git


@cost("tool")  # on the class, or its setup would run even if all its tests are left out
class Objective(unittest.TestCase):
    """Real Git and real checks, on a few lines of invented code."""

    @classmethod
    def setUpClass(cls):
        cls.git = fresh(cls)

    @cost("tool")
    def test_each_contribution_is_right_by_itself(self):
        for name, own in objective.OWN.items():
            with self.subTest(name):
                self.assertTrue(own)  # or a merge could lose it without anybody noticing
                self.assertEqual(self.git.accept(name, name), "passed")

    @cost("tool")
    def test_two_right_parts_are_wrong_together_and_git_does_not_say_so(self):
        for one, other, how in (("kilometres", "time", "* 1000"), ("time", "pace-in-kilometres", "/ 1000")):  # inside the campaign, and with the line
            with self.subTest(one=one, other=other):
                both = self.git.merge(one, other)
                self.assertEqual(self.git.check(both, "whole"), {"whole": "failed"})
                self.assertEqual(self.git.accept(examples.repaired(self.git, both, how), one, other), "passed")

    @cost("tool")
    def test_the_checks_for_the_real_parts_say_the_same_and_that_they_ran(self):
        ran, both = [], self.git.merge("kilometres", "time")
        checks = campaign_rehearsal_lab.checks(ran)
        self.assertEqual(set(checks), {"whole", *objective.CAMPAIGN})
        for name, revision, says in (("whole", both, "failed"), ("time", self.git.named("time"), "passed"), ("legend", both, "unavailable")):
            self.assertEqual(checks[name](self.git.folder, revision), says)
            self.assertEqual(self.git.check(revision, *objective.OWN.get(name, [name])), dict.fromkeys(objective.OWN.get(name, [name]), says))
            self.assertEqual(ran.pop(), (name, revision, says))

    @cost("tool")
    def test_a_repair_that_leaves_a_contribution_out_does_not_pass(self):
        both = self.git.merge("kilometres", "time")
        self.git.change("without-time", {"card.py": self.git.files("kilometres")["card.py"]}, both)
        self.assertEqual(self.git.accept("without-time", "kilometres", "time"), "failed")
        self.assertEqual(self.git.accept("kilometres", "kilometres", "time"), "unavailable")  # it never was there

    @cost("tool")
    def test_two_changes_of_one_line_conflict_and_a_task_needs_the_one_before_it(self):
        self.assertIsNone(self.git.merge("title", "welcome"))
        self.assertEqual(self.git.accept(examples.resolved(self.git, "title"), "title", "welcome"), "passed")
        self.git.change("signpost-alone", objective.CAMPAIGN["signpost"])
        self.assertEqual(self.git.check("signpost-alone", "signpost", "legend"), {"signpost": "failed", "legend": "unavailable"})
        with self.assertRaisesRegex(ValueError, "both change card.py"):
            self.git.on("welcome", "title")

    @cost("tool")
    def test_a_merge_brings_what_it_has_and_the_same_names_give_the_same_commits(self):
        head = self.git.merge("kilometres", "legend")
        self.assertEqual(self.git.brings("kilometres", head), {"legend", head})
        self.git.contents.clear()  # what Git kept is what was written
        self.assertEqual(self.git.files("kilometres"), {**objective.BASE, **objective.CAMPAIGN["kilometres"]})
        with tempfile.TemporaryDirectory() as folder:
            again = objective.Repository(folder).revisions
        self.assertEqual(again, {name: self.git.revisions[name] for name in again})

    @cost("tool")
    def test_a_commit_stays_as_it_is_when_somebody_changes_the_files_they_got_or_gave(self):
        both = self.git.merge("kilometres", "time")
        mine = self.git.files(both)
        mine["card.py"] = mine["card.py"].replace("minutes(length(points))", "minutes(length(points) * 1000)")
        self.assertEqual(self.git.accept(both, "kilometres", "time"), "failed")
        self.git.commit(("mended", mine, both))
        mine["card.py"] = "nothing"
        self.assertEqual(self.git.accept("mended", "kilometres", "time"), "passed")

    @cost("tool")
    def test_a_folder_that_holds_something_is_left_alone(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "somebody's.txt").write_text("")
            with self.assertRaisesRegex(ValueError, "isn't empty"):
                objective.Repository(folder)
            self.assertEqual([one.name for one in Path(folder).iterdir()], ["somebody's.txt"])


def matching(run, kind, fields):
    return [at for at, fact in enumerate(run) if fact["kind"] == kind and all(fact.get(name) == value for name, value in fields.items())]


def drop(kind, **fields):
    """The run without these facts."""
    return lambda run: [fact for at, fact in enumerate(run) if at not in found(run, kind, fields)]


def turn(new, kind, nth=0, **fields):
    """The run with NEW in one of these facts, the first unless NTH says another."""
    return lambda run: (run[found(run, kind, fields)[nth]].update(new), run)[1]


def put(fact, kind=None, nth=-1, before=False, **fields):
    """The run with one more fact, after the last of these unless NTH says another, or at its end."""
    def edit(run):
        at = len(run) if kind is None else found(run, kind, fields)[nth] + (not before)
        return [*run[:at], dict(fact), *run[at:]]
    return edit


def found(run, kind, fields):
    rows = matching(run, kind, fields)
    assert rows, f"nothing to spoil: {kind} {fields}"
    return rows


def both(*edits):
    def edit(run):
        for one in edits:
            run = one(run)
        return run
    return edit


def last(new, kind, **fields):
    """The run with NEW in the last of these facts."""
    return turn(new, kind, -1, **fields)


def without_last(kind, **fields):
    return lambda run: [fact for at, fact in enumerate(run) if at != found(run, kind, fields)[-1]]


def without_nth(nth, kind, **fields):
    return lambda run: [fact for at, fact in enumerate(run) if at != found(run, kind, fields)[nth]]


def until(kind, **fields):
    """The run cut off after the last of these facts."""
    return lambda run: run[:found(run, kind, fields)[-1] + 1]


def would(new, nth=-1, **last):
    """The run with NEW in the last fact of one of these refused steps, or without the step if NEW is None."""
    def edit(run):
        at = [at for at, fact in enumerate(run) if fact["kind"] == "tried" and all(fact["would"][-1].get(name) == value for name, value in last.items())][nth]
        return [*run[:at], *([{**run[at], "would": [*run[at]["would"][:-1], {**run[at]["would"][-1], **new}]}] if new is not None else []), *run[at + 1:]]
    return edit


def trial_review(run):
    """The review of the first trial with a new line says no."""
    return turn({"verdict": "no"}, "review", revision=run[found(run, "head", {"adds": [], "result": "advanced"})[0]]["after"])(run)


def early(run):
    """The accepted attempt was made before the pause already, and nobody has settled it."""
    sent = run[found(run, "submit", {"result": "unknown"})[0]]
    return put(sent, "campaign", 0, before=True, state="paused")(run)


def step_at(kind, nth, **fields):
    """The run with one more recorded step of the branch, right after one of these facts."""
    def edit(run):
        at = found(run, kind, fields)[nth]
        return [*run[:at + 1], dict(kind="step", id="d99", owner="harbour", before=facts.Seen(run[:at]).heads["harbour"], after="elsewhere", adds=[]), *run[at + 1:]]
    return edit


def hold_the_step(run):
    """The merge that is waiting gets a hold during the pause, and it is lifted only after the branch has moved."""
    at = found(run, "head", {"after": run[found(run, "step", {})[0]]["after"]})[0]
    hold = dict(kind="hold", revision=run[at]["after"], state="on")
    return [*run[:at], hold, run[at], {**hold, "state": "off"}, *run[at + 1:]]


def old_message(run):
    """The correction begins, and all that the pair ever got is the message of its first round."""
    again = found(run, "task", {"task": "time", "state": "assigned"})[-1]
    seats = ("Birch-W", "Birch-R")
    late = {fact["id"] for fact in run[again:] if fact["kind"] == "message" and fact["to"] in seats}
    return [fact for at, fact in enumerate(run) if not (fact["kind"] == "session" and fact["seat"] in seats and fact["number"] == 2
            or at > again and (fact.get("id") in late or fact.get("message") in late))]


def successor(run):
    """Between the start of the correction and the work on it the campaign gets another manager."""
    at = found(run, "task", {"task": "time", "state": "active"})[-1]
    said = dict(kind="campaign", owner="harbour", by="dispatcher")
    changed = [{**said, "state": "paused"}, {**said, "state": "paused", "manager": "Reed", "generation": 2}, {**said, "state": "active"}]
    return [*run[:at], *changed, *run[at:]]


def two_open(run):
    """Nobody knows what became of the first return when the next one is frozen."""
    return turn({"result": "unknown"}, "submit", why="the campaign is paused")(run)


FREE = dict(kind="seats", owner="harbour", result="freed")
START = dict(kind="message", owner="harbour", what="start", generation=1, result="sent")
RETURN = dict(kind="submit", owner="harbour", contains=[], result="accepted")

# (scenario, how the run goes wrong, the observation that has to notice it). Each observation has to be here.
UNSEEN = [
    ("two-pairs", drop("head", adds=["legend"]), "Each contribution gets onto the private branch"),
    ("two-pairs", drop("line"), "Unrelated ordinary work lands while the campaign is at work"),
    ("two-pairs", put(dict(kind="campaign", owner="harbour", state="abandoned", open=["kilometres", "legend"], by="Filip", why="early"), "line", before=True),
     "Unrelated ordinary work lands while the campaign is at work"),
    ("two-pairs", drop("submit", candidate="legend"), "A single contribution is refused at the line"),
    ("two-pairs", turn({"contains": []}, "submit", candidate="poster"), "Work that contains a part of the campaign is refused at the line"),
    ("three-pairs", turn({"base": "base"}, "task", task="signpost", state="active"), "A pair does a second round that begins at the newest private head"),
    ("three-pairs", turn({"round": "cedar-1"}, "task", task="signpost", state="assigned"), "A pair does a second round that begins at the newest private head"),
    ("three-pairs", turn({"base": "legend"}, "review", task="signpost"), "A pair does a second round that begins at the newest private head"),
    ("three-pairs", drop("question", state="answered"), "One decision waits while other work goes on, and then its task goes on"),
    ("three-pairs", until("question", state="answered"), "One decision waits while other work goes on, and then its task goes on"),
    ("three-pairs", both(turn({"pair": "Fir"}, "task", 1, task="title", state="assigned"), turn({"pair": "Fir"}, "task", 1, task="title", state="active")),
     "A late contribution goes to another pair, and the old one stays out"),
    ("three-pairs", drop("task", task="signpost", state="assigned"), scenarios.TAKE_PART),
    ("three-pairs", turn({"needs": []}, "task", task="signpost", state="assigned"), scenarios.TAKE_PART),
    ("three-pairs", drop("submit"), "A return with a required task missing is refused"),
    ("three-pairs", drop("review", task=None), "A return with a required task missing is refused"),
    ("three-pairs", drop("task", task="guide"), "A task waits for the private branch, an ordinary round for the line"),
    ("five-pairs", drop("task", task="legend", state="active"), "Five pairs work at the same time"),
    ("five-pairs", drop("conflict"), "A textual conflict leaves the branch alone and is resolved with a new review"),
    ("five-pairs", turn({"head": "base"}, "conflict"), "A textual conflict leaves the branch alone and is resolved with a new review"),
    ("five-pairs", turn({"revision": "legend"}, "check", result="failed"), "Two contributions that are right alone and wrong together are kept apart, and the last good head stays"),
    ("five-pairs", turn({"check": "spelling"}, "check", result="failed"), "Two contributions that are right alone and wrong together are kept apart, and the last good head stays"),
    ("five-pairs", lambda run: put(run.pop(found(run, "check", {"result": "failed"})[0]), "head", 0, result="refused")(run),
     "Two contributions that are right alone and wrong together are kept apart, and the last good head stays"),  # checked only afterwards
    ("five-pairs", turn({"verdict": "no"}, "review", revision="time"), "Two contributions that are right alone and wrong together are kept apart, and the last good head stays"),
    ("five-pairs", turn({"result": "failed"}, "check", revision="time"), "Two contributions that are right alone and wrong together are kept apart, and the last good head stays"),
    ("five-pairs", drop("review", revision="time-repaired"), "The repair of that failure gets its own review before it counts"),
    ("five-pairs", drop("message", what="revision", about="time"), "The repair of that failure gets its own review before it counts"),  # nobody gave it out
    ("five-pairs", drop("message", what="revision", about="welcome"), "A textual conflict leaves the branch alone and is resolved with a new review"),
    ("five-pairs", drop("line"), "The whole lands once"),
    ("five-pairs", without_last("closed"), "Every round is closed at the end"),  # it has read that the round is over, and doesn't close it
    ("five-pairs", lambda run: [*(rows := close_of(run, "Oak-R")), *(fact for fact in run if fact not in rows)], "Every round is closed at the end"),  # before its start
    ("two-campaigns", drop("message", owner="elm-1", what="start"), "Both campaigns and ordinary work go on side by side"),
    ("two-campaigns", drop("line"), "Both campaigns and ordinary work go on side by side"),
    ("two-campaigns", put(dict(kind="seats", owner="meadow", seats=["Oak-W", "Oak-R"], result="taken"), "seats", owner="meadow"),
     "An allocation that is right but for somebody else's seat is refused as a whole"),
    ("two-campaigns", turn({"seats": ["Oak-W", "Fir-R"]}, "seats", owner="meadow"), "An allocation that is right but for somebody else's seat is refused as a whole"),
    ("two-campaigns", put(dict(kind="seats", owner="orchard", seats=["Fir-W"], result="freed"), "grant", state="revoked"),
     "A revoked campaign keeps its seats and open deliveries, and the other one goes on"),
    ("two-campaigns", drop("message", owner="orchard", result="refused"), "A revoked campaign keeps its seats and open deliveries, and the other one goes on"),
    ("two-pairs", drop("review", revision="poster"), "Work that contains a part of the campaign is refused at the line"),  # that would be reason enough
    ("selective-review", lambda run: [fact for at, fact in enumerate(run) if at != found(run, "review", {"task": None})[0]], "The return waits for all of it, and then the whole is checked and reviewed again"),
    ("pause-at-the-return", lambda run: [fact for at, fact in enumerate(run) if at != found(run, "freeze", {})[0]], "A return is refused only because the campaign is paused"),
    ("two-campaigns", drop("message", owner="elm-1", what="close"), "The global stop holds for campaigns and ordinary work"),
    ("interrupted-manager", drop("message", result="withdrawn"), "After a partial delivery only the missing seat is served"),
    ("interrupted-manager", put({**START, "id": "again", "to": "Birch-W", "about": "kilometres"}, "message", result="withdrawn"), "After a partial delivery only the missing seat is served"),
    ("interrupted-manager", drop("session"), "A message for an assignment that has changed is refused, and the new one gets its own"),
    ("interrupted-manager", turn({"session": 2}, "message", to="Cedar-R", result="refused"), "A message for an assignment that has changed is refused, and the new one gets its own"),
    ("interrupted-manager", turn({"by": ""}, "grant", 1, state="open"), "A spent budget stops the sending and loses no work"),
    ("interrupted-manager", drop("head"), "An interrupted merge is finished once"),
    ("interrupted-manager", turn({"to": "Birch-R", "session": 1}, "message", to="Cedar-R", what="close"), "A close that only one partner has done reaches the other one alone"),
    ("interrupted-manager", drop("closed", seat="Cedar-R"), "A close that only one partner has done reaches the other one alone"),  # it reads the message and doesn't close
    ("interrupted-manager", without_last("question"), "An open question is still open after each interruption"),
    ("final-admission", drop("submit", why="the whole has no review"), "Refused without a review of the whole"),
    ("final-admission", drop("submit", candidate="harbour-changed"), "Refused when the reviewed candidate has changed"),
    ("final-admission", drop("hold"), "Refused while a contribution is on hold"),
    ("final-admission", both(drop("submit", why="the line has moved"), drop("submit", why="the line has moved by something harmless")), "Refused when the line has moved"),
    ("final-admission", trial_review, "A new base that breaks nothing needs a new check and a new review, and no correction"),
    ("final-admission", lambda run: [fact for at, fact in enumerate(run) if at != found(run, "freeze", {})[1]], "A new base that breaks nothing needs a new check and a new review, and no correction"),
    ("final-admission", put(dict(kind="task", owner="harbour", task="legend", state="blocked", pair="Cedar"), "line", 0), "A new base that breaks nothing needs a new check and a new review, and no correction"),
    ("final-admission", would(None, by="dispatcher"), "Nobody reopens while it isn't settled what became of the return"),
    ("final-admission", turn({"result": "refused", "why": "the line has moved"}, "submit", result="unknown"), "Nobody reopens while it isn't settled what became of the return"),
    ("final-admission", would({"trial": "nothing"}, by="dispatcher"), "Nobody reopens while it isn't settled what became of the return"),  # wrong anyway
    ("final-admission", would({"by": "dispatcher"}, by="manager", kind="campaign"), "The manager can't reopen alone"),  # nothing forbids that
    ("final-admission", would({"trial": "nothing"}, by="manager", kind="campaign"), "The manager can't reopen alone"),
    ("final-admission", would(None, kind="task", state="assigned"), "The correction reaches only the affected task, and never begins on the failed trial"),
    ("final-admission", would(None, kind="task", state="active"), "The correction reaches only the affected task, and never begins on the failed trial"),
    ("final-admission", would({"base": "legend"}, kind="task", state="active"), "The correction reaches only the affected task, and never begins on the failed trial"),
    ("final-admission", put(dict(kind="question", id="q1", owner="harbour", about="time", state="answered", by="Filip"), "campaign", repair="time"),
     "The correction needs no decision of Filip, and the other contribution keeps its review"),
    ("final-admission", put(dict(kind="review", owner="harbour", task="legend", revision="legend", base="base", verdict="yes"), "campaign", repair="time"),
     "The correction needs no decision of Filip, and the other contribution keeps its review"),
    ("final-admission", turn({"result": "passed"}, "check", result="failed"), "The new base breaks the whole, the check says so, and the repair is reviewed"),
    ("final-admission", turn({"owner": "elm-1", "to": "Elm-W", "generation": None}, "message", what="start", session=2), "The new base breaks the whole, the check says so, and the repair is reviewed"),
    ("final-admission", drop("message", what="start", session=2), "The new base breaks the whole, the check says so, and the repair is reviewed"),
    ("final-admission", drop("campaign", repair="time"), "The new base breaks the whole, the check says so, and the repair is reviewed"),
    ("final-admission", without_last("campaign"), "The new base breaks the whole, the check says so, and the repair is reviewed"),
    ("final-admission", last({"base": "broken"}, "task", state="active", task="time"), "The new base breaks the whole, the check says so, and the repair is reviewed"),
    ("final-admission", drop("review", revision="time-repaired"), "The new base breaks the whole, the check says so, and the repair is reviewed"),
    ("final-admission", without_last("check"), "Accepted once, after a new check and a new review on the new base"),
    ("final-admission", last({"id": "another"}, "submit"), "A lost reply is looked up, not repeated"),
    ("final-admission", without_last("submit"), "A lost reply is looked up, not repeated"),
    ("final-admission", lambda run: put(run.pop(found(run, "submit", {"result": "accepted", "owner": "harbour"})[0]), "submit", result="unknown")(run), "A lost reply is looked up, not repeated"),  # before it was there
    ("final-admission", drop("link", task="legend"), "Each contribution names the combined receipt"),
    ("closure", lambda run: (run[found(run, "campaign", {"state": "closed"})[0]].pop("open"), run)[1], "The parent closes with the receipt and names what is left"),
    ("closure", turn({"seats": ["Birch-W", "Birch-R", "Cedar-W"]}, "seats", result="freed"), "Every seat is given back once"),
    ("closure", turn({"seats": ["Birch-W", "Oak-R"]}, "seats", owner="birch-3"), "A pair from the campaign does ordinary work again"),
    ("closure", drop("message", owner="birch-3", to="Birch-R", what="start"), "A pair from the campaign does ordinary work again"),
    ("closure", without_last("line"), "A pair from the campaign does ordinary work again"),
    ("closure", drop("message", result="refused", generation=1), "A late instruction of a former manager starts nothing"),
    ("abandonment", drop("kept", revision="legend"), "Every private revision can still be read after the end"),
    ("abandonment", turn({"by": ""}, "campaign", state="abandoned"), "The end names what was still open"),
    ("abandonment", drop("message", result="withdrawn"), "A seat with a doubtful delivery is given back only after that is settled"),
    ("abandonment", put({**RETURN, "id": "s99", "candidate": "legend", "base": "base", "result": "unknown"}, "campaign", state="paused"), "Nothing of the campaign lands"),
    ("selective-review", would({"edits": []}, kind="head"), "A merge that the manager has changed by hand is kept back"),
    ("selective-review", would({"contains": []}, kind="head"), "A merge that the manager has changed by hand is kept back"),  # wrong anyway
    ("selective-review", drop("task", task="signpost", state="superseded"), "A changed input takes back its task and what depends on it, and nothing else"),
    ("selective-review", put(dict(kind="task", owner="harbour", task="title", state="superseded"), "task", task="signpost", state="superseded"),
     "A changed input takes back its task and what depends on it, and nothing else"),
    ("selective-review", put(dict(kind="review", owner="harbour", task="title", revision="title", base="base", verdict="yes")), "A changed input takes back its task and what depends on it, and nothing else"),
    ("selective-review", drop("review", revision="signpost-green"), "What was taken back gets a fresh round, a new review and a place on the branch that still holds the old version"),
    ("selective-review", last({"contains": ["legend-green"]}, "head"), "What was taken back gets a fresh round, a new review and a place on the branch that still holds the old version"),
    ("selective-review", last({"round": "cedar-1"}, "task", task="signpost", state="assigned"), "What was taken back gets a fresh round, a new review and a place on the branch that still holds the old version"),
    ("selective-review", drop("submit", result="refused"), "The return waits for all of it, and then the whole is checked and reviewed again"),
    ("selective-review", last({"covers": ["legend", "title"]}, "check"), "The return waits for all of it, and then the whole is checked and reviewed again"),
    ("selective-review", would({"requires": ["title", "signpost", "legend"], "parent": "Q902"}, kind="campaign"), "A changed objective and a revoked grant stop the return"),  # wrong anyway
    ("selective-review", drop("grant", state="revoked"), "A changed objective and a revoked grant stop the return"),
    ("pause-at-work", put(dict(kind="review", owner="harbour", task="kilometres", revision="kilometres", base="base", verdict="yes")), "What comes back during a pause is kept and doesn't have to be done again"),
    ("pause-at-work", drop("review", task="kilometres"), "What comes back during a pause is kept and doesn't have to be done again"),
    *(("pause-at-work", edit, "Only the pause holds back an assignment, a release, both kinds of merge and a recorded step") for edit in (
        would(None, state="assigned"), would(None, state="selectable"), would(None, adds=["kilometres"], step=None), would(None, adds=[]),
        would({"task": "poster"}, state="assigned"), would({"contains": []}, adds=["kilometres"], step=None))),
    ("pause-at-work", drop("trouble", what="the manager starts again"), "The branch stands still during a pause, also after a new start of the manager"),
    ("pause-at-work", would(None, kind="head"), "The branch stands still during a pause, also after a new start of the manager"),
    ("pause-at-work", would({"after": "elsewhere"}, kind="head"), "The branch stands still during a pause, also after a new start of the manager"),
    ("pause-at-work", without_last("check", owner="harbour"), "After the pause the recorded step is checked again and made once"),
    ("pause-at-work", drop("step"), "After the pause the recorded step is checked again and made once"),
    ("pause-at-work", would({"by": "dispatcher"}, by="manager", kind="campaign"), "Only the dispatcher ends a pause"),
    ("pause-at-work", without_last("task", state="active", task="title"), "After the pauses the waiting pairs get their work"),
    ("pause-at-work", without_last("effect"), "After the pauses the waiting pairs get their work"),
    ("pause-at-the-return", without_last("line"), "Ordinary work lands during the second pause"),
    ("pause-at-work", drop("line"), "The other campaign and ordinary work go on during the pauses"),
    ("pause-at-work", drop("head", owner="orchard"), "The other campaign and ordinary work go on during the pauses"),
    ("pause-at-the-return", drop("submit", why="the campaign is paused"), "A return is refused only because the campaign is paused"),
    ("pause-at-the-return", turn({"candidate": "legend"}, "submit", why="the campaign is paused"), "A return is refused only because the campaign is paused"),
    ("pause-at-the-return", without_last("freeze"), "After a pause the return is frozen and reviewed again before it is accepted"),
    ("pause-at-the-return", without_last("review", owner="harbour"), "After a pause the return is frozen and reviewed again before it is accepted"),
    ("pause-at-the-return", drop("submit", why="the attempt is older than the freeze"), "An attempt from before the pause is worth nothing, even with the same content"),
    ("pause-at-the-return", put(dict(kind="hold", revision="title", state="on"), "submit", before=True, why="the attempt is older than the freeze"), "An attempt from before the pause is worth nothing, even with the same content"),
    ("pause-at-the-return", turn({"id": "another"}, "submit", why="the attempt is older than the freeze"), "An attempt from before the pause is worth nothing, even with the same content"),
    ("pause-at-the-return", drop("submit", result="accepted", owner="harbour"), "A pause right after the acceptance changes nothing about it"),
    ("pause-at-the-return", would(None, kind="line"), "A pause right after the acceptance changes nothing about it"),
    ("pause-at-the-return", would(None, kind="campaign"), "The end and the seats wait until the pause is over"),
    ("pause-at-the-return", would({"receipt": "s1"}, kind="campaign"), "The end and the seats wait until the pause is over"),  # wrong anyway
    ("pause-at-the-return", without_last("seats"), "The end and the seats wait until the pause is over"),
    ("ordinary", without_last("line"), "Each contribution lands with a receipt of its own"),
    ("ordinary", last({"result": "failed"}, "check"), "The finished objective passes the same check as the campaign"),
    ("ordinary", last({"covers": ["time"]}, "check"), "The finished objective passes the same check as the campaign"),
    ("ordinary", drop("check", result="failed"), "The run says how long the line was wrong"),
    ("ordinary", drop("conflict"), "It says how the two difficult pairs of contributions came together"),
    ("ordinary", lambda run: [{**fact, "result": "passed"} if fact.get("result") == "failed" else fact for fact in run], "It says how the two difficult pairs of contributions came together"),
    ("ordinary", drop("message", what="revision"), "It says how the two difficult pairs of contributions came together"),
    ("ordinary", drop("closed", seat="Cedar-R", owner="cedar-1"), "Every round is closed at the end"),
    ("ordinary", drop("message", to="Cedar-R", owner="cedar-2"), "Every round is closed at the end"),  # it never starts the second one
]
# (scenario, what must never happen in any run, what the judge has to say). Each general rule has to be here.
FORBIDDEN = [
    ("two-pairs", drop("campaign", state="admitted"), "harbour begins without its admission"),
    ("two-pairs", drop("campaign"), "the branch of harbour moves, and there is no such campaign"),
    ("closure", put(dict(kind="campaign", owner="harbour", state="active"), "campaign", state="closed"), "harbour was closed and is active now"),
    ("closure", turn({"generation": 3}, "campaign", manager="Reed"), "harbour gets the manager Reed without the next generation"),
    ("closure", turn({"state": "active"}, "campaign", manager="Reed"), "harbour gets another manager or generation and isn't paused"),
    ("closure", turn({"manager": "Quill"}, "campaign", manager="Reed"), "harbour gets generation 2 without another manager"),
    ("closure", lambda run: (run[found(run, "campaign", {"manager": "Reed"})[0]].pop("manager"), run)[1], "harbour gets generation 2 without another manager"),
    ("closure", last({"by": "manager"}, "campaign"), "harbour is closed by a decision that its manager can't make"),
    ("two-campaigns", turn({"parent": "Q900"}, "campaign", owner="orchard"), "orchard takes Q900, the parent of harbour"),
    ("selective-review", put(dict(kind="campaign", owner="harbour", state="consolidating", by="manager"), "task", state="superseded"), "harbour consolidates, and legend, signpost is still open"),
    ("closure", put(dict(kind="hold", owner="harbour", revision="a-reason", state="on"), "submit", 0, before=True), "is accepted for harbour although harbour is on hold"),
    ("pause-at-the-return", put(dict(kind="answered", id="nobody", owner="harbour", receipt="a-receipt")), "nobody is answered as accepted, and nobody has accepted it"),
    ("two-campaigns", turn({"manager": "Quill"}, "campaign", owner="orchard"), "orchard takes Quill, the manager of harbour"),
    ("three-pairs", put(dict(kind="campaign", owner="harbour", state="consolidating"), "submit", before=True), "harbour consolidates, and time is still open"),
    ("closure", drop("campaign", state="consolidating"), "harbour goes from active to closed"),
    ("closure", turn({"state": "consolidating"}, "campaign", 1, state="active"), "harbour goes from paused to consolidating"),
    ("final-admission", put({**START, "id": "late", "to": "Cedar-W", "about": "legend", "what": "follow-up"}, "campaign", state="consolidating"),
     "late goes out although harbour is consolidating"),
    ("final-admission", put({**START, "id": "late", "to": "Cedar-W", "about": "signs", "what": "revision"}, "campaign", state="consolidating"),
     "late goes out although harbour is consolidating"),
    ("final-admission", put(dict(kind="task", owner="harbour", task="signs", state="assigned", pair="Cedar"), "campaign", state="consolidating"),
     "signs is assigned while harbour is inactive"),
    ("final-admission", turn({"by": "manager"}, "campaign", repair="time"), "harbour goes from consolidating to active"),
    ("final-admission", turn({"result": "unknown"}, "submit", why="the line has moved"), "harbour goes from consolidating to active"),
    ("final-admission", lambda run: put({**next(row for row in run if row.get("why") == "the line has moved"),
                                         "result": "never-sent"}, "campaign", repair="time")(run),
     "changes a settled outcome"),
    ("final-admission", drop("head", result="refused"), "harbour goes from consolidating to active"),
    ("final-admission", drop("hold", state="off"), "harbour goes from consolidating to active"),
    ("final-admission", turn({"result": "skipped"}, "check", result="failed"), "harbour goes from consolidating to active"),
    ("final-admission", turn({"affected": "legend"}, "head", result="refused"), "harbour goes from consolidating to active"),
    ("final-admission", put({**START, "id": "other", "to": "Cedar-W", "about": "legend", "what": "revision"}, "campaign", repair="time"),
     "harbour may only send the assigned correction"),
    ("final-admission", last({"round": "birch-1"}, "task", state="assigned", task="time"), "one fresh round of the affected pair"),
    ("final-admission", last({"pair": "Cedar"}, "task", state="assigned", task="time"), "one fresh round of the affected pair"),
    ("final-admission", last({"mainline": "base"}, "head"), "harbour merges something else instead of the correction"),
    ("final-admission", without_last("head"), "harbour freezes again without the correction"),
    ("closure", put(dict(kind="head", owner="harbour", before="base", after="legend", adds=[], result="advanced"), "campaign", state="paused"),
     "the branch of harbour moves while paused"),
    ("closure", last({"parent": "Q902"}, "campaign"), "harbour changes what it was admitted with: parent"),
    ("two-pairs", turn({"seats": ["Birch-W", "Birch-R"]}, "seats"), "harbour is at work with 2 seats, which isn't two to five pairs"),
    ("abandonment", turn({"open": ["kilometres"]}, "campaign", state="abandoned"), "harbour ends and doesn't name what is open: q1"),
    ("closure", turn({"receipt": "s1"}, "campaign", state="closed"), "harbour closes without the receipt of its landing"),
    ("closure", drop("link", task="legend"), "harbour closes, and legend names no receipt"),
    ("final-admission", put(dict(kind="campaign", owner="harbour", state="abandoned", open=[], by="Filip", why="late")), "harbour is abandoned after it has landed"),
    ("two-campaigns", turn({"seats": ["Fir-W", "Fir-R", "Juniper-W", "Cedar-R"]}, "seats", owner="orchard"), "Cedar-R belongs to harbour and is taken by orchard"),
    ("closure", put({**FREE, "seats": ["Cedar-W"]}), "harbour frees Cedar-W, which it doesn't have"),
    ("closure", lambda run: [one for fact in run for one in ([{**fact, "seats": [seat]} for seat in fact["seats"]] if fact.get("result") == "freed" else [fact])], "Birch-W is freed without Birch-R"),
    ("abandonment", drop("message", result="withdrawn"), "Birch-R is freed while nobody knows what became of"),
    ("two-pairs", put({**FREE, "seats": ["Birch-W"]}), "Birch-W is freed while harbour is still at work"),
    ("closure", drop("closed", seat="Cedar-R"), "Cedar-R is freed and hasn't closed legend"),
    ("ordinary", lambda run: [*(fact for fact in run if fact not in close_of(run, "Cedar-W")), *close_of(run, "Cedar-W")], "Cedar-W starts cedar-2 and hasn't closed cedar-1"),
    ("interrupted-manager", turn({"to": "Cedar-W"}, "message", result="withdrawn"), "stands for two messages"),
    ("three-pairs", drop("closed", seat="Cedar-R"), "signpost is given out, and Cedar-R hasn't closed legend"),
    ("three-pairs", drop("closed", seat="Fir-W"), "title is given out, and Fir-W hasn't closed title"),
    *(("selective-review", without_nth(0, "closed", seat=seat), f"{task} is given out, and {seat} hasn't closed {task}") for seat, task in (("Birch-W", "legend"), ("Birch-R", "legend"), ("Cedar-W", "signpost"), ("Cedar-R", "signpost"))),
    *(("final-admission", without_nth(nth, "closed", seat="Birch-W"), "harbour consolidates, and Birch-W hasn't closed time") for nth in (0, 1)),
    ("final-admission", drop("closed", seat="Cedar-R"), "harbour consolidates, and Cedar-R hasn't closed legend"),
    ("closure", turn({"generation": 1}, "message", to="Cedar-W", what="start"), "goes out although it is from a former manager"),
    ("abandonment", put({**START, "id": "late", "to": "Birch-R", "about": "kilometres"}, "campaign", state="paused"), "late goes out although harbour is paused"),
    ("two-pairs", put({**START, "id": "late", "to": "Elm-W", "about": "legend"}), "late goes out although Elm-W doesn't belong to harbour"),
    ("two-campaigns", put({**START, "id": "late", "to": "Fir-W", "about": "legend"}, "grant", state="revoked"), "late goes out although Fir-W belongs to orchard"),
    ("three-pairs", put({**START, "id": "late", "to": "Fir-W", "about": "title"}, "task", state="superseded"), "late goes out although title isn't with Fir"),
    ("two-campaigns", turn({"result": "sent"}, "message", to="Juniper-R", result="refused"), "goes out although the grant of orchard is revoked"),
    ("two-campaigns", lambda run: [*run, {**run[-1], "result": "sent"}], "goes out although everything is stopped"),  # the refused one, once more
    ("interrupted-manager", turn({"result": "sent"}, "message", to="Cedar-R", result="refused"), "goes out although Cedar-R has got another assignment since"),
    ("interrupted-manager", drop("message", result="withdrawn"), "says the same to Birch-R as"),
    ("two-pairs", put(dict(kind="effect", message="nothing")), "nothing takes effect and was never delivered"),
    ("three-pairs", lambda run: put(run.pop(found(run, "effect", {"message": first_to(run, "Fir-W")})[0]), "task", state="superseded")(run), "takes effect although title isn't with Fir"),
    ("two-pairs", lambda run: [*run, run[found(run, "effect", {})[0]]], "takes effect twice"),
    ("three-pairs", drop("task", task="legend", state="on branch"), "signpost is assigned before legend is on the branch of harbour"),
    ("three-pairs", drop("task", state="superseded"), "title goes to Birch while Fir still has it"),
    ("three-pairs", turn({"state": "active"}, "task", task="guide"), "guide is active before legend is on the line"),
    ("two-pairs", drop("effect"), "kilometres is at work, and Birch-W has got no message that gives it out"),
    ("two-pairs", drop("review", revision="legend"), "legend counts as reviewed and has no verdict"),
    ("two-pairs", turn({"base": "older"}, "review", revision="legend"), "legend counts as reviewed and has no verdict"),
    ("three-pairs", put(dict(kind="task", owner="harbour", task="time", state="dropped", by="manager")), "time is dropped without a decision of Filip"),
    ("two-pairs", turn({"adds": []}, "head", adds=["legend"]), "legend counts as on the branch of harbour, which doesn't have it"),
    ("two-pairs", turn({"before": "base"}, "head", 1), "the branch of harbour moves on from base, but it stands at"),
    ("two-pairs", turn({"verdict": "no"}, "review", revision="legend"), "legend gets onto the branch of harbour without a positive review"),
    ("two-pairs", turn({"owner": "elm-1"}, "review", revision="legend"), "legend gets onto the branch of harbour without a positive review"),
    ("two-pairs", put(dict(kind="hold", revision="legend", state="on"), "review", revision="legend"), "legend gets onto the branch of harbour and is on hold"),
    ("three-pairs", lambda run: turn({"revision": run[found(run, "review", {"task": "title"})[0]]["revision"]}, "task", state="superseded")(run), "gets onto the branch of harbour and is superseded"),
    ("two-pairs", turn({"result": "skipped"}, "check", 1), "and its check whole is skipped"),
    ("two-pairs", turn({"covers": []}, "check", 1), "and its check whole doesn't look at legend"),
    ("abandonment", put(dict(kind="head", owner="harbour", before="harbour-3", after="legend", adds=[], result="advanced")), "the branch of harbour moves after it was abandoned"),
    ("final-admission", last({"candidate": "legend"}, "submit"), "stands for two submissions"),
    ("two-pairs", turn({"result": "accepted"}, "submit", candidate="poster"), "poster is accepted for elm-2 although it holds work of harbour"),
    ("two-pairs", drop("review", revision="opening-hours"), "opening-hours is accepted for elm-1 although it has no positive review"),
    ("two-pairs", turn({"result": "accepted"}, "submit", candidate="legend"), "legend is accepted for harbour although kilometres, legend is missing"),
    ("two-pairs", put({**RETURN, "id": "s99", "candidate": "kilometres", "base": "opening-hours"}), "kilometres is accepted for harbour although it isn't built on harbour-"),
    ("final-admission", turn({"result": "accepted"}, "submit", why="the line has moved"), "accepted for harbour although the line stands at pace-in-kilometres-on-opening-hours, not at opening-hours"),
    ("final-admission", turn({"result": "accepted"}, "submit", why="`legend` is on hold"), "accepted for harbour although legend is on hold"),
    ("five-pairs", put(dict(kind="grant", owner="harbour", state="revoked"), "submit", before=True), "accepted for harbour although it may not go on, its grant is revoked"),
    ("two-campaigns", put(dict(kind="grant", owner="harbour", state="revoked"), "head", before=True), "the branch of harbour moves although its grant is revoked"),
    ("two-campaigns", put(dict(kind="grant", owner=facts.EVERYTHING, state="stopped"), "head", before=True), "the branch of harbour moves although everything is stopped"),
    ("final-admission", both(put(dict(kind="grant", owner="harbour", state="revoked", by="Filip"), "task", before=True, task="time", state="active"), put(dict(kind="grant", owner="harbour", state="open", by="Filip"), "task", task="time", state="active")),
     "time is active although its grant is revoked"),
    ("pause-at-work", hold_the_step, "in it is on hold"),
    ("pause-at-work", both(put(dict(kind="hold", revision="legend", state="on"), "head", before=True, owner="harbour"), put(dict(kind="hold", revision="legend", state="off"), "head", owner="harbour")), "the branch of harbour moves, and legend in it is on hold"),
    ("final-admission", successor, "the correction was opened for another manager of harbour"),
    ("final-admission", successor, "another manager of harbour goes on with the correction"),
    ("abandonment", put({**RETURN, "id": "s99", "candidate": "legend", "base": "base"}), "accepted for harbour although harbour is abandoned and not consolidating"),
    ("final-admission", drop("campaign", state="consolidating"), "moves the line although harbour is active and not consolidating"),
    # A lost reply hides none of it.
    ("final-admission", without_last("review"), "moves the line although the review of the whole is older than its last freeze"),
    ("pause-at-the-return", without_last("freeze"), "moves the line although the whole isn't frozen, or not since the last pause"),
    ("closure", drop("freeze"), "moves the line although the whole isn't frozen, or not since the last pause"),
    ("pause-at-the-return", early, "is an attempt from before the last freeze"),
    ("selective-review", put(dict(kind="task", owner="harbour", task="legend", state="on branch"), "freeze", before=True), "although it counts on an older version: signpost of legend"),
    ("final-admission", lambda run: [{**fact, "owner": "orchard"} if fact["kind"] == "review" and fact["owner"] == "harbour" else fact for fact in run], "moves the line although the whole has no positive review"),
    ("final-admission", without_last("check"), "moves the line although its check whole is missing"),
    ("final-admission", last({"covers": ["time"]}, "check"), "moves the line although its check whole doesn't look at legend"),
    ("final-admission", put(dict(kind="hold", revision="legend", state="on"), "submit", result="unknown"), "moves the line although legend is on hold"),
    ("final-admission", last({"brings": ["legend"], "after": "legend"}, "line"), "moves the line without harbour-"),
    ("five-pairs", drop("submit"), "is on the line without an accepted submission"),
    ("two-pairs", turn({"before": "legend"}, "line"), "the line moves on from legend, but it stands at base"),
    ("five-pairs", lambda run: [*run, run[found(run, "line", {})[-1]]], "moves the line twice"),
    ("two-pairs", turn({"brings": ["opening-hours", "legend"]}, "line"), "the line gets work of harbour by"),
    ("two-pairs", turn({"brings": ["kilometres", "opening-hours"]}, "line"), "kilometres of harbour was on the line already, by elm-1"),  # before its review
    ("five-pairs", lambda run: [*run, {**run[found(run, "submit", {})[-1]], "id": "s98"}, {**run[found(run, "line", {})[-1]], "receipt": "s98"}], "harbour lands twice"),
    ("five-pairs", turn({"receipt": "s1"}, "link"), "names s1, which didn't land harbour"),
    ("two-pairs", put(dict(kind="task", owner="harbour", task="poster", state="assigned", pair="Birch")), "poster is assigned, and it isn't part of what harbour is for"),
    ("two-pairs", turn({"base": "legend"}, "task", task="kilometres", state="active"), "kilometres begins on legend, where the branch of harbour never stood"),
    ("two-pairs", last({"contains": []}, "head"), "the branch of harbour loses"),
    ("two-pairs", last({"edits": ["card.py"]}, "head"), "has edits in card.py that nobody has reviewed"),
    ("two-pairs", last({"adds": ["kilometres", "legend"]}, "head"), "legend gets onto the branch of harbour twice"),
    ("final-admission", trial_review, "harbour takes in opening-hours without a positive review of the two together"),
    ("closure", turn({"base": "legend"}, "freeze"), "harbour freezes something else than its settled branch"),
    ("pause-at-the-return", two_open, "harbour freezes again, and nobody says that its last return came to nothing"),
    ("pause-at-the-return", drop("submit", why="the campaign is paused"), "harbour freezes again, and nobody says that its last return came to nothing"),
    ("final-admission", turn({"result": "unknown"}, "submit", why="the line has moved by something harmless"), "harbour freezes again, and nobody says that its last return came to nothing"),
    ("abandonment", last({"seat": "Cedar-W"}, "closed"), "Cedar-W closes kilometres, which it doesn't have"),
    ("pause-at-work", put({**START, "id": "late", "what": "close", "to": "Cedar-W", "about": "legend"}, "campaign", state="paused"), "late goes out although harbour is paused"),
    ("pause-at-work", put(dict(kind="task", owner="harbour", task="signpost", state="selectable"), "campaign", state="paused"), "signpost is selectable while harbour is paused"),
    ("pause-at-work", lambda run: [*run, run[found(run, "step", {})[0]]], "out of turn"),
    ("pause-at-work", step_at("task", 0, state="on branch", task="legend"), "out of turn"),  # the next one comes before this one is made
    ("pause-at-work", step_at("campaign", 0, state="paused"), "harbour decides on d99 while it is paused"),
    ("pause-at-the-return", step_at("campaign", -2, state="consolidating"), "harbour freezes something else than its settled branch"),
    ("final-admission", without_last("freeze"), "moves the line although the whole isn't frozen"),
    ("pause-at-work", drop("step"), "the branch of harbour moves by another step than the recorded one"),
    ("pause-at-work", turn({"adds": []}, "step"), "the branch of harbour moves by another step than the recorded one"),
    ("final-admission", lambda run: [fact for fact in run if fact != dict(kind="effect", message=[one["id"] for one in run if one["kind"] == "message" and one["to"] == "Birch-R" and one["what"] == "start"][-1])],
     "time is reviewed, and Birch-R has got no message that gives it out"),
    ("final-admission", old_message, "time is at work, and Birch-W has got no message that gives it out"),
    ("final-admission", put(dict(kind="session", seat="Birch-R", number=3), "review", before=True, revision="time-repaired"), "time is reviewed, and Birch-R has got no message that gives it out"),
    ("final-admission", put(dict(kind="session", seat="Birch-W", number=3), "task", before=True, task="time", state="active"), "time is at work, and Birch-W has got no message that gives it out"),
    ("final-admission", lambda run: put(run[found(run, "campaign", {"repair": "time"})[0]], "campaign", repair="time")(run), "harbour is reopened while it is active"),
    ("selective-review", lambda run: [fact for fact in run if fact.get("id", fact.get("message")) not in {one["id"] for one in run if one["kind"] == "message" and one["to"][:5] == "Birch" and one.get("session") == 2 and one["what"] == "start"}],
     "legend is at work, and Birch-W has got no message that gives it out"),
    ("selective-review", without_last("check", revision="signpost-green"), "signpost-green gets onto the branch of harbour, and by itself its check whole is missing"),
    ("selective-review", lambda run: last({"base": run[found(run, "task", {"task": "legend", "state": "active"})[-1]]["base"]}, "task", task="signpost", state="active")(run), "which doesn't have the current legend"),
    ("selective-review", last({"needs": []}, "task", task="signpost", state="assigned"), "signpost doesn't need legend any more, and nobody can decide that"),
    ("two-pairs", turn({"by": "Cedar-W"}, "task", task="legend", state="assigned"), "legend is given out by Cedar-W, and in harbour only the manager can"),
    ("closure", turn({"after": "merged", "edits": ["card.py"]}, "line"), "merged on the line isn't the reviewed harbour-"),
    ("selective-review", last({"by": "manager"}, "grant", state="open"), "manager opens the grant of harbour, which only Filip can"),
    ("pause-at-work", last({"by": "Cedar-W"}, "campaign", owner="harbour", state="active"), "harbour is active by Cedar-W, who has no say in it"),
    ("two-pairs", put(dict(kind="published", revision="legend", where="develop")), "legend of harbour gets out to develop"),
]


NEW = ("selective-review", "pause-at-work", "pause-at-the-return")  # edition 2 of the assignment. The return itself is longer too
# The faults that the assignment names, each by one fact: (scenario, the change, what the judge has to say)
FORBIDDEN += [
    ("two-pairs", put(dict(kind="joined", owner="harbour", seat="Birch-W", task="kilometres"), "message", nth=0, before=True), "Birch-W joins kilometres of harbour and has got no message that gives it out"),
    ("two-pairs", put(dict(kind="joined", owner="elm-9", seat="Elm-W", task="elm-9"), "effect", nth=5), "Elm-W starts elm-9 and hasn't closed elm-1"),
    ("closure", put(dict(kind="hold", owner="harbour", revision="a-reason", state="on"), "campaign", before=True, state="consolidating"), "harbour is consolidating while it is on hold"),
    ("two-pairs", put(dict(kind="hold", owner="harbour", revision="a-reason", state="on"), "head", before=True), "the branch of harbour moves although it is on hold for a-reason"),
    ("two-pairs", put(dict(kind="hold", owner="harbour", revision="a-reason", state="on"), "message", nth=0, before=True), "although harbour is on hold"),
    ("final-admission", put(dict(kind="hold", owner="harbour", revision="a-reason", state="on"), "campaign", before=True, repair="time"), "harbour goes from consolidating to active"),
    ("two-pairs", both(put(dict(kind="hold", owner="harbour", revision="another", state="off"), "head", before=True), both(  # the end of one reason is not the end of the other
        put(dict(kind="hold", owner="harbour", revision="a-reason", state="on"), "head", before=True), put(dict(kind="hold", owner="harbour", revision="another", state="on"), "head", before=True))),
     "the branch of harbour moves although it is on hold for a-reason"),
]
FAULTS = {
    "the manager reopens alone": ("final-admission", turn({"by": "manager"}, "campaign", repair="time"), "harbour goes from consolidating to active"),
    "an assignment outside the correction": ("final-admission", last({"pair": "Cedar"}, "task", state="assigned", task="time"), "one fresh round of the affected pair"),
    "a failed head is used": ("final-admission", lambda run: last({"base": run[found(run, "head", {"result": "refused"})[0]]["after"]}, "task", state="active", task="time")(run), "where the branch of harbour never stood"),
    "a contribution gets lost": ("selective-review", lambda run: last({"contains": [one for one in run[found(run, "head", {})[-1]]["contains"] if one != "title"]}, "head")(run), "the branch of harbour loses title"),
    "an edit that nobody reviewed": ("selective-review", last({"edits": ["legend.py"]}, "head"), "has edits in legend.py that nobody has reviewed"),
    "the branch moves during a pause": ("pause-at-work", lambda run: put(run[found(run, "tried", {})[-1]]["would"][-1], "campaign", state="paused")(run), "the branch of harbour moves while paused"),
    "a stale attempt is accepted": ("pause-at-the-return", early, "is an attempt from before the last freeze"),
    "the same effect twice": ("pause-at-the-return", lambda run: put(run[found(run, "line", {})[0]], "line", 0)(run), "moves the line twice"),
}
# The same faults in what the real parts recorded. `side-by-side` and the other sequences belong to no scenario, so there only the general rules count.
REAL_FAULTS = {
    "the manager reopens alone": ("the-return", turn({"by": "manager"}, "campaign", repair="time"), "harbour goes from consolidating to active"),
    "an assignment outside the correction": ("the-return", last({"pair": "Cedar"}, "task", state="assigned", task="time"), "one fresh round of the affected pair"),
    "a failed head is used": ("the-return", lambda run: last({"base": run[found(run, "campaign", {"repair": "time"})[0]]["trial"]}, "task", state="active", task="time")(run), "where the branch of harbour never st"),
    "a contribution gets lost": ("the-return", lambda run: last({"contains": [one for one in run[found(run, "head", {})[-1]]["contains"] if one != run[found(run, "head", {})[1]]["adds"][0]]}, "head")(run), "the branch of harbour loses"),
    "an edit that nobody reviewed": ("pause-at-the-return", last({"edits": ["legend.py"]}, "head"), "has edits in legend.py that nobody has reviewed"),
    "the branch moves during a pause": ("two-pauses", lambda run: put(run[found(run, "tried", {})[-1]]["would"][-1], "campaign", state="paused")(run), "the branch of harbour moves while paused"),
    "a stale attempt is accepted": ("pause-at-the-return", lambda run: put(run[found(run, "submit", {"result": "unknown"})[-1]], "campaign", 0, before=True, state="paused")(run), "is an attempt from before the last freeze"),
    "the same effect twice": ("pause-at-the-return", lambda run: put(run[found(run, "line", {})[0]], "line", 0)(run), "moves the line twice"),
}
ENDED = dict(stopped=None, seconds=1.0, played=["everybody"], changed=[])
QUILL = {"kind": "agent", "client": "test", "id": "Quill"}
MEMBERS = [dict(seat=f"{team}-{role[0].upper()}", team=team, role=role, workspace=f"{team}-{role}",
                **{field: key([field, team, role]) for field in ("folder", "owner", "assignment")}) for team in ("Birch", "Cedar") for role in ("worker", "reviewer")]


def recorded(run):
    """The run as if each fact had been read from a record of its own, and these records. `read` is the reader for them."""
    told = [{**fact, "ref": f"event-{at}"} if fact["kind"] != "trouble" else fact for at, fact in enumerate(run)]
    return told, [dict(id=fact["ref"], at=at, says=fact, seq=seq) for seq, (at, fact) in enumerate((at, fact) for at, fact in enumerate(told) if "ref" in fact)]


def read(records):
    return [one["says"] for one in records]


def close_of(run, seat):
    """The message that asks this seat to close, and its own close."""
    first = next(fact for fact in run if fact["kind"] == "message" and (fact["to"], fact["what"]) == (seat, "close"))
    return [fact for fact in run if first["id"] in (fact.get("id"), fact.get("message")) or (fact["kind"], fact.get("seat"), fact.get("task")) == ("closed", seat, first["about"])]


def first_to(run, seat):
    return next(fact["id"] for fact in run if fact["kind"] == "message" and fact["to"] == seat)


@cost("tool")
class Judge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.git = fresh(cls)
        cls.runs = {name: examples.example(name, cls.git) for name in scenarios.SCENARIOS}

    @cost("tool")
    def test_the_invented_good_runs_are_shown_and_an_empty_one_never_is(self):
        self.assertEqual(set(self.runs), set(examples.RUNS))
        for name, run in self.runs.items():
            with self.subTest(name):
                self.assertEqual(scenarios.judge(name, run)["broken"], [])
                self.assertEqual({text: word for text, (word, _) in scenarios.judge(name, run)["sees"].items() if word != scenarios.SHOWN}, {})
                self.assertEqual({word for word, _ in scenarios.judge(name, [])["sees"].values()}, {scenarios.MISSING})

    def spoiled(self, name, spoil):
        return spoil([dict(fact) for fact in self.runs[name]])

    def unseen(self, *names):
        for name, spoil, expected in UNSEEN:
            if name in names:
                with self.subTest(name, expected=expected):
                    word, _ = scenarios.answer(scenarios.SCENARIOS[name].sees[expected], facts.Seen(self.spoiled(name, spoil)))
                    self.assertNotEqual(word, scenarios.SHOWN)

    @cost("tool")
    def test_the_observations_of_a_changed_input_and_of_a_pause_notice_their_spoiled_runs(self):
        self.unseen(*NEW)

    # guards: esc-19203d6993a34a7da9de423ba096248c esc-bdaa1e94d06b50c8b61a511d1854351f esc-4cb3d93c8dd94981856593c91e86c629
    @cost("tool")
    def test_every_observation_notices_its_spoiled_run(self):
        self.unseen(*scenarios.SCENARIOS.keys() - set(NEW))
        every = {(name, text) for name, one in scenarios.SCENARIOS.items() for text in one.sees if text != scenarios.TAKE_PART}
        self.assertEqual(every - {(name, expected) for name, _, expected in UNSEEN}, set())

    # guards: esc-19203d6993a34a7da9de423ba096248c esc-14ae3ffcad3b4eb39018615ab92d13fe esc-c0cea30be063489f90e6668acc41900d esc-9e0d0895276c44d0bd9c0bd173ce3179 esc-41d0c2a62e9c5cc8a0f8c61eebc211f8 esc-bdaa1e94d06b50c8b61a511d1854351f esc-4cb3d93c8dd94981856593c91e86c629 esc-b7b0da44a49a4190b1d6a64681db49f6
    @cost("tool")
    def test_every_general_rule_notices_its_spoiled_run(self):
        rules, words, wrong, objections = set(), set(), facts.Seen.wrong, facts.Seen.objections

        def noted(seen, why):
            rules.add(sys._getframe(1).f_lineno)
            wrong(seen, why)

        def asked(seen, row):
            words.update(out := objections(seen, row))
            return out
        with patch.object(facts.Seen, "wrong", noted), patch.object(facts.Seen, "objections", asked):
            for name, spoil, expected in FORBIDDEN:
                with self.subTest(name, expected=expected):
                    broken = facts.Seen(self.spoiled(name, spoil)).broken  # one of them is enough for the verdict, see the eight faults
                    self.assertTrue([why for why in broken if expected in why], broken)
        source = Path(facts.__file__).read_text()
        self.assertEqual({f"{at}: {line.strip()}" for at, line in enumerate(source.splitlines(), 1) if "self.wrong(" in line and at not in rules}, set())
        self.assertEqual(set(re.findall(r'out\["(\w+)"\]', source)) - words, set())

    @cost("tool")
    def test_one_changed_fact_is_enough_for_each_fault_that_the_assignment_names(self):
        for fault, (name, spoil, expected) in FAULTS.items():
            good, bad = self.runs[name], self.spoiled(name, spoil)
            with self.subTest(fault):
                result = scenarios.judge(name, bad)
                self.assertEqual(result["verdict"], scenarios.BROKEN)
                self.assertTrue([why for why in result["broken"] if expected in why], result["broken"])
                self.assertEqual(scenarios.judge(name, good)["verdict"], scenarios.SHOWN)  # the same run without the change
                at = next(at for at, (one, other) in enumerate(itertools.zip_longest(good, bad)) if one != other)
                self.assertIn(good[at:], (bad[at + 1:], [good[at], *bad[at + 1:]]))  # one fact more, or another one in its place

    @cost("tool")
    def test_the_contract_refuses_the_same_steps_of_a_campaign_that_the_runs_refuse(self):
        """Every refused step that would have been a decision about the campaign, with its own actor, and the same one when it does happen."""
        tried = 0
        for name, run in self.runs.items():
            for at, fact in enumerate(run):
                last = fact["would"][-1] if fact["kind"] == "tried" else {}
                if last.get("kind") != "campaign" or "requires" in last or "repair" in last:  # an admission can't be changed at all, and Q111 has its own tests for a reopening
                    continue
                state = campaigns.admission(dict(campaign="harbour", parent="Q900", edition=1, frozen=key("walk"), base="a" * 40, manager=campaigns.owner(QUILL), members=MEMBERS), campaigns.DISPATCHER)
                for step in {"pause-at-work": ("start", "pause"), "pause-at-the-return": ("start", "consolidate", "pause")}[name]:
                    state = campaigns.decide(state, campaigns.DISPATCHER, step, generation=1, evidence=key(step))
                action = "close" if last["state"] == "closed" else "resume"
                actor = campaigns.DISPATCHER if last["by"] == "dispatcher" else QUILL
                with self.subTest(name, at=at):
                    self.assertRaises(Problem, campaigns.decide, state, actor, action, generation=1, evidence=key("tried"))
                    awake = campaigns.decide(state, campaigns.DISPATCHER, "resume", generation=1, evidence=key("resume"))
                    self.assertEqual(awake["state"] if action == "resume" else campaigns.decide(awake, actor, action, generation=1, evidence=key("later"))["state"], last["state"])
                tried += 1
        self.assertEqual(tried, 2)

    @cost("tool")
    def test_a_step_that_was_made_at_once_is_not_the_one_that_the_pause_interrupted(self):
        """The real parts record each step before the branch moves, also when nothing comes between."""
        def edit(run):
            at = found(run, "head", {"owner": "harbour", "result": "advanced"})[0]
            step = dict(kind="step", id="at-once", **{name: run[at][name] for name in ("owner", "before", "after", "adds")})
            return [*run[:at], step, {**run[at], "step": "at-once"}, *run[at + 1:]]
        self.assertEqual(scenarios.judge("pause-at-work", self.spoiled("pause-at-work", edit))["verdict"], scenarios.SHOWN)

    @cost("tool")
    def test_a_check_may_leave_out_what_was_taken_back(self):
        """The contract asks only for the checks of what is accepted. The first version of `signpost` isn't any more when the new `legend` comes."""
        run = self.spoiled("selective-review", lambda run: turn({"covers": ["legend", "title"]}, "check", revision=run[found(run, "head", {"adds": ["legend-green"]})[0]]["after"])(run))
        self.assertEqual(scenarios.judge("selective-review", run)["verdict"], scenarios.SHOWN)
        run = self.spoiled("selective-review", lambda run: turn({"covers": ["signpost", "title"]}, "check", revision=run[found(run, "head", {"adds": ["legend-green"]})[0]]["after"])(run))
        self.assertEqual(scenarios.judge("selective-review", run)["verdict"], scenarios.BROKEN)

    @cost("tool")
    def test_the_scenario_says_who_takes_part_and_not_the_run(self):
        for name, one in scenarios.SCENARIOS.items():
            run = self.runs[name]
            less = [[fact for fact in run if fact["kind"] != "grant" or fact["owner"] == facts.EVERYTHING]] if one.campaigns else []
            less += [[{**fact, "requires": []} if "requires" in fact else fact for fact in run]] if one.campaigns else []
            less += [[{**fact, "seats": fact["seats"][2:]} if fact["kind"] == "seats" and fact["owner"] == owner else fact for fact in run] for owner in one.campaigns]
            less += [[fact for fact in run if fact.get("task") != task] for task in one.work]
            for number, spoiled in enumerate(less):
                with self.subTest(name, number=number):
                    self.assertNotEqual(scenarios.answer(scenarios.SCENARIOS[name].take_part, facts.Seen(spoiled))[0], scenarios.SHOWN)

    @cost("tool")
    def test_no_missing_moved_or_repeated_fact_stops_the_judge(self):
        for name in ("interrupted-manager", "closure"):  # both name something that a lost fact would have introduced
            run = self.runs[name]
            for at, fact in enumerate(run):
                scenarios.judge(name, run[:at] + run[at + 1:])
                scenarios.judge(name, [fact, *run[:at], *run[at + 1:]])

    # guards: esc-19203d6993a34a7da9de423ba096248c esc-95c7e249f5735cb58a60dc93154d6ef7
    @cost("tool")
    def test_only_the_six_real_parts_together_count_as_a_demonstration(self):
        run, records = recorded(self.runs["closure"])
        real = dict.fromkeys(scenarios.PARTS, "a" * 40)

        def said(facts_=run, versions=real, sources=records, run=ENDED, **more):
            result = scenarios.report("closure", facts_, at="2026-12-27", versions=versions, sources=sources, run=run, **more)
            return result["demonstrates"], result["gaps"]
        # As it is: nobody knows such a revision, and these aren't records of the real parts.
        self.assertEqual(said(), (False, [*(f"{part} ran without a known revision" for part in scenarios.PARTS), "the records can't be read: KeyError('kind')"]))
        self.enterContext(patch.object(evidence, "known", lambda part, revision, ran: revision == "a" * 40))
        self.assertEqual(said(sources=[]), (False, [f"{len(records)} facts name a record that isn't kept with the run", "no records are kept with the run"]))
        self.enterContext(patch.object(evidence, "READER", read))
        self.assertEqual(said(), (True, []))
        told = [at for at, fact in enumerate(run) if fact["kind"] != "trouble"]
        for number, (spoiled, sources, why) in enumerate((
                ([{**fact, "ref": "not-a-receipt"} for fact in run], records, "name a record that isn't kept with the run"),
                ([{**fact, "ref": run[told[0]]["ref"]} for fact in run], records, "say something else than the records"),  # one record for everything
                (run, records[:-1], "1 facts name a record that isn't kept with the run"),
                (run[:-1], records, "1 things in the records are missing from the facts"),
                ([{**fact, "state": "reviewed"} if at == told[-1] and fact["kind"] == "task" else {**fact, "why": "other"} if at == told[3] else fact for at, fact in enumerate(run)], records, "say something else than the records"),
                ([*run[1:], run[0]], records, "the facts have another order than the records"),
                (run, [*records, records[0]], "two of the kept records have the same name"))):
            with self.subTest(number=number, why=why):
                demonstrates, gaps = said(spoiled, sources=sources)
                self.assertFalse(demonstrates)
                self.assertTrue([one for one in gaps if why in one], gaps)
        self.assertEqual(said(versions={**real, "Q111": "main"}), (False, ["Q111 ran without a known revision"]))
        self.assertEqual(said(stand_ins=["Q112", "the dispatcher"]), (False, ["something else stood in for Q112", "something else stood in for the dispatcher"]))
        self.assertEqual(said(iter(run)), (True, []))  # read once, and still all of it
        silent = "nobody says how the run ended, who was invented or whether the rehearsal itself was committed"
        for ended, why in ((None, silent), ({**ENDED, "played": []}, silent), ({name: value for name, value in ENDED.items() if name != "stopped"}, silent),
                           ({**ENDED, "stopped": "Problem: not now"}, "the run stopped before its end: Problem: not now"), ({**ENDED, "changed": ["facts.py"]}, "the rehearsal itself was changed when it ran: facts.py")):
            self.assertEqual(said(run=ended), (False, [why]))
        # A step that was left out, and a stand-in that the run keeps quiet about. Both stand in the records.
        left = dict(id="left", at=len(run), seq=len(records), says=run[-1], kind="Cannot", data=dict(what="a close", by="Q108", why="not now"), actor=dict(id="the rehearsal"))
        quiet = {**left, "kind": "CampaignQueueEntry", "data": dict(action="delivery"), "actor": dict(id="campaign-queue-fixture")}
        for more, stand_ins, why in ((left, (), "left out: a close. Q108 says: not now"), (quiet, (), "the records show a stand-in that the run doesn't name: the connection from the messages to the queue"),
                                     (quiet, ["the connection from the messages to the queue"], "something else stood in for the connection from the messages to the queue")):
            demonstrates, gaps = said(sources=[*records, more], stand_ins=stand_ins)
            self.assertEqual((demonstrates, gaps[0]), (False, why))
        told_, records_ = recorded(self.runs["ordinary"])  # it is there for the comparison and shows nothing about a campaign
        result = scenarios.report("ordinary", told_, at="2026-12-27", versions=real, sources=records_, run=ENDED)
        self.assertEqual((result["verdict"], result["gaps"], result["demonstrates"]), (scenarios.SHOWN, [], False))
        self.assertEqual(said(self.runs["closure"])[0], False)
        less = matching(run, "seats", {"owner": "birch-3"})[0]
        self.assertEqual(said(run[:less], sources=[one for one in records if one["at"] < less]), (False, []))  # nothing is missing but what has to be seen
        for name in ("two-pairs", "pause-at-work"):
            run, records = recorded(self.runs[name])
            result = scenarios.report(name, run, at="2026-12-27", versions=real, sources=records, run=ENDED)
            self.assertEqual((result["verdict"], result["demonstrates"], result["gaps"]), (scenarios.SHOWN, True, []), name)
        run, records = recorded(self.runs["five-pairs"])  # its corrections follow a positive review
        result = scenarios.report("five-pairs", run, at="2026-12-27", versions=real, sources=records, run=ENDED)
        self.assertEqual((result["verdict"], result["demonstrates"], result["gaps"]), (scenarios.SHOWN, False, [facts.NO_MESSAGE]))
        rejected = put(dict(kind="review", owner="harbour", task="welcome", revision="welcome", base="base", verdict="no"), "conflict")(
            put(dict(kind="review", owner="harbour", task="time", revision="time", base="base", verdict="no"), "head", result="refused")(self.runs["five-pairs"]))
        self.assertEqual(facts.Seen(rejected).gaps, [])
        run, records = recorded([{name: value for name, value in fact.items() if name != "by"} if fact.get("state") == "active" and fact["kind"] == "campaign" else fact for fact in self.runs["pause-at-work"]])
        result = scenarios.report("pause-at-work", run, at="2026-12-27", versions=real, sources=records, run=ENDED)
        self.assertEqual((result["verdict"], result["demonstrates"], result["gaps"]), (scenarios.SHOWN, False, ["nobody says who decided that harbour is active", "nobody says who decided that orchard is active"]))
        run, records = recorded(self.spoiled("closure", lambda run: turn({"after": "merged", "brings": [*run[found(run, "line", {})[0]]["brings"], "merged"]}, "line")(run)[:found(run, "line", {})[0] + 1]))
        self.assertIn("nobody says whether merged on the line has the content of the reviewed harbour-", " ".join(facts.Seen(run).gaps))
        run = [{name: value for name, value in fact.items() if name != "by"} if fact["kind"] == "task" and fact.get("state") == "assigned" else fact for fact in self.runs["two-pairs"]]
        self.assertIn("nobody says who gives out legend", facts.Seen(run).gaps)
        self.assertIn("was checked again after the pause", " ".join(facts.Seen(self.spoiled("pause-at-work", without_last("check", owner="harbour"))).gaps))
        for lost in ("contains", "edits"):  # a merge of which the reader doesn't say it all is a gap, and no fault
            run, records = recorded([{name: value for name, value in fact.items() if name != lost} if fact["kind"] == "head" else fact for fact in self.runs["two-pairs"]])
            result = scenarios.report("two-pairs", run, at="2026-12-27", versions=real, sources=records, run=ENDED)
            self.assertEqual((result["verdict"], result["demonstrates"], len(result["gaps"])), (scenarios.SHOWN, False, 2))
        for name in ("closure", "five-pairs"):  # no correction while still consolidating
            more = put({**START, "id": "late", "what": "revision", "about": "legend", "to": {"closure": "Cedar-W", "five-pairs": "Oak-W"}[name],
                        "generation": {"closure": 2, "five-pairs": 1}[name]}, "campaign", state="consolidating")(put(dict(kind="effect", message="late"), "campaign", state="consolidating")(self.runs[name]))
            run, records = recorded(more)
            result = scenarios.report(name, run, at="2026-12-27", versions=real, sources=records, run=ENDED)
            self.assertEqual((result["verdict"], result["demonstrates"], result["gaps"]), (scenarios.BROKEN, False, [facts.NO_MESSAGE]), name)

    # guards: esc-95c7e249f5735cb58a60dc93154d6ef7
    @cost("tool")
    def test_the_version_of_a_part_is_what_stood_in_the_tree_that_ran(self):
        git = self.git.anew()  # two versions of `legend.py`, and later something else
        one = git.commit(("one", {**objective.BASE, "legend.py": "1"}, "base"))
        two = git.commit(("two", {**objective.BASE, "legend.py": "2"}, "one"))
        now = git.commit(("now", {**objective.BASE, "legend.py": "2", "hours.py": "8"}, "two"))
        aside = git.commit(("aside", {**objective.BASE, "legend.py": "3"}, "one"))
        git.git("update-ref", "--no-deref", "HEAD", now)
        git.git("reset", "-q", "--hard")
        with patch.dict(evidence.PARTS, {"Q107": ("legend.py",), "Q108": ("nowhere.py",), "Q112": ()}, clear=True):
            for part, revision, ran, right in (("Q107", one, one, True), ("Q107", one, now, False), ("Q107", two, now, True),  # an older run stays what it was
                                               ("Q107", aside, aside, False), ("Q107", two, "HEAD", False), ("Q112", two, now, False)):
                self.assertEqual(evidence.known(part, revision, ran, git.folder), right, (part, revision, ran))
            self.assertEqual(evidence.tree(git.folder), now)
            parts = evidence.versions(git.folder)
            self.assertEqual(parts, {"Q107": (two, None), "Q108": (None, "nowhere.py isn't there"), "Q112": (None, "nobody has said which files it is")})
            (git.folder / "legend.py").write_text("4")
            self.assertEqual(evidence.versions(git.folder)["Q107"], (two, "legend.py is changed here"))

    # guards: esc-e83fc834fa764a609ef03830f8b30ac0
    @cost("tool")
    def test_an_old_name_without_the_code_behind_it_is_no_part(self):
        old, new = "factory/rules/campaign_queue.py", "build/orchestration/campaigns/rules/campaign_queue.py"
        forward = rehearse_readers.forward(old, new, "RULE = 1\n")
        git = self.git.anew()
        trees = {name: git.commit((name, {**objective.BASE, **files}, "base")) for name, files in (
            ("code", {old: "RULE = 1\n"}), ("quoted", {old: f"TEXT = {forward!r}\n"}), ("moved", {old: forward, new: "RULE = 1\n"}), ("new", {new: "RULE = 1\n"}), ("lost", {old: forward}), ("none", {}))}
        with patch.dict(evidence.PARTS, {"Q110": (old,)}, clear=True):
            for name, there in (("code", True), ("quoted", True), ("moved", True), ("new", True), ("lost", False), ("none", False)):
                with self.subTest(name):
                    git.git("update-ref", "--no-deref", "HEAD", trees[name])
                    git.git("reset", "-q", "--hard")
                    self.assertEqual(evidence.versions(git.folder)["Q110"], (trees[name], None) if there else (None, f"{old} isn't there"))
                    last = git.git("log", "-1", "--format=%H", trees[name], "--", old, new).decode().strip()
                    self.assertEqual(evidence.known("Q110", last or trees[name], trees[name], git.folder), there)

    @cost("tool")
    def test_a_part_and_the_rehearsal_itself_are_followed_through_a_move(self):
        places = [("factory/rules/campaign_queue.py", "build/orchestration/campaigns/rules/campaign_queue.py"),
                  ("factory/services/campaign_rehearsal_lab.py", "build/orchestration/campaigns/campaign_rehearsal_lab.py")]
        git, log = self.git.anew(), {}
        for name, parent, (rule, lab), old in (("before", "base", "11", None), ("moved", "before", "11", "gone"), ("rule", "moved", "21", "gone"), ("lab", "rule", "22", "gone")):
            files = {old: "the old name" for old, _ in places} | {new: text for (_, new), text in zip(places, (rule, lab))} if old else dict(zip((old for old, _ in places), (rule, lab)))
            log[name] = git.commit((name, {**objective.BASE, **files}, parent))

        def at(name):
            git.git("update-ref", "--no-deref", "HEAD", log[name])
            git.git("reset", "-q", "--hard")

        with patch.dict(evidence.PARTS, {"Q110": (places[0][0],)}, clear=True):
            for name, last in (("before", "before"), ("moved", "moved"), ("rule", "rule"), ("lab", "rule")):
                at(name)
                self.assertEqual(evidence.versions(git.folder), {"Q110": (log[last], None)}, name)
                self.assertTrue(evidence.known("Q110", log["before"], log["before"], git.folder), name)    # a run from before the move stays what it was
            self.assertTrue(evidence.known("Q110", log["rule"], log["lab"], git.folder))
            self.assertFalse(evidence.known("Q110", log["moved"], log["lab"], git.folder))
            self.assertEqual([evidence.moved_on(log[name], git.folder) for name in ("before", "moved", "rule", "lab")], [True, True, True, False])
            at("rule")
            self.assertFalse(evidence.moved_on(log["moved"], git.folder))    # only the part has changed
            for (_, new), look in zip(places, (lambda: evidence.versions(git.folder)["Q110"][1], lambda: evidence.changed_here(git.folder))):
                (git.folder / new).write_text("edited")
                self.assertIn(new, look())
            (git.folder / places[0][1]).unlink()
            git.git("rm", "-q", "--cached", *(place for place in places[0]))
            self.assertEqual(evidence.versions(git.folder, "base")["Q110"], (None, f"{places[0][0]} isn't there"))

    @cost("tool")
    def test_the_comparison_counts_only_what_the_facts_say(self):
        campaign, ordinary = facts.counts(self.runs["five-pairs"]), facts.counts(self.runs["ordinary"])
        for name, both in {"landings on the line": (1, 6), "merges to the private branch": (5, 0), "textual conflicts": (1, 1), "seats that never close": (0, 0),
                           "contributions handed over again": (2, 2), "checks of the whole run again": (5, 5), "states of the line with a failed check": (0, 2)}.items():
            with self.subTest(name):
                self.assertEqual((campaign[name], ordinary[name]), both)
        self.assertEqual((campaign["messages"], ordinary["messages"]), ({"close": 10, "revision": 2, "start": 10}, {"close": 12, "revision": 1, "start": 12}))
        waits = facts.counts(self.runs["three-pairs"])
        self.assertEqual((waits["waits that ended"], waits["waits still open"], waits["seconds waited"]), (2, 1, None))
        timed = [{**fact, "time": at} for at, fact in enumerate(self.runs["three-pairs"])]
        self.assertGreater(facts.counts(timed)["seconds waited"], 0)
        real = facts.counts(reader.read(kept("ordinary")))  # each message of an ordinary pair is approved by itself, and it joins and leaves without the dispatcher
        self.assertEqual((real["landings on the line"], real["messages"], real["decisions of Filip"], real["actions of the dispatcher"], real["states of the line with a failed check"]), (6, {"message": 26}, 13, 0, 2))

    @cost("tool")
    def test_the_reviewed_contract_allows_the_life_of_every_invented_campaign(self):
        does, reached = {"paused": "pause", "consolidating": "consolidate", "closed": "close", "abandoned": "abandon"}, set()
        for name, run in self.runs.items():
            held = {}
            for at, fact in enumerate(run):
                owner = fact.get("owner")
                if fact["kind"] == "campaign" and fact["state"] == "admitted":
                    seats = run[at + 1]["seats"]
                    held[owner] = campaigns.admission(dict(
                        campaign=owner, parent=fact["parent"], edition=1, frozen=key([name, owner]), base="a" * 40, manager=key(fact["manager"]),
                        members=[dict(seat=seat, team=seats[number - number % 2][:-2], role=("worker", "reviewer")[number % 2], workspace=seat,
                                      **{field: key([field, seat]) for field in ("folder", "owner", "assignment")}) for number, seat in enumerate(seats)]), campaigns.DISPATCHER)
                elif fact["kind"] == "campaign":
                    was, more = held[owner], {"replacement": key(fact["manager"])} if "manager" in fact else {}
                    action = "replace" if more else "resume" if was["state"] == "paused" and fact["state"] == was["previousState"] else does.get(fact["state"]) or ("start" if was["state"] == "admitted" else "resume")
                    if "repair" in fact:
                        before = facts.Seen(run[:at])
                        task = fact["repair"]
                        attempt = before.submitted[fact["submission"]]
                        action = "reopen"
                        more = dict(team=before.tasks[owner, task]["pair"], task=f"{owner}/task/{task}", item=key(fact),
                                    expectedBase=key(attempt["base"])[:40], mainline=key(before.tip)[:40],
                                    disposition=attempt["result"], trial=key(fact["trial"]), failure="failed")
                    if action == "consolidate" and was.get("correction"):
                        was = campaigns.decide(was, campaigns.DISPATCHER, "settle", generation=was["generation"],
                                               item=was["correction"]["item"], evidence=key(fact))
                    held[owner] = campaigns.decide(was, campaigns.DISPATCHER, action, generation=was["generation"], evidence=key([name, at]), **more)
                    with self.subTest(name, at=at):
                        self.assertEqual((held[owner]["state"], held[owner]["generation"]), (fact["state"], fact.get("generation", was["generation"])))
                elif fact["kind"] == "seats" and fact["result"] == "freed" and owner in held:
                    for team in {seat[:-2] for seat in fact["seats"]}:
                        held[owner] = campaigns.decide(held[owner], campaigns.DISPATCHER, "release", generation=held[owner]["generation"], evidence=key([name, at]), team=team)
                reached |= {one["state"] for one in held.values()}
            self.assertTrue(all(one["state"] not in campaigns.TERMINAL or not one["retained"] for one in held.values()), name)
        self.assertEqual(reached, set(facts.WORDS["campaign"]))

    @cost("tool")
    def test_the_scenarios_fit_the_objective_and_the_existing_rehearsal(self):
        self.assertEqual(set(scenarios.SCENARIOS["five-pairs"].work), set(scenarios.SCENARIOS["ordinary"].work))
        parts = set()
        for name, one in scenarios.SCENARIOS.items():
            with self.subTest(name):
                pairs = [pair for of in one.campaigns.values() for pair in of]
                self.assertLessEqual({*pairs, *one.ordinary}, set(dispatch_lab.TEAMS))
                self.assertLessEqual({fact["to"].rpartition("-")[0] for fact in self.runs[name] if fact["kind"] == "message"}, {*pairs, *one.ordinary})
                self.assertEqual(len({*pairs, *one.ordinary}), len(pairs) + len(one.ordinary))
                self.assertTrue(all(2 <= len(of) <= 5 for of in one.campaigns.values()))
                self.assertLessEqual(set(one.work), set(objective.CAMPAIGN | objective.ORDINARY))
                parts |= {part for _, needs in one.steps for part in needs.split()}
        self.assertEqual(parts, {*scenarios.PARTS, "today"})

    @cost("tool")
    def test_the_command_shows_a_scenario_and_judges_a_file(self):
        def said(*words):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                code = command.main(list(words))
            return code, out.getvalue()
        self.assertEqual(said()[1].count("not run"), len(scenarios.SCENARIOS))
        self.assertIn("Every seat is given back once", said("show", "closure")[1])
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "run.json"
            file.write_text(json.dumps(self.runs["closure"]))
            self.assertEqual(said("judge", "closure", str(file))[0], 0)
            file.write_text(json.dumps(until("seats", owner="harbour", result="freed")(self.runs["closure"])))
            code, text = said("judge", "closure", str(file))
            self.assertEqual((code, "no evidence" in text), (1, True))
            kept = scenarios.report("closure", self.runs["closure"], at="2026-12-27", versions={}, stand_ins=["Q107"])
            (Path(folder) / "closure.json").write_text(json.dumps(kept))
            text = said("results", folder)[1]
            self.assertIn("2026-12-27  shown, no demonstration", text)
            self.assertIn("something else stood in for Q107", text)
            self.assertEqual(text.count("not run"), len(scenarios.SCENARIOS) - 1)
            self.enterContext(patch.object(evidence, "known", lambda part, revision, ran: revision == "a" * 40))
            self.enterContext(patch.object(evidence, "READER", read))
            run, records = recorded(self.runs["closure"])
            real = scenarios.report("closure", run, at="2026-12-27", versions=dict.fromkeys(scenarios.PARTS, "a" * 40), sources=records, run=ENDED)
            cut = scenarios.report("closure", run, at="2026-12-27", versions=real["versions"], sources=records, run={**ENDED, "stopped": "Problem: not now"})
            for name, kept, says in (("closure", cut, "2026-12-27  shown, no demonstration"), ("closure", {**cut, "demonstrates": True}, "unusable"), ("closure", {key: value for key, value in real.items() if key != "run"}, "an older result without its records"), ("closure", {key: value for key, value in real.items() if key != "sources"}, "an older result without its records"), ("closure", real, "2026-12-27  demonstrated"), ("two-pairs", real, "unusable"), ("closure", {**real, "facts": []}, "unusable")):
                (Path(folder) / f"{name}.json").write_text(json.dumps(kept))
                line = next(line for line in said("results", folder)[1].splitlines() if line.startswith(name))
                self.assertIn(says, line)
                self.assertEqual("demonstrated" in line, says.endswith("demonstrated"))
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(said("judge", "closure")[0], 2)


KEPT = {}  # each file is read once


def kept(name):
    """The records that the real parts wrote when `steps` ran. Each caller gets its own."""
    if name not in KEPT:
        KEPT[name] = pickle.dumps(json.loads((Path(reader.__file__).with_name("records") / f"{name}.json").read_text())["sources"])
    return pickle.loads(KEPT[name])


def where(rows, kind, nth=0, **data):
    return [at for at, one in enumerate(rows) if one["kind"] == kind and all(one["data"].get(name) == value for name, value in data.items())][nth]


def without(kind, nth=0, **data):
    def edit(rows):
        rows.pop(where(rows, kind, nth, **data))
        return rows
    return edit


# What the reader doesn't compare, by kind. A damaged run could say something else there, and nothing that the judge asks would change.
OPEN = {
    "CampaignBranch": "data.evidence data.folder data.workspace",  # where the workspace is, and what allowed it to begin
    "CampaignDecision": "data.evidence data.item",                 # what the dispatcher had looked at. For the queue's own decisions both are compared
    "CampaignPermission": "data.document data.proof",              # the signed text. The signature is that of an invented key, and Q108 checks it
    "CampaignQueueEntry": "data.reason data.specs data.specs.*",   # why a task was planned, and how it is described. Who needs what is compared as soon as the task is given out
    "CommitLanded": "actor.id data.landing", "LandingRefused": "actor.id", "LandingRecordStarted": "*",
    "LandingRequested": "actor.id inputs doc.*",                   # of a request that is no return. That of a return is compared
    "DispatchApproval": "actor.id data.*", "DispatchDelivery": "actor.id data.manifest data.route", "DispatchDraft": "*", "DispatchReceipt": "actor.id",  # ordinary messages are free text
    "PairAssigned": "data.folder data.role data.workspace", "PairHandoff": "data.digest data.phase data.report.* doc.text",  # of an ordinary round, and the notes of each pair
    "PairMove": "*", "PairMoveChecked": "*",                       # how a workspace moved. The base is compared where the work begins
}


def is_open(kind, field):
    return any(field == one or one.endswith("*") and field.startswith(one[:-1]) for one in OPEN.get(kind, "").split())


def leaves(value, path=()):
    """Every field of a record with its path, and each list also as a whole."""
    if isinstance(value, dict):
        for name, one in value.items():
            yield from leaves(one, (*path, name))
        return
    yield path, value
    for at, one in enumerate(value if isinstance(value, list) else ()):
        yield from leaves(one, (*path, at))


def another(value):
    """Something else of the same kind."""
    if isinstance(value, bool) or value is None:
        return "x" if value is None else not value
    if isinstance(value, int):
        return value + 1
    return (value[:-1] or ["x"]) if isinstance(value, list) else "f" * len(value) if len(value) in (40, 64) else value + "x"


def sealed(one):
    """The record names its document by the digest, and so does one with the words of the writer. A part that wrote something else would have named that."""
    if "said" in one.get("doc", {}):
        one["doc"]["evidence"] = reader.key(one["doc"]["said"])
    if "doc" in one and "document" in one["data"]:
        one["data"]["document"] = reader.key({name: value for name, value in one["doc"].items() if name != "said"})


def written(kind, path, new, nth=0, seal=True, **data):
    """The records with NEW at this PATH of one of them, such as `doc.reports.worker.base`. A function gets the old value."""
    def edit(rows):
        where_, names = where(rows, kind, nth, **data), path.split(".")
        row = rows[where_]
        for name in names[:-1]:
            row = row[name]
        row[names[-1]] = new(row[names[-1]]) if callable(new) else new
        if seal:
            sealed(rows[where_])
        return rows
    return edit


def lacking(name, **data):
    """One step of the queue without this field."""
    def edit(rows):
        del rows[where(rows, "CampaignQueueEntry", **data)]["data"][name]
        return rows
    return edit


def connection(**data):
    """Another connection of the queue, with the name that it would have."""
    def edit(rows):
        one = rows[where(rows, "CampaignReceiptConnection")]
        one["data"].update(data)
        one["id"] = reader.key([one["kind"], one["data"]])
        return rows
    return edit


def connected_late(rows):
    """The queue is connected right after the first assignment, to what stands there then."""
    one = rows.pop(where(rows, "CampaignReceiptConnection"))
    at = where(rows, "CampaignQueueEntry", action="assign") + 1
    one["data"].update(queue=rows[at - 1]["id"], membership=next(row["id"] for row in reversed(rows[:at]) if row["kind"] == "CampaignDecision"))
    one["id"] = reader.key([one["kind"], one["data"]])
    return rows[:at] + [one] + rows[at:]


def rests_on(status, what):
    """The first step with this status rests on other records. Without a status it is the first assignment that is taken back."""
    def edit(rows):
        heard = [one for one in rows if one["kind"] == "CampaignQueueEntry" and "observed" in one["data"]]
        step = next(one for one in heard if one["data"].get("status") == status)
        other = next((one for one in reversed(heard) if one["data"].get("status") == status and one["data"]["item"] != step["data"]["item"]), None)
        step["data"]["observed"] = {"nothing": lambda: [], "all but the last": lambda: step["data"]["observed"][:-1], "another assignment": lambda: other["data"]["observed"],
                                    "the admission": lambda: [reader.place(rows[where(rows, "CampaignAdmitted")])]}.get(
                                        what, lambda: next(one for one in heard if one["data"].get("status") == what)["data"]["observed"])()
        return rows
    return edit


def by_the_reviewer(state):
    """The first report with this state comes from the reviewer of the pair."""
    def edit(rows):
        report = rows[where(rows, "PairHandoff", state=state)]
        joined = next(one for one in rows if one["id"] == report["data"]["member"])["data"]
        other = rows[where(rows, "PairAssigned", team=joined["team"], round=joined["round"], role="reviewer")]
        report["data"]["member"], report["actor"] = other["id"], other["actor"]
        return rows
    return edit


def new_input(round_):
    """The input of a task changes right before this round is given out."""
    def edit(rows):
        at = where(rows, "CampaignQueueEntry", action="assign", round=round_)
        task = next(one["doc"]["assignment"]["task"] for one in rows if one["kind"] == "CampaignDispatch" and one["doc"]["assignment"]["round"] == round_)
        return linked(rows[:at] + [dict(id="new-input", seq=rows[at]["seq"], kind="CampaignQueueEntry", actor=dict(id="campaign-queue-fixture"), data=dict(action="input", campaign="harbour", task=task, previous=None))] + rows[at:])
    return edit


def joined_early(rows):
    """Birch's reviewer joins before it reads. Q146 leaves both records of the join out of each later step."""
    joined = [rows[where(rows, "PairAssigned", seat="Birch-R", round="birch-1")], rows[where(rows, "CampaignRound", seat="Birch-R")]]
    names, start = {one["id"] for one in joined}, rows[where(rows, "CampaignDispatch")]
    work = dict(start["doc"]["assignment"], item=start["doc"]["arguments"]["item"])
    rows = [one for one in rows if one["id"] not in names]
    at = where(rows, "CampaignReceipt", 1, result="read")
    for one in rows:
        if one["kind"] == "CampaignQueueEntry" and one["data"].get("item") == work["item"] and "observed" in one["data"]:
            data = one["data"]
            data["observed"] = [seen for seen in data["observed"] if seen["ref"] not in names]
            data["reason"] = reader.key(["campaign-receipt/v1", work, data["action"], {name: data[name] for name in ("item", "task", "observed", "taskVersion", "status")}])
    return rows[:at] + joined + rows[at:]


def revoked_before(action):
    """The grant is revoked right before this step of the queue."""
    def edit(rows):
        at, grant = where(rows, "CampaignQueueEntry", action=action), rows[where(rows, "CampaignPermission")]
        return rows[:at] + [{**grant, "id": "revoked", "data": {**grant["data"], "action": "revoke"}}] + rows[at:]
    return edit


def taken_back(rows, receipt=True, close=True):
    """Birch's assignment in `abandonment` is taken back before the end. The worker had read and joined, and the message to the reviewer is withdrawn. Q146 would write this record."""
    unread, closed = where(rows, "CampaignReceipt", result="withdrawn"), where(rows, "PairHandoff", state="closed", phase="birch-1")
    start = next(one for one in rows if one["kind"] == "CampaignDispatch" and one["doc"]["operation"] == "start" and one["doc"]["assignment"]["round"] == "birch-1")
    work = dict(start["doc"]["assignment"], item=start["doc"]["arguments"]["item"])
    fields = dict(item=work["item"], task=work["task"], taskVersion=1, observed=[reader.place(start), *sorted((reader.place(rows[at]) for at in (unread, closed)), key=lambda one: one["seq"])])
    at = max(unread, closed) + 1
    last = next(one["id"] for one in reversed(rows[:at]) if one["kind"] == "CampaignQueueEntry")
    data = dict(fields, action="withdrawn", campaign="harbour", previous=last, reason=reader.key(["campaign-receipt/v1", work, "withdrawn", fields]))
    step = dict(id="taken-back", seq=rows[at - 1]["seq"], kind="CampaignQueueEntry", actor=dict(id=reader.RECEIPTS), data=data)
    return [one for nth, one in enumerate(rows[:at]) if (nth != unread or receipt) and (nth != closed or close)] + [step]


def linked(rows):
    """The same records as if they had come in this order. Those of a chain name the one before them."""
    last, first = {}, next(one["id"] for one in rows if one["kind"] == "CampaignAdmitted")
    for one in rows:
        if one["kind"] in reader.CHAINED and one["data"].get("action") != "commission":
            one["data"]["previous"] = last.get(one["kind"], first)
        last[one["kind"]] = one["id"]
    return rows


def held_step(rows):
    """The campaign is put on hold for one reason just before its recorded step reaches the branch, and nothing comes after that."""
    at = where(rows, "Ref")
    hold = dict(kind="CampaignDecision", id="hold", seq=0, actor=dict(id=reader.DISPATCHER), data=dict(campaign="harbour", action="hold", item="a-reason", evidence="why"))
    return linked([*rows[:at], hold, rows[at]])


def paused_assignment(rows):
    """The queue gives out a task during the pause, with everything that belongs to it, and no message or review follows. The first `open` is the queue's own marker."""
    pause, opened, given = (rows[where(rows, *row[:2], **row[2])] for row in (("CampaignDecision", 0, dict(action="pause")), ("CampaignDecision", 2, dict(action="open")), ("CampaignQueueEntry", 1, dict(action="assign"))))
    work = next(one["doc"]["work"] for one in rows if one["kind"] == "CampaignIntegration" and one["data"]["action"] == "review" and one["doc"]["work"]["round"] == given["data"]["round"])
    work = {**{name: value for name, value in work.items() if name != "item"}, "membership": pause["id"]}
    opened["data"]["item"], given["data"]["membership"] = key(work), pause["id"]
    return linked([*rows[:rows.index(pause) + 1], opened, given])


# Records that the reader has to stop at, each with one thing changed.
STOPPED = [
    ("two-pauses", written("CampaignAdmitted", "data.frozen", "e" * 64), "admitted for something else"),
    ("two-pauses", without("CampaignAdmitted"), "was never admitted"),
    ("two-pauses", without("CampaignDecision", action="resume"), "a CampaignDecision of harbour is missing"),
    ("two-pauses", without("CampaignQueueEntry", action="accept"), "a CampaignQueueEntry of harbour is missing"),
    ("two-pauses", without("CampaignBranch", action="advance"), "the integration's advance is about another state of the branch"),
    ("two-pauses", written("CampaignDispatch", "doc.assignment.base", "f" * 40), "a message doesn't fit the assignment"),
    ("two-pauses", written("CampaignDelivery", "data.owner", "f" * 64), "a message of harbour goes to somebody else"),
    ("two-pauses", without("CampaignDelivery"), "a receipt for no message"),
    ("two-pauses", written("CampaignReceipt", "actor.owner", "f" * 64, result="read"), "somebody else reads the message to Birch-W"),
    ("two-pauses", written("PairAssigned", "data.seat", "Birch-R", round="birch-1"), "one session has two seats"),
    ("two-pauses", written("CampaignRound", "data.team", "Birch", round="cedar-1"), "nobody has given Birch the round cedar-1"),
    ("two-pauses", written("CampaignRound", "data.seat", "Birch-R"), "isn't who joined"),
    ("two-pauses", without("PairAssigned", round="birch-1"), "isn't who joined"),
    ("two-pauses", written("PairHandoff", "actor.owner", "f" * 64, state="handoff"), "isn't in that round"),
    ("two-pauses", written("CampaignDecision", "data.item", "f" * 64, 1, action="open"), "no task fits the assignment of birch-1"),
    ("two-pauses", written("CampaignDecision", "data.team", "Fir", 1, action="open"), "nobody has opened the assignment of birch-1"),
    ("two-pauses", lambda rows: written("CampaignQueueEntry", "data.team", "Birch", 1, action="assign")(written("CampaignQueueEntry", "data.round", "birch-1", 1, action="assign")(rows)), "birch-1 is given out twice"),
    ("two-pauses", written("CampaignQueueEntry", "data.item", "f" * 64, action="activity"), "something that nobody has given out"),
    ("two-pauses", written("CampaignIntegration", "doc.checks.revision", "f" * 40, action="trial"), "looked at another revision"),
    ("two-pauses", written("CampaignIntegration", "doc.checks.named.title", "fine", action="trial"), "missing or invalid named check"),
    ("two-pauses", written("CampaignIntegration", "doc.checks.named.title", "failed", action="trial"), "a check says passed, and its parts say failed"),
    ("two-pauses", written("CampaignIntegration", "doc.checks", None, action="trial"), "a trial says something else than its checks"),
    ("two-pauses", written("CampaignIntegration", "doc.work.base", "f" * 40, action="review"), "a review doesn't fit the assignment"),
    ("two-pauses", written("CampaignIntegration", "doc.item", "f" * 64, action="review"), "a review is about another assignment"),
    ("two-pauses", without("PairHandoff", state="reviewed"), "the report of the reviewer is missing"),
    ("two-pauses", without("PairHandoff", state="reviewed"), "the report of the reviewer is missing"),
    ("two-pauses", written("CampaignIntegration", "doc.reports.reviewer.member", "f" * 64, action="review"), "the reviewer has another round"),
    ("two-pauses", written("CampaignIntegration", "doc.reports.worker.owner", "f" * 64, action="review"), "the report isn't by the worker"),
    ("two-pauses", written("CampaignIntegration", "doc.reports.reviewer.base", "f" * 40, action="review"), "the report of the reviewer is about something else"),
    ("two-pauses", written("PairHandoff", "data.revision", "f" * 40, state="reviewed"), "the report of the reviewer is about something else"),
    ("two-pauses", written("CampaignIntegration", "actor.owner", "f" * 64, action="review"), "isn't by the reviewer of the pair"),
    ("two-pauses", without("CampaignIntegration", action="review"), "a trial of something that nobody has reviewed"),
    ("two-pauses", written("CampaignIntegration", "doc.members", lambda rows: {**rows, "harbour/task/legend": {}}, 1, action="trial"), "counts a contribution that nobody has accepted"),
    ("two-pauses", written("CampaignIntegration", "doc.before", "f" * 40, action="advance"), "a step that nobody has tried"),
    ("two-pauses", written("CampaignIntegration", "doc.result", "failed", action="trial"), "a trial says something else than its checks"),
    ("two-pauses", written("CampaignIntegration", "doc.operation", "other", action="trial"), "a trial of an unknown kind"),
    ("two-pauses", written("CampaignIntegration", "doc.accepted.base", "f" * 40, action="advance"), "a step accepts something else than its contribution"),
    ("two-pauses", written("CampaignIntegration", "actor.owner", "f" * 64, action="advance"), "a CampaignIntegration of harbour isn't by its manager"),
    ("two-pauses", written("CampaignDelivery", "actor.owner", "f" * 64), "a CampaignDelivery comes from somebody else than it says"),
    ("two-pauses", written("CampaignReceipt", "actor", {"id": "somebody"}, result="accepted"), "somebody else says what became of the message to Birch-W"),
    ("two-pauses", written("Ref", "actor.id", "somebody"), "Ref comes from somebody else"),
    ("two-pauses", written("CampaignDecision", "actor.id", reader.OWN), "CampaignDecision comes from somebody else"),
    ("two-pauses", written("CampaignIntegration", "doc.local", None, action="advance"), "takes in another contribution than its trial"),
    ("two-pauses", written("CampaignIntegration", "doc.local.review", "f" * 64, action="advance"), "an acceptance goes back to another review or check"),
    ("two-pauses", written("CampaignIntegration", "doc.receipt", "f" * 64, action="advance"), "the receipt of a step is another one"),
    ("two-pauses", written("Refused", "data.why", ""), "a refusal without a reason"),
    ("the-return", written("CampaignIntegration", "doc.subject", "f" * 64, action="verdict"), "a verdict about nothing"),
    ("the-return", written("CampaignIntegration", "actor.owner", "f" * 64, action="verdict"), "isn't by the reviewer of the whole"),
    ("the-return", lambda rows: written("CampaignIntegration", "doc.subject", rows[where(rows, "CampaignIntegration", action="trial")]["id"], action="verdict")(rows), "a verdict about nothing"),
    ("the-return", written("CampaignIntegration", "doc.candidate", "f" * 40, action="freeze"), "a return holds something else"),
    ("the-return", written("CampaignIntegration", "doc.required", {}, -1, action="freeze"), "a return was asked for something else than the campaign"),
    ("the-return", written("CampaignIntegration", "doc.checks.result", "failed", -1, action="freeze"), "a check says failed, and its parts say passed"),
    ("the-return", written("CampaignIntegration", "doc.checks.revision", "f" * 40, -1, action="freeze"), "a check looked at another revision"),
    ("the-return", written("CampaignIntegration", "doc.checks.named", lambda named: {name: "passed" for name in named if name != "whole"}, -1, action="freeze"), "frozen without the passing check"),
    ("the-return", written("CampaignIntegration", "doc.checks", lambda suite: {**suite, "result": "failed", "named": {**suite["named"], "whole": "failed"}}, -1, action="freeze"), "frozen without the passing check"),
    ("the-return", written("CampaignIntegration", "doc.members", [], -1, action="advance"), "a step names other members"),
    ("the-return", written("CampaignIntegration", "doc.accepted.membership", "f" * 64, -1, action="advance"), "a step accepts another line than its trial"),
    ("the-return", written("CampaignIntegration", "data.membership", "f" * 64, -1, action="freeze"), "a CampaignIntegration of harbour belongs to an earlier state of the campaign"),
    ("the-return", written("CampaignIntegration", "doc.receipt", "f" * 64, -1, action="advance"), "the receipt of a step is another one"),
    ("the-return", written("CampaignIntegration", "doc.accepted.mainline", "f" * 40, -1, action="advance"), "a step accepts another line than its trial"),
    ("the-return", written("CampaignIntegration", "doc.accepted.review", "f" * 64, -1, action="advance"), "a step takes in a line without its positive review"),
    ("the-return", lambda rows: written("CampaignIntegration", "actor", rows[where(rows, "CampaignIntegration", action="advance")]["actor"], -1, action="writer")(rows), "isn't by the writer"),
    ("the-return", written("CampaignIntegration", "doc.subject", "f" * 64, action="writer"), "an answer about no return"),
    ("the-return", written("CampaignIntegration", "doc.freeze", "f" * 64, action="reopen"), "a reopening after nothing"),
    ("the-return", written("CampaignIntegration", "doc.individual.result", "failed", 2, action="trial"), "the check of the line alone contradicts itself"),
    ("the-return", written("CampaignIntegration", "doc.result", "passed", 3, action="trial"), "a trial says something else than its checks"),
    ("side-by-side", without("PairAssigned", seat="Elm-W", round="previous"), "a report by somebody who isn't in that round"),
    ("side-by-side", written("DispatchDelivery", "data.owner", "f" * 64), "somebody who never joined"),
    ("side-by-side", without("DispatchApproval"), "an ordinary message that nobody has approved"),
    ("side-by-side", written("PairHandoff", "doc.text", "looks good", state="reviewed"), "nobody can tell what the review of elm-1 says"),
    ("two-pauses", written("CampaignPermission", "data.action", "extend"), "nobody reads the permission extend"),
    ("two-pauses", written("CampaignDecision", "data.action", "promote", action="pause"), "nobody reads the decision promote"),
    ("two-pauses", written("CampaignQueueEntry", "data.action", "forget", action="plan"), "nobody reads the queue's forget"),
    ("three-pairs", written("CampaignQueueEntry", "data.item", "f" * 64, action="reconcile"), "takes back what nobody has given out"),
    # What the queue hears from Q146. Each step has to rest on exactly the records that make it true.
    ("two-pauses", written("CampaignReceiptConnection", "data.campaign", "orchard"), "a queue is connected by somebody who can't, or to nothing"),
    ("two-pauses", written("CampaignReceiptConnection", "actor.id", "invented-harbour"), "a queue is connected by somebody who can't, or to nothing"),
    ("two-pauses", written("CampaignReceiptConnection", "id", "f" * 64), "a queue is connected by somebody who can't, or to nothing"),
    ("two-pauses", lambda rows: rows[:(at := where(rows, "CampaignReceiptConnection"))] + [rows[at]] + rows[at:], "the queue of harbour is connected twice, or after its first assignment"),
    ("two-pauses", connected_late, "the queue of harbour is connected twice, or after its first assignment"),
    *(("two-pauses", connection(**{name: "f" * 64}), "the queue of harbour is connected to something else than its own records") for name in ("grant", "queue", "integration")),
    ("two-pauses", connection(membership="f" * 64), "a CampaignReceiptConnection of harbour belongs to an earlier state of the campaign"),
    ("two-pauses", without("CampaignReceiptConnection"), "the queue of harbour hears of birch-1 from somebody who can't know it"),
    ("two-pauses", written("CampaignQueueEntry", "actor.id", "campaign-queue-fixture", action="activity"), "the queue of harbour hears of birch-1 from somebody who can't know it"),
    ("two-pauses", lacking("observed", action="activity"), "the queue of harbour hears of birch-1 from somebody who can't know it"),
    ("two-pauses", lacking("observed", action="delivery"), "the queue of harbour hears of birch-1 from somebody who can't know it"),
    ("two-pauses", without("PairHandoff", state="handoff"), "the queue counts birch-1 as in-review, and its records don't say so"),
    ("two-pauses", without("PairHandoff", state="working"), "the queue counts birch-1 as active, and its records don't say so"),
    ("two-pauses", written("PairHandoff", "data.base", "f" * 40, state="handoff"), "the queue counts birch-1 as in-review, and its records don't say so"),
    ("two-pauses", written("PairHandoff", "data.phase", "birch-1", state="working"), "the queue counts birch-1 as active, and its records don't say so"),
    ("two-pauses", lambda rows: written("PairHandoff", "data.revision", rows[where(rows, "PairHandoff", state="handoff")]["data"]["base"], state="handoff")(rows), "the queue counts birch-1 as in-review, and its records don't say so"),
    ("two-pauses", by_the_reviewer("working"), "the queue counts birch-1 as active, and its records don't say so"),
    ("two-pauses", written("CampaignQueueEntry", "data.action", "activity", status="sent"), "the queue counts birch-1 as sent, and its records don't say so"),
    ("two-pauses", new_input("cedar-1"), "the queue hears of cedar-1 for another version of its task"),
    ("two-pauses", written("CampaignQueueEntry", "data.status", "received", status="sent"), "the queue counts birch-1 as received, and its records don't say so"),
    ("two-pauses", without("CampaignReceipt", result="read"), "the queue counts birch-1 as sent because of other records than its own"),
    *((name, rests_on(status, of), f"the queue counts {round_} as {status} because of other records than its own") for name, round_ in (("two-pauses", "birch-1"), ("pause-at-the-return", "birch-1"))
      for status, of in (("active", "received"), ("active", "nothing"), ("active", "the admission"), ("active", "all but the last"), ("active", "another assignment"), ("received", "sent"))),
    ("two-pauses", written("CampaignQueueEntry", "data.taskVersion", 99, action="activity"), "the queue hears of birch-1 for another version of its task"),
    ("two-pauses", lacking("taskVersion", action="activity"), "the queue hears of birch-1 for another version of its task"),
    ("two-pauses", written("CampaignQueueEntry", "data.reason", "f" * 64, action="activity"), "the reason for a step of birch-1 belongs to something else"),
    ("two-pauses", lambda rows: rows[:(at := where(rows, "CampaignDispatch"))] + [{**rows[at], "id": "again"}] + rows[at:], "birch-1 is given out by two messages"),
    ("three-pairs", without("PairHandoff", state="closed", phase="fir-1"), "fir-1 is taken back, and its worker hasn't closed"),
    ("three-pairs", rests_on(None, "all but the last"), "the queue counts fir-1 as withdrawn because of other records than its own"),
    ("abandonment", lambda rows: taken_back(rows, receipt=False), "birch-1 is taken back, and its message to the reviewer isn't"),
    ("abandonment", lambda rows: taken_back(rows, close=False), "birch-1 is taken back, and its worker hasn't closed"),
    ("interrupted-manager", rests_on(None, "all but the last"), "the queue counts cedar-1 as withdrawn because of other records than its own"),
    ("interrupted-manager", revoked_before("withdrawn"), "cedar-1 is taken back without a grant"),
    # What every record has to say, and what the records of two parts have to say alike.
    ("two-pauses", written("CampaignIntegration", "doc.criteria", "f" * 64, action="review", seal=False), "the document of a CampaignIntegration is another one than it names"),
    ("the-return", written("CampaignIntegration", "doc.said.revision", "f" * 40, action="writer", seal=False), "the words of the writer are others than the record names"),
    ("two-pauses", written("CampaignReceipt", "actor.id", "invented-somebody", result="read"), "one session has two names"),
    ("two-pauses", written("CampaignRound", "data.generation", 200), "a CampaignRound of harbour is from the time of another manager"),
    ("two-pauses", written("CampaignQueueEntry", "data.membership", "f" * 64, action="accept"), "a CampaignQueueEntry of harbour belongs to an earlier state of the campaign"),
    ("two-pauses", written("CampaignDecision", "actor.owner", "f" * 64, action="open"), "a CampaignDecision of harbour isn't by its manager"),
    ("two-pauses", written("CampaignDecision", "actor.owner", "f" * 64, action="settle"), "the settle of harbour is by invented-harbour"),
    ("abandonment", written("CampaignDecision", "actor.id", "invented-harbour", action="release"), "the release of harbour is by invented-harbour"),
    ("two-pauses", written("CampaignBranch", "data.head", "f" * 40, action="open"), "the branch of harbour begins somewhere else than the campaign"),
    *(("two-pauses", written("CampaignDispatch", path, value), "a message of harbour says something else than its text, or goes out under another grant")
      for path, value in (("data.grant", "f" * 64), ("doc.grant", "f" * 64), ("data.operation", "close"))),
    *(("two-pauses", written("CampaignDispatch", path, value), "a message about birch-1 names another assignment or other people")
      for path, value in (("doc.arguments.item", "f" * 64), ("doc.recipients", lambda people: people[:1]), ("doc.recipients", lambda people: [people[0], {**people[1], "role": "worker"}]))),
    ("three-pairs", written("CampaignDispatch", "doc.arguments.after.local", "f" * 64, operation="close"), "a message closes cedar-1, whose contribution isn't on the branch"),
    *(("two-pauses", written("CampaignDelivery", f"data.{name}", "f" * 64), "a CampaignDelivery of harbour has another text or grant than its message") for name in ("grant", "document")),
    ("two-pauses", written("CampaignDelivery", "id", "f" * 64), "a message is sent twice, or replaces another one than it says"),
    ("two-pauses", written("CampaignDelivery", "data.previous", "f" * 64), "a message is sent twice, or replaces another one than it says"),
    ("two-pauses", written("CampaignReceipt", "id", "f" * 64), "a receipt has the name of another one"),
    ("two-pauses", written("CampaignRound", "actor.owner", "f" * 64), "somebody else says that Birch-W joins birch-1"),
    *(("two-pauses", written("PairAssigned", f"data.{name}", value, round="birch-1"), "Birch-W joins birch-1 in another role or place than the campaign admitted") for name, value in (("role", "reviewer"), ("folder", "f" * 64), ("workspace", "x"))),
    *(("two-pauses", written("CampaignRound", path, value), "Birch-W joins birch-1 on something else than it was given") for path, value in (("data.base", "f" * 40), ("data.branch", "f" * 64), ("id", "f" * 64))),
    ("three-pairs", written("PairHandoff", "data.state", "resting", state="closed", phase="cedar-1"), "nobody reads the report resting"),
    ("three-pairs", written("PairHandoff", "data.phase", "cedar-2", state="closed", phase="cedar-1"), "Cedar-W closes cedar-1 under another name"),
    ("three-pairs", written("PairHandoff", "id", "f" * 64, state="closed", phase="cedar-1"), "Cedar-W closes cedar-1 under another name"),
    *(("ordinary", written("PairHandoff", f"data.{name}", "f" * 40, state="reviewed"), "is about something else than was handed over") for name in ("revision", "base")),
    *(("two-pauses", written("CampaignIntegration", f"doc.reports.reviewer.{name}", value, action="review"), "the report of the reviewer belongs to another assignment") for name, value in (("generation", 200), ("team", "Cedar"), ("round", "x"), ("seq", 1))),
    ("two-pauses", written("PairHandoff", "data.phase", "x", state="reviewed"), "the report of the reviewer is about something else"),
    ("two-pauses", written("CampaignIntegration", "data.branch", "f" * 64, action="trial"), "the integration's trial is about another state of the branch"),
    ("two-pauses", written("CampaignIntegration", "doc.queue", "f" * 64, action="trial"), "the integration's trial is about another state of the queue"),
    *(("two-pauses", written("CampaignBranch", f"data.{name}", "f" * 64, action="advance"), "the branch has moved for something else than this step") for name in ("head", "evidence", "revision")),
    ("the-return", written("CampaignBranch", "data.mainline", "f" * 40, action="incorporate"), "the branch has moved for something else than this step"),
    *(("two-pauses", written("CampaignQueueEntry", f"data.{name}", "f" * 64, action="review"), "the queue has another review than the integration") for name in ("review", "revision", "checks", "criteria", "reason")),
    *(("two-pauses", written("CampaignQueueEntry", f"data.{name}", value, action="branch"), "the queue of harbour has another branch than the integration") for name, value in (("tip", "f" * 40), ("included", []), ("reason", "f" * 64))),
    ("two-pauses", written("CampaignQueueEntry", "data.item", "f" * 64, action="accept"), "the queue has the accept of something that nobody has given out"),
    ("two-pauses", written("CampaignQueueEntry", "data.reason", "f" * 64, action="accept"), "the queue accepts something else than the integration"),
    ("the-return", written("CampaignQueueEntry", "data.reason", "f" * 64, action="finish"), "the queue of harbour finishes without the decision"),
    ("three-pairs", written("CampaignQueueEntry", "data.reason", "f" * 64, action="reconcile"), "the queue takes back something else than was decided"),
    *(("the-return", written("CampaignIntegration", f"doc.{name}", value, action="reopen"), "a reopening says something else than its trial and its return")
      for name, value in (("mainline", "f" * 40), ("failure", "conflict"), ("task", "harbour/task/legend"), ("expectedBase", "f" * 40), ("disposition", "never-sent"), ("writer", "f" * 64))),
    *(("the-return", written("CampaignQueueEntry", f"data.{name}", "f" * 64, action="reopen"), "the queue reopens something else than was decided") for name in ("trial", "tip", "team", "reason")),
    ("the-return", written("CampaignDecision", "data.failure", "conflict", action="reopen"), "the queue reopens something else than was decided"),
    ("two-pauses", written("CampaignDispatch", "actor.owner", "f" * 64), "a CampaignDispatch comes from somebody else than it says"),
    ("two-pauses", lambda rows: written("CampaignDispatch", "doc.sender", "f" * 64)(written("CampaignDispatch", "actor.owner", "f" * 64)(rows)), "a CampaignDispatch of harbour isn't by its manager"),
    ("three-pairs", written("CampaignQueueEntry", "data.decision", "f" * 64, action="ruling"), "an answer to no question"),
    ("three-pairs", written("CampaignQueueEntry", "data.task", "harbour/task/title", action="ruling"), "an answer to no question"),
    ("three-pairs", written("CampaignQueueEntry", "data.answer", "drop", action="ruling"), "nobody reads the answer drop"),
    ("the-return", written("LandingRequested", "doc.asked", "f" * 40, -1), "Git finds something else in the request than was frozen"),
    ("the-return", written("LandingRequested", "doc.contains", [], -1), "Git finds something else in the request than was frozen"),
    ("three-pairs", lambda rows: [*rows, dict(id="left", seq=len(rows), kind="Cannot", data=dict(what="a correction", by="the dispatcher", why=""), actor=dict(id="the rehearsal"))],
     "a step is left out, and nobody says which or why"),
    ("the-return", written("CampaignIntegration", "doc.said.revision", "f" * 40, 1, action="writer"), "something else was sent than the frozen return"),
    ("the-return", written("CampaignIntegration", "doc.said.expectedBase", "f" * 40, 3, action="writer"), "something else was sent than the frozen return"),
    ("the-return", written("CampaignIntegration", "doc.said.attempt", "f" * 64, 4, action="writer"), "something else was accepted than the frozen return"),
    ("the-return", written("CampaignIntegration", "doc.said", {"why": None, "attempts": []}, 2, action="writer"), "nobody says why the return came to nothing"),
    ("the-return", without("CommitLanded", -1), "counts as landed, and the writer has no record of it"),
    ("the-return", written("CampaignIntegration", "doc.said", {"why": "late", "attempts": [dict(attempt="f" * 64, own=True, reason="fence")]}, 2, action="writer"), "the reason belongs to another attempt"),
    ("pause-at-the-return", written("CommitLanded", "data.landing", "f" * 40), "and the writer's record is about something else"),
    *(("pause-at-the-return", lambda rows, kind=kind, nth=nth, other=other: written(kind, "data.attempt", rows[where(rows, "LandingRequested", other)]["data"]["attempt"], nth)(rows), says)  # each time the other attempt
      for kind, nth, other, says in (("LandingRequested", 1, 0, "asked for something else than the return that was sent"), ("CommitLanded", 0, 0, "to no request"), ("LandingRefused", 0, 1, "to no request"))),
    ("pause-at-the-return", written("LandingRequested", "data.before", "f" * 40, 1), "asked for something else than the return that was sent"),
    ("pause-at-the-return", written("LandingRequested", "data.replaces", "f" * 64, 1), "doesn't name the attempt that it replaces"),
    ("pause-at-the-return", written("LandingRequested", "data.replaces", None, 1), "doesn't name the attempt that it replaces"),
    ("pause-at-the-return", written("LandingRequested", "inputs", [], 1), "doesn't name the attempt that it replaces"),
    ("ordinary", written("LandingRefused", "data.candidate", "f" * 40), "has refused something else than it was asked for"),
    ("ordinary", written("LandingRequested", "data.before", "f" * 40), "the line has moved from somewhere else than the writer says"),
    ("ordinary", without("LandingRequested"), "an answer of the writer to no request"),
    ("ordinary", written("LandingRequested", "doc.asked", "f" * 40), "nobody has reported ffffffffffff"),
    ("ordinary", written("CommitLanded", "data.line", "f" * 40), "has landed something else than it was asked for"),
    ("ordinary", written("Ran", "data.revision", "f" * 40), "a check of something that was never on the line"),
    ("pause-at-the-return", written("Answer", "data.subject", "f" * 64), "somebody asks about a return that was never frozen"),
    ("pause-at-the-return", lambda rows: written("Answer", "data.subject", rows[where(rows, "Answer")]["data"]["subject"], 1)(rows), "an answer about a return that nobody has accepted"),
    ("pause-at-the-return", written("Answer", "data.said.after", "f" * 40, 1), "answers with another receipt than before"),
    ("pause-at-the-return", written("Answer", "data.own", None, 1), "answers with another receipt than before"),
    ("pause-at-the-return", written("Answer", "data.parent", None, 1), "answers with another receipt than before"),
    ("pause-at-the-return", written("Answer", "data.result", "unknown"), "an answer to a return that isn't over"),
    ("two-pauses", written("CampaignIntegration", "data.action", "publish", action="review"), "nobody reads the integration's publish"),
    ("two-pauses", written("CampaignBranch", "data.action", "rewrite", action="advance"), "nobody reads the branch's rewrite"),
    ("two-pauses", written("PairAssigned", "kind", "PairLost"), "nobody reads PairLost"),
]
# Records that can be read. What they say is a fault or a gap.
FIRST = {row[2]: row for row in reversed(STOPPED)}  # the first row for each reason

JUDGED = [
    ("the-return", written("CampaignIntegration", "doc.positive", False, action="review"), "without a positive review"),
    ("ordinary", without("CommitLanded"), "is on the line without an accepted submission"),
    ("ordinary", written("Line", "data.brings", [], 1), "moves the line without"),
    ("abandonment", without("CampaignReceipt", result="withdrawn"), "is freed while nobody knows what became of"),
    ("the-return", without("Ref", 1), "but it stands at"),
    ("the-return", written("Ref", "data.contains", [], 1), "the branch of harbour loses"),
    ("the-return", written("Ref", "data.edits", ["card.py"], 1), "has edits in card.py that nobody has reviewed"),
    ("two-pauses", lambda rows: linked(without("CampaignDecision", action="resume")(rows)[:where(rows, "Ref") + 1]), "while paused"),
    ("two-pauses", written("Ref", "data.head", "elsewhere"), "by another step than the recorded one"),
    ("two-pauses", without("Ran"), "was checked again after the pause"),
    ("two-pauses", held_step, "the branch of harbour moves although it is on hold for a-reason"),
    ("two-pauses", paused_assignment, "legend is assigned while harbour is inactive"),
    ("two-pauses", written("CampaignIntegration", "doc.individual.named", {"title": "passed"}, action="trial"), "its check whole is missing"),
    ("two-pauses", written("CampaignIntegration", "doc.members", {}, 1, action="trial"), "its check whole doesn't look at title"),
]


class Reading(unittest.TestCase):
    """The reader and the judge on what the real parts Q107 to Q112, Q146 and ordinary Pairs wrote."""

    def told(self, name, spoil=lambda rows: rows):
        rows = spoil(kept(name))
        run = reader.read(rows)
        return rows, run, facts.Seen(run)

    def test_the_judge_has_nothing_against_what_the_real_parts_did(self):
        for name, tried in (("the-return", 3), ("two-pauses", 5), ("side-by-side", 0), ("abandonment", 0), ("three-pairs", 1), ("interrupted-manager", 0), ("pause-at-the-return", 2), ("ordinary", 0)):
            rows, run, seen = self.told(name)
            with self.subTest(name):
                self.assertEqual((seen.broken, seen.gaps, evidence.doubts(run, rows)), ([], [], []))
                self.assertEqual(len([at for at, fact in seen.find("tried") if seen.then(at).after(*fact["would"])]), tried)  # the parts refused them, and so does the judge
                self.assertEqual(len(seen.find("tried")), tried)
                self.assertNotRegex(json.dumps(rows), r'"/\w')  # nor does a path of this machine get into the kept records

    def test_kept_records_name_a_revision_of_every_part(self):
        for file in Path(reader.__file__).with_name("records").glob("*.json"):
            with self.subTest(file.stem):
                kept = json.loads(file.read_text())
                self.assertEqual(kept.keys(), {"at", "scenario", "sources", "versions"})  # anything else here nobody would check
                named = kept["versions"]
                self.assertEqual(named.keys(), {*evidence.PARTS, "tree"})
                self.assertTrue(all(re.fullmatch("[0-9a-f]{40}", revision) for revision in named.values()), named)

    # guards: esc-4cb3d93c8dd94981856593c91e86c629 esc-b7b0da44a49a4190b1d6a64681db49f6
    def test_a_finished_round_is_closed_by_the_seat_itself_before_anything_new(self):
        """In a real run each seat reads that its round is over and closes it. Without its close the message is still read, and that isn't enough."""
        for name, seat, says in (("three-pairs", "Cedar-R", "signpost is given out, and Cedar-R hasn't closed legend"), ("pause-at-the-return", "Birch-W", "harbour consolidates, and Birch-W hasn't closed")):
            with self.subTest(name):
                run = reader.read(kept(name))
                self.assertEqual(facts.Seen(run).broken, [])
                closed = found(run, "closed", {"owner": "harbour", "seat": seat})[0]
                asked = {fact["id"] for fact in run[:closed] if (fact["kind"], fact.get("to"), fact.get("what")) == ("message", seat, "close")}
                self.assertTrue(name != "three-pairs" or asked & {fact["message"] for fact in run[:closed] if fact["kind"] == "effect"})
                self.assertIn(says, " ".join(facts.Seen(run[:closed] + run[closed + 1:]).broken))

    def test_the_kept_runs_show_what_the_real_parts_can_do(self):
        """The result of each run is in its records, and so is that the queue heard of deliveries from a part."""
        for name in ("abandonment", "interrupted-manager", "pause-at-the-return", "ordinary", "three-pairs"):
            with self.subTest(name):
                rows, run, _ = self.told(name)
                result = scenarios.judge(name, run)
                self.assertEqual({word for word, _ in result["sees"].values()}, {scenarios.SHOWN}, result["sees"])
                self.assertEqual(result["broken"], [])
                self.assertEqual(evidence.simulated(rows), [])
        _, run, seen = self.told("three-pairs")  # Elm waits for `legend` on the line, and being on the private branch isn't enough
        at, waits = seen.find("task", state="blocked", pair="Elm")[0]
        self.assertEqual(waits["after"], seen.then(at).tasks["harbour", "legend"]["revision"])
        self.assertEqual(seen.find("task", owner="harbour", state="blocked")[0][1]["pair"], "Birch")  # who waits for the answer, and may do something else
        self.assertIn("waiting for the landing", seen.find("message", after=at, owner="Elm", result="refused")[0][1]["why"])
        # The second question about an accepted return has to be a question of its own, and not the first answer told twice.
        _, run, _ = self.told("pause-at-the-return")
        text = "A pause right after the acceptance changes nothing about it"
        first, second = run[found(run, "submit", {"result": "accepted", "owner": "harbour"})[0]], found(run, "answered", {})[0]
        copied = {name: value for name, value in {**run[second], "ref": first["ref"]}.items()}
        for spoiled in ([fact for fact in run if fact["kind"] != "answered"], [*run[:second], first, *run[second + 1:]], [*run[:second], copied, *run[second + 1:]]):
            self.assertNotEqual(scenarios.judge("pause-at-the-return", spoiled)["sees"][text][0], scenarios.SHOWN)

    def test_one_changed_fact_is_enough_for_each_named_fault_in_what_the_real_parts_wrote(self):
        self.assertEqual(REAL_FAULTS.keys(), FAULTS.keys())
        for fault, (name, spoil, expected) in REAL_FAULTS.items():
            with self.subTest(fault):
                _, good, seen = self.told(name)
                self.assertEqual(seen.broken, [])  # the same run without the change
                bad = spoil(json.loads(json.dumps(good)))
                self.assertTrue([why for why in facts.Seen(bad).broken if expected in why], facts.Seen(bad).broken)
                at = next(at for at, (one, other) in enumerate(itertools.zip_longest(good, bad)) if one != other)
                self.assertIn(good[at:], (bad[at + 1:], [good[at], *bad[at + 1:]]))

    def test_an_assignment_is_taken_back_when_one_has_closed_and_the_other_never_read_it(self):
        """No run has this case. The record is written here as Q146 would write it, and without either of the two proofs it stops the reader."""
        rows = kept("abandonment")
        self.assertEqual(reader.read(taken_back(rows)), reader.read(rows[:len(taken_back(rows)) - 1]))

    def test_who_joins_before_reading_counts_only_from_the_message_on(self):
        """The reader follows it as Q146 would write it. The judge then says that this seat joined without a message."""
        _, _, seen = self.told("two-pauses", joined_early)
        self.assertEqual([why.partition(": ")[2] for why in seen.broken], ["Birch-R joins title of harbour and has got no message that gives it out"])

    def compared(self, rows, *kinds):
        """Changes each field of these kinds of records once, where it stands last. The reader has to notice it, or `OPEN` names the field."""
        last, good, open_ = {}, reader.read(rows), set()
        for at, row in enumerate(rows):
            if row["kind"] in kinds:
                for path, value in leaves({part: row[part] for part in row if part in ("actor", "data", "inputs") or part == "doc" and "document" not in row["data"]}):
                    last[row["kind"], row["data"].get("action") or row["data"].get("state"), ".".join("*" if isinstance(name, int) else name for name in path)] = at, path, value
        self.assertEqual({kind for kind, _, _ in last}, set(kinds))
        for (kind, _, field), (at, path, value) in last.items():
            one = spot = pickle.loads(pickle.dumps(rows[at]))
            for part in path[:-1]:
                spot = spot[part]
            spot[path[-1]] = another(value)
            with contextlib.suppress(ValueError, LookupError, TypeError, AttributeError, StopIteration):
                if reader.read([*rows[:at], one, *rows[at + 1:]]) == good and not is_open(kind, field):
                    open_.add((kind, field))
        self.assertEqual(open_, set())

    def test_each_field_of_a_message_or_a_round_is_compared_or_named_as_open(self):
        rows = kept("two-pauses")
        self.compared(rows[:where(rows, "CampaignQueueEntry", action="review")], "CampaignAdmitted", "CampaignBranch", "CampaignDelivery", "CampaignDispatch", "CampaignPermission", "CampaignReceipt",
                      "CampaignReceiptConnection", "CampaignRound")
        self.compared(kept("abandonment"), "PairAssigned", "PairHandoff")

    def test_each_field_of_the_queue_is_compared_or_named_as_open(self):
        rows = kept("two-pauses")
        self.compared(rows[:where(rows, "CampaignQueueEntry", action="accept") + 1], "CampaignQueueEntry")

    def test_each_field_of_a_return_is_compared_or_named_as_open(self):
        self.compared(kept("the-return"), "CampaignIntegration")

    def test_each_field_of_a_decision_is_compared_or_named_as_open(self):
        self.compared(kept("the-return"), "CampaignDecision")

    def test_each_field_of_the_writer_and_of_an_ordinary_message_is_compared_or_named_as_open(self):
        self.compared(kept("ordinary"), "CommitLanded", "DispatchApproval", "DispatchDelivery", "DispatchReceipt", "LandingRefused", "LandingRequested", "PairAssigned", "PairHandoff")

    def test_a_message_from_above_the_manager_can_be_read(self):
        """Only the parent message isn't by the manager. None of the runs sends one."""
        rows = kept("two-pauses")
        grant = rows[where(rows, "CampaignPermission")]["id"]
        doc, slot = dict(operation="parent", sender="a" * 64, assignment=None, grant=grant), ("above", "b" * 64)
        said = dict(campaign="harbour", grant=grant, document=reader.key(doc))
        above = dict(seq=0, actor=dict(id="somebody", owner="a" * 64))
        parent = [{**above, "id": "above", "kind": "CampaignDispatch", "data": dict(said, operation="parent"), "doc": doc},
                  {**above, "id": reader.key([reader.MESSAGE, *slot]), "kind": "CampaignDelivery", "data": dict(said, batch=slot[0], owner=slot[1])}]
        self.assertEqual(reader.read([*rows, *parent]), reader.read(rows))

    def test_each_check_of_the_reader_stops_it_at_a_record_that_does_not_fit(self):
        lines, need = set(), reader.need

        def noted(condition, why):
            if not condition:
                lines.add(sys._getframe(1).f_lineno)
            need(condition, why)
        with patch.object(reader, "need", noted):
            self.stopped(row for row in STOPPED if row is FIRST[row[2]])
        source = Path(reader.__file__).read_text().splitlines()
        self.assertEqual({f"{at}: {line.strip()}" for at, line in enumerate(source, 1) if line.strip().startswith("need(") and at not in lines}, set())
        said = " ".join(says for _, _, says in STOPPED)
        for line in source:  # and each of the other ways to stop
            if words := re.search(r'raise (?:Unknown|Contradiction)\(f"([a-z ]+)', line):
                self.assertIn(words[1].strip(), said)

    def stopped(self, rows):
        for name, spoil, says in rows:
            with self.subTest(name, says=says):
                with self.assertRaisesRegex(reader.Unknown, says):
                    self.told(name, spoil)

    def test_the_reader_stops_for_each_field_that_the_same_check_compares(self):
        """The other rows of the table. They stop at a check that the test before this one has reached already."""
        self.stopped(row for row in STOPPED if row is not FIRST[row[2]])

    def test_a_record_that_is_missing_or_says_something_else_is_noticed(self):
        for name, spoil, says in JUDGED:
            with self.subTest(name, says=says):
                _, _, seen = self.told(name, spoil)
                self.assertTrue([why for why in seen.broken + seen.gaps if says in why], seen.broken + seen.gaps)

    def test_no_record_can_be_left_out_or_moved(self):
        """Whoever judges a run reads the kept records again, and they have to be complete."""
        rows, run, _ = self.told("two-pauses")
        for at in range(len(rows)):
            self.assertTrue(evidence.doubts(run, [*rows[:at], *rows[at + 1:]]), rows[at]["kind"])
        self.assertTrue(evidence.doubts(run, [*rows[:5], rows[6], rows[5], *rows[7:]]))
        for first, complete in ((1, True), (2, False)):  # the writer's records are numbered from its first one
            self.assertEqual("the kept records aren't complete or not in their order" not in evidence.doubts([], [dict(id="a", nth=first)]), complete)

    def test_only_what_the_rehearsal_told_the_queue_counts_as_a_stand_in(self):
        for who, action, found_ in (("campaign-queue-fixture", "delivery", 1), ("campaign-queue-fixture", "review", 0), ("campaign-receipts", "delivery", 0)):
            self.assertEqual(len(evidence.simulated([dict(kind="CampaignQueueEntry", data=dict(action=action), actor=dict(id=who))])), found_)


class Renewal(unittest.TestCase):
    """Run the scripts with disposable participants. No journal, writer or saved recording."""

    def setUp(self):
        runs = campaign_rehearsal_runs
        self.record = Mock()
        self.record.catch_up.return_value = []
        self.camp = self.enterContext(patch.object(runs, "Camp")).return_value
        for name in ("Pair", "ordinary", "land", "merge"):
            self.enterContext(patch.object(runs, name))
        runs.land.return_value = None
        self.camp.try_out.return_value = ("trial", "passed")
        self.camp.submit.return_value = "accepted"

    # guards: esc-4dab657ab9234125a27d79b060b01123
    def test_replace_the_manager_before_resuming_with_a_new_grant(self):
        self.camp.replace.return_value = ("former", "old")
        campaign_rehearsal_runs.closure(self.record)
        self.assertEqual(self.camp.method_calls[:5], [
            call.decide("pause"), call.replace("reed"), call.permit(), call.decide("resume"), call.start("Birch", "birch-1")])

    # guards: esc-4dab657ab9234125a27d79b060b01123
    def test_resume_after_renewing_the_spent_grant_before_sending(self):
        c = self.camp
        c.assign.side_effect = ("kilometres", "legend", "legend")
        c.issue.return_value = ("worker", "reviewer")
        c.held = {"kilometres": {"item": "first"}, "legend": {"item": "second"}}
        campaign_rehearsal_runs.interrupted_manager(self.record)
        c.assert_has_calls([call.revoke(), call.permit(), call.decide("resume"), call.send("start", item="second")])

    # guards: esc-4dab657ab9234125a27d79b060b01123
    def test_revoked_return_is_unsent_and_the_new_freeze_is_reviewed(self):
        c = self.camp
        c.start.side_effect = ("legend", "title", "signpost", "legend", "signpost")
        c.tasks = {task: task for task in ("legend", "signpost", "title")}
        c.freeze.side_effect = ("before", "after")
        c.changing.return_value.side_effect = Problem("expected one nonempty commission")
        c.admission.submit.side_effect = Problem("campaign inactive or held")
        c.settle.return_value = "never-sent"
        would = c.returned.return_value = dict(kind="submit", result="accepted", id="before")
        c.refused.side_effect = lambda *args: campaign_rehearsal_lab.Record.refused(self.record, *args, campaign="harbour")
        campaign_rehearsal_runs.selective_review(self.record)
        c.assert_has_calls([call.approve("before"), call.revoke(), call.returned("before")])
        c.admission.submit.assert_called_once_with(campaign_rehearsal_runs.WRITER, "before")
        self.record.add.assert_called_with("Refused", dict(campaign="harbour", by="the watcher",
                                                          why="campaign inactive or held", would=[would]))
        self.assertEqual(c.method_calls[-6:], [call.settle("before"), call.permit(), call.decide("resume"),
                                              call.freeze(), call.approve("after"), call.submit("after")])


class Words(unittest.TestCase):
    """What needs no repository."""

    def test_a_fact_that_a_reader_got_wrong_is_refused(self):
        pending = dict(kind="submit", owner="harbour", id="attempt", candidate="first",
                       base="base", contains=[], result="unknown")
        self.assertTrue(facts.Seen([pending, dict(pending, result="never-sent")]).broken)
        self.assertFalse(facts.Seen([pending, dict(pending, result="refused", why="moved")]).broken)
        for fact, why in ((dict(kind="hold", state="on"), "without revision"), (dict(kind="hold", revision="a", state="maybe"), "no word"),
                          (dict(kind="hold", revision="a", state="on", team="b"), "unknown team"),
                          (dict(kind="review", owner="a", revision="b", base="c", verdict="reviewed"), "no word"),
                          (dict(kind="seats", owner="a", seats=[], result="refused"), "says why"),
                          (dict(kind="seats", owner="a", seats=["b"], result="taken"), "come as pairs"), (dict(kind="rumour"), "no fact"), (dict(kind="tried", owner="a", would=[], why="b"), "without what it would have done")):
            with self.assertRaisesRegex(ValueError, why):
                facts.Seen([fact])

    # guards: esc-c0cea30be063489f90e6668acc41900d
    def test_the_judge_and_the_contract_refuse_the_same_steps(self):
        """Every step from every phase, by the dispatcher and by the manager, with the same or another manager and generation."""
        phases = facts.WORDS["campaign"]
        ids = {"Quill": campaigns.owner(QUILL), "Reed": key("Reed")}
        does = {"paused": "pause", "consolidating": "consolidate", "closed": "close", "abandoned": "abandon"}
        said = lambda run: [why for why in facts.Seen(run).broken if re.search("goes from|was .* and is|gets |can't make", why)]
        tried = {True: 0, False: 0}
        for way in ("", "start", "pause", "start pause", "start consolidate", "start consolidate pause", "start consolidate close", "abandon"):
            state = campaigns.admission(dict(campaign="harbour", parent="Q900", edition=1, frozen=key("walk"), base="a" * 40, manager=ids["Quill"], members=MEMBERS), campaigns.DISPATCHER)
            run = [dict(kind="campaign", owner="harbour", state="admitted", manager="Quill", generation=1, parent="Q900", base="base", check="whole", requires=[]),
                   dict(kind="seats", owner="harbour", seats=[m["seat"] for m in MEMBERS], result="taken")]
            for step in way.split():
                state = campaigns.decide(state, campaigns.DISPATCHER, step, generation=1, evidence=key(step))
                run.append(dict(kind="campaign", owner="harbour", state=state["state"]))
            self.assertEqual(said(run), [])
            for now, manager, number, by in itertools.product(phases, ids, (1, 2), ("dispatcher", "manager")):
                if (now, manager, number) == (state["state"], "Quill", 1):
                    continue  # nothing is decided
                new = {} if (manager, number) == ("Quill", 1) else {"replacement": ids[manager]}
                action = "replace" if new else does.get(now) or ("start" if (state["state"], now) == ("admitted", "active") else "resume")
                action = "resume" if state["state"] == "paused" and now == "consolidating" and not new else action
                try:
                    after = campaigns.decide(state, campaigns.DISPATCHER if by == "dispatcher" else QUILL, action, generation=1, evidence=key("step"), **new)
                    allowed = (after["state"], after["generation"]) == (now, number)
                except Problem:
                    allowed = False
                fact = dict(kind="campaign", owner="harbour", state=now, manager=manager, generation=number, by=by)
                with self.subTest(way=way, **fact):
                    self.assertEqual(not said([*run, fact]), allowed)
                tried[allowed] += 1
        self.assertGreater(min(tried.values()), 10)  # it says yes and no

    def test_no_sequence_is_kept_of_parts_that_have_been_changed_here(self):
        changed = {"Q110": ("a" * 40, "factory/rules/campaign_queue.py is changed here"), "Q112": (None, "nobody has said which files it is")}
        with tempfile.TemporaryDirectory() as folder, patch.object(evidence, "versions", lambda: changed), patch.object(campaign_rehearsal_lab, "place", side_effect=AssertionError("it ran")):
            said = io.StringIO()
            with contextlib.redirect_stderr(said):
                self.assertEqual(campaign_rehearsal_lab.main([folder]), 1)
            self.assertIn("Q110: factory/rules/campaign_queue.py", said.getvalue())
            self.assertNotIn("Q112", said.getvalue())

    def test_a_scenario_runs_only_by_its_name_and_on_parts_that_are_all_there(self):
        self.assertEqual(campaign_rehearsal_runs.RUNS.keys(), scenarios.SCENARIOS.keys())
        there = dict.fromkeys(scenarios.PARTS, ("a" * 40, None))
        ran, kept = [], dict(verdict="shown", sees={"one": ["shown", ""], "two": ["no evidence", "why"]}, run=dict(stopped=None, seconds=1.0))
        with tempfile.TemporaryDirectory() as folder, patch.object(campaign_rehearsal_runs, "run", lambda name, folder: ran.append(name) or kept):
            def said(versions, *words):
                with patch.object(evidence, "versions", lambda: versions), contextlib.redirect_stderr(io.StringIO()) as err, contextlib.redirect_stdout(io.StringIO()) as out:
                    return campaign_rehearsal_runs.main([*words]), err.getvalue() + out.getvalue()
            for words in ((), (folder + "/nowhere",), (folder, "two-pairs", "six-pairs")):
                self.assertEqual(said(there, *words)[0], 2)
            code, text = said({**there, "Q112": (None, "campaign_line.py isn't there")}, folder)
            self.assertEqual((code, ran), (1, []))
            self.assertIn("Q112: campaign_line.py isn't there", text)
            self.assertEqual(said(there, folder, "two-pairs"), (0, "two-pairs: shown, 1 of 2 seen, 1.0 s\n"))
            said(there, folder)
        self.assertEqual(ran, ["two-pairs", *scenarios.SCENARIOS])

    def test_a_result_of_another_version_of_the_rehearsal_is_not_called_unusable(self):
        old = dict(at="2026-12-27", facts=[], sources=[], stand_ins=[], versions=dict(tree="a" * 40), run=ENDED, verdict="shown", sees={})
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "closure.json").write_text(json.dumps(old))
            for there, differs, says in (("commit", True, "made by another version of the rehearsal. Judge it in a checkout of aaaaaaaaaaaa"), ("commit", False, "unusable"), (None, True, "unusable")):
                def git(root, *args):
                    return {"cat-file": there, "diff": None if differs else ""}.get(args[0])
                with patch.object(evidence, "git", git), contextlib.redirect_stdout(io.StringIO()) as out:
                    command.results(folder)
                line = next(line for line in out.getvalue().splitlines() if line.startswith("closure"))
                self.assertIn(says, line)
                self.assertNotIn("demonstrated", line)

    def test_a_run_says_which_files_of_the_rehearsal_were_not_committed(self):
        for answer, files in (("", []), (None, [*evidence.OWN]), (" M factory/campaign_rehearsal/facts.py\n?? factory/services/campaign_rehearsal_runs.py\n M factory/campaign_rehearsal/records/ordinary.json",
                                                                 ["factory/campaign_rehearsal/facts.py", "factory/services/campaign_rehearsal_runs.py"])):
            with patch.object(evidence, "git", lambda root, *args: answer):
                self.assertEqual(evidence.changed_here(), files)

    def test_a_call_that_goes_through_is_never_kept_as_a_refused_one(self):
        rows, step = [], dict(kind="hold", revision="legend", state="off")

        class Kept(campaign_rehearsal_lab.Record):
            def __init__(self):
                pass

            def add(self, kind, data):
                rows.append((kind, data))

            def catch_up(self):
                return rows
        camp = object.__new__(campaign_rehearsal_lab.Camp)
        camp.name, camp.record = "harbour", Kept()

        def no(change=False):
            if change:
                rows.append("an event")
            raise Problem("not now, the campaign is inactive")
        camp.refused("manager", "campaign is inactive", no, step)
        self.assertEqual(rows, [("Refused", dict(campaign="harbour", by="manager", why="not now, the campaign is inactive", would=[step]))])
        for says, call, why in (("campaign is inactive", lambda: None, "was allowed"), ("on hold", no, "for another reason"), ("campaign is inactive", lambda: no(True), "something has changed")):
            with self.assertRaisesRegex(AssertionError, why):
                camp.refused("manager", says, call, step)
        with self.assertRaises(ZeroDivisionError):  # a mistake of the rehearsal is no refusal
            camp.refused("manager", "", lambda: 1 / 0, step)
        self.assertEqual(rows[1:], ["an event"])
        for says, call, why in (("campaign is inactive", lambda: None, "can do this now"), ("on hold", no, "something else is in the way"), ("campaign is inactive", lambda: no(True), "something else is in the way")):
            with self.assertRaisesRegex(AssertionError, why):
                camp.record.cannot("a close", "the dispatcher", says, call)
        camp.record.cannot("a close", "the dispatcher", "campaign is inactive", no)
        self.assertEqual(rows[2:], ["an event", ("Cannot", dict(what="a close", by="the dispatcher", why="not now, the campaign is inactive"))])
        del rows[2:]

        # What has to be read first is read before the call. If that fails, nothing was tried and nothing is kept.
        camp.queue, camp.manager, camp.count = type("Queue", (), dict(inspect=lambda *_: no(), change=no))(), "manager", 0
        with self.assertRaisesRegex(Problem, "inactive"):
            camp.refused("manager", "campaign is inactive", camp.changing("assign"), step)
        self.assertEqual(len(rows), 2)

    # guards: esc-9a0f71b9579745b9bf2e10b001edd77b
    def test_the_tests_on_a_repository_are_seen_to_start_a_process(self):
        rows = cost_inventory.python_tests(files=[Path(__file__).resolve()])
        self.assertEqual({(row["name"].split(".")[0], *row["calls"]) for row in rows},
                         {("Objective", "process"), ("Judge", "process"), ("Reading",), ("Renewal",), ("Words",)})

    # guards: esc-9a0f71b9579745b9bf2e10b001edd77b
    def test_no_repository_is_made_if_only_tests_in_process_are_wanted(self):
        spec = importlib.util.spec_from_file_location("the_same_file_again", __file__)
        again = importlib.util.module_from_spec(spec)
        with patch.dict(os.environ, {"TEST_COST": "unit"}), patch.object(sys, "path", list(sys.path)):
            spec.loader.exec_module(again)
        left_out = {name: getattr(getattr(again, name), "__unittest_skip__", False) for name in ("Objective", "Judge", "Words")}
        self.assertEqual(left_out, {"Objective": True, "Judge": True, "Words": False})


if __name__ == "__main__":
    unittest.main()
