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
        self.book = cases.Book(self.path)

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
        changed = again.report(member(evidence=key("verdict-changed")), "review", issue["subject"], previous=line["token"])
        self.assertEqual(changed["id"], issue["id"])
        self.assertEqual(again.history(issue["id"]), [issue, line, changed])
        next_notice, = again.outstanding(notices=True)
        self.assertNotEqual(next_notice, notice)
        with self.assertRaises(ValueError):
            self.book.seen(issue["id"], notice["notice"])
        with self.assertRaises(ValueError):
            self.book.report(pin, "review", issue["subject"], previous=line["token"])
        self.assertEqual(self.book.outstanding(notices=True), [next_notice])

    def test_closed_vocabulary_and_no_text_in_the_wakeup(self):
        for kind, (owner, action, clears) in cases.ROUTES.items():
            row = self.book.report(member(message="private words", suggestion="send", diff="unrestricted"), kind, key(kind))
            self.assertNotIn("private words", encoded(row))
            self.assertEqual((row["owner"], row["next"], row["clears"]), (owner, action, clears))
        notices = self.book.outstanding(notices=True)
        self.assertEqual(len(notices), len(cases.ROUTES))
        for n in notices:
            self.assertEqual(set(n), {"id", "notice", "kind", "owner", "next", "clears"})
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
