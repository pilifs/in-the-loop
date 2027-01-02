"""Synthetic S2 and S4 inputs to the disposable index."""
from contextlib import closing
from dataclasses import replace
import json
import sqlite3
import unittest

from itl_jsonl import ReadGap
from itl_lineage import read_thread
from itl_session_index import family, pin, refresh
from session_index_growth import child_of, helper, history, line, root_of
from session_index_trial import COMMIT


def rebuild(rows, commits=()):
    with closing(sqlite3.connect(":memory:")) as new:
        return refresh(new, rows, commits)


def fork(root, data):
    # Reuse a response name from the parent after the exact copied prefix.
    data += (line("session_meta", id="trial-fork", forked_from_id="trial-root")
             + line("token_usage_record", response_id="trial-0", usage=dict(output_tokens=7)))
    return child_of(root, data, "fork"), data


class IndexThreads(unittest.TestCase):
    def test_fork_and_late_helper_keep_original_positions_and_distinct_usage(self):
        data = history(2)
        root = root_of(data)
        tail, child = fork(root, data), helper(root)
        rows = family((root, data), tail, child, child)
        made = replace(COMMIT, makers=(pin(rows[0]),))
        with closing(sqlite3.connect(":memory:")) as db:
            early = refresh(db, family((root, data), tail), [made])
            before = db.total_changes
            now = refresh(db, reversed(rows), [made])
            self.assertEqual(db.total_changes, before + 1)
            self.assertEqual(now, rebuild(rows, [made]))
            self.assertEqual(early["commits"], now["commits"])
            self.assertEqual(now["commits"][made.oid]["maker"], root.stream)
            self.assertEqual(early["sources"][root.stream], now["sources"][root.stream])
            self.assertNotIn("trial-", " ".join(db.iterdump()))
        indexed = now["sources"]
        self.assertEqual(len(indexed), 3)
        parent = indexed[root.stream]["accounting"]
        self.assertEqual([r["usage"]["tokens"] for r in parent["responses"]], [{"output": 0}, {"output": 1}])
        self.assertEqual([r["tokens"] for r in parent["totals"]], [{"output": 0}, {"output": 1}])
        self.assertEqual([r["row"] for r in parent["effects"]], [2, 4])
        for (thread, _), copied, output in ((tail, 5, 7), (child, 0, 3)):
            record = indexed[thread.stream]
            lineage = record["lineage"]
            self.assertEqual((lineage["parent_cut"], lineage["parent"]), (root.cut, root.thread))
            self.assertEqual((lineage["kind"], lineage["copied"]), (thread.kind, copied))
            usage = record["accounting"]
            self.assertEqual((usage["thread"], usage["cut"]), (thread.thread, thread.cut))
            self.assertEqual((usage["totals"], usage["effects"]), ([], []))
            message, = usage["responses"]
            self.assertEqual(message["rows"], [copied + 2])
            self.assertEqual(message["usage"]["tokens"], {"output": output})

    def test_append_truncation_rewrite_and_late_marker_replace_usage(self):
        old, large, rewrite = history(1), history(4), history(4, last=7)
        prior = root_of(old)
        late = rewrite + line("turn_context", parent_thread_id="foreign")
        cases = [(prior, old), (root_of(large, previous=prior), large),
                 (root_of(old, generation=2), old), (root_of(large, generation=2), large),
                 (root_of(rewrite, generation=2), rewrite), (root_of(late, generation=2), late)]
        for _ in range(2):
            with closing(sqlite3.connect(":memory:")) as db:
                for (root, data), count in zip(cases, (1, 4, 1, 4, 4, 0), strict=True):
                    result = refresh(db, family((root, data)))
                    self.assertEqual(result, rebuild(family((root_of(data, generation=root._reading.generation), data))))
                    record = result["sources"][root.stream]
                    account = record["accounting"]
                    self.assertEqual([len(account[key]) for key in ("responses", "effects", "totals")], [count] * 3)
                    if count == 4:
                        self.assertEqual(record["snapshot"]["observations"][-1]["exit"], 7 if data == rewrite else 0)
                        self.assertEqual(account["totals"][-1]["tokens"], dict(output=2))
                        self.assertEqual(account["responses"][-1]["usage"]["tokens"], dict(output=1))
                self.assertEqual(record["snapshot"]["observations"], [])
                self.assertEqual(record["lineage"]["gaps"], [[10, "uncertain-history"]])
                self.assertEqual(account["gaps"], [dict(row=10, why="uncertain-history")])

    def test_one_claude_session_can_have_two_threads_with_the_same_message_id(self):
        def message(count, **extra):
            usage = {} if count is None else dict(usage=dict(output_tokens=count))
            return json.dumps(dict(type="assistant", sessionId="trial", **extra, message=dict(
                id="same", content=[], **usage))).encode() + b"\n"

        data, side = message(0) * 2, message(None, agentId="trial-side", isSidechain=True)
        shared = dict(generation=1, policy="trial")
        root = read_thread("claude", "trial", data, stream="main", **shared)
        child = read_thread("claude", "trial", side, stream="other", kind="helper", parent=root,
                            agent_id="trial-side", **shared)
        sources = rebuild(family((root, data), (child, side)))["sources"]
        a, b = (sources[row.stream] for row in (root, child))
        self.assertEqual(a["snapshot"]["session"], b["snapshot"]["session"])
        self.assertNotEqual(a["lineage"]["thread"], b["lineage"]["thread"])
        first, = a["accounting"]["responses"]
        second, = b["accounting"]["responses"]
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(first["rows"], [1, 2])
        self.assertEqual(first["usage"]["tokens"], {"output": 0})
        self.assertIn("output", second["usage"]["missing"])
        self.assertIn(dict(row=1, why="missing-usage"), b["accounting"]["gaps"])

    def test_detached_mixed_or_mismatched_evidence_cannot_replace_a_family(self):
        data = history(2)
        root = root_of(data)
        group = family((root, data), helper(root))
        newer = history(3)
        with self.assertRaisesRegex(ReadGap, "different-cut"):
            family((root, history(2, last=7)))
        with self.assertRaisesRegex(ReadGap, "missing-parent"):
            rebuild([group[1]])
        with self.assertRaisesRegex(ReadGap, "missing-parent"):
            rebuild([*family((root_of(newer), newer)), group[1]])
        pending = (root_of(data + b"x"), data + b"x")
        with self.assertRaisesRegex(ReadGap, "conflicting-thread"):
            family((root, data), pending)
        with self.assertRaisesRegex(ReadGap, "uncertain-parent"):
            rebuild([*family(pending), group[1]])
        with self.assertRaisesRegex(ReadGap, "uncertain-parent"):
            family(pending, helper(root))

    def test_one_current_cut_per_thread_even_across_independent_families(self):
        data, more = history(1), history(2)
        root = root_of(data)
        opts = dict(generation=1, policy="trial-policy")
        same = read_thread("codex", "trial-root", more, stream="second-root", **opts)
        other_data = line("session_meta", id="another-root")
        other = read_thread("codex", "another-root", other_data, stream="other", **opts)
        nested = line("session_meta", id="trial-root", parent_thread_id="another-root", source="subagent")
        child = read_thread("codex", "trial-root", nested, stream="side", parent=other, kind="helper", **opts)
        first = family((root, data))
        for extra in (family((same, more)), family((other, other_data), (child, nested))):
            for rows in (first + extra, extra + first):
                with self.assertRaisesRegex(ReadGap, "conflicting-thread"):
                    rebuild(rows)
        gap = "f" * 32
        with closing(sqlite3.connect(":memory:")) as db:
            view = refresh(db, first, unavailable=[gap])
            self.assertEqual(view["sources"][gap], {"gap": "unavailable"})
            self.assertEqual(view["sources"][root.stream], rebuild(first)["sources"][root.stream])

    def test_interrupted_late_helper_rolls_back_facts_positions_and_claims(self):
        data = history(4)
        root = root_of(data)
        old = family((root, data))
        both = family((root, data), helper(root))
        made = replace(COMMIT, makers=(pin(old[0]),))
        with closing(sqlite3.connect(":memory:")) as db:
            original = refresh(db, old, [made])
            db.execute("""CREATE TEMP TRIGGER fail BEFORE DELETE ON makers
                        BEGIN SELECT RAISE(ABORT, 'stop'); END""")
            with self.assertRaisesRegex(sqlite3.IntegrityError, "stop"):
                refresh(db, both, [COMMIT])
            before = db.total_changes
            self.assertEqual(refresh(db, old, [made]), original)
            self.assertEqual(db.total_changes, before)
            db.execute("DROP TRIGGER fail")
            self.assertEqual(refresh(db, both, [COMMIT]), rebuild(both, [COMMIT]))
