"""Check public coordinate field identity and path multiplicities independently of the project case."""
from dataclasses import replace
from itertools import combinations
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from targets import exchange_entry, frame_transfer as frame, runtime_jdk
sys.path.append(str(HERE.parents[2] / "lib/tools"))
from cost_tier import cost
sys.path.append(str(Path(__file__).resolve().parents[3] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class PublicExchange(unittest.TestCase):
    @cost("tool")
    def test_coordinate_reads_bind_the_exact_declared_field_and_object(self):
        source = HERE.parents[1] / "650-reference-array-atomics/controls/ExchangeEntry.java"
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([Path(runtime_jdk.build_home()) / "bin/javac", "--release", "21", "-g:none", "-d", tmp, source],
                           capture_output=True, check=True)
            data = (Path(tmp) / "ExchangeEntry.class").read_bytes()
        options = dict(owner="ExchangeEntry", method="take", descriptor="()Ljava/lang/Object;", handle="ELEMENT",
                       array="cells", index="index", returned="Ljava/lang/Object;")
        entry = exchange_entry.bind(data, **options)
        r = frame.Ref("r")
        cell = frame.Cell(frame.Ref("handle"), frame.Ref("mailbox"), 1)
        handle, array, index = [site.member for site in entry.instructions if site.member]
        fields = {(None, handle): cell.handle, (r, array): cell.array, (r, index): 1}
        trace = entry.stacks(r, fields, cell, 2)
        self.assertEqual(trace[0], (0, ()))
        self.assertEqual(trace[-1], (12, (cell.handle, cell.array, 1, None)))
        for changed in ({"method": "otherArray"}, {"method": "otherIndex"},
                        {"method": "mutableIndex", "index": "mutable"}, {"returned": "Ljava/lang/String;"}):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                exchange_entry.bind(data, **{**options, **changed})
        for receiver, heap, target in ((frame.Ref("s"), fields, cell), (r, {**fields, (r, index): True}, cell),
                                       (r, fields, replace(cell, array=frame.Ref("other"))),
                                       (r, fields, replace(cell, index=2))):
            with self.subTest(target=target, receiver=receiver), self.assertRaises(ValueError):
                entry.stacks(receiver, heap, target, 2)

    def test_two_prefixes_can_overlap_an_asymmetric_suffix_in_either_order(self):
        # The left suffix has two labelled steps, the right one. The suffix graph merges
        # private progress but retains which endpoint was reached last.
        graph = {"s": {"L": "l", "R": "r"}, "l": {"L": "ll", "R": "lr"}, "r": {"L": "lr"},
                 "ll": {"R": "left-first"}, "lr": {"L": "right-first"}, "left-first": {}, "right-first": {}}
        for l, r in ((0, 0), (0, 2), (3, 0), (2, 3)):
            ends = {"left-first": 0, "right-first": 0}
            n = l + r + 3
            prefixes = set()
            for positions in combinations(range(n), l + 2):
                order = "".join("L" if i in positions else "R" for i in range(n))
                ends["right-first" if order.endswith("L") else "left-first"] += 1
                prefixes.update(order[:i] for i in range(n + 1))
            counts = exchange_entry.count_orders(graph, "s", (l, r), endpoints=ends)
            self.assertEqual(counts["terminalOrders"], ends)
            self.assertEqual((counts["prefixes"], counts["labelledPrefixEdges"]), (len(prefixes), len(prefixes) - 1))
        for broken in ({**graph, "lr": {}}, {**graph, "r": {"L": "s"}}, {**graph, "extra": {}},
                       {**graph, "l": {"L": "missing"}}, {**graph, "s": {"L": "l"}}):
            with self.subTest(graph=broken), self.assertRaises(ValueError):
                exchange_entry.count_orders(broken, "s", (1, 1), endpoints={"left-first", "right-first"})


if __name__ == "__main__":
    unittest.main()
