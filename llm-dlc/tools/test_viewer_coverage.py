"""Small, in-process checks of the evidence boundaries. No operational data is opened."""
import ast
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from factory.briefs import queue_history as history
from viewer_export import RecordsStore, wire
from viewer_export import coverage_policy as policy
from test_viewer_export_protocol import TEST_ANCHOR, write_seed_dir, synthetic_record_rows

ROOT = Path(__file__).resolve().parents[2]


class Evidence(unittest.TestCase):
    def test_legacy_pair_digests_and_current_review_rules(self):
        def event(ref):
            raw = (ROOT / ref["path"]).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), ref["sha256"])
            return json.loads(raw)
        counts = Counter()
        for ref in history.EVIDENCE["observations"]:
            row = event(ref)
            counts[row["action"]] += 1
            self.assertFalse(history.replay([row])["differences"])
            self.assertTrue(history.replay([{**row, "time": ""}])["differences"])
        self.assertEqual(counts, history.EVIDENCE["observedActionCounts"])
        for pair in history.EVIDENCE["reviewPairs"]:
            note, tx = event(pair["note"]), event(pair["transition"])
            actual = history.replay([note, tx])
            self.assertFalse(actual["differences"])
            self.assertEqual(actual["legacyReviews"][0]["outcome"], pair["outcome"])
            altered = copy.deepcopy(tx)
            altered["operations"][0]["input"]["generation"] = "other"
            for rows in ([tx], [tx, note], [note, note, tx], [note, altered],
                         [dict(note, domainRun="other"), tx], [dict(note, why="other"), tx],
                         [note, dict(tx, id="new")], [note, dict(tx, time="different")]):
                self.assertTrue(history.replay(rows)["differences"])
        self.assertFalse(history.replay([note, tx, event(history.EVIDENCE["dependentTransition"])])["differences"])

    def test_new_queue_observations_are_classified_and_never_advance(self):
        # Some of these stand only in old logs (llm-dlc/retired.md).
        actions = {"add","hold","resume","start","unblocked","return","dead-letter","release","reopen",
                   "remove","reported","done","reuse-handoff","source-handoff","settled","await-round",
                   "round-abandoned","transition"} | history.INFORMATION | history.OBSERVATIONS.keys()
        for node in ast.walk(ast.parse((ROOT/"llm-dlc/tools/brief_queue.py").read_text())):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "log"
                    and len(node.args) > 1 and isinstance(node.args[1], ast.Constant)):
                self.assertIn(node.args[1].value, actions)
        for action in ("review-waived", "review-pending"):
            row = dict(time="now", action=action, name="case", by="operator", why="because",
                       domainRun="case-1", head=["a"*40])
            replay = history.replay([row])
            self.assertEqual(replay["informational"], {action: 1})
            self.assertFalse(replay["compared"])
            self.assertTrue(history.replay([dict(row, domainRun="")])["differences"])
        self.assertTrue(history.replay([dict(row, action="unknown")])["differences"])

    def test_metrics_provenance_and_a_real_zero(self):
        source = dict(log_sha256="a"*64, redaction_policy=11)
        m = dict(session_id="s", log=dict(sha256="a"*64), redaction_policy=11)
        metrics = dict(session_id="s", totals=dict(api_calls=0), by_day=[], source=source)
        self.assertIsNone(policy.metrics_gap("s", m, metrics))
        for other in (None, {}, dict(metrics, session_id="x"), dict(metrics, source={}),
                      dict(metrics, source=dict(source, log_sha256="b"*64)),
                      dict(metrics, source=dict(source, redaction_policy=10))):
            self.assertTrue(policy.metrics_gap("s", m, other))

    def test_copy_requires_referenced_evidence_and_checks_nested_strings(self):
        doc = json.loads((ROOT/policy.COPY).read_bytes())
        def lookup(kind, key):
            return dict(reviews=[dict(claims=[dict(id="1", sides=dict(fix=dict(conclusion="established")))])])
        self.assertFalse(policy.editorial(doc, lookup)[1])
        self.assertTrue(policy.editorial(doc, lambda *_: None)[1])
        self.assertTrue(policy.editorial({"copy":[]}, lookup)[1])
        slots = doc["copy"]
        for change in (dict(origin="other"),dict(draft=True),dict(text="")):
            self.assertTrue(policy.editorial({"copy":[dict(slots[0], **change), *slots[1:]]}, lookup)[1])
        with self.assertRaises(wire.CollisionError):
            policy.editorial({"copy":slots+slots}, lookup)
        prompts = next(r for r in slots if r["page"] == "prompts")
        prompts["text"] = json.dumps([dict(title="Question", text="[insert here]")])
        self.assertTrue(policy.editorial(doc, lookup)[1])

    def test_pending_coverage_survives_restart_until_all_destinations_ack(self):
        with tempfile.TemporaryDirectory() as td:
            root, epoch = Path(td), wire.new_epoch()
            seed = wire.load_seed_dir(write_seed_dir(root/"seed", epoch=epoch,
                rows=synthetic_record_rows(), resume=TEST_ANCHOR))
            with RecordsStore(root/"store", "dev", epoch) as store:
                store.adopt_seed(seed, destinations=["one","two"])
                seq = store.next_seq()
                for status in ("unavailable", "partial", "complete"):
                    self.assertIsNone(store.apply_changes(source=seed.source,coverage=dict(seed.coverage, brief=status)))
                self.assertEqual(seq, store.next_seq())
            with RecordsStore(root/"store", "dev", epoch) as store:
                self.assertEqual(store.get_meta_json("pending_coverage", {})["watermark"], seq-1)
                job = dict(store.get_record("job", "job-1").data, status="passed")
                batch = store.apply_changes(source=seed.source,coverage=seed.coverage,
                                            upserts=[("job", "job-1", job, seed.source["at"])])
                for dest in ("one", "two"):
                    self.assertEqual(store.get_meta_json("pending_coverage", {})["batchId"], batch.batch_id)
                    store.record_receipt(destination=dest,batch_id=batch.batch_id,through_seq=seq,
                                         status="complete", accepted_at=seed.source["at"],raw_bytes=b"{}")
                self.assertIsNone(store.get_meta("pending_coverage"))

    def test_expired_or_unlisted_decision_cannot_authorize_a_seed(self):
        with tempfile.TemporaryDirectory() as td:
            seed = wire.load_seed_dir(write_seed_dir(Path(td)/"seed", epoch=wire.new_epoch(),
                rows=synthetic_record_rows(), resume=TEST_ANCHOR, coverage=dict(wire.default_coverage("complete"),
                                                                            brief="partial")))
            d = dict(seedId=seed.seed_id,policy="viewer-dev/1",behavior={"brief":"hide"},
                     owner="test",expires="2000-01-01T00:00:00.000Z", limitations={"brief":"partial"})
            for bad in (d, dict(d, limitations={}, expires="2090-01-01T00:00:00.000Z")):
                with self.assertRaises(wire.SeedError):
                    policy.authorize(seed,bad,"dev",["dev"],Path(td))


if __name__ == "__main__":
    unittest.main()
