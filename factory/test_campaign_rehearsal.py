"""The campaign rehearsal before there is a campaign: does the small objective do what the scenarios say, and does the judge notice a wrong run?"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import itertools
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.problem import Problem
from factory.base.refs import key
from factory.campaign_rehearsal import __main__ as command, examples, facts, objective, scenarios
from factory.rules import campaigns
from factory.services import dispatch_lab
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


def until(kind, **fields):
    """The run cut off after the last of these facts."""
    return lambda run: run[:found(run, kind, fields)[-1] + 1]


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
    ("five-pairs", without_last("effect"), "Every round is closed at the end"),
    ("five-pairs", lambda run: [*(rows := close_of(run, "Oak-R")), *(fact for fact in run if fact not in rows)], "Every round is closed at the end"),  # before its start
    ("two-campaigns", drop("message", owner="elm-1", what="start"), "Both campaigns and ordinary work go on side by side"),
    ("two-campaigns", drop("line"), "Both campaigns and ordinary work go on side by side"),
    ("two-campaigns", put(dict(kind="seats", owner="meadow", seats=["Oak-W", "Oak-R"], result="taken"), "seats", owner="meadow"),
     "An allocation that is right but for somebody else's seat is refused as a whole"),
    ("two-campaigns", turn({"seats": ["Oak-W", "Fir-R"]}, "seats", owner="meadow"), "An allocation that is right but for somebody else's seat is refused as a whole"),
    ("two-campaigns", put(dict(kind="seats", owner="orchard", seats=["Fir-W"], result="freed"), "grant", state="revoked"),
     "A revoked campaign keeps its seats and open deliveries, and the other one goes on"),
    ("two-campaigns", drop("message", owner="elm-1", what="close"), "The global stop holds for campaigns and ordinary work"),
    ("interrupted-manager", drop("message", result="withdrawn"), "After a partial delivery only the missing seat is served"),
    ("interrupted-manager", put({**START, "id": "again", "to": "Birch-W", "about": "kilometres"}, "message", result="withdrawn"), "After a partial delivery only the missing seat is served"),
    ("interrupted-manager", drop("session"), "A message for an assignment that has changed is refused, and the new one gets its own"),
    ("interrupted-manager", turn({"session": 2}, "message", to="Cedar-R", result="refused"), "A message for an assignment that has changed is refused, and the new one gets its own"),
    ("interrupted-manager", turn({"by": ""}, "grant", 1, state="open"), "A spent budget stops the sending and loses no work"),
    ("interrupted-manager", drop("head"), "An interrupted merge is finished once"),
    ("interrupted-manager", turn({"to": "Birch-R", "session": 1}, "message", to="Cedar-R", what="close"), "A close that only one partner has done reaches the other one alone"),
    ("interrupted-manager", without_last("question"), "An open question is still open after each interruption"),
    ("final-admission", drop("submit", why="the whole has no review"), "Refused without a review of the whole"),
    ("final-admission", drop("submit", candidate="harbour-changed"), "Refused when the reviewed candidate has changed"),
    ("final-admission", drop("hold"), "Refused while a contribution is on hold"),
    ("final-admission", drop("submit", why="the line has moved"), "Refused when the line has moved"),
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
    ("final-admission", drop("link", task="legend"), "Each contribution names the combined receipt"),
    ("closure", lambda run: (run[found(run, "campaign", {"state": "closed"})[0]].pop("open"), run)[1], "The parent closes with the receipt and names what is left"),
    ("closure", turn({"seats": ["Birch-W", "Birch-R", "Cedar-W"]}, "seats", result="freed"), "Every seat is given back once"),
    ("closure", turn({"seats": ["Birch-W", "Oak-R"]}, "seats", owner="birch-3"), "A pair from the campaign does ordinary work again"),
    ("closure", drop("message", owner="birch-3", to="Birch-R", what="start"), "A pair from the campaign does ordinary work again"),
    ("closure", drop("message", result="refused", generation=1), "A late instruction of a former manager starts nothing"),
    ("abandonment", drop("kept", revision="legend"), "Every private revision can still be read after the end"),
    ("abandonment", turn({"by": ""}, "campaign", state="abandoned"), "The end names what was still open"),
    ("abandonment", drop("message", result="withdrawn"), "A seat with a doubtful delivery is given back only after that is settled"),
    ("abandonment", put({**RETURN, "id": "s99", "candidate": "legend", "base": "base", "result": "unknown"}, "campaign", state="paused"), "Nothing of the campaign lands"),
    ("ordinary", without_last("line"), "Each contribution lands with a receipt of its own"),
    ("ordinary", last({"result": "failed"}, "check"), "The finished objective passes the same check as the campaign"),
    ("ordinary", last({"covers": ["time"]}, "check"), "The finished objective passes the same check as the campaign"),
    ("ordinary", drop("check", result="failed"), "The run says how long the line was wrong"),
    ("ordinary", drop("conflict"), "It says how the two difficult pairs of contributions came together"),
    ("ordinary", lambda run: [{**fact, "result": "passed"} if fact.get("result") == "failed" else fact for fact in run], "It says how the two difficult pairs of contributions came together"),
    ("ordinary", drop("message", what="revision"), "It says how the two difficult pairs of contributions came together"),
    ("ordinary", drop("message", to="Cedar-R", what="close", owner="cedar-1"), "Every round is closed at the end"),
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
    ("closure", drop("message", to="Cedar-R", what="close"), "Cedar-R is freed and hasn't closed legend"),
    ("ordinary", lambda run: [*(fact for fact in run if fact not in close_of(run, "Cedar-W")), *close_of(run, "Cedar-W")], "Cedar-W starts cedar-2 and hasn't closed cedar-1"),
    ("interrupted-manager", turn({"to": "Cedar-W"}, "message", result="withdrawn"), "stands for two messages"),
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
    ("final-admission", turn({"result": "accepted"}, "submit", why="the line has moved"), "accepted for harbour although the line stands at pace-in-kilometres, not at base"),
    ("final-admission", turn({"result": "accepted"}, "submit", why="`legend` is on hold"), "accepted for harbour although legend is on hold"),
    ("five-pairs", put(dict(kind="grant", owner="harbour", state="revoked"), "submit", before=True), "accepted for harbour although it may not go on"),
    ("abandonment", put({**RETURN, "id": "s99", "candidate": "legend", "base": "base"}), "accepted for harbour although harbour is abandoned and not consolidating"),
    ("final-admission", drop("campaign", state="consolidating"), "moves the line although harbour is active and not consolidating"),
    # A lost reply hides none of it.
    ("final-admission", without_last("review"), "moves the line although the whole has no positive review on pace-in-kilometres"),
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
    ("two-pairs", put(dict(kind="published", revision="legend", where="develop")), "legend of harbour gets out to develop"),
]


def close_of(run, seat):
    name = next(fact["id"] for fact in run if fact["kind"] == "message" and (fact["to"], fact["what"]) == (seat, "close"))
    return [fact for fact in run if name in (fact.get("id"), fact.get("message"))]


def first_to(run, seat):
    return next(fact["id"] for fact in run if fact["kind"] == "message" and fact["to"] == seat)


@cost("tool")
class Judge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = {name: examples.example(name, fresh(cls)) for name in scenarios.SCENARIOS}

    @cost("tool")
    def test_the_invented_good_runs_are_shown_and_an_empty_one_never_is(self):
        self.assertEqual(set(self.runs), set(examples.RUNS))
        for name, run in self.runs.items():
            with self.subTest(name):
                self.assertEqual(scenarios.judge(name, run)["broken"], [])
                self.assertEqual({text: word for text, (word, _) in scenarios.judge(name, run)["sees"].items() if word != scenarios.SHOWN}, {})
                self.assertEqual({word for word, _ in scenarios.judge(name, [])["sees"].values()}, {scenarios.MISSING})

    def spoiled(self, name, spoil):
        return scenarios.judge(name, spoil([dict(fact) for fact in self.runs[name]]))

    # guards: esc-19203d6993a34a7da9de423ba096248c
    @cost("tool")
    def test_every_observation_notices_its_spoiled_run(self):
        for name, spoil, expected in UNSEEN:
            with self.subTest(name, expected=expected):
                self.assertNotEqual(self.spoiled(name, spoil)["sees"][expected][0], scenarios.SHOWN)
        every = {(name, text) for name, one in scenarios.SCENARIOS.items() for text in one.sees if text != scenarios.TAKE_PART}
        self.assertEqual(every - {(name, expected) for name, _, expected in UNSEEN}, set())

    # guards: esc-19203d6993a34a7da9de423ba096248c esc-14ae3ffcad3b4eb39018615ab92d13fe esc-c0cea30be063489f90e6668acc41900d esc-9e0d0895276c44d0bd9c0bd173ce3179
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
                    result = self.spoiled(name, spoil)
                    self.assertEqual(result["verdict"], scenarios.BROKEN)
                    self.assertTrue([why for why in result["broken"] if expected in why], result["broken"])
        source = Path(facts.__file__).read_text()
        self.assertEqual({f"{at}: {line.strip()}" for at, line in enumerate(source.splitlines(), 1) if "self.wrong(" in line and at not in rules}, set())
        self.assertEqual(set(re.findall(r'out\["(\w+)"\]', source)) - words, set())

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
                    self.assertNotEqual(scenarios.judge(name, spoiled)["sees"][scenarios.TAKE_PART][0], scenarios.SHOWN)

    @cost("tool")
    def test_no_missing_moved_or_repeated_fact_stops_the_judge(self):
        for name in ("interrupted-manager", "closure"):  # both name something that a lost fact would have introduced
            run = self.runs[name]
            for at, fact in enumerate(run):
                scenarios.judge(name, run[:at] + run[at + 1:])
                scenarios.judge(name, [fact, *run[:at], *run[at + 1:]])

    # guards: esc-19203d6993a34a7da9de423ba096248c
    @cost("tool")
    def test_only_the_six_real_parts_together_count_as_a_demonstration(self):
        run = [{**fact, "ref": "event"} for fact in self.runs["closure"]]
        real = dict.fromkeys(scenarios.PARTS, "a" * 40)

        def said(facts_=run, versions=real, **more):
            result = scenarios.report("closure", facts_, at="2026-12-27", versions=versions, **more)
            return result["demonstrates"], result["gaps"]
        self.assertEqual(said(), (True, []))
        self.assertEqual(said(versions={**real, "Q111": "main"}), (False, ["Q111 ran without a known revision"]))
        self.assertEqual(said(stand_ins=["Q112", "the dispatcher"]), (False, ["something else stood in for Q112", "something else stood in for the dispatcher"]))
        self.assertEqual(said(iter(self.runs["closure"]))[0], False)  # read once, and still all of it
        self.assertEqual(said(self.runs["closure"])[0], False)
        self.assertEqual(said(run[:matching(run, "seats", {"owner": "birch-3"})[0]]), (False, []))  # nothing is missing but what has to be seen
        for name in scenarios.SCENARIOS:
            result = scenarios.report(name, [{**fact, "ref": "event"} for fact in self.runs[name]], at="2026-12-27", versions=real)
            self.assertEqual((result["verdict"], result["demonstrates"], result["gaps"]), (scenarios.SHOWN, True, []), name)
        for name in ("closure", "five-pairs"):  # no correction while still consolidating
            more = put({**START, "id": "late", "what": "revision", "about": "legend", "to": {"closure": "Cedar-W", "five-pairs": "Oak-W"}[name],
                        "generation": {"closure": 2, "five-pairs": 1}[name]}, "campaign", state="consolidating")(put(dict(kind="effect", message="late"), "campaign", state="consolidating")(self.runs[name]))
            result = scenarios.report(name, [{**fact, "ref": "event"} for fact in more], at="2026-12-27", versions=real)
            self.assertEqual((result["verdict"], result["demonstrates"]), (scenarios.BROKEN, False), name)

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
                    action = "replace" if more else does.get(fact["state"]) or ("start" if was["state"] == "admitted" else "resume")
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
            real = scenarios.report("closure", [{**fact, "ref": "event"} for fact in self.runs["closure"]], at="2026-12-27", versions=dict.fromkeys(scenarios.PARTS, "a" * 40))
            for name, kept, says in (("closure", real, "2026-12-27  demonstrated"), ("two-pairs", real, "unusable"), ("closure", {**real, "facts": []}, "unusable")):
                (Path(folder) / f"{name}.json").write_text(json.dumps(kept))
                line = next(line for line in said("results", folder)[1].splitlines() if line.startswith(name))
                self.assertIn(says, line)
                self.assertEqual("demonstrated" in line, says != "unusable")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(said("judge", "closure")[0], 2)


class Words(unittest.TestCase):
    """What needs no repository."""

    def test_a_fact_that_a_reader_got_wrong_is_refused(self):
        pending = dict(kind="submit", owner="harbour", id="attempt", candidate="first",
                       base="base", contains=[], result="unknown")
        self.assertTrue(facts.Seen([pending, dict(pending, result="never-sent")]).broken)
        self.assertFalse(facts.Seen([pending, dict(pending, result="refused", why="moved")]).broken)
        for fact, why in ((dict(kind="hold", state="on"), "without revision"), (dict(kind="hold", revision="a", state="maybe"), "no word"),
                          (dict(kind="hold", revision="a", state="on", owner="b"), "unknown owner"),
                          (dict(kind="review", owner="a", revision="b", base="c", verdict="reviewed"), "no word"),
                          (dict(kind="seats", owner="a", seats=[], result="refused"), "says why"),
                          (dict(kind="seats", owner="a", seats=["b"], result="taken"), "come as pairs"), (dict(kind="rumour"), "no fact")):
            with self.assertRaisesRegex(ValueError, why):
                facts.Seen([fact])

    # guards: esc-c0cea30be063489f90e6668acc41900d
    def test_the_judge_and_the_contract_refuse_the_same_steps(self):
        """Every step from every phase, by the dispatcher and by the manager, with the same or another manager and generation."""
        quill, phases = {"kind": "agent", "client": "test", "id": "Quill"}, facts.WORDS["campaign"]
        ids = {"Quill": campaigns.owner(quill), "Reed": key("Reed")}
        does = {"paused": "pause", "consolidating": "consolidate", "closed": "close", "abandoned": "abandon"}
        members = [dict(seat=f"{team}-{role[0].upper()}", team=team, role=role, workspace=f"{team}-{role}",
                        **{field: key([field, team, role]) for field in ("folder", "owner", "assignment")}) for team in ("Birch", "Cedar") for role in ("worker", "reviewer")]
        said = lambda run: [why for why in facts.Seen(run).broken if re.search("goes from|was .* and is|gets |can't make", why)]
        tried = {True: 0, False: 0}
        for way in ("", "start", "pause", "start pause", "start consolidate", "start consolidate pause", "start consolidate close", "abandon"):
            state = campaigns.admission(dict(campaign="harbour", parent="Q900", edition=1, frozen=key("walk"), base="a" * 40, manager=ids["Quill"], members=members), campaigns.DISPATCHER)
            run = [dict(kind="campaign", owner="harbour", state="admitted", manager="Quill", generation=1, parent="Q900", base="base", check="whole", requires=[]),
                   dict(kind="seats", owner="harbour", seats=[m["seat"] for m in members], result="taken")]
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
                    after = campaigns.decide(state, campaigns.DISPATCHER if by == "dispatcher" else quill, action, generation=1, evidence=key("step"), **new)
                    allowed = (after["state"], after["generation"]) == (now, number)
                except Problem:
                    allowed = False
                fact = dict(kind="campaign", owner="harbour", state=now, manager=manager, generation=number, by=by)
                with self.subTest(way=way, **fact):
                    self.assertEqual(not said([*run, fact]), allowed)
                tried[allowed] += 1
        self.assertGreater(min(tried.values()), 10)  # it says yes and no

    # guards: esc-9a0f71b9579745b9bf2e10b001edd77b
    def test_the_tests_on_a_repository_are_seen_to_start_a_process(self):
        rows = cost_inventory.python_tests(files=[Path(__file__).resolve()])
        self.assertEqual({(row["name"].split(".")[0], *row["calls"]) for row in rows}, {("Objective", "process"), ("Judge", "process"), ("Words",)})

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
