"""Private job exports and reviews using isolated writer refs, synthetic kernel diagnostics and a local archive."""

import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from factory.briefs import brief_queue
from factory.landing.commit_writer import LINE, WriterError
import project_lean
import project_pr
import run_common
from factory.older import sync
from factory.older.sync_commands.writer import submit
from test_writer_workflows import Outage
from factory.landing import writer_effects
import writer_staging
from factory.landing.writer_workspace import jj

import immutable
import lean
import lean_kernel as kernel
import pipeline
import result_inputs
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def export(host, job, revision, name):
    runner = pipeline.Runner({"runner": {"link": [], "state_dir": host.root.parent / "runner", "build_memory": 1024 ** 3}},
                             isolation="none")
    runner.lay_readiness = lambda *_: True
    destination = host.root.parent / name
    preparation = {}
    with patch.object(pipeline, "ROOT", host.root):
        runner.prepare(job, revision, destination, {"runnerRoles": {"preparation": preparation}}, {"attempt": Mock()})
    host.case.assertEqual(preparation.get("resultInputsExported"), True if job.get("resultInputs") else None)
    return destination


def collect(host, files):
    first = host.authority.ref(LINE)
    revision = host.fixture.commit("Collect the fixture result", files)
    result = submit(sync.services(), host.authority, "collect/" + revision, first, revision)
    host.case.assertEqual(result["state"], "accepted", result)
    visible = subprocess.check_output(["git", "-C", host.root, "rev-parse", "--verify", LINE], text=True)
    host.case.assertEqual(visible.strip(), revision)
    return revision


class PrivateResults(unittest.TestCase):
    def check_outputs(self, folder, expected, origins, expected_origins):
        self.assertEqual(origins, expected_origins)
        self.assertEqual({p.relative_to(folder).as_posix(): p.read_bytes()
                          for p in folder.rglob("*") if p.is_file()}, expected)

    def test_mock_collector_outputs(self):
        stage = Path(self.enterContext(tempfile.TemporaryDirectory()))
        directory = "verification/results/undated/fixture"
        kept = stage / directory
        outputs = kept / "outputs"
        outputs.mkdir(parents=True)
        (outputs / "retained").write_bytes(b"kept")
        (kept / "changes.diff").write_bytes(
            b"--- a/changed\n+++ b/changed\n@@ -1 +1 @@\n-before\n+after\n"
            b"--- /dev/null\n+++ b/added\n@@ -0,0 +1 @@\n+new\n")
        source = "a" * 40
        data = {"retained": b"kept", "empty": b"", "copied": b"applied", "changed": b"after\n", "added": b"new\n"}
        items = [dict(path=k, bytes=len(v), sha256=immutable.digest(v)) for k, v in data.items()]
        next(item for item in items if item["path"] == "changed")["sourceSha256"] = immutable.digest(b"before\n")
        items.append(dict(path="removed", change="deleted"))
        raw = immutable.encoded(dict(id="fixture", sourceCommit=source, outputs=items))
        blobs = {"copied": b"applied", "changed": b"later edit", "added": None}
        bases = {(source, "changed"): b"before\n"}

        def recover():
            return result_inputs.recover_outputs(stage, directory, raw, blobs.__getitem__, lambda rev, name: bases[rev, name])

        self.check_outputs(outputs, data, recover(),
                           {"retained": "retained", "empty": "empty", "copied": "applied",
                            "changed": "patch", "added": "patch"})
        (outputs / "added").unlink()
        delta = kept / "changes.diff"
        patch_bytes = delta.read_bytes()
        delta.unlink()
        with self.assertRaisesRegex(ValueError, "lacks verified output bytes for added"):
            recover()
        delta.write_bytes(patch_bytes)
        (outputs / "changed").unlink()
        bases[source, "changed"] = b"wrong base"
        with self.assertRaisesRegex(ValueError, "different collector patch base"):
            recover()
        (outputs / "retained").write_bytes(b"bad!")
        with self.assertRaisesRegex(ValueError, "lacks verified output bytes for retained"):
            recover()

    def test_mock_review_requires_the_exact_collector(self):
        prior = dict(job="fixture", collectorSha256="a" * 64, stage={"canonicalCommit": "b" * 40})
        pin = dict(job=prior["job"], receiptSha256=prior["collectorSha256"],
                   canonicalCommit=prior["stage"]["canonicalCommit"], review=prior)
        with patch.object(writer_staging, "requalify", autospec=True) as verify:
            for field in ("job", "receiptSha256", "canonicalCommit"):
                with self.subTest(field=field), self.assertRaisesRegex(WriterError, "requested collector"):
                    writer_staging.export("writer", "source", {**pin, field: "other"}, "work")
            verify.assert_not_called()
            writer_staging.export("writer", "source", pin, "work")
            verify.assert_called_once_with("writer", "source", prior, work="work")

    # guards: esc-7a35058f5bf549b6ab31486dc1fd96bc
    @cost("tool")
    def test_export_reopens_the_selected_receipt_without_overwriting_the_consumer(self):
        host = Outage(self, baseline_files={"sample/pin.json": "unrelated"})
        job = "fixture"
        folder = "verification/results/undated/" + job
        data = {"sample/pin.json": b"old\n", "applied.txt": b"applied", "retained.txt": b"kept"}
        records = [{"path": k, "bytes": len(v), "sha256": immutable.digest(v)} for k, v in data.items()]
        raw = immutable.encoded({"id": job, "sourceCommit": host.base, "outputs": records})
        tip = collect(host, {folder + "/result.json": raw, "applied.txt": data["applied.txt"],
                             folder + "/outputs/retained.txt": data["retained.txt"],
                             folder + "/changes.diff": "--- /dev/null\n+++ b/sample/pin.json\n@@ -0,0 +1 @@\n+old\n"})
        out = io.StringIO()
        with patch.object(pipeline, "ROOT", host.root), contextlib.redirect_stdout(out):
            pipeline.main(["submit", "--purpose", "build", "--title", "Read the first result",
                           "--description", "Read a canonical pin in the private export", "--run", "true",
                           "--use-result", job, "--dry-run"])
        spec = json.loads(out.getvalue())
        self.assertEqual(spec["format"], 8)
        pin, = spec["resultInputs"]
        self.assertEqual(pin, {"job": job, "receiptSha256": immutable.digest(raw), "canonicalCommit": tip})
        collect(host, {"applied.txt": "later"})
        self.assertEqual(result_inputs.pins(host.root, [job]), [pin])
        self.assertFalse(result_inputs.admission(host.root, [pin]))
        self.assertTrue(result_inputs.admission(host.root, [{**pin, "receiptSha256": "0" * 64}]))
        work = export(host, spec, host.base, "downstream")
        summary = kernel.load(work / "verification/.state/result-inputs/fixture.json")
        self.assertEqual(summary["canonicalCommit"], tip)
        self.check_outputs(work / folder / "outputs", data, summary["outputs"],
                           {"sample/pin.json": "patch", "applied.txt": "applied", "retained.txt": "retained"})
        self.assertEqual((work / "sample/pin.json").read_bytes(), b"unrelated")
        self.assertFalse((work / "applied.txt").exists())
        with self.assertRaisesRegex(ValueError, "collector digest"):
            result_inputs.export(host.root, host.base, work, [{**pin, "receiptSha256": "0" * 64}])
        (work / folder / "result.json").write_bytes(b"other receipt")
        with self.assertRaisesRegex(ValueError, "differs from the job's source"):
            result_inputs.export(host.root, host.base, work, [pin])
        self.assertEqual((work / folder / "result.json").read_bytes(), b"other receipt")
        other = host.fixture.commit("Private competing head")
        with self.assertRaisesRegex(ValueError, "outside the canonical"):
            result_inputs.export(host.root, host.base, work, [{**pin, "canonicalCommit": other}])


    # guards: esc-7a35058f5bf549b6ab31486dc1fd96bc
    @cost("tool")
    def test_five_conflicts_recover_in_the_export_and_the_setup_reader(self):
        import setup
        job = "20261214-010101-repeated-pin"
        directory = pipeline.layout.result_rel(job, "shards")
        paths = [f"outputs/{name}.json" for name in ("pin", "classes", "test", "archive", "runtime")]
        host = Outage(self, baseline_files={p: "existing" for p in paths})
        expected = {p: immutable.encoded({"source": p}) for p in paths}
        outputs = [{"path": name, "bytes": len(data), "sha256": immutable.digest(data)}
                   for name, data in expected.items()]
        raw = immutable.encoded({"id": job, "status": "passed", "sourceCommit": host.base, "outputs": outputs,
                                 "collected": {"applied": [], "conflicts": paths, "kept": paths[:1]}})
        delta = b"".join(f"--- /dev/null\n+++ b/{name}\n@@ -0,0 +1 @@\n+".encode() + expected[name]
                         for name in paths[1:])
        tip = collect(host, {directory + "/result.json": raw, directory + "/outputs/" + paths[0]: expected[paths[0]],
                             directory + "/changes.diff": delta})
        pins = result_inputs.pins(host.root, [job])
        spec = {"schema": pipeline.JOB_SCHEMA_V2, "resultInputs": pins}
        work = export(host, spec, host.base, "export")
        provenance = kernel.load(work / "verification/.state/result-inputs" / (job + ".json"))
        self.assertEqual(provenance["canonicalCommit"], tip)
        self.assertEqual(list(provenance["outputs"].values()).count("patch"), 4)
        self.assertEqual(provenance["outputs"][paths[0]], "retained")
        row = {"id": job, "result": {"where": "other-head", "commit": tip}}
        with patch.object(setup, "ROOT", host.root), patch.object(setup, "entry_store", return_value=None):
            for name, data in expected.items():
                self.assertEqual(setup.output_of(row, name), (data, "passed"))
                self.assertEqual((work / directory / "outputs" / name).read_bytes(), data)
                self.assertEqual((work / name).read_text(), "existing")
                self.assertEqual((host.root / name).read_text(), "existing")


def stand_in(recipe, destination):
    destination.mkdir(parents=True)
    pin = kernel.load(kernel.PIN)
    tool, = [item for item in kernel.load(ROOT / pin["lock"])["entries"] if item["id"] == pin["id"]]
    inputs = kernel.ident_inputs(recipe, {**{k: pin[k] for k in ("id", "version", "executableSha256")}, "tree": tool["tree"]})
    (destination / "Fixture.lean").write_bytes(MODULE)
    logs = {}
    for name, text in (("inspector", ""), ("compile-Fixture", ""),
                       ("inspect-Fixture", 'ITL_THEOREM {"name":"Fixture.same","statement":"matched","axioms":[]}\n'),
                       ("control", "Control.lean:1:1: error: Tactic `decide` proved that the proposition 0 = 1 is false\n")):
        logs[name] = {"exit": int(name == "control")}
        for stream, data in (("stdout", text.encode()), ("stderr", b"")):
            filename = name + "." + stream
            (destination / filename).write_bytes(data)
            logs[name][stream] = {"file": filename, "sha256": immutable.digest(data)}
    model = {"job": os.environ["VERIFY_JOB_ID"], "attempt": os.environ["VERIFY_ATTEMPT_ID"],
             "recipe": recipe["id"], "registrationSha256": kernel.key(recipe), "run": "completed",
             "control": {**recipe["control"], "status": "false proposition rejected"}, "logs": logs,
             "declarations": [{**recipe["declarations"][0], "dependencies": {}, "status": "checked"}],
             "firstBlocker": None, "inputs": inputs, "modelId": kernel.key(inputs)}
    (destination / "model.json").write_bytes(immutable.encoded(model))
    return model


MODULE = b"theorem Fixture.same : 0 = 0 := rfl\n"
ARM = immutable.encoded({"id": "arm", "status": "passed", "outputs": []})
ARM_SHA = immutable.digest(ARM)


class PrivateReviews(unittest.TestCase):
    def run_case(self, host, private, name, reuse=None):
        before, after = "a" * 40, "b" * 40
        pair = {"kind": "release", "url": f"https://github.com/fixture/example/compare/{before}...{after}",
                "before": before, "after": after, "assessment": name, "entry": name,
                "submittedAt": "2026-12-12T00:00:00Z"}
        case = project_pr.folder(pair)
        revs = {"parent": before, "fix": after}
        reg = {"recipe": "lib/model.json", "recipeId": "fixture", "recipeSha256": kernel.sha(private / "lib/model.json"),
               "readiness": "a" * 64, "algorithm": "fixture",
               "sides": {k: {"side": k, "revision": v, "claim": "C", "domain": "zero", "algorithm": "fixture"}
                         for k, v in revs.items()}}
        if reuse:
            reg["reuseModel"] = reuse
            reg["sides"]["parent"]["receipts"] = {"test": {"job": "arm", "receiptSha256": ARM_SHA}}
        plan = {"schema": "project-review-plan/v1", "url": pair["url"], "revisions": revs, "summary": "Measure the fixture",
                "route": {"kind": "lean-kernel", "lean": reg}, "claims": [{"id": "C", "role": "Control",
                "statement": "The sample proposition matches the fixture", "basis": "fixture", "domain": "zero"}]}
        immutable.publish(private / case / "comparison.json", immutable.encoded(pair))
        immutable.publish(private / case / "plan.json", immutable.encoded(plan))
        with patch.object(lean, "ROOT", private):
            spec = lean.manifest(private / case / "plan.json")["rows"][0]["override"]
        job = "20261212-000000-" + name
        immutable.publish(private / "verification/batches" / f"{name}-proof.json",
                          immutable.encoded({"rows": {"review": {"history": [{"job": job}]}}}))
        previous, = run_common.working_parents(private)
        jj(private, "commit", "-m", "Register " + name, snapshot=True)
        prepared, = run_common.working_parents(private)
        host.authority.request("private/" + name, previous, prepared, producer="fixture")
        if reuse:
            with self.assertRaisesRegex(WriterError, "different producer line"):
                writer_staging.requalify(host.authority, host.base, reuse)
            altered = {**reuse, "stage": {**reuse["stage"], "owner": "a" * 64}}
            with self.assertRaisesRegex(WriterError, "different producer generation"):
                writer_staging.requalify(host.authority, prepared, altered)
            changed = {**reuse, "modelReceiptSha256": "0" * 64}
            with self.assertRaisesRegex(WriterError, "canonical collector"):
                writer_staging.requalify(host.authority, prepared, changed)
        work = export(host, {**spec, "schema": pipeline.JOB_SCHEMA_V2}, prepared, "work-" + name)
        if reuse:
            self.assertEqual((work / "verification/results/undated/arm/result.json").read_bytes(), ARM)
        attempt = job + ".001.123456"
        with patch.object(lean, "ROOT", work), patch.dict(os.environ, VERIFY_JOB_ID=job, VERIFY_ATTEMPT_ID=attempt):
            path = work / case / "plan.json"
            fake = AssertionError("reuse called the kernel") if reuse else stand_in
            with patch.object(kernel, "check", side_effect=fake):
                lean.worker(path, lean.work_digest(path), "review")
        folder = pipeline.layout.result_rel(job, "shards")
        files, records = {}, []
        for member in (work / case / "runs" / job).iterdir():
            rel, data = str(member.relative_to(work)), member.read_bytes()
            records.append({"path": rel, "bytes": len(data), "sha256": immutable.digest(data)})
            files[folder + "/outputs/" + rel] = data
        receipt = {"id": job, "status": "passed", "fulfillment": {"state": "fulfilled"}, "job": {"spec": spec},
                   "steps": [{"network": {"enforced": True}}], "attempt": {"id": attempt}, "sourceCommit": prepared,
                   "startedAt": pair["submittedAt"], "finishedAt": pair["submittedAt"], "outputs": records}
        files[folder + "/result.json"] = immutable.encoded(receipt)
        if reuse:
            collect(host, files)
            return case, None
        with self.assertRaisesRegex(WriterError, "awaiting canonical collection"):
            writer_staging.stage(private, pair)
        files["verification/results/undated/arm/result.json"] = ARM
        tip = collect(host, files)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(brief_queue.main(["project-publish", pair["url"], "--assessment", name, "--stage"], private), 0)
        staged = json.loads(out.getvalue())
        self.assertEqual(staged["canonicalCommit"], tip)
        self.assertEqual(staged["metrics"]["checked"], 1)
        self.assertEqual(host.authority.ref(LINE), tip)
        self.assertTrue((private / staged["report"]).is_file())
        self.assertFalse((private / case / "review.json").exists())
        self.assertFalse((private / folder).exists())
        self.assertEqual(writer_staging.stage(private, pair), staged)
        # A forgery in the private cache is never consumed. The export rebuilds its proof from Git.
        (private / staged["report"]).with_name("review.json").write_text("{}")
        return case, staged

    # guards: esc-7a35058f5bf549b6ab31486dc1fd96bc
    @cost("tool")
    def test_stage_reuse_and_publish_both_cases_from_their_collectors(self):
        pin = kernel.load(kernel.PIN)
        recipe = {"schema": "lean-kernel-recipe/v1", "id": "fixture", "policy": "foundational-v1", "tool": pin["id"],
                  "algorithm": "fixture", "parameters": {}, "control": {"module": "Fixture", "proposition": "0 = 1"},
                  "modules": [{"name": "Fixture", "imports": [], "source": "lib/Fixture.lean", "sha256": immutable.digest(MODULE)}],
                  "declarations": [{"module": "Fixture", "name": "Fixture.same", "type": "0 = 0"}]}
        files = {name: (ROOT / name).read_bytes() for name in (
            "jobs/lean.py", "lib/python/lean_kernel.py", "lib/python/lean_application.py", "lib/lean/Inspect.lean",
            "lib/lean/toolchain.json", "lib/lean/foundational-v1.json", "lib/python/lean_reuse.py",
            "llm-dlc/tools/project_lean.py", pin["lock"])}
        files.update({"lib/model.json": immutable.encoded(recipe), "lib/Fixture.lean": MODULE,
                      ".gitignore": "verification/.state/\n"})
        host = Outage(self, baseline_files=files, checkpoint_baseline=False)
        private = host.root.parent / "private"
        host.fixture.jj("workspace", "add", "--colocate", "--name", "producer", "-r", host.base, str(private))
        first, staged = self.run_case(host, private, "kernel")
        second, _ = self.run_case(host, private, "reuse", staged["reuseModel"])
        previous = host.authority.ref(LINE)
        host.fixture.jj("new", previous, run_common.working_parents(private)[0])
        merged = host.fixture.commit("Admit both prepared cases")
        self.assertEqual(submit(sync.services(), host.authority, "land", previous, merged)["state"], "accepted")
        # The maintenance worker owns intake and publication once the case and index land.
        deliveries = writer_effects.maintenance(sync.services(), host.authority)
        for consumer in ("review-intake", "review"):
            rows = [d for d in deliveries if d["consumer"] == consumer]
            self.assertTrue(rows and all(row["state"] == "done" for row in rows), rows)
        for case in (first, second):
            review = project_lean.reopen(host.root, host.root / case)
            self.assertEqual(review["model"]["sha256"], staged["reuseModel"]["modelReceiptSha256"])
        self.assertEqual(review["attempts"][-1]["kernelExecutions"], 0)
        self.assertNotEqual(first, second, "reuse must leave both assessments available")


if __name__ == "__main__":
    unittest.main()
