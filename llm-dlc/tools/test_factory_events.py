"""Contract checks with no queue, provider, destination or proof work."""
import json
from pathlib import Path
import unittest

import factory_events as events
import writer_events
from writer_ledger import fact_document


class Integration(unittest.TestCase):
    def test_progress_is_bounded_by_the_first_gap_and_drops_private_details(self):
        group = events.Group(None)
        records, deliveries = [], []
        for seq, state in enumerate(["done", "pending", "done"], 1):
            row = fact_document("r", "ProjectionRequested", "cost", str(seq),
                                {"handler": "test-costs", "prompt": "private draft"})
            records.append(dict(seq=seq, id=row["id"], kind=row["kind"], payload=row))
            deliveries.append(dict(event=row["id"], kind=row["kind"], consumer="cost", state=state,
                                   tries=1, detail={"reason": "private draft"}))
        writer_events.snapshot(group, records, deliveries)
        self.assertNotIn("private draft", json.dumps(group.rows))
        rows = [dict(r, id=events.identity(r["source"], r["key"])) for r in group.rows]
        report = writer_events.progress(rows)
        self.assertEqual(report["consumers"], [dict(consumer="cost", outstanding=1,
            observedThrough=records[2]["id"], nextOutstanding=records[1]["id"], settledThrough=records[0]["id"])])
        self.assertIsNone(writer_events.progress(rows, "missing")["consumers"][0]["settledThrough"])
        with self.assertRaises(ValueError):
            writer_events.progress(rows[1:])
        with self.assertRaises(ValueError):
            writer_events.snapshot(group, records[::-1], deliveries)

    def test_shared_checker_and_open_formal_claim_remain_distinct(self):
        root = Path(__file__).resolve().parents[2]
        for path in ("apache/commons-io/879", "fasterxml/jackson-core/1693"):
            case = events.Java(root, next((root / "verification/projects" / path).glob("*-*")))
            group = events.Group(None)
            case.register(group)
            self.assertFalse(any(r["kind"] == "ClaimReviewed" for r in group.rows))
            case.collect(group)
            answers = {(r["data"]["claim"], r["data"]["side"]): r["data"]
                       for r in group.rows if r["kind"] == "ClaimReviewed"}
            self.assertEqual(len(case.jobs), 1)
            if path.endswith("879"):
                self.assertEqual(answers["bytes", "parent"]["conclusion"], "refuted")
                self.assertEqual(answers["bytes", "fix"]["conclusion"], "established")
                self.assertEqual(len([r for r in group.rows if r["kind"] == "CheckerExecuted"]), 6)
            else:
                result = answers["owned-input-first-byte", "parent"]
                self.assertEqual(result["conclusion"], "refuted by original JVM")
                self.assertEqual(result["formalConclusion"], "open")
                self.assertTrue(result["checkerBlocker"])
                self.assertNotIn("witnesses", result)

    def test_only_completed_admission_and_no_inline_prompts(self):
        import durable_brief
        import queue_settings
        root = Path(__file__).resolve().parents[2]
        settings = {**queue_settings.DEFAULTS, "kind": "product", "setup": "none",
                    "prompt": "aspirational-product", "first": "private instructions for {brief}"}
        doc = durable_brief.build(brief_id="local-demo", body="private brief body",
                                  flat_settings=settings, origins={k: "entry" for k in settings}, root=root)
        text = durable_brief.render(doc)
        self.assertIn("private instructions", text)
        record = dict(action="add", name="local-demo", revision=1,
                      definitionSha256=doc["definitionSha256"], reason="private reason")
        receipt = dict(name=record["name"], definitionSha256=record["definitionSha256"],
                       admitted=True, commit="1"*40)
        group = events.Group(None)
        with self.assertRaises(ValueError):
            events.admission(group, record, text, None, {"pending": True})
        events.admission(group, record, text, None, receipt)
        self.assertEqual(len(group.rows), 1)
        self.assertEqual(group.rows[0]["data"]["commit"], receipt["commit"])
        self.assertNotIn("private", json.dumps(group.rows))

    def test_launch_follows_the_reservation_and_keeps_controller_identity(self):
        records = []
        for seq, kind in enumerate(("ContinueRun", "LaunchAgentLeg", "AgentLegStarted", "AgentLegEnded"), 1):
            p = fact_document("repo", kind, "run/a", "reservation", {"run": "a", "leg": "2"})
            if seq == 1:
                p["command"] = "reservation"
            records.append(dict(seq=seq, kind=kind, id=p["id"], payload=p))
        group = events.Group(None)
        writer_events.snapshot(group, records, [])
        ids = [events.identity(r["source"], r["key"]) for r in group.rows]
        self.assertEqual(group.rows[1]["inputs"], ids[:1])
        self.assertEqual(group.rows[2]["inputs"], ids[:2])
        self.assertEqual(group.rows[3]["inputs"], [ids[0], ids[2]])

    def test_pending_receipt_keeps_a_registered_side_open_without_an_execution(self):
        from unittest.mock import patch
        root = Path(__file__).resolve().parents[2]
        case = events.Java(root, next((root / "verification/projects/apache/commons-io/879").glob("*-*")))
        group = events.Group(None)
        case.register(group)
        waiting = dict(url=case.pair["url"], revisions=case.plan["revisions"],
                       attempts=[dict(job="later", state="waiting", blocker="waiting for input")],
                       claims=[dict(id="bytes", sides={"parent": dict(conclusion="open", kind="open",
                                                                        blocker="waiting for input")})])
        with patch.object(Path, "read_bytes", return_value=json.dumps(waiting).encode()):
            case.collect(group)
        self.assertEqual([r["kind"] for r in group.rows[-2:]], ["AttemptPending", "ClaimReviewed"])
        self.assertEqual(group.rows[-1]["data"]["blocker"], "waiting for input")
        self.assertEqual(len(group.rows[-1]["inputs"]), 2)

    def test_collector_matches_returned_work_even_when_a_request_arrives_later(self):
        import job_events
        import batch
        from unittest.mock import patch
        import tempfile
        from types import SimpleNamespace

        class Journal:
            def __init__(self):
                self.rows = {}

            def append(self, rows):
                added = []
                for row in rows:
                    ident = events.identity(row["source"], row["key"])
                    entry = dict(row, id=ident)
                    if ident not in self.rows:
                        added.append(ident)
                    if self.rows.setdefault(ident, entry) != entry:
                        raise ValueError("conflicting occurrence")
                return added

            def read(self):
                return list(self.rows.values())

            def view(self, job):
                group, = job_events.progress(self.rows.values(), job)
                return group

        history = Journal()
        spec = dict(id="used", steps=[dict(run="private command")],
                    batch=dict(id="comparison", row="one"))
        work_pin = spec["batch"]["work"] = batch.work_identity(spec)
        receipt = dict(id="used", job=dict(spec=spec, sha256=job_events.spec_digest(spec)),
                       timing=dict(queue=dict(admittedAt="t1")), startedAt="t2", finishedAt="t3",
                       collected=dict(at="t4"), status="passed", attention=["private note"],
                       attempt=dict(id="execution", number=2, previous="earlier"), sourceCommit="a"*40)
        report = dict(collected=[dict(id="used")], uncommitted=[dict(id="used")], already=[])
        with tempfile.TemporaryDirectory() as folder, patch.dict("os.environ", ITL_EVENT_INPUT="", ITL_EVENT_INVOCATION=""), \
                patch.object(job_events, "destination", return_value=history):
            layout = SimpleNamespace(find_result=lambda root, job: root)
            raw = json.dumps(receipt).encode()
            (Path(folder) / "result.json").write_bytes(raw)
            job_events.append_collection(history, list(job_events.collection(Path(folder), report, layout)))
            self.assertFalse(history.view("used")["requests"])
            job_events.append_collection(history, list(job_events.collection(Path(folder), report, layout)))
            self.assertEqual(len(history.rows), 3)
            job_events.direct(Path(folder), spec, "reuse", work_pin)
            job_events.direct(Path(folder), dict(spec, needs=["other"]), "resubmit", "other")
        with self.assertRaises(ValueError):
            list(job_events.receipt_events("different", raw))
        with self.assertRaises(ValueError):
            list(job_events.receipt_events("used", raw.replace(b"private command", b"other command")))
        for token, work in (("a", work_pin), ("b", "unrelated")):
            history.append([
                events.event("jobs/batch", token, "BatchSubmitted", dict(request="logical", attempt=token, batch="comparison")),
                events.event("jobs/batch", token+"/one", "JobResolved",
                    dict(batch="comparison", row="one", requested=dict(job="original", work="first"),
                         returned=dict(job="used", work=work), file_action="map-only"),
                    inputs=[events.identity("jobs/batch", token)])])
        group = history.view("used")
        result, = group["results"]
        self.assertEqual([result[k] for k in ("admittedAt", "startedAt", "finishedAt", "collectedAt")],
                         ["t1", "t2", "t3", "t4"])
        self.assertEqual(result["attempt"]["previous"], "earlier")
        self.assertNotIn("private", json.dumps(history.rows))
        matched = [result["event"]]
        self.assertEqual([r["results"] for r in group["requests"]], [matched, [], matched, []])
        self.assertEqual(group["requests"][2]["requested"]["job"], "original")
        # The earliest demo supplied resolution IDs directly on admission.
        legacy = Journal()
        legacy.append([row for row in history.read() if row["source"] == "jobs/batch"])
        admission, finished, stored = job_events.receipt_events("used", raw)
        original = dict(admission, inputs=[group["requests"][2]["event"]])
        legacy.append([original, finished])
        before = legacy.read()
        self.assertEqual(len(job_events.append_collection(legacy, [admission, finished, stored])), 1)
        self.assertEqual(legacy.read()[:len(before)], before)
        self.assertEqual(job_events.append_collection(legacy, [admission, finished, stored]), [])
        with self.assertRaises(ValueError):
            job_events.append_collection(legacy, [dict(admission, occurred="different")])

    def test_writer_matches_exact_receipt_and_accepted_review_bytes_only(self):
        group = events.Group(None)
        receipt = group.add("collector/job", "pin", "JobCollected", dict(job="job", receiptSha256="pin"))
        answer = group.add("java/path", "side", "ClaimReviewed", dict(reviewSha256="edition"))
        group.add("java/path", "other", "ClaimReviewed", dict(reviewSha256="old"))
        rows = [dict(row, id=events.identity(row["source"], row["key"])) for row in group.rows]
        def record(ident, kind, **payload):
            return dict(payload=dict(id=ident, kind=kind, repository="r", **payload))
        records = [record("ok", "JobReceiptObserved", job="job", receipt="pin"),
                   record("wrong", "JobReceiptObserved", job="job", receipt="other"),
                   record("case", "ReviewEvidenceAvailable", job="job", receipt="pin"),
                   record("view", "ViewPublished", aggregate="review/path", files={"review.json": "edition"}),
                   record("different", "ViewPublished", aggregate="review/else", files={"review.json": "edition"})]
        self.assertEqual(writer_events.evidence_links(rows, records),
                         {"ok": [receipt], "case": [receipt], "view": [answer]})
        rows.append(dict(events.event("writer/r", "ok", "JobReceiptObserved", {}), id="prior"))
        self.assertEqual(writer_events.evidence_links(rows, records)["ok"], [])
