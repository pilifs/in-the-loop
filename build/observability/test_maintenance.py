"""End-to-end catch-up, comparison and replacement against an isolated canonical writer."""
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory import ROOT, commands, run
from factory.operational import catalog, database, follow, maintenance, project
from build.observability.test_admissions import AdmissionFixture
from build.observability.test_catalog import job, result, JOB, FLAT, RESULT, MOVED
from build.observability.test_source import fixture
from records import layout
import held_results
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401


def raw(doc):
    return json.dumps(doc).encode()


class Maintenance(AdmissionFixture, unittest.TestCase):
    def setUp(self):
        top = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, XDG_STATE_HOME=str(top / "state")))
        self.root = top / "checkout"
        self.enterContext(patch.object(commands.store, "ROOT", self.root))
        self.authority = fixture(self.root)
        self.refs = subprocess.check_output(["git", "for-each-ref"], cwd=self.root)
        (self.root / ".itl").mkdir()
        shutil.copy(ROOT / ".itl/operational-store.toml", self.root / ".itl")
        self.cfg = database.config(self.root)
        self.spec = dict(job(), case="one")
        self.receipt = result(self.spec)
        self.call("init")
        self.initial = self.call("ingest")
        self.assertEqual(subprocess.check_output(["git", "for-each-ref"], cwd=self.root), self.refs)

    def call(self, *args, code=0):
        out = []
        actual = run.run(["store", *args, "--json"], out=out.append)
        self.assertEqual(actual, code, out)
        return json.loads(out[0])

    @cost("tool")
    def test_recover_both_missed_admissions_and_page_versions_at_their_exact_lines(self):
        first = self.land({FLAT: raw(self.spec)})
        second = self.land({RESULT: raw(self.receipt)})
        self.land()  # another observation of the same line
        before = self.call("result", JOB)
        self.assertIsNone(before["record"]["receipt"])
        self.assertEqual(before["state"], "catching-up")
        # Comparison must use the recorded cut even if the producer is down.
        self.assertEqual(self.call("compare")["compared"], self.initial["position"]["seq"])
        self.call("ingest")
        answer = self.call("result", JOB, "--history", "--limit", "1")["record"]
        self.assertTrue(answer["more"])
        self.assertEqual(answer["history"][0]["specification"]["line"], first)
        self.assertEqual(answer["receipt"]["status"], "passed")
        self.assertEqual(answer["specification"]["spec_sha256"], answer["receipt"]["spec_sha256"])
        self.assertNotIn("private", json.dumps(answer))
        self.assertNotIn("flat", answer["receipt"])
        later = ("--history", "--after", answer["after"])
        self.assertEqual(self.call("result", "other", *later, code=3)["state"], "cursor-expired")
        self.assertEqual(self.call("result", JOB, *later)["record"]["history"],
                         [{"seq": answer["receipt"]["seq"], "receipt": answer["receipt"]}])
        self.assertEqual(answer["receipt"]["line"], second)
        self.land({RESULT: None, MOVED: raw(self.receipt)})
        self.land({MOVED: None, FLAT: None})
        self.call("ingest")
        end = self.call("result", JOB, *later)["record"]
        self.assertIsNone(end["receipt"])
        self.assertIsNone(end["specification"])
        self.assertEqual([v["receipt"]["state"] for v in end["history"]], ["valid", "valid", "removed"])
        self.assertEqual([v["receipt"]["layouts"] for v in end["history"]], [["flat"], ["shard"], []])
        self.assertEqual(end["history"][-1]["specification"]["state"], "removed")
        self.assertEqual(self.call("compare")["state"], "agrees")

    @cost("tool")
    def test_rollback_then_resume_a_multi_file_admission(self):
        self.land({FLAT: raw(self.spec), RESULT: raw(self.receipt)})
        with database.writer(self.cfg, "local", False) as db:
            db.execute("CREATE TEMP TRIGGER fail BEFORE INSERT ON result_versions BEGIN SELECT RAISE(ABORT,'stop'); END")
            with self.assertRaises(sqlite3.IntegrityError):
                project.catch_up(db, self.root, "fixture")
            self.assertEqual(project.get(db, "positions", "fixture")["seq"], self.initial["position"]["seq"])
            for table in ("job_versions", "jobs", "job_dependencies", "results", "result_versions"):
                self.assertEqual(db.execute(f"SELECT count(*) FROM {table}").fetchone()[0], 0)
        self.call("ingest")
        record = self.call("result", JOB, "--history", "--limit", "1")["record"]
        self.assertFalse(record["more"])
        self.assertEqual(set(record["history"][0]), {"seq", "specification", "receipt"})
        # A repeated feed, even after reopening, has no further effect.
        with database.writer(self.cfg, "local", False) as db:
            project.catch_up(db, self.root, "fixture")
            self.assertEqual(db.total_changes, 0)

    @cost("tool")
    def test_rebuild_is_atomic_repairs_drift_and_preserves_other_repositories(self):
        self.land({FLAT: raw(self.spec), RESULT: raw(self.receipt)})
        self.call("ingest")
        with database.writer(self.cfg, "local", False) as db:
            project.put(db, "sources", "other", name="writer")
            db.execute("DELETE FROM result_versions")
            self.assertEqual(self.call("rebuild", code=3)["state"], "busy")
        self.assertEqual(self.call("compare", code=1)["differences"], ["result_versions"])
        self.assertEqual(self.call("result", JOB, code=3), {"state": "inconsistent-position"})
        rows = maintenance._rows

        def stop(db, table, repo):
            if table == "results":
                raise database.Error("stopped")
            return rows(db, table, repo)

        with patch.object(maintenance, "_rows", stop):
            self.assertEqual(self.call("rebuild", code=3)["state"], "stopped")
        self.assertEqual(self.call("compare", code=1)["differences"], ["result_versions"])
        with database.reader(self.cfg) as old:
            old.execute("BEGIN")
            original = database.instance(old)
            self.assertEqual(original, self.initial["instance"])
            renewed = self.call("rebuild")
            self.assertNotEqual(renewed["instance"], original)
            self.assertEqual(database.instance(old), original)
            self.assertEqual(old.execute("SELECT count(*) FROM result_versions").fetchone()[0], 0)
            old.commit()
            self.assertEqual(database.instance(old), renewed["instance"])
            self.assertEqual(old.execute("SELECT count(*) FROM result_versions").fetchone()[0], 1)
            self.assertEqual(project.get(old, "sources", "other")["name"], "writer")
        self.assertEqual(self.call("compare")["state"], "agrees")
        self.assertEqual(self.call("changes", "--after", self.initial["changes_after"], code=3)["state"], "cursor-expired")

    @cost("tool")
    def test_upgrade_requires_replay_and_a_new_landing_is_included_before_switch(self):
        self.land({FLAT: raw(self.spec)})
        self.call("ingest")
        with database.writer(self.cfg, "local", False) as db:
            for table in database.CATALOG_TABLES:
                db.execute(f"DROP TABLE {table}")
            db.execute("UPDATE metadata SET doc=json_set(doc,'$.writer',1)")
        self.assertEqual(self.call("status")["catalog"], "rebuild-required")
        self.assertEqual(self.call("actions")["state"], "current")
        for words in [("ingest",), ("result", JOB), ("compare",)]:
            self.assertEqual(self.call(*words, code=3)["state"], "rebuild-required")
        verify = maintenance._verify_tree

        def overlap(root, db, at):
            verify(root, db, at)
            if not hasattr(overlap, "line"):
                overlap.line = self.land({RESULT: raw(self.receipt)})

        with patch.object(maintenance, "_verify_tree", overlap):
            self.assertEqual(self.call("rebuild")["line"], overlap.line)
        self.assertEqual(self.call("status")["writer_version"], 2)
        self.assertEqual(self.call("result", JOB)["record"]["receipt"]["status"], "passed")
        self.assertEqual(self.call("compare")["state"], "agrees")

    @cost("tool")
    def test_a_replay_over_its_page_limit_says_so(self):
        names = [f"{JOB}-{n}" for n in range(30)]  # more than the first page of a table holds
        self.land({layout.job_rel(name): raw(job(name)) for name in names})
        self.call("ingest")
        real = project.catch_up

        def small(db, *args, **options):
            db.execute("PRAGMA max_page_count=1")  # SQLite then allows no page beyond the ones there are
            return real(db, *args, **options)

        with patch.object(project, "catch_up", small):
            for words in ("compare", "rebuild"):
                self.assertEqual(self.call(words, code=3)["state"], "replay-too-large")
        self.assertEqual(self.call("status")["instance"], self.initial["instance"])

    @cost("tool")
    def test_failed_verification_or_missing_anchor_leaves_the_old_instance_in_place(self):
        self.land({FLAT: raw(self.spec)})
        with patch.object(catalog, "expected", return_value=[]):
            self.assertEqual(self.call("rebuild", code=3)["state"], "tree-disagrees")
        self.assertEqual(self.call("status")["instance"], self.initial["instance"])
        self.call("ingest")
        with self.authority.ledger() as ledger:
            ledger.db.execute("UPDATE events SET payload=payload || ' ' WHERE seq=(SELECT max(seq) FROM events)")
        self.assertEqual(self.call("rebuild", code=3)["state"], "gap")
        self.assertEqual(self.call("status", code=3)["instance"], self.initial["instance"])

    @cost("tool")
    def test_result_subscription_can_stall_and_resume_without_holding_a_snapshot(self):
        stream = follow.changes(self.root, job=JOB, follow=True, limit=1)
        self.addCleanup(stream.close)
        self.assertEqual(next(stream)["record"]["history"], [])
        self.land({FLAT: raw(self.spec)})
        self.land({RESULT: raw(self.receipt)})
        self.call("ingest")
        with database.writer(self.cfg, "local", False) as db:
            self.assertEqual(db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone(), (0, 0, 0))
        first = next(stream)["record"]
        self.assertTrue(first["more"])
        self.assertIn("specification", first["history"][0])
        second = next(stream)["record"]
        resumed = self.call("result", JOB, "--history", "--after", first["after"])["record"]
        self.assertEqual(resumed, second)
        self.assertIn("receipt", resumed["history"][0])
        self.call("rebuild")
        self.assertEqual(next(stream), {"state": "cursor-expired"})

    @cost("tool")
    def test_holds_apply_to_versions_and_maintenance_including_a_change_during_comparison(self):
        other = "another-job"
        self.land({FLAT: raw(self.spec), RESULT: raw(self.receipt),
                   layout.job_rel(other): raw(dict(job(other), case="two"))})
        self.call("ingest")
        case = "verification/projects/a/one"
        (self.root / case).mkdir(parents=True)
        check = maintenance._compare

        def impose(*args):
            report = check(*args)
            held_results.add(self.root, case, "private")
            return report

        with patch.object(maintenance, "_compare", impose):
            self.assertEqual(self.call("compare", code=3), {"state": "policy-changed"})
        self.assertEqual(self.call("result", JOB, "--history", code=3), {"state": "withheld"})
        self.assertEqual(self.call("result", "unknown", code=3), {"state": "withheld"})
        self.assertEqual(self.call("result", other)["record"]["specification"]["state"], "valid")
        self.assertIsNone(self.call("status")["catalog_counts"])
        self.assertEqual(self.call("compare"), {"state": "agrees", "restricted": True})
        refs = subprocess.check_output(["git", "for-each-ref"], cwd=self.root)
        self.assertEqual(self.call("rebuild"), {"state": "rebuilt", "restricted": True})
        self.assertEqual(subprocess.check_output(["git", "for-each-ref"], cwd=self.root), refs)


if __name__ == "__main__":
    unittest.main()
