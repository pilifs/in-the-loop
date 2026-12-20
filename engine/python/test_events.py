"""Ordered history imports, independent of any domain or external tool."""
import json
import unittest

from itl_events import Events, event


class Batches(unittest.TestCase):
    def setUp(self):
        self.groups = []
        self.history = Events()
        self.history._call = self.record

    def record(self, command, *, raw):
        self.assertEqual(command, "append")
        self.assertLessEqual(len(raw), 8 * 1024 * 1024)
        rows = json.loads(raw)
        self.groups.append([r["key"] for r in rows])
        return {"added": self.groups[-1]}

    def test_closing_records_stay_together_after_a_full_group(self):
        rows = (event("docs", str(i), "Page", {}) for i in range(4094))
        closing = [event("docs", name, "Complete", {}) for name in ("book", "catalog")]
        added = self.history.append_batches(rows, final=closing)
        self.assertEqual(list(map(len, self.groups)), [4094, 2])
        self.assertEqual(added, [*map(str, range(4094)), "book", "catalog"])
        self.assertEqual(self.history.append_batches([]), [])
        with self.assertRaisesRegex(ValueError, "closing"):
            self.history.append_batches(closing, final=closing * 2048)
        self.assertEqual(len(self.groups), 2)

    def test_mutable_rows_are_frozen_as_they_arrive(self):
        def stream():
            row = event("docs", "0", "Page", {})
            for i in range(5):
                row["key"] = str(i)
                yield row
        self.assertEqual(self.history.append_batches(stream()), list("01234"))

    def test_import_counts_utf8_bytes_including_the_last_append(self):
        text = "🌲" * 240000
        rows = [event("docs", str(i), "Page", {"text": text}) for i in range(18)]
        self.history.append_batches(rows[:16], final=rows[16:])
        self.assertEqual(list(map(len, self.groups)), [8, 8, 2])
        self.assertEqual(self.groups[-1], ["16", "17"])
