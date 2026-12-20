"""Private batch evidence from the real writer in a temporary repository."""
from collections import Counter
import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile
from unittest import mock
import unittest

from test_batch import Batches, batch, pipeline
from batch_observation import Invocation, Observation


class Attempts(Batches):
    def test_configured_submit_observes_reuse_after_publication_and_skips_preview(self):
        import job_events
        self.manifest["rows"] = self.manifest["rows"][12:14]
        history = mock.Mock()
        with mock.patch.dict(os.environ, ITL_EVENT_CLI="/unused", ITL_EVENT_REQUEST="same"), \
                mock.patch.object(job_events, "destination", return_value=history):
            batch.submit(self.manifest, pipeline, dry_run=True)
            history.append.assert_not_called()
            batch.submit(self.manifest, pipeline)
            batch.submit(self.manifest, pipeline)
        first, second = [call.args[0] for call in history.append.call_args_list]
        self.assertNotEqual(first[0]["key"], second[0]["key"])
        self.assertEqual(first[0]["data"]["request"], second[0]["data"]["request"])
        self.assertEqual(first[1]["data"]["file_action"], "write")
        self.assertEqual(second[1]["data"]["file_action"], "reuse")
        self.assertEqual(first[1]["data"]["returned"], second[1]["data"]["returned"])
        self.assertEqual(first[1]["data"]["returned"]["job"], second[2]["data"]["needs"][0]["job"])


    def test_independent_invocations_leave_identical_jobs_and_maps(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(pipeline, "ROOT", Path(tmp)):
            reference = batch.submit(self.manifest, pipeline)
            baseline = {p.relative_to(tmp).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in Path(tmp).rglob("*.json")}
        with self.assertRaisesRegex(ValueError, "physical attempt"):
            Invocation("one", "")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            Invocation("one", "A", raw_manifest_sha256="not a digest")
        first = Observation(Invocation("one", "A", "launcher-one", "binding-one"))
        second = Observation(Invocation("two", "B", "launcher-two"))
        self.assertEqual(batch.submit(self.manifest, pipeline, observation=first), reference)
        self.assertEqual(self.files(), baseline)
        self.assertIsNone(first.before)
        self.assertEqual(len(first.outcomes), 49)
        self.assertEqual({o.file_action for o in first.outcomes}, {"write"})
        for outcome in first.outcomes:
            self.assertEqual(first.requested[outcome.row], outcome.returned)
            path = pipeline.layout.find_job(self.root, outcome.returned.job)
            self.assertEqual(outcome.spec_sha256, baseline[path.relative_to(self.root).as_posix()])
        batch.submit(self.manifest, pipeline, observation=second)
        self.assertEqual(self.files(), baseline)
        self.assertEqual(first.requested, second.requested)
        self.assertEqual(first.after, second.before)
        self.assertEqual(first.after, second.after)
        self.assertEqual(first.manifest, second.manifest)
        self.assertEqual([o.spec_sha256 for o in first.outcomes], [o.spec_sha256 for o in second.outcomes])
        self.assertEqual({(o.did, o.file_action) for o in second.outcomes}, {("there", "reuse")})
        self.assertIsNone(second.invocation.binding_ref)
        self.assertIsNone(second.invocation.raw_manifest_sha256)
        self.assertEqual(first.invocation.launcher_ref, "launcher-one")
        self.assertTrue((self.root / batch.FOLDER / "history/fixture-49/views" / (first.after + ".json")).is_file())

    def test_interrupted_prefix_leaves_map_unknown_and_resume_does_not_claim_the_prefix(self):
        first = Observation(Invocation("one", "A"))
        retry = Observation(Invocation("one", "B"))
        write = pipeline.write_json

        def interrupt(path, document):
            if len(first.outcomes) == 20:
                raise KeyboardInterrupt
            write(path, document)

        with mock.patch.object(pipeline, "write_json", interrupt), self.assertRaises(KeyboardInterrupt):
            batch.submit(self.manifest, pipeline, observation=first)
        self.assertIsNone(first.map_action)
        self.assertIsNone(first.after)
        self.assertEqual(len(first.requested), 49)
        self.assertEqual(len(first.outcomes), 20)
        self.assertEqual(len(self.job_files()), 20)
        batch.submit(self.manifest, pipeline, observation=retry)
        self.assertEqual(Counter(o.file_action for o in retry.outcomes), {"reuse": 20, "write": 29})
        self.assertEqual([o.returned for o in first.outcomes], [o.returned for o in retry.outcomes[:20]])
        self.assertEqual(retry.map_action, "saved")

    def test_repair_supersession_and_delayed_duplicate_report_the_actual_file_action(self):
        self.manifest["rows"] = self.manifest["rows"][:1]
        old = copy.deepcopy(self.manifest)
        original = batch.submit(old, pipeline)["jobs"][0]
        pipeline.layout.find_job(self.root, original).unlink()
        repair = Observation(Invocation("repair", "A"))
        batch.submit(old, pipeline, observation=repair)
        outcome, = repair.outcomes
        self.assertEqual((outcome.did, outcome.file_action), ("written", "repair"))

        self.row("R01")["vars"]["kind"] = "replacement"
        partial = Observation(Invocation("change", "B"))
        with mock.patch.object(batch, "save_view", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            batch.submit(self.manifest, pipeline, observation=partial)
        self.assertIsNone(partial.after)
        self.assertEqual(partial.outcomes[0].file_action, "write")
        retry = Observation(Invocation("change", "C"))
        batch.submit(self.manifest, pipeline, observation=retry)
        replacement, = retry.outcomes
        self.assertEqual((replacement.did, replacement.file_action, replacement.supersedes),
                         ("superseded", "reuse", original))
        late = Observation(Invocation("late", "D"))
        batch.submit(old, pipeline, observation=late)
        self.assertEqual(late.requested["R01"].job, original)
        self.assertNotEqual(late.requested["R01"].work, replacement.returned.work)
        current, = late.outcomes
        self.assertEqual(current.returned, replacement.returned)
        self.assertEqual((current.did, current.file_action, current.spec_sha256), ("there", "map-only", None))
        self.assertEqual((late.before, late.after, late.map_action), (retry.after, retry.after, "unchanged"))

    def test_same_work_can_return_another_id_without_a_local_file(self):
        self.manifest["rows"] = self.manifest["rows"][:1]
        job, = batch.submit(self.manifest, pipeline)["jobs"]
        old = json.loads(pipeline.layout.find_job(self.root, job).read_bytes())
        self.assertTrue(batch.follow(self.root, pipeline, old, "replacement", "resource change"))
        seen = Observation(Invocation("again", "A"))
        batch.submit(self.manifest, pipeline, observation=seen)
        outcome, = seen.outcomes
        self.assertEqual(seen.requested["R01"].work, outcome.returned.work)
        self.assertEqual((seen.requested["R01"].job, outcome.returned.job), (job, "replacement"))
        self.assertEqual((outcome.did, outcome.file_action, outcome.spec_sha256), ("there", "map-only", None))

    def test_unavailable_readback_does_not_block_a_write_or_invent_a_digest(self):
        self.manifest["rows"] = self.manifest["rows"][:1]
        seen = Observation(Invocation("one", "A"))
        read = Path.read_bytes

        def missing(path):
            if "jobs" in path.parts and path.is_relative_to(self.root):
                raise OSError("unavailable readback")
            return read(path)

        with mock.patch.object(Path, "read_bytes", missing):
            result = batch.submit(self.manifest, pipeline, observation=seen)
        self.assertEqual(result["rows"][0]["did"], "written")
        self.assertEqual(seen.map_action, "saved")
        self.assertIsNone(seen.outcomes[0].spec_sha256)
        with self.assertRaisesRegex(ValueError, "single invocation"):
            batch.submit(self.manifest, pipeline, observation=seen)

    def test_owner_and_launcher_are_separate_and_dry_run_is_inert(self):
        self.manifest["rows"] = self.manifest["rows"][:1]
        self.row("R01")["override"] = {"labels": {"kind": ["sample"]}}
        raw = json.dumps(self.manifest).encode()
        seen = Observation(Invocation("one", "A", "launcher", raw_manifest_sha256=hashlib.sha256(raw).hexdigest()))
        permit = {"family": "group", "run": "owner", "generation": "a" * 32}
        with mock.patch.dict(os.environ, ITL_EARLY_SETUP=json.dumps(permit)):
            batch.submit(self.manifest, pipeline, dry_run=True, observation=seen)
            self.assertIsNone(seen.batch)
            self.assertEqual(self.files(), {})
            batch.submit(self.manifest, pipeline, observation=seen)
        self.assertEqual((seen.declared_run, seen.invocation.launcher_ref), ("owner", "launcher"))
        self.assertNotEqual(seen.invocation.raw_manifest_sha256, seen.manifest)
        self.assertNotEqual(hashlib.sha256(json.dumps(self.manifest, sort_keys=True).encode()).hexdigest(), seen.manifest)
        self.assertEqual(seen.manifest, batch.read_map(self.root, seen.batch)["manifest"])
        spec = json.loads(pipeline.layout.find_job(self.root, seen.outcomes[0].returned.job).read_bytes())
        self.assertEqual(batch.family_gate.owner(spec), permit)


if __name__ == "__main__":
    unittest.main()
