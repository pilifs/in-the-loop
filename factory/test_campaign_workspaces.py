"""CAM-03 on a disposable jj repository and journal. Every agent, receipt and edit is invented."""
from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import campaign_branches as branch_rules, campaigns as rules
from factory.services import campaign_fixture as lab, campaign_workspaces as spaces, pair_moves, pairs
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

DESK, WHY = rules.DISPATCHER, key("evidence")


A, B, C, D, E = (letter * 40 for letter in "abcde")


class Rules(unittest.TestCase):
    """What the branch allows, on plain values."""
    VIEW = dict(version=1, campaign="atlas", parent="Q801", edition=1, frozen=key("page"), manager=rules.owner(lab.agent("atlas")), generation=1,
                base=A, state="active", retained=["Ash"], holds=[], protected=True, eligible=True, head=key("now"),
                history=[dict(id=key("before")), dict(id=key("now"))])
    ROUND = dict(team="Ash", round="one", base=A)
    SEEN = dict.fromkeys(branch_rules.WHY, True)

    def data(self, action, head, **fields):
        return dict(action=action, head=head, generation=1, membership=key("now"), **fields)

    def opened(self):
        return branch_rules.step(None, self.data("open", A, workspace="atlas-integration", folder=key("folder")))

    def allowed(self, action, head, *, actor=None, view=None, seen=None, **fields):
        return branch_rules.allowed(self.opened(), self.VIEW | (view or {}), actor or lab.agent("atlas"),
                                    self.data(action, head, **fields), self.SEEN | (seen or {}))

    def refuse(self, why, call, *args, **fields):
        with self.subTest(why), self.assertRaisesRegex(Problem, why):
            call(*args, **fields)

    def test_the_head_only_moves_forward_and_a_retired_branch_not_at_all(self):
        moved = branch_rules.step(self.opened(), self.data("advance", B, revision=C))
        self.assertEqual((moved["head"], moved["mainline"], moved["heads"]), (B, A, [A, B]))
        newer = branch_rules.step(moved, self.data("incorporate", D, mainline=E))
        self.assertEqual((newer["head"], newer["mainline"], newer["heads"]), (D, E, [A, B, D]))
        kept = branch_rules.step(newer, self.data("keep", D, revision=C))
        self.assertEqual((kept["head"], kept["kept"]), (D, [C]))
        retired = branch_rules.step(kept, self.data("retire", D))
        self.refuse("no branch yet", branch_rules.step, None, self.data("advance", B, revision=C))
        self.refuse("already has a branch", branch_rules.step, moved, self.data("open", A, workspace="w", folder=key("folder")))
        self.refuse("already had this head", branch_rules.step, newer, self.data("advance", A, revision=C))
        self.refuse("doesn't move the head", branch_rules.step, moved, self.data("keep", A, revision=C))
        self.refuse("already kept", branch_rules.step, kept, self.data("keep", D, revision=C))
        self.refuse("retired", branch_rules.step, retired, self.data("advance", E, revision=C))
        self.refuse("wrong fields", branch_rules.step, moved, self.data("advance", D))

    def test_each_step_needs_its_manager_its_state_and_what_git_shows(self):
        self.assertEqual(self.allowed("advance", B, revision=C)["head"], B)
        self.refuse("not the current manager", self.allowed, "advance", B, revision=C, actor=lab.agent("Ash-W"))
        self.refuse("only the manager", self.allowed, "advance", B, revision=C, actor=DESK)
        self.refuse("stale membership", self.allowed, "advance", B, revision=C, view=dict(generation=2))
        self.refuse("stale membership", self.allowed, "advance", B, revision=C, view=dict(head=key("later")))
        self.refuse("inactive", self.allowed, "advance", B, revision=C, view=dict(eligible=False))
        self.refuse("only the manager", self.allowed, "incorporate", B, mainline=E, actor=DESK)
        self.refuse("inactive", self.allowed, "incorporate", B, mainline=E, view=dict(holds=[key("hold")]))
        self.refuse("inactive", self.allowed, "incorporate", B, mainline=E, view=dict(state="paused"))
        def begin(head, state):
            return branch_rules.allowed(None, self.VIEW | dict(state=state), lab.agent("atlas"),
                                        self.data("open", head, workspace="atlas-integration", folder=key("folder")), {})
        self.assertEqual(begin(A, "admitted")["head"], A)
        self.refuse("has ended", begin, A, "abandoned")
        self.refuse("commissioned revision", begin, B, "admitted")
        self.refuse("release every team", self.allowed, "retire", A, actor=DESK)
        self.refuse("only the fixture dispatcher", self.allowed, "retire", A, view=dict(retained=[]))
        for action, fields in (("advance", dict(revision=C)), ("incorporate", dict(mainline=E)), ("keep", dict(revision=C)), ("retire", {})):
            who = dict(actor=DESK, view=dict(retained=[])) if action == "retire" else {}
            for name in branch_rules.NEEDS[action]:
                for answer in (False, None):  # Not seen is as bad as seen to be wrong.
                    self.refuse(branch_rules.WHY[name], self.allowed, action, A if action in ("keep", "retire") else B,
                                seen={name: answer}, **who, **fields)

    def test_a_receipt_speaks_of_this_campaign_and_has_the_right_types(self):
        branch, bases = self.opened(), {("Ash", "one"): {A, C}}
        good = lab.accepted(self.VIEW, branch, self.ROUND, C)
        mainline = lab.rebased(self.VIEW, branch, E, D)
        for receipt, action in ((good, "advance"), (dict(good, membership=key("before")), "advance"), (mainline, "incorporate")):
            branch_rules.bound(receipt, self.VIEW, branch, bases)
            self.assertEqual(branch_rules.kind(receipt), action)
        for change in (dict(campaign="borealis"), dict(generation=2), dict(generation=True), dict(version=True), dict(edition=1.0),
                       dict(manager=key("x")), dict(membership=key("x")), dict(attempt=False), dict(attempt=-1), dict(attempt=1.0),
                       dict(task=None), dict(task=""), dict(phase=""), dict(phase=None), dict(round="two"), dict(round=None), dict(team="Birch"),
                       dict(base=B), dict(revision="HEAD"), dict(review="yes"), dict(checks=None), dict(kind="superseded"),
                       dict(kind="canonical-return"), dict(kind=None), dict(extra=1)):
            with self.subTest(change), self.assertRaises(Problem):
                branch_rules.bound(dict(good, **change), self.VIEW, branch, bases)
        self.refuse("incomplete", branch_rules.bound, {k: v for k, v in good.items() if k != "checks"}, self.VIEW, branch, bases)
        self.refuse("another head", branch_rules.bound, dict(mainline, expectedHead=B), self.VIEW, branch, {})
        # Later rounds have later heads. An old head of the branch, or something else the worker followed, is no base for this one.
        moved = branch_rules.step(branch, self.data("advance", B, revision=E))
        for heads in ({B}, set()):
            with self.assertRaises(Problem):
                branch_rules.bound(good, self.VIEW, moved, {("Ash", "one"): heads})
        self.refuse("no head that its round had", branch_rules.bound, dict(good, base=C), self.VIEW, branch, bases)
        self.refuse("full immutable", branch_rules.bound, dict(mainline, mainline="develop"), self.VIEW, branch, {})
        self.refuse("accepts nothing", branch_rules.kind, None)

    def test_a_workspace_is_described_by_the_most_urgent_thing_about_it(self):
        def standing(parent=B, **seen):
            return branch_rules.standing(A, parent, **dict(dict.fromkeys(("edits", "conflict", "on_head", "on_mainline", "kept"), False), **seen))
        self.assertEqual([standing(), standing(A), standing(on_head=True), standing(on_mainline=True), standing(kept=True), standing(A, edits=True),
                          standing(edits=True, conflict=True)],
                         ["private work", "current", "behind", "behind", "behind", "edits", "conflict"])


class Lines(unittest.TestCase):
    """Which line a round has, with stand-ins for the journal and Git."""
    def test_an_ordinary_journal_knows_only_the_canonical_line(self):
        room = SimpleNamespace(work=object(), root=Path("/nowhere"))
        with patch.object(pair_moves, "line", return_value=A) as line:
            found = pair_moves.home(room, "Ash-W", key("assignment"))
            self.assertEqual((type(found), found.tip(), found.keeps(B)), (pair_moves.Line, A, False))
        line.assert_called_once_with(room.root)
        with self.assertRaisesRegex(Problem, "no campaign rounds here"):
            pairs.Pairs.join(SimpleNamespace(work=object()), "Ash-W", "worker", "Ash", "one", campaign="atlas")

    def test_every_name_that_a_campaign_can_have_gives_a_valid_ref(self):
        for name in ("atlas", "atlas..v2", "atlas.lock", "a" * 60):
            pairing.word(name, "campaign")
            self.assertRegex(spaces.ref(name, "pins/" + A), r"^refs/itl/campaign/v1/[0-9a-f]{64}/pins/a{40}$")
        self.assertNotEqual(spaces.ref("atlas"), spaces.ref("borealis"))

    def test_a_private_ref_names_its_commit_itself(self):
        branches = spaces.Branches.__new__(spaces.Branches)
        branches.root = Path("/nowhere")
        head = spaces.ref("atlas")
        for said, code, answer in ((f"{head} commit {A} \n", 0, A), ("", 0, None), (f"{head} commit {A} refs/heads/start\n", 0, Problem),
                                   (f"{head} tag {A} \n", 0, Problem), (f"{head}/backup commit {A} \n", 0, Problem), ("", 128, Problem)):
            with self.subTest(said=said, code=code), patch.object(spaces, "git", return_value=SimpleNamespace(stdout=said, returncode=code)):
                if answer is Problem:
                    self.assertRaises(Problem, branches._ref, "atlas")
                else:
                    self.assertEqual(branches._ref("atlas"), answer)
        with patch.object(spaces, "git", return_value=SimpleNamespace(returncode=0)) as git:
            branches._move("atlas", "head", B, A)
        self.assertEqual(git.call_args.args[1:], ("update-ref", "--no-deref", spaces.ref("atlas"), B, A))

    def test_a_rehearsal_journal_without_an_answer_refuses_instead_of_using_the_canonical_line(self):
        journal = pairing.ReservationJournal.__new__(pairing.ReservationJournal)
        with patch.object(pair_moves, "line", side_effect=AssertionError("used the canonical line")):
            with self.assertRaisesRegex(Problem, "can't tell the lines"):
                pair_moves.home(SimpleNamespace(work=journal, root=Path("/nowhere")), "Ash-W")
        # Back in ordinary work the canonical rule holds again. In a campaign round an unknown partner is refused.
        self.assertIsNone(spaces.Released(Path("/nowhere"), None, "atlas").follow("partner", B))
        with patch.object(spaces.campaigns, "rounds", return_value={}), self.assertRaisesRegex(Problem, "doesn't descend"):
            spaces.Private(Path("/nowhere"), SimpleNamespace(work=None), "atlas").follow("partner", B)
        with self.assertRaisesRegex(Problem, "no workspaces"):
            lab.Journal.place(SimpleNamespace(real=False), "atlas-integration")
        for call in (journal.campaign_workspaces, lambda: journal.campaign_round(None, None, "atlas", {})):
            with self.assertRaises(Problem):
                call()


@cost("tool")
@unittest.skipUnless(shutil.which("itl") and shutil.which("jj"), "needs the local ITL client and jj")
class Workshop(unittest.TestCase):
    TEAMS, OTHERS = ("Ash", "Birch"), ("Yew",)

    def setUp(self):
        self.enterContext(patch.object(pair_moves.run_common, "loops_in", return_value=[]))
        self.j = self.enterContext(lab.workshop((*self.TEAMS, *self.OTHERS)))
        for name, place in (("Ash-W", self.j.homes / "Ash-W"), ("default", self.j.root)):  # Never the checkout under test.
            found = subprocess.check_output(["jj", "--ignore-working-copy", "workspace", "root", "--name", name], cwd=self.j.root, text=True)
            self.assertEqual(Path(found.strip()), place)
        self.b = spaces.Branches(self.j)
        self.manager = lab.agent("atlas")

    # A campaign that has started, and what its people do

    def begin(self, campaign="atlas", teams=TEAMS, parent="Q801"):
        c, manager = self.b.campaigns, lab.agent(campaign)
        admitted = c.admit(DESK, lab.proposal(self.j, teams, campaign=campaign, parent=parent))
        self.b.open(manager, campaign, campaign + "-integration", WHY)
        self.b.protect(manager, campaign)
        self.j.protect(c.inspect(campaign), ("dispatch", "writer"))
        c.change(DESK, campaign, admitted, 1, "start", WHY)

    def change(self, action, actor=DESK, campaign="atlas", **fields):
        view = self.b.campaigns.inspect(campaign)
        return self.b.campaigns.change(actor, campaign, view["head"], view["generation"], action, WHY, **fields)

    def room(self, seat):
        return pairs.Pairs(self.j.homes / seat, work=self.j, actor=lab.agent(seat))

    def at(self, seat):
        return pair_moves.inspect(self.j.homes / seat).parent

    def commit(self, place, name, text="text\n"):
        (place / name).write_text(text)
        pair_moves.jj(place, "commit", "-m", name, snapshot=True)
        return pair_moves.inspect(place).parent

    def merge(self, *parents, place="atlas-integration"):
        """The manager's own merge, which CAM-05 makes and tests."""
        folder = self.j.homes / place
        pair_moves.jj(folder, "new", *parents, snapshot=True)
        pair_moves.jj(folder, "commit", "-m", "merge", snapshot=True)
        return pair_moves.inspect(folder).parent

    def accept(self, merged, contribution, seat, **changed):
        view = self.b.inspect("atlas")
        round_ = [r for r in spaces.campaigns.rounds(self.j, campaign="atlas", seat=seat).values()][-1]
        receipt = dict(lab.accepted(view, view["branch"], round_, contribution), **changed)
        return self.b.accept(self.manager, "atlas", view["branch"]["decision"], merged, receipt), receipt

    def review(self, room, seat, made):
        """The partner follows the exact revision and comes back to the accepted head. What it followed is no base for it."""
        worker, reviewer = room.current()[0], self.room(seat)
        head, report = self.b.head("atlas"), self.j.homes / "report.txt"
        report.write_text("invented\n")
        self.b.join(reviewer, "atlas", worker.data["round"])
        room.status("handoff", "links", revision=made, base=head, report=report)
        self.assertEqual(pair_moves.sync(reviewer, partner=worker.name, revision=made)["parent"], made)
        reviewer.status("reviewed", "links", revision=made, base=head, report=report)
        with self.assertRaisesRegex(Problem, "integrate the previous assignment"):
            reviewer.close()
        self.assertEqual(pair_moves.sync(reviewer)["parent"], head)
        reviewer.close()

    def contribute(self, seat, name, round_="one", reviewer=None):
        """One contribution on the head, merged by the manager."""
        room = self.room(seat)
        self.b.join(room, "atlas", round_)
        pair_moves.sync(room)
        made = self.commit(self.j.homes / seat, name)
        if reviewer:
            self.review(room, reviewer, made)
        merged = self.merge(self.b.head("atlas"), made)
        self.accept(merged, made, seat)
        return room, made, merged

    def mainline(self, name):
        return self.commit(self.j.root, name)


class Rounds(Workshop):
    @cost("tool")
    def test_a_second_round_starts_on_the_private_head_while_others_keep_their_own_lines(self):
        self.begin()
        newer = self.mainline("newer.md")
        room, made, merged = self.contribute("Ash-W", "links.md", reviewer="Ash-R")
        self.assertEqual(self.b.head("atlas"), merged)
        pair_moves.sync(room)
        room.close()
        # Both partners go on, on exactly that head. Birch is on the campaign's base and has seen nothing yet.
        for seat in ("Ash-W", "Ash-R"):
            self.b.join(self.room(seat), "atlas", "two")
            pair_moves.sync(self.room(seat))
            self.assertEqual(self.at(seat), merged)
        self.assertTrue((self.j.homes / "Ash-R/links.md").exists())
        self.b.join(self.room("Birch-W"), "atlas", "one")
        self.assertEqual(self.at("Birch-W"), self.j.base)
        # A revision from before this round's head isn't the partner's work in it, whatever the partner reports.
        foreign = self.commit(self.j.homes / "Birch-W", "foreign.md")
        self.room("Ash-W").status("working", "links", revision=foreign)
        with self.assertRaisesRegex(Problem, "doesn't descend from the head of its round"):
            pair_moves.sync(self.room("Ash-R"), partner="Ash-W", revision=foreign)
        self.assertEqual(self.at("Ash-R"), merged)
        # An ordinary pair follows the canonical line, and nothing private is on it.
        ordinary = self.room("Yew-W")
        ordinary.join("Yew-W", "worker", "Yew", "next")
        self.assertEqual(pair_moves.sync(ordinary)["parent"], newer)
        self.assertFalse((self.j.homes / "Yew-W/links.md").exists())
        self.assertEqual(pair_moves.line(self.j.root), newer)
        self.assertFalse(pair_moves.landing.is_ancestor(self.j.root, made, newer))

    @cost("tool")
    def test_a_stranger_gets_neither_this_head_nor_this_workspace(self):
        self.begin()
        with self.assertRaisesRegex(Problem, "reserved"):
            pairs.Pairs(self.j.homes / "atlas-integration", work=self.j, actor=lab.agent("stranger")).join("Fir-W", "worker", "Fir", "one")
        _, _, merged = self.contribute("Ash-W", "links.md")
        intruder = pairs.Pairs(self.j.homes / "Birch-W", work=self.j, actor=lab.agent("intruder"))
        with self.assertRaisesRegex(Problem, "no place"):
            self.b.join(intruder, "atlas", "one")
        with self.assertRaisesRegex(Problem, "commissioned no such participant"):
            intruder.join("Birch-W", "worker", "Birch", "one", campaign="atlas")
        with self.assertRaisesRegex(Problem, "commissioned no such participant"):  # The right session in another folder.
            pairs.Pairs(self.j.homes / "Yew-W", work=self.j, actor=lab.agent("Birch-W")).join("Birch-W", "worker", "Birch", "one", campaign="atlas")
        with self.assertRaisesRegex(Problem, "reserved"):
            self.room("Birch-W").join("Birch-W", "worker", "Birch", "one")
        with self.assertRaisesRegex(Problem, "no campaign rounds here"):
            pairs.Pairs(self.j.homes / "Yew-W", work=object(), actor=lab.agent("Yew-W")).join("Yew-W", "worker", "Yew", "one", campaign="atlas")
        self.assertEqual(self.b.campaigns.lookup("workspace", "atlas-integration")["campaign"], "atlas")
        self.assertEqual(self.b.head("atlas"), merged)

    @cost("tool")
    def test_the_head_moves_during_a_catch_up_and_a_cut_off_move_is_recorded_once(self):
        self.begin()
        ash = self.room("Ash-W")
        self.b.join(ash, "atlas", "one")
        _, _, first = self.contribute("Birch-W", "first.md")
        made = self.commit(self.j.homes / "Birch-W", "second.md")
        second, record = self.merge(first, made), self.j.apply

        def overtaken(*changes, **options):
            done = record(*changes, **options)
            if any(change.get("record", {}).get("kind") == "PairMove" for change in changes) and self.b.head("atlas") == first:
                self.accept(second, made, "Birch-W")
            return done

        with patch.object(self.j, "apply", side_effect=overtaken), self.assertRaisesRegex(Problem, "line moved"):
            pair_moves.sync(ash)
        self.assertEqual((pair_moves.sync(ash)["result"], self.at("Ash-W")), ("unchanged", self.j.base))
        # The next move gets through, but its owner dies before the receipt.
        jj = pair_moves.jj

        def cut_off(root, *args, **options):
            answer = jj(root, *args, **options)
            if args[0] == "new":
                raise KeyboardInterrupt
            return answer

        with patch.object(pair_moves, "jj", side_effect=cut_off), self.assertRaises(KeyboardInterrupt):
            pair_moves.sync(ash)
        with self.assertRaisesRegex(Problem, "unfinished workspace move"):
            ash.current()
        self.assertEqual(self.b.survey("atlas")["Birch-R"], "behind")  # The others aren't held up by it.
        self.assertEqual((pair_moves.sync(ash)["result"], self.at("Ash-W")), ("moved", second))
        self.assertEqual(pair_moves.sync(ash)["result"], "current")
        moves = [row["event"]["data"]["result"] for row in self.j.events(kind="PairMoveChecked", member=ash.current()[0].id)]
        self.assertEqual(moves, ["unchanged", "moved"])

    @cost("tool")
    def test_edits_and_conflicts_stay_where_they_are_when_the_head_moves(self):
        self.begin()
        for seat in ("Ash-W", "Ash-R"):
            self.b.join(self.room(seat), "atlas", "one")
        (self.j.homes / "Ash-W/draft.md").write_text("mine\n")
        (self.j.homes / "Ash-R/links.md").write_text("mine\n")
        _, _, merged = self.contribute("Birch-W", "links.md")
        with self.assertRaisesRegex(Problem, "uncommitted edits"):
            pair_moves.sync(self.room("Ash-W"))
        with self.assertRaisesRegex(Problem, "overlaps"):
            pair_moves.sync(self.room("Ash-R"), draft=True)
        self.assertEqual(self.b.survey("atlas"), {"Ash-W": "edits", "Ash-R": "edits", "Birch-W": "behind", "Birch-R": "behind",
                                                  "atlas-integration": "current"})
        pair_moves.jj(self.j.homes / "Ash-R", "rebase", "-r", "@", "--onto", merged, snapshot=True)
        self.assertEqual(self.b.survey("atlas")["Ash-R"], "conflict")
        with self.assertRaisesRegex(Problem, "conflict"):
            pair_moves.sync(self.room("Ash-R"))
        self.assertEqual(pair_moves.sync(self.room("Ash-W"), draft=True)["result"], "moved")
        self.assertEqual((self.j.homes / "Ash-W/draft.md").read_text(), "mine\n")
        self.assertIn("mine", (self.j.homes / "Ash-R/links.md").read_text())


class Neighbours(Workshop):
    OTHERS = ("Fir", "Oak", "Yew")

    @cost("tool")
    def test_two_campaigns_and_an_ordinary_pair_each_have_their_own_line(self):
        self.begin()
        self.begin("borealis", ("Fir", "Oak"), "Q802")
        newer = self.mainline("newer.md")
        _, _, merged = self.contribute("Ash-W", "links.md")
        fir, yew = self.room("Fir-W"), self.room("Yew-W")
        with self.assertRaisesRegex(Problem, "no place in the campaign"):
            self.b.join(fir, "atlas", "one")
        self.b.join(fir, "borealis", "one")
        yew.join("Yew-W", "worker", "Yew", "next")
        self.assertEqual([pair_moves.sync(room)["parent"] for room in (self.room("Ash-W"), fir, yew)], [merged, self.j.base, newer])
        # The other campaign's work is no base here, even if its worker is clean and it is committed.
        view = self.b.inspect("borealis")
        self.assertEqual((view["branch"]["heads"], self.b.head("atlas")), ([self.j.base], merged))
        self.assertFalse(self.b.holds("borealis", merged))


class Head(Workshop):
    @cost("tool")
    def test_a_recorded_head_that_git_does_not_show_yet_stops_everybody_until_it_is_reconciled(self):
        self.begin()
        ash, birch = self.room("Ash-W"), self.room("Birch-W")
        self.b.join(ash, "atlas", "one")
        self.b.join(birch, "atlas", "one")
        made = self.commit(self.j.homes / "Ash-W", "links.md")
        merged, before, move = self.merge(self.j.base, made), self.b.inspect("atlas")["branch"]["decision"], self.b._move

        def cut_off(campaign, name, new, old):
            if name == "head":
                raise KeyboardInterrupt
            move(campaign, name, new, old)

        with patch.object(self.b, "_move", side_effect=cut_off), self.assertRaises(KeyboardInterrupt):
            self.accept(merged, made, "Ash-W")
        for attempt in (lambda: self.b.head("atlas"), lambda: pair_moves.sync(birch), birch.close, lambda: self.b.protect(self.manager, "atlas")):
            with self.assertRaisesRegex(Problem, "differs from its record"):
                attempt()
        self.assertEqual(self.at("Birch-W"), self.j.base)
        # No further decision on top of it, or Git would be two steps behind and nobody could finish the first one.
        after = self.merge(merged, self.commit(self.j.homes / "Birch-W", "more.md"))
        unfinished = self.b.inspect("atlas")["branch"]
        self.assertFalse(unfinished["pinned"])
        with self.assertRaisesRegex(Problem, "differs from its record"):
            self.accept(after, pair_moves.inspect(self.j.homes / "Birch-W").parent, "Birch-W")
        self.assertEqual(self.b.inspect("atlas")["branch"], unfinished)
        with self.assertRaisesRegex(Problem, "not the current manager"):
            self.b.reconcile(lab.agent("Birch-W"), "atlas")
        self.assertEqual(self.b.reconcile(self.manager, "atlas"), dict(head=merged, moved=True))
        # Whoever repeats the call gets the first receipt, and the branch has one step more, not two.
        view = self.b.inspect("atlas")
        with patch.object(self.b, "inspect", return_value=dict(view, branch=dict(view["branch"], decision=before))):
            self.assertEqual(self.accept(merged, made, "Ash-W")[0], view["branch"]["decision"])
        self.assertEqual([entry["action"] for entry in self.b.inspect("atlas")["branch"]["history"]], ["open", "advance"])
        spaces.git(self.j.root, "update-ref", spaces.ref("atlas"), self.mainline("unrelated.md"))
        with self.assertRaisesRegex(Problem, "more than the last step"):
            self.b.reconcile(self.manager, "atlas")
        with self.assertRaisesRegex(Problem, "differs from its record"):
            pair_moves.sync(birch)
        # A ref that only points to another branch pins nothing, and a move must never go through it.
        spaces.git(self.j.root, "symbolic-ref", spaces.ref("atlas"), "refs/heads/start")
        for attempt in (lambda: self.b.head("atlas"), lambda: self.b.reconcile(self.manager, "atlas")):
            with self.assertRaisesRegex(Problem, "a link"):
                attempt()
        self.b._move("atlas", "head", merged, self.j.base)
        self.assertEqual((spaces.git(self.j.root, "rev-parse", "refs/heads/start").stdout.strip(), self.b.head("atlas")), (self.j.base, merged))

    @cost("tool")
    def test_only_the_current_manager_moves_the_expected_head_by_what_the_receipt_accepted(self):
        self.begin()
        self.b.join(self.room("Ash-W"), "atlas", "one")
        made = self.commit(self.j.homes / "Ash-W", "links.md")
        merged, start = self.merge(self.j.base, made), self.b.inspect("atlas")["branch"]["decision"]
        alone = self.commit(self.j.homes / "atlas-integration", "not-reviewed.md")
        other = self.commit(self.j.homes / "Birch-W", "also-not-reviewed.md")
        for more in (alone, self.merge(self.j.base, made, other)):
            with self.assertRaisesRegex(Problem, "commits that the receipt doesn't name"):
                self.accept(more, made, "Ash-W")
        for why, change in (("another campaign", dict(generation=2)), ("unknown membership", dict(membership=key("x"))), ("no such round", dict(round="two")),
                            ("no head that its round had", dict(base=made)), ("doesn't contain", dict(revision=alone))):
            with self.subTest(why), self.assertRaisesRegex(Problem, why):
                self.accept(merged, made, "Ash-W", **change)
        newer = self.mainline("newer.md")
        with self.assertRaisesRegex(Problem, "more of the mainline"):
            self.accept(self.merge(self.j.base, made, newer), made, "Ash-W")
        with self.assertRaisesRegex(Problem, "committed, conflict-free"):
            self.accept(pair_moves.inspect(self.j.homes / "Ash-W").revision, made, "Ash-W")
        self.assertEqual((self.b.head("atlas"), self.b.inspect("atlas")["branch"]["decision"]), (self.j.base, start))
        # A new manager takes the same branch over. The old one can no longer move it.
        self.change("pause")
        self.change("replace", replacement=rules.owner(lab.agent("successor")))
        with self.assertRaisesRegex(Problem, "not the current manager"):
            self.accept(merged, made, "Ash-W")
        old, self.manager = self.manager, lab.agent("successor")
        with self.assertRaisesRegex(Problem, "inactive"):
            self.accept(merged, made, "Ash-W")
        self.b.protect(self.manager, "atlas")
        self.j.protect(self.b.campaigns.inspect("atlas"), ("dispatch", "writer"))
        self.change("resume")
        self.accept(merged, made, "Ash-W")
        self.assertEqual(self.b.head("atlas"), merged)
        stale = self.b.inspect("atlas")
        with patch.object(self.b, "inspect", return_value=dict(stale, branch=dict(stale["branch"], decision=start))), self.assertRaisesRegex(Problem, "stale"):
            self.accept(self.merge(merged, alone), made, "Ash-W")
        with self.assertRaisesRegex(Problem, "not the current manager"):
            self.b.keep(old, "atlas", stale["branch"]["decision"], alone, WHY)

    @cost("tool")
    def test_an_opening_that_was_cut_off_is_finished_in_the_recorded_folder_only(self):
        admitted = self.b.campaigns.admit(DESK, lab.proposal(self.j, self.TEAMS, campaign="atlas", parent="Q801"))
        place, jj = self.j.homes / "atlas-integration", pair_moves.jj

        def cut_off(root, *args, **options):
            if args[:2] == ("workspace", "add"):
                raise KeyboardInterrupt
            return jj(root, *args, **options)

        with patch.object(pair_moves, "jj", side_effect=cut_off), self.assertRaises(KeyboardInterrupt):
            self.b.open(self.manager, "atlas", place.name, WHY)
        with self.assertRaisesRegex(Problem, "gone or another one"):
            self.b.protect(self.manager, "atlas")
        place.symlink_to("nowhere")  # Something came in between, even if it leads nowhere.
        with self.assertRaisesRegex(Problem, "something else is where"):
            self.b.reconcile(self.manager, "atlas")
        place.unlink()
        self.b.open(self.manager, "atlas", place.name, WHY)
        self.assertEqual((pair_moves.inspect(place).parent, self.b.head("atlas")), (self.j.base, self.j.base))
        self.assertIn("locked Retain integration workspace for campaign atlas",
                      spaces.git(self.j.root, "worktree", "list", "--porcelain").stdout)
        self.b.reconcile(self.manager, "atlas")
        self.assertEqual([entry["previous"] for entry in self.b.inspect("atlas")["branch"]["history"]], [admitted])

    @cost("tool")
    def test_a_newer_mainline_comes_in_by_its_own_decision_and_reaches_the_pairs(self):
        self.begin()
        ash, made, merged = self.contribute("Ash-W", "links.md")
        newer = self.mainline("newer.md")
        both = self.merge(merged, newer)
        view = self.b.inspect("atlas")
        receipt = lab.rebased(view, view["branch"], newer, both)
        with self.assertRaisesRegex(Problem, "already contains"):
            self.b.accept(self.manager, "atlas", view["branch"]["decision"], both, dict(receipt, mainline=self.j.base))
        self.b.accept(self.manager, "atlas", view["branch"]["decision"], both, receipt)
        branch = self.b.inspect("atlas")["branch"]
        self.assertEqual((branch["head"], branch["mainline"], branch["heads"]), (both, newer, [self.j.base, merged, both]))
        self.assertEqual(pair_moves.sync(ash)["parent"], both)
        self.assertTrue((self.j.homes / "Ash-W/newer.md").exists() and (self.j.homes / "Ash-W/links.md").exists())
        self.assertEqual(pair_moves.line(self.j.root), newer)


class Leaving(Workshop):
    def owners(self):
        from factory.landing import prune_workspaces
        return prune_workspaces.all_owners(self.j.root, self.j)

    @cost("tool")
    def test_idle_workspaces_are_kept_until_release_and_abandoned_work_stays_recoverable(self):
        self.begin()
        ash, _, merged = self.contribute("Ash-W", "links.md")
        pair_moves.sync(ash)
        rejected = self.commit(self.j.homes / "Ash-W", "rejected.md")
        with self.assertRaisesRegex(Problem, "integrate the previous assignment"):
            ash.close()
        decision = self.b.keep(self.manager, "atlas", self.b.inspect("atlas")["branch"]["decision"], rejected, key("rejected"))
        ash.close()
        self.assertFalse(list(pairing.values(self.j, pairing.active("Ash-W")))[0]["value"])
        for name in ("Ash-W", "Birch-R", "atlas-integration"):  # Nobody has a round open.
            self.assertRegex(self.owners().problems(name, self.j.homes / name)[0], "campaign atlas")
        self.assertEqual(self.owners().problems("Yew-W", self.j.homes / "Yew-W"), [])
        self.change("abandon")
        with self.assertRaisesRegex(Problem, "inactive"):
            self.b.join(ash, "atlas", "two")
        self.change("release", team="Ash")
        # An ordinary round again. The private parent is left behind, not lost.
        ash.join("Ash-W", "worker", "Ash", "home")
        self.assertEqual(pair_moves.sync(ash)["parent"], self.j.base)
        self.assertFalse((self.j.homes / "Ash-W/links.md").exists())
        self.assertEqual(self.b._ref("atlas", "pins/" + rejected), rejected)
        with self.assertRaisesRegex(Problem, "release every team"):
            self.b.retire(DESK, "atlas", decision, WHY)
        # An ordinary review works as before. The partner's own report is enough for it.
        made, partner = self.commit(self.j.homes / "Ash-W", "ordinary.md"), self.room("Ash-R")
        report = self.j.homes / "ordinary.txt"
        report.write_text("invented\n")
        ash.status("handoff", "ordinary", revision=made, base=self.j.base, report=report)
        partner.join("Ash-R", "reviewer", "Ash", "home")
        self.assertEqual(pair_moves.sync(partner, partner="Ash-W", revision=made)["parent"], made)
        self.change("release", team="Birch")
        self.b.retire(DESK, "atlas", decision, WHY)
        self.assertEqual(self.owners().problems("atlas-integration", self.j.homes / "atlas-integration"), [])
        self.assertEqual((self.b.head("atlas"), pair_moves.line(self.j.root)), (merged, self.j.base))

    @cost("tool")
    def test_a_team_with_an_open_campaign_round_is_not_released(self):
        self.begin()
        self.b.join(self.room("Ash-R"), "atlas", "one")
        self.change("abandon")
        with self.assertRaisesRegex(Problem, "close their campaign round"):
            self.change("release", team="Ash")
        self.change("release", team="Birch")
        self.room("Ash-R").close()
        self.change("release", team="Ash")


if __name__ == "__main__":
    unittest.main()
