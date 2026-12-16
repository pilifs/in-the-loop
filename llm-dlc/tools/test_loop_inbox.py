"""In-memory assembly collections, including ambiguity and partial disclosure."""
import json
from random import Random
import unittest
from unittest.mock import patch

from loop_review import capture, digest, encode, inbox_capture, native
from test_viewer_snapshot_jobs import fixture
import immutable

PREFIX = inbox_capture.PREFIX
ATTEMPT = "verification/assembly/attempts"
SCOPE = dict(case="verification/projects/org/repo/1/base", generation="a" * 64, producer="worker")
NOTICE = f"{PREFIX}/worker/attempt.json"


def collection(key="one", attempt="attempt", attention=None, conflicts=None, number=1):
    alerts = attention if attention is not None else ["took 4× the estimate"]
    labels = {"proof-" + ("line" if k == "case" else k): [v] for k, v in SCOPE.items()}
    tree = fixture(key, spec=dict(labels=labels, steps=[]),
                   receipt=dict(sourceCommit="1" * 40, outputs=[dict(path="a", sha256="b" * 64)],
                                attempt=dict(id=attempt, number=number), attention=alerts,
                                estimate=dict(durationSeconds=1), limits=dict(timeoutSeconds=10), steps=[]))
    tree.sha = "f" * 40
    source = f"verification/results/{key}/result.json"
    job = json.loads(tree[f"verification/jobs/{key}.json"])
    base = f"{ATTEMPT}/{key}/{attempt}"
    tree[base + "/spec.json"] = immutable.encoded(job)
    original = tree[base + "/receipt.json"] = tree[source]
    manifest = dict(SCOPE, schema="proof-line-attempt/v1", job=key, status="passed", source="1" * 40,
                    attempt=attempt, number=number, receiptSha256=digest(original),
                    specSha256=digest(immutable.encoded(job)),
                    outputs=[dict(path="a", baseSha256=None, sha256="b" * 64)])
    tree[base + "/manifest.json"] = immutable.encoded(manifest)
    result = json.loads(original)
    result["collected"] = dict(conflicts=conflicts or [], staged=digest(original))
    if conflicts:
        result["attention"].append("A conflicting file")
    tree.add(source, result)
    tree[f"{PREFIX}/worker/{attempt}.json"] = immutable.encoded(
        dict(manifest, attention=result["attention"], integration=conflicts or []))
    return tree


def read(tree):
    with patch.object(capture, "tree", return_value=tree):
        return inbox_capture.at(tree.sha)


class InboxCapture(unittest.TestCase):
    def test_one_reconciliation_includes_current_files_and_accounts_for_older_claims(self):
        tree = collection(conflicts=["a"])
        previous = collection(attempt="prior")
        tree.update({p: data for p, data in previous.items() if p.startswith((PREFIX, ATTEMPT))})
        seen = set()
        original = tree.read_many

        def once(paths):
            self.assertTrue(seen.isdisjoint(paths))
            seen.update(paths)
            return original(paths)

        baseline = capture.capture(tree)
        with patch.object(tree, "read_many", once):
            history, facts, report = read(tree)
        self.assertEqual(history, baseline)
        self.assertEqual(report["historySha256"], digest(encode(history)))
        self.assertEqual(report["inboxSha256"], digest(encode(facts)))
        self.assertEqual(report["summary"]["byReason"], {"EarlierAttemptClaim": 1})
        self.assertEqual(report["summary"]["byJob"], {"Matched": 1})
        self.assertEqual(facts["one"]["conflicts"], 1)
        self.assertEqual(facts["one"]["otherAttention"], 1)
        self.assertEqual(facts["one"]["notificationSha256"], digest(tree[NOTICE]))
        tree[f"{PREFIX}/worker/prior.json"] = b'{"job":"one"}'
        self.assertEqual(read(tree)[2]["summary"]["byReason"], {"Unexpected": 1})

    def test_missing_unverified_and_conflicting_are_different_gaps(self):
        tree = collection()
        raw = tree.pop(NOTICE)
        tree[f"{PREFIX}/wrong/attempt.json"] = raw
        tree[f"{PREFIX}/extra"] = raw
        tree[f"{PREFIX}/worker/empty.json"] = b""
        tree[f"{PREFIX}/worker/broken.json"] = b'{"job":"\\ud800"}'
        _, facts, report = read(tree)
        self.assertFalse(facts)
        self.assertEqual(report["absent"], ["one"])
        self.assertEqual(report["gaps"], {"one": "Missing"})
        self.assertEqual(report["summary"]["byReason"], {"Unexpected": 1, "Unreadable": 3})
        self.assertIn(digest(b""), [r["sha256"] for r in report["rejected"]])
        for new, reason in ((raw + b" ", "Conflict"), (immutable.encoded(dict(json.loads(raw), job="two")),
                                                        "WrongSubject"), (b"{", "Unreadable")):
            tree[NOTICE] = new
            history, facts, report = read(tree)
            self.assertFalse(facts)
            self.assertFalse(report["absent"])
            self.assertEqual(report["gaps"], {"one": reason})
            self.assertEqual(report["summary"]["files"], report["summary"]["rejected"])
            self.assertEqual(history["sourceGaps"], 0)
        tree[NOTICE] = raw
        tree[f"{ATTEMPT}/one/attempt/receipt.json"] += b" "
        history, facts, report = read(tree)
        self.assertFalse(facts)
        self.assertEqual(report["gaps"], {"one": "Unbound"})
        self.assertEqual(history["sourceGaps"], 1)

    def test_ambiguous_destination_rejects_both_jobs_without_hiding_unrelated_notices(self):
        tree = collection()
        for key, attempt in (("two", "attempt"), ("three", "another")):
            extra = collection(key, attempt)
            index = "verification/results/index.json"
            combined = json.loads(tree[index])["results"] + json.loads(extra.pop(index))["results"]
            tree.add(index, dict(schema="verification-results-index/v1", results=combined))
            tree.update(extra)
        _, facts, report = read(tree)
        self.assertEqual(list(facts), ["three"])
        self.assertEqual(report["gaps"], {"one": "Ambiguous", "two": "Ambiguous"})
        self.assertEqual(report["summary"]["byReason"], {"Ambiguous": 1})

    def test_a_matching_notice_cannot_cover_a_retyped_attempt_or_lost_alert(self):
        result = "verification/results/one/result.json"
        for edit in ("number", "order", "count"):
            tree = collection(attention=["x", "y", "x"])
            row = json.loads(tree[result])
            if edit == "number":
                row["attempt"]["number"] = True
            else:
                row["attention"] = ["x", "x", "y"] if edit == "order" else ["x", "y"]
            tree.add(result, row)
            tree[NOTICE] = immutable.encoded(dict(json.loads(tree[NOTICE]), attention=row["attention"]))
            _, facts, report = read(tree)
            self.assertFalse(facts)
            self.assertEqual(report["gaps"], {"one": "Unbound"})

    def test_unbound_sources_and_fabricated_conflicts_cannot_change_the_flag(self):
        for path in ("other", "a"):
            tree = collection(conflicts=[path])
            if path == "a":
                base = f"{ATTEMPT}/one/attempt"
                record = json.loads(tree[base + "/manifest.json"])
                record.pop("source")
                result = json.loads(tree[base + "/receipt.json"])
                result.pop("sourceCommit")
                raw = tree[base + "/receipt.json"] = immutable.encoded(result)
                record["receiptSha256"] = digest(raw)
                tree[base + "/manifest.json"] = immutable.encoded(record)
                collected = json.loads(tree["verification/results/one/result.json"])
                collected.pop("sourceCommit")
                collected["collected"]["staged"] = digest(raw)
                tree.add("verification/results/one/result.json", collected)
                tree[NOTICE] = immutable.encoded(dict(record, attention=collected["attention"], integration=[path]))
            history, facts, report = read(tree)
            self.assertEqual(history["sourceGaps"], 0)
            self.assertFalse(facts)
            self.assertEqual(report["gaps"], {"one": "Unbound"})

    def test_inventory_dispositions_match_the_source_reader(self):
        rng = Random(703)
        for _ in range(100):
            def rows():
                return [(str(rng.randrange(12)), rng.choice(["one", "two", ""]), rng.choice(["x", "y", None]))
                        for _ in range(rng.randrange(18))]
            left, right = rows(), rows()
            actual = inbox_capture._check(left, right)
            with patch.object(native, "library", return_value=None):
                self.assertEqual(inbox_capture._check(left, right), actual)
