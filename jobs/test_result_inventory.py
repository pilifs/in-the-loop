"""The offline projection against the actual collector, relay and pinned script reader, using invented data."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.refs import CONTROL
from jobs import audit, pipeline, result_inventory as inv, result_inventory_lab as lab, script_inventory as scripts
from cost_tier import cost


def collect(root, files):
    """Place only these invented inputs in a scratch folder. Never collect, execute or reindex."""
    with tempfile.TemporaryDirectory(dir=root.parent) as folder, patch.object(pipeline, "ROOT", Path(folder)):
        for path, body in files.items():
            dest = Path(folder) / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(body)
        return {p: pipeline.json_bytes(d) for p, d in pipeline.result_indexes().items()}


def expected():
    """Independent oracle. The two flat rows tie, one duplicated row stays flat, one day and one overflow."""
    def row(job, rel, second=False):
        return dict(id=job, title="Test café", status="passed", summary="An invented result", attention=[],
                    capabilities=["two" if second else "one"],
                    **(dict(purpose="build", case="case-1") if second else {}),
                    links=dict(group="sample"), sourceCommit="a" * 40,
                    finishedAt=None if job == "outside" else "2026-04-03T18:30:00Z",
                    wallSeconds=1.25, peakMemoryBytes=42, estimate={"cores": 1}, host="example", result=rel)
    schema = "verification-results-index/v1"
    data = {
        "index.json": dict(schema=schema, shards=["2026/04/03", "undated"], results=[
            row("20260402-a", "20260402-a/result.json"), row("20260402-b", "20260402-b/result.json")]),
        "2026/04/03/index.json": dict(schema=schema, shard="2026/04/03", results=[
            row("20260403-c", "2026/04/03/20260403-c/result.json", True)]),
        "undated/index.json": dict(schema=schema, shard="undated", results=[row("outside", "undated/outside/result.json")])
    }
    return {"verification/results/" + p: (json.dumps(d, ensure_ascii=False, indent=2) + "\n").encode()
            for p, d in data.items()}


def lookup(files, documents):
    """Only the indexes change. Call the same pinned reader with the same script and spec bytes."""
    supplied = files | documents
    def read(paths):
        return ((p, supplied[p]) for p in paths)
    return scripts._pinned_row(lab.SCRIPT, scripts.scripts(supplied), supplied, read)


@cost("tool")
@unittest.skipUnless(shutil.which("itl"), "needs the existing ITL client")
class Projection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = lab.example()
        # The first receipt pre-dates the start of the relay. No subsequent write touches it.
        earlier = {p: raw for p, raw in cls.files.items() if lab.FIRST in p}
        cls.lab = cls.enterClassContext(lab.history(earlier))
        cls.root = cls.lab.root
        cls.expected = collect(cls.root, cls.files)
        cls.clean = cls.lab.advance(cls.files | cls.expected)
        cls.original_tree = subprocess.check_output(
            ["git", "rev-parse", cls.lab.line + "^{tree}"], cwd=cls.root, text=True).strip()
        cls.bare = cls.lab.advance(cls.files)
        cls.original = inv.project(cls.root, *cls.bare)
        # A stale saved status in the opposite direction can falsely claim a passing source.
        cls.changed = dict(cls.files)
        lab.add(cls.changed, lab.receipt(lab.DAY, "failed", second=True), where="shards")
        cls.stale = cls.lab.advance(cls.changed | cls.expected)
        cls.later = inv.project(cls.root, *cls.stale)
        cls.old = inv.project(cls.root, *cls.clean)

    def refuse(self, frozen, state="incomplete", reason=None):
        answer = inv.project(self.root, *frozen)
        self.assertEqual(answer["state"], state)
        self.assertNotIn("documents", answer)
        if reason:
            self.assertIn(reason, answer["reason"])

    def mutate(self, fn):
        raw, pin = self.bare
        doc = json.loads(raw)
        fn(doc)
        raw = json.dumps(doc).encode()
        self.refuse((raw, replace(pin, prefix_sha256=sha256(raw).hexdigest())))

    @cost("tool")
    def test_exact_collector_output_and_independent_oracle(self):
        self.assertEqual(self.expected, expected())
        self.assertEqual(self.old["documents"], self.expected)
        self.assertEqual(self.original["documents"], self.expected)
        self.assertEqual(self.original["receipts"], 4)
        self.assertEqual(self.original["jobsWithoutResult"], 1)
        self.assertCountEqual(self.original["notes"],
                              ["duplicate-receipt-identical", "mixed-layout", "mixed-layout"])
        self.assertEqual(self.old["scope"]["tree"], self.original_tree)
        self.assertEqual(self.original["scope"]["record"], self.bare[1].record)
        self.assertEqual(self.original["scope"]["renderer"], inv.RENDERER)
        self.assertEqual(self.original["scope"]["indexDigests"],
                         {p: sha256(raw).hexdigest() for p, raw in expected().items()})

    @cost("tool")
    def test_the_existing_audit_locates_the_stale_row(self):
        for result, expected_kinds in ((self.old, []), (self.later, ["index-stale-row"])):
            reader = audit.Audit(self.root, result["scope"]["commit"])
            reader.read_specs()
            reader.read_receipts()
            reader.check_indexes()
            self.assertEqual([d["kind"] for d in reader.discrepancies], expected_kinds)
            self.assertCountEqual([d["kind"] for d in reader.notes], result["notes"])

    @cost("tool")
    def test_clean_script_lookup(self):
        answer = scripts.callers_at(self.root, self.old["scope"]["commit"], lab.SCRIPT)
        actual = lookup(self.files, self.original["documents"])
        self.assertEqual(answer["state"], "complete")
        self.assertEqual({k: answer[k] for k in actual}, actual)
        self.assertEqual(actual["jobReferences"], [dict(job=lab.DAY, status="passed", sourceCommit=lab.SOURCE)])
        self.assertEqual(actual["lastWorkedAt"], lab.SOURCE)
        self.assertEqual(actual["replayCheck"], dict(kind="job", by=lab.DAY, at=lab.SOURCE))

    @cost("tool")
    def test_stale_status_and_return_to_earlier_pin(self):
        self.assertEqual(self.later["documents"], collect(self.root, self.changed))
        self.assertEqual(inv.compare(self.later, self.expected)["changed"],
                         ["verification/results/2026/04/03/index.json"])
        answer = scripts.callers_at(self.root, self.later["scope"]["commit"], lab.SCRIPT)
        self.assertEqual(answer["lastJobStatus"], "passed")
        actual = lookup(self.changed, self.later["documents"])
        self.assertEqual(actual["lastJobStatus"], "failed")
        self.assertEqual(actual["class"], answer["class"])
        self.assertIsNone(actual["lastWorkedAt"])
        self.assertEqual(actual["replayCheck"], dict(kind="none", by=None))
        self.assertEqual(inv.project(self.root, *self.bare), self.original)

    @cost("tool")
    def test_removed_last_shard_row_and_late_earlier_finish(self):
        files = {p: v for p, v in self.files.items() if not p.endswith("/" + lab.DAY + "/result.json")}
        lab.add(files, lab.receipt("aardvark", at="2020-01-01T00:00:00Z"))
        saved = self.expected | collect(self.root, files)
        actual = inv.project(self.root, *self.lab.advance(files | saved))
        self.assertEqual(actual["documents"], collect(self.root, files))
        self.assertEqual(inv.compare(actual, saved)["obsolete"], ["verification/results/2026/04/03/index.json"])
        flat = json.loads(actual["documents"][lab.ROOT_INDEX])
        self.assertEqual(flat["shards"], ["undated"])
        self.assertEqual([row["id"] for row in flat["results"]], [lab.FIRST, lab.SECOND, "aardvark"])

    @cost("tool")
    def test_nested_files_are_not_receipts_and_the_script_reader_would_request_an_output(self):
        folder = "verification/results/" + lab.FIRST + "/outputs/"
        nested = folder + "index.json"
        files = self.files | {nested: b"unread", folder + "result.json": b"unread"}
        frozen = self.lab.advance(files)
        result = inv.project(self.root, *frozen)
        self.assertEqual(result["documents"], self.expected)
        self.assertEqual(inv.compare(result, self.expected)["nested"], [nested])
        selected = []
        def paths_only(paths):
            selected.extend(paths)
            return ()
        scripts._pinned_jobs(paths_only, files, [lab.SCRIPT])
        self.assertIn(nested, selected)
        self.assertEqual([p for p in selected if p.startswith("verification/results/")], [nested])

    @cost("tool")
    def test_no_folder_is_distinct_from_empty(self):
        for files, state in (({}, "absent"), ({"verification/results/.keep": b""}, "complete")):
            view = inv.project(self.root, *self.lab.advance(files))
            self.assertEqual(view["state"], state)
            self.assertEqual(view["documents"], collect(self.root, files))
            self.assertEqual(view["receipts"], 0)

    @cost("tool")
    def test_receipt_identity_and_structure(self):
        path = "verification/results/" + lab.FIRST + "/result.json"
        raw = json.dumps(lab.receipt(lab.FIRST)).encode()
        for bad, why in [(b"{", "malformed-receipt"), (b'{"id":"wrong"}', "receipt-id-mismatch"),
                         (b'{"id":"20260402-a"}', "malformed-receipt"),
                         (raw.replace(b'1.25', b'true'), "malformed-receipt")]:
            with self.assertRaisesRegex(inv.Discrepancy, why):
                inv._receipt(bad, lab.FIRST)
        self.refuse(self.lab.advance(self.files | {path: b"{"}), "discrepancy", "malformed-receipt")

    @cost("tool")
    def test_competing_copies(self):
        path = "verification/results/2026/04/02/" + lab.SECOND + "/result.json"
        self.refuse(self.lab.advance(self.files | {path: b"{}"}), "discrepancy", "duplicate-identity")

    @cost("tool")
    def test_no_result_without_a_job_specification(self):
        files = {p: raw for p, raw in self.files.items() if not p.endswith("/" + lab.OTHER + ".json")}
        self.refuse(self.lab.advance(files), "discrepancy", "receipt-without-spec")

    @cost("tool")
    def test_repeated_out_of_order_and_truncated_prefix(self):
        self.mutate(lambda d: d["answers"][0]["events"].reverse())
        self.mutate(lambda d: d["answers"][0]["events"].__setitem__(1, d["answers"][0]["events"][0]))
        self.mutate(lambda d: d["answers"][0]["events"].pop())
        self.mutate(lambda d: d["answers"][0].update(after=1))

    @cost("tool")
    def test_feed_recorder_scope_cursor_and_fields(self):
        self.mutate(lambda d: d["answers"][0]["events"][0]["recorded"]["by"].update(id="other"))
        self.mutate(lambda d: d["answers"][0]["events"][-1]["event"].update(item="job/other"))
        self.mutate(lambda d: d["answers"][1].update(value=self.clean[1].record))
        self.mutate(lambda d: d["answers"][0]["events"][-1]["event"]["data"].update(line="d" * 40))

    @cost("tool")
    def test_receipt_attention_and_prepared_events_cannot_select_a_tree(self):
        for kind in ("JobReceiptObserved", "CommitPrepared"):
            self.mutate(lambda d: d["answers"][0]["events"][-1]["event"].update(kind=kind))

    @cost("tool")
    def test_different_writer_line_and_missing_admission_ref(self):
        original = inv.commit_writer.Authority.ref
        for path in (inv.LINE, inv.PREFIX + "checked/" + self.original["scope"]["commit"]):
            def missing(writer, name):
                return None if name == path else original(writer, name)
            with patch.object(inv.commit_writer.Authority, "ref", missing):
                self.refuse(self.bare)

    @cost("tool")
    def test_unknown_held_and_different_repository(self):
        raw, pin = self.bare
        self.refuse((raw, None))
        self.refuse((raw, replace(pin, clearance="unknown")))
        self.refuse((raw, replace(pin, clearance="held")), "held")
        self.refuse((raw, replace(pin, repository="elsewhere")))
        self.refuse((self.stale[0], pin))
        with patch.object(inv.commit_writer.Authority, "ref", return_value="a" * 40) as called:
            self.refuse(self.bare, "held")
            called.assert_called_once_with(CONTROL)

    @cost("tool")
    def test_interruption_never_gives_a_partial_inventory(self):
        def fail(root, todo):
            original = list(read(root, todo))
            yield original[0]
            raise InterruptedError
        read = inv.git_objects.blobs
        with patch.object(inv.git_objects, "blobs", fail):
            self.refuse(self.bare)
        self.assertEqual(inv.project(self.root, *self.bare), self.original)

    @cost("tool")
    def test_missing_blob_and_size_limits(self):
        original = inv.commit_writer.Authority.call
        def missing(writer, *args, **options):
            if args == ("cat-file", "--batch-check"):
                return b"unknown missing\n" * 4
            return original(writer, *args, **options)
        with patch.object(inv.commit_writer.Authority, "call", missing):
            self.refuse(self.bare, reason="missing receipt blob")
        with patch.object(inv, "MAX_INPUT", 100):
            self.refuse(self.bare, reason="budget")
        with patch.object(inv, "MAX_OUTPUT", 100):
            self.refuse(self.bare, reason="budget")

    @cost("tool")
    def test_staged_and_private_results_do_not_participate(self):
        saved = self.root / lab.ROOT_INDEX
        saved.parent.mkdir(parents=True, exist_ok=True)
        saved.write_text("invalid")
        subprocess.run(["git", "add", "--", lab.ROOT_INDEX], cwd=self.root, check=True)
        self.lab.commit({"verification/results/private/result.json": b"broken"}, self.original["scope"]["commit"])
        self.assertEqual(inv.project(self.root, *self.bare), self.original)
