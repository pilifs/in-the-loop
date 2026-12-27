"""CAM-01 uses only the disposable Work journal. All agents and work are invented."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import subprocess
import sys
from threading import Barrier
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import campaigns as rules
from factory.services import campaign_fixture as lab, campaigns, pair_moves, pairs
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

DESK = rules.DISPATCHER
MANAGER = lab.agent("atlas")
REF = key("evidence")


class Rules(unittest.TestCase):
    def test_no_default_or_supplied_live_journal(self):
        with self.assertRaises(Problem):
            campaigns.Campaigns(object())

    def test_missing_and_duplicate_identities(self):
        class Sample:
            base = "a" * 40
            root = Path("invented")
        for size in (1, 6):
            with self.assertRaises(Problem):
                rules.admission(lab.proposal(Sample, lab.TEAMS[:size]), DESK)
        for field in ("owner", "workspace", "folder", "seat", "role", "assignment"):
            p = lab.proposal(Sample)
            p["members"][1][field] = p["members"][0][field]
            with self.subTest(field), self.assertRaises(Problem):
                rules.admission(p, DESK)
        p = lab.proposal(Sample)
        for bad in (dict(parent="Q0"), dict(base="abc"), dict(frozen="moving"), dict(edition=True),
                    dict(manager=p["members"][0]["owner"]), dict(message="private")):
            with self.subTest(bad), self.assertRaises(Problem):
                rules.admission(dict(p, **bad), DESK)


@cost("tool")
@unittest.skipUnless(shutil.which("itl"), "needs the local ITL client")
class Ownership(unittest.TestCase):
    def setUp(self):
        self.j = self.enterContext(lab.rehearsal(lab.TEAMS))
        self.c = campaigns.Campaigns(self.j)
        self.p = lab.proposal(self.j)
        self.enterContext(patch.dict(os.environ, XDG_STATE_HOME=str(self.j.root.parent / "state")))
        for name in ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE"):
            os.environ.pop(name, None)
        located = subprocess.check_output(["git", "rev-parse", "--show-toplevel", "refs/heads/start"],
                                          cwd=self.j.root, text=True).splitlines()
        self.assertEqual(located, [str(self.j.root), self.j.base])
        self.enterContext(patch.object(pairing, "location", side_effect=lambda path: path.name))
        self.enterContext(patch.object(pair_moves, "ready"))

    def ordinary(self, m, round_="next", *, work=None):
        room = pairs.Pairs(self.j.root / m["seat"], work=work or self.j, actor=lab.agent(m["seat"]))
        return room.join(m["seat"], m["role"], m["team"], round_)

    def view(self):
        return self.c.inspect("atlas")

    def change(self, action, actor=DESK, **fields):
        view = self.view()
        return self.c.change(actor, "atlas", view["head"], view["generation"], action, REF, **fields)

    def start(self):
        self.c.admit(DESK, self.p)
        self.j.protect(self.view())
        self.change("start")

    @cost("tool")
    def test_disjoint_three_and_five_pairs_with_ordinary_work(self):
        self.c.admit(DESK, self.p)
        other = lab.proposal(self.j, lab.TEAMS[3:8], campaign="birch", parent="Q802")
        self.c.admit(DESK, other)
        for m in lab.proposal(self.j, lab.TEAMS[8:9])["members"]:
            self.ordinary(m)
        self.assertEqual(len(self.view()["retained"]), 3)
        self.assertEqual(len(self.c.inspect("birch")["retained"]), 5)
        for m in self.p["members"]:
            with self.assertRaisesRegex(Problem, "reserved"):
                self.ordinary(m)
        with self.j.writer() as batch, self.assertRaisesRegex(Problem, "reserved"):
            self.ordinary(other["members"][1], work=batch)
        with self.assertRaisesRegex(Problem, "reserved"):
            self.j.offer(other["members"][1])
        with self.assertRaisesRegex(Problem, "reserved"):
            self.j.offer(lab.member(self.j, "Yew", "worker"), parent="Q801")

    def race(self, left, right):
        """Both parties finish reading before either sends its conditional transaction."""
        barrier, write = Barrier(2), self.j.apply

        def together(*args, **kwargs):
            barrier.wait(timeout=4)
            return write(*args, **kwargs)

        def once(attempt):
            try:
                return attempt()
            except itl.Refused:
                return None

        with patch.object(self.j, "apply", side_effect=together), ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(once, (left, right)))
        self.assertEqual(results.count(None), 1)
        return results[0] is not None

    @cost("tool")
    def test_race_one_shared_reviewer_no_partial_reservation(self):
        other = lab.proposal(self.j, lab.TEAMS[3:5], campaign="birch", parent="Q802")
        other["members"][1] = dict(self.p["members"][1], team=other["members"][0]["team"])
        won = self.race(lambda: self.c.admit(DESK, self.p), lambda: self.c.admit(DESK, other))
        winner, loser = (self.p, other) if won else (other, self.p)
        held = rules.resources(self.c.inspect(winner["campaign"]))
        for name in rules.resources(rules.admission(loser, DESK)) - held:
            self.assertEqual(self.j.value(name), (None, 0))
        self.assertEqual(self.j.value(pairing.reservation("parent", loser["parent"])), (None, 0))
        with self.assertRaises(Problem):
            self.c.inspect(loser["campaign"])
        with self.assertRaisesRegex(Problem, "reserved"):
            self.c.admit(DESK, loser)

    @cost("tool")
    def test_ordinary_join_races_the_same_member(self):
        member = self.p["members"][0]
        won = self.race(lambda: self.c.admit(DESK, self.p), lambda: self.ordinary(member))
        self.assertEqual(bool(self.j.value(pairing.active(member["seat"]))[0]), not won)
        self.assertEqual(bool(self.j.value(campaigns.PREFIX + "atlas")[0]), won)

    @cost("tool")
    def test_pending_offer_races_admission(self):
        member = self.p["members"][1]
        won = self.race(lambda: self.c.admit(DESK, self.p), lambda: self.j.offer(member))
        self.assertEqual(len(list(self.j.events(kind="DispatchDelivery"))), int(not won))
        self.assertEqual(bool(self.c.lookup("seat", member["seat"])), won)

    @cost("tool")
    def test_example_binds_the_queue_and_sender_but_only_returns_the_combined_revision(self):
        self.start()
        view = self.c.lookup("parent", "Q801")
        sample = lab.example(view)
        task, packet = sample["queue"], sample["sender"]
        self.assertNotEqual(task["task"], packet["round"])
        self.assertEqual({m["role"] for m in packet["recipients"]}, set(pairing.EDITORS))
        self.assertEqual(view["snapshot"], self.c.authorize(
            MANAGER, packet["campaign"], packet["membership"], packet["generation"], packet["team"]))
        old, superseded, new, combined = sample["writer"]
        self.assertEqual((old["revision"], new["revision"]), (superseded["revision"], superseded["supersededBy"]))
        self.assertEqual(combined["included"], [key(new)])
        self.assertEqual([item["kind"] for item in sample["writer"] if "submission" in item], ["canonical-return"])
        self.assertEqual(combined["expectedBase"], self.j.base)

    @cost("tool")
    def test_prior_offer_assignment_and_standing_selection_cannot_be_displaced(self):
        self.j.offer(self.p["members"][1])
        with self.assertRaisesRegex(Problem, "offer"):
            self.c.admit(DESK, self.p)
        other = lab.proposal(self.j, lab.TEAMS[3:5])
        self.ordinary(other["members"][0])
        with self.assertRaisesRegex(Problem, "assignment"):
            self.c.admit(DESK, other)
        next_ = lab.proposal(self.j, lab.TEAMS[5:7])
        marker = "dispatch/standing/start/" + key({m["seat"]: m["assignment"] for m in next_["members"][:2]})
        self.j.apply(itl.put(marker, REF, 0))
        with self.assertRaisesRegex(Problem, "reservation"):
            self.c.admit(DESK, next_)
        self.assertFalse(list(self.j.events(kind="CampaignAdmitted")))

    @cost("tool")
    def test_lost_reply_keeps_one_admission_and_one_parent(self):
        write = self.j.apply

        def lose(*args, **kwargs):
            write(*args, **kwargs)
            raise itl.Unrecorded("lost reply")

        with patch.object(self.j, "apply", side_effect=lose), self.assertRaises(itl.Unrecorded):
            self.c.admit(DESK, self.p)
        self.c = campaigns.Campaigns(self.j)
        h = self.c.admit(DESK, self.p)
        self.assertEqual(self.view()["head"], h)
        self.assertEqual(len(self.view()["history"]), 1)
        with self.assertRaises(Problem):
            self.c.admit(DESK, dict(self.p, edition=2))
    # guards: esc-2d2220338bdf4e3e88af079c8723eb43
    @cost("tool")
    def test_a_regrouped_reviewer_keeps_the_prior_standing_reservation(self):
        other = lab.proposal(self.j, ("Elm", "Fir"), campaign="extra", parent="Q802")
        other["members"][1] = dict(self.p["members"][1], team="Elm")
        source = key({m["seat"]: m["assignment"] for m in self.p["members"][:2]})
        marker = "dispatch/standing/start/" + source
        self.j.apply(itl.put(marker, REF, 0))
        with self.assertRaisesRegex(Problem, "reservation"):
            self.c.admit(DESK, other)
        self.assertEqual(self.j.value(marker), (REF, 1))
        self.assertIsNone(self.c.lookup("seat", "Elm-W"))
        self.c.admit(DESK, lab.proposal(self.j, ("Elm", "Fir")))

    # guards: esc-6f92e3434c684ac5a9c79bd1b13c9b85
    @cost("tool")
    def test_a_dispatch_stop_allows_containment_without_reopening_work(self):
        self.start()
        self.j.apply(itl.put("dispatch/stopped", True, 0))
        with self.assertRaises(Problem):
            self.change("open", MANAGER, team="Ash", item=REF)
        self.change("pause", MANAGER)
        self.change("hold", item=REF)
        with self.assertRaises(Problem):
            self.change("resume")
        self.change("abandon")
        self.j.apply(itl.put("dispatch/stopped", None, 1))
        view = self.view()
        self.assertFalse(view["protected"])
        self.assertEqual((view["state"], view["holds"]), ("abandoned", [REF]))
        self.assertEqual(len(view["retained"]), 3)

    # guards: esc-edf58f14482e40599fe70796f6b0eeab
    @cost("tool")
    def test_known_commission_conflicts_differ_from_a_race(self):
        other = lab.proposal(self.j, lab.TEAMS[3:5], campaign="extra")
        won = self.race(lambda: self.c.admit(DESK, self.p), lambda: self.c.admit(DESK, other))
        winner, loser = (self.p, other) if won else (other, self.p)
        for duplicate in (loser, dict(loser, parent="Q802", frozen=winner["frozen"])):
            with self.subTest(field=duplicate["parent"]), self.assertRaisesRegex(Problem, "commissioned"):
                self.c.admit(DESK, duplicate)
        self.assertIsNone(self.c.lookup("seat", loser["members"][0]["seat"]))

    @cost("tool")
    def test_pause_restart_replace_stale_manager_and_stale_work(self):
        self.start()
        old = self.view()
        cut = self.c.authorize(MANAGER, "atlas", old["head"], 1, "Ash")
        self.change("pause", MANAGER)
        self.c = campaigns.Campaigns(self.j)
        self.assertEqual(self.view()["previousState"], "active")
        successor = lab.agent("new")
        self.change("replace", replacement=rules.owner(successor))
        with self.assertRaisesRegex(Problem, "protections"):
            self.change("resume")
        self.j.protect(self.view())
        self.change("resume")
        current = self.view()
        self.assertTrue(current["eligible"])
        self.assertEqual(current["generation"], 2)
        self.assertEqual(current["history"][0]["manager"], rules.owner(MANAGER))
        with self.assertRaises(Problem):
            self.change("pause", MANAGER)
        for head, gen in ((old["head"], 1), (current["head"], 1)):
            with self.assertRaises(Problem):
                self.c.change(successor, "atlas", head, gen, "pause", REF)
        with self.assertRaises(itl.Refused):
            self.j.apply(itl.put("invented/send", True, 0), expect=cut)
        self.assertEqual(current, self.view())
        self.change("pause", successor)

    @cost("tool")
    def test_no_activation_on_partial_protection_or_stopped_dispatch(self):
        h = self.c.admit(DESK, self.p)
        self.j.protect(self.view(), ("dispatch", "workspace"))
        with self.assertRaisesRegex(Problem, "protections"):
            self.change("start")
        self.assertEqual(self.view()["head"], h)
        self.j.protect(self.view(), ("writer",))
        self.change("start")
        self.j.apply(itl.put("dispatch/stopped", True, 0))
        self.assertFalse(self.view()["eligible"])
        with self.assertRaises(Problem):
            self.change("open", MANAGER, team="Ash", item=REF)

    @cost("tool")
    def test_consolidation_close_and_explicit_release_once(self):
        self.p = lab.proposal(self.j, lab.TEAMS[:2])
        self.start()
        self.change("consolidate", MANAGER)
        with self.assertRaises(Problem):
            self.change("open", MANAGER, team="Ash", item=REF)
        closed = self.change("close")
        with self.assertRaises(Problem):
            self.ordinary(self.p["members"][0])
        release = self.change("release", team="Ash")
        for m in self.p["members"][:2]:
            self.ordinary(m)
        self.assertEqual(self.c.change(DESK, "atlas", closed, 1, "release", REF, team="Ash"), release)
        self.assertEqual(self.view()["retained"], ["Birch"])
        with self.assertRaises(Problem):
            self.change("release", team="Ash")
        self.change("release", team="Birch")
        self.assertEqual(self.view()["retained"], [])
        self.assertIsNone(self.c.lookup("seat", "Ash-W"))
        self.assertEqual(self.c.lookup("parent", "Q801")["state"], "closed")
        self.assertEqual(self.j.value(pairing.reservation("owner", self.p["manager"])), (None, 2))

    @cost("tool")
    def test_abandon_retains_holds_and_unresolved_work(self):
        self.start()
        task, hold = key("task"), key("hold")
        self.change("open", MANAGER, team="Ash", item=task)
        self.change("hold", item=hold)
        self.change("abandon")
        self.assertEqual(self.view()["outstanding"], {task: "Ash"})
        with self.assertRaises(Problem):
            self.change("clear", MANAGER, item=hold)
        with self.assertRaisesRegex(Problem, "hold"):
            self.change("release", team="Ash")
        self.change("clear", item=hold)
        with self.assertRaisesRegex(Problem, "reconcile"):
            self.change("release", team="Ash")
        self.change("settle", item=task)
        self.change("release", team="Ash")
        self.assertEqual(self.view()["state"], "abandoned")
        self.assertEqual([e["action"] for e in self.view()["history"][1:]],
                         ["start", "open", "hold", "abandon", "clear", "settle", "release"])

    @cost("tool")
    def test_changed_owner_or_incompatible_history_stops_recovery(self):
        h = self.c.admit(DESK, self.p)
        self.j.apply(itl.put("pairs/owner/Ash-R", "unrelated", 1))
        with self.assertRaisesRegex(Problem, "owner"):
            self.view()
        self.j.apply(itl.put(campaigns.PREFIX + "atlas", h, 1))
        with self.assertRaisesRegex(Problem, "history"):
            self.view()
