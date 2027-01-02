"""Replay job and receipt changes over an isolated in-memory document store."""

import json
import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory.operational import catalog, database, source
from git_objects import git_blob_id
from records import layout, spec_digest

REPO = "fixture"
JOB = "20261224-120000-one"
OTHER = JOB + "-2"
WHEN = "2026-12-24T12:00:00Z"
FLAT, SHARD = layout.job_rel(JOB), layout.job_rel(JOB, "shards")
RESULT = layout.result_rel(JOB) + "/result.json"
MOVED = layout.result_rel(JOB, "shards") + "/result.json"


def job(name=JOB):
    return dict(id=name, schema="itl-job/v2", purpose="test", submitted={"at": WHEN},
                needs=[{"job": "other"}, {"readiness": "a" * 64}], supersedes="before",
                steps=[{"run": "private command"}], case="private label")


def result(spec):
    return dict(id=JOB, schema=catalog.SCHEMAS[spec["schema"]], status="passed", finishedAt=WHEN,
                sourceCommit="e" * 40, job=dict(path=FLAT, spec=spec, sha256=spec_digest(spec)),
                summary="private result")


def change(path, old, new):
    def data(doc):
        if doc is not None:
            return doc if isinstance(doc, bytes) else json.dumps(doc).encode()
    before, after = data(old), data(new)
    return (path, git_blob_id(before, 40) if before is not None else None,
            git_blob_id(after, 40) if after is not None else None, after)


class Catalog(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        database._create_tables(self.db, database.CATALOG_TABLES)
        self.at = dict(repository=REPO, seq=1, line="d" * 40)

    def apply(self, *changes):
        self.at["seq"] += 2
        prepared = catalog.prepare(self.db, self.at, changes)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            catalog.apply(self.db, self.at, prepared)

    def read(self, table, job=JOB):
        return catalog.get(self.db, table, REPO, job)

    def versions(self, table):
        return [catalog.decode(table, raw, REPO) for raw, in self.db.execute(f"SELECT doc FROM {table} ORDER BY key")]

    def test_receipt_first_job_join_replacement_removal_and_reappearance(self):
        self.assertIsNone(catalog.counts(self.db, REPO))
        self.apply()
        self.assertEqual(catalog.counts(self.db, REPO)["last"], 3)
        spec = job()
        receipt = result(spec)
        self.apply(change(MOVED, None, receipt))
        self.assertEqual(catalog.counts(self.db, REPO)["missing_jobs"], 1)
        self.apply(change(FLAT, None, spec), change(layout.job_rel(OTHER), None, job(OTHER)))
        self.assertEqual(catalog.counts(self.db, REPO)["dependencies"], 6)
        self.assertEqual(self.read("results")["spec_sha256"], spec_digest(spec))
        self.assertEqual(self.read("results")["state"], "valid")
        new = dict(spec, needs=[])
        self.apply(change(FLAT, spec, new))
        self.assertEqual(catalog.counts(self.db, REPO)["mismatches"], 1)
        self.assertEqual(catalog.counts(self.db, REPO)["dependencies"], 4)
        self.apply(change(FLAT, new, None))
        self.assertIsNone(self.read("jobs"))
        self.assertEqual(catalog.counts(self.db, REPO)["dependencies"], 3)
        self.apply(change(FLAT, None, spec))
        self.assertEqual([v["state"] for v in self.versions("result_versions")],
                         ["missing-job", "valid", "mismatch", "missing-job", "valid"])
        self.assertEqual(len({v["blob"] for v in self.versions("result_versions")}), 1)
        self.assertEqual(sum(v["state"] == "removed" for v in self.versions("job_versions")), 1)
        self.assertNotIn("private", "".join(self.db.iterdump()))

    def test_independent_layouts_and_conflicts_heal_from_retained_copies(self):
        spec = job()
        receipt = result(spec)
        different = dict(receipt, status="failed")
        self.apply(change(SHARD, None, spec), change(RESULT, None, receipt))
        self.apply(change(MOVED, None, receipt), change(FLAT, None, spec))
        self.assertEqual(catalog.counts(self.db, REPO)["results"], 1)
        self.assertEqual(self.read("results")["state"], "valid")
        self.apply(change(MOVED, receipt, different))
        self.assertEqual(self.read("results")["state"], "conflict")
        self.assertIsNone(self.read("results")["status"])
        self.apply(change(RESULT, receipt, None))
        self.assertEqual(self.read("results")["status"], "failed")
        self.apply(change(SHARD, spec, dict(spec, purpose="verify")))
        self.assertEqual(self.read("jobs")["state"], "conflict")
        self.assertEqual(self.read("results")["state"], "mismatch")
        self.assertEqual(catalog.counts(self.db, REPO)["dependencies"], 0)
        self.apply(change(SHARD, dict(spec, purpose="verify"), None))
        self.apply(change(MOVED, different, None), change(RESULT, None, different))
        self.assertEqual(self.read("results")["state"], "valid")
        self.assertIsNone(self.read("results")["shard"])
        self.assertEqual(len(self.versions("result_versions")), 7)
        fresh = catalog.prepare(self.db, self.at, [change(FLAT, None, spec), change(RESULT, None, different)], fresh=True)
        self.assertEqual(list(catalog.snapshot(self.db, REPO)), list(catalog.expected(fresh)))
        self.apply(change(RESULT, different, None))
        self.assertIsNone(self.read("results"))
        self.assertEqual(self.versions("result_versions")[-1]["state"], "removed")
        self.assertEqual(catalog.counts(self.db, REPO)["results"], 0)

    def test_old_and_large_receipt_keeps_only_recorded_fields(self):
        spec = dict(id=JOB, schema="verification-job/v1")
        receipt = dict(result(spec), summary="x" * (layout.RECEIPT_BYTES + 1))
        self.apply(change(FLAT, None, spec), change(RESULT, None, receipt))
        row = self.read("results")
        self.assertEqual((row["state"], row["schema"], row["fulfillment"]), ("valid", "verification-result/v1", None))
        self.assertLess(len(json.dumps(row)), 2048)

    def test_invalid_records_do_not_silently_resolve(self):
        spec = job()
        receipt = result(spec)
        self.apply(change(FLAT, None, spec))
        old = None
        for bad in [b"{", dict(receipt, id=OTHER), dict(receipt, status="private reason"),
                    dict(receipt, job=dict(receipt["job"], sha256="f" * 64)),
                    dict(receipt, job=dict(receipt["job"], path=layout.job_rel(OTHER))),
                    dict(receipt, job=dict(receipt["job"], spec=job(OTHER)))]:
            self.apply(change(RESULT, old, bad))
            self.assertEqual(self.read("results")["state"], "invalid")
            self.assertEqual(catalog.counts(self.db, REPO)["invalid"], 1)
            self.assertIsNone(self.read("results")["status"])
            old = bad
        self.apply(change(RESULT, old, receipt), change(FLAT, spec, b'{"id":"one","id":"two"}'))
        self.assertEqual(self.read("jobs")["state"], "invalid")
        self.assertEqual(self.read("results")["state"], "mismatch")

    def test_one_job_with_too_many_prerequisites_is_invalid_and_the_next_admission_goes_on(self):
        for count in (75, 513):
            many = dict(job(), needs=[{"readiness": f"{n:064x}"} for n in range(count)])
            self.apply(change(FLAT, None, many))
            row = self.read("jobs")
            self.assertEqual((row["state"], row["blob"]), ("invalid", change(FLAT, None, many)[2]))
            self.assertEqual(catalog.counts(self.db, REPO)["invalid"], 1)
            self.apply(change(FLAT, many, job()))
            self.assertEqual(self.read("jobs")["state"], "valid")
            self.apply(change(FLAT, job(), None))

    def test_the_bounds_of_one_admission_do_not_apply_to_the_whole_tree(self):
        links = [{"readiness": f"{n:064x}"} for n in range(60)]
        names = [f"20261224-120000-{n}" for n in range(600)]
        rows = [change(layout.job_rel(name), None, dict(job(name), needs=links)) for name in names]
        with self.assertRaisesRegex(source.Gap, "catalog-admission-too-large"):
            catalog.prepare(self.db, self.at, rows)
        self.assertEqual(catalog.prepare(self.db, self.at, rows, fresh=True).totals["jobs"], 600)

    def test_bad_predecessor_blob_path_and_unexpected_fields_fail_closed(self):
        spec = job()
        self.apply(change(FLAT, None, spec))
        for change_ in (change(FLAT, job(OTHER), None), change(RESULT.replace("result.json", "outputs/result.json"), None, spec),
                        (SHARD, None, "a" * 40, b"{}")):
            with self.assertRaises(source.Gap):
                self.apply(change_)
        raw = self.read("jobs")
        for poisoned in (dict(raw, title="anything"), dict(raw, flat=dict(raw["flat"], extra="anything")),
                         dict(raw, repository="another"), dict(raw, seq=True), dict(raw, state="removed")):
            with self.assertRaises(database.Error):
                catalog.decode("jobs", json.dumps(poisoned), REPO)
        self.assertEqual(catalog.counts(self.db, REPO)["last"], 3)


if __name__ == "__main__":
    unittest.main()
