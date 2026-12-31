"""The collector of outstanding revisions, on invented histories with a clock that only the test moves."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import replace
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import ROOT, run
from factory.base import pairing
from factory.base.refs import key
from factory.commands import collector as _collector  # noqa: F401  It declares the command.
from factory.landing.landing_record import CHAIN
from factory.landing.commit_writer import WriterError
from factory.rules import pair_updates, watcher_collector as rules
from factory.rules.watcher_collector import Request, Terms
from factory.services import watcher_collector as service, watcher_collector_fixture as fixture
from factory.services.watcher_collector_fixture import MINUTE, SECOND, START, Story
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

find_repository = service.repository  # the tests below put a made-up answer in its place


class Shared:
    """What the shared journal answers about invented events. It counts how many of them each reading asks for."""

    def __init__(self, rows=(), names=()):
        self.rows, self.names, self.given = list(rows), dict(names), 0

    def add(self, kind, who, **data):
        n = len(self.rows) + 1
        made = key([kind, who, data, n])
        self.rows.append(dict(seq=n, recorded=dict(at=START + n), event=dict(
            version=1, kind=kind, id=made, actor=dict(kind="agent", client="codex", id=who), inputs=[], data=data)))
        return made

    def join(self, seat, role):
        owner = pairing.session(dict(kind="agent", client="codex", id=seat))
        self.names.update({f"pairs/active/{seat}": self.add("PairAssigned", seat, seat=seat, role=role, team="t", round="one"),
                           f"pairs/owner/{seat}": owner, owner: seat})

    def report(self, seat, state, revision):
        self.add("PairHandoff", seat, member=self.names[f"pairs/active/{seat}"], state=state, phase="part", revision=revision * 40, base="0" * 40)

    def ask(self, *questions):
        answers = []
        for (what, about), in (q.items() for q in questions):
            if what == "list":
                found = [r for r in self.rows if r["event"]["kind"] == about["keys"]["kind"] and r["seq"] > about["after"]]
                self.given += len(found)
                answers.append(dict(events=found, after=None))
            else:
                answers.append(dict(status=dict(events=len(self.rows), paused=False, consumers=[]),
                                    value=dict(name=about, value=self.names.get(about if what == "value" else ""), generation=1),
                                    show=next((r for r in self.rows if r["event"]["id"] == about), None))[what])
        return dict(head=key(self.rows), seq=len(self.rows), answers=answers)


def stands(view, *teams):
    """Where the revisions of these teams stand, in the order in which they were handed over."""
    rows = [i for i in sorted(view["items"], key=lambda i: i["seq"]) if not teams or i["team"] in teams]
    return [(i["disposition"], *i["reasons"]) for i in rows]


def asked(view):
    return [(d["kind"], *d["says"]) for d in view["decisions"]]


def told(view):
    return [(d["kind"], *d["says"]) for d in view["decisions"] if d["new"]]


def teams(view, state="due"):
    of = {i["id"]: i["team"] for i in view["items"]}
    return [[of[m] for m in g["open"]] for g in view["proposals"] if g["state"] == state]


def settled(view):
    return [(row["team"], row["disposition"]) for row in view["routine"]]


class Standing(unittest.TestCase):
    def test_each_way_onto_the_line_is_told_apart_and_replaced_history_closes_nothing(self):
        s = Story()
        for team in ("Ash", "Birch", "Cedar", "Dale"):
            s.pair(team).ready(team.lower(), "birch" if team == "Cedar" else "line")
        view = s.look()
        s.requests[s.names["ash"]] = Request("asked", s.now)
        self.assertEqual(stands(s.look(view), "Ash"), [("in-flight", "landing-asked")])
        s.land("ash")
        s.land("cedar")  # and with it birch, for which nobody had asked
        s.pair("Elm").ready("ash")
        s.land("ash")
        view = s.look(view)
        self.assertEqual(settled(view), [("Ash", "satisfied"), ("Birch", "indirect"), ("Cedar", "accepted"), ("Elm", "satisfied")])
        self.assertEqual(stands(view), [("ready",)])
        s.line = s.commit("another line", "line")  # The receipts are still there.
        for last in (view, None):
            again = s.look(last)
            self.assertEqual([(i["team"], i["disposition"], *i["reasons"][:1]) for i in again["items"]],
                             [("Ash", "uncertain", "writer-conflict"), ("Birch", "ready"), ("Dale", "ready"), ("Elm", "uncertain", "writer-conflict"),
                              ("Cedar", "uncertain", "writer-conflict")])

    def test_a_reviewed_revision_stays_when_its_worker_goes_on(self):
        s = Story()
        ash = s.pair("Ash").ready("ash-1")
        view = s.wait(2 * MINUTE).look()
        ash.work("part-2")
        view = s.look(view)
        self.assertEqual((stands(view), teams(view), told(view)), ([("moved-on", "worker-resumed")], [], [("moved-on", "worker-resumed")]))
        ash.hand("ash-2", "ash-1", "part-2")  # It will bring the first part along.
        view = s.look(view)
        self.assertEqual((stands(view), asked(view)), ([("moved-on", "worker-resumed"), ("missing-review", "review-unmatched")], []))
        ash.hand("ash-3", "line", "part-2")  # Not on top of the first part, and instead of the second.
        view = s.look(view)
        self.assertEqual((stands(view), settled(view)), ([("moved-on", "worker-resumed"), ("missing-review", "review-unmatched")], [("Ash", "superseded")]))
        ash.close()
        view = s.look(view)
        self.assertEqual(stands(view), [("moved-on", "worker-closed")] * 2)
        self.assertEqual(asked(view), [("moved-on", "worker-closed")] * 2)
        birch = s.pair("Birch")
        birch.hand("birch")
        birch.work()
        self.assertEqual(asked(s.look(view)), asked(view), "the reviewer is still at it")
        birch.review("birch")  # The usual order when a worker doesn't wait.
        view = s.look(view)
        self.assertEqual((view["items"][-1]["reviews"], told(view)), ([], [("moved-on", "worker-resumed")]))

    def test_an_earlier_review_is_kept_for_a_person_and_never_counted(self):
        s = Story()
        ash = s.pair("Ash").ready("ash")
        ash.work()
        ash.hand("ash")
        view = s.look()
        item, = view["items"]
        self.assertEqual((stands(view), item["reviews"], len(item["earlierReviews"])), ([("missing-review", "review-unmatched")], [], 1))
        self.assertEqual(asked(view), [("missing-review", "earlier-review")])
        ash.review("ash")
        self.assertEqual(stands(s.look(view)), [("ready",)])
        birch = s.pair("Birch")
        s.commit("birch", "line")
        birch.review("birch")
        view = s.look()
        item, = [i for i in view["items"] if i["team"] == "Birch"]
        self.assertEqual((item["disposition"], item["assignment"], item["handoff"]), ("review-only", None, None))
        self.assertEqual(asked(view), [], "the worker can still hand it over")
        birch.hand("another")  # That says nothing about the first one, in this phase or a later one.
        for last in (view, None):
            view = s.look(last)
            self.assertEqual(stands(view, "Birch"), [("review-only", "no-handoff"), ("missing-review", "review-unmatched")])
            self.assertEqual(asked(view), [("review-only", "no-handoff")])
        birch.hand("birch-2", "birch", "next")  # This one would bring it along.
        self.assertEqual((stands(s.look(view), "Birch")[0], asked(s.look(view))), (("review-only", "no-handoff"), []))
        cedar = s.pair("Cedar")
        s.commit("cedar", "line")
        cedar.review("cedar")
        view = s.look(view)
        cedar.hand("cedar")
        self.assertEqual(stands(s.look(view), "Cedar"), [("ready",)], "the same one, now with its handoff")
        dale = s.pair("Dale")
        s.commit("dale", "line")
        dale.review("dale")
        dale.close()
        self.assertEqual(told(s.look(view)), [("review-only", "no-handoff")])

    def test_every_reviewer_in_either_order_and_two_phases_in_one_round(self):
        s = Story()
        ash = s.pair("Ash", reviewers=2)
        s.commit("ash", "line")
        ash.review("ash", by=1)
        ash.hand("ash")
        self.assertEqual(stands(s.look()), [("missing-review", "review-partial")])
        s.wait(MINUTE)
        ash.review("ash")
        ready = s.look()
        self.assertEqual((stands(ready), ready["items"][0]["since"]), ([("ready",)], s.now))
        s.wait(MINUTE)
        ash.hand("ash")  # Saying it again gives no new time and no new evidence.
        ash.review("ash")
        again = s.look()
        self.assertEqual([again["items"][0][k] for k in ("since", "evidence")], [ready["items"][0][k] for k in ("since", "evidence")])
        ash.hand("ash-2", "ash", "second")
        ash.review("ash-2", "ash", "second")
        self.assertEqual(stands(s.look()), [("moved-on", "worker-resumed"), ("missing-review", "review-partial")])

    def test_what_cannot_go_holds_up_only_what_contains_it(self):
        s = Story()
        for team, base in (("Ash", "line"), ("Birch", "ash"), ("Cedar", "line")):
            s.pair(team).ready(team.lower(), base)
        rows = [dict(team="Ash", round="one", window="B1")]
        for hold in (rows, [dict(revision=s.names["ash"])]):
            s.answers = dict(holds=dict(complete=True, at=s.now, rows=hold))
            view = s.wait(2 * MINUTE).look()
            s.now -= 2 * MINUTE
            self.assertEqual(view["sources"]["answers"], "holds-stale")
            s.answers["holds"]["at"] = s.now + 2 * MINUTE
            view = s.wait(2 * MINUTE).look()
            ash = next(i["id"] for i in view["items"] if i["team"] == "Ash")
            self.assertEqual(stands(view, "Ash")[0][:2], ("held", "hold"))
            self.assertEqual(stands(view, "Birch")[0][0], "held" if "revision" in hold[0] else "blocked")
            self.assertIn("needs-" + ash[:12], stands(view, "Birch")[0])
            self.assertEqual((teams(view), [k for k, *_ in asked(view)]), ([["Cedar"]], ["land"] + ["held"] * (1 + ("revision" in hold[0]))))
        s.answers["holds"]["rows"] = []
        self.assertEqual(teams(s.look(view)), [["Cedar"], ["Ash", "Birch"]], "due at once, for they waited all that time")

    def test_an_unfinished_or_unknown_part_below_is_named(self):
        s = Story()
        ash = s.pair("Ash")
        ash.hand("ash-1")
        s.pair("Birch").ready("birch", "ash-1")
        self.assertEqual(stands(s.look())[0], ("missing-review", "review-unmatched"))
        self.assertTrue(stands(s.look())[1][1].startswith("needs-"))
        ash.work()
        self.assertEqual([k for k, *_ in asked(s.look())], ["moved-on"], "nobody else would say what holds up the other pair")
        ash.hand("ash-2")
        view = s.look()
        self.assertEqual(stands(view, "Birch"), [("blocked", "contains-superseded")])
        s.commit("nobody's", "line")
        for team, base, why in (("Cedar", "nobody's", "private-base"), ("Dale", "line", "unrelated-base")):
            s.pair(team).ready(team.lower(), base)
            if team == "Dale":
                s.parents[s.names["dale"]] = []
            self.assertEqual(stands(s.look(), team), [("blocked", why)])
        s.excluded = [s.names["nobody's"]]
        self.assertEqual(stands(s.look(), "Cedar"), [("blocked", "replaced-base")])
        s.unreadable = {s.names["cedar"]}
        self.assertEqual(stands(s.look(), "Cedar")[0][:2], ("uncertain", "ancestry-unknown"))

    def test_a_landing_without_an_answer_and_a_refused_one(self):
        s = Story()
        s.pair("Ash").ready("ash")
        due = s.wait(2 * MINUTE).look()
        s.requests[s.names["ash"]] = Request("interrupted", s.now)
        view = s.look(due)
        self.assertEqual((stands(view), told(view)), ([("uncertain", "landing-interrupted")], []))
        self.assertEqual(view["next"], s.now + MINUTE)
        self.assertEqual(told(s.wait(MINUTE).look(view)), [("landing", "landing-interrupted")])
        s.requests[s.names["ash"]] = Request("asked", s.now)
        view = s.look(view)
        self.assertEqual((asked(view), view["next"]), ([], s.now + 10 * MINUTE))
        s.requests.clear()  # The writer gave it up.
        self.assertEqual(s.look(view)["proposals"][0]["id"], due["proposals"][0]["id"])
        for reason, state in (("conflict", "blocked"), ("parent", "ready")):
            s.requests[s.names["ash"]] = Request("refused", s.now, reason)
            self.assertEqual(stands(s.look())[0][0], state)

    def test_only_a_current_clear_verdict_counts_where_verdicts_are_known(self):
        s = Story()
        s.pair("Ash").ready("ash")
        item, = s.look()["items"]
        clear = dict(handoff=item["handoff"], scope=item["scope"], revision=item["revision"], disposition="clear", nextCheck=True, seq=12)
        for change, state, decisions in (({}, ("ready",), []), (dict(disposition="changes"), ("blocked", "verdict-changes"), []),
                                         (dict(disposition="withdrawn"), ("blocked", "verdict-withdrawn"), [("blocked", "verdict-withdrawn")]),
                                         (dict(nextCheck=False), ("blocked", "verdict-incomplete"), [("blocked", "verdict-incomplete")]),
                                         (dict(revision=s.names["line"]), ("blocked", "verdict-stale"), [("blocked", "verdict-stale")]),
                                         *((change, ("blocked", "verdict-stale"), [("blocked", "verdict-stale")]) for change in (
                                             dict(assignment="other"), dict(reviewers=[]), dict(repository="e" * 32), dict(edition="e" * 64), dict(version=2))),
                                         (dict(expectedLine="f" * 40), ("ready",), []),  # The line has moved on, and the review stays good.
                                         (dict(handoff="other"), ("blocked", "verdict-missing"), [("blocked", "verdict-missing")])):
            s.answers = dict(verdicts=[{**clear, **change}])
            self.assertEqual((stands(s.look()), asked(s.look())), ([state], decisions))
        s.answers = dict(verdicts=[clear], editions={item["assignment"]: "e" * 64})
        self.assertEqual(stands(s.look()), [("blocked", "verdict-stale")], "the edition belongs to the scope")
        s.answers = dict(editions={item["assignment"]: "e" * 64})
        view = s.wait(2 * MINUTE).look()
        self.assertEqual(told(s.look(view)), [])
        s.answers = dict(editions={item["assignment"]: "f" * 64})
        again = s.look(view)
        self.assertEqual((told(again), again["proposals"][0]["id"] == view["proposals"][0]["id"]), ([("land", "waited")], False))


class Groups(unittest.TestCase):
    def test_two_minutes_or_three_and_a_later_one_moves_nothing(self):
        s = Story()
        s.pair("Ash").ready("ash")
        view = s.look()
        for team in ("Birch", "Cedar"):
            s.wait(59 * SECOND).pair(team).ready(team.lower())
            early = s.look(view)
            self.assertEqual(teams(early), [["Ash", "Birch", "Cedar"]] if team == "Cedar" else [])
        s.wait(SECOND).pair("Dale").ready("dale")
        s.wait(3 * MINUTE)
        late = s.look()  # the first look of all, long after both deadlines
        self.assertEqual(teams(late), [["Ash", "Birch", "Cedar"], ["Dale"]])
        self.assertEqual([(g["due"]["at"] - START, g["due"]["reason"]) for g in late["proposals"]], [(118_000, "enough"), (239_000, "waited")])
        self.assertEqual([g["id"] for g in s.look(early)["proposals"]], [g["id"] for g in late["proposals"]])
        s = Story()
        for n in range(7):
            s.pair(f"T{n}").ready(f"r{n}")
        self.assertEqual([len(g["members"]) for g in s.look()["proposals"]], [3, 3, 1], "all in the same moment")

    def test_a_parent_comes_first_even_if_it_was_ready_last(self):
        s = Story()
        ash = s.pair("Ash")
        ash.hand("ash")
        s.pair("Birch").ready("birch", "ash")
        s.wait(5 * MINUTE).pair("Cedar").ready("cedar")
        s.wait(SECOND)
        ash.review("ash")
        view = s.look()
        self.assertEqual((teams(view), teams(view, "collecting")), ([["Cedar", "Ash", "Birch"]], []))
        self.assertEqual(view["proposals"][0]["due"]["at"], s.now)

    def test_a_due_group_keeps_its_name_while_its_members_land(self):
        s = Story()
        _, birch = s.pair("Ash").ready("ash"), s.pair("Birch").ready("birch")
        view = s.wait(2 * MINUTE).look()
        name = view["proposals"][0]["id"]
        s.pair("Cedar").ready("cedar")
        s.land("ash")
        view = s.look(view)
        self.assertEqual((view["proposals"][0]["id"], teams(view), teams(view, "collecting"), told(view)), (name, [["Birch"]], [["Cedar"]], []))
        birch.work()
        birch.ready("birch")
        view = s.look(view)
        self.assertEqual((teams(view), teams(view, "collecting")), ([], [["Cedar", "Birch"]]), "new evidence, so it waits again")

    def test_a_deadline_that_nobody_announced_and_one_notice_for_each_change(self):
        s = Story()
        s.pair("Ash").ready("ash")
        view = s.look()
        self.assertEqual((asked(view), view["next"]), ([], START + 2 * MINUTE))
        view = s.wait(2 * MINUTE).look(view)
        self.assertEqual((told(view), view["next"]), ([("land", "waited")], START + 12 * MINUTE))
        view = s.look(view)
        self.assertEqual((asked(view), told(view)), ([("land", "waited")], []))
        view = s.wait(10 * MINUTE).look(view)
        self.assertEqual((told(view), view["next"]), ([("land", "overdue")], None))
        self.assertEqual((asked(s.look()), told(s.look())), ([("land", "overdue")], [("land", "overdue")]), "a lost view tells once more")
        s.land("ash")
        view = s.look(view)
        self.assertEqual((asked(view), settled(view), view["counts"]), ([], [("Ash", "accepted")], dict(looks=5, notices=2, suppressed=1, routine=1)))

    def test_haste_needs_an_approval_and_grants_nothing(self):
        for row, reason in ((dict(reason="flush"), "flush"), (dict(reason="dependency", revision="birch"), "dependency"),
                            (dict(reason="dependency", revision="other"), None), (dict(reason="flush", approved=False), None),
                            (dict(reason="flush", evidence=""), None)):
            s = Story()
            s.pair("Ash").ready("ash")
            s.wait(SECOND).pair("Birch").ready("birch", "ash")
            row = {**dict(at=s.now + SECOND, approved=True, evidence="invented"), **row}
            if "revision" in row:
                row["revision"] = s.names.get(row["revision"], "f" * 40)
            s.answers = dict(hurry=[row])
            view = s.wait(SECOND).look()
            self.assertEqual(teams(view), [["Ash", "Birch"]] if reason else [], row)
            for group in view["proposals"]:
                self.assertEqual((group["due"]["reason"], group["authorized"], group["unchecked"]), (reason or "waited", False, ["holds", "verdicts"]))
            s.pair("Cedar").ready("cedar")
            s.now += SECOND
            s.pair("Dale").ready("dale")
            self.assertEqual(teams(s.look(view), "collecting")[-1][-1], "Dale", "haste is over for whoever comes later")

    def test_the_same_revision_twice_is_one_landing(self):
        s = Story()
        for team, revision in (("Ash", "one"), ("Birch", "one"), ("Cedar", "two"), ("Dale", "three"), ("Elm", "four")):
            s.wait(1).pair(team).ready(revision)
        view = s.look()
        self.assertEqual((teams(view), teams(view, "collecting")), ([["Ash", "Cedar", "Dale"]], [["Elm"]]))
        self.assertEqual([len(i["sameRevision"]) for i in sorted(view["items"], key=lambda i: i["seq"])], [1, 1, 0, 0, 0])

    def test_the_same_revision_from_somebody_else_later_on_moves_nothing(self):
        s = Story()
        ash = s.pair("Ash").ready("ash")
        s.wait(SECOND).pair("Birch").ready("birch", "ash")
        due = s.wait(2 * MINUTE).look()
        s.wait(SECOND).pair("Cedar").ready("ash")
        for last in (due, None):
            view = s.look(last)
            self.assertEqual((teams(view), teams(view, "collecting"), stands(view)), ([["Ash", "Birch"]], [], [("ready",)] * 3))
            self.assertEqual(view["proposals"][0]["id"], due["proposals"][0]["id"])
        s.pair("Dale").hand("ash")
        self.assertEqual(teams(s.look(view)), [["Ash", "Birch"]], "nor does one without a review")
        s.answers = dict(holds=dict(complete=True, at=s.now, rows=[dict(team="Dale", round="one")]))
        self.assertEqual([i[0] for i in stands(s.look(view))], ["blocked", "blocked", "blocked", "held"], "but a hold on it holds the revision")
        s.answers = dict(holds=dict(s.answers["holds"], rows=[]))
        ash.work()
        view = s.look(view)
        self.assertEqual((teams(view), teams(view, "collecting")), ([], [["Cedar", "Birch"]]), "now it stands for the revision")

    def test_a_lost_view_costs_the_rest_of_a_group_two_minutes_at_most(self):
        s = Story()
        for team in ("Ash", "Birch", "Cedar"):
            s.pair(team).ready(team.lower())
        view = s.look()
        s.wait(10 * SECOND).land("ash")
        self.assertEqual(teams(s.look(view)), [["Birch", "Cedar"]])
        cold = s.look()  # Nobody can tell any more that there were three.
        self.assertEqual((teams(cold), teams(cold, "collecting"), cold["next"]), ([], [["Birch", "Cedar"]], START + 2 * MINUTE))

    def test_a_burst_a_chain_and_lost_notifications_meet_every_deadline(self):
        for scene, sizes in (("seven within half a minute", [3, 3, 1]), ("a chain of four", [3, 1])):
            result = fixture.play(terms=Terms(), lost=(1, 3), **fixture.SCENES[scene])
            with self.subTest(scene):
                self.assertEqual(result["groups"], sizes)
                self.assertLessEqual(result["proposed"][1] * SECOND, Terms().wait + 15 * SECOND)
                self.assertEqual((result["routine"], result["notices"]), (sum(sizes), len(sizes)))


class Trouble(unittest.TestCase):
    def test_an_outage_drops_nothing_settles_nothing_and_repeats_nothing(self):
        s = Story()
        for team in ("Ash", "Birch"):
            s.pair(team).ready(team.lower())
        s.pair("Cedar").ready("cedar").work()
        s.land("birch")
        view = s.wait(2 * MINUTE).look()
        for source in ("journal", "writer"):
            with self.subTest(source):
                s.trouble = {source: source + "-unavailable"}
                bad = s.look(view)
                self.assertEqual([reason[:2] for reason in stands(bad)], [("uncertain", source + "-unavailable")] * 2)
                self.assertEqual((told(bad), sorted(asked(bad))), ([], sorted([*asked(view), ("source", source + "-unavailable")])))
                self.assertEqual((bad["proposals"][0]["blockers"], bad["next"]), ([source + "-unavailable"], s.now + MINUTE))
                self.assertEqual(told(s.wait(MINUTE).look(bad)), [("source", source + "-unavailable")])
                s.now, s.trouble = s.now - MINUTE, {}
                good = s.look(bad)
                self.assertEqual((good["items"], good["proposals"], told(good)), (view["items"], view["proposals"], []))
        s.trouble = {"journal": "journal-moved"}
        first = s.look()
        self.assertEqual((first["items"], first["sources"]["journal"]), ([], "journal-moved"), "unknown, which is not the same as nothing")
        s.trouble = {}
        self.assertEqual((settled(s.look(first)), s.look(first)["items"]), ([], view["items"]), "what had landed before the first good look is no news")

    def test_an_answer_that_is_missing_old_or_broken_frees_nothing(self):
        s = Story()
        for team in ("Ash", "Birch", "Cedar", "Dale"):
            s.pair(team).ready(team.lower())
        cedar = next(i for i in s.look()["items"] if i["team"] == "Cedar")
        verdict = dict(handoff=cedar["handoff"], scope=cedar["scope"], revision=cedar["revision"], disposition="withdrawn", nextCheck=False)
        rows, never = [dict(team="Ash", round="one")], [dict(revision=s.names["dale"], evidence="never")]
        s.answers = good = dict(holds=dict(complete=True, at=s.now, rows=rows), verdicts=[verdict], dropped=never)
        view = s.look()
        before = {i["team"]: i["disposition"] for i in view["items"]}
        self.assertEqual((before, view["settled"]), (dict(Ash="held", Birch="blocked", Cedar="blocked"), dict(dropped=1)))
        holds = good["holds"]
        for answers in ({}, [], None, "holds", dict(good, editions=None), dict(good, verdicts=[dict(verdict, handoff=["x"])]), dict(good, holds=None), dict(good, verdicts=[dict(verdict, revision=None)]), dict(good, verdicts=[verdict, verdict]),
                        dict(good, dropped=[{}]), dict(good, hurry="soon"), dict(holds=holds, verdicts=[verdict]),
                        *(dict(good, holds={**holds, **change}) for change in (
                            dict(rows={}), dict(complete=False, rows=[]), dict(at=s.now - 2 * MINUTE, rows=[]), dict(at=s.now + 1, rows=[]), dict(rows=[dict(revision=None)])))):
            with self.subTest(answers=answers):
                s.answers = answers
                bad = s.look(view)
                self.assertNotIn(bad["sources"]["answers"], rules.CALM)
                self.assertEqual(({i["team"]: i["disposition"] for i in bad["items"]}, told(bad), bad["proposals"]), (before, [], []))
                self.assertEqual(bad["answers"]["holds"]["rows"], rows)
                self.assertEqual({i["team"]: i["disposition"] for i in s.look(s.look(bad))["items"]}, before)
                if answers not in ({}, dict(holds=holds, verdicts=[verdict])):
                    self.assertNotIn(s.look()["sources"]["answers"], rules.CALM, "also in a first look")
        s.answers = dict(holds=dict(holds, rows=[]), verdicts=[], dropped=[])
        self.assertEqual([state[0] for state in stands(s.look(bad))], ["blocked"] * 4, "only an answer frees, and no verdict is no clear one")

    def test_a_journal_that_lost_a_handoff_or_belongs_to_somebody_else(self):
        s = Story()
        s.pair("Ash").ready("ash")
        view, events = s.look(), list(s.events)
        s.events = s.events[:2]
        lost = s.look(view)
        self.assertEqual(stands(lost), [("uncertain", "handoff-not-in-journal")])
        s.events += [replace(e, seq=n, id=f"{n:032x}") for n, e in enumerate(events[2:], 3)]
        self.assertEqual(stands(s.look(lost)), [("ready",)], "it was handed over again")
        s.pair("Ash").ready("ash")
        s.events, s.bindings = [replace(e, seq=n) for n, e in enumerate(s.events[4:], 1)], dict(list(s.bindings.items())[2:])
        self.assertEqual(sorted(stands(s.look(view))), [("ready",), ("uncertain", "handoff-not-in-journal")], "by somebody else, so both are kept")
        s.trouble = dict(writer="writer-unavailable")
        self.assertEqual([i["revision"] for i in s.look(view)["items"]], [s.names["ash"]] * 2, "nobody knows what had landed in this journal")
        s.trouble = {}
        s.land("ash")
        self.assertEqual(settled(s.look(lost)), [("Ash", "accepted")], "only what the view had, for nobody knows when the other one landed")
        s.events = events
        for change in (dict(repository="e" * 32), dict(policy="older"), dict(schema="older"), dict(items=None), dict(observedAt=1)):
            self.assertTrue(s.look({**view, **change})["first"])
        self.assertEqual([rules.intact(view, name) is not None for name in ("d" * 32, "", "e" * 32)], [True, True, False])
        for other in ([], {}, "view", 1, dict(schema=rules.SCHEMA), dict(schema=rules.SCHEMA, policy=rules.POLICY, digest=None)):
            self.assertIsNone(rules.intact(other, ""))

    def test_random_histories_lose_nothing_and_need_no_last_view(self):
        for seed in range(12):
            with self.subTest(seed=seed):
                self.wander(random.Random(seed))

    def wander(self, choose):
        s, last, pairs = Story(), None, []
        for step in range(40):
            what = choose.choice(["join", "hand", "ready", "ready", "review", "work", "land", "wait", "hold", "look", "look"])
            if what == "join" or not pairs:
                pairs.append(s.pair(f"T{step}"))
                pairs[-1].last = None
                continue
            pair = choose.choice(pairs)
            if what in ("hand", "ready"):
                base = choose.choice(["line", "line", *(p.last[0] for p in pairs if p.last)])
                pair.last = f"r{step}", base, choose.choice("ab")
                getattr(pair, what)(*pair.last)
            elif what == "review" and pair.last:
                pair.review(*pair.last)
            elif what == "work":
                pair.work()
            elif what == "land" and pair.last:
                s.land(pair.last[0], choose.choice(["accepted", None]))
            elif what == "hold":
                s.answers["holds"] = dict(complete=True, at=0, rows=[dict(team=pair.team, round="one")])
            elif what == "wait":
                s.wait(choose.choice([SECOND, MINUTE, 5 * MINUTE]))
            elif what == "look":
                if "holds" in s.answers:
                    s.answers["holds"]["at"] = s.now
                view, cold = s.look(last), s.look()
                self.assertEqual(view["items"], cold["items"])
                self.expect(s, view)
                self.expect(s, cold)
                last = choose.choice([view, view, None])

    def expect(self, s, view):
        items, line = {i["id"]: i for i in view["items"]}, s.reach(s.line)
        hands = [e for e in s.events if e.state == "handoff"]
        for e in hands:
            later = [o for o in hands if o.member == e.member and o.seq > e.seq]
            if e.revision not in line and not any(o.phase == e.phase or e.revision in s.reach(o.revision) for o in later):
                self.assertIn((e.member, e.revision), {(i["assignment"], i["revision"]) for i in items.values()})
        order = [items[m] for g in view["proposals"] for m in g["open"]]
        self.assertEqual(sorted(i["revision"] for i in order), sorted({i["revision"] for i in items.values() if i["disposition"] == "ready"}))
        held = {i["revision"] for i in items.values() if i["disposition"] == "held"}
        for n, i in enumerate(order):
            self.assertLessEqual(set(i["after"]), {o["id"] for o in order[:n]})
            self.assertFalse(held & s.reach(i["revision"]))
        for g in view["proposals"]:
            self.assertLessEqual(g["due"]["at"], min(items[m]["eligible"] for m in g["open"]) + Terms().wait)


class Git(unittest.TestCase):
    @cost("tool")
    def test_one_question_gives_the_commits_beyond_the_line_and_a_missing_one_harms_only_its_own(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        stream, made = b"", "line one two merge"
        for mark, (name, parents) in enumerate((("line", ()), ("one", (1,)), ("two", (1,)), ("merge", (2, 3))), 1):
            stream += f"commit refs/heads/{name}\nmark :{mark}\ncommitter T <t@example.invalid> {mark} +0000\ndata 1\nx\n".encode()
            stream += b"".join(f"{'merge' if n else 'from'} :{p}\n".encode() for n, p in enumerate(parents)) + b"\n"
        subprocess.run(["git", "-c", "fastimport.unpackLimit=100", "fast-import", "--quiet"], input=stream, cwd=root, check=True)
        said = subprocess.run(["git", "rev-parse", *made.split()], cwd=root, capture_output=True, text=True, check=True).stdout.split()
        line, one, two, merge = said
        calls = []

        def command(*args, data=None):
            calls.append(args)
            return subprocess.run(["git", *args], input=data, cwd=root, capture_output=True)
        found = service.beyond(SimpleNamespace(command=command), said, line)
        self.assertEqual((found, len(calls)), ({line: frozenset(), one: {one}, two: {two}, merge: {one, two, merge}}, 1))
        (root / ".git/objects" / two[:2] / two[2:]).unlink()
        self.assertEqual(service.beyond(SimpleNamespace(command=command), [one, merge], line), {one: {one}})


class Reading(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.story = Story()
        self.reader = SimpleNamespace(repository="d" * 32, look=lambda last: (self.story.journal(), rules.replace(self.story.sight(), answers={})))
        self.enterContext(patch.object(service, "repository", return_value="d" * 32))
        self.enterContext(patch("os.fsync"))  # The tests need no disk that survives a crash.
        (self.folder / service.MODE).write_text(json.dumps(dict(mode="shadow", repository="d" * 32)))

    def collector(self):
        return service.Collector(ROOT, self.folder, clock=lambda: self.story.now, reader=self.reader)

    def test_it_goes_on_in_the_same_journal_and_reads_a_restored_one_from_the_beginning(self):
        def reader(shared, journal=None):
            made = service.Reader.__new__(service.Reader)
            made.work, made.repository, made.journal = shared, "d" * 32, journal
            return made
        old = Shared()
        old.join("W", "worker")
        old.join("R", "reviewer")
        joined = Shared(old.rows, old.names)
        for seat, state in (("W", "handoff"), ("R", "reviewed")):
            old.report(seat, state, "a")
        known = reader(old).read()
        old.add("Other", "W")
        old.report("W", "handoff", "b")
        old.given = 0
        self.assertEqual(([e.revision[:1] for e in reader(old, known).read().events], old.given), (["", "", "a", "a", "b"], 1))
        for reports in ((), "b", "bb", "bbb", "ab"):  # shorter than what was read, as long as that, longer, and with the same last event earlier on
            shared = Shared(joined.rows, joined.names)
            for n, revision in enumerate(reports):
                shared.report("WR"[n % 2], ("handoff", "reviewed")[n % 2], revision)
            if reports == "ab":
                shared.rows[2] = dict(old.rows[3], seq=3)
            with self.subTest(reports=reports):
                self.assertEqual(reader(shared, known).read(), reader(shared).read())
                self.assertEqual([e.revision[:1] for e in reader(shared, known).read().events], ["", "", *reports])

    def test_the_writer_is_asked_only_about_what_somebody_follows(self):
        s, asked, compared = self.story, [], []
        ash = s.pair("Ash")
        for n in range(3):
            ash.ready(f"ash-{n}")
        birch = s.pair("Birch").ready("birch")
        s.land("birch")
        ash.close()
        birch.close()

        def writer(authority, revisions, bases):
            asked.append((revisions, bases))
            return replace(s.sight().writer, results=tuple(map(s.place, revisions)))

        def ancestor(old, new):
            compared.append((old, new))
            if new == s.names.get("cedar"):
                raise WriterError("an object is missing")
            return old in s.reach(new)
        with (patch.object(service, "beyond", lambda authority, revisions, line: {r: frozenset(s.reach(r) - s.reach(line)) for r in revisions if r in s.parents}),
              patch.object(service.evidence, "position", return_value=(s.line, "")), patch.object(service.evidence, "writer", writer),
              patch.object(service.Reader, "requests", return_value=(None, [], {})) as requests):
            reader = service.Reader(ROOT, "d" * 32, work=Mock(), authority=Mock(ancestor=ancestor))

            def look():
                reader.open = pair_updates.prepare(s.journal())
                return rules.collect(s.journal(), reader.sight(s.journal(), None), s.now)
            view = look()
            self.assertEqual((view["items"], view["settled"]), (s.look()["items"], dict(superseded=2, included=1)))
            look()
            last = s.names["ash-2"]
            self.assertEqual((asked, compared), ([([last], [s.names["line"]])] * 2, [(s.names["line"], last)]), "and Git once")
            s.pair("Cedar").ready("cedar")
            s.pair("Dale").ready("dale")
            self.assertEqual(stands(look()), [("moved-on", "worker-closed"), ("blocked", "unrelated-base"), ("ready",)], "a missing object harms its own")
            data = dict(attempt="1", submission="land-candidate/" + s.names["dale"], candidate="a merge that can't be read")
            requests.return_value, reader.chain = (None, [dict(data=data)], {}), Mock(gone=lambda rows: False)
            self.assertEqual(stands(look(), "Dale"), [("in-flight", "landing-asked")])
            s.pair("Elm").ready("elm", "dale")
            data.update(submission="land-candidate/" + s.names["elm"], candidate=s.commit("merge", "line", "elm"))
            self.assertEqual([state[:2] for state in stands(look(), "Dale", "Elm")], [("in-flight", "landing-asked")] * 2, "the merge brings both")

    def test_the_record_tells_open_interrupted_and_refused_requests_apart(self):
        def row(kind, revision, **data):
            return dict(kind=kind, occurred="2026-12-27T12:00:00.000Z", data=dict(submission="land-candidate/" + revision, **data))
        reader = service.Reader.__new__(service.Reader)
        reader.authority, reader.chain = Mock(), Mock()
        old = dict(record="before", items=[dict(revision="a", refused=[1, "checks"]), dict(revision="b", refused=[1, "conflict"]), dict(revision="c", refused=None)])
        rows = [row("LandingRequested", "a"), row("LandingRequested", "c"), row("LandingRefused", "c", reason="conflict"), dict(kind="LandingRecordStarted", data={})]
        reader.chain.read.return_value = dict(head="now", records=rows, open=[row("LandingRequested", "a", attempt="1", candidate="a")])
        head, open_, refused = reader.requests(old)
        self.assertEqual((head, len(open_), refused), ("now", 1, {"b": [1, "conflict"], "c": [1_798_372_800_000, "conflict"]}))
        reader.chain.read.assert_called_once_with("before")
        reader.chain.read.side_effect = [WriterError("set back"), dict(head="new", records=[], open=[])]
        self.assertEqual(reader.requests(old), ("new", [], {}))
        reader.authority.ref.return_value = None
        self.assertEqual(reader.requests(old), (None, [], {}))
        reader.authority.ref.assert_called_with(CHAIN)

    def test_a_repository_without_a_journal_is_off_too_and_with_a_switch_unavailable(self):
        self.assertIsNone(find_repository(self.folder))
        service.repository.configure_mock(return_value=None)
        view = service.Collector(ROOT, self.folder, reader=self.reader).look()
        self.assertEqual(view["sources"]["journal"], "ok", "the reader answers for the journal, whoever can't tell its name")
        (self.folder / service.MODE).unlink()
        said = []
        self.assertEqual(run.run(["pairs", "collect", str(self.folder)], err=said.append), run.LATER)
        self.assertIn("the collector is off", said[0])

    def test_it_is_off_without_a_switch_for_this_repository(self):
        for text in (None, "{", "[]", json.dumps(dict(mode="shadow")), json.dumps(dict(mode="shadow", repository=None)),
                     json.dumps(dict(mode="shadow", repository="e" * 32)), json.dumps(dict(mode="execute", repository="d" * 32))):
            (self.folder / service.MODE).unlink() if text is None else (self.folder / service.MODE).write_text(text)
            said = []
            with patch.object(service, "Reader", side_effect=AssertionError("read")):
                self.assertEqual(run.run(["pairs", "collect", str(self.folder)], out=said.append, err=said.append), run.LATER)
            self.assertIn("the collector is off", said[0])
        self.assertEqual([p.name for p in self.folder.iterdir()], [service.MODE])

    def test_a_torn_view_has_a_copy_and_torn_answers_hold_everything_up(self):
        self.story.pair("Ash").ready("ash")
        self.collector().look()
        view, copy = self.folder / service.VIEW, self.folder / service.COPY
        for torn, first in (((view,), False), ((copy,), False), ((view, copy), True)):
            for file in torn:
                file.write_text(file.read_text()[:200])
            again = self.collector().look()
            self.assertEqual((again["first"], stands(again)), (first, [("ready",)]))
        (self.folder / service.ANSWERS).write_text("{")
        self.assertEqual(stands(self.collector().look()), [("blocked", "answers-unreadable")])
        (self.folder / service.ANSWERS).write_text(json.dumps(dict(dropped=[dict(revision=self.story.names["ash"], evidence="never")])))
        self.assertEqual((stands(self.collector().look()), self.collector().last()["settled"]), ([], dict(dropped=1)))
        with service.exclusive(self.folder / "lock"), self.assertRaisesRegex(service.Problem, "another look"):
            self.collector().look()
        self.assertEqual({p.name for p in self.folder.iterdir()}, {service.MODE, service.VIEW, service.COPY, service.ANSWERS, "lock"})
        self.assertEqual(view.stat().st_mode & 0o777, 0o600)

    def test_it_looks_after_a_hint_at_a_deadline_and_regularly_and_ends_with_its_code(self):
        story, waits, armed = self.story, [], []

        @contextmanager
        def arm(collector):
            armed.append(story.now)

            def wait(seconds):
                waits.append(seconds)
                if len(waits) == 1:
                    story.wait(4 * SECOND).pair("Ash").ready("ash")  # Nobody hears of this one.
                    seconds -= 4
                story.now += int(seconds * 1000)
            yield wait
        code = Mock(side_effect=[{"a.py": "1"}] * 12 + [{"a.py": "2"}] * 2)
        views = list(service.follow(self.collector(), arm=arm, sleep=lambda s: story.wait(int(s * 1000)), code=code))
        self.assertEqual(stands(views[1]), [("ready",)])
        due = next(v for v in views if v["decisions"])
        self.assertEqual(due["observedAt"], due["decisions"][0]["since"], "at the deadline itself, not at the next regular look")
        self.assertEqual((len(views), len(armed), max(waits)), (11, 12, service.LIVENESS - service.PAUSE))

    def test_a_loop_ends_when_it_is_switched_off(self):
        @contextmanager
        def arm(collector):
            yield lambda seconds: None
        def switch(name):
            (self.folder / service.MODE).write_text(json.dumps(dict(mode="shadow", repository=name)))

        def moved():
            service.repository.configure_mock(return_value="e" * 32)
        for change in ((self.folder / service.MODE).unlink, moved, lambda: (moved(), switch("e" * 32))):
            switch("d" * 32)
            service.repository.configure_mock(return_value="d" * 32)
            said, collector, once = [], self.collector(), iter([change])
            views = service.follow(collector, arm=arm, sleep=lambda seconds: next(once)())
            with patch.object(service, "Collector", return_value=collector), patch.object(service, "follow", return_value=views):
                self.assertEqual(run.run(["pairs", "collect", str(self.folder), "--follow"], out=said.append), run.LATER)
            self.assertEqual((len(said), "The collector is off" in said[1], collector.last()["counts"]["looks"]), (2, True, 1))
            (self.folder / service.VIEW).unlink()
            (self.folder / service.COPY).unlink()

    def test_a_loop_speaks_only_of_what_is_new(self):
        self.story.pair("Ash").ready("ash")
        views = [self.story.look()]
        for _ in range(3):
            views.append(self.story.wait(MINUTE).look(views[-1]))
        said = []
        with patch.object(service, "Collector", return_value=SimpleNamespace(folder=self.folder)), patch.object(service, "follow", return_value=iter(views)):
            code = run.run(["pairs", "collect", str(self.folder), "--follow"], out=said.append)
        self.assertEqual((code, len(said)), (run.LATER, 3))
        self.assertIn("Nothing needs a decision", said[0])
        self.assertIn("Look at these, in this order (waited): Ash/one", said[1])
        self.assertIn("Start it again", said[2])

    def test_a_long_view_stays_short_and_all_of_it_is_there_on_request(self):
        s = self.story
        for n in range(30):
            pair = s.pair(f"T{n}").ready(f"r{n}")
            if n % 3 == 1:
                pair.work()
            elif n % 3 == 2:
                pair.close()
        view = s.wait(20 * MINUTE).look()
        s.land("r0")
        view = s.look(view)
        text = service.summary(view, "/a/view.json")
        self.assertLessEqual(len(text), run.LINES)
        self.assertIn("and 6 more", "\n".join(text))
        lines = list(service.details(view))
        self.assertEqual((len(lines), lines[-2]), (29 + 2, "Settled without anybody"))
        self.assertIn(f"T0/one  {s.names['r0']}  accepted", lines[-1])
        self.assertEqual(text[-1], "Everything: /a/view.json")
        s.trouble = dict(journal="journal-unavailable")
        first = s.look()
        self.assertEqual(service.summary(s.wait(MINUTE).look(first), "/a/view.json")[1:3], ["Unknown.", "Not confirmed just now: journal-unavailable"])


if __name__ == "__main__":
    unittest.main()
