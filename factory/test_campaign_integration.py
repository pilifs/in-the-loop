"""CAM-05. Only invented actors, inputs and a disposable CAM-03 repository."""
from copy import deepcopy
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import campaign_integration as rules, campaign_queue as queue, campaigns
from factory.services import campaign_fixture as lab, pair_moves, pairs
from factory.services import campaign_trials as trials
from factory.services.campaign_integration import Integration, WRITER
from cost_tier import cost  # noqa: E402


D = campaigns.DISPATCHER
M, R = lab.agent("atlas"), lab.agent("Solo")
A, B = (queue.task_id("atlas", part) for part in ("units", "rate"))
OLD, NEW, GOOD = ("a" * 40, "b" * 40, "c" * 40)


class Decisions(unittest.TestCase):
    def setUp(self):
        self.v = dict(state="consolidating", protected=True, outstanding={}, holds=[], retained=["Ash"],
                      branch=dict(head=GOOD, mainline=OLD))
        self.f = dict(id=key("return"), candidate=GOOD, base=OLD, members={A: dict(team="Ash")})
        self.t = dict(id=key("trial"), freeze=self.f["id"], operation="line", result="failed",
                      line=NEW, before=GOOD, affected=[A])

    def test_reopen_needs_every_fact_about_this_one_frozen_return(self):
        for value in ("never-sent", "refused"):
            fields = rules.ticket(D, self.v, self.f, value, self.t, NEW)
            self.assertEqual((fields["team"], fields["task"]), ("Ash", A))
        for actor in (M, R):
            self.assertRaises(Problem, rules.ticket, actor, self.v, self.f, "refused", self.t, NEW)
        for reply in (None, "unknown", "accepted"):
            self.assertRaises(Problem, rules.ticket, D, self.v, self.f, reply, self.t, NEW)
        for change in (dict(operation="child"), dict(before=NEW), dict(freeze=key("other")), dict(line=OLD),
                       dict(affected=[]), dict(affected=[A, B]), dict(affected=[B]), dict(result="passed"),
                       dict(result="skipped"), dict(result="unavailable")):
            self.assertRaises(Problem, rules.ticket, D, self.v, self.f, "refused", dict(self.t, **change), NEW)
        for change in (dict(state="paused"), dict(state="active"), dict(holds=[key("hold")]),
                       dict(outstanding={"offer": "Ash"}), dict(protected=False), dict(retained=[])):
            self.assertRaises(Problem, rules.ticket, D, dict(self.v, **change), self.f, "refused", self.t, NEW)
        self.assertRaises(Problem, rules.ticket, D, self.v, self.f, "refused", dict(self.t, line=OLD), OLD)
        self.assertRaises(Problem, rules.ticket, D, self.v, self.f, "refused", self.t, GOOD)

    def test_uncertainty_cannot_be_downgraded_and_acceptance_is_final(self):
        for reply in ("refused", "accepted"):
            rules.answer("unknown", reply)
        self.assertRaises(Problem, rules.answer, "unknown", "never-sent")
        self.assertRaises(Problem, rules.answer, "accepted", "refused")

    def test_skips_and_unavailable_checks_are_distinct_from_failure(self):
        for status in ("passed", "failed", "skipped", "unavailable"):
            self.assertEqual(rules.result({"whole": "passed", "units": status}), status)
        self.assertEqual(rules.result({"whole": "failed", "units": "skipped"}), "skipped")
        self.assertRaises(Problem, rules.result, {})

    def test_positive_review_must_follow_the_exact_assignment_and_phase(self):
        work = dict(team="Ash", round="a1", generation=1, base=OLD, phase="card", item=key("i"), manager=key(M))
        task = dict(state="in-review", version=1, held=dict(work=work, version=1), criteria={})
        v = dict(generation=1, manager=key(M), outstanding={work["item"]: "Ash"})
        reports = {role: dict(work, state=state, seq=i, revision=NEW)
                   for i, (role, state) in enumerate((("worker", "handoff"), ("reviewer", "reviewed")))}
        self.assertEqual(rules.contribution(v, task, reports)["revision"], NEW)
        for role in reports:
            for change in (dict(state="working"), dict(round="a2"), dict(phase="other"), dict(base=GOOD),
                           dict(generation=2), dict(revision=GOOD), dict(team="Birch"), dict(seq=reports[role]["seq"] ^ 1)):
                wrong = deepcopy(reports)
                wrong[role].update(change)
                self.assertRaises(Problem, rules.contribution, v, task, wrong)

    def test_only_the_dispatcher_can_reopen_in_membership_rules(self):
        state = dict(self.v, campaign="atlas", generation=1, manager=campaigns.owner(M))
        fields = rules.ticket(D, state, self.f, "refused", self.t, NEW)
        args = dict(fields, item=key("marker"), generation=1, evidence=key("decision"))
        self.assertRaises(Problem, campaigns.decide, state, M, "reopen", **args)
        after = campaigns.decide(state, D, "reopen", **args)
        self.assertEqual(after["outstanding"], {args["item"]: "Ash"})
        self.assertRaises(Problem, campaigns.decide, after, D, "reopen", **args)

    # guards: esc-c43a2fcd9bc94327b938bcca02e70c0c
    def test_withdrawn_correction_can_be_reassigned_once(self):
        marker = key("marker")
        v = dict(version=1, campaign="atlas", parent="Q801", edition=1, frozen=key("scope"),
                 manager=campaigns.owner(M), generation=1, head=key("before"), base=OLD, retained=["Ash", "Birch"],
                 outstanding={marker: "Ash"}, eligible=True, state="active")
        q = queue.empty(v)
        q.update(required={A: spec(A)["check"]}, marker=marker,
                 markerWork=dict(team="Ash", item=marker, membership=v["head"]))
        queue.fold(q, v, "plan", key("plan"), dict(specs=[spec(A)]))
        q["tasks"][A]["attempts"].append(dict(work=dict(phase="card"), status="superseded"))
        v["correction"] = dict(team="Ash", task=A, mainline=NEW, generation=1)
        def apply(action, **fields):
            after, effect = queue.step(q, v, action, key([action, fields]), fields)
            q.update(after)
            if effect and effect["action"] == "open":
                v["outstanding"][effect["item"]] = effect["team"]
            elif effect:
                del v["outstanding"][effect["item"]]
        apply("assign", team="Ash", phase="card", round="repair")
        self.assertEqual(q["tasks"][A]["held"]["line"], NEW)
        item = q["tasks"][A]["held"]["work"]["item"]
        apply("delivery", task=A, item=item, status="unknown")
        self.assertRaises(Problem, apply, "reconcile", task=A, item=item)
        apply("withdrawn", task=A, item=item)
        self.assertRaises(Problem, apply, "assign", team="Ash", phase="card", round="other")
        apply("reconcile", task=A, item=item)
        self.assertRaises(Problem, apply, "assign", team="Birch", phase="card", round="other")
        apply("assign", team="Ash", phase="card", round="other")
        self.assertEqual(len(v["outstanding"]), 2)
        self.assertNotIn(item, v["outstanding"])

    def test_independent_reviewer_cannot_be_a_participant_or_the_manager(self):
        reviewer = lab.agent("Ash-R")
        view = dict(manager=campaigns.owner(M), members=[dict(owner=campaigns.owner(reviewer))])
        for actor in (reviewer, M):
            self.assertRaises(Problem, rules.reviewer, view, campaigns.owner(actor), actor)
        rules.reviewer(view, campaigns.owner(R), R)
        self.assertRaises(Problem, Integration, object(), "atlas")


def spec(name, priority=1):
    return dict(task=name, check=key(["check", name.split("/")[-1]]), content=key(name), priority=priority,
                shares=[], needs=[], canonical=[])


def value(place, revision, name, default):
    read = subprocess.run(["git", "show", revision + ":" + name], cwd=place, capture_output=True, timeout=3)
    return int(read.stdout) if read.returncode == 0 else default


def answer(condition):
    return "passed" if condition else "failed"


def whole(place, rev):
    return answer(value(place, rev, "units", 0) * value(place, rev, "rate", 0) <= 10)


def units(place, rev):
    return answer(value(place, rev, "units", 100) * value(place, rev, "pace", 1) <= 10)


@cost("tool")
@unittest.skipUnless(shutil.which("itl") and shutil.which("jj"), "needs the local ITL client and jj")
class Workshop(unittest.TestCase):
    def begin(self, *specs):
        self.enterContext(patch.object(pair_moves.run_common, "loops_in", return_value=[]))
        checks = dict(whole=whole, units=units, rate=lambda p, r: answer(value(p, r, "rate", 0) > 0))
        self.j = self.enterContext(lab.workshop(checks=checks))
        self.i = Integration(self.j, "atlas")
        self.b, self.q = self.i.branch, self.i.queue
        proposal = lab.proposal(self.j, lab.TEAMS[:2])
        required = {t["task"]: t["check"] for t in specs}
        proposal["frozen"] = queue.commission(proposal, required)
        first = self.b.campaigns.admit(D, proposal)
        self.b.open(M, "atlas", "atlas-merge", key("open"))
        self.b.protect(M, "atlas")
        self.j.protect(self.b.campaigns.inspect("atlas"), ("dispatch", "writer"))
        self.b.campaigns.change(D, "atlas", first, 1, "start", key("start"))
        self.do("commission", required=required)
        self.do("plan", specs=list(specs))
        self.i.start(D, R)

    def do(self, action, **fields):
        seen = self.q.inspect("atlas")
        record = self.q.observe if action in ("delivery", "activity") else lambda *a, **kw: self.q.change(M, *a, **kw)
        return record(seen, action, key([action, fields]), **fields)

    def assign(self, team, name, number="one"):
        self.do("assign", team=team, round=number, phase="card")
        ticket = self.q.inspect("atlas")["tasks"][name]["held"]["work"]
        rooms = []
        for seat in (team+"-W", team+"-R"):
            room = pairs.Pairs(self.j.homes / seat, work=self.j, actor=lab.agent(seat))
            self.b.join(room, "atlas", number)
            pair_moves.sync(room)
            rooms.append(room)
        for status in ("sent", "received", "active", "in-review"):
            self.do("delivery" if status in ("sent", "received") else "activity",
                    task=name, item=ticket["item"], status=status)
        return (*rooms, ticket)

    def make(self, place, **edits):
        for name, value in edits.items():
            (place / name).write_text(str(value) + "\n")
        pair_moves.jj(place, "commit", "-m", "invented change", snapshot=True)
        return pair_moves.inspect(place).parent

    def review(self, pair, positive=True, **edits):
        worker, reviewer, work = pair
        revision = self.make(worker.root, **edits)
        report = self.j.homes / "note"
        report.write_text("invented\n")
        for room, word in ((worker, "handoff"), (reviewer, "reviewed")):
            room.status(word, "card", revision=revision, base=work["base"], report=report)
        return self.i.review(reviewer.actor, work["item"], revision, positive)

    def trial(self, review=None):
        return self.i.trial(M, self.b.inspect("atlas")["branch"]["decision"], review=review)

    @cost("tool")
    def test_incompatible_clean_merge_and_reviewed_correction(self):
        self.begin(spec(A), spec(B, 2))
        ash, birch = self.assign("Ash", A), self.assign("Birch", B)
        first = self.trial(self.review(ash, units=5))
        self.i.advance(M, first)
        good = self.b.head("atlas")
        trial = self.trial(self.review(birch, rate=3))
        failure = self.i.history()[-1]
        self.assertEqual((failure["individual"]["result"], failure["result"]), ("passed", "failed"))
        self.assertRaises(Problem, self.i.advance, M, trial)
        self.assertEqual(self.b.head("atlas"), good)
        self.assertIn(key({k: v for k, v in failure.items() if k not in ("action", "campaign", "document", "actor",
                      "membership", "branch", "control", "id")}), self.q.inspect("atlas")["tasks"][B]["held"]["corrections"])
        self.i.advance(M, self.trial(self.review(birch, rate=2)))
        self.assertEqual(self.q.inspect("atlas")["summary"]["onBranch"], 2)
        self.assertEqual(pair_moves.line(self.j.root), self.j.base)

    @cost("tool")
    def test_lost_reply_retry_and_stale_head_never_release_a_second_receipt(self):
        self.begin(spec(A), dict(spec(B), needs=[A]))
        team = self.assign("Ash", A)
        self.assertRaises(Problem, self.trial, self.review(team, positive=False, units=2))
        approved = self.review(team, units=4)
        old = self.b.inspect("atlas")["branch"]["decision"]
        attempt = self.trial(approved)
        self.assertNotIn(B, self.q.inspect("atlas")["selectable"])
        with patch.object(self.b, "reconcile", side_effect=InterruptedError):
            self.assertRaises(InterruptedError, self.i.advance, M, attempt)
        self.assertRaises(Problem, self.q.inspect, "atlas")
        reopened = Integration(self.j, "atlas")
        ref = reopened.advance(M, attempt)
        self.assertEqual(reopened.advance(M, attempt), ref)
        self.assertEqual(len([r for r in reopened.history() if r["action"] == "advance"]), 1)
        self.assertEqual(self.q.inspect("atlas")["selectable"], [B])
        self.assertRaises(Problem, reopened.trial, M, old, review=approved)
        self.assertFalse(list(self.j.events(kind="DispatchDelivery")))

    @cost("tool")
    def test_line_failure_reopens_once_for_the_original_pair_then_freezes_again(self):
        self.begin(spec(A))
        ash = self.assign("Ash", A)
        self.i.advance(M, self.trial(self.review(ash, units=5)))
        for room in ash[:2]:
            room.close()
        self.do("finish")
        frozen = self.i.freeze(M)
        self.i.verdict(R, frozen, True)
        self.assertEqual(self.i.ready(frozen)["expectedBase"], self.j.base)
        new = self.make(self.j.root, pace=3)
        self.assertRaises(Problem, self.i.ready, frozen)
        trial = self.trial()
        self.i.writer(WRITER, frozen, "unknown", key("lost reply"))
        self.assertRaises(Problem, self.i.reopen, D, trial)
        self.i.writer(WRITER, frozen, "refused", key("writer refusal"))
        self.assertRaises(Problem, self.i.reopen, M, trial)
        decision = self.i.reopen(D, trial)
        self.assertEqual(self.i.reopen(D, trial), decision)
        self.assertRaises(Problem, self.do, "assign", team="Birch", round="two", phase="card")
        again = self.assign("Ash", A, "two")
        self.assertEqual(again[2]["base"], self.b.head("atlas"))
        correction = self.trial(self.review(again, units=3))
        self.i.verdict(R, correction, True)
        self.i.advance(M, correction)
        self.do("finish")
        current = self.i.freeze(M)
        self.assertRaises(Problem, self.i.ready, current)
        self.i.verdict(R, current, True)
        ready = self.i.ready(current)
        self.assertEqual((ready["expectedBase"], ready["members"][A]["attempt"]), (new, 2))
        self.assertEqual(pair_moves.line(self.j.root), new)
        self.assertFalse(self.b.campaigns.inspect("atlas")["outstanding"])

    @cost("tool")
    def test_conflicting_files_are_distinct_from_behavioral_failure(self):
        self.begin(spec(A), spec(B, 2))
        ash, birch = self.assign("Ash", A), self.assign("Birch", B)
        self.i.advance(M, self.trial(self.review(ash, units=1, title="First")))
        good = self.b.head("atlas")
        second = self.trial(self.review(birch, rate=1, title="Other"))
        self.assertEqual(self.i.history()[-1]["result"], "conflict")
        self.assertIn("title", self.i.history()[-1]["paths"])
        self.assertRaises(Problem, self.i.advance, M, second)
        self.assertEqual(self.b.head("atlas"), good)
        self.assertEqual(self.q.inspect("atlas")["summary"]["onBranch"], 1)

    @cost("tool")
    def test_new_handoff_and_a_hold_between_validation_and_write_fence_acceptance(self):
        self.begin(spec(A))
        team = self.assign("Ash", A)
        old = self.trial(self.review(team, units=1))
        current = self.review(team, units=2)
        self.assertRaises(Problem, self.i.advance, M, old)
        fresh = self.trial(current)
        write = self.b._accept
        def interrupt(*args, **kwargs):
            desk = self.b.campaigns
            desk.change(D, "atlas", desk.inspect("atlas")["head"], 1, "hold", key("stop"), item=key("issue"))
            return write(*args, **kwargs)
        with patch.object(self.b, "_accept", side_effect=interrupt):
            self.assertRaises(Problem, self.i.advance, M, fresh)
        self.assertRaises(Problem, self.i.advance, M, fresh)
        self.assertEqual(self.b.head("atlas"), self.j.base)
        self.assertFalse(self.q.inspect("atlas")["included"])
        self.assertFalse(any(e["action"] == "advance" for e in self.i.history()))

    @cost("tool")
    def test_line_moves_before_freeze_and_a_passing_trial_needs_independent_review(self):
        self.begin(spec(A))
        self.do("depend", task=A, needs=[], canonical=[self.j.base])
        self.assertFalse(self.q.inspect("atlas")["selectable"])
        self.i.refresh_line(M)
        ash = self.assign("Ash", A)
        self.i.advance(M, self.trial(self.review(ash, units=2)))
        self.do("finish")
        line = self.make(self.j.root, pace=2)
        frozen = self.i.freeze(M)
        self.assertRaises(Problem, self.i.verdict, R, frozen, True)
        self.i.writer(WRITER, frozen, "never-sent", key("never submitted"))
        trial = self.trial()
        self.assertRaises(Problem, self.i.reopen, D, trial)
        self.assertRaises(Problem, self.i.advance, M, trial)
        self.i.verdict(R, trial, True)
        self.i.advance(M, trial)
        again = self.i.freeze(M)
        self.i.verdict(R, again, True)
        self.assertEqual(self.i.ready(again)["expectedBase"], line)
        ash[0].status("handoff", "card", revision=self.make(ash[0].root, units=4), base=self.j.base,
                      report=self.j.homes / "note")
        self.assertRaises(Problem, self.i.ready, again)

    @cost("tool")
    def test_pause_and_an_unavailable_child_check_never_change_the_private_head(self):
        self.begin(dict(spec(A), check=key("missing")))
        ash = self.assign("Ash", A)
        review = self.review(ash, units=1)
        attempt = self.trial(review)
        self.assertEqual(self.i.history()[-1]["result"], "unavailable")
        self.assertRaises(Problem, self.i.advance, M, attempt)
        desk = self.b.campaigns
        desk.change(D, "atlas", desk.inspect("atlas")["head"], 1, "pause", key("pause"))
        self.assertRaises(Problem, self.trial, review)
        self.assertRaises(Problem, self.trial)
        self.assertEqual(self.b.head("atlas"), self.j.base)

    def membership(self, action, **fields):
        c = self.b.campaigns
        v = c.inspect("atlas")
        return c.change(D, "atlas", v["head"], v["generation"], action, key(action), **fields)

    # guards: esc-bb6fd58432e5421087c43e77e4157d22
    @cost("tool")
    def test_pin_waits_for_authorized_resume(self):
        self.begin(spec(A))
        attempt = self.trial(self.review(self.assign("Ash", A), units=1))
        with patch.object(self.b, "reconcile", side_effect=InterruptedError):
            self.assertRaises(InterruptedError, self.i.advance, M, attempt)
        self.membership("pause")
        reopened = Integration(self.j, "atlas")
        for actor in (M, D):
            self.assertRaises(Problem, reopened.branch.reconcile, actor, "atlas")
        self.assertRaises(Problem, reopened.advance, M, attempt)
        self.assertEqual(self.b._ref("atlas"), self.j.base)
        self.assertRaises(Problem, self.q.inspect, "atlas")
        self.membership("resume")
        self.membership("hold", item=key("stop"))
        self.assertRaises(Problem, reopened.advance, M, attempt)
        self.membership("clear", item=key("stop"))
        accepted = reopened.advance(M, attempt)
        self.assertEqual(accepted, reopened.advance(M, attempt))
        self.assertEqual(len([e for e in reopened.history() if e["action"] == "advance"]), 1)
        self.assertNotEqual(self.b.head("atlas"), self.j.base)

    # guards: esc-ae319cb3d2844fb4a3414b4fd084632b
    @cost("tool")
    def test_progress_does_not_revoke_an_accepted_contribution(self):
        self.begin(spec(A))
        ash = self.assign("Ash", A)
        self.i.advance(M, self.trial(self.review(ash, units=1)))
        ash[0].status("working", "card")
        self.do("finish")
        frozen = self.i.freeze(M)
        self.i.verdict(R, frozen, True)
        self.assertEqual(self.i.ready(frozen)["members"][A]["attempt"], 1)
        ash[0].status("handoff", "card", revision=self.make(ash[0].root, units=2), base=self.j.base,
                      report=self.j.homes / "note")
        self.assertRaises(Problem, self.i.ready, frozen)

    # guards: esc-6bee7b8af9f240a387fe792905d42d95
    @cost("tool")
    def test_same_correction_on_a_newer_descendant(self):
        self.begin(spec(A))
        ash = self.assign("Ash", A)
        self.i.advance(M, self.trial(self.review(ash, units=5)))
        for room in ash[:2]:
            room.close()
        self.do("finish")
        frozen = self.i.freeze(M)
        self.make(self.j.root, pace=4)
        failed = self.trial()
        self.i.writer(WRITER, frozen, "never-sent", key("never sent"))
        self.i.reopen(D, failed)
        pair = self.assign("Ash", A, "two")
        review = self.review(pair, units=2)
        line = self.make(self.j.root, unrelated=1)
        trial = self.trial(review)
        self.assertEqual(self.i.history()[-1]["line"], line)
        self.assertRaises(Problem, self.i.advance, M, trial)
        self.i.verdict(R, trial, True)
        self.i.advance(M, trial)
        self.assertEqual(self.b.inspect("atlas")["branch"]["mainline"], line)

    # guards: esc-1a66a16058bc424c9bb4372eeb237001
    @cost("tool")
    def test_interrupted_automatic_merge_keeps_manual_edits(self):
        self.begin(spec(A))
        place = self.j.homes / "atlas-merge"
        source = self.make(self.j.homes / "Ash-W", units=1)
        jj = pair_moves.jj
        def stop(folder, command, *args, **kw):
            if command == "commit":
                raise InterruptedError
            return jj(folder, command, *args, **kw)
        def interrupt():
            with patch.object(pair_moves, "jj", side_effect=stop):
                self.assertRaises(InterruptedError, trials.merge, self.j, place, self.j.base, source)
        interrupt()
        candidate, _ = trials.merge(self.j, place, self.j.base, source)
        self.assertTrue(self.b._in(source, candidate))
        interrupt()
        note = place / "manual"
        note.write_text("preserve")
        self.assertRaises(Problem, trials.merge, self.j, place, self.j.base, source)
        self.assertEqual(note.read_text(), "preserve")

    # guards: esc-688432fff49f4839ba1f1a743cbfe0d9
    @cost("tool")
    def test_throwing_check_cannot_dirty_the_manager_workspace(self):
        self.begin(spec(A))
        place = self.j.homes / "atlas-merge"
        def crash(folder, revision):
            (folder / "scratch").write_text("left behind")
            raise RuntimeError("invented failure")
        with patch.object(self.j, "checks", {"whole": crash}):
            self.assertEqual(trials.checks(self.j, place, self.j.base, set())["result"], "unavailable")
        self.assertFalse((place / "scratch").exists())
        self.assertFalse(pair_moves.inspect(place).dirty)

    @cost("tool")
    def test_record_evidence_during_pause_without_authorizing_work(self):
        self.begin(spec(A))
        ash = self.assign("Ash", A)
        self.membership("pause")
        review = self.review(ash, units=3)
        self.assertRaises(Problem, self.trial, review)
        self.assertEqual(self.b.head("atlas"), self.j.base)
        self.membership("resume")
        self.i.advance(M, self.trial(review))
        self.do("finish")
        frozen = self.i.freeze(M)
        self.i.writer(WRITER, frozen, "unknown", key("timeout"))
        self.membership("pause")
        answer = self.i.writer(WRITER, frozen, "refused", key("writer answer"))
        self.assertEqual(self.i.history()[-1]["id"], answer)
        self.assertRaises(Problem, self.i.ready, frozen)
        self.assertRaises(Problem, self.i.freeze, M)
        self.membership("resume")
        again = self.i.freeze(M)
        self.assertNotEqual(again, frozen)
        self.assertRaises(Problem, self.i.ready, again)

    def interrupt_after_decision(self):
        self.begin(spec(A))
        ash = self.assign("Ash", A)
        trial = self.trial(self.review(ash, units=2))
        with patch.object(self.b, "reconcile", side_effect=InterruptedError):
            self.assertRaises(InterruptedError, self.i.advance, M, trial)
        self.membership("pause")
        return trial, ash

    # guards: esc-88d2aa08a4fb4e25b0df88001e143bc7
    @cost("tool")
    def test_successor_finishes_only_the_prior_recorded_move(self):
        trial, _ = self.interrupt_after_decision()
        successor = lab.agent("successor")
        self.membership("replace", replacement=campaigns.owner(successor))
        self.b.protect(successor, "atlas")
        self.j.protect(self.b.campaigns.inspect("atlas"), ("dispatch", "writer"))
        self.assertRaises(Problem, self.b.reconcile, successor, "atlas")
        self.membership("resume")
        self.assertRaises(Problem, self.i.advance, M, trial)
        original = self.i.history()[-1]
        self.assertEqual(self.i.advance(successor, trial), original["id"])
        self.assertEqual(self.b.head("atlas"), original["after"])
        self.assertEqual(self.i.history()[-1], original)

    # guards: esc-d63a560be22742f3a456c9484b6952a1
    @cost("tool")
    def test_abandonment_releases_seats_after_interrupted_pin(self):
        trial, ash = self.interrupt_after_decision()
        self.membership("resume")
        with patch.object(self.j, "checks", {}):
            self.assertRaises(Problem, self.i.advance, M, trial)
            self.membership("abandon")
            self.assertRaises(Problem, self.b.reconcile, M, "atlas")
            self.assertTrue(self.b.reconcile(D, "atlas")["moved"])
        self.assertFalse(self.q.inspect("atlas")["selectable"])
        self.assertRaises(Problem, self.trial)
        for room in ash[:2]:
            room.close()
        v = self.b.inspect("atlas")
        for item in v["outstanding"]:
            self.membership("settle", item=item)
        for team in v["retained"]:
            self.membership("release", team=team)
        self.b.retire(D, "atlas", v["branch"]["decision"], key("retire"))
        self.assertTrue(self.b.inspect("atlas")["branch"]["retired"])

    # guards: esc-2b35b225b3dd4d58ac3674ec22e4a035
    @cost("tool")
    def test_closed_followup_does_not_replace_accepted_receipt(self):
        self.begin(spec(A))
        ash = self.assign("Ash", A)
        self.i.advance(M, self.trial(self.review(ash, units=2)))
        original = self.i.history()[-1]["local"]
        later = self.make(ash[0].root, units=4)
        ash[0].status("handoff", "card", revision=later, base=self.j.base, report=self.j.homes / "note")
        self.b.keep(M, "atlas", self.b.inspect("atlas")["branch"]["decision"], later, key("outside"))
        for room in ash[:2]:
            room.close()
        self.do("finish")
        frozen = self.i.freeze(M)
        self.assertRaises(Problem, self.i.ready, frozen)
        self.i.verdict(R, frozen, True)
        ready = self.i.ready(frozen)
        self.assertEqual(ready["members"][A], original)
        self.assertEqual([e["revision"] for e in ready["exceptions"]], [later])
        self.assertFalse(self.b._in(later, ready["revision"]))
