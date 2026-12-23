"""Tiny pinned trees exercise historical job reconciliation without any Git process."""
import hashlib
import json
import unittest

from factory.briefs import queue_state
from viewer_snapshot import job_history, watcher_history
from viewer_snapshot.snapshot_inventory import Audit


class Tree(dict):
    def list_paths(self, *prefixes):
        return sorted(p for p in self if any(p.startswith(x + "/") for x in prefixes))

    def read_many(self, paths):
        return {p: self[p] for p in paths if p in self}

    def add(self, path, data):
        self[path] = json.dumps(data).encode()


def fixture(name="one", shard="", spec=None, receipt=None):
    tree = Tree()
    path = f"verification/jobs/{shard}{name}.json"
    job = {"schema": "verification-job/v1", "id": name, **(spec or {})}
    tree.add(path, job)
    digest = hashlib.sha256(json.dumps(job, sort_keys=True).encode()).hexdigest()
    result = {"schema": "verification-result/v1", "id": name, "status": "passed",
              "job": {"path": path, "sha256": digest, "spec": job}, **(receipt or {})}
    location = f"{shard}{name}/result.json"
    tree.add(f"verification/results/{location}", result)
    tree.add(f"verification/results/{shard}index.json", {
        "schema": "verification-results-index/v1",
        "results": [{"id": name, "status": result["status"], "result": location}],
    })
    return tree


def read(tree):
    audit = Audit()
    job_history.collect(tree, audit)
    return ({k: row["data"] for (t, k), row in audit.rows.items()}, audit.details["jobs"], audit)


class QueueJournal(unittest.TestCase):
    def test_a_missing_or_damaged_event_is_named_and_the_others_are_still_read(self):
        def line(action):
            return queue_state.row_bytes(dict(action=action, name="example", time="2026-12-07T22:15:00Z"))

        start, resume = line("start"), line("resume")
        first, second = queue_state.journal_name(1, start), queue_state.journal_name(2, resume)
        for found, disposition, why in ((None, "missing", "missing journal bytes"),
                                        (start.rstrip() + b" ", "invalid", "malformed journal or digest mismatch")):
            files = {queue_state.JOURNAL: line("add"), first: found, second: resume}

            class Tree:
                def list_paths(self, *prefixes):
                    return list(files)

                def read_many(self, paths):
                    return {p: files[p] for p in reversed(paths) if files[p] is not None}

            audit = Audit()
            rows, (problem,) = watcher_history._journal(Tree(), audit)
            self.assertEqual([r["action"] for r in rows], ["add", "resume"])
            self.assertEqual(problem, dict(path=first, why=why))
            source, = (s for s in audit.inputs.values() if s["locator"] == first)
            self.assertEqual(source["disposition"], disposition)


class JobHistory(unittest.TestCase):
    def test_flat_index_matches_own_receipt_and_recovers_old_facets(self):
        name = "20261122-142310-check-every-jackson-feed-from-the-unused"
        jobs, report, audit = read(fixture(name))
        self.assertEqual(report["flatMatches"], {name: "passed"})
        row = jobs[name]
        self.assertEqual((row["status"], row["executionStatus"], row["fulfillmentStatus"]),
                         ("passed", "passed", "fulfilled"))
        self.assertTrue(row["derived"])
        self.assertIsNone(row["conclusion"])
        self.assertEqual(len(audit.provenance["job"][name]), 3)

    def test_turns_stay_in_private_metadata_and_require_exact_receipt_types(self):
        from viewer_export import wire
        submitted = dict(session="submitter", run="single-owner", turn=dict(leg=2, cycle=1))
        tree = fixture(spec=dict(submitted=submitted))
        rows, details, audit = read(tree)
        self.assertEqual(audit.coverage["job"], "complete")
        expected = dict(leg=2, cycle=1, sessionSha256=wire.logical_hash(["job-session/v1", "submitter"]))
        self.assertEqual(details["submissionTurns"], {"one": expected})
        self.assertNotIn("turn", rows["one"])
        path = "verification/results/one/result.json"
        receipt = json.loads(tree[path])
        for retyped in (True, 1.0):
            receipt["job"]["spec"]["submitted"]["turn"]["cycle"] = retyped
            tree.add(path, receipt)
            self.assertFalse(read(tree)[0])
        for bad in (True, 0, -1, 1.0, 10**9, "1"):
            submitted["turn"]["cycle"] = bad
            _, details, audit = read(fixture(spec=dict(submitted=submitted)))
            self.assertNotIn("submissionTurns", details)
            self.assertEqual(audit.coverage["job"], "partial")

    def test_equal_copies_merge_but_conflicts_or_other_jobs_never_win(self):
        receipt = "verification/results/one/result.json"
        duplicate = "verification/results/undated/one/result.json"
        tree = fixture()
        tree[duplicate] = tree[receipt]
        jobs, report, audit = read(tree)
        self.assertEqual(list(jobs), ["one"])
        self.assertEqual(sum(r["disposition"] == "duplicate" for r in audit.inputs.values()), 1)
        tree[duplicate] += b" "
        self.assertEqual(read(tree)[1]["conflicts"], {"one": "divergent copies"})
        del tree[duplicate]
        for modified in ({"id": "two"}, {"status": "failed"}, {"job": {"spec": {"id": "two"}}}):
            tree = fixture(receipt=modified)
            if "status" in modified:
                tree["verification/results/index.json"] = fixture()["verification/results/index.json"]
            with self.subTest(modified=modified):
                jobs, report, audit = read(tree)
                self.assertFalse(jobs)
                self.assertEqual(audit.coverage["job"], "partial")
                self.assertIn("one", report["conflicts"])

    def test_index_alone_is_not_a_receipt_and_unknown_schemas_stay_out(self):
        tree = fixture("20261209-120000-task", "2026/12/09/")
        tree.pop("verification/results/2026/12/09/20261209-120000-task/result.json")
        tree.update(fixture("other", "undated/", receipt={"schema": "future"}))
        jobs, report, audit = read(tree)
        row = jobs["20261209-120000-task"]
        self.assertIsNone(row["status"])
        self.assertIsNone(row["executionStatus"])
        self.assertFalse(row["derived"])
        self.assertNotIn("other", jobs)
        self.assertIn("unsupported", {r["disposition"] for r in audit.inputs.values()})

        # The indexed collector receipt arrived before the producer workspace.
        tree = fixture(spec={"schema":"itl-job/v2"}, receipt={"schema":"itl-job-result/v2","sourceCommit":"b"*40})
        tree.pop("verification/jobs/one.json")
        self.assertFalse(read(tree)[0])  # the index must confirm the exact source and result path
        ix = json.loads(tree["verification/results/index.json"])
        ix["results"][0]["sourceCommit"] = "b"*40
        tree.add("verification/results/index.json", ix)
        jobs, report, audit = read(tree)
        self.assertEqual(report["embeddedSpecs"], ["one"])
        self.assertEqual(jobs["one"]["status"], "passed")
        path = "verification/results/one/result.json"
        doc = json.loads(tree[path])
        doc["job"]["spec"]["title"] = "changed"
        tree.add(path, doc)
        self.assertFalse(read(tree)[0])

    def test_delivery_and_conclusion_are_independent_of_execution(self):
        receipt = dict(status="failed", execution={"status": "passed"},
                       fulfillment={"state": "unfulfilled"}, conclusion={"state": "open"})
        jobs, report, audit = read(fixture("one", "undated/", receipt=receipt))
        row = jobs["one"]
        self.assertEqual((row["status"], row["executionStatus"], row["fulfillmentStatus"], row["conclusion"]),
                         ("failed", "passed", "unfulfilled", "open"))
        self.assertFalse(row["derived"])
        self.assertEqual(audit.coverage["job"], "complete")

    def test_verified_assembly_attempt_and_readiness_gap_are_private_evidence(self):
        key = "a" * 64
        path = f"verification/readiness/receipts/{key}.json"
        sidecar = json.dumps(dict(schema="itl-readiness-receipt/v1", key=key, state="failed")).encode()
        receipt = dict(status="failed", attempt={"id": "attempt", "number": 1}, sourceCommit="3" * 40,
                       outputs=[{"path": path, "sha256": hashlib.sha256(sidecar).hexdigest()}])
        tree = fixture(spec={"labels": {"readiness": [key]}}, receipt=receipt)
        tree.add("verification/jobs/two.json", {"id": "two", "schema": "itl-job/v2", "needs": [{"readiness": key}]})
        tree["verification/results/one/outputs/" + path] = sidecar
        base = "verification/assembly/attempts/one/attempt/"
        tree[base + "spec.json"] = tree["verification/jobs/one.json"]
        tree[base + "receipt.json"] = tree["verification/results/one/result.json"]
        tree.add(base + "manifest.json", dict(
            schema="proof-line-attempt/v1", attempt="attempt", number=1, job="one", status="failed", source="3" * 40,
            specSha256=hashlib.sha256(tree[base + "spec.json"]).hexdigest(),
            receiptSha256=hashlib.sha256(tree[base + "receipt.json"]).hexdigest()))
        jobs, report, audit = read(tree)
        self.assertEqual(report["attempts"][0]["disposition"], "imported")
        self.assertEqual(report["unknown"]["two"], "no job receipt, failed readiness recorded")
        self.assertIsNone(jobs["two"]["status"])
        tree[base + "receipt.json"] += b" "
        tree["verification/results/one/outputs/" + path] += b" "
        jobs, report, audit = read(tree)
        self.assertEqual(report["attempts"][0]["disposition"], "invalid")
        self.assertEqual(report["unknown"]["two"], "no job receipt, failed resolver recorded")
        self.assertIsNone(jobs["two"]["status"])


if __name__ == "__main__":
    unittest.main()
