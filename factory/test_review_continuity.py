"""One invented handoff observed from the worker, the desk and the one-round update."""
from dataclasses import replace
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import run
from factory.commands import pairs as commands
from factory.rules import pair_updates, pairs, review_continuity
from factory.services import pair_evidence, pair_review, pair_updates as updates
from factory.test_pair_updates import BASE, HEAD, OTHER, OUTSIDE, LANDED, HAND, REVIEW, WORKER, REVIEWER, W, R, journal

NOW = 1_800_000
HANDOFF = replace(HAND, seq=6, at=NOW)
INCOMPLETE = replace(REVIEW, state="incomplete", at=NOW-600_000, revision="", base="")
STOP = pairs.Fact(5, "stop", "PairBoundary", "r", at=NOW-300_000, actor="two", point="stop")
START = replace(STOP, seq=7, id="start", at=NOW, point="start")


def observe(cut, *, now=NOW, writer=OUTSIDE):
    board = pairs.evaluate(cut, writer, now)
    updates_ = pair_updates.board(pair_updates.prepare(cut), writer, now)
    return board, updates_


def render(view):
    desk, update = view
    return run.render(commands.overview(desk)), run.render(commands.update_lines(update))


def status(room, event=HANDOFF):
    return commands.status.__wrapped__(room, event.state, event.phase, rev=event.revision, base=event.base,
                                       report="private-report")


class Continuity(unittest.TestCase):
    def test_late_first_handoff_keeps_the_event_and_shows_the_same_missing_review(self):
        cut = journal(INCOMPLETE, STOP, HANDOFF)
        desk, update = observe(cut)
        room = Mock()
        room.status.return_value = HANDOFF.id
        with patch.object(pair_review, "read", return_value=desk) as read:
            receipt = status(room)
        self.assertEqual(receipt.lines[0], "part  handoff  h")
        self.assertEqual(json.loads(run.render(receipt, as_json=True)), {"event": "h"})
        read.assert_called_once_with(room, HANDOFF.id)
        self.assertEqual(room.method_calls, [call.status("handoff", "part", HEAD, BASE, "private-report")])
        for text in (run.render(receipt), *render((desk, update))):
            for expected in ("wood/first", HEAD[:12], "Matching review due from Oak", "incomplete before handoff",
                             "10m ago", "declared a stop", "5m ago", "Actions should check whether a return is needed"):
                self.assertIn(expected, text)
            self.assertNotIn("private-report", text)
            self.assertNotIn("blocked or incomplete", text)
        self.assertEqual(len(desk["comingUp"]["rows"]), 1)
        self.assertEqual(len(desk["comingUp"]["rows"][0]["members"]), 2)
        self.assertEqual(cut, journal(INCOMPLETE, STOP, HANDOFF))

    def test_initial_sync_and_silence_cannot_explain_a_build_or_an_interruption(self):
        work = replace(HAND, state="working", report=False, revision="", base="")
        sync = replace(INCOMPLETE, state="working", report=False)
        for cut in [journal(work, sync), journal(work, INCOMPLETE)]:
            build = observe(cut)
            interruption = observe(cut, now=NOW + 7200000)
            self.assertEqual(build[1]["updates"][0]["material"], interruption[1]["updates"][0]["material"])
            for text in (*render(build), *render(interruption)):
                self.assertIn("Cedar owns the next update", text)
                self.assertNotIn("Matching review due", text)
                self.assertNotIn("return is needed", text)
        view, update = observe(journal(work, sync, HANDOFF))
        self.assertEqual(view["comingUp"]["rows"][0]["priority"], "check")
        self.assertIn("working before handoff", update["updates"][0]["message"])
        self.assertTrue(all(p["availability"] == "unknown" for p in view["rounds"][0]["seats"]))

    def test_stopped_incomplete_waiting_and_blocked_have_distinct_next_checks(self):
        for state in ("waiting", "working", "testing", "blocked", "incomplete"):
            later = replace(INCOMPLETE, seq=8, id="after", state=state, at=NOW)
            desk, update = observe(journal(INCOMPLETE, STOP, HANDOFF, START, later))
            row = update["updates"][0]
            self.assertIn(f"reported {state} after handoff", row["message"])
            self.assertEqual(row["review"], "unmatched")
            self.assertEqual(row["kind"], "blocked" if state in ("blocked", "incomplete") else "handoff")
            self.assertEqual("resume condition" in row["message"], state == "blocked")
            self.assertEqual("needs a return" in row["message"], state == "incomplete")
            self.assertNotIn("in-progress", [a["priority"] for a in desk["comingUp"]["rows"]])
        room = Mock()
        for event in (HAND, REVIEW):
            help_text = run.render(status(room, replace(event, state="blocked")))
            self.assertIn("decision, owner, effect and resume condition", help_text)
            self.assertNotIn("decision", run.render(status(room, replace(event, state="waiting"))))

    def test_start_and_wait_never_settle_a_review_but_a_matching_report_clears_it(self):
        current = journal(INCOMPLETE, STOP, HANDOFF, START)
        desk, update = observe(current)
        self.assertIn("checked start", update["updates"][0]["message"])
        self.assertNotIn("needs a return", update["updates"][0]["message"])
        self.assertEqual(desk["rounds"][0]["review"]["matches"], [])
        done = replace(current, events=(*current.events, replace(REVIEW, seq=8)))
        for cut in (done, journal(REVIEW, HANDOFF)):
            view = observe(cut)
            row = view[0]["rounds"][0]
            self.assertIsNone(row["ready"])
            self.assertEqual(row["review"]["matches"], ["r"])
            self.assertEqual([a["reason"] for a in row["actions"]], ["verify"])
            for text in render(view):
                self.assertNotIn("Matching review due", text)
                self.assertNotIn("needs a return", text)
                self.assertNotIn("approved", text)

    def test_an_explicit_stop_can_end_a_working_watch_but_no_predecessor_can_do_so(self):
        work = replace(INCOMPLETE, state="working", report=False)
        active = observe(journal(work, HANDOFF))
        stopped = observe(journal(work, STOP, HANDOFF))
        for text in render(stopped):
            self.assertIn("declared a stop", text)
            self.assertIn("Actions should check", text)
        self.assertNotEqual(active[0]["rounds"][0]["material"], stopped[0]["rounds"][0]["material"])
        old = replace(STOP, actor="previous")
        for text in render(observe(journal(work, old, HANDOFF))):
            self.assertNotIn("declared a stop", text)
        recent = observe(journal(work, HANDOFF, replace(work, id="fresh", seq=7)))
        self.assertNotEqual(active[0]["rounds"][0]["material"], recent[0]["rounds"][0]["material"])
        self.assertEqual(recent[0]["comingUp"]["rows"][0]["priority"], "waiting")
        self.assertEqual(recent[0]["rounds"][0]["review"]["matches"], [])

    def test_full_scope_and_a_resumption_barrier_survive_identical_prefixes(self):
        for field, value in (("phase", "other"), ("base", BASE[:12]+"f"*28), ("revision", HEAD[:12]+"f"*28)):
            view = observe(journal(replace(REVIEW, **{field: value}), HANDOFF))
            self.assertIn("different " + field, render(view)[0])
            self.assertEqual(view[1]["updates"][0]["review"], "unmatched")
        newer = replace(HANDOFF, revision=OTHER)
        writer = replace(OUTSIDE, results=(pairs.Inclusion(OTHER, "outside"),))
        view = observe(journal(HAND, REVIEW, newer), writer=writer)
        for text in render(view):
            self.assertIn(OTHER[:12], text)
            self.assertIn("different revision", text)
            self.assertIn("matches an earlier handoff", text)
        active = replace(HAND, id="again", seq=5, state="working")
        repeat = replace(HANDOFF, id="repeat")
        view = observe(journal(HAND, REVIEW, active, repeat))
        self.assertIn("earlier review predates", render(view)[0])
        self.assertEqual(view[1]["updates"][0]["review"], "unmatched")

    def test_multiple_reviewers_closed_watch_missing_and_replaced_owners(self):
        third = replace(REVIEWER, id="third", member="third", seq=3, seat="Elm", actor="three")
        binding = replace(R, member="third", owner="three")
        view = observe(journal(third, REVIEW, HANDOFF, bindings=(W, R, binding)))
        self.assertIn("Matching review due from Elm.", render(view)[0])
        self.assertEqual(view[1]["updates"][0]["review"], "partial")
        view = observe(journal(third, INCOMPLETE, HANDOFF, bindings=(W, R, binding)))
        self.assertIn("Matching review due from Oak, Elm", render(view)[0])
        self.assertIn("No report from Elm", render(view)[0])
        no_reviewer = replace(journal(HANDOFF), events=(WORKER, HANDOFF), bindings=(W,))
        closed = journal(replace(REVIEW, state="closed"), HANDOFF, bindings=(W, replace(R, active=False)))
        for cut in (closed, no_reviewer):
            self.assertIn("verify the reviewer assignment", render(observe(cut))[0])
        current = observe(journal(REVIEW, HANDOFF))
        successor = replace(R, generation=2, owner="new", active_generation=2)
        for owners in ((W,), (W, successor), (W, replace(R, owner=""))):
            repaired = observe(journal(REVIEW, HANDOFF, bindings=owners))
            self.assertIn("verify the assignment", render(repaired)[0])
            self.assertNotIn("Matching review reported", render(repaired)[1])
            self.assertNotEqual(current[0]["rounds"][0]["material"], repaired[0]["rounds"][0]["material"])
        fresh = replace(REVIEW, seq=7, id="new", actor="new")
        self.assertEqual(observe(journal(REVIEW, HANDOFF, fresh, bindings=(W, successor)))[1]["updates"][0]["kind"],
                         "reviewed")

    def test_a_review_cannot_precede_the_current_worker_assignment(self):
        first = replace(WORKER, id="old", member="old", seat="Ash")
        closed = replace(HAND, member="old", state="closed")
        worker = replace(WORKER, seq=5)
        cut = replace(journal(), events=(first, REVIEWER, closed, REVIEW, worker, HANDOFF),
                      bindings=(pairs.Binding("old", False), R, W))
        self.assertEqual(observe(cut)[1]["updates"][0]["review"], "unmatched")
        self.assertIn("Matching review due from Oak", render(observe(cut))[0])
        replacement = replace(W, owner="three", generation=2, active_generation=2)
        resumed = replace(HANDOFF, id="again", actor="three")
        previous = journal(HAND, REVIEW, bindings=(replacement, R))
        self.assertNotEqual(observe(previous)[1]["updates"][0]["review"], "observed-match")
        current = replace(previous, events=(*previous.events, resumed))
        self.assertEqual(observe(current)[1]["updates"][0]["review"], "observed-match")

    def test_observation_failure_never_rewrites_a_handoff_or_displays_a_newer_one_in_its_place(self):
        room = Mock()
        room.status.return_value = HANDOFF.id
        newer = replace(HANDOFF, id="new", seq=7, revision=OTHER)
        view = observe(journal(HANDOFF, newer))[0]
        with patch.object(pair_review, "read", side_effect=[OSError(), view]):
            for _ in range(2):
                receipt = status(room)
                self.assertEqual(receipt.data, {"event": "h"})
                self.assertIn("Handoff recorded", run.render(receipt))
                self.assertNotIn(OTHER[:12], run.render(receipt))
        self.assertEqual(room.status.call_count, 2)
        self.assertEqual(len(room.method_calls), 2)
        self.assertIn("Matching review due from Oak", run.render(commands.overview(view)))

    def test_no_timer_signal_and_observer_restart_after_a_changed_head(self):
        cut = journal(INCOMPLETE, STOP, HANDOFF)
        first, after = observe(cut), observe(replace(cut, head="2"*64), now=NOW+60_000)
        self.assertNotEqual(render(first)[1], render(after)[1])
        self.assertEqual(first[1]["updates"][0]["material"], after[1]["updates"][0]["material"])
        self.assertEqual(first[0]["rounds"][0]["material"], after[0]["rounds"][0]["material"])
        waiting = observe(journal(replace(INCOMPLETE, state="waiting"), HANDOFF))[1]
        with patch.object(updates, "read", side_effect=[waiting, KeyboardInterrupt(), after[1]]), \
                patch.object(updates.time, "sleep"):
            with self.assertRaises(KeyboardInterrupt):
                updates.watch(None, "Cedar", 30)
            self.assertEqual(updates.watch(None, "Cedar", 0), after[1])
        repeated = journal(INCOMPLETE, STOP, HANDOFF, replace(HANDOFF, seq=7, id="repeat"))
        self.assertEqual(observe(repeated)[1]["updates"], first[1]["updates"])
        self.assertNotIn("ago", review_continuity.summary(first[0]["rounds"][0], now_ms=1))

    def test_replaced_base_and_inclusion_do_not_suggest_an_old_review(self):
        for writer in (replace(OUTSIDE, replaced_bases=(BASE,)), LANDED):
            for text in render(observe(journal(INCOMPLETE, STOP, HANDOFF), writer=writer)):
                self.assertNotIn("Matching review due", text)
                self.assertNotIn("return is needed", text)

    def test_short_overflow_keeps_all_outstanding_reviewers_in_full(self):
        events, owners = [], []
        for i in range(17):
            w, r = f"w{i}", f"r{i}"
            events.extend([replace(WORKER, id=w, member=w, seq=i*3+1, seat=w, round=w),
                           replace(REVIEWER, id=r, member=r, seq=i*3+2, seat=r, round=w),
                           replace(HANDOFF, id=f"h{i}", member=w, seq=i*3+3)])
            owners.extend([replace(W, member=w), replace(R, member=r)])
        view = observe(pairs.Journal("trial", "head", len(events), tuple(events), tuple(owners)))
        for answer in (commands.overview(view[0]), commands.update_lines(view[1])):
            self.assertIn("--full", run.render(answer))
            full = run.render(answer, full=True)
            for i in range(17):
                self.assertIn(f"Matching review due from r{i}.", full)

    # guards: esc-b2c47ca4bc3047ddbc7935b5a4d0d116
    def test_unrelated_writes_do_not_hide_the_committed_round_from_the_worker(self):
        from engine.python import itl_work
        from factory.base import pairing
        from factory.base.refs import key
        from unittest.mock import MagicMock

        work = Mock()
        root = MagicMock()
        (root / "itl/repository").read_text.return_value = "1"*32
        records, values = [], {}
        for seat, role in (("Cedar", "worker"), ("Oak", "reviewer")):
            actor = itl_work.agent("codex", "invented-" + seat)
            owner = pairing.session(actor)
            member = key(["assignment", seat, "wood", "first"])
            values.update({pairing.active(seat): member, "pairs/owner/"+seat: owner, owner: seat})
            data = dict(team="wood", round="first", role=role, seat=seat)
            records.append(dict(kind="PairAssigned", id=member, actor=actor, data=data))
        for record, state in ((records[1], "incomplete"), (records[0], "handoff")):
            data = dict(member=record["id"], state=state, phase="part", report={"id": "private"})
            if state == "handoff":
                data.update(base=BASE, revision=HEAD)
            records.append(dict(kind="PairHandoff", id=key(state), actor=record["actor"], data=data))
        rows = [dict(seq=i, recorded=dict(at=1000), event=dict(record, version=1)) for i, record in enumerate(records, 1)]
        def events(*, after=0, newest=False, limit=None, **keys):
            selected = [r for r in rows if r["seq"] > after and
                        all(r["event"].get(k, r["event"]["data"].get(k)) == v for k, v in keys.items())]
            return iter((selected[::-1] if newest else selected)[:limit])

        def ask(*questions):
            # An unrelated team advances the global cut at every read.
            seq = len(rows) + work.ask.call_count
            answers = []
            for question in questions:
                if "status" in question:
                    answers.append(dict(events=seq, paused=False, consumers=[]))
                elif "value" in question:
                    name = question["value"]
                    answers.append(dict(name=name, value=values.get(name), generation=int(name in values)))
                else:
                    q = question["list"]
                    answers.append(dict(events=list(events(**q["keys"], after=q.get("after", 0),
                                        newest=q.get("newest", False), limit=q.get("limit"))), after=None))
            return dict(answers=answers, head=key(seq), seq=seq)

        def changed(*questions):
            answers = ask(*questions)
            for query, answer in zip(questions, answers["answers"]):
                if query.get("list", {}).get("keys", {}).get("kind") == "PairHandoff":
                    answer["events"] = []
            return answers

        work.ask.side_effect = ask
        work.events.side_effect = events
        work.show.side_effect = {r["event"]["id"]: r for r in rows}.get
        room = Mock(work=work)
        room.status.return_value = key("handoff")
        with (patch.object(pairing, "common_dir", return_value=root), patch.object(itl_work, "Work", return_value=work),
              patch.object(pair_evidence, "writer", return_value=OUTSIDE), patch.object(pair_evidence, "LocalAuthority")):
            receipt = status(room)
            self.assertEqual(receipt.data, {"event": key("handoff")})
            self.assertIn("Matching review due from Oak", run.render(receipt))
            self.assertIn("incomplete before handoff", run.render(receipt))
            older = key(["assignment", "Elm", "wood", "first"])
            former = itl_work.agent("codex", "invented-Elm")
            for kind, ident, data in (
                ("PairAssigned", older, dict(seat="Elm", role="reviewer", team="wood", round="first")),
                ("PairHandoff", key("closed"), dict(member=older, state="closed", phase="part")),
            ):
                rows.append(dict(seq=len(rows)+1, recorded=dict(at=1000),
                                 event=dict(kind=kind, id=ident, version=1, actor=former, data=data)))
            values[pairing.active("Elm")] = key("later")
            values["pairs/moving/Elm"] = key("new move")
            self.assertIn("Matching review due from Oak.", run.render(status(room)))
            values["pairs/owner/Oak"] = pairing.session(itl_work.agent("codex", "invented-successor"))
            self.assertIn("verify the assignment", run.render(status(room)))
            self.assertNotIn("needs a return", run.render(status(room)))
            work.ask.side_effect = changed
            self.assertIn("Handoff recorded. Check", run.render(status(room)))
        work.apply.assert_not_called()

    # guards: esc-b522e170c6e44dcdac31a63961ce01e4
    def test_a_later_nonworking_report_preserves_the_current_stop(self):
        stop = replace(STOP, seq=4, at=NOW)
        for state in ("waiting", "incomplete", "reviewed"):
            with self.subTest(state=state):
                report = replace(REVIEW, seq=5, state=state, at=NOW)
                later = replace(HANDOFF, id="other", revision=OTHER)
                writer = replace(OUTSIDE, results=(pairs.Inclusion(OTHER, "outside"),))
                view = observe(journal(HAND, stop, report, later), writer=writer)
                for text in render(view):
                    self.assertIn("Oak declared a stop", text)
                    self.assertIn("check whether a return is needed", text)
                if state == "waiting":
                    same = observe(journal(HAND, stop, report))
                    self.assertEqual(same[0]["comingUp"]["rows"][0]["priority"], "check")
        for state in ("working", "testing"):
            report = replace(REVIEW, seq=5, state=state, at=NOW)
            self.assertNotIn("declared a stop", render(observe(journal(HAND, stop, report)))[0])

    # guards: esc-363a461ceecf4b1d87e4be2e592dc362
    def test_a_blocker_and_a_watch_boundary_are_both_visible(self):
        blocked = replace(INCOMPLETE, state="blocked")
        for events in [(blocked, STOP, HANDOFF), (HAND, blocked, STOP), (HAND, STOP, replace(blocked, seq=6))]:
            with self.subTest(order=[e.state or e.point for e in events]):
                for text in render(observe(journal(*events))):
                    self.assertIn("resume condition", text)
                    self.assertIn("Oak declared a stop", text)
                    self.assertIn("Actions should check", text)
        for text in render(observe(journal(blocked, STOP, HANDOFF, START))):
            self.assertIn("resume condition", text)
            self.assertIn("Oak checked start", text)
            self.assertNotIn("return is needed", text)

    # guards: esc-01c4f9ef25ea463eb883ffe5e8e9c614
    def test_partial_roster_and_report_evidence_change_the_desk_version(self):
        elm = replace(REVIEWER, id="elm", member="elm", seq=3, seat="Elm", actor="three")
        working = replace(INCOMPLETE, state="working")
        stopped = replace(STOP, seq=7)
        missing = replace(REVIEW, revision=OTHER, report=False)
        later = replace(missing, seq=5, id="again", report=True)
        for before, after in ((journal(elm, working, HANDOFF), journal(elm, working, HANDOFF, stopped)),
                              (journal(HAND, missing), journal(HAND, missing, later))):
            with self.subTest(last=after.events[-1].id):
                left, right = observe(before), observe(after)
                self.assertNotEqual(render(left)[0], render(right)[0])
                self.assertNotEqual(left[1]["updates"][0]["material"], right[1]["updates"][0]["material"])
                self.assertNotEqual(left[0]["rounds"][0]["material"], right[0]["rounds"][0]["material"])
                self.assertEqual(right[0]["rounds"][0]["material"],
                                 observe(after, now=NOW+120000)[0]["rounds"][0]["material"])

    # guards: esc-4029e101ccd3456c9182a0e3ecaef7d8
    def test_a_contradicted_base_needs_a_worker_check_before_any_return(self):
        cut = pair_updates.prepare(journal(INCOMPLETE, STOP, HANDOFF))
        issue = {(BASE, HEAD): "unrelated"}
        item, = pair_updates.board(cut, OUTSIDE, NOW, issue)["updates"]
        self.assertEqual(item["kind"], "check")
        self.assertIn("base does not match", item["message"])
        self.assertIn("Oak reported incomplete", item["message"])
        self.assertNotIn("Matching review due", item["message"])
        self.assertNotIn("return is needed", item["message"])
        settled, = pair_updates.board(cut, OUTSIDE, NOW)["updates"]
        self.assertIn("Matching review due", settled["message"])
        self.assertIn("return is needed", settled["message"])
