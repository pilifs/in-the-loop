"""Invented SQLite images and matching or intentionally incomplete companion bytes."""
from contextlib import closing
from hashlib import sha256
import json
import sqlite3
import unittest
from unittest.mock import patch

from itl_antigravity import Gap, Position, VERSION, antigravity
from itl_events import identity
import itl_jsonl
from itl_sessions import ReadGap, compare

PRIVATE = "private-invented"
ROOT = PRIVATE + "-root"
FIRST, SECOND = PRIVATE + "-first", PRIVATE + "-second"
SOURCE = dict(stream=PRIVATE + "-stream", generation=3, policy=PRIVATE + "-policy")


def operation(step, call, code=None):
    row = dict(step_index=step, conversation_id=ROOT, kind="call", name="run_command",
               tool_call_id=call, args=PRIVATE)
    if code is not None:
        row.update(kind="result", status="failed" if code else "completed", exit_code=code)
    return row


A, B = operation(2, FIRST), operation(8, SECOND)
MIDDLE = dict(step_index=11, conversation_id=ROOT, kind="checkpoint", content=PRIVATE)
DONE_B, DONE_A = operation(15, SECOND, 0), operation(29, FIRST, 7)
STEPS = (A, B, MIDDLE, DONE_B, DONE_A)


def image(*rows):
    # Reverse insertion order. The database key is independent of the query ordinal.
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE steps(step_index INTEGER PRIMARY KEY, body TEXT)")
        with db:
            for row in reversed(rows):
                body = row.get("raw", json.dumps(row))
                db.execute("INSERT INTO steps VALUES (?, ?)", (row["step_index"], body))
        return db.serialize()


def lines(*rows):
    return b"".join(json.dumps(row).encode() + b"\n" for row in rows)


def read(db, data, **changes):
    return antigravity(ROOT, db, data, **{**SOURCE, **changes})


def handle(*parts):
    return sha256("\0".join(("itl-hook/v1", *parts)).encode()).hexdigest()[:32]


class Antigravity(unittest.TestCase):
    def test_missing_middle_and_swapped_results_match_scoped_ids_only(self):
        db, data = image(*STEPS), lines(A, B, DONE_A, DONE_B)
        result = read(db, data)
        self.assertEqual(result, read(db, data))
        self.assertEqual(result.positions, (Position(2, 1), Position(8, 2), Position(11, None),
                                            Position(15, 4), Position(29, 3)))
        self.assertEqual(result.companion.gaps, (Gap("missing-step", 11),))
        self.assertEqual(result.snapshot.gaps, ())
        self.assertEqual((result.snapshot.rows, result.companion.rows, result.companion.offset), (5, 4, len(data)))
        self.assertEqual(result.companion.sha256, sha256(data).hexdigest())
        self.assertEqual((result.database_sha256, result.decoder), (sha256(db).hexdigest(), VERSION))
        session = handle("session", "agy", ROOT)
        self.assertEqual(result.snapshot.session, session)
        first, second = handle("call", session, FIRST), handle("call", session, SECOND)
        self.assertEqual([(o.row, o.phase, o.call, o.exit) for o in result.snapshot.observations],
                         [(1, "start", first, None), (2, "start", second, None),
                          (4, "finish", second, 0), (5, "finish", first, 7)])

        def tool(call, status):
            return dict(tool="command_execution", status=status, start=identity("hook/agy", call + "/start"),
                        finish=identity("hook/agy", call + "/finish"))

        turn = dict(source="hook/agy", basis="hooks", tools=[tool(second, "completed"), tool(first, "failed")])
        report = dict(schema="itl-tools/v1", session=session, head="a" * 64,
                      invocations=[dict(id="b" * 32, gap=False, turns=[turn])])
        answer = compare(result.snapshot, report)
        self.assertEqual(answer["counts"], {"agree": 2})
        self.assertNotIn(PRIVATE, repr((answer, result)))

    def test_omitted_call_or_conflicting_companion_cannot_supply_database_facts(self):
        db = image(*STEPS)
        complete = read(db, lines(*STEPS))
        self.assertEqual(complete.companion.gaps, ())
        self.assertEqual(read(db, lines(A, MIDDLE, DONE_B, DONE_A)).companion.gaps, (Gap("missing-step", 8),))
        data = lines(A, B, MIDDLE, dict(DONE_B, tool_call_id=FIRST), DONE_A, DONE_A, operation(40, FIRST))
        got = read(db, data)
        self.assertEqual(got.snapshot, complete.snapshot)
        self.assertEqual(got.companion.gaps, (Gap("step-conflict", 15, 4), Gap("duplicate-step", 29, 6),
                                              Gap("extra-step", 40, 7)))
        self.assertEqual(got.positions[-2:], (Position(15, None), Position(29, None)))
        absent = read(image(A, DONE_A), lines(*STEPS))
        self.assertEqual(len(absent.snapshot.observations), 2)
        self.assertEqual([g.step for g in absent.companion.gaps], [8, 11, 15])

    def test_ambiguous_ids_and_invalid_results_never_fall_back_to_order(self):
        for rows in ((A, dict(B, tool_call_id=FIRST), DONE_A),
                     (A, dict(DONE_B, tool_call_id=FIRST), DONE_A)):
            got = read(image(*rows), lines(*rows))
            self.assertFalse(got.snapshot.observations)
            self.assertEqual(got.snapshot.gaps, ((1, "uncertain-history"), (2, "uncertain-history"),
                                                  (3, "uncertain-history")))
        for rows in ((dict(A, name="read_file"), DONE_A), (operation(1, FIRST, 0), A)):
            got = read(image(*rows), lines(*rows))
            self.assertFalse(got.snapshot.observations)
            self.assertEqual(got.snapshot.gaps, ((1, "uncertain-history"), (2, "uncertain-history")))
        for bad, why in [(dict(DONE_A, tool_call_id=None), "missing-id"),
                         (dict(DONE_A, tool_call_id=SECOND), "uncertain-history"),
                         (dict(DONE_A, status="completed"), "invalid-result"),
                         (dict(DONE_A, exit_code=True), "invalid-result"),
                         (dict(DONE_A, name="read_file"), "invalid-result")]:
            got = read(image(A, bad), lines(A, DONE_A))
            self.assertIn((2, why), got.snapshot.gaps)
            self.assertTrue(all(len(t["native"]) == 1 for t in compare(got.snapshot)["tools"]))
            self.assertEqual(got.companion.gaps, (Gap("step-conflict", 29, 2),))

    def test_foreign_nested_or_malformed_steps_are_gaps_without_content(self):
        for row, why in [(dict(A, conversation_id=PRIVATE), "different-session"),
                         (dict(A, parent_id=PRIVATE), "uncertain-history"),
                         (dict(A, root_conversation_id=PRIVATE), "uncertain-history"),
                         (dict(A, kind=PRIVATE), "unknown-record"),
                         (dict(A, name=[PRIVATE]), "unmodeled-call"),
                         (dict(A, raw='{"step_index":2,"step_index":2}'), "invalid-record"),
                         (dict(A, raw=json.dumps(dict(A, step_index=3))), "invalid-record")]:
            got = read(image(row), lines(row))
            self.assertEqual(got.snapshot.gaps, ((1, why),))
            self.assertFalse(got.snapshot.observations)
            self.assertIsNone(got.positions[0].line)
            self.assertNotIn(PRIVATE, repr(got))

    def test_malformed_line_and_partial_tail_keep_their_own_positions(self):
        db = image(A, DONE_A)
        for bad in (b'{"step_index":2,"step_index":2}', b'{"x":1e999}', b'\xff', b'{"step_index":true}'):
            prefix, tail = bad + b"\n" + lines(A), lines(DONE_A)[:-1]
            got = read(db, prefix + tail)
            self.assertEqual(got.companion.gaps, (Gap("invalid-record", line=1), Gap("missing-step", 29),
                                                  Gap("incomplete-line", line=3)))
            self.assertEqual(got.positions, (Position(2, 2), Position(29, None)))
            self.assertEqual((got.companion.offset, got.companion.pending_bytes), (len(prefix), len(tail)))
            self.assertEqual(got.companion.sha256, sha256(prefix).hexdigest())
            self.assertEqual(read(db, prefix + tail + b"\n").positions[-1], Position(29, 3))

    def test_rewrite_preserves_the_earlier_reading_and_never_reuses_an_offset(self):
        same = lines(A, DONE_A)
        before = read(image(A, DONE_A), same)
        after = read(image(A, operation(29, FIRST, 0)), same)
        self.assertEqual((before.snapshot.observations[-1].exit, after.snapshot.observations[-1].exit), (7, 0))
        self.assertNotEqual(before.database_sha256, after.database_sha256)
        self.assertEqual(before.companion.offset, after.companion.offset)
        self.assertEqual(after.companion.gaps, (Gap("step-conflict", 29, 2),))
        for key, value in (("policy", "new"), ("stream", "new"), ("generation", 4)):
            self.assertNotEqual(before, read(image(A, DONE_A), same, **{key: value}))

    def test_unreadable_or_unbounded_inputs_refuse_a_partial_snapshot(self):
        db = image(A)
        for bad in (b"", PRIVATE.encode(), db[:100], image(dict(A, step_index=-1))):
            with self.assertRaises(ReadGap) as caught:
                read(bad, lines(A))
            self.assertNotIn(PRIVATE, str(caught.exception))
        for setting, value, data in [("_MAX_BYTES", 10, b""), ("_MAX_ROWS", 0, b""),
                                     ("_MAX_ROWS", 1, lines(A, B)), ("_MAX_RECORD", 5, b"abcdef")]:
            with patch.object(itl_jsonl, setting, value), self.assertRaises(ReadGap):
                read(db, data)
        for invalid in (dict(stream=""), dict(policy=None), dict(generation=True)):
            with self.assertRaises(ValueError):
                read(db, b"", **invalid)
        with self.assertRaises(ValueError):
            read(bytearray(db), b"")
