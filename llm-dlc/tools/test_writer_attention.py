"""The c35673dd notify contract. Exercise the handler with no writer installation."""
from contextlib import nullcontext
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

from factory.briefs import writer_attention
from factory.landing.writer_ledger import Ledger, encoded
from factory.rules import landings


# Frozen control flow from c35673dd. Keep independent of the new reader and decision.
def original(authority, event):
    sys.path.append(str(Path(__file__).resolve().parents[2] / "jobs"))
    import job_attention
    from promotion_records import layout

    revision = event["after"]
    sources = {}
    for path in event.get("evidence", {}).get("changedPaths", []):
        if not (found := layout.result_id_of(path)) or found[1] != "result.json":
            continue
        blob = authority.command("cat-file", "blob", revision + ":" + path)
        if blob.returncode and not authority.call("ls-tree", revision, "--", path):
            continue
        if blob.returncode:
            raise ValueError("cannot read the landed result at " + path)
        raw = json.loads(blob.stdout)
        job = found[0]
        if raw.get("id") != job:
            raise ValueError("landed result and job key disagree")
        source = hashlib.sha256(blob.stdout).hexdigest()
        observations = job_attention.reasons({"id": job, "state": "collected", "result": raw}, {}, {})
        with authority.ledger() as ledger, ledger.transaction():
            ledger.fact(
                event["repository"],
                "JobReceiptObserved",
                "job/" + job,
                source,
                {"job": job, "receipt": source, "revision": revision, "observations": observations},
            )
        sources[job] = source
    return {"revision": revision, "jobReceipts": sources}


FLAT = "verification/results/a/result.json"
SHARD = "verification/results/undated/a/result.json"
OTHER = "verification/results/2026/12/03/20261203-b/result.json"
PASSED = b'{"id":"a","status":"passed"}'
FAILED = b'{"id":"a","status":"failed"}'
DELETED, UNREADABLE = object(), object()


class Replay:
    """Only the two Git reads of notify and an isolated SQLite ledger."""

    def __init__(self, ledger):
        self.ledger = lambda: nullcontext(ledger)
        self.db = ledger.db

    def command(self, *args):
        self.calls.append(args)
        data = self.files[args[2]]
        return SimpleNamespace(returncode=int(not isinstance(data, bytes)), stdout=data)

    def call(self, *args):
        self.calls.append(args)
        return b"" if self.files[args[1] + ":" + args[3]] is DELETED else b"present"

    def run(self, handler, revision, paths):
        self.calls = []
        self.files = {revision + ":" + path: data for path, data in paths}
        event = {"repository": "fixture", "after": revision,
                 "evidence": {"changedPaths": [path for path, _ in paths]}}
        try:
            result = handler(self, event)
        except (ValueError, TypeError, AttributeError) as exc:
            result = (type(exc).__name__, str(exc))
        rows = self.db.execute("SELECT id,payload FROM events ORDER BY seq")
        return (result, self.calls, [tuple(row) for row in rows],
                self.db.execute("SELECT COUNT(*) FROM deliveries").fetchone()[0])


class Notify(unittest.TestCase):
    def setUp(self):
        self.old = Replay(self.enterContext(Ledger(":memory:")))
        self.new = Replay(self.enterContext(Ledger(":memory:")))

    def compare(self, *paths, revision="A"):
        expected = self.old.run(original, revision, paths)
        actual = self.new.run(writer_attention.landing, revision, paths)
        self.assertEqual(actual, expected)
        result, calls, facts, deliveries = actual
        self.assertEqual(deliveries, 0)
        return result, calls, facts

    def test_only_top_level_receipts_at_the_landed_revision_even_without_a_job_file(self):
        empty = {"revision": "A", "jobReceipts": {}}
        self.assertEqual(self.compare(), (empty, [], []))
        ignored = ["README.md", FLAT.replace("result.json", "outputs/result.json"),
                   OTHER.replace("12/03", "12/04"), "verification/results/undated/result.json"]
        self.assertEqual(self.compare(*[(p, UNREADABLE) for p in ignored]), (empty, [], []))
        result, calls, facts = self.compare((FLAT, DELETED), (SHARD, PASSED))
        self.assertEqual(calls, [("cat-file", "blob", "A:" + FLAT), ("ls-tree", "A", "--", FLAT),
                                 ("cat-file", "blob", "A:" + SHARD)])
        self.assertEqual(result, {"revision": "A", "jobReceipts": {"a": hashlib.sha256(PASSED).hexdigest()}})
        self.assertEqual(len(facts), 1)

    def test_retries_and_restoration_at_another_revision(self):
        first = self.compare((FLAT, PASSED))
        self.assertEqual(self.compare((FLAT, PASSED)), first)
        self.assertEqual(self.compare((FLAT, DELETED), revision="B")[2], first[2])
        error, _, facts = self.compare((FLAT, PASSED), revision="C")
        self.assertEqual(error, ("ValueError", "event identity already names different evidence"))
        self.assertEqual(facts, first[2])
        self.assertEqual(len(self.compare((FLAT, PASSED + b" "), revision="C")[2]), 2)

    def test_dual_layouts_keep_distinct_content_but_return_the_last_digest(self):
        paths = [(SHARD, PASSED), (FLAT, FAILED), (SHARD, PASSED)]
        result, calls, facts = self.compare(*paths)
        self.assertEqual(result["jobReceipts"], {"a": hashlib.sha256(PASSED).hexdigest()})
        self.assertEqual(len(calls), 3)
        self.assertEqual([json.loads(raw)["observations"][0]["reason"] for _, raw in facts],
                         ["job-passed", "job-failed"])
        self.assertEqual(self.compare(*paths)[2], facts)

    def test_a_failure_stops_reads_after_the_durable_prefix_and_a_retry_converges(self):
        for data, kind in [(UNREADABLE, "ValueError"), (b"{", "JSONDecodeError"),
                           (b"{}", "ValueError"), (PASSED, "ValueError"), (b"[]", "AttributeError"),
                           (b'{"id":"20261203-b","status":true}', "TypeError")]:
            with self.subTest(kind=kind):
                error, calls, facts = self.compare((FLAT, PASSED), (OTHER, data), (SHARD, FAILED))
                self.assertEqual(error[0], kind)
                self.assertEqual([c[2] for c in calls if c[0] == "cat-file"], ["A:" + FLAT, "A:" + OTHER])
                self.assertEqual(len(facts), 1)
        _, _, complete = self.compare((FLAT, PASSED), (OTHER, b'{"id":"20261203-b"}'), (SHARD, FAILED))
        self.assertEqual(len(complete), 3)
        self.assertEqual(facts, complete[:1])

    def test_replay_needs_only_the_projection_and_original_digest(self):
        raw = encoded({"id": "a", "status": "passed", "finishedAt": None, "job": {"command": "unused"},
                       "collected": {"outputs": ["unused"], "conflicts": ["unused"]},
                       "attention": ["no verdict", "not applied"]}).encode()
        projected = landings.project_receipt(FLAT, "a", raw)
        frozen = encoded(asdict(projected))
        self.assertNotIn("unused", frozen)
        self.assertIn("finishedAt", projected.fields)
        self.assertNotIn("problem", projected.fields)
        self.assertEqual(projected.digest, hashlib.sha256(raw).hexdigest())
        replayed = landings.receipt_fact("fixture", "A", landings.Receipt(**json.loads(frozen)))
        _, _, facts = self.compare((FLAT, raw))
        self.assertEqual(facts, [(replayed["id"], encoded(replayed))])

    def test_reason_order_and_v1_bytes(self):
        fields = [
            {}, {"status": None}, {"status": "passed", "problem": True, "collected": 1, "attention": 1},
            {"status": "failed", "collected": {"conflicts": ["x"]}, "attention": ["not applied", "ignored"]},
            {"status": "passed", "finishedAt": "a\u2603", "attention": [
                "was held back by CPU quota", "the estimate", "not applied", "not applied",
                "this resolution fetched from x", "no verdict", "kernel killed", "running out of memory",
                "x was not produced", "other"]},
            {"status": "error", "finishedAt": True}, {"status": "error", "finishedAt": 1},
        ]
        paths = [(f"verification/results/{i}/result.json", encoded(dict(data, id=str(i))).encode())
                 for i, data in enumerate(fields)]
        _, _, facts = self.compare(*paths)
        self.assertEqual(len(facts), len(fields))
        # Pin the shared policy, identity and encoder too. Python equality conflates True and 1.
        self.assertEqual(hashlib.sha256(encoded(facts).encode()).hexdigest(),
                         "086b5382aa838ee9865337b6e213b6495d8049f16ad122205f9c173bf4f15eb7")


if __name__ == "__main__":
    unittest.main()
