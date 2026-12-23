"""How recorded runs become saved cases and what a difference looks like (replay.py), on a small shop."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import replay

SHOP = '''
def price(order):
    total = order["count"] * order["each"]
    if order.get("voucher"):
        total -= 5
    while total > 100:
        total -= 10
    return {"total": total}

def receipt(order):
    return "paid: " + str(price(order)["total"])
'''
COMPONENT = '''
from pathlib import Path
import subprocess
import shop

WATCH = [shop]
ORDERS = [({"count": 2, "each": 3, "note": "leave it at the door"}, 6), ({"count": 1, "each": 9, "voucher": "WINTER", "note": "a gift"}, 4),
          ({"count": 4, "each": 5, "voucher": "WINTER"}, 15), ({"count": 11, "each": 10, "paid": True}, 100)]

def history():
    for number, (order, total) in enumerate(ORDERS):
        yield f"order {number}", order, {"total": total}

def answer(order):
    if order.get("start"):
        subprocess.run(["true"])
    if order.get("write"):
        Path(order["write"]).write_text("changed")
    return shop.price(order)
'''


class Replays(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (folder / "replays/shop").mkdir(parents=True)
        (folder / "replays/shop/component.py").write_text(COMPONENT)
        (folder / "shop.py").write_text(SHOP)
        self.enterContext(mock.patch.multiple(replay, ROOT=folder, REPLAYS=folder / "replays", CODE=(".",), PATIENCE=0.1))
        self.enterContext(mock.patch.object(sys, "path", list(sys.path)))
        self.enterContext(mock.patch.dict(sys.modules))
        self.shop, = replay.components(code=folder)
        self.folder = folder

    def saved(self):
        return {case["id"]: case for case in replay.cases(self.shop).values()}

    def test_a_history_reads_one_listed_tree_and_checks_the_last_batch(self):
        objects = mock.Mock()
        objects.git.return_value.stdout = b"100644 blob one\ta.json\0" b"100644 blob two\tb.json\0"
        with mock.patch.dict(sys.modules, git_objects=objects):
            import replay_inputs
            tree = replay_inputs.Tree(self.folder, "project")
        objects.git.return_value.stdout = b"100644 blob other\ta.json\0"
        records = [("one", None, b"1"), ("two", None, b"2"), ("one", None, b"1")]
        objects.blobs.return_value = iter(records)
        batches = [["a.json", "b.json"], ["a.json"]]
        self.assertEqual(list(tree.groups(batches)), [{"a.json": 1, "b.json": 2}, {"a.json": 1}])
        self.assertEqual([k for k, _ in objects.blobs.call_args.args[1]], ["one", "two", "one"])

        def incomplete():
            yield from records
            raise RuntimeError("incomplete batch")

        objects.blobs.return_value = incomplete()
        with self.assertRaisesRegex(RuntimeError, "incomplete batch"):
            list(tree.groups(batches))

    def test_the_fewest_small_records_stand_for_every_branch_without_what_the_code_does_not_use(self):
        replay.save(self.shop)
        self.assertEqual({key: case["input"] for key, case in self.saved().items()},
                         {"order 2": {"count": 4, "each": 5, "voucher": "WINTER"}, "order 3": {"count": 11, "each": 10}})
        self.assertRegex(replay.run()[0][0], "2 saved cases of 1 components agree")
        before = self.saved()
        with mock.patch.object(replay, "write", side_effect=OSError("interrupted")), self.assertRaises(OSError):
            replay.save(self.shop, again=True)
        self.assertEqual(self.saved(), before)
        repeated = next(self.shop.history())
        self.shop.history = lambda: iter([repeated, repeated])
        with self.assertRaisesRegex(ValueError, "duplicate record"):
            replay.save(self.shop, again=True)
        self.assertEqual(self.saved(), before)

    def test_a_difference_is_shown_and_accepting_it_keeps_the_recorded_answer_and_the_reason(self):
        replay.save(self.shop)
        self.shop.WATCH[0].price.__code__ = (lambda order: {"total": order["count"] * order["each"]}).__code__
        with mock.patch.object(replay, "components", lambda *_: [self.shop]):
            lines, loaded = replay.run()
        self.assertEqual((loaded, lines[0].split(" (")[0]), (True, "replays: 2 of 2 saved cases differ"))
        self.assertIn("total: 15 → 20", "\n".join(lines))
        replay.accept(self.shop, "vouchers have ended")
        self.assertEqual(self.saved()["order 2"]["answer"], {"total": 15})
        self.assertEqual(self.saved()["order 2"]["now"], {"answer": {"total": 20}, "why": "vouchers have ended"})
        # The unsaved order has an independent record of the exact change the reason explains.
        self.assertEqual(replay.known(self.shop), {"vouchers have ended": {"order 1": replay.agreement({"total": 4}, {"total": 9})}})
        self.assertRegex(replay.history(self.shop)[0], "1 records agree, 3 differ for a known reason")
        self.shop.WATCH[0].price.__code__ = (lambda order: {"total": 99}).__code__
        self.assertNotIn("known reason", replay.history(self.shop)[0])
        before = self.saved()
        self.shop.history = lambda: iter(())
        with self.assertRaises(FileNotFoundError):
            replay.accept(self.shop, "could not read the original")
        self.assertEqual(self.saved(), before)

    def test_the_record_of_a_defect_stays_whole_until_the_code_gives_the_right_answer(self):
        note = replay.save_one(self.shop, "order 0", "charged without shipping", {"total": 8})
        self.assertIn("answers otherwise", note)
        self.assertEqual(self.saved()["order 0"]["input"]["note"], "leave it at the door")
        self.shop.WATCH[0].price.__code__ = (lambda order: {"total": order["count"] * order["each"] + 2}).__code__
        replay.save_one(self.shop, "order 0", "charged without shipping", {"total": 8})
        self.assertEqual(self.saved()["order 0"]["input"], {"count": 2, "each": 3})
        self.shop.public = lambda order: order
        replay.save_one(self.shop, "order 0", "the correction survives a public stand-in", {"total": 8})
        case = self.saved()["order 0"]
        self.assertEqual(replay.right(case), {"total": 8})
        self.assertTrue(replay.same(replay.ask(self.shop, case["input"]), replay.right(case)))
        # A corrected, shortened stand-in alone cannot excuse a change in the full history.
        self.assertNotIn("known reason", replay.history(self.shop)[0])
        replay.accept(self.shop, "shipping applies to the full order", ["order 0"])
        self.assertIn("1 differ for a known reason", replay.history(self.shop)[0])
        replay.save_one(self.shop, "order 0", "no price applies", None)
        self.assertIsNone(replay.right(self.saved()["order 0"]))
        with self.assertRaisesRegex(SystemExit, "matching saved cases"):
            replay.unnoticed(self.shop)

    def test_a_deliberate_change_that_no_case_notices_is_listed(self):
        replay.save(self.shop)
        count, missed = replay.unnoticed(self.shop)
        self.assertEqual((count, [(c.line, c.what) for c in missed]), (15, [(6, "100 changed")]))  # no order comes to 101

    def test_kept_tests_must_be_distinct_and_cover_the_remaining_changes(self):
        replay.save(self.shop)
        with self.assertRaisesRegex(SystemExit, "no deliberate changes"):
            replay.unnoticed(self.shop, ["recipt"])
        missed = replay.unnoticed(self.shop, ["receipt"])[1]
        self.assertEqual([c.function.__name__ for c in missed], ["price", "receipt", "receipt", "receipt"])
        first, second, *_ = missed
        a = ("test_shop.py::Bills.test_a", "Bills.test_a")
        b = ("test_shop.py", "Bills.test_b")
        c = ("test_receipts.py", "Orders.test_receipt")
        with mock.patch.object(replay, "tests_that_notice", side_effect=[{a: [first, second], b: [second]}, {c: [second]}]) as run:
            self.assertEqual(replay.only_these([a[0], b[0]], [c[0]], missed), {a: [first], b: []})
            self.assertEqual(list(run.call_args.args[1]), [first, second])
        same = ("./test_shop.py::Bills", "Bills.test_a")
        with mock.patch.object(replay, "tests_that_notice", side_effect=[{a: [first]}, {same: [first]}]):
            with self.assertRaisesRegex(SystemExit, "both --tests and --kept"):
                replay.only_these([a[0]], [same[0]], missed)

    def test_only_completed_tests_with_a_clean_baseline_can_be_compared(self):
        owner = threading.get_ident()

        def render():
            self.assertEqual(threading.get_ident(), owner)
            return "def ask(): pass"

        change = SimpleNamespace(file=self.folder / "asked.py", module=render, line=1)
        seen = []

        def trial(argv, **kwargs):
            status = seen.pop(0) if seen else "passed"
            rows = [{"name": "test_m.C.test_it", "status": status}, {"name": "test_m.C.test_later", "status": "skipped"}]
            if status == "timeout":
                return SimpleNamespace(returncode=124, stderr="")
            self.assertEqual(Path(argv[-2]).name, "results.json")
            Path(argv[-2]).write_text(json.dumps({"cases": rows, "fixtureErrors": []}))
            return SimpleNamespace(returncode=int(status == "failed"), stderr="")

        with mock.patch.object(replay.subprocess, "run", side_effect=trial):
            for trials in (["failed"], ["skipped"], ["passed", "timeout"], ["passed", "skipped"]):
                seen[:] = trials
                with self.subTest(trials=trials), self.assertRaises(SystemExit):
                    replay.tests_that_notice(["test_m.py"], [change], jobs=1)
            seen[:] = ["passed", "failed"]
            self.assertEqual(replay.tests_that_notice(["test_m.py"], [change], jobs=1), {("test_m.py", "C.test_it"): [change]})

    def test_a_replay_may_not_act_and_code_that_never_ends_is_given_up(self):
        for given in ({"count": 1, "each": 1, "start": True}, {"count": 1, "each": 1, "write": str(self.folder / "shop.py")}):
            with self.assertRaisesRegex(replay.Refused, "may not start a process, use the network or change a file"):
                replay.ask(self.shop, given)

        def nested(order):
            replay.ask(self.shop, order)
            try:
                (self.folder / "shop.py").write_text("overwritten")
            except replay.Refused:
                pass

        with mock.patch.object(replay.signal, "getitimer", return_value=(30, 0)), mock.patch.object(replay.signal, "setitimer") as timer:
            with self.assertRaises(replay.Refused):
                replay.ask(SimpleNamespace(answer=nested), {"count": 1, "each": 1})
            self.assertEqual(timer.call_count, 3)  # Arm once, disarm once and restore the caller's timer.
            self.assertGreater(timer.call_args.args[1], 25)
        self.assertEqual((self.folder / "shop.py").read_text(), SHOP)
        self.assertEqual(replay.ask(self.shop, {"count": 1, "each": float("inf")})["raises"], "TimeoutError")

    def test_no_history_and_code_that_does_not_load_are_not_run_rather_than_fine(self):
        lines, loaded = replay.run()
        self.assertFalse(loaded)
        self.assertNotIn("agree", lines[0])
        self.shop.history = lambda: iter(())
        with self.assertRaisesRegex(FileNotFoundError, "no records on this machine"):
            replay.history(self.shop)
        (self.folder / "shop.py").write_text("price = tax")
        del sys.modules["shop"]
        lines, loaded = replay.run()
        self.assertFalse(loaded)
        self.assertIn("shop: not run, NameError", "\n".join(lines))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(replay.main(["run"]), 1)

    def test_numbers_and_truth_values_are_told_apart_and_a_difference_names_its_place(self):
        self.assertFalse(replay.same({"a": 1}, {"a": True}) or replay.same([1], [1.0]))
        self.assertNotEqual({"a": None}, replay.told({"a": None}, {}))
        self.assertEqual(replay.told({"a": None}, {"a": None, "b": 2}), {"a": None})
        pin = replay.agreement({"subtype": "yes"}, {"subtype": "no"})
        observed = {"subtype": "yes", "steps": 8}
        self.assertEqual(pin, replay.agreement(observed, {"subtype": "no", "steps": 8}))
        for steps in (None, 7, True):
            self.assertNotEqual(pin, replay.agreement(observed, {"subtype": "no", "steps": steps}))
        self.assertNotEqual(pin, replay.agreement(observed, {"subtype": "no"}))
        self.assertEqual(replay.difference({"rows": [{"state": "open"}, 2]}, {"rows": [{"state": "closed"}, 2]}), ["rows[0].state: open → closed"])
        self.assertEqual(json.loads(json.dumps(replay.plain({1: ("a",)}))), {"1": ["a"]})


class ManifestCases(unittest.TestCase):
    def test_a_missing_refused_landing_leaves_the_history_of_other_merges_intact(self):
        self.enterContext(mock.patch.object(sys, "path", list(sys.path)))
        self.enterContext(mock.patch.dict(sys.modules))
        component, = replay.components(["manifests"])
        self.assertFalse(component.broken)
        component.REFUSED = [("line", "private")]
        path = "llm-dlc/traces/session/manifest.json"

        def git(command, *args, data=None):
            if command == "log":
                return b"merge left right\nother left third\n"
            if command == "for-each-ref":
                return b""
            if command == "merge-base":
                return b"one" if args == ("left", "right") else b"two"
            if command == "diff-tree":
                # The left side has no change since the second base. It cannot share the first base's diff.
                self.assertEqual(data, b"left one\nright one\nleft two\nthird two\n")
                return f"left one\n\n{path}\nright one\n\n{path}\nthird two\n\n{path}\n".encode()
            self.assertEqual(command, "cat-file")
            if data == b"line\nprivate\n":
                return b"line commit\nprivate missing\n"
            self.assertEqual(data, f"left:{path}\nright:{path}\nmerge:{path}\n".encode())
            return b"a blob\nb blob\na blob\n"

        def objects(root, todo):
            for oid, size in todo:
                yield oid, size, json.dumps({"log": {"sha256": oid}}).encode()

        with mock.patch.object(component, "git", git), mock.patch.object(component.git_objects, "blobs", objects):
            (key, _, recorded), = component.history()
            self.assertEqual((key, recorded["current"]), ("merge session", "left"))

            def truncated(*args):
                yield from objects(*args)
                raise RuntimeError("incomplete batch")

            with mock.patch.object(component.git_objects, "blobs", truncated), self.assertRaisesRegex(RuntimeError, "incomplete batch"):
                list(component.history())


class TurnCases(unittest.TestCase):
    """Exercise the recorded turn adapter with only synthetic inputs."""

    def setUp(self):
        self.enterContext(mock.patch.object(sys, "path", list(sys.path)))
        self.enterContext(mock.patch.dict(sys.modules))
        self.turns, = replay.components(["turns"])
        self.assertFalse(self.turns.broken)

    def test_public_turns_replace_tool_parameter_names_and_values(self):
        marker = "unpublished example"
        params = {"CommandLine": "example", marker: {"type": marker, "client": marker, "status": marker, "n": 281317}}
        step = {"step_index": 0, "step_type": "tool", "state": "ACTIVE", "tool_name": "run_command",
                "tool_info": {"parameters": params}}
        given = {"client": "agy", "stderr": "", "events": [{"event": "step_update", "step_update": step},
                 {"event": "result", "result": {"status": "SUCCESS", "response": "complete"}}]}
        public = self.turns.public(given)
        answer = replay.ask(self.turns, public)
        self.assertEqual((answer["subtype"], answer["steps"]), ("success", 0))
        self.assertEqual(answer["said"][0]["message"]["content"][0]["name"], "Bash")
        for private in (marker, "281317"):
            self.assertNotIn(private, json.dumps([public, answer]))

    def test_two_attempts_cannot_both_get_credit_for_the_same_turn(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        session = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        run = root / "llm-dlc/loop-summaries/run"
        run.mkdir(parents=True)
        row = {"client": "codex", "session": session, "at": "2026-01-01T00:00:00Z", "subtype": "success", "steps": 1}
        (run / "turns.jsonl").write_text(json.dumps(row) + "\n")
        folder = run.parent / "agent-sessions/attempts" / session
        folder.mkdir(parents=True)
        with mock.patch.object(self.turns.subprocess, "run", return_value=SimpleNamespace(stdout=f"worktree {root}\n")):
            for i in range(2):
                turn = folder / f"00{i}-20260101T000000Z-1"
                turn.with_suffix(".given.json").write_text("{}")
                self.assertEqual(len(list(self.turns.history())), i)  # this attempt has not produced events yet
                turn.with_suffix(".stderr").touch()
                events = turn.with_suffix(".jsonl")
                events.write_text('{"type":"turn.completed"}\n')
                os.utime(events, (1767225600 + i,) * 2)
            self.assertEqual(list(self.turns.history()), [])


if __name__ == "__main__":
    unittest.main()
