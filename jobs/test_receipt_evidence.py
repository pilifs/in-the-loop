"""Compare four existing readers on the same invented landings. No job runs or public history changes."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "llm-dlc/tools"), str(ROOT / "lib/tools")]
from cost_tier import cost
from engine.python import itl_work
from factory.base.refs import PREFIX
from factory.landing import landing_relay
from factory.services import dark_box
from jobs import audit, pipeline, records, result_inventory as private, result_inventory_lab as lab
from jobs.test_result_inventory import collect
from viewer_export import readers
from viewer_snapshot import job_history
from viewer_snapshot.snapshot_inventory import Audit


JOB = "20260403-183000-invented"
OTHER = "20260402-183000-older"
SPEC = records.layout.job_rel(JOB, "flat")
RESULT = records.layout.result_rel(JOB, "flat") + "/result.json"
SHARD = records.layout.result_rel(JOB, "shards") + "/result.json"
OBSERVED = "JobReceiptObserved"


def specification(job=JOB):
    return dict(schema="itl-job/v2", id=job, title="Test example", description="An invented single step with no outputs.",
                purpose="build", resources=dict(cpus=1, memory="1g", duration="1m"), steps=[dict(name="invented", run="true")])


def receipt(job=JOB):
    spec = specification(job)
    return dict(schema="itl-job-result/v2", id=job, title="Test example", summary="Finished", status="passed", attention=[],
                job=dict(path=records.layout.job_rel(job, "flat"), sha256=records.spec_digest(spec), spec=spec),
                sourceCommit="a" * 40, startedAt="2026-04-03T18:30:00Z", finishedAt="2026-04-03T18:30:01Z",
                runner=dict(host="trial"), estimate={}, limits={}, usage=dict(wallSeconds=1), environment={}, outputs=[],
                steps=[dict(index=1, name="invented", run="true", status="passed")],
                execution=dict(status="passed", steps=dict(planned=1, ran=1, asExpected=1), stopped=None),
                fulfillment=dict(state="fulfilled", unmet=[]),
                timing={k: dict(state="measured", seconds=n) for k, n in
                        zip(("queueWait", "elapsed", "preparation", "requestedSteps"), (0, 1, 0, 1))})


def saved(job=JOB, *, day=False, **changes):
    """Separate expected evidence. Never ask the receipt or its row builder for these facts."""
    prefix = "2026/04/03/" if day else ""
    row = dict(id=job, title="Test example", status="passed", summary="Finished", attention=[], capabilities=[],
               purpose="build", links={}, sourceCommit="a" * 40, finishedAt="2026-04-03T18:30:01Z", wallSeconds=1,
               peakMemoryBytes=None, estimate={}, host="trial", result=prefix + job + "/result.json")
    row.update(changes)
    schema = "verification-results-index/v1"
    if not day:
        return {lab.ROOT_INDEX: pipeline.json_bytes(dict(schema=schema, results=[row]))}
    return {lab.ROOT_INDEX: pipeline.json_bytes(dict(schema=schema, shards=[prefix[:-1]], results=[])),
            "verification/results/" + prefix + "index.json":
                pipeline.json_bytes(dict(schema=schema, shard=prefix[:-1], results=[row]))}


@cost("tool")
@unittest.skipUnless(shutil.which("itl"), "needs the local ITL client")
class ReceiptEvidence(unittest.TestCase):
    def setUp(self):
        self.program = shutil.which("itl")
        self.lab = self.enterContext(lab.history())
        self.early = {RESULT: pipeline.json_bytes(receipt())}
        self.ordinary = self.early | {SPEC: pipeline.json_bytes(specification())}

    def tearDown(self):
        # Only synthetic Git objects change. No reader may materialize a missing job or index in the checkout.
        self.assertEqual(subprocess.check_output(["git", "ls-files", "--cached", "--others", "--", "verification"],
                                                cwd=self.lab.root), b"")

    def compare(self, files, *, earlier=None):
        """Only the collector reads a disposable working copy. All other readers use the same pinned files."""
        if earlier is None:
            frozen = self.lab.advance(files)
            revision = self.lab.line
        else:
            frozen, revision = earlier
        root = self.lab.root
        indexes = collect(root, files)
        check = audit.Audit(root, revision)
        check.read_specs()
        check.read_receipts()
        check.check_indexes()
        projection = private.project(root, *frozen)
        if projection["state"] == "complete":
            self.assertEqual(projection["documents"], indexes)
            self.assertEqual(projection["scope"]["commit"], revision)
        else:
            self.assertNotIn("documents", projection)
        viewer = Audit()
        job_history.collect(readers.GitPinned(root, revision), viewer)
        return dict(pin=(frozen, revision), collector=indexes,
                    discrepancies={d["kind"] for d in check.discrepancies}, notes={n["kind"] for n in check.notes},
                    projection=projection.get("reason", projection["state"]), jobs=viewer.details["jobs"],
                    coverage=viewer.coverage["job"], dispositions={v["disposition"] for v in viewer.inputs.values()},
                    rows={k: v["data"]["status"] for (_, k), v in viewer.rows.items()})

    def quarantine(self, answer, why):
        self.assertEqual(answer["coverage"], "partial")
        self.assertNotIn(JOB, answer["rows"])
        self.assertIn(why, answer["jobs"]["conflicts"][JOB])

    @cost("tool")
    def test_the_same_early_receipt_before_and_after_specification_landing_and_correction(self):
        self.assertEqual(pipeline.validate(specification(), "job.schema.json"), [])
        self.assertEqual(pipeline.validate(receipt(), "result.schema.json"), [])
        files = self.early | saved()
        early = self.compare(files)
        self.assertEqual(early["collector"], saved())
        self.assertEqual(early["discrepancies"], {"receipt-without-spec"})
        self.assertEqual(early["projection"], "receipt-without-spec")
        self.assertEqual((early["rows"], early["coverage"], early["jobs"]["embeddedSpecs"]), ({JOB: "passed"}, "complete", [JOB]))
        ordinary = self.compare(self.ordinary | saved())
        self.assertEqual((ordinary["discrepancies"], ordinary["projection"], ordinary["jobs"]["embeddedSpecs"]),
                         (set(), "complete", []))
        self.assertEqual((ordinary["rows"], ordinary["coverage"]), ({JOB: "passed"}, "complete"))
        conflicting = specification()
        conflicting["steps"][0]["run"] = "false"
        later = self.compare(files | {SPEC: pipeline.json_bytes(conflicting)})
        self.assertEqual((later["discrepancies"], later["projection"]), ({"spec-drift"}, "complete"))
        self.quarantine(later, "identity")
        correction = self.compare(self.ordinary | saved())
        self.assertEqual((correction["discrepancies"], correction["rows"], correction["coverage"]),
                         (set(), {JOB: "passed"}, "complete"))
        self.assertEqual(self.compare(files, earlier=early["pin"]), early)

    @cost("tool")
    def test_an_index_derived_from_the_receipt_hides_the_disagreement(self):
        for wrong in (dict(status="failed"), dict(sourceCommit="b" * 40), dict(result="wrong/result.json")):
            with self.subTest(wrong=wrong):
                bad = self.compare(self.early | saved(**wrong))
                self.assertEqual(bad["discrepancies"], {"receipt-without-spec", "index-stale-row"})
                self.assertEqual(bad["projection"], "receipt-without-spec")
                self.quarantine(bad, "index disagrees")
                # A different, invented tree demonstrates the circular shortcut. The earlier tree stays intact.
                circular = self.compare(self.early | bad["collector"])
                self.assertEqual((circular["coverage"], circular["jobs"]["embeddedSpecs"]), ("complete", [JOB]))
                self.assertEqual(circular["discrepancies"], {"receipt-without-spec"})
        no_index = self.compare(self.early)
        self.assertEqual(no_index["discrepancies"], {"receipt-without-spec", "index-missing-row"})
        self.quarantine(no_index, "missing specification")
        later = self.compare(self.ordinary)
        self.assertEqual((later["projection"], later["rows"], later["jobs"]["unindexed"], later["coverage"]),
                         ("complete", {JOB: "passed"}, [JOB], "partial"))

    @cost("tool")
    def test_an_older_batch_and_an_index_alone_preserve_the_omissions(self):
        previous = {records.layout.job_rel(OTHER, "flat"): pipeline.json_bytes(specification(OTHER)),
                    records.layout.result_rel(OTHER, "flat") + "/result.json": pipeline.json_bytes(receipt(OTHER))} | saved(OTHER)
        old = self.compare(previous)
        mixed = self.compare(previous | self.early)
        self.quarantine(mixed, "missing specification")
        self.assertEqual(mixed["projection"], "receipt-without-spec")
        self.assertEqual(mixed["rows"], old["rows"])
        self.assertEqual(mixed["rows"], {OTHER: "passed"})
        only = self.compare(saved())
        self.quarantine(only, "missing specification")
        self.assertIn("index-orphan-row", only["discrepancies"])
        self.assertEqual(json.loads(only["collector"][lab.ROOT_INDEX])["results"], [])
        separate = self.compare(saved() | {SPEC: self.ordinary[SPEC]})
        self.assertEqual((separate["coverage"], separate["rows"]), ("partial", {JOB: None}))
        self.assertIn("missing", separate["dispositions"])

    @cost("tool")
    def test_flat_and_daily_copies_do_not_arbitrate_a_conflict(self):
        daily = {SHARD: self.early[RESULT]}
        early = self.compare(daily | saved(day=True))
        self.assertEqual(early["collector"], saved(day=True))
        self.assertEqual(early["jobs"]["embeddedSpecs"], [JOB])
        separate = self.compare(daily | saved(day=True) | {SPEC: self.ordinary[SPEC]})
        self.assertEqual((separate["projection"], separate["notes"]), ("complete", {"mixed-layout"}))
        same = self.compare(self.ordinary | daily | saved())
        self.assertIn("duplicate", same["dispositions"])
        self.assertIn("duplicate-receipt-identical", same["notes"])
        self.assertEqual(same["coverage"], "complete")
        different = dict(receipt(), status="failed")
        for path, raw in ((SHARD, pipeline.json_bytes(different)),
                          (records.layout.job_rel(JOB, "shards"), pipeline.json_bytes(dict(specification(), title="Changed")))):
            conflict = self.compare(self.ordinary | {path: raw} | saved())
            self.assertEqual(conflict["collector"], saved())
            self.assertIn("duplicate-identity", conflict["discrepancies"])
            self.assertEqual(conflict["projection"], "duplicate-identity")
            self.quarantine(conflict, "divergent copies")

    @cost("tool")
    def test_an_unsupported_receipt_or_broken_embedded_binding_is_not_a_valid_attempt(self):
        changed = receipt()
        changed["job"]["spec"]["steps"][0]["run"] = "false"
        early = self.compare({RESULT: pipeline.json_bytes(changed)} | saved())
        self.quarantine(early, "missing specification")
        for doc, state in ((changed, "complete"), (dict(receipt(), schema="future"), "malformed-receipt")):
            answer = self.compare({SPEC: self.ordinary[SPEC], RESULT: pipeline.json_bytes(doc)} | saved())
            self.assertEqual((answer["collector"], answer["discrepancies"], answer["projection"]), (saved(), set(), state))
            self.quarantine(answer, "identity")
        self.assertIn("unsupported", answer["dispositions"])

    @cost("tool")
    def test_a_matching_saved_row_cannot_attest_to_the_job_command(self):
        other = receipt()
        other["job"]["spec"]["steps"][0]["run"] = other["steps"][0]["run"] = "echo example"
        other["job"]["sha256"] = records.spec_digest(other["job"]["spec"])
        self.assertNotEqual(other["job"]["sha256"], receipt()["job"]["sha256"])
        self.assertEqual(pipeline.validate(other, "result.schema.json"), [])
        files = {RESULT: pipeline.json_bytes(other)} | saved()
        alone = self.compare(files)
        self.assertEqual(alone["collector"], saved())
        self.assertEqual((alone["coverage"], alone["jobs"]["embeddedSpecs"]), ("complete", [JOB]))
        self.assertEqual(alone["projection"], "receipt-without-spec")
        later = self.compare(files | {SPEC: self.ordinary[SPEC]})
        self.assertEqual(later["discrepancies"], {"spec-drift"})
        self.quarantine(later, "identity")

    @cost("tool")
    def test_a_missing_admission_or_withheld_prefix_has_no_private_answer(self):
        raw, pin = self.lab.advance(self.ordinary | saved())
        self.assertEqual(private.project(self.lab.root, raw, pin)["state"], "complete")
        missing = json.loads(raw)
        last = missing["answers"][0]["events"].pop()
        self.assertEqual(last["event"]["kind"], "CommitLanded")
        missing["seq"] -= 1
        short = json.dumps(missing).encode()
        for prefix, selection, state in ((short, replace(pin, prefix_sha256=sha256(short).hexdigest()), "incomplete"),
                                         (raw, replace(pin, clearance="held"), "held"),
                                         (raw, replace(pin, clearance="unknown"), "incomplete")):
            response = private.project(self.lab.root, prefix, selection)
            self.assertEqual(response["state"], state)
            self.assertNotIn("documents", response)
            self.assertNotIn("scope", response)

    @cost("tool")
    def test_an_observation_can_identify_admitted_bytes_but_cannot_supply_the_missing_witness(self):
        # Freeze both dedicated landing answers before adding observations to this throwaway journal.
        first = self.compare(self.early)
        moved = self.compare({SHARD: self.early[RESULT]})
        self.assertEqual(first["projection"], "receipt-without-spec")
        self.quarantine(first, "missing specification")
        lab_writer = self.lab.writer
        actor = itl_work.service("fixture-observer")
        observer = itl_work.Work(self.lab.root, program=self.program, by=actor, attempts=1, timeout=5)
        digests = []
        for i, (answer, path) in enumerate(((first, RESULT), (moved, SHARD))):
            frozen, revision = answer["pin"]
            raw, pin = frozen
            self.assertEqual((pin.clearance, pin.prefix_sha256), ("clear", sha256(raw).hexdigest()))
            admitted, = self.lab.work.events(kind="CommitLanded", commit=revision)
            self.assertEqual(admitted["recorded"]["by"], landing_relay.RECORDER)
            self.assertEqual(admitted, json.loads(raw)["answers"][0]["events"][-1])
            landing = admitted["event"]
            self.assertEqual(landing["id"], "landing-record/" + pin.record)
            event = dark_box.descriptor(lab_writer, landing)
            self.assertEqual(lab_writer.ref(PREFIX + "checked/" + revision), landing["data"]["landing"])
            self.assertEqual(event["after"], revision)
            self.assertEqual(event["tree"], self.lab.writer.call("rev-parse", revision + "^{tree}").decode().strip())
            paths = lab_writer.changes(event["before"], revision)
            # Use the existing decision rule only. No live consumer, follow-up or scheduler.
            decisions = dark_box.follows(lab_writer, landing, dict(event, evidence={"changedPaths": paths}))
            (kind, item, facts), = [row for row in decisions if row[0] == OBSERVED]
            self.assertEqual(list(observer.events(kind=kind, commit=revision)), [])
            observer.apply(itl_work.record(f"observation-{i}", kind, 1, item, facts, actor=actor,
                                           inputs=[landing["id"]]), id=f"record-{i}")
            observed, = observer.events(kind=kind, commit=revision)
            self.assertEqual(observed["recorded"]["by"], actor)
            seen = observed["event"]
            self.assertEqual((seen["inputs"], seen["item"]), ([landing["id"]], "job/" + JOB))
            data = seen["data"]
            self.assertEqual(set(data), {"line", "receipt", "reasons"})
            self.assertEqual((data["line"], data["reasons"]), (revision, [{"level": "info", "reason": "job-passed"}]))
            digests.append(data["receipt"])
            # Get the path from the independently selected tree, never from the receipt or its digest.
            tree = records.Snapshot(self.lab.root, revision)
            self.assertEqual((tree.indexes(), tree.specs()), ([], {}))
            self.assertEqual(tree.receipts(), {JOB: [path]})
            blob = tree.read([path])[path]
            self.assertEqual(sha256(blob).hexdigest(), data["receipt"])
            doc = json.loads(blob)
            self.assertEqual((doc["id"], doc["status"], doc["sourceCommit"]), (JOB, "passed", "a" * 40))
            self.assertEqual(records.spec_digest(doc["job"]["spec"]), doc["job"]["sha256"])
            self.assertEqual(answer["collector"], saved(day=path == SHARD))
            self.assertEqual(private.project(self.lab.root, *frozen)["reason"], "receipt-without-spec")
        self.assertEqual(digests[0], digests[1])
        self.assertNotEqual(first["collector"], moved["collector"])


if __name__ == "__main__":
    unittest.main()
