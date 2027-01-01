"""Rebuild an invented private index after every change, including an interrupted transaction."""
from contextlib import closing
from dataclasses import replace
from pathlib import Path
import sqlite3
import tempfile
import unittest

from itl_antigravity import antigravity
from itl_session_index import Commit, pin, refresh
from session_index_trial import COMMIT, stages
from test_antigravity import A, B, DONE_A, DONE_B, ROOT, SOURCE, STEPS, image, lines


def fresh(readings, commits, **kwargs):
    with closing(sqlite3.connect(":memory:")) as db:
        return refresh(db, readings, commits, **kwargs)


class Index(unittest.TestCase):
    def test_incremental_clean_and_discarded_rebuilds_agree_at_every_cut(self):
        cases = list(stages())
        expected = {}
        for _ in range(2):
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "projection"
                for name, readings, commit in cases:
                    with closing(sqlite3.connect(path)) as db:
                        view = refresh(db, readings, [commit])
                        self.assertEqual(view, fresh(readings, [commit]), name)
                        self.assertEqual(view, expected.setdefault(name, view))
                        before = db.total_changes
                        self.assertEqual(refresh(db, readings[::-1], [commit]), view)
                        self.assertEqual(db.total_changes, before, name)
                        if name == "late-helper":
                            self.assertEqual(before, 1)
                    self.assertNotIn(b"invented-", path.read_bytes())
        root = cases[0][1][0].stream

        def source(name):
            return expected[name]["sources"][root]

        self.assertGreater(source("tail")["pending_bytes"], 0)
        self.assertEqual(source("tail")["offset"], source("initial")["offset"])
        self.assertEqual(source("append")["snapshot"]["rows"], 3)
        self.assertEqual(source("truncate")["snapshot"]["rows"], 2)
        self.assertEqual(source("rewrite")["offset"], source("restore")["offset"])
        self.assertEqual([source(s)["snapshot"]["observations"][-1]["exit"] for s in ("restore", "rewrite")],
                         [7, 0])
        late = expected["late-helper"]["sources"]
        self.assertEqual(len(late), 2)
        helper, = [item["snapshot"] for key, item in late.items() if key != root]
        self.assertEqual((helper["client"], helper["observations"][0]["tool"]), ("claude", "file_read"))
        self.assertEqual(source("rewrite"), source("late-helper"))
        self.assertNotEqual(source("policy")["policy"], source("rewrite")["policy"])
        for name, view in expected.items():
            info = view["commits"][COMMIT.oid]
            self.assertEqual(info["parents"], list(COMMIT.parents))
            bound = name in ("initial", "rebound", "late-helper")
            state = "bound" if bound else "unknown" if name in ("withdraw", "policy") else "unavailable"
            self.assertEqual(info["state"], state, name)
            self.assertEqual(info["maker"], root if bound else None)

    def test_interruption_after_changing_the_source_rolls_back_both_sides(self):
        cases = {name: (rows, commit) for name, rows, commit in stages()}
        old, commit = cases["initial"]
        newer, _ = cases["append"]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "index"
            with closing(sqlite3.connect(path)) as db:
                previous = refresh(db, old, [commit])
                db.execute("""CREATE TEMP TRIGGER interrupt BEFORE DELETE ON makers
                            BEGIN SELECT RAISE(ABORT, 'interrupted'); END""")
                with self.assertRaisesRegex(sqlite3.IntegrityError, "interrupted"):
                    refresh(db, newer, [COMMIT])
                self.assertFalse(db.in_transaction)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(refresh(db, old, [commit]), previous)
                self.assertEqual(db.total_changes, 0)
                self.assertEqual(refresh(db, newer, [COMMIT]), fresh(newer, [COMMIT]))

    def test_database_steps_and_companion_gaps_survive_a_rebuild(self):
        db = image(*STEPS)
        partial = antigravity(ROOT, db, lines(A, B, DONE_A, DONE_B), **SOURCE)
        full = antigravity(ROOT, db, lines(*STEPS), **SOURCE)
        with closing(sqlite3.connect(":memory:")) as index:
            first = refresh(index, [partial])
            row = first["sources"][partial.stream]
            self.assertNotIn("offset", row)
            self.assertEqual(row["positions"][3], dict(step=15, line=4))
            self.assertEqual(row["companion"]["gaps"], [dict(why="missing-step", step=11, line=None)])
            self.assertEqual(refresh(index, [full]), fresh([full], []))
            self.assertEqual(refresh(index, [partial]), first)

    def test_missing_conflicting_and_withdrawn_claims_never_pick_a_neighbor(self):
        sources, one = next((rows, commit) for name, rows, commit in stages() if name == "late-helper")
        root, helper = sources
        both = replace(one, makers=(pin(root), pin(helper)))
        repeated = replace(one, makers=one.makers * 2)
        with closing(sqlite3.connect(":memory:")) as db:
            refresh(db, [], [one])
            self.assertEqual(refresh(db, sources, [repeated]), fresh(sources, [one]))
            view = refresh(db, sources, [both])
            self.assertEqual(view["commits"][one.oid]["state"], "conflict")
            self.assertIsNone(view["commits"][one.oid]["maker"])
            gap = refresh(db, [helper], [one], unavailable=[root.stream])
            self.assertEqual(gap["sources"][root.stream], dict(gap="unavailable"))
            self.assertEqual(gap["commits"][one.oid]["state"], "unavailable")
            self.assertEqual(gap, fresh([helper], [one], unavailable=[root.stream]))
            self.assertEqual(refresh(db, [helper], [COMMIT]), fresh([helper], [COMMIT]))
            self.assertEqual(refresh(db, []), dict(sources={}, commits={}))

    def test_reject_ambiguous_or_unscoped_inputs_and_leave_caller_transaction_alone(self):
        _, rows, commit = next(stages())
        with closing(sqlite3.connect(":memory:")) as db:
            for bad in (dict(readings=rows * 2), dict(readings=rows, unavailable=[rows[0].stream]),
                        dict(readings=rows, commits=[commit, commit]), dict(readings=[], unavailable=["raw"])):
                with self.assertRaises(ValueError):
                    refresh(db, **bad)
            with self.assertRaises(ValueError):
                Commit("short", "id")
            with self.assertRaises(ValueError):
                replace(commit, makers=("raw",))
            db.execute("BEGIN")
            with self.assertRaises(ValueError):
                refresh(db, rows)
            self.assertTrue(db.in_transaction)
