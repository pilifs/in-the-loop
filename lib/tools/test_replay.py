"""How recorded runs become saved cases and what a difference looks like (replay.py), on a small shop."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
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

    def test_the_fewest_small_records_stand_for_every_branch_without_what_the_code_does_not_use(self):
        replay.save(self.shop)
        self.assertEqual({key: case["input"] for key, case in self.saved().items()},
                         {"order 2": {"count": 4, "each": 5, "voucher": "WINTER"}, "order 3": {"count": 11, "each": 10}})
        self.assertRegex(replay.run()[0][0], "2 saved cases of 1 components agree")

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
        self.assertEqual(replay.known(self.shop), {"vouchers have ended": ["order 1"]})  # not saved, but explained
        self.assertRegex(replay.history(self.shop)[0], "1 records agree, 3 differ for a known reason")

    def test_the_record_of_a_defect_stays_whole_until_the_code_gives_the_right_answer(self):
        note = replay.save_one(self.shop, "order 0", "charged without shipping", {"total": 8})
        self.assertIn("answers otherwise", note)
        self.assertEqual(self.saved()["order 0"]["input"]["note"], "leave it at the door")
        self.shop.WATCH[0].price.__code__ = (lambda order: {"total": order["count"] * order["each"] + 2}).__code__
        replay.save_one(self.shop, "order 0", "charged without shipping", {"total": 8})
        self.assertEqual(self.saved()["order 0"]["input"], {"count": 2, "each": 3})

    def test_a_deliberate_change_that_no_case_notices_is_listed(self):
        replay.save(self.shop)
        count, missed = replay.unnoticed(self.shop)
        self.assertEqual((count, [(c.line, c.what) for c in missed]), (15, [(6, "100 changed")]))  # no order comes to 101

    def test_a_test_can_go_when_the_tests_that_stay_notice_the_rest_and_code_around_the_decision_can_be_named(self):
        replay.save(self.shop)
        missed = replay.unnoticed(self.shop, ["receipt"])[1]
        self.assertEqual([c.function.__name__ for c in missed], ["price", "receipt", "receipt", "receipt"])  # no case goes through a receipt
        first, second, *_ = missed
        with mock.patch.object(replay, "tests_that_notice", lambda tests, missed: {t: [c for c in missed if c in seen] for t, seen in tests.items()}):
            self.assertEqual(replay.only_these({"old": [first, second], "older": [second]}, {"stays": [second]}, missed), {"old": [first]})

    def test_a_replay_may_not_act_and_code_that_never_ends_is_given_up(self):
        for given in ({"count": 1, "each": 1, "start": True}, {"count": 1, "each": 1, "write": str(self.folder / "shop.py")}):
            with self.assertRaisesRegex(replay.Refused, "may not start a process, use the network or change a file"):
                replay.ask(self.shop, given)
        self.assertEqual((self.folder / "shop.py").read_text(), SHOP)
        self.assertEqual(replay.ask(self.shop, {"count": 1, "each": float("inf")})["raises"], "TimeoutError")

    def test_no_history_and_code_that_does_not_load_are_not_run_rather_than_fine(self):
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
        self.assertEqual(replay.difference({"rows": [{"state": "open"}, 2]}, {"rows": [{"state": "closed"}, 2]}), ["rows[0].state: open → closed"])
        self.assertEqual(json.loads(json.dumps(replay.plain({1: ("a",)}))), {"1": ["a"]})


if __name__ == "__main__":
    unittest.main()
