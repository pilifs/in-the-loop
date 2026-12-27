"""One direct job name across layouts. No queue, runner, journal or host configuration."""
from contextlib import contextmanager, redirect_stdout
import datetime
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pipeline


class SubmissionIdentity(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, VERIFY_LAYOUT="shards", VERIFY_CGROUP_FILE=os.devnull,
                                     ITL_EVENT_CLI="", ITL_EVENT_ATTEMPTS="", clear=True))
        self.enterContext(patch.object(pipeline, "ROOT", self.root))
        instant = datetime.datetime(2026, 12, 27, 12, 13, 14, tzinfo=datetime.timezone.utc)
        self.enterContext(patch.object(pipeline, "now", return_value=instant))
        self.enterContext(patch.object(pipeline, "load_config", return_value={"runner": {"state_dir": self.root}}))
        estimate = dict(cpus=1, memoryEstimate=1024, durationEstimate=1, memoryLimit=2048, timeout=2, cannotRun=[])
        self.enterContext(patch.object(pipeline, "plan", return_value=estimate))
        self.enterContext(patch.object(pipeline, "register_storage_needs"))
        self.written = self.enterContext(patch.object(pipeline, "job_moment"))
        self.outcome = self.enterContext(patch.object(pipeline, "observe_submission"))
        self.template = self.root / "input.json"
        self.template.write_text('{"id":"20261227-121314-selected"}')
        self.explicit = ["--from-file", str(self.template)]

    def submit(self, *args):
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(pipeline.main(["submit", "--title", "Two writers", "--purpose", "build", "--run", "true",
                                            "--description", "One invented job in a disposable checkout.", *args]), 0)
        return out.getvalue()

    def preview(self, *args):
        return json.loads(self.submit(*args, "--dry-run"))

    def path(self, job, layout):
        return self.root / pipeline.layout.job_rel(job["id"], layout)

    @contextmanager
    def competing(self, job):
        """The other writer wins after destination selection, just before we acquire the lock."""
        path = self.path(job, os.environ["VERIFY_LAYOUT"])
        job["$schema"] = pipeline.schema_ref(path, "job.schema.json", True)
        lock = pipeline.submission_lock

        @contextmanager
        def arrive():
            with lock():
                pipeline.write_json(path, job)
            with lock():
                yield

        other = "flat" if os.environ["VERIFY_LAYOUT"] == "shards" else "shards"
        with patch.dict(os.environ, VERIFY_LAYOUT=other), patch.object(pipeline, "submission_lock", arrive):
            yield path
        self.assertEqual(list((self.root / pipeline.JOBS).rglob("*.json")), [path])
        self.assertEqual(pipeline.layout.find_job(self.root, job["id"]), path)

    def test_same_generated_id_reuses_only_an_equivalent_job(self):
        for first in ("flat", "shards"):
            with self.subTest(first=first), patch.dict(os.environ, VERIFY_LAYOUT=first):
                job = self.preview("--by", "first", "--cpus", "1")
                with self.competing(job) as path:
                    self.assertIn("already submitted", self.submit("--by", "second", "--cpus", "1"))
                self.assertEqual(self.outcome.call_args.args[1], "reuse")
                self.assertEqual(self.outcome.call_args.kwargs["stored"], job)
                self.assertEqual(json.loads(path.read_bytes()), job)
                self.outcome.reset_mock()
                path.unlink()
                with self.competing(job) as path, self.assertRaisesRegex(SystemExit, "immutable") as refused:
                    self.submit("--cpus", "2", "--force")
                self.assertIn(str(path.relative_to(self.root)), str(refused.exception))
                self.assertEqual(json.loads(path.read_bytes()), job)
                self.outcome.assert_not_called()
                self.written.assert_not_called()
                path.unlink()

    def test_an_explicit_id_is_replaced_only_in_place_and_only_with_force(self):
        operation = self.root / "op.json"
        operation.write_text(json.dumps(dict(schema=pipeline.readiness.OPERATION, describes={"project": "org/repo"},
                                             level="builds", base={"path": str(self.root)}, task={"steps": [{"run": "true"}]})))
        requested = [*self.explicit, "--needs-readiness", str(operation)]
        job = self.preview(*self.explicit)
        with self.competing(job) as path, self.assertRaisesRegex(SystemExit, "exists"):
            self.submit(*requested)
        with self.assertRaisesRegex(SystemExit, "exists"):
            self.preview(*requested)
        self.assertEqual(self.preview(*requested, "--force")["$schema"], job["$schema"])
        self.assertFalse((self.root / pipeline.readiness.FOLDER).exists())
        self.outcome.assert_not_called()
        self.written.assert_not_called()
        path.unlink()
        with self.competing(job) as path:
            said = self.submit(*requested, "--force")
        self.assertIn(str(path.relative_to(self.root)), said)
        saved = json.loads(path.read_bytes())
        self.assertEqual(saved["$schema"], job["$schema"])
        self.assertEqual(self.outcome.call_args.args[:2], (saved, "write"))
        self.assertTrue((self.root / pipeline.readiness.FOLDER / (saved["needs"][0]["readiness"] + ".json")).is_file())
        self.written.assert_called_once()

    def test_ambiguous_or_unreadable_names_are_never_repaired_by_submitting(self):
        job = self.preview(*self.explicit)
        flat, daily = (self.path(job, layout) for layout in ("flat", "shards"))
        pipeline.write_json(flat, job)
        for other in (job, {**job, "title": "Other specification"}):
            pipeline.write_json(daily, other)
            for args in (["--dry-run"], ["--force"]):
                with self.assertRaises(SystemExit) as refused:
                    self.submit(*self.explicit, *args)
                for path in (flat, daily):
                    self.assertIn(str(path.relative_to(self.root)), str(refused.exception))
            self.assertEqual(json.loads(flat.read_bytes()), job)
            self.assertEqual(json.loads(daily.read_bytes()), other)
        daily.unlink()
        for broken in (b"{", b"[]", b'{"id":"different"}'):
            flat.write_bytes(broken)
            with self.assertRaisesRegex(SystemExit, flat.name):
                self.submit(*self.explicit, "--force")
            self.assertEqual(flat.read_bytes(), broken)
        flat.unlink()
        flat.symlink_to("absent")
        with self.assertRaisesRegex(SystemExit, flat.name):
            self.submit(*self.explicit, "--force")
        self.assertTrue(flat.is_symlink())
        self.assertFalse(daily.exists())
        self.outcome.assert_not_called()
        self.written.assert_not_called()

    def test_distinct_ids_and_resubmission_keep_their_own_files(self):
        args = ["submit", "--title", "Two writers", "--description", "An invented first-format specification.",
                "--capability", "example", "--run", "true"]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(pipeline.main(args), 0)
            original, = pipeline.layout.jobs(self.root).values()
            before = original.read_bytes()
            with patch.dict(os.environ, VERIFY_LAYOUT="flat"):
                self.assertEqual(pipeline.main([*args, "--cpus", "2"]), 0)
                self.assertEqual(pipeline.main(["resubmit", original.stem]), 0)
            with self.assertRaisesRegex(SystemExit, "already exists"):
                pipeline.main(["resubmit", original.stem])
            self.assertEqual(pipeline.cmd_validate(None), 0)
        jobs = pipeline.layout.jobs(self.root)
        self.assertEqual(len(jobs), 3)
        self.assertEqual(original.read_bytes(), before)
        for name, path in jobs.items():
            doc = json.loads(path.read_bytes())
            self.assertEqual(doc["$schema"], pipeline.schema_ref(path, "job.schema.json"))
            self.assertEqual(pipeline.layout.find_job(self.root, name), path)
        self.assertEqual([c.args[1] for c in self.outcome.call_args_list], ["write", "write", "resubmit"])
