"""Small deterministic controls for bounded inventory processing. The Work checks live in test_result_inventory."""
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from jobs import result_inventory as inv, result_scale_lab as lab


class Listing(unittest.TestCase):
    def test_listing_and_entry_limits_include_terminators_only_in_the_total(self):
        row = b"100644 blob " + b"a" * 40 + b"\tverification/results/card/result.json"
        raw = (row + b"\0") * 2
        with patch.object(inv, "MAX_LIST", len(raw)), patch.object(inv, "MAX_ENTRY", len(row)):
            self.assertEqual(len(list(inv._entries(io.BytesIO(raw)))), 2)
            for bad in (raw + b"x", row + b"x\0", raw[:-1]):
                with self.assertRaises(inv.Incomplete):
                    list(inv._entries(io.BytesIO(bad)))

    def test_a_name_across_blocks(self):
        prefix = b"100644 blob " + b"a" * 40 + b"\t"
        first = prefix + b"a" * (65530 - len(prefix))
        second = prefix + b"b"
        entries = list(inv._entries(io.BytesIO(first + b"\0" + second + b"\0")))
        self.assertEqual([p for p, *_ in entries], [first.split(b"\t")[1].decode(), "b"])


class Store:
    """Only Git metadata and body delivery are stand-ins. Vary the last observation."""
    root = Path("unused")

    def __init__(self, count=5, *, change=None, missing=False):
        self.listing = [(inv.layout.RESULTS, "040000", "tree", "a" * 40)]
        self.objects, self.reads, self.queries = {}, [], []
        self.fault = None
        for n in range(count):
            for path, raw in lab._documents(n, 4096):
                if path.endswith("/result.json"):
                    if change and n == count - 1:
                        raw = change(raw)
                    self.last = inv.git_objects.git_blob_id(raw, 40)
                    self.objects[self.last] = raw
                    oid = self.last
                else:
                    if missing and n == count - 1:
                        continue
                    oid = inv.git_objects.git_blob_id(raw, 40)
                self.listing.append((path, "100644", "blob", oid))

    def ref(self, _):
        return None

    def call(self, *args, data):
        if args != ("cat-file", "--batch-check"):
            raise AssertionError(args)
        ids = data.decode().splitlines()
        self.queries.append(len(ids))
        return "".join(f"{oid} blob {len(self.objects[oid])}\n" for oid in ids).encode()

    def blobs(self, root, todo):
        self.reads.append(len(todo))
        for oid, size in todo:
            raw = self.objects[oid]
            if oid == self.last and self.fault == "short":
                return
            if oid == self.last and self.fault == "changed":
                raw = raw[:-1] + b"!"
            yield oid, size, raw
        if oid == self.last and self.fault == "exit":
            raise InterruptedError("last Git process failed after its last blob")

    def project(self):
        with patch.object(inv, "PAGE", 2), patch.object(inv.commit_writer, "Authority", return_value=self), \
             patch.object(inv, "_select", return_value={"tree": "b" * 40}), \
             patch.object(inv, "_listing", return_value=self.listing), patch.object(inv.git_objects, "blobs", self.blobs):
            return inv.project(self.root, b"", inv.Pin("fixture", "", "", "clear"))


class Limits(unittest.TestCase):
    def refused(self, store, reason=None, state="incomplete"):
        answer = store.project()
        self.assertEqual(answer["state"], state)
        self.assertNotIn("documents", answer)
        self.assertNotIn("scope", answer)
        if reason:
            self.assertIn(reason, answer["reason"])

    def test_pages_and_preflight(self):
        for count, pages in ((2, [2]), (3, [2, 1]), (5, [2, 2, 1])):
            store = Store(count)
            answer = store.project()
            self.assertEqual(answer["state"], "complete")
            self.assertEqual(answer["receiptPages"], len(pages))
            self.assertEqual(store.queries, pages)
            self.assertEqual(store.reads, pages)

    def test_exact_byte_and_count_budgets_and_one_over(self):
        for name, limit in (("MAX_JOBS", 5), ("MAX_NAMES", 5), ("MAX_INPUT", 5 * 4096), ("MAX_RECEIPT", 4096)):
            with self.subTest(name=name):
                with patch.object(inv, name, limit):
                    self.assertEqual(Store().project()["state"], "complete")
                with patch.object(inv, name, limit - 1):
                    store = Store()
                    self.refused(store)
                    self.assertEqual(store.reads, [])

    def test_late_oversize_is_known_before_reading_bodies(self):
        store = Store(change=lambda raw: raw + b" ")
        with patch.object(inv, "MAX_RECEIPT", 4096):
            self.refused(store, "receipt budget")
            self.assertEqual(store.queries, [2, 2, 1])
            self.assertEqual(store.reads, [])

    def test_retained_fields_are_charged_separately(self):
        def move(raw):
            doc = json.loads(raw)
            doc["summary"] = doc["environment"].pop("cpuModel")
            return json.dumps(doc).encode()
        small = Store().project()["retainedBytes"]
        with patch.object(inv, "MAX_RETAINED", small):
            self.assertEqual(Store().project()["state"], "complete")
            self.refused(Store(change=move), "retained row budget")
        with patch.object(inv, "MAX_RETAINED", small - 1):
            self.refused(Store(), "retained row budget")

    def test_output_limit_includes_utf8_and_final_newline(self):
        answer = Store().project()
        total = sum(len(raw) for raw in answer["documents"].values())
        self.assertEqual(total, answer["indexBytes"])
        with patch.object(inv, "MAX_OUTPUT", total):
            self.assertEqual(Store().project()["documents"], answer["documents"])
        with patch.object(inv, "MAX_OUTPUT", total - 1):
            self.refused(Store(), "index budget")

    def test_last_page_corrupt_or_incomplete_then_retry(self):
        expected = Store().project()
        for fault in ("short", "exit", "changed"):
            store = Store()
            store.fault = fault
            self.refused(store)
            self.assertEqual(store.reads, [2, 2, 1])
            store.fault = None
            self.assertEqual(store.project(), expected)

    def test_last_record_cannot_be_replaced_by_earlier_rows(self):
        for change, reason in ((lambda raw: b"{", "malformed-receipt"),
                               (lambda raw: raw.replace(b"card-0004", b"card-9999"), "receipt-id-mismatch")):
            store = Store(change=change)
            self.refused(store, reason, "discrepancy")
            self.assertEqual(store.reads, [2, 2, 1])

    def test_missing_spec_stays_a_discrepancy(self):
        store = Store(missing=True)
        self.refused(store, "receipt-without-spec", "discrepancy")
        self.assertEqual(store.reads, [])

    def test_absent_and_empty_have_distinct_answers(self):
        empty = Store(0)
        self.assertEqual(empty.project()["state"], "complete")
        self.assertEqual(list(empty.project()["documents"]), ["verification/results/index.json"])
        empty.listing.clear()
        self.assertEqual(empty.project()["state"], "absent")
        self.assertEqual(empty.project()["documents"], {})
