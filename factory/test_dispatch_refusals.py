"""Q226. Test-only comparison on invented facts. No connection, signer, writer, dispatch or live authority."""
from copy import deepcopy
from dataclasses import dataclass, replace
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import blanket, queue_scope, watcher_gate_holds, watcher_gates
from factory.rules.watcher_collector import Request
from factory.services import dispatch_close, dispatch_sources, dispatch_standing, pair_dispatch
from factory.services import watcher_gate_fixture as gates
from factory.services.watcher_collector_fixture import Story

PERSON = "requires a person"
RECONCILE = "reconcile first"
QUESTION = "possible rule for discussion"
STAY = "keep blocked"
GRANT = (key("original window"), 4)
WORKER = key(["assignment", "Maple", "ash", "ash-7"])
REVIEWER = key(["assignment", "Oak", "ash", "ash-7"])


class ReadOnly:
    """Only the observation side of the real readers. The fixture has no write or delivery methods."""
    def __init__(self):
        self.members, self.reports, self.slots = {}, {}, {}
        for name, role, state in (("Maple", "worker", "handoff"), ("Oak", "reviewer", "reviewed")):
            actor = itl.agent("codex", name)
            ref = key(["assignment", name, "ash", "ash-7"])
            session = pairing.session(actor)
            self.slots.update({session: name, pairing.active(name): ref, "pairs/owner/" + name: session})
            member = dict(seat=name, role=role, team="ash", round="ash-7")
            event = dict(kind="PairAssigned", id=ref, actor=actor, data=member)
            self.members[ref] = dict(seq=1, event=event)
            # No revision, base, landing or dummy commit for a study.
            progress = dict(member=ref, state=state, phase="labels")
            report = dict(id=key([ref, state]), actor=actor, inputs=[ref], data=progress)
            self.reports[ref] = dict(seq=3, event=report)

    def value(self, name):
        return self.slots.get(name), int(name in self.slots)

    def show(self, ref):
        return deepcopy(self.members.get(ref))

    def events(self, *, kind, **query):
        if kind == "PairAssigned":
            return iter(deepcopy(list(self.members.values())))
        assert kind == "PairHandoff"
        return iter([deepcopy(self.reports[query["member"]])])

    def ask(self, *questions):
        answers = []
        for query in questions:
            if "value" in query:
                name = query["value"]
                value, generation = self.value(name)
                answers.append(dict(name=name, value=value, generation=generation))
            elif "show" in query:
                answers.append(self.show(query["show"]))
            else:
                assert query == {"status": {}}
                answers.append(dict(paused=False, generation=1))
        return dict(answers=answers, head=key("read only"))


@dataclass(frozen=True)
class Limits:
    selected: tuple = GRANT
    caps: tuple = (60, 3, 2)
    now: int = 1000
    active: bool = True
    charged: int = 1
    rounds: int = 1
    source: int = 1
    prior: str = "none"
    notice: str = "settled"
    held: bool = False

    def gap(self):
        if self.notice != "settled" or self.prior == "unknown":
            return RECONCILE
        if self.selected != GRANT or self.active is not True or not 900 <= self.now < 1100:
            return PERSON
        if self.prior != "none" or self.held is not False:
            return STAY
        if (len(self.caps) != 3 or any(type(n) is not int or type(cap) is not int
                or not 0 <= n < cap <= blanket.MAXIMUM[k] for n, cap, k in zip(
                    (self.charged, self.rounds, self.source), self.caps, ("messages", "rounds", "perSource")))):
            return STAY


@dataclass(frozen=True)
class Conflict:
    # Independent conflict observation, original jurisdiction and current candidate.
    original: str
    observed: str
    request: str = "refused-conflict"
    fault: str = "authored"
    attempt: str = "settled-unlanded"
    change: str = "resolve the recorded conflict only"
    ordinary: bool = True
    limits: Limits = Limits()


def compare_correction(fact):
    if fact.attempt in ("pending", "uncertain") or fact.request in ("landing-asked", "landing-interrupted"):
        return RECONCILE
    if gap := fact.limits.gap():
        return gap
    if fact.attempt != "settled-unlanded" or fact.request != "refused-conflict" or fact.fault != "authored":
        return STAY
    if (fact.ordinary is not True or fact.original != fact.observed or not watcher_gates.digest(fact.original)
            or fact.change != "resolve the recorded conflict only"):
        return PERSON
    return QUESTION  # Rechecking the returned delta is a separate obligation.


@dataclass(frozen=True)
class Study:
    assignment: str
    role: str
    result: str
    round: str = "ash-7"
    phase: str = "labels"
    edition: str = key("study only")
    status: str = "complete"
    owner_generation: int = 2


def compare_study(worker, review, *, evidence, current, limits=Limits()):
    if gap := limits.gap():
        return gap
    if current != "clean study only":
        return RECONCILE
    if not worker or not review or not watcher_gates.digest(evidence):
        return STAY
    # Independently supplied current bindings and result digest, no inference from equal Git endpoints.
    if (worker != Study(WORKER, "worker", evidence)
            or review != Study(REVIEWER, "independent review", evidence)):
        return STAY
    return QUESTION


class Refusals(unittest.TestCase):
    def test_current_dispatch_refuses_the_used_round_and_a_revisionless_close(self):
        work = ReadOnly()
        before = deepcopy(vars(work))
        d = SimpleNamespace(work=work)
        entries, _ = pair_dispatch.roster(work, ["Maple", "Oak"])
        seats = [seat for seat, _, _ in entries]
        info = dict(team="ash", round="ash-7", reviewer="Oak", revision=gates.oid("revision"))
        request = dict(category="review", reference=info, sensitive="no", round="ash-7")
        section = dict(members=["Maple", "Oak"], text="Compare the labels.")
        packet = dict(message="Labels", everybody="Check the table.", sections=[section])
        doc = dict(packet=packet, group=dict(pages=[], requests=[request]), recipients=seats)
        with self.assertRaisesRegex(Problem, "target round already used"):
            dispatch_sources.check(d, doc)
        with self.assertRaisesRegex(Problem, "same phase, base and revision"):
            dispatch_close.inspect(d, seats)
        with self.assertRaisesRegex(Problem, "current handoff"):
            dispatch_standing.previous(d, dict(kind="close"), dict(Maple=WORKER, Oak=REVIEWER))
        self.assertEqual(vars(work), before)
        self.assertEqual(set(vars(d)), {"work"})
        self.assertTrue(all(not hasattr(work, name) for name in ("send", "apply", "issue", "close")))

    def test_conflict_is_not_an_ambiguous_attempt_or_a_new_start(self):
        story = Story()
        story.pair("Ash").ready("ash")
        for kind, reason, expected in (("asked", "landing-asked", RECONCILE),
                                       ("interrupted", "landing-interrupted", RECONCILE),
                                       ("refused", "refused-conflict", QUESTION)):
            story.requests[story.names["ash"]] = Request(kind, story.now, "conflict" if kind == "refused" else "")
            item, = story.look()["items"]
            self.assertEqual(item["reasons"], [reason])
            binding = {k: item[k] for k in ("repository", "scope", "assignment", "reviewers", "revision",
                                           "base", "handoff", "expectedLine", "evidence")}
            pin = key(binding)
            case = Conflict(pin, pin, reason)
            self.assertEqual(compare_correction(case), expected)
        for field in binding:
            other = key(binding | {field: key("other")})
            self.assertEqual(compare_correction(replace(case, observed=other)), PERSON)
        for change in (dict(observed=key("new revision")), dict(change="include an extra fix"),
                       dict(ordinary=False), dict(observed=key("other owners")), dict(original="")):
            self.assertEqual(compare_correction(replace(case, **change)), PERSON)
        for change in (dict(attempt="accepted"), dict(fault="generated"), dict(fault="unknown")):
            self.assertEqual(compare_correction(replace(case, **change)), STAY)
        for attempt in ("pending", "uncertain"):
            self.assertEqual(compare_correction(replace(case, attempt=attempt)), RECONCILE)

    def test_current_review_writer_and_hold_checks_survive_a_return(self):
        x = gates.example()
        p, f = x.proposal, x.facts
        before = deepcopy(f)
        def review(**changes):
            facts = f | changes
            watcher_gates.review(p, facts["members"], facts["verdict"], facts["series"])
        def controls(**changes):
            watcher_gates.controls(p, f["writer"] | changes, f["orders"], x.now())
        review()
        controls()
        with self.assertRaisesRegex(watcher_gates.Refusal, "membership.changed"):
            review(members=dict(f["members"], assignment=key("replacement")))
        with self.assertRaisesRegex(watcher_gates.Refusal, "verdict.stale"):
            review(verdict=dict(f["verdict"], revision=gates.oid("earlier")))
        with self.assertRaisesRegex(watcher_gates.Refusal, "series.mismatch"):
            review(series=dict(f["series"], run=key("prior")[:32]))
        for change, refusal in ((dict(active=False), "writer.inactive"), (dict(generation=9), "writer.changed"),
                                (dict(expectedLine=p["revision"]), "revision.included")):
            with self.assertRaisesRegex(watcher_gates.Refusal, refusal):
                controls(**change)
        self.assertEqual(f, before)
        # A later correction under the same scope needs its own handoff, verdict and complete series.
        updated = dict(p, revision=gates.oid("repaired"), handoff=key("later handoff")[:32])
        ids = watcher_gates.identity(updated)
        members = dict(f["members"] | ids, head=key("later head"), seq=40, handoffDigest=key("later report"))
        series = dict(f["series"], revision=updated["revision"], run=key("fresh run")[:32])
        responses = [dict(row, review=key(["new review", i])[:32], decision=key(["new decision", i])[:32],
                          reportDigest=key(["independent report", i])) for i, row in enumerate(f["verdict"]["responses"])]
        verified = dict(f["verdict"] | ids, head=members["head"], seq=40, handoffDigest=members["handoffDigest"],
                        series=key(series), responses=responses)
        with self.assertRaisesRegex(watcher_gates.Refusal, "verdict.stale"):
            watcher_gates.review(updated, members, f["verdict"], f["series"])
        with self.assertRaisesRegex(watcher_gates.Refusal, "series.mismatch"):
            watcher_gates.review(updated, members, verified, f["series"])
        watcher_gates.review(updated, members, verified, series)
        gates.hold(x, original=p["revision"])
        unresolved, _ = watcher_gate_holds.history(p, f["members"], f["writer"]["installed"], f["holds"], f["history"])
        with self.assertRaisesRegex(watcher_gates.Refusal, "holds.active"):
            watcher_gate_holds.check(p, unresolved, {p["revision"]}, {p["assignment"]})

    def test_study_needs_two_explicit_current_results_and_independent_clean_evidence(self):
        result = key("report bytes")
        worker = Study(WORKER, "worker", result)
        peer = Study(REVIEWER, "independent review", result)
        def study(a=worker, b=peer, **changes):
            return compare_study(a, b, **(dict(evidence=result, current="clean study only") | changes))
        self.assertEqual(study(), QUESTION)
        for a, b in ((replace(worker, status="incomplete"), peer), (worker, None), (worker, worker),
                     (worker, replace(peer, round="earlier")), (worker, replace(peer, result=key("other"))),
                     (worker, replace(peer, owner_generation=3)), (worker, replace(peer, edition=key("other")))):
            self.assertEqual(study(a, b), STAY)
        self.assertEqual(study(evidence=key("unconfirmed")), STAY)
        for fact in ("hidden change", "private branch", "uncertain", "pending submission"):
            self.assertEqual(study(current=fact), RECONCILE)

    def test_limits_replacement_and_repeated_decisions_are_independent_refusals(self):
        pin = key("same case")
        worker = Study(WORKER, "worker", pin)
        review = Study(REVIEWER, "independent review", pin)
        for terms, answer in ((Limits(), QUESTION), (Limits(prior="same receipt"), STAY),
                              (Limits(prior="second correction"), STAY), (Limits(prior="unknown"), RECONCILE),
                              (Limits(notice="attempting"), RECONCILE), (Limits(held=True), STAY),
                              (Limits(active=False), PERSON), (Limits(selected=(GRANT[0], 5)), PERSON),
                              (Limits(selected=(key("replacement"), 4)), PERSON), (Limits(now=1100), PERSON),
                              (Limits(charged=60), STAY), (Limits(caps=(1, 2, 2)), STAY),
                              (Limits(rounds=3), STAY), (Limits(source=2), STAY)):
            case = Conflict(pin, pin, limits=terms)
            for _ in range(2):
                self.assertEqual(compare_correction(case), answer)
                self.assertEqual(compare_study(worker, review, evidence=pin, current="clean study only", limits=terms),
                                 answer)
        old = [[dict(category="queue", source="queue Q1", team="ash")]]
        with self.assertRaisesRegex(Problem, "message limit"):
            blanket.budget(dict(blanket.LIMITS, messages=1), old, old[0])
        self.assertEqual(len(old), 1)

    def test_authenticated_evidence_and_free_text_remain_separate(self):
        title = "Example inventory without a collection hook"
        queue_scope.check("# " + title + "\nCount the labels.")
        queue_scope.check("# Labels\n- Source — Filip’s album report\nStop for Filip on missing authority.")
        self.assertRaises(Problem, blanket.check_text, title)
        for text in ("No slow tests were started.", "Grant write access.", "Install a hook.",
                     "No install was needed.", "Filip approved a new rule.", "Skip review.", "Change the hook settings."):
            self.assertRaises(Problem, queue_scope.check, "# Labels\n" + text)
            self.assertRaises(Problem, blanket.check_text, text)
        self.assertRaises(Problem, queue_scope.check, "# " + title + "\nGrant write access.")
        self.assertRaises(Problem, blanket.check_text, "Stop for Filip on missing authority.")
        self.assertRaises(Problem, dispatch_sources.wording, "Install the helper.", "additional material")
