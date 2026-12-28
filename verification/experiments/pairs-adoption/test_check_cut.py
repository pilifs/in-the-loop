"""Two readers can agree with one another and still disagree with the fixed list."""
from copy import deepcopy
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path[:0] = [str(Path(__file__).resolve().parents[3]), str(Path(__file__).resolve().parent)]
import check_cut as cut
from factory.base.refs import key


class Reader:
    """Native ask pages of one item, including a final empty page."""

    def __init__(self):
        self.head = key("quiet")
        self.rows = {"DispatchDelivery": [], "DispatchReceipt": []}

    def ask(self, question):
        if "list" in question:
            query = question["list"]
            rows = self.rows[query["keys"]["kind"]]
            page = [r for r in rows if r["seq"] > query["after"]][:1]
            answer = dict(events=page, after=page[-1]["seq"] if page else None)
        else:
            answer = dict(paused=False)
        return dict(head=self.head, seq=10, answers=[answer])

    def issue(self, seq, name, state, steps):
        batch, delivery = key("approval"), key(name)
        actor = cut.itl.agent("codex", name)
        data = dict(batch=batch, owner=key(["codex", name]), route="queue")
        record = dict(id=delivery, inputs=[batch], kind="DispatchDelivery", data=data)
        latest = None
        for number, result in steps:
            latest = key(["receipt", delivery, result])
            receipt = dict(id=latest, kind="DispatchReceipt", actor=actor, inputs=[delivery],
                           data=dict(delivery=delivery, result=result))
            self.rows["DispatchReceipt"].append(dict(seq=number, event=receipt))
        command = dict(selected=True, state=state, answer=latest)
        self.rows["DispatchDelivery"].append(dict(seq=seq, event=record, command=command))
        return dict(data, delivery=delivery, state=state, receipts=[v for _, v in steps])


class Cut(unittest.TestCase):
    def setUp(self):
        left = self.left = Reader()
        left.issue(1, "prior", "completed", [(2, "read"), (3, "acknowledged")])
        held = left.issue(4, "oak", "pending", [])
        late = left.issue(5, "pine", "completed", [(6, "read"), (8, "acknowledged")])
        ready = left.issue(9, "elm", "read", [(10, "read")])
        self.right = deepcopy(left)
        self.hold = dict(batch=key("approval"), window="B1", team="Birch", round="Birch-q1")
        self.plan = dict(head=left.head, seq=10, after=7, lastReceipt=key(["receipt", key("elm"), "read"]),
                         artifacts={name: key(name) for name in ("user", "protected", "dispatch")},
                         deliveries=[ready, held, late], holds=[self.hold])
        self.scan = Mock(return_value=[self.hold])

    def check(self):
        return cut.compare(self.plan, (self.left, self.right), self.scan)

    def test_older_open_and_late_acknowledged_commands_survive_the_cut(self):
        result = self.check()
        self.assertTrue(result["matched"])
        for name, count in (("deliveries", 3), ("receipts", 3), ("holds", 1)):
            self.assertEqual(result[name], dict(expected=count, observed=count, missing=0, extra=0))
        self.scan.assert_called_once_with()
        for text in ("pine", "elm", self.plan["lastReceipt"], "Birch", key("oak")):
            self.assertNotIn(text, json.dumps(result))
        self.plan["lastReceipt"] = key(["receipt", key("pine"), "acknowledged"])
        self.assertFalse(self.check()["matched"])
        self.plan["after"] = 10
        for reader in (self.left, self.right):
            reader.rows["DispatchDelivery"][1]["command"]["state"] = "withdrawn"
        self.assertEqual(self.check()["deliveries"]["observed"], 2)

    def test_equal_totals_cannot_hide_a_different_recipient_receipt_order_or_hold(self):
        _, held, late = self.plan["deliveries"]
        held["owner"], late["owner"] = late["owner"], held["owner"]
        late["receipts"].reverse()
        self.scan.return_value = [dict(self.hold, round="Birch-q2")]
        result = self.check()
        self.assertFalse(result["matched"])
        for name, n in (("deliveries", 2), ("receipts", 2), ("holds", 1)):
            self.assertEqual((result[name]["missing"], result[name]["extra"]), (n, n))
        self.scan.return_value = [self.hold, self.hold]
        self.assertEqual(self.check()["holds"]["extra"], 1)

    def test_a_wrong_reader_a_missing_answer_or_a_different_history_stops_comparison(self):
        for field, value in (("actor", cut.itl.agent("codex", "pine")), ("inputs", [key("pine")]),
                             ("id", key("other receipt"))):
            with self.subTest(field=field), self.assertRaises(cut.Problem):
                self.right = deepcopy(self.left)
                self.right.rows["DispatchReceipt"][-1]["event"][field] = value
                self.check()
        self.right = deepcopy(self.left)
        self.right.rows["DispatchReceipt"].pop()
        with self.assertRaises(cut.Problem):
            self.check()
        self.right = deepcopy(self.left)
        self.right.rows["DispatchReceipt"].pop(0)
        with self.assertRaisesRegex(cut.Problem, "missing read"):
            self.check()
        self.right = deepcopy(self.left)
        self.right.rows["DispatchDelivery"][0]["event"]["data"]["route"] = "paste"
        with self.assertRaisesRegex(cut.Problem, "readers disagree"):
            self.check()

    def test_movement_during_the_scan_or_a_lost_page_cannot_be_reported_as_a_match(self):
        def change():
            self.left.head = key("different head, same sequence")
            return [self.hold]

        self.scan.side_effect = change
        with self.assertRaisesRegex(cut.Problem, "moved"):
            self.check()
        self.scan.assert_called_once_with()
        self.left = deepcopy(self.right)
        with patch.object(self.left, "ask", return_value=dict(head=self.left.head, seq=10,
                                                              answers=[dict(events=[], after=7)])):
            with self.assertRaisesRegex(cut.Problem, "page"):
                self.check()
        self.scan.assert_called_once_with()

    def test_a_failed_protected_scan_never_counts_as_an_empty_list(self):
        self.plan["holds"] = []
        error = cut.subprocess.CalledProcessError(1, "private", stderr=b"private hold")
        with (patch.object(cut, "expected", return_value=self.plan),
              patch.object(cut, "installed", side_effect=lambda plan: self.check()),
              patch.object(sys, "argv", ["check_cut", "private", "--expect", key("plan")]),
              redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()) as errors):
            self.scan.side_effect = error
            self.assertEqual(cut.main(), 3)
            self.scan.assert_called_once_with()
            self.assertFalse(output.getvalue())
            self.assertNotIn("private", errors.getvalue())
            self.scan.side_effect = None
            self.assertEqual(cut.main(), 1)
            self.assertEqual(json.loads(output.getvalue())["holds"]["extra"], 1)
            self.scan.return_value = []
            self.assertEqual(cut.main(), 0)

    def test_the_fixed_list_and_binaries_are_checked_on_the_actual_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "list"
            raw = json.dumps(self.plan).encode()
            path.write_bytes(raw)
            path.chmod(0o600)
            self.assertEqual(cut.expected(path, cut.digest(raw)), self.plan)
            with self.assertRaises(cut.Problem):
                cut.expected(path, key("different"))
            for change in (raw.replace(b'{"head"', b'{"seq":10,"head"'),
                           json.dumps(dict(self.plan, deliveries=2*self.plan["deliveries"])).encode()):
                path.write_bytes(change)
                with self.assertRaises(cut.Problem):
                    cut.expected(path, cut.digest(change))
            files = {name: Path(tmp) / name for name in self.plan["artifacts"]}
            for name, file in files.items():
                file.write_bytes(json.dumps(name).encode())
            files["dispatch"].write_bytes(b"changed")
            with self.assertRaises(cut.Problem):
                cut.verify(self.plan, files, (self.left, self.right), self.scan)
            self.scan.assert_not_called()
            files["dispatch"].write_bytes(b'"dispatch"')
            def change():
                files["protected"].write_bytes(b"new ITL")
                return [self.hold]
            self.scan.side_effect = change
            with self.assertRaises(cut.Problem):
                cut.verify(self.plan, files, (self.left, self.right), self.scan)
            self.scan.assert_called_once_with()
