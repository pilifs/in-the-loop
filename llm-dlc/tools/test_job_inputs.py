"""Collect and reopen input handoffs without a runner, writer or readiness store."""
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import factory_events as factory
import batch_observation
import job_events
import job_input_events


def receipt(job, spec=None, **fields):
    spec = dict(id=job, **(spec or {}))
    result = dict(id=job, job=dict(spec=spec, sha256=job_events.spec_digest(spec)), startedAt="start",
                  finishedAt="end", sourceCommit="a"*40, status="passed", outputs=[])
    result.update(fields)
    return json.dumps(result).encode()


def rows(job, raw):
    return [dict(row, id=factory.identity(row["source"], row["key"])) for row in job_events.receipt_events(job, raw)]


def result(history, job):
    group, = job_events.progress(history, job)
    item, = group["results"]
    return item


class JobInputs(unittest.TestCase):
    def test_export_acknowledgment_names_one_receipt_even_after_another_attempt(self):
        raw = receipt("upstream", status="error")
        pin = dict(job="upstream", canonicalCommit="b"*40, receiptSha256=factory.digest(raw))
        spec = dict(resultInputs=[dict(pin, review={"private": "staged"})], needs=[dict(job="gate")])
        legacy = rows("before", receipt("before", spec))
        checked = rows("after", receipt("after", spec, status="failed",
                       runnerRoles=dict(preparation=dict(resultInputsExported=True, state="stopped"))))
        history = legacy + checked + rows("gate", receipt("gate")) + rows("upstream", receipt("upstream"))
        self.assertIsNone(result(history, "after")["resultInputs"][0]["result"])
        self.assertNotIn("consumers", result(history, "gate"))
        upstream = rows("upstream", raw)
        history.extend(upstream)
        before = json.dumps(history)
        old, new = result(history, "before"), result(history, "after")
        self.assertEqual(new["resultInputs"], [dict(pin, result=upstream[0]["id"])])
        self.assertEqual(old["resultInputs"], new["resultInputs"])
        self.assertIsNone(old["resultInputsExported"])
        self.assertTrue(new["resultInputsExported"])
        other, exact = job_events.progress(history, "upstream")[0]["results"]
        self.assertNotIn("consumers", other)
        self.assertEqual([(c["job"], c["exported"]) for c in exact["consumers"]], [("before", None), ("after", True)])
        self.assertEqual(result(upstream + checked, "after"), new)
        self.assertEqual(before, json.dumps(history))
        self.assertNotIn("private", before)
        with self.assertRaisesRegex(ValueError, "another result"):
            job_events.progress([*upstream, *checked[:-1], dict(checked[-1], inputs=[upstream[0]["id"]])])

    def test_retained_source_change_requires_both_jobs_and_the_registered_transition(self):
        import batch
        import project_evidence
        job = "20261129-031533-551-landed-tests-on-the-prepared-inputs"
        output = project_evidence.JobOutput(factory.ROOT, job)
        spec = output.receipt["job"]["spec"]
        registration = spec["batch"]
        with self.assertRaisesRegex(ValueError, "batch work"):
            list(job_events.receipt_events(job, output.raw))
        group = factory.Group(None)
        request = group.add("jobs/batch", "batch", "BatchSubmitted",
                            dict(request="earlier", attempt="batch", batch=registration["id"]))
        group.add("jobs/batch", "row", "JobResolved", dict(
            row=registration["row"], batch=registration["id"], file_action="map-only",
            returned=dict(job=job, work=registration["work"])), request)
        factory.job_result(group, output)
        view, = job_events.progress([dict(r, id=factory.identity(r["source"], r["key"])) for r in group.rows])
        self.assertFalse(view["requests"][0]["results"])
        checked = view["results"][0]["retryRegistration"]
        self.assertEqual(checked["registeredWork"], registration["work"])
        self.assertEqual(checked["specifiedWork"], batch.work_identity(spec))
        self.assertNotEqual(checked["registeredWork"], checked["specifiedWork"])
        stale = batch.read_map(factory.ROOT, registration["id"])
        stale["rows"][registration["row"]]["history"].pop(0)
        with patch.object(batch, "read_map", return_value=stale), self.assertRaisesRegex(ValueError, "batch work"):
            factory.job_result(factory.Group(None), output)
        changed = json.dumps(dict(output.receipt, sourceCommit="0"*40)).encode()
        with self.assertRaisesRegex(ValueError, "batch work"):
            list(job_events.receipt_events(job, changed, root=factory.ROOT))

    def test_requested_pins_stay_with_a_delayed_manifest(self):
        seen = batch_observation.Observation(batch_observation.Invocation("request", "attempt"))
        pin = dict(job="producer", canonicalCommit="a"*40, receiptSha256="b"*64)
        jobs = [dict(id="old", batch=dict(row="a", work="then"), resultInputs=[dict(pin, review=dict(private=True))])]
        seen.begin({"batch": "work"}, "manifest", jobs)
        seen.record(dict(row="a", job="new", did="there"), dict(work="now"), "map-only")
        seen.map_action = "unchanged"
        journal = Mock()
        with patch.dict("os.environ", ITL_EVENT_INPUT=""):
            job_events.observe_batch(journal, seen, jobs)
        records, = journal.append.call_args.args
        rows = [dict(row, id=factory.identity(row["source"], row["key"])) for row in records]
        new, = job_events.progress(rows)
        request, = new["requests"]
        self.assertEqual(request["requestedResultInputs"], [dict(pin, result=None)])
        self.assertEqual((request["requested"]["job"], new["job"]), ("old", "new"))
        self.assertFalse(new["results"])
        self.assertNotIn("private", json.dumps(rows))
        for bad in (None, [{}], [None], [pin, pin], [dict(pin, canonicalCommit="HEAD")]):
            with self.assertRaises(ValueError):
                job_input_events.selected(dict(resultInputs=bad))

    def test_resolver_matches_require_the_job_operation_and_ready_bundle(self):
        key, digest = "a"*64, "b"*64
        spec = dict(workload="resolution", labels=dict(readiness=[key]))
        bundle = dict(key=key, bundleDigest=digest, resolvedBy=dict(job="setup", host="private"))
        needs = dict(needs=[dict(readiness=key)])
        history = rows("consumer", receipt("consumer", needs, readiness=[dict(bundle, view="private")]))
        def resolver(job, verdict, digest):
            verdicts = [dict(key=key, bundleDigest=digest, verdict=verdict, why="private")]
            return rows(job, receipt(job, spec, conclusion=dict(readiness=verdicts)))
        history += resolver("another", "ready", digest) + resolver("setup", "ready", key)
        history += resolver("setup", "withheld", digest)
        self.assertEqual(result(history, "consumer")["readiness"][0]["matches"], [])
        exact = resolver("setup", "ready", digest)
        history += exact
        matches = result(history, "consumer")["readiness"][0]["matches"]
        self.assertEqual(matches, [dict(result=exact[0]["id"], evidence=exact[1]["id"])])
        self.assertNotIn("private", json.dumps(history))
        with self.assertRaisesRegex(ValueError, "disagree"):
            rows("consumer", receipt("consumer", needs, readiness=[bundle],
                 runnerRoles=dict(preparation=dict(inputs=[dict(bundle, bundleDigest=key)]))))
        with self.assertRaisesRegex(ValueError, "requested operations"):
            rows("consumer", receipt("consumer", dict(needs=[]), readiness=[bundle]))

    def test_step_output_can_supply_missing_evidence_without_changing_the_verdict(self):
        key, digest = "a"*64, "b"*64
        spec = dict(workload="resolution", labels=dict(readiness=[key]))
        report = dict(readiness=[dict(key=key, verdict="none")])
        def resolver(**fields):
            data = json.dumps(dict(schema="itl-readiness-receipt/v1", state="ready", key=key,
                                   bundle=dict(digest=digest), **fields)).encode()
            output = dict(path=f"verification/readiness/receipts/{key}.json", sha256=factory.digest(data))
            raw = receipt("setup", spec, conclusion=report, outputs=[output])
            return SimpleNamespace(receipt=json.loads(raw), raw=raw, output=lambda _: data)
        consumer = rows("later", receipt("later", dict(needs=[dict(readiness=key)]),
                        readiness=[dict(key=key, bundleDigest=digest, resolvedBy=dict(job="setup"))]))
        group = factory.Group(None)
        source = resolver()
        factory.job_result(group, source)
        history = consumer + [dict(r, id=factory.identity(r["source"], r["key"])) for r in group.rows]
        self.assertFalse(result(history[:-1], "later")["readiness"][0]["matches"])
        operation, = result(history, "setup")["resolutions"]
        self.assertEqual(operation["verdict"], "none")
        self.assertEqual(operation["output"]["bundleDigest"], digest)
        self.assertEqual(result(history, "later")["readiness"][0]["matches"][0]["evidence"], history[-1]["id"])
        duplicate = factory.Group(None)
        factory.job_result(duplicate, resolver(resolvedBy=dict(job="other")))
        self.assertFalse(any(r["kind"] == "ReadinessReceiptChecked" for r in duplicate.rows))
        with self.assertRaisesRegex(ValueError, "differs"):
            source.output = resolver(resolvedBy=dict(job="other")).output
            factory.job_result(factory.Group(None), source)
