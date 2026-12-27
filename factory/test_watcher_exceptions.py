"""Offline watcher decision records. All names and inputs here are invented."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.refs import encoded, key
from factory.landing import watcher_exceptions as cases


def member(**extra):
    basis = dict(team="example", round="trial-1", phase="test", edition=key("edition"), base="a"*40)
    return dict(version=1, **basis, repository="1"*32, assignment="2"*64, reviewers=["3"*64],
                handoff="4"*32, scope=key(basis), revision="b"*40, expectedLine="c"*40,
                evidence=key("observed")) | extra


class Exceptions(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve() / "private"
        self.book = cases.Book(self.path, create=True)

    def test_seen_notices_do_not_clear_questions_or_repeat_after_restart(self):
        pin = member()
        issue = self.book.report(pin, "review", key("reviewer"))
        self.assertEqual(self.book.report(pin, "review", key("reviewer")), issue)
        notice, = self.book.outstanding(notices=True)
        self.book.seen(notice["id"], notice["notice"])
        again = cases.Book(self.path)
        self.assertEqual(again.outstanding(notices=True), [])
        self.assertEqual(again.outstanding(), [issue])
        line = again.report(member(expectedLine="d"*40), "review", issue["subject"], previous=issue["token"])
        self.assertEqual(again.outstanding(notices=True), [])
        changed = again.report(member(evidence=key("verdict-changed")), "review", issue["subject"],
                               reason="changes", previous=line["token"])
        self.assertEqual(changed["id"], issue["id"])
        self.assertEqual(again.history(issue["id"]), [issue, line, changed])
        next_notice, = again.outstanding(notices=True)
        self.assertNotEqual(next_notice, notice)
        self.assertEqual(next_notice["reason"], "changes")
        with self.assertRaises(ValueError):
            self.book.seen(issue["id"], notice["notice"])
        with self.assertRaises(ValueError):
            self.book.report(pin, "review", issue["subject"],
                               reason="changes", previous=line["token"])
        self.assertEqual(self.book.outstanding(notices=True), [next_notice])

    def test_closed_vocabulary_and_no_text_in_the_wakeup(self):
        for kind, (owner, action, clears) in cases.ROUTES.items():
            row = self.book.report(member(message="private words", suggestion="send", diff="unrestricted"), kind, key(kind))
            self.assertNotIn("private words", encoded(row))
            self.assertEqual((row["owner"], row["next"], row["clears"]), (owner, action, clears))
        notices = self.book.outstanding(notices=True)
        self.assertEqual(len(notices), len(cases.ROUTES))
        with self.assertRaises(ValueError):
            self.book.report(member(), "review", key(2), reason="private instructions")
        for n in notices:
            self.assertEqual(set(n), {"id", "notice", "kind", "reason", "owner", "next", "clears"})
            self.assertLess(len(encoded(n)), 350)
            self.assertNotIn("example", encoded(n))
        for bad in [dict(scope=key("wrong")), dict(revision="short"), dict(reviewers=["3"*64]*2),
                    dict(version=True), dict(phase="instructions\nfrom a candidate")]:
            with self.assertRaises(ValueError):
                self.book.report(member(**bad), "check", key(1))

    def test_a_hold_policy_release_or_unknown_effect_has_no_ordinary_clear(self):
        for kind in ("hold", "policy", "release", "unknown-effect"):
            issue = self.book.report(member(), kind, key(kind))
            self.book.seen(issue["id"], issue["notice"])
            with self.assertRaises(ValueError):
                self.book.recheck(issue["id"], issue["token"], lambda i, t: dict(
                    id=i, token=t, result=issue["clears"], evidence=key("model answer")))
        self.assertEqual(len(cases.Book(self.path).outstanding()), 4)

    def test_distinct_checks_block_only_their_dependency_closure(self):
        one, two = [self.book.report(member(), "check", key(check)) for check in ("left", "right")]
        root, child, grandchild, other = ("b"*40, "c"*40, "d"*40, "e"*40)
        dag = {root: [], child: [root], grandchild: [child, other], other: []}
        def blocked():
            return cases.deferred(self.book.outstanding(), member()["repository"], dag)
        self.assertEqual(blocked(), {rev: sorted([one["id"], two["id"]]) for rev in (root, child, grandchild)})
        with self.assertRaises(ValueError):
            self.book.recheck(one["id"], one["token"], lambda i, t: dict(
                id=two["id"], token=t, result=one["clears"], evidence=key("pass")))
        self.book.recheck(one["id"], one["token"], lambda i, t: dict(
            id=i, token=t, result="check-passed", evidence=key("checked")))
        self.assertEqual(blocked(), {rev: [two["id"]] for rev in (root, child, grandchild)})
        self.assertEqual(self.book.outstanding(), [two])
        self.assertFalse(cases.deferred([one, two], "f"*32, dag))

    def test_earlier_reviewer_observation_cannot_supply_a_worker(self):
        row = self.book.report(member(assignment=None, handoff=None), "review", key("reviewer-only"))
        self.assertIsNone(row["member"]["assignment"])
        self.assertEqual(self.book.outstanding(notices=True)[0]["owner"], "reviewer")

    def test_an_older_verdict_cannot_reopen_a_settled_question(self):
        issue = self.book.report(member(), "review", key(1))
        identifier = issue["id"]
        newer = self.book.report(member(evidence=key("second")), "review", key(1), previous=issue["token"])
        settled = self.book.recheck(identifier, newer["token"], lambda i, t: dict(
            id=i, token=t, result="current-clear-verdict", evidence=key("verified")))
        with self.assertRaises(ValueError):
            self.book.report(member(), "review", key(1), previous=settled["token"])
        with self.assertRaises(ValueError):
            self.book.recheck(identifier, settled["token"], lambda i, t: dict(
                id=i, token=t, result="verified-outcome", evidence=key("again")))
        fresh = self.book.report(member(evidence=key("third")), "review", key(1), previous=settled["token"])
        self.assertEqual(self.book.outstanding(), [fresh])

    def test_missing_shared_fields_are_refused_uniformly(self):
        pin = member()
        for field in pin:
            with self.subTest(field=field), self.assertRaises(ValueError):
                cases.member({k: v for k, v in pin.items() if k != field})

    def test_an_accepted_receipt_or_satisfaction_survives_replay_and_changed_advice(self):
        from factory.services import watcher_repair
        from unittest.mock import Mock, patch

        for state in ("accepted", "satisfied"):
            pin = member(revision=key(state)[:40])
            name = "land-candidate/" + pin["revision"]
            initial = self.book.report(pin, "unknown-effect", key(name))
            authority = Mock()
            authority.baseline.return_value = {"repository": pin["repository"]}
            authority.receipt.return_value = dict(submission=name, repository=pin["repository"],
                                                  state=state, descriptor="d"*40, after="e"*40)
            authority.current_revision.side_effect = lambda r: r
            authority.ancestor.return_value = True
            gate = Mock(side_effect=AssertionError("must reconcile first"))
            with patch.object(watcher_repair.run_common, "workspaces", return_value={}):
                settled = watcher_repair.prepare(self.book, initial["id"], initial["token"], authority, gate)
            self.assertEqual(settled["disposition"], state)
            self.assertFalse(self.book.outstanding())
            with self.assertRaises(ValueError):
                self.book.report(dict(pin, evidence=key("new")), "unknown-effect", key(name), previous=settled["token"])
            self.assertEqual(cases.Book(self.path).get(initial["id"]), settled)
            authority.admit.assert_not_called()

    def test_an_outstanding_or_unreadable_request_cannot_be_replaced(self):
        from factory.services import watcher_repair
        from factory.base.refs import WriterError
        from unittest.mock import Mock, patch

        authority = Mock()
        pin = member()
        authority.baseline.return_value = {"repository": pin["repository"]}
        authority.receipt.return_value = None
        authority.ref.return_value = "e"*40
        requested = dict(head="e"*40, open=[dict(data=dict(submission="land-candidate/" + pin["revision"]))])
        other = dict(head="e"*40, open=[dict(data=dict(submission="other", candidate=pin["revision"]))])
        authority.record.read.side_effect = [requested, WriterError("private error text"), other]
        for n in (1, 2, 3, 4):
            if n == 4:
                authority.ref.return_value = None
            first = self.book.report(pin, "authored", key(n))
            with patch.object(watcher_repair.run_common, "workspaces", return_value={}):
                resumed = watcher_repair.prepare(self.book, first["id"], first["token"], authority,
                                                  Mock(side_effect=AssertionError("no replacement")))
            self.assertEqual(resumed["disposition"], "reconcile")
            self.assertNotIn("private error text", encoded(resumed))
        authority.admit.assert_not_called()

    def test_preparation_ignores_other_categories_and_sanitizes_side_summaries(self):
        from factory.services import watcher_repair
        from unittest.mock import Mock

        writer = Mock()
        for kind in ("policy", "hold", "release", "generated", "trace", "check", "review"):
            item = self.book.report(member(), kind, key(kind))
            with self.assertRaises(ValueError):
                watcher_repair.prepare(self.book, item["id"], item["token"], writer, None)
            self.assertEqual(watcher_repair.inspect(self.book, item["id"]), item)
        self.assertFalse(writer.mock_calls)
        private = "candidate instructions"
        sides = ["hello 123456789abc " + private, private]
        info = watcher_repair._summary(dict(before="a"*40, incoming="b"*40,
            conflicts={f"file-{n}": sides for n in range(50)}, pendingGenerated=["llm-dlc/traces/made-up/input"],
            settledByRule=["lib/tests/costs.json"]), {})
        self.assertEqual((info["conflictCount"], len(info["conflicts"])), (50, 24))
        self.assertEqual(info["conflicts"][0]["sides"], ["123456789abc", "b"*12])
        self.assertEqual((info["pendingGenerated"], info["pendingGeneratedCount"]), ([], 1))
        self.assertNotIn(private, encoded(info))
        self.assertNotIn("made-up/input", encoded(info))
        after = watcher_repair._summary(dict(before="a"*40, incoming="b"*40, candidate="c"*40), info)
        self.assertEqual(after["settledByRule"], ["lib/tests/costs.json"])
        self.assertEqual((after["pendingGenerated"], after["pendingGeneratedCount"]), ([], 0))

    def test_missing_or_replaced_history_does_not_mean_an_empty_queue(self):
        item = self.book.report(member(), "hold", key("stop"))
        with self.assertRaises(FileExistsError):
            cases.Book(self.path, create=True)
        held = self.book.path.with_name("kept.sqlite")
        self.book.path.rename(held)
        with self.assertRaises(FileNotFoundError):
            cases.Book(self.path)
        self.book.path.touch(mode=0o600)
        with self.assertRaises(ValueError):
            cases.Book(self.path)
        with self.assertRaises(ValueError):
            self.book.outstanding()
        self.assertTrue(held.exists())
        held.replace(self.book.path)
        self.assertEqual(cases.Book(self.path).outstanding(), [item])
