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

    # guards: esc-7655c3e77fa74111a0da2a9deeb089aa
    def test_jackson_feature_distinguishes_installed_and_empty_starts(self):
        doc = json.loads((ROOT / policy.COPY).read_bytes())
        slot, = (s for s in doc["copy"] if (s["page"], s["slot"]) == ("home", "featured"))
        feature = json.loads(slot["text"])
        self.assertEqual(feature["changeId"], "pr:github.com/fasterxml/jackson-core#1825")

        # Other established claims on this change cover different intervals.
        parent = "a32eb36d3241d012afadad84e6dc083d2a92549f"
        fix = "c89e614a44f956ca870b391eadf5072185860074"
        assessments = ROOT / "verification/projects/fasterxml/jackson-core/1825" / f"{parent}-{fix}" / "assessments"
        assessment = assessments / "pool-link-coverage-6"
        review = json.loads((assessment / "review.json").read_bytes())
        self.assertEqual(review["revisions"]["parent"], parent)
        self.assertEqual(review["revisions"]["fix"], fix)
        claims = {claim["id"]: claim for claim in review["claims"]}
        questions = {q["id"]: q for q in review["qualifiedQuestions"]}
        receipt = "runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/callback-entry.json"
        cases = json.loads((assessment / receipt).read_bytes())["coverage"]["cases"]

        def coverage(qid, slots, entries):
            self.assertIn(qid, claims.keys())
            self.assertIn(qid, questions.keys())
            self.assertEqual(claims[qid]["implementationSides"], ["fix"])
            side = claims[qid]["sides"]["fix"]
            self.assertEqual(side["conclusion"], "established", qid)
            self.assertEqual(side["receipt"], receipt)
            self.assertEqual(questions[qid]["sides"]["fix"]["outcome"], "established", qid)
            row = side["conditionalCoverage"]
            self.assertEqual(row, questions[qid]["conditionalCoverage"])
            self.assertEqual(row["initialSlots"], slots)
            self.assertEqual(row["entriesAtEndpoint"], entries)
            self.assertEqual(row["maxEntriesAtAnyPrefix"], entries)
            for count in ("completePaths", "prefixes"):
                self.assertEqual(row[count], sum(cases[slot][count] for slot in slots))
            return row

        occupied = coverage("q13", ["A", "B"], 1)
        empty = coverage("q14", ["empty"], 0)
        total = occupied["completePaths"] + empty["completePaths"]
        prefixes = occupied["prefixes"] + empty["prefixes"]
        # Each surface can show just one of these two fields.
        for field in ("lead", "summary"):
            with self.subTest(field=field):
                text = feature[field]
                self.assertIn("With a test pool, exactly one thread reached the pool’s callback in each of the "
                              f"{occupied['completePaths']:,} completed instruction orders.", text)
                self.assertIn(f"With no pool, both returned silently in all {empty['completePaths']:,} orders.",
                              text)
                self.assertNotIn(f"{total:,}", text)
                self.assertIn("In one run,", text)
                self.assertIn("failed on the old code and passed on the fix", text)
                self.assertIn("The checker started both threads at the exchange that clears the pool link "
                              "in the repaired code.", text)

        # The parent trial count belongs to a combined assertion in Jackson's release test.
        comparison = assessments / "pool-link-coverage-2"
        heading = "Concurrent releases and links"
        notes = (comparison / "evidence-notes.md").read_text()
        self.assertIn(f"## {heading}", notes.splitlines())
        section = notes.split(f"## {heading}\n", 1)[1].split("\n## ", 1)[0]
        failed, trials = "2,571", "50,000"
        self.assertIn(f"each ran {trials} trials", section)
        self.assertIn(f"release oracle rejected {failed} trials and the link oracle rejected 7", section)
        self.assertIn("release assertion combines callback count and final link state", section)
        setup, trial, verify, evidence = feature["steps"][:4]
        for revision in (parent, fix):
            self.assertIn(revision[:12], setup["detail"])
        self.assertIn("concurrentPoolReleaseReturnsRecyclerOnce", setup["body"])
        self.assertIn(f"{failed} of {trials} trials failed on the parent", trial["detail"])
        for fact in (comparison.name, heading, "exactly one delivery and a cleared pool link",
                     "cannot tell us how many callbacks were duplicates or predict a failure rate in use"):
            self.assertIn(fact, trial["body"])

        self.assertIn(f"{total:,} completed orders across all three starts", verify["detail"])
        self.assertIn(f"{cases['A']['completePaths']:,} orders with pool A, "
                      f"{cases['B']['completePaths']:,} with pool B and "
                      f"{empty['completePaths']:,} with no pool", verify["body"])
        self.assertIn(f"{prefixes:,} prefixes across all three starts", verify["body"])
        heading = "Two repaired releases through typed callback entry"
        self.assertIn(f"## {heading}", (assessment / "review.md").read_text().splitlines())
        for reference in (assessment.name, "Q13", "Q14", heading):
            self.assertIn(reference, evidence["body"])
        for side in ("parent", "fix"):
            self.assertEqual(claims["q12"]["sides"][side]["conclusion"], "open")
        self.assertIn("Q12 remains open on both the parent and repaired revisions", feature["scopeBody"])
        self.assertIn("next two borrowers", feature["scopeBody"])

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
