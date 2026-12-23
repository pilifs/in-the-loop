"""Pinned in-memory journals and tiny, isolated watcher cuts."""

import json
from pathlib import Path
import tempfile
import unittest

from viewer_export import wire
from viewer_snapshot import watcher_history as runtime
from viewer_snapshot.snapshot_inventory import Audit
from factory.landing import landing_timing
from factory.briefs import queue_state


class Tree(dict):
    def __init__(self, sha):
        super().__init__()
        self.sha = sha

    def commit_at(self):
        return "2026-12-09T10:01:00.000Z"

    def list_paths(self, *prefixes):
        return sorted(p for p in self if any(p == pre or p.startswith(pre + "/") for pre in prefixes))

    def read_many(self, paths):
        return {p: self[p] for p in paths if p in self}

    def read_json(self, path):
        return json.loads(self[path]) if path in self else None


def landing(attempt, closed, outcome, continuation=False):
    data = dict(schema=landing_timing.SCHEMA, attempt=attempt, run="tiny", continues=continuation,
                opened="2026-12-09T10:00:00Z", closed=closed, outcome=outcome,
                stages=[], byKind={}, overhead={"outsideWriterSeconds": 0}, outsideWriterSeconds=0)
    return json.dumps(data).encode() + b"\n"


class Runtime(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.public, self.journal = Tree("1" * 40), Tree("2" * 40)
        self.queue = self.root / queue_state.QUEUE
        self.queue.parent.mkdir(parents=True)
        self.landings = self.queue.parent / "single-tiny" / "landings.jsonl"
        self.landings.parent.mkdir()

    def test_landing_fold_keeps_outcome_and_only_complete_continuations(self):
        close = "2026-12-09T10:01:00Z"
        last = "2026-12-09T10:02:00Z"
        content = (landing("a", close, "landed") + landing("a", last, "continued", True)
                   + landing("b", close, "refused").rstrip(b"\n"))
        self.landings.write_bytes(content)
        audit = Audit()
        runtime.collect(self.public, audit, self.root)
        self.assertEqual(set(audit.rows), {("landing", "tiny#a")})
        self.assertEqual(audit.details["landings"]["attempts"]["tiny#a"],
                         {"outcome": "landed", "closed": last, "continued": 1})
        self.assertEqual(len(audit.provenance["landing"]["tiny#a"]), 2)
        self.assertEqual(audit.details["afterPublicPin"]["landingsClosed"], ["tiny#a"])
        self.assertEqual(self.landings.read_bytes(), content)
        self.landings.write_bytes(landing("a", close, "landed") + landing("a", last, "refused"))
        with self.assertRaises(wire.CollisionError):
            runtime.collect(self.public, Audit(), self.root)

    def test_case_path_wins_and_matching_assembly_must_be_on_journal_pin(self):
        entry = dict(name="x-brief", project="p", generation="g", state="done", runs={"domain": "r"},
                     done=["domain-start", "domain-land", "checkpoint"], copy="p/source.md",
                     settings={"model": "sample", "prompt": "private"})
        self.queue.write_text(json.dumps(dict(entries=[entry])))
        self.public["p/source.md"] = b"# Actual"
        self.public["llm-dlc/loops/x-brief.md"] = b"# Other"
        self.public[runtime.KINDS] = b'{"kinds": {}}'
        self.journal[queue_state.JOURNAL] = queue_state.row_bytes(dict(action="add", name="x-brief"))
        move = queue_state.row_bytes(dict(action="move", name="x-brief"))
        self.journal[queue_state.journal_name(1, move)] = move
        path = "p/assembly/g/finish.json"
        record = dict(action="finish", generation="g", stage="domain", producer="r")
        self.public[path] = json.dumps(record).encode()
        self.journal[path] = json.dumps({**record, "producer": "other"}).encode()
        audit = Audit()
        runtime.collect(self.public, audit, self.root, self.journal)
        self.assertEqual(audit.rows["case", "x-brief"]["data"]["settings"], {"model": "sample"})
        self.assertEqual(audit.rows["brief", "x-brief"]["data"]["title"], "Actual")
        self.assertEqual(audit.details["queue"]["lines"], 2)
        self.assertEqual(audit.details["afterPublicPin"]["journalAdditions"], [queue_state.journal_name(1, move)])
        self.assertEqual(audit.coverage["queue"], "partial")
        self.journal[path] = self.public[path]
        audit = Audit()
        runtime.collect(self.public, audit, self.root, self.journal)
        self.assertEqual(audit.coverage["queue"], "complete")
        self.assertEqual(audit.details["queue"]["separateProjectRecords"][0]["evidence"],
                         [self.journal.sha + ":" + path])

    def test_no_phantom_queue_or_host_history(self):
        self.public["llm-dlc/loops/free-brief.md"] = b"# Free"
        self.queue.write_text(json.dumps({"entries": [{"name": "orphan", "state": "awaiting"}]}))
        for root in (None, self.root):
            audit = Audit()
            runtime.collect(self.public, audit, root)
            for kind in ("landing", "family", "case", "queue"):
                self.assertEqual(audit.coverage[kind], "unavailable")
            self.assertEqual(audit.coverage["brief"], "partial")
            self.assertEqual(set(audit.rows), {("brief", "free-brief")})


if __name__ == "__main__":
    unittest.main()
