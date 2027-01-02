"""Reconstruct real tree changes using only an isolated Git writer."""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory.base.refs import JOURNAL, LINE
from factory.landing.commit_writer import FORMAT
from factory.operational import admissions, source
from build.observability.test_source import fixture
from git_objects import git_blob_id
from records import layout
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401


JOB = "20261201-demo"
FLAT = layout.job_rel(JOB)
SHARD = layout.job_rel(JOB, "shards")
RESULT = layout.result_rel(JOB) + "/result.json"


def spec(path, old, new):
    return path, old and git_blob_id(old, 40), new and git_blob_id(new, 40), new


class AdmissionFixture:
    """Advance an isolated fixture's Git line and its ledger using self.root and self.authority."""

    def line(self, edits, parents):
        for name, value in edits.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if value is None:
                path.unlink()
            else:
                path.write_bytes(value)
        call = self.authority.call
        call("add", "-A")
        tree = call("write-tree").decode().strip()
        return call("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit-tree", tree,
                    *(arg for oid in parents for arg in ("-p", oid)), data=b"fixture").decode().strip()

    def land(self, edits=None, *, line=None):
        writer = self.authority
        old, previous = writer.ref(LINE), writer.ref(JOURNAL)
        line = line or (self.line(edits, [old]) if edits is not None else old)
        kind = "SubmissionSatisfied" if line == old else "CommitLanded"
        # Never trust declared paths. Some records land in a merge, others move or disappear.
        doc = dict(schema=FORMAT, kind=kind, repository="fixture", line="develop", paths=[],
                   previous=previous, before=old, after=line)
        tip = writer.descriptor(doc, [previous])
        writer.transaction([f"update {LINE} {line}", f"update {JOURNAL} {tip}"])
        with writer.ledger() as ledger:
            writer.reconcile(ledger)
        return line


class Admissions(AdmissionFixture, unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.authority = fixture(self.root)
        self.base = source.pin(self.root, None)
        self.assertEqual(self.base["line"], subprocess.check_output(
            ["git", "rev-parse", LINE], cwd=self.root, text=True).strip())

    def replay(self, start=None, end=None):
        head = end or source.pin(self.root, start)
        return [(at, sorted(item.entries) if isinstance(item, admissions.Delta) else item)
                for at, item in source.transitions(self.root, start, head, canonical=True)]

    @cost("tool")
    def test_every_admission_before_and_after_restart_even_if_the_net_change_is_empty(self):
        self.assertEqual(self.replay()[0][1], [])
        first = self.land({FLAT: b"job", RESULT: b"one", layout.RESULTS + "/index.json": b"index",
                           layout.result_rel(JOB) + "/inside/result.json": b"artifact"})
        with self.authority.ledger() as ledger:
            action = ledger.fact("fixture", "JobActionObserved", "job/" + JOB, "cause", {})
        self.land()
        pin = source.pin(self.root, self.base)
        self.land({SHARD: b"job", FLAT: None, RESULT: b"two"})
        self.land({SHARD: None, RESULT: None})
        self.land({"notes": b"no catalog work"})
        expected = [spec(FLAT, None, b"job"), spec(RESULT, None, b"one")]
        self.assertEqual(sorted(admissions.snapshot(self.root, first).entries), expected)
        with patch.object(admissions, "MAX_OBJECTS", 1):
            rows = self.replay(self.base)
        self.assertEqual([item for _, item in rows], [
            expected, action,
            sorted([spec(SHARD, None, b"job"), spec(FLAT, b"job", None), spec(RESULT, b"one", b"two")]),
            [spec(SHARD, b"job", None), spec(RESULT, b"two", None)], None])
        self.assertEqual(self.replay(rows[0][0]), rows[1:])
        self.assertEqual(self.replay(self.base, pin)[-1][1], None)
        self.assertEqual(self.replay(pin), rows[2:])
        self.assertEqual(self.replay(rows[-1][0]), [])

    @cost("tool")
    def test_compare_with_the_admitted_predecessor_even_when_it_is_the_second_parent(self):
        old = self.base["line"]
        side = self.line({FLAT: b"left", SHARD: b"left"}, [old])
        merge = self.line({}, [side, old])
        # The first parent has the identical tree. Both layout names belong to the admission.
        self.land(line=merge)
        later = self.land({SHARD: b"right"})
        with patch.object(admissions, "blobs", wraps=admissions.blobs) as reads:
            rows = self.replay(self.base)
            self.assertEqual(sum(len(call.args[1]) for call in reads.call_args_list), 2)
        self.assertEqual(rows[0][1], sorted([spec(FLAT, None, b"left"), spec(SHARD, None, b"left")]))
        self.assertEqual(rows[1][1], [spec(SHARD, b"left", b"right")])
        self.assertEqual(sorted(admissions.snapshot(self.root, later).entries),
                         sorted([spec(FLAT, None, b"left"), spec(SHARD, None, b"right")]))

    @cost("tool")
    def test_intermediate_ledger_descriptor_must_match_the_git_object(self):
        self.land({FLAT: b"job"})
        self.land()
        with self.authority.ledger() as ledger:
            ledger.db.execute("UPDATE events SET payload=json_set(payload,'$.extra',1) WHERE seq=2")
        with self.assertRaisesRegex(source.Gap, "changed-descriptor"):
            self.replay(self.base)

    @cost("tool")
    def test_reject_links_oversized_records_and_partial_diffs(self):
        line = self.land({FLAT: b"large"})
        with patch.object(admissions, "MAX_BYTES", 4), self.assertRaisesRegex(source.Gap, "oversized-record"):
            self.replay(self.base)
        original = admissions._Objects._git_bytes

        def short(git, *args, **opts):
            data = original(git, *args, **opts)
            return data[:-1] if args[0] == "diff-tree" else data

        with patch.object(admissions._Objects, "_git_bytes", short), self.assertRaisesRegex(source.Gap, "missing-tree-diff"):
            self.replay(self.base)
        (self.root / FLAT).unlink()
        (self.root / FLAT).symlink_to("nowhere")
        redirected = self.land(line=self.line({}, [line]))
        with self.assertRaisesRegex(source.Gap, "nonregular-record"):
            self.replay(self.base)
        with self.assertRaisesRegex(source.Gap, "nonregular-record"):
            admissions.snapshot(self.root, redirected)


if __name__ == "__main__":
    unittest.main()
