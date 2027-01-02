"""Pinned ledger reads with an isolated real writer and the viewer's existing interface."""
from __future__ import annotations

import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory.base.refs import JOURNAL, LINE, encoded
from factory.landing import writer_window
from factory.landing.commit_writer import Authority, FORMAT
from factory.operational import source
from viewer_export import ledger_reader
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401


def fixture(root: Path) -> Authority:
    """A real writer with one checked baseline and no other events."""
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    authority = Authority(root)
    line = authority.descriptor({"schema": FORMAT, "kind": "Fixture"})
    authority.initialize(line, repository="fixture")
    with authority.ledger() as ledger:
        authority.reconcile(ledger)
    return authority


class Source(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())) / "repo?#"
        self.authority = fixture(self.root)
        self.path = self.authority.directory / "events.sqlite"

    def append(self, kind, cause):
        with self.authority.ledger() as ledger:
            return ledger.fact("fixture", kind, "job/a", cause, {})

    def land(self, prior):
        """Move the refs, leaving reconciliation for the caller."""
        line = self.authority.descriptor({"schema": FORMAT, "kind": "Next"}, [prior["line"]])
        doc = dict(schema=FORMAT, kind="CommitLanded", line="develop", repository="fixture",
                   previous=prior["journal"], before=prior["line"], after=line)
        tip = self.authority.descriptor(doc, [prior["journal"]])
        self.authority.transaction([f"update {LINE} {line}", f"update {JOURNAL} {tip}"])
        return dict(line=line, journal=tip)

    @cost("tool")
    def test_viewer_keeps_its_shape_and_resume_uses_original_bytes(self):
        self.assertEqual(source.repository(self.root), "fixture")
        self.assertEqual(source.path(self.root), self.path)
        saved = source.pin(self.root, None)
        action = self.append("JobActionObserved", "one")
        raw = encoded(action) + "  "
        with self.authority.ledger() as ledger:
            ledger.db.execute("UPDATE events SET seq=17,payload=? WHERE id=?", (raw, action["id"]))
        head = source.pin(self.root, saved)
        self.assertEqual(head["digest"], hashlib.sha256(raw.encode()).hexdigest())
        events, anchor = ledger_reader.read_ledger_batch(self.path, after_seq=1, limit=2)
        self.assertEqual(events, [dict(seq=17, kind="JobActionObserved", id=action["id"], payload=action)])
        self.assertEqual(anchor["id"], saved["id"])
        self.assertEqual([(at["seq"], doc) for at, doc in source.transitions(self.root, saved, head)], [(17, action)])
        self.assertFalse(list(source.transitions(self.root, head, head)))
        self.append("Other", "two")
        page = writer_window.read(self.path, after_seq=1, byte_limit=len(raw))
        self.assertEqual([e.seq for e in page.events], [17])
        self.assertEqual(page.endpoint.seq, 18)
        with self.assertRaises(ValueError):
            writer_window.read(self.path, after_seq=1, byte_limit=len(raw) - 1)

    @cost("tool")
    def test_index_lag_canonical_line_and_replay_at_each_historical_line(self):
        base = source.pin(self.root, None)
        before = self.append("JobActionObserved", "one")
        tip = self.land(base)
        lag = source.pin(self.root, base)
        self.assertEqual((lag["tip"], lag["tip_line"]), (tip["journal"], tip["line"]))
        self.assertEqual((lag["journal"], lag["line"]), (base["journal"], base["line"]))
        with self.authority.ledger() as ledger:
            self.assertEqual(ledger.cursor(), base["journal"])
            self.authority.reconcile(ledger)
        self.append("JobActionCleared", "two")
        self.append("Other", "three")
        head = source.pin(self.root, lag)
        self.append("JobActionObserved", "later")
        replay = list(source.transitions(self.root, None, head))
        self.assertEqual([(row["line"], event and event["kind"]) for row, event in replay],
                         [(base["line"], "JobActionObserved"), (tip["line"], "JobActionCleared"), (tip["line"], None)])
        self.assertEqual(replay[-1][0]["seq"], head["seq"])
        self.assertEqual(list(source.transitions(self.root, base, lag)), [(replay[0][0], before)])
        self.assertEqual(list(source.transitions(self.root, replay[0][0], head)), replay[1:])
        self.authority.transaction([f'update {LINE} {base["line"]}'])
        with self.assertRaisesRegex(source.Gap, "journal-line-mismatch"):
            source.pin(self.root, head)

    @cost("tool")
    def test_ref_change_during_probe_is_retried_and_a_fork_is_a_gap(self):
        base = source.pin(self.root, None)
        first = self.land(base)
        original = writer_window.read

        def race(*args, **kwargs):
            if not hasattr(race, "landed"):
                race.landed = self.land(first)
                with self.authority.ledger() as ledger:
                    self.authority.reconcile(ledger)
            return original(*args, **kwargs)

        with patch.object(writer_window, "read", side_effect=race) as reads:
            head = source.pin(self.root, base)
            self.assertEqual(reads.call_count, 2)
            self.assertEqual(head["tip"], race.landed["journal"])
        self.authority.transaction([f'update {LINE} {first["line"]}', f'update {JOURNAL} {first["journal"]}'])
        with self.assertRaisesRegex(source.Gap, "journal-diverged"):
            source.pin(self.root, head)

    @cost("tool")
    def test_fresh_checks_of_anchor_and_endpoint_for_every_window(self):
        base = source.pin(self.root, None)
        self.append("JobActionObserved", "one")
        self.append("Other", "two")
        head = source.pin(self.root, base)
        original = writer_window.read
        with patch.object(writer_window, "read", side_effect=lambda *a, **kw: original(*a, **kw, limit=1)):
            stream = source.transitions(self.root, base, head)
            self.assertEqual(next(stream)[0]["seq"], 2)
            with self.authority.ledger() as ledger:
                ledger.db.execute("UPDATE events SET payload=payload || ' ' WHERE seq=3")
            with self.assertRaisesRegex(source.Gap, "changed-anchor"):
                next(stream)
        with self.assertRaisesRegex(source.Gap, "changed-anchor"):
            source.pin(self.root, head)
        with self.authority.ledger() as ledger:
            ledger.db.execute("DELETE FROM events WHERE seq=3")
        with self.assertRaisesRegex(source.Gap, "changed-anchor"):
            source.pin(self.root, head)
        with self.assertRaisesRegex(source.Gap, "changed-baseline"):
            source.pin(self.root, dict(base, baseline="0" * 40))

    @cost("tool")
    def test_unmatched_rows_still_have_to_belong_to_this_ledger(self):
        self.append("Ignore", "one")
        self.append("Other", "two")
        with self.authority.ledger() as ledger:
            ledger.db.execute("UPDATE events SET kind='Unrelated' WHERE seq=2")
        with self.assertRaisesRegex(source.Gap, "invalid-ledger-event"):
            list(source.transitions(self.root, None, source.pin(self.root, None)))


if __name__ == "__main__":
    unittest.main()
