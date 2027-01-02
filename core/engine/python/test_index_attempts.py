"""Reconcile invented launcher evidence with exact S2 cuts without emitting any event."""
from contextlib import closing
from dataclasses import replace
import json
import sqlite3
import unittest
from unittest.mock import patch

from itl_attempts import AttemptLink, compare_attempts
from itl_events import Events
from itl_lineage import read_thread
from itl_session_index import family, refresh
from itl_turns import identity, row
from session_index_growth import history, root_of
from session_index_trial import COMMIT


def lines(*rows):
    return b"".join(json.dumps(r).encode() + b"\n" for r in rows)


def event(position, kind, **fields):
    return row("codex", "private-attempt", position, kind, **fields)


START = event(0, "TurnReserved", turn="private-turn", session="private-session", number=1, observes=[])
LAUNCH = event(1, "TurnLaunched")
END = event(2, "TurnSettled", basis="client", outcome="answered")
DATA = lines(START, LAUNCH, END)
NATIVE = history(2)
ROOT = root_of(NATIVE)
MEMBERS = family((ROOT, NATIVE))
LINK = AttemptLink(identity(START["source"], START["key"]), ROOT.thread, ROOT.stream, ROOT.cut)


def clean(rows, **kwargs):
    with closing(sqlite3.connect(":memory:")) as fresh:
        return refresh(fresh, rows, [COMMIT], **kwargs)


class IndexedAttempts(unittest.TestCase):
    def test_first_last_twice_and_never_have_zero_actions_and_match_rebuilds(self):
        with patch.object(Events, "emit") as emit, patch.object(Events, "emit_many") as many:
            for name, steps in (
                ("first", [((), DATA), (MEMBERS, DATA)]),
                ("last", [(MEMBERS, b""), (MEMBERS, DATA)]),
                ("twice", [(MEMBERS, DATA), (MEMBERS, DATA), (MEMBERS, lines(START, LAUNCH, END, END))]),
                ("never", [(MEMBERS, b"")]),
            ):
                with self.subTest(name=name), closing(sqlite3.connect(":memory:")) as db:
                    for members, data in steps:
                        args = dict(launcher=data, bindings=(LINK, LINK))
                        current = refresh(db, iter(members), [COMMIT], **args)
                        self.assertEqual(current, clean(members, **args))
                        self.assertEqual(current["commits"][COMMIT.oid]["state"], "unknown")
                        view = current["launcher"]
                        if data:
                            attempt, = view["attempts"]
                            self.assertEqual(attempt["state"], "bound" if members else "unavailable")
                            self.assertEqual(attempt["cut"], ROOT.cut if members else None)
                            self.assertEqual(attempt["outcome"], "answered")
                        else:
                            self.assertEqual(view["attempts"], [])
                            self.assertEqual(view["unmatched"], [dict(kind="binding", id=LINK.attempt,
                                                                       why="missing-attempt")])
                        before = db.total_changes
                        self.assertEqual(refresh(db, members, [COMMIT], **args), current)
                        self.assertEqual(db.total_changes, before)
                    self.assertNotIn("private-", " ".join(db.iterdump()))
            emit.assert_not_called()
            many.assert_not_called()

    def test_policy_change_conflict_withdrawal_and_disappearance_clear_old_bindings(self):
        new = read_thread("codex", "trial-root", NATIVE, stream="trial-main", generation=1, policy="allow-2")
        altered = family((new, NATIVE))
        link = replace(LINK, cut=new.cut)
        with closing(sqlite3.connect(":memory:")) as db:
            for rows, claims, state in [(MEMBERS, [LINK], "bound"), (altered, [LINK], "unavailable"),
                                        (altered, [LINK, link], "conflict"), (altered, [link], "bound"),
                                        (altered, [], "unknown")]:
                view = refresh(db, rows, [COMMIT], launcher=DATA, bindings=iter(claims))
                self.assertEqual(view, clean(rows, launcher=DATA, bindings=claims))
                attempt, = view["launcher"]["attempts"]
                self.assertEqual(attempt["state"], state)
                if state != "bound":
                    self.assertIsNone(attempt["thread"])
            with self.assertRaisesRegex(ValueError, "expected a launcher cut"):
                refresh(db, MEMBERS, bindings=[LINK])
            self.assertNotIn("launcher", refresh(db, MEMBERS))
            self.assertEqual(db.execute("SELECT count(*) FROM projections").fetchone(), (0,))

    def test_rollback_includes_launcher_and_preserves_gaps_and_hook_comparison(self):
        report = dict(schema="itl-tools/v1", session=ROOT.thread, head="a" * 64, invocations=[
            dict(id="b" * 32, gap=True, turns=[])])
        args = dict(launcher=DATA + b"unfinished", bindings=[LINK], reports=[report])
        with closing(sqlite3.connect(":memory:")) as db:
            original = refresh(db, MEMBERS, [COMMIT], **args)
            view = original["launcher"]
            self.assertEqual(view, compare_attempts(args["launcher"], [ROOT], bindings=[LINK], reports=[report]))
            self.assertEqual(view["comparisons"][0]["cut"], ROOT.cut)
            self.assertTrue({"capture-gap", "unfinished-launcher-row"} <= {g["why"] for g in view["gaps"]})
            self.assertTrue(view["unmatched"])
            self.assertIn("accounting", original["sources"][ROOT.stream])
            db.execute("""CREATE TEMP TRIGGER fail BEFORE DELETE ON projections
                          BEGIN SELECT RAISE(ABORT, 'stop'); END""")
            with self.assertRaisesRegex(sqlite3.IntegrityError, "stop"):
                refresh(db, [])
            before = db.total_changes
            self.assertEqual(refresh(db, MEMBERS, [COMMIT], **args), original)
            self.assertEqual(db.total_changes, before)
            db.execute("DROP TRIGGER fail")
            self.assertEqual(refresh(db, [], [COMMIT], **args), clean([], **args))
