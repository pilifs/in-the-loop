"""How recorded runs become saved cases and what a difference looks like (replay.py), on a small shop."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [p for p in (str(ROOT), str(ROOT / "llm-dlc/tools")) if p not in sys.path[:2]]
from build.checks import experiment, replay, run_evidence  # noqa: E402
from build.checks.cost_tier import cost  # noqa: E402
from factory.services import python_limit_start  # noqa: E402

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
        self.enterContext(mock.patch.multiple(replay, ROOT=folder, REPLAYS=folder / "replays", CODE=(".",), PATIENCE=0.1, COUNTS=folder / "counts"))
        self.enterContext(mock.patch.object(sys, "path", list(sys.path)))
        self.enterContext(mock.patch.dict(sys.modules))
        # Only the tiny shop runs in process. The experiment guard has its own controls below.
        self.enterContext(mock.patch.object(experiment, "require", return_value=None))
        self.shop, = replay.components(code=folder)
        self.folder = folder

    def saved(self):
        return {case["id"]: case for case in replay.cases(self.shop).values()}

    def test_a_history_reads_one_listed_tree_and_checks_the_last_batch(self):
        objects = mock.Mock()
        objects.git.return_value.stdout = b"100644 blob one\ta.json\0" b"100644 blob two\tb.json\0"
        with mock.patch.dict(sys.modules, git_objects=objects):
            from build.checks import replay_inputs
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

    # guards: esc-28f376573bd44f97a1aa69591a297b7d
    def test_the_fewest_small_records_stand_for_every_branch_without_what_the_code_does_not_use(self):
        replay.save(self.shop)
        self.assertEqual({key: case["input"] for key, case in self.saved().items()},
                         {"order 2": {"count": 4, "each": 5, "voucher": "WINTER"}, "order 3": {"count": 11, "each": 10}})
        lines, loaded = replay.run(code=self.folder)
        self.assertTrue(loaded, lines)
        self.assertIn("2 saved cases of 1 components agree", lines[0])
        before = self.saved()
        with mock.patch.object(os, "replace", side_effect=OSError("interrupted")), self.assertRaises(OSError):
            replay.save(self.shop, again=True)
        self.assertFalse(list(self.shop.folder.glob("*.tmp")))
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
        with mock.patch.object(replay, "save") as bulk, contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            replay.main(["save", "shop", "--made-up", "input.json", "--why", "boundary"])
        bulk.assert_not_called()
        with self.assertRaisesRegex(SystemExit, "single file name"):
            replay.save_made_up(self.shop, "group/case", "boundary", {})
        count, missed = replay.unnoticed(self.shop)
        self.assertEqual((count, [(c.line, c.what) for c in missed]), (15, [(6, "100 changed")]))  # no order comes to 101
        said = replay.save_made_up(self.shop, "a-little-over", "the discount starts above 100", {"count": 1, "each": 101})
        self.assertEqual(said, 'replays/shop/made-up-a-little-over.json: is this answer right? {"total": 91}')
        self.assertEqual(replay.unnoticed(self.shop)[1], [])
        replay.save(self.shop, again=True)
        self.assertEqual(self.saved()["made-up/a-little-over"]["why"], "the discount starts above 100", "no record could bring it back")

    def test_kept_tests_must_be_distinct_and_cover_the_remaining_changes(self):
        replay.save(self.shop)
        with self.assertRaisesRegex(SystemExit, "no deliberate changes"):
            replay.unnoticed(self.shop, ["recipt"])
        missed = replay.unnoticed(self.shop, ["receipt"])[1]
        self.assertEqual([c.function.__name__ for c in missed], ["price", "receipt", "receipt", "receipt"])
        first, second, *_ = missed
        a, b = ("test_shop.py::Bills.test_a", "Bills.test_a"), ("test_shop.py", "Bills.test_b")
        c, d = ("test_receipts.py", "Orders.test_it"), ("test_slow.py", "Till.test_all")
        noticed = [{a: [], b: []}, {c: [], d: []}, {a: [first, second], b: [second]}, {c: [second]}, {d: []}]  # both groups first run unchanged
        with mock.patch.object(replay, "tests_that_notice", side_effect=noticed) as run:
            self.assertEqual(replay.only_these([a[0], b[0]], ["test_receipts.py", "test_slow.py"], missed), {a: [first], b: []})
        self.assertEqual([call.args[1] for call in run.call_args_list], [[], [], missed, [first, second], [first]])  # then each on what is left
        with mock.patch.object(replay, "tests_that_notice", side_effect=[{a: []}, {("./test_shop.py::Bills", "Bills.test_a"): []}]):
            with self.assertRaisesRegex(SystemExit, "to remove and as one to keep"):
                replay.only_these([a[0]], ["./test_shop.py::Bills"], missed)

    def test_a_test_that_fails_hangs_or_no_longer_runs_on_a_change_has_noticed_it(self):
        owner = threading.get_ident()

        def render():
            self.assertEqual(threading.get_ident(), owner)  # it edits a syntax tree that the changes share
            return "def ask(): pass"

        change, runs = SimpleNamespace(file=self.folder / "asked.py", module=render, line=1), []

        def run(argv, **_):
            code, *statuses = runs.pop(0)
            if statuses != ["never started"]:
                Path(argv[-2]).with_name("events.jsonl").write_text("".join(
                    json.dumps({"end": {"name": f"test_m.C.test_{n}", "status": status}}) + "\n" for n, status in enumerate(statuses, 1)))
            return SimpleNamespace(returncode=code, stderr="no sandbox")

        with mock.patch.object(replay.subprocess, "run", side_effect=run):
            for result, names in (((0, "passed", "passed"), []), ((1, "failed", "passed"), ["C.test_1"]), ((124, "passed"), ["C.test_2"]),
                                  ((1,), ["C.test_1", "C.test_2"]), ((0, "skipped", "passed"), [])):
                runs[:] = [(0, "passed", "passed"), result]
                with self.subTest(result=result):
                    found = replay.tests_that_notice(["test_m.py"], [change], jobs=1)
                    self.assertEqual(found, {("test_m.py", name): [change] * (name in names) for name in ("C.test_1", "C.test_2")})
            for unchanged in ((1, "failed"), (0, "skipped"), (0,), (1, "never started")):
                runs[:] = [unchanged]
                with self.subTest(unchanged=unchanged), self.assertRaises(SystemExit):
                    replay.tests_that_notice(["test_m.py"], [change], jobs=1)

    def test_a_comparison_runs_each_test_on_the_unchanged_code_once(self):
        first, second = [SimpleNamespace(file=self.folder / f"{name}.py", module=lambda name=name: name, line=1) for name in ("first", "second")]
        noticed, started, broken = {}, [], set()

        def run(argv, **_):
            test, show = argv[-1], argv[argv.index("--chdir") - 1]
            change = Path(show).stem if "changed.py" in " ".join(argv) else None
            started.append((test, change))
            failed = test in broken or change in noticed.get(test, ())
            Path(argv[-2]).with_name("events.jsonl").write_text(json.dumps({"end": {"name": test + ".T.test_it", "status": "failed" if failed else "passed"}}))
            return SimpleNamespace(returncode=int(failed), stderr="")

        def compare(tests, kept, missed):
            started.clear()
            found = replay.only_these(tests, kept, missed)
            return {test: [change.file.stem for change in some] for (test, _), some in found.items()}
        tests, kept = ["test_a0.py", "test_a1.py"], ["test_k0.py", "test_k1.py"]
        once, changed = [(name[:-3], None) for name in (*tests, *kept)], [(name[:-3], c) for name in tests for c in ("first", "second")]
        with mock.patch.object(replay.subprocess, "run", side_effect=run):
            self.assertEqual(compare(tests, kept, []), {name: [] for name in tests})
            self.assertCountEqual(started, once)  # also the kept ones, although there is nothing left to notice
            noticed.update(test_a0=["first", "second"], test_a1=["second"], test_k0=["first", "second"])
            self.assertEqual(compare(tests, kept, [first, second]), {name: [] for name in tests})
            self.assertCountEqual(started, [*once, *changed, ("test_k0", "first"), ("test_k0", "second")])  # the others have nothing to do
            noticed["test_k0"] = ["second"]
            self.assertEqual(compare(tests, kept, [first, second]), {"test_a0.py": ["first"], "test_a1.py": []})
            self.assertCountEqual(started, [*once, *changed, ("test_k0", "first"), ("test_k0", "second"), ("test_k1", "first")])
            with self.assertRaisesRegex(SystemExit, "to remove and as one to keep"):
                compare(tests, ["./test_a0.py"], [first])
            broken.add("test_k1")
            with self.assertRaisesRegex(SystemExit, "test_k1.py: its tests must run and pass"):
                compare(tests, kept, [])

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

    def test_changed_code_that_grows_without_end_gets_only_so_much_memory(self):
        limits = lambda: replay.resource.getrlimit(replay.resource.RLIMIT_DATA)
        before, size = limits(), 128 << 20
        limit = min(size, before[0]) if before[0] != replay.resource.RLIM_INFINITY else size
        replay.save(self.shop)
        change = next(replay.changes(self.shop, list(replay.cases(self.shop).values())))
        original = change.function.__code__
        # One bounded request, even if the guard itself is missing.
        with mock.patch.object(replay, "ROOM", size), self.assertRaisesRegex(RuntimeError, "leave the change"), change:
            self.assertEqual(limits(), (limit, before[1]))
            with mock.patch.object(replay, "ROOM", 2**40), change:
                self.assertEqual(limits()[0], limit, "a stricter limit stays")
            grows = SimpleNamespace(answer=lambda _: bytes(size + 4096))
            self.assertEqual(replay.ask(grows, {})["raises"], "MemoryError")
            raise RuntimeError("leave the change")
        self.assertEqual(limits(), before)
        self.assertIs(change.function.__code__, original)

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

    def test_a_history_that_can_not_be_read_is_no_success(self):
        replay.save(self.shop)
        component, unread = self.folder / "replays/shop/component.py", 'def history():\n    raise RuntimeError("no ledger")\n    yield\n'
        for text, code, said in ((COMPONENT, 0, "shop: 4 records agree"), (COMPONENT + unread, 3, "shop: not run, RuntimeError: no ledger")):
            component.write_text(text)
            with self.subTest(said), mock.patch.object(replay, "ProcessPoolExecutor", return_value=contextlib.nullcontext(SimpleNamespace(map=map))), \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(replay.main(["run", "--history", "--outcomes", str(self.folder / "outcomes.json")]), code)
            self.assertIn(said, out.getvalue())
            run = SimpleNamespace(doc={})
            run_evidence.Run.saved_replays(run, self.folder / "outcomes.json", code)
            self.assertEqual((run.doc["replaySummary"]["complete"], run.doc["replaySummary"]["history"]), (True, "incomplete" if code else "complete"),
                             "the saved cases were all asked")
        run_evidence.Run.saved_replays(run, self.folder / "outcomes.json", -9)
        self.assertFalse(run.doc["replaySummary"]["complete"], "any other end says nothing about them")

    def test_records_that_only_this_machine_had_are_missed_when_they_are_gone(self):
        replay.save(self.shop)
        self.shop.OUTSIDE_GIT = True
        orders = list(self.shop.history())
        for left, said in ((4, False), (3, True), (3, False), (4, False)):
            self.shop.history = lambda left=left: iter(orders[:left])
            self.assertEqual("1 records are gone" in "\n".join(replay.history(self.shop)), said, left)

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

    def test_a_list_says_every_change_of_an_entry_s_type_or_number(self):
        for old, new, says in (([1, {"a": True}, 2], [1, {"a": 1}, 3], ['rows: - {"a": true}', "rows: - 2", 'rows: + {"a": 1}', "rows: + 3"]),
                               ([1, 1, 2], [1, 2, 3], ["rows[1]: 1 → 3"]), ([1, 1], [1], ["rows: - 1"]), ([None], [None, None], ["rows: + null"]),
                               ([0, 5], [False, 5], ["rows[0]: 0 → false"]), ([7, 1], [7, 1.0], ["rows[1]: 1 → 1.0"]), ([None], [0], ["rows[0]: null → 0"]),
                               ([4, {"a": 1, "b": [1, 2]}], [{"b": [1, True], "a": 1}, 4], ["rows[1].b[1]: 2 → true"]),
                               ([[1], [2], [2]], [[2], [1], [2]], ["rows: another order"]), ([{"a": 1, "b": 2}], [{"b": 2, "a": 1}], []), ([], [], []),
                               ([None], ["null"], ['rows[0]: null → "null"']), ([1, "a"], ["1", "b"], ["rows: - 1", "rows: - a", 'rows: + "1"', "rows: + b"])):
            with self.subTest(old=old, new=new):
                self.assertEqual(replay.difference({"rows": old}, {"rows": new}), says)
        for size in (20, 40):  # the work grows with the lists, not with their product
            compared = mock.Mock()

            class Entry(int):
                __hash__ = int.__hash__

                def __eq__(self, other):
                    compared()
                    return int(self) == int(other)

            with mock.patch.object(replay, "_written", wraps=replay._written) as written:
                lines = replay.difference([Entry(i) for i in range(size)], [Entry(i + size) for i in range(size)])
            self.assertEqual((len(lines), written.call_count, compared.call_count), (2 * size, 2 * size + 2, 0))


class ExperimentLimits(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.score = self.folder / "oom_score_adj"
        self.score.write_text("500")
        self.enterContext(mock.patch.object(experiment, "SCORE", self.score))
        self.group = self.enterContext(mock.patch.object(experiment, "group"))
        self.enterContext(mock.patch.dict(os.environ))
        os.environ.pop("VERIFY_STEP_RUN", None)
        self.scope("session.scope", "max")
        experiment.require.cache_clear()
        self.addCleanup(experiment.require.cache_clear)

    def scope(self, name, memory, swap=0, together=1, high="max"):
        here = self.group.return_value = self.folder / name
        here.mkdir(parents=True, exist_ok=True)
        for key, value in (("memory.max", memory), ("memory.swap.max", swap), ("memory.oom.group", together), ("memory.high", high)):
            (here / key).write_text(str(value))

    def test_the_whole_command_is_capped_before_bulk_save_or_a_deliberate_change(self):
        for score, args in ((0, ["save", "shop", "--again"]), (800, ["break", "shop", "--tests", "a $b.py"])):
            self.score.write_text(str(score))
            with self.subTest(args=args), mock.patch.object(sys, "argv", ["replay.py", *args]), \
                    mock.patch.object(os, "execvp", side_effect=FileNotFoundError) as launch, mock.patch.object(replay, "components") as load:
                with self.assertRaisesRegex(SystemExit, "Cannot start an experiment"):
                    replay.main()
                load.assert_not_called()
                exe, command = launch.call_args.args
                self.assertEqual(exe, "systemd-run")
                self.assertEqual(command[-len(args):], args)
                for setting in ("--user", "--scope", "--slice-inherit", "--expand-environment=no", "MemoryMax=1073741824", "MemorySwapMax=0",
                                "OOMPolicy=kill", "RuntimeMaxSec=60s", "TimeoutStopSec=2s", "--check"):
                    self.assertIn(setting, command)
                self.assertEqual(command[command.index("choom") + 2], str(max(500, score)))
        for args in (["run"], ["save", "shop", "id", "--why", "correct"], ["save", "shop", "id", "--made-up", "input", "--why", "new"]):
            with self.subTest(args=args), mock.patch.object(sys, "argv", ["replay.py", *args]), \
                    mock.patch.object(replay, "components", side_effect=ValueError("loading")), mock.patch.object(experiment, "bounded") as check:
                with self.assertRaisesRegex(ValueError, "loading"):
                    replay.main()
                check.assert_not_called()

    def test_a_script_cannot_swap_code_or_start_trial_workers_outside_a_budget(self):
        change = replay.Change(self.scope.__func__, self.setUp.__code__, 1, "example", None)
        before = change.function.__code__
        with self.assertRaisesRegex(SystemExit, "experiment.py"), change:
            self.fail("changed code ran")
        self.assertIs(change.function.__code__, before)
        with mock.patch.object(replay, "ThreadPoolExecutor") as workers, self.assertRaisesRegex(SystemExit, "experiment.py"):
            replay.tests_that_notice([], [])
        workers.assert_not_called()
        name = "itl-experiment-123.scope"
        for memory, swap, together in (("max", 0, 1), (2**31, 0, 1), (2**30, 1, 1), (2**30, 0, 0), ("bad", 0, 1)):
            self.scope(name, memory, swap, together)
            with self.subTest(memory=memory, swap=swap, together=together), self.assertRaises(SystemExit):
                experiment.require()
        self.scope(name, 2**30)
        self.score.write_text("0")
        with self.assertRaisesRegex(SystemExit, "kill order"):
            experiment.require()
        self.score.write_text("500")
        experiment.require()

    def test_a_queued_job_keeps_its_own_budget_and_an_existing_limit_is_never_escaped(self):
        self.scope("vjob-test-1.scope", 2**32, together=0)
        self.score.write_text("1000")
        self.assertTrue(experiment.bounded())
        self.scope("vjob-test-1.scope", "max")
        with self.assertRaises(SystemExit):
            experiment.bounded()
        self.scope("session.scope", 1024)
        with self.assertRaisesRegex(SystemExit, "outside"):
            experiment.bounded()
        self.scope("session.scope", "max")
        os.environ["VERIFY_STEP_RUN"] = "fixture"
        with self.assertRaisesRegex(SystemExit, "outside"):
            experiment.bounded()
        self.group.side_effect = OSError("unreadable")
        with self.assertRaisesRegex(SystemExit, "Cannot verify"):
            experiment.bounded()

    # guards: esc-ce5bbb2d64e54aaeb935279aa99f71bb
    def test_an_agent_with_the_memory_limit_starts_an_experiment_under_the_tighter_one(self):
        ours, limit = f"app.slice/{python_limit_start.UNIT}{'0a' * 12}.scope", python_limit_start.LIMIT
        self.scope(ours, limit)
        own = lambda folder, name: (self.folder / folder.removeprefix("/sys/fs/cgroup/") / name).read_text()
        with mock.patch.object(python_limit_start, "group", return_value="/" + ours), mock.patch.object(python_limit_start, "read", own):
            self.assertTrue(python_limit_start.limited(), "these are the limits that an agent's script gets")
        real, seen = Path.read_text, {"/proc/self/cgroup": f"0::/{ours}\n", "/proc/self/oom_score_adj": "500"}
        fake = lambda path, *how: seen.get(str(path)) or real(self.folder / str(path).removeprefix("/sys/fs/cgroup/"), *how)
        payload = ["made-up", "a $b"]
        for args, tail in ((["--", *payload], payload), *((args, [sys.executable, "-B", str(replay.ROOT / "lib/tools/replay.py"), *args])
                                                          for args in (["break", "shop", "--tests", "a.py"], ["save", "shop"]))):
            tool = experiment if tail is payload else replay
            with self.subTest(args=args), mock.patch.object(sys, "argv", [tool.__file__, *args]), mock.patch.object(Path, "read_text", fake), \
                    mock.patch.object(os, "execvp", side_effect=FileNotFoundError) as launch, mock.patch.object(replay, "components") as load:
                with self.assertRaisesRegex(SystemExit, "Cannot start an experiment scope"):
                    replay.main() if tool is replay else runpy.run_path(tool.__file__, run_name="__main__")
                (exe, command), = (call.args for call in launch.call_args_list)
                self.assertEqual((exe, command[command.index("--check") + 1:]), ("systemd-run", tail))
                self.assertTrue({"MemoryMax=1073741824", "MemorySwapMax=0", "RuntimeMaxSec=60s"} < set(command))
                load.assert_not_called()
        with self.assertRaisesRegex(SystemExit, "experiment.py"):  # a script that only imports it is told how to start
            experiment.require()
        near = python_limit_start.UNIT
        for name, limits in (("app.slice/session.scope", {}), (f"app.slice/{near}1.scope", {}), (ours.replace(".scope", ".service"), {}),
                             (ours.replace("app", "user"), {}), (ours, {"memory": limit // 2}), (ours, {"memory": 2 * limit}),
                             (ours, {"swap": 1}), (ours, {"together": 0}), (ours, {"high": limit // 2})):
            self.scope(name, **{"memory": limit, **limits})
            with self.subTest(name=name, limits=limits), self.assertRaisesRegex(SystemExit, "outside"):
                experiment.bounded()
        self.scope(ours, limit)
        os.environ["VERIFY_STEP_RUN"] = "fixture"
        with self.assertRaisesRegex(SystemExit, "outside"):
            experiment.bounded()


class HistoricalCode(unittest.TestCase):
    def repository(self):
        """A temporary repository that the replays take for theirs, and what writes files there and keeps the whole as a tree."""
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(replay, "ROOT", root))

        def git(*args):
            return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()

        def tree(files):
            for name, text in files.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text)
            git("add", "-A")
            return git("write-tree")

        git("init", "-q")
        tree({f"{folder}/__init__.py": "" for folder in (*replay.CODE, "llm-dlc/tools/factory", "verification")})
        return root, tree

    @cost("tool")
    def test_client_and_verdict_dependencies_come_from_the_requested_revision(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(replay, "ROOT", root))

        def git(*args):
            return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()

        git("init", "-q")
        dependencies = ("engine/python/itl_events.py", "lib/python/slot_permission.py", "examples/schema/result.schema.json")
        for name in (*dependencies, "llm-dlc/tools/agent_client.py", "verification/layout.py",
                     "llm-dlc/tools/writer_projections.py", "llm-dlc/tools/writer_review_inputs.py",
                     "jobs/pipeline.py", "lib/tools/replay.py", "examples/tools/build.py"):
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("old")
        git("add", ".")
        revision = git("write-tree")
        for name in (*dependencies, "llm-dlc/tools/factory/__init__.py", "factory/clients/agent_client.py",
                     "factory/rules/__init__.py", "factory/rules/files.py", "factory/rules/landings.py", "factory/rules/reviews.py"):
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("current")
        with replay.code_of(revision) as code:
            for name in dependencies:
                self.assertEqual((code / name).read_text(), "old")
            self.assertIn("import agent_client", (code / "factory/clients/agent_client.py").read_text())
            self.assertIn("import writer_projections", (code / "factory/rules/landings.py").read_text())
            self.assertIn("import writer_review_inputs", (code / "factory/rules/reviews.py").read_text())
            self.assertEqual((code / "factory/rules/files.py").read_text(), "current")

    # guards: esc-e8c1bcb159344a5a8c9cd2f7d1d328d7
    def test_a_component_cannot_answer_from_a_checkout_that_it_was_not_given(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(replay, "REPLAYS", folder / "replays"))
        self.enterContext(mock.patch.object(sys, "path", list(sys.path)))
        for name, line in (("given", "code: Path"), ("own", "code = Path(__file__).resolve().parents[2]")):
            (folder / "replays" / name).mkdir(parents=True)
            (folder / "replays" / name / "component.py").write_text(f"from pathlib import Path\n{line}\n")
        # A module that the runner has loaded before stays in place of the one that is asked.
        (folder / "replays/loaded").mkdir()
        (folder / "replays/loaded/component.py").write_text("import made_up_rule\nWATCH = [made_up_rule]\n")
        today = mock.Mock(__file__=str(folder / "jobs/made_up_rule.py"))
        self.enterContext(mock.patch.dict(sys.modules, made_up_rule=today))
        for code, broken in ((folder / "asked", {"own", "loaded"}), (folder, set())):
            self.assertEqual({c.name for c in replay.components(code=code) if c.broken and "another checkout" in c.broken}, broken)
            self.assertEqual({c.name for c in replay.components(code=code) if c.broken}, broken)

    # guards: esc-64256e71b49d4f52858b5975488e3fc9
    @cost("tool")
    def test_a_moved_engine_and_the_viewers_policy_come_from_the_requested_revision(self):
        _, tree = self.repository()
        client, moved, policy = "engine/python/itl_events.py", "core/engine/python/itl_events.py", "llm-dlc/site/policy.json"
        setup = "projects/java-proof-workflow/workloads/setup.py"    # where an old name in jobs/ leads
        before = tree({client: "the client", policy: "old"})
        after = tree({client: "a forward", moved: "the client", policy: "new", setup: "the setup tool"})
        for revision, expected in ((before, {client: "the client", policy: "old"}),
                                   (after, {client: "a forward", moved: "the client", policy: "new", setup: "the setup tool"})):
            with replay.code_of(revision) as code:
                self.assertEqual({name: (code / name).read_text() for name in (client, moved, policy, setup) if (code / name).exists()}, expected)

    @cost("tool")
    def test_a_fresh_process_answers_with_the_requested_module_and_not_with_its_own(self):
        """Making the copy must load none of today's tools, as an adapter would then get those."""
        root, tree = self.repository()
        revision = tree({"lib/tools/run_evidence.py": "answer = 'the requested one'\n",
                         "replays/probe/component.py": "import run_evidence\nWATCH = [run_evidence]\n"})
        child = """if True:
            import sys
            from pathlib import Path
            # Like the launcher, load the driver without importing this checkout's build package.
            import importlib.util
            spec = importlib.util.spec_from_file_location("replay", sys.argv[1])
            replay = importlib.util.module_from_spec(spec)
            sys.modules["replay"] = replay
            spec.loader.exec_module(replay)
            replay.ROOT = Path(sys.argv[2])
            replay.REPLAYS = replay.ROOT / "replays"
            with replay.code_of(sys.argv[3]) as code:
                component, = replay.components(code=code)
                print(component.broken or component.run_evidence.answer)"""
        said = subprocess.check_output([sys.executable, "-I", "-c", child, replay.__file__, str(root), revision], text=True)
        self.assertEqual(said, "the requested one\n")

    @cost("tool")
    def test_a_moved_tool_comes_from_the_requested_revision_too(self):
        """The old name of the requested revision leads to that revision's build/, also where today's has the same names."""
        from factory.services import rehearse_checks

        root, tree = self.repository()
        name = "lib/tools/run_evidence.py"
        revision = tree({name: rehearse_checks.left(name), "build/__init__.py": "", "build/checks/run_evidence.py": "answer = 'the requested one'\n",
                         "replays/probe/component.py": "import run_evidence\nWATCH = [run_evidence]\n"})
        (root / "build/checks/run_evidence.py").write_text("answer = 'today'\n")
        child = """if True:
            import sys
            from pathlib import Path
            # Like the launcher, load the driver without importing this checkout's build package.
            import importlib.util
            spec = importlib.util.spec_from_file_location("replay", sys.argv[1])
            replay = importlib.util.module_from_spec(spec)
            sys.modules["replay"] = replay
            spec.loader.exec_module(replay)
            sys.path.insert(0, sys.argv[2])
            replay.ROOT = Path(sys.argv[2])
            replay.REPLAYS = replay.ROOT / "replays"
            with replay.code_of(sys.argv[3]) as code:
                component, = replay.components(code=code)
                print(component.broken or component.run_evidence.answer)"""
        said = subprocess.check_output([sys.executable, "-I", "-c", child, replay.__file__, str(root), revision], text=True)
        self.assertEqual(said, "the requested one\n")

    # guards: esc-caeba48f324248208620d6b04485a0dc
    def test_direct_launch_resolves_sibling_checks_without_leaking_root_or_script_dir(self):
        path = Path(replay.__file__).resolve()
        root, here = path.parents[2], path.parent
        source = compile(path.read_text(), str(path), "exec")
        stdlib = [entry for entry in sys.path if entry and not Path(entry).resolve().is_relative_to(root)]

        class _Resolved(BaseException):
            def __init__(self, origin):
                self.origin = origin

        for argv, target in ((["review", "--from", "@-"], "test_costs"),
                             (["break", "cycles"], "experiment"),
                             (["save", "cycles"], "experiment")):
            with self.subTest(argv=argv):
                class _Probe:
                    def find_spec(self, name, search_path=None, target_mod=None):
                        if name in (target, f"build.checks.{target}"):
                            sys.meta_path.remove(self)
                            spec = importlib.util.find_spec(name)
                            if spec is not None:
                                raise _Resolved(spec.origin)
                        return None

                probe = _Probe()
                with (mock.patch.object(sys, "path", [str(here), *stdlib]),
                      mock.patch.object(sys, "argv", [str(path), *argv]),
                      mock.patch.object(sys, "meta_path", [probe, *sys.meta_path]),
                      mock.patch.object(sys, "addaudithook"),
                      mock.patch.dict(sys.modules)):
                    for mod in list(sys.modules):
                        if mod in (target, "build") or mod.startswith("build."):
                            sys.modules.pop(mod, None)
                    with self.assertRaises(_Resolved) as caught:
                        exec(source, {"__name__": "__main__", "__file__": str(path)})
                    self.assertEqual(Path(caught.exception.origin).resolve(), here / f"{target}.py")
                    self.assertNotIn(str(here), sys.path)

        with (mock.patch.object(sys, "path", list(stdlib)),
              mock.patch.object(sys, "addaudithook")):
            exec(source, {"__name__": "replay", "__file__": str(path)})
            self.assertNotIn(str(root), sys.path)
            self.assertNotIn(str(here), sys.path)


class HistoryInputs(unittest.TestCase):
    def component(self, name):
        self.enterContext(mock.patch.object(sys, "path", list(sys.path)))
        self.enterContext(mock.patch.dict(sys.modules))
        item, = replay.components([name])
        self.assertIsNone(item.broken)
        return item

    # guards: esc-949bbd73417b464bb95e26119e8f310e
    def test_job_starts_need_the_shared_runner_history(self):
        starts = self.component("starts")
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        main, private = root / "main", root / "private"
        (main / ".jj/repo").mkdir(parents=True)
        (private / ".jj").mkdir(parents=True)
        (private / ".jj/repo").write_text("../../main/.jj/repo")
        (private / "verification/.state/attempts").mkdir(parents=True)
        with self.assertRaises(FileNotFoundError):
            starts.runner_root(private)
        (main / "verification/.state/attempts").mkdir(parents=True)
        self.assertEqual(starts.runner_root(private), main)
        self.assertEqual(starts.runner_root(main), main)

    # guards: esc-ee2ef12534e7486dafef5870229e710d
    def test_linear_landings_need_the_selected_request_and_certified_head(self):
        moves = self.component("moves")
        before, original, after, tree = (c * 40 for c in "abcd")
        request = "e" * 64
        receipt = dict(schema="itl-commit-writer/v1", kind="CommitLanded", state="accepted", phase=None,
                       submission="land-candidate/" + original, before=before, after=after, candidate=after,
                       tree=tree, parents=[before], pairReplay=dict(version=1, original=original, request=request),
                       evidence=dict(checkedBase=before, candidate=after, tree=tree, integrity=dict(status="passed", errors=0)))
        self.assertEqual(moves.movement("event", original, request, receipt), "merge")
        for head, wanted in ((before, request), (original, "f" * 64)):
            with self.assertRaises(ValueError):
                moves.movement("event", head, wanted, receipt)
        del receipt["pairReplay"]
        with self.assertRaises(ValueError):
            moves.movement("event", original, request, receipt)
        receipt["parents"].append(original)
        self.assertEqual(moves.movement("event", original, None, receipt), "merge")

    # guards: esc-655e96a94f5c4d67b797a97c2eb4bd9f
    def test_random_method_counts_are_distinct_from_claim_verdicts(self):
        experiments = self.component("experiments")
        path = "verification/experiments/proof-01-arithmetic/runs/sample/random-example/summary.json"
        data = dict(rows=[dict(answers={"never empty: violation": 1})], wrong=[])
        self.assertEqual(experiments.own(path, data), set())
        for bad in (dict(data, wrong=["unexpected"]), dict(data, rows=[]), dict(rows=data["rows"])):
            with self.assertRaises(ValueError):
                experiments.own(path, bad)
        self.assertEqual(experiments.own("result.json", {"answers": {"one": {"fix": {"strict": {"verdict": "refuted"}}}}}), {"one"})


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
